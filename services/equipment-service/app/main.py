import re
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import exists, select, text, or_, func
from sqlalchemy.exc import IntegrityError
from common.runtime import Session, admin, db, fingerprint, internal, now
from common.pagination import paginate,search_pattern,sorted_query
from app.models import EquipmentCategory, EquipmentType, Group, History, Operation, Reservation, Unit


def expire(session):
    groups = session.scalars(select(Group).where(Group.status == 'HELD', Group.expires_at <= now()).with_for_update(skip_locked=True)).all()
    for group in groups:
        group.status = 'EXPIRED'
        for r in session.scalars(select(Reservation).where(Reservation.group_id == group.id, Reservation.active)):
            r.active = False


stop = threading.Event()


def worker():
    while not stop.wait(5):
        try:
            with Session.begin() as session:
                expire(session)
            from common.observability import worker_alive
            worker_alive()
        except Exception:
            # Recovery is automatic on next tick; never log secrets/connection URLs.
            __import__('common.observability',fromlist=['log']).log('worker_retry',error_code='HOLD_EXPIRATION_RETRY')


@asynccontextmanager
async def lifespan(app):
    from app.images import initialize_images
    initialize_images()
    stop.clear()
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join(timeout=6)


app = FastAPI(title='Equipment Service', lifespan=lifespan)
from common.observability import RequestMetrics,router as metrics_router
app.add_middleware(RequestMetrics)
app.include_router(metrics_router)
from app.categories import router as categories_router
app.include_router(categories_router)
from app.cart_quotes import router as cart_quote_router
app.include_router(cart_quote_router)
from app.images import router as images_router
app.include_router(images_router)


@app.get('/health')
def health(session=Depends(db)):
    session.execute(text('SELECT 1'))
    return {'status': 'ok', 'service': 'equipment'}


class TypeInput(BaseModel):
    operation_id: str | None = Field(default=None,min_length=8,max_length=100)
    name: str = Field(min_length=2, max_length=150)
    category_id: str = Field(min_length=1, max_length=36)
    brand: str = Field(default='', max_length=150)
    specifications: dict[str, str] = Field(default_factory=dict, max_length=30)
    description: str = Field(default='', max_length=5000)
    image_url: str = Field(default='', max_length=2000, pattern=r'^(https://|/|$)')
    daily_rate: int = Field(gt=0, le=1_000_000_000)
    damaged_rate: int = Field(ge=0, le=10_000_000_000)
    lost_rate: int = Field(ge=0, le=10_000_000_000)
    active: bool = True

def public_type(t):
    return {k: getattr(t, k) for k in ('id', 'name', 'category_id', 'brand', 'specifications', 'description', 'image_url', 'daily_rate', 'active')}


def product_query(category_id, q, public=True):
    query = select(EquipmentType)
    if public:
        query = query.join(EquipmentCategory).where(EquipmentType.active, EquipmentCategory.status == 'ACTIVE')
    if category_id:
        query = query.where(EquipmentType.category_id == category_id)
    if q:
        pattern = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        query = query.where(EquipmentType.name.ilike(pattern))
    return query.order_by(EquipmentType.name)


@app.get('/catalog')
def catalog(category_id:str|None=None,q:str=Query(default='',max_length=150),search:str=Query(default='',max_length=150),page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),sort_by:str='name',sort_order:str='asc',session=Depends(db)):
    query=sorted_query(product_query(category_id,search or q),{'name':EquipmentType.name,'daily_rate':EquipmentType.daily_rate,'brand':EquipmentType.brand},sort_by,sort_order,EquipmentType.id)
    return paginate(session,query,page,page_size,lambda row:public_type(row[0]))


@app.get('/catalog/{type_id}')
def type_detail(type_id: str, session=Depends(db)):
    t = session.scalar(product_query(None, '').where(EquipmentType.id == type_id))
    if not t:
        raise HTTPException(404, 'Không tìm thấy loại thiết bị')
    return public_type(t)


@app.get('/admin/types', dependencies=[Depends(admin)])
def admin_types(category_id:str|None=None,q:str=Query(default='',max_length=150),search:str=Query(default='',max_length=150),status:str|None=None,page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),sort_by:str='name',sort_order:str='asc',session=Depends(db)):
    query=product_query(category_id,search or q,False)
    if status:query=query.where(EquipmentType.active==(status=='ACTIVE'))
    query=sorted_query(query,{'name':EquipmentType.name,'daily_rate':EquipmentType.daily_rate,'brand':EquipmentType.brand},sort_by,sort_order,EquipmentType.id)
    return paginate(session,query,page,page_size,lambda row:{**public_type(row[0]),'damaged_rate':row[0].damaged_rate,'lost_rate':row[0].lost_rate})


def product_integrity(session,error):
    constraint=getattr(getattr(error.orig,'diag',None),'constraint_name',None)
    session.rollback()
    if constraint=='equipment_types_name_key':
        raise HTTPException(409,detail='Tên sản phẩm đã tồn tại. Vui lòng sử dụng tên khác.',headers={'X-Error-Code':'PRODUCT_NAME_EXISTS'})
    raise HTTPException(409,detail='Thông tin sản phẩm vi phạm ràng buộc dữ liệu.',headers={'X-Error-Code':'PRODUCT_DATA_CONFLICT'})


@app.get('/admin/product-operations/{operation_id}',dependencies=[Depends(admin)])
def product_operation(operation_id:str,session=Depends(db)):
    row=session.get(Operation,'product:'+operation_id)
    if not row:raise HTTPException(404,'Chưa tìm thấy yêu cầu tạo sản phẩm.')
    return row.result


def require_category(session, category_id):
    category = session.scalar(select(EquipmentCategory).where(EquipmentCategory.id == category_id).with_for_update(read=True))
    if not category:
        raise HTTPException(422, 'Danh mục không tồn tại')
    return category


@app.post('/admin/types', dependencies=[Depends(admin)], status_code=201)
def create_type(data: TypeInput, session=Depends(db)):
    require_category(session, data.category_id)
    body=data.model_dump(exclude={'operation_id'})
    operation_key='product:'+data.operation_id if data.operation_id else None
    if operation_key:
        session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id,0))'),{'id':operation_key})
        previous=session.get(Operation,operation_key)
        if previous:
            if previous.fingerprint!=fingerprint(body):raise HTTPException(409,detail='Mã yêu cầu đã dùng cho thông tin sản phẩm khác.')
            return previous.result
    t = EquipmentType(**body)
    session.add(t)
    try:
        session.flush()
        if operation_key:session.add(Operation(id=operation_key,fingerprint=fingerprint(body),result=public_type(t)))
        session.commit()
    except IntegrityError as error:
        product_integrity(session,error)
    return public_type(t)


@app.put('/admin/types/{type_id}', dependencies=[Depends(admin)])
def update_type(type_id: str, data: TypeInput, session=Depends(db)):
    t = session.get(EquipmentType, type_id, with_for_update=True)
    if not t:
        raise HTTPException(404, 'Không tìm thấy')
    require_category(session, data.category_id)
    if not data.active:
        busy = session.scalar(select(Reservation.id).join(Unit).where(Unit.type_id == type_id, Reservation.active, Reservation.end_at > now()).limit(1))
        if busy:
            raise HTTPException(409, 'Loại đang có lịch thuê; xử lý các đơn trước khi ngừng hoạt động')
    for k, v in data.model_dump(exclude={'operation_id'}).items():
        setattr(t, k, v)
    try:session.commit()
    except IntegrityError as error:product_integrity(session,error)
    return public_type(t)


class UnitInput(BaseModel):
    type_id: str
    code: str = Field(pattern=r'^[A-Za-z][A-Za-z0-9]{1,11}-[0-9]{4,8}$')


@app.get('/admin/units', dependencies=[Depends(admin)])
def units(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=150),category_id:str|None=None,type_id:str|None=None,status:str|None=None,condition:str|None=None,sort_by:str='code',sort_order:str='asc',session=Depends(db)):
    query=select(Unit,EquipmentType.name,EquipmentType.category_id).join(EquipmentType)
    if search:query=query.where(or_(Unit.code.ilike(search_pattern(search)),EquipmentType.name.ilike(search_pattern(search))))
    if category_id:query=query.where(EquipmentType.category_id==category_id)
    if type_id:query=query.where(Unit.type_id==type_id)
    if status:query=query.where(Unit.active==(status=='ACTIVE'))
    if condition:query=query.where(Unit.condition==condition)
    query=sorted_query(query,{'code':Unit.code,'condition':Unit.condition,'type_name':EquipmentType.name},sort_by,sort_order,Unit.id)
    return paginate(session,query,page,page_size,lambda row:dict(id=row[0].id,type_id=row[0].type_id,type_name=row[1],category_id=row[2],code=row[0].code,condition=row[0].condition,active=row[0].active,custody_order=row[0].custody_order))


@app.post('/admin/units', dependencies=[Depends(admin)], status_code=201)
def create_unit(data: UnitInput, session=Depends(db)):
    t = session.get(EquipmentType, data.type_id, with_for_update=True)
    if not t:
        raise HTTPException(404, 'Loại không tồn tại')
    prefix, number = data.code.upper().rsplit('-', 1)
    u = Unit(type_id=t.id, code=f'{prefix}-{int(number):08d}')
    session.add(u)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, 'Mã thiết bị đã tồn tại')
    return {'id': u.id, 'code': u.code}


class MaintenanceInput(BaseModel):
    condition: str = Field(pattern=r'^(NORMAL|MAINTENANCE)$')
    active: bool = True
    note: str = Field(min_length=3, max_length=2000)


@app.put('/admin/units/{unit_id}', dependencies=[Depends(admin)])
def maintenance(unit_id: str, data: MaintenanceInput, actor=Depends(admin), session=Depends(db)):
    u = session.get(Unit, unit_id, with_for_update=True)
    if not u:
        raise HTTPException(404, 'Không tìm thấy')
    if u.custody_order or session.scalar(select(Reservation.id).where(Reservation.unit_id == u.id, Reservation.active, Reservation.end_at > now()).limit(1)):
        raise HTTPException(409, 'Thiết bị có lịch thuê hoặc đang được khách giữ')
    u.condition, u.active = data.condition, data.active
    session.add(History(unit_id=u.id, actor=actor['sub'], action='MAINTENANCE', detail=data.model_dump()))
    session.commit()
    return {'status': 'updated'}


def available_query(type_id, start, end):
    overlap = exists(select(Reservation.id).where(Reservation.unit_id == Unit.id, Reservation.active, Reservation.start_at < end, Reservation.end_at > start))
    return select(Unit).where(Unit.type_id == type_id, Unit.active, Unit.condition == 'NORMAL', ~overlap).order_by(Unit.code)


@app.get('/availability')
def availability(type_id: str, start_at: datetime, end_at: datetime, session=Depends(db)):
    if start_at.tzinfo is None or end_at.tzinfo is None or end_at <= start_at:
        raise HTTPException(422, 'Khoảng thời gian không hợp lệ')
    t = session.scalar(product_query(None, '').where(EquipmentType.id == type_id))
    if not t:
        raise HTTPException(404, 'Sản phẩm không khả dụng')
    # Read the same effective holds as cart/quote. Expiration writes belong to the
    # worker/hold transaction, not every concurrent availability read.
    overlap=exists(select(Reservation.id).join(Group).where(Reservation.unit_id==Unit.id,Reservation.active,
        Reservation.start_at<end_at,Reservation.end_at>start_at,
        or_(Group.status!='HELD',Group.expires_at>now())))
    count=session.scalar(select(func.count()).select_from(Unit).where(Unit.type_id==type_id,Unit.active,Unit.condition=='NORMAL',~overlap))
    return {'type_id': type_id, 'available': count}


class Selection(BaseModel):
    type_id: str
    quantity: int = Field(gt=0, le=100)


class HoldInput(BaseModel):
    expected_rates: dict[str, int] | None = None
    operation_id: str = Field(min_length=8, max_length=100)
    order_id: str
    start_at: datetime
    end_at: datetime
    items: list[Selection] = Field(min_length=1, max_length=30)

    @model_validator(mode='after')
    def valid(self):
        if not self.start_at.tzinfo or not self.end_at.tzinfo or self.end_at <= self.start_at:
            raise ValueError('Invalid interval')
        if len({i.type_id for i in self.items}) != len(self.items):
            raise ValueError('Duplicate equipment type')
        return self


def cached(session, operation_id, body):
    # Advisory lock serializes a repeated operation even before its first row exists.
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))'), {'key': operation_id})
    existing = session.get(Operation, operation_id)
    if existing:
        if existing.fingerprint != fingerprint(body):
            raise HTTPException(409, 'operation_id đã dùng với dữ liệu khác')
        return existing.result


def save_result(session, operation_id, body, result):
    session.add(Operation(id=operation_id, fingerprint=fingerprint(body), result=result))
    session.commit()
    return result


@app.post('/internal/holds', dependencies=[Depends(internal)])
def hold(data: HoldInput, session=Depends(db)):
    body = data.model_dump(mode='json')
    if body.get('expected_rates') is None: body.pop('expected_rates', None)
    old = cached(session, data.operation_id, body)
    if old is not None:
        return old
    expire(session)
    snapshots, allocations = [], []
    for item in sorted(data.items, key=lambda i: i.type_id):
        t = session.get(EquipmentType, item.type_id, with_for_update=True)
        if not t or not t.active:
            raise HTTPException(409, 'Loại không khả dụng')
        if data.expected_rates is not None and data.expected_rates.get(t.id) != t.daily_rate:
            raise HTTPException(409, 'Giá thuê đã thay đổi. Cần xác nhận lại báo giá.')
        category = require_category(session, t.category_id)
        if category.status != 'ACTIVE':
            raise HTTPException(409, 'Danh mục đã ngừng hoạt động')
        candidates = session.scalars(available_query(t.id, data.start_at, data.end_at).with_for_update()).all()
        if len(candidates) < item.quantity:
            raise HTTPException(409, f'Không đủ thiết bị: {t.name}')
        snapshots.append(dict(type_id=t.id, name=t.name, quantity=item.quantity, daily_rate=t.daily_rate))
        for unit in candidates[:item.quantity]:
            allocations.append(dict(unit_id=unit.id, type_id=t.id, code=unit.code))
    group = Group(id=data.operation_id, order_id=data.order_id, expires_at=now() + timedelta(minutes=10), snapshot={'items': snapshots, 'allocations': allocations})
    session.add(group)
    session.flush()
    for unit in allocations:
        session.add(Reservation(group_id=group.id, unit_id=unit['unit_id'], start_at=data.start_at, end_at=data.end_at))
    result = {**group.snapshot, 'group_id': group.id, 'expires_at': group.expires_at.isoformat(), 'status': 'HELD'}
    return save_result(session, data.operation_id, body, result)


@app.get('/internal/groups/{group_id}', dependencies=[Depends(internal)])
def get_group(group_id: str, session=Depends(db)):
    expire(session)
    g = session.get(Group, group_id)
    if not g:
        raise HTTPException(404, 'Không có giữ chỗ')
    result = {**g.snapshot, 'status': g.status, 'expires_at': g.expires_at.isoformat()}
    session.commit()
    return result


class Action(BaseModel):
    operation_id: str = Field(min_length=8, max_length=100)


@app.post('/internal/groups/{group_id}/confirm', dependencies=[Depends(internal)])
def confirm(group_id: str, data: Action, session=Depends(db)):
    body = {'group_id': group_id, 'action': 'confirm'}
    old = cached(session, data.operation_id, body)
    if old is not None:
        return old
    g = session.get(Group, group_id, with_for_update=True)
    if not g or g.status not in ('HELD', 'CONFIRMED') or (g.status == 'HELD' and g.expires_at <= now()):
        raise HTTPException(409, 'Giữ chỗ hết hạn hoặc đã giải phóng')
    g.status = 'CONFIRMED'
    return save_result(session, data.operation_id, body, {'status': g.status})


@app.post('/internal/orders/{order_id}/release', dependencies=[Depends(internal)])
def release(order_id: str, data: Action, session=Depends(db)):
    body = {'order_id': order_id, 'action': 'release'}
    old = cached(session, data.operation_id, body)
    if old is not None:
        return old
    groups = session.scalars(select(Group).where(Group.order_id == order_id).order_by(Group.id).with_for_update()).all()
    for g in groups:
        g.status = 'RELEASED'
        for r in session.scalars(select(Reservation).where(Reservation.group_id == g.id, Reservation.active)):
            r.active = False
    return save_result(session, data.operation_id, body, {'status': 'RELEASED'})


@app.get('/admin/schedule', dependencies=[Depends(admin)])
def schedule(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=150),session=Depends(db)):
    query=select(Reservation,Unit.code,EquipmentType.name).join(Unit).join(EquipmentType).where(Reservation.active)
    if search:query=query.where(or_(Unit.code.ilike(search_pattern(search)),EquipmentType.name.ilike(search_pattern(search))))
    query=query.order_by(Reservation.start_at,Reservation.id)
    return paginate(session,query,page,page_size,lambda row:dict(id=row[0].id,unit_id=row[0].unit_id,unit_code=row[1],type_name=row[2],group_id=row[0].group_id,start_at=row[0].start_at,end_at=row[0].end_at))


@app.get('/admin/units/{unit_id}/history', dependencies=[Depends(admin)])
def history(unit_id:str,page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),session=Depends(db)):
    return paginate(session,select(History).where(History.unit_id==unit_id).order_by(History.created_at.desc(),History.id),page,page_size,lambda row:dict(id=row[0].id,actor=row[0].actor,action=row[0].action,detail=row[0].detail,created_at=row[0].created_at))


def order_reservations(session, order_id):
    groups = session.scalars(select(Group).where(Group.order_id == order_id, Group.status == 'CONFIRMED').order_by(Group.id).with_for_update()).all()
    ids = [g.id for g in groups]
    return session.scalars(select(Reservation).where(Reservation.group_id.in_(ids), Reservation.active).order_by(Reservation.unit_id, Reservation.start_at).with_for_update()).all()


class ExtensionInput(Action):
    end_at: datetime


@app.post('/internal/orders/{order_id}/extend', dependencies=[Depends(internal)])
def extend(order_id: str, data: ExtensionInput, session=Depends(db)):
    body = {'order_id': order_id, **data.model_dump(mode='json'), 'action': 'extend'}
    old = cached(session, data.operation_id, body)
    if old is not None:
        return old
    expire(session)
    reservations = order_reservations(session, order_id)
    if not reservations:
        raise HTTPException(409, 'Không có lịch đã xác nhận')
    latest = {}
    for r in reservations:
        if r.unit_id not in latest or latest[r.unit_id].end_at < r.end_at:
            latest[r.unit_id] = r
    start = max(r.end_at for r in latest.values())
    if not data.end_at.tzinfo or data.end_at <= start:
        raise HTTPException(422, 'Hạn trả mới không hợp lệ')
    # Unit row locks cover all schedules while exclusion constraint is the final guard.
    for unit_id in sorted(latest):
        u = session.get(Unit, unit_id, with_for_update=True)
        if not u.active or u.condition != 'NORMAL':
            raise HTTPException(409, 'Thiết bị không thể gia hạn')
        conflict = session.scalar(select(Reservation.id).where(Reservation.unit_id == unit_id, Reservation.active, Reservation.start_at < data.end_at, Reservation.end_at > start).limit(1))
        if conflict:
            raise HTTPException(409, 'Gia hạn xung đột lịch')
    group = Group(id=data.operation_id, order_id=order_id, expires_at=now() + timedelta(minutes=10), snapshot={'units': sorted(latest)})
    session.add(group)
    session.flush()
    for unit_id in sorted(latest):
        session.add(Reservation(group_id=group.id, unit_id=unit_id, start_at=start, end_at=data.end_at))
    return save_result(session, data.operation_id, body, {'group_id': group.id, 'expires_at': group.expires_at.isoformat(), 'status': 'HELD'})


class ReplaceInput(Action):
    old_unit_id: str
    new_unit_id: str
    actor: str
    note: str = Field(min_length=3)


@app.post('/internal/orders/{order_id}/replace', dependencies=[Depends(internal)])
def replace(order_id: str, data: ReplaceInput, session=Depends(db)):
    body = {'order_id': order_id, **data.model_dump(), 'action': 'replace'}
    previous = cached(session, data.operation_id, body)
    if previous is not None:
        return previous
    reservations = order_reservations(session, order_id)
    affected = [r for r in reservations if r.unit_id == data.old_unit_id]
    if not affected:
        raise HTTPException(409, 'Thiết bị không thuộc đơn')
    units = {u.id: u for u in session.scalars(select(Unit).where(Unit.id.in_([data.old_unit_id, data.new_unit_id])).order_by(Unit.id).with_for_update())}
    old, new = units.get(data.old_unit_id), units.get(data.new_unit_id)
    if not old or not new or old.id == new.id or old.type_id != new.type_id:
        raise HTTPException(409, 'Phải thay thiết bị khác cùng loại')
    if old.custody_order == order_id or new.custody_order or not new.active or new.condition != 'NORMAL':
        raise HTTPException(409, 'Thiết bị đang được khách giữ hoặc không khả dụng')
    for r in affected:
        conflict = session.scalar(select(Reservation.id).where(Reservation.unit_id == new.id, Reservation.active, Reservation.start_at < r.end_at, Reservation.end_at > r.start_at).limit(1))
        if conflict:
            raise HTTPException(409, 'Thiết bị thay có lịch xung đột')
        r.unit_id = new.id
    session.add(History(unit_id=old.id, actor=data.actor, action='REPLACED', detail=body))
    return save_result(session, data.operation_id, body, {'old_unit_id': old.id, 'new_unit_id': new.id, 'code': new.code, 'type_id': new.type_id})


class HandoverInput(Action):
    unit_codes: list[str]
    end_at: datetime | None = None
    actor: str


@app.post('/internal/orders/{order_id}/handover', dependencies=[Depends(internal)])
def handover(order_id: str, data: HandoverInput, session=Depends(db)):
    body = {'order_id': order_id, **data.model_dump(mode='json'), 'action': 'handover'}
    previous = cached(session, data.operation_id, body)
    if previous is not None:
        return previous
    reservations = order_reservations(session, order_id)
    ids = sorted({r.unit_id for r in reservations})
    units = session.scalars(select(Unit).where(Unit.id.in_(ids)).order_by(Unit.id).with_for_update()).all()
    if not units or sorted(data.unit_codes) != sorted(u.code for u in units):
        raise HTTPException(409, 'Phải kiểm tra và bàn giao đủ mã thiết bị')
    if any(u.custody_order or not u.active or u.condition != 'NORMAL' for u in units):
        raise HTTPException(409, 'Thiết bị chưa trả hoặc không hoạt động; cần thay cùng loại')
    if data.end_at:
        latest = {unit_id: max((r for r in reservations if r.unit_id == unit_id), key=lambda r: r.end_at) for unit_id in ids}
        for unit_id, r in latest.items():
            if data.end_at < r.end_at:
                raise HTTPException(422, 'Không rút ngắn hạn trả khi bàn giao')
            conflict = session.scalar(select(Reservation.id).where(Reservation.unit_id == unit_id, Reservation.active, Reservation.id != r.id, Reservation.start_at < data.end_at, Reservation.end_at > r.end_at).limit(1))
            if conflict:
                raise HTTPException(409, 'Hạn trả mới xung đột lịch')
            r.end_at = data.end_at
    for u in units:
        u.custody_order = order_id
        session.add(History(unit_id=u.id, actor=data.actor, action='HANDOVER', detail=body))
    return save_result(session, data.operation_id, body, {'status': 'HANDED_OVER', 'unit_ids': ids})


class ConditionItem(BaseModel):
    unit_id: str
    condition: str = Field(pattern=r'^(NORMAL|DAMAGED|LOST)$')
    note: str = ''


class ReturnInput(Action):
    items: list[ConditionItem]
    actor: str


@app.post('/internal/orders/{order_id}/return', dependencies=[Depends(internal)])
def return_all(order_id: str, data: ReturnInput, session=Depends(db)):
    body = {'order_id': order_id, **data.model_dump(), 'action': 'return'}
    previous = cached(session, data.operation_id, body)
    if previous is not None:
        return previous
    units = session.scalars(select(Unit).where(Unit.custody_order == order_id).order_by(Unit.id).with_for_update()).all()
    if not units or sorted(i.unit_id for i in data.items) != sorted(u.id for u in units):
        raise HTTPException(409, 'Phải trả toàn bộ thiết bị đúng một lần')
    lookup = {u.id: u for u in units}
    charges = []
    for item in data.items:
        u = lookup[item.unit_id]
        t = session.get(EquipmentType, u.type_id)
        u.custody_order, u.condition = None, item.condition
        amount = t.damaged_rate if item.condition == 'DAMAGED' else t.lost_rate if item.condition == 'LOST' else 0
        charges.append({'unit_id': u.id, 'type_id': t.id, 'name': t.name, 'condition': item.condition, 'amount': amount, 'note': item.note})
        session.add(History(unit_id=u.id, actor=data.actor, action='RETURN', detail={'condition': item.condition, 'note': item.note, 'compensation_snapshot': amount}))
    for r in order_reservations(session, order_id):
        r.active = False
    return save_result(session, data.operation_id, body, {'status': 'RETURNED', 'charges': charges})


@app.post('/internal/groups/{group_id}/release', dependencies=[Depends(internal)])
def release_group(group_id: str, data: Action, session=Depends(db)):
    body = {'group_id': group_id, 'action': 'release-group'}
    previous = cached(session, data.operation_id, body)
    if previous is not None:
        return previous
    g = session.get(Group, group_id, with_for_update=True)
    if g:
        g.status = 'RELEASED'
        for r in session.scalars(select(Reservation).where(Reservation.group_id == g.id, Reservation.active)):
            r.active = False
    return save_result(session, data.operation_id, body, {'status': 'RELEASED'})
