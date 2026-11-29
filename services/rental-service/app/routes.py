import io
import hashlib
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, Query
from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, model_validator
from reportlab.pdfgen import canvas
from sqlalchemy import select, text, or_, func
from common.policy import days, validate_booking, validate_slot
from common.quotes import read_quote, cart_terms
from common.pagination import paginate, search_pattern, sorted_query
from common.observability import operation_id as operation_context,business_kind,log
from app.operation_details import operation_view,diagnostic_view
from common.runtime import admin, db, fingerprint, identity, internal, now, settings
from app.models import Evidence, Extension, Item, Obligation, Order, Outbox, Receipt, Record, Saga, User, uid

router = APIRouter()


class OperationInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    operation_id: str = Field(min_length=8, max_length=64, pattern=r'^[a-zA-Z0-9-]+$')


def request_payload(data):
    payload=data.model_dump(mode='json')
    if payload.get('quote_token') is None: payload.pop('quote_token', None)
    return payload


def existing(session, data, user, kind, order_id=None):
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))'), {'id': data.operation_id})
    op = session.get(Saga, data.operation_id)
    if op and (op.kind != kind or (order_id is not None and op.order_id != order_id) or (op.user_id != user['sub'] and op.payload.get('actor') != user['sub']) or op.fingerprint != fingerprint(request_payload(data))):
        raise HTTPException(409, 'operation_id đã được sử dụng')
    return op


def owned(session, order_id, user, lock=False):
    order = session.get(Order, order_id, with_for_update=lock)
    if not order or (user['role'] != 'ADMIN' and order.user_id != user['sub']):
        raise HTTPException(404, 'Không tìm thấy đơn')
    return order


def idle(session, order_id, ignore_kinds=()):
    busy = session.scalar(select(Saga.id).where(Saga.order_id == order_id, Saga.state == 'PENDING', Saga.kind.not_in(ignore_kinds)).limit(1))
    if busy:
        raise HTTPException(409, 'Đơn đang xử lý; vui lòng chờ kết quả thao tác')


def enqueue(session, data, user, kind, order_id, payload):
    op = Saga(id=data.operation_id, user_id=user['sub'], order_id=order_id, kind=kind,
              fingerprint=fingerprint(request_payload(data)), payload=payload)
    session.add(op)
    session.add(Outbox(id=op.id, payload={'operation_id': op.id}))
    session.commit()
    ot=operation_context.set(op.id);kt=business_kind.set(kind)
    try:log('operation_accepted',result=op.state)
    finally:operation_context.reset(ot);business_kind.reset(kt)
    return operation_view(op)


@router.get('/operations/{operation_id}')
def operation(operation_id: str, user=Depends(identity), session=Depends(db)):
    op = session.get(Saga, operation_id)
    if not op or (op.user_id != user['sub'] and user['role'] != 'ADMIN'):
        raise HTTPException(404, 'Không tìm thấy thao tác')
    return operation_view(op)


class Selection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    type_id: str
    quantity: int = Field(gt=0, le=100)


class BookingInput(OperationInput):
    quote_token: str | None = Field(default=None, max_length=100000)
    start_at: datetime
    end_at: datetime
    items: list[Selection] = Field(min_length=1, max_length=30)

    @model_validator(mode='after')
    def unique(self):
        if len({i.type_id for i in self.items}) != len(self.items):
            raise ValueError('Loại thiết bị trùng')
        return self


@router.post('/rentals', status_code=202)
def create_order(data: BookingInput, user=Depends(identity), session=Depends(db)):
    old = existing(session, data, user, 'BOOKING')
    if old:
        return operation_view(old)
    try:
        validate_booking(data.start_at, data.end_at, now())
    except ValueError as error:
        raise HTTPException(422, str(error))
    session.get(User, user['sub'], with_for_update=True)
    if session.scalar(select(Obligation.id).where(Obligation.user_id == user['sub'], Obligation.status == 'UNPAID').limit(1)):
        raise HTTPException(409, 'Vui lòng thanh toán công nợ trước khi tạo đơn mới')
    try:
        quote=read_quote(data.quote_token, settings.internal_token)
        expected=cart_terms(data.start_at,data.end_at,[i.model_dump() for i in data.items])
        if any(quote.get(key)!=value for key,value in expected.items()) or quote.get('expires_at',0)<now().timestamp():
            raise ValueError('Báo giá đã hết hạn hoặc giỏ đã thay đổi. Vui lòng cập nhật và xác nhận lại.')
        rates=quote.get('rates',{})
        if set(rates)!=set(i.type_id for i in data.items) or any(not isinstance(rate,int) or rate<=0 for rate in rates.values()):
            raise ValueError('Báo giá không hợp lệ.')
    except ValueError as error:
        raise HTTPException(409,str(error))
    order = Order(id=uid(), user_id=user['sub'], start_at=data.start_at, end_at=data.end_at)
    session.add(order)
    session.flush()
    return enqueue(session, data, user, 'BOOKING', order.id, {**data.model_dump(mode='json', exclude={'operation_id','quote_token'}),'expected_rates':rates})


def order_view(session, order, is_admin, cache=None):
    items = cache['items'].get(order.id,[]) if cache is not None else session.scalars(select(Item).where(Item.order_id == order.id)).all()
    result = dict(id=order.id, status=order.status, start_at=order.start_at, end_at=order.end_at,
                  total=order.total, daily_total=order.daily_total, payment_url=order.payment_url if order.status == 'PENDING_PAYMENT' else None,
                  refund_status=order.refund_status, created_at=order.created_at,
                  operations=[operation_view(op) for op in (cache['operations'].get(order.id,[])[:5] if cache is not None else session.scalars(select(Saga).where(Saga.order_id == order.id, Saga.state.in_(['PENDING', 'FAILED'])).order_by(Saga.created_at.desc()).limit(5)))],
                  items=[dict(type_id=i.type_id, name=i.name, quantity=i.quantity, daily_rate=i.daily_rate, **({'allocations': i.allocations} if is_admin else {})) for i in items],
                  extensions=[dict(id=e.id, old_end=e.old_end, new_end=e.new_end, amount=e.amount, status=e.status, payment_url=e.payment_url if e.status == 'PENDING_PAYMENT' else None) for e in (cache['extensions'].get(order.id,[]) if cache is not None else session.scalars(select(Extension).where(Extension.order_id == order.id)))])
    if is_admin:
        account=cache['users'][order.user_id] if cache is not None else session.get(User,order.user_id)
        result['customer'] = dict(id=order.user_id, name=account.name, email=account.email)
    return result


def order_batch(session,rows,is_admin):
    orders=[row[0] for row in rows];ids=[o.id for o in orders]
    cache={key:{} for key in ('items','extensions','operations','users')}
    if not ids:return []
    for key,model in [('items',Item),('extensions',Extension),('operations',Saga)]:
        query=select(model).where(model.order_id.in_(ids))
        if model is Saga:
            ranked=select(Saga.id,func.row_number().over(partition_by=Saga.order_id,order_by=(Saga.created_at.desc(),Saga.id)).label('position')).where(Saga.order_id.in_(ids),Saga.state.in_(['PENDING','FAILED'])).subquery()
            query=select(Saga).join(ranked,ranked.c.id==Saga.id).where(ranked.c.position<=5).order_by(Saga.created_at.desc(),Saga.id)
        for row in session.scalars(query):cache[key].setdefault(row.order_id,[]).append(row)
    if is_admin:cache['users']={u.id:u for u in session.scalars(select(User).where(User.id.in_({o.user_id for o in orders})))}
    return [order_view(session,o,is_admin,cache) for o in orders]


def scope_customer(query,model,user,customer_id):
    if user['role']!='ADMIN':
        if customer_id and customer_id!=user['sub']:raise HTTPException(403,'Không đủ quyền xem tài khoản khác.')
        return query.where(model.user_id==user['sub'])
    return query.where(model.user_id==customer_id) if customer_id else query


@router.get('/rentals')
def orders(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=150),status:str|None=None,customer_id:str|None=None,sort_by:str='created_at',sort_order:str='desc',user=Depends(identity),session=Depends(db)):
    query=scope_customer(select(Order),Order,user,customer_id)
    if status:query=query.where(Order.status.in_(status.split(',')))
    if search:query=query.where(or_(Order.id.ilike(search_pattern(search)),select(Item.id).where(Item.order_id==Order.id,Item.name.ilike(search_pattern(search))).exists()))
    query=sorted_query(query,{'created_at':Order.created_at,'start_at':Order.start_at,'end_at':Order.end_at,'total':Order.total,'status':Order.status},sort_by,sort_order,Order.id)
    return paginate(session,query,page,page_size,batch=lambda rows:order_batch(session,rows,user['role']=='ADMIN'))


@router.get('/rentals/{order_id}/history')
def order_history(order_id:str,page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),user=Depends(identity),session=Depends(db)):
    owned(session,order_id,user)
    query=select(Record).where(Record.order_id==order_id).order_by(Record.created_at.desc(),Record.id)
    return paginate(session,query,page,page_size,lambda row:dict(id=row[0].id,kind=row[0].kind,created_at=row[0].created_at,**({'actor':row[0].actor,'detail':row[0].detail} if user['role']=='ADMIN' else {})))


@router.get('/rentals/{order_id}')
def order_detail(order_id: str, user=Depends(identity), session=Depends(db)):
    return order_view(session, owned(session, order_id, user), user['role'] == 'ADMIN')


@router.post('/rentals/{order_id}/cancel', status_code=202)
def cancel_order(order_id: str, data: OperationInput, user=Depends(identity), session=Depends(db)):
    old = existing(session, data, user, 'CANCEL', order_id)
    if old:
        return operation_view(old)
    order = owned(session, order_id, user, True)
    idle(session, order_id, ('BOOKING', 'EXTENSION'))
    if order.status not in ('PENDING_PAYMENT', 'CONFIRMED', 'EXPIRED', 'FAILED'):
        raise HTTPException(409, 'Chỉ hủy trước bàn giao thực tế')
    payments = [order.payment_id] if order.payment_id else []
    payments += list(session.scalars(select(Extension.payment_id).where(Extension.order_id == order.id, Extension.payment_id.is_not(None))))
    order.status, order.refund_status = 'CANCEL_PENDING', 'REFUND_PENDING' if payments else None
    return enqueue(session, data, {'sub': order.user_id}, 'CANCEL', order.id, {'payment_ids': payments, 'actor': user['sub']})


class ExtendInput(OperationInput):
    end_at: datetime


@router.post('/rentals/{order_id}/extensions', status_code=202)
def create_extension(order_id: str, data: ExtendInput, user=Depends(identity), session=Depends(db)):
    old = existing(session, data, user, 'EXTENSION', order_id)
    if old:
        return operation_view(old)
    order = owned(session, order_id, user, True)
    idle(session, order.id)
    if order.status not in ('CONFIRMED', 'HANDED_OVER') or now() >= order.end_at:
        raise HTTPException(409, 'Chỉ yêu cầu gia hạn trước hạn trả')
    if session.scalar(select(Extension.id).where(Extension.order_id == order.id, Extension.status == 'PENDING_PAYMENT').limit(1)):
        raise HTTPException(409, 'Đang có yêu cầu gia hạn')
    try:
        validate_slot(data.end_at)
        amount = days(order.end_at, data.end_at) * order.daily_total
    except ValueError as error:
        raise HTTPException(422, str(error))
    e = Extension(id=uid(), order_id=order.id, old_end=order.end_at, new_end=data.end_at, amount=amount)
    session.add(e)
    session.flush()
    return enqueue(session, data, {'sub': order.user_id}, 'EXTENSION', order.id, {'extension_id': e.id, 'end_at': data.end_at.isoformat(), 'actor': user['sub']})


class HandoverInput(OperationInput):
    unit_codes: list[str] = Field(min_length=1)
    end_at: datetime | None = None


def no_pending_extension(session, order_id):
    if session.scalar(select(Extension.id).where(Extension.order_id == order_id, Extension.status == 'PENDING_PAYMENT').limit(1)):
        raise HTTPException(409, 'Cần hoàn tất hoặc chờ hết hạn yêu cầu gia hạn')


@router.post('/admin/rentals/{order_id}/handover', status_code=202)
def handover_order(order_id: str, data: HandoverInput, user=Depends(admin), session=Depends(db)):
    old = existing(session, data, user, 'HANDOVER', order_id)
    if old:
        return operation_view(old)
    order = owned(session, order_id, user, True)
    idle(session, order.id)
    no_pending_extension(session, order.id)
    if order.status != 'CONFIRMED' or now() < order.start_at:
        raise HTTPException(409, 'Đơn phải xác nhận và đã đến giờ nhận')
    if data.end_at:
        try:
            validate_slot(data.end_at)
        except ValueError as error:
            raise HTTPException(422, str(error))
        if data.end_at < order.end_at or data.end_at <= now():
            raise HTTPException(422, 'Hạn trả mới không hợp lệ')
    order.status = 'HANDOVER_PENDING'
    return enqueue(session, data, user, 'HANDOVER', order.id, {'unit_codes': data.unit_codes, 'end_at': data.end_at.isoformat() if data.end_at else None, 'actor': user['sub']})


class ReplaceInput(OperationInput):
    old_unit_id: str
    new_unit_id: str
    note: str = Field(min_length=3, max_length=2000)


@router.post('/admin/rentals/{order_id}/replace', status_code=202)
def replace_order(order_id: str, data: ReplaceInput, user=Depends(admin), session=Depends(db)):
    old = existing(session, data, user, 'REPLACE', order_id)
    if old:
        return operation_view(old)
    order = owned(session, order_id, user, True)
    idle(session, order.id)
    no_pending_extension(session, order.id)
    if order.status != 'CONFIRMED':
        raise HTTPException(409, 'Chỉ thay trước bàn giao')
    order.status = 'REPLACE_PENDING'
    return enqueue(session, data, user, 'REPLACE', order.id, {**data.model_dump(exclude={'operation_id'}), 'actor': user['sub']})


class ReturnItem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    unit_id: str
    condition: str = Field(pattern=r'^(NORMAL|DAMAGED|LOST)$')
    note: str = Field(default='', max_length=2000)
    evidence_ids: list[str] = Field(default_factory=list)


class ReturnInput(OperationInput):
    items: list[ReturnItem] = Field(min_length=1)


@router.post('/admin/rentals/{order_id}/return', status_code=202)
def return_order(order_id: str, data: ReturnInput, user=Depends(admin), session=Depends(db)):
    old = existing(session, data, user, 'RETURN', order_id)
    if old:
        return operation_view(old)
    order = owned(session, order_id, user, True)
    idle(session, order.id)
    no_pending_extension(session, order.id)
    if order.status != 'HANDED_OVER':
        raise HTTPException(409, 'Đơn chưa bàn giao hoặc đã trả')
    allocation_ids = sorted(a['unit_id'] for i in session.scalars(select(Item).where(Item.order_id == order.id)) for a in i.allocations)
    if sorted(i.unit_id for i in data.items) != allocation_ids:
        raise HTTPException(422, 'Phải ghi nhận toàn bộ thiết bị đúng một lần')
    for item in data.items:
        if item.condition != 'NORMAL':
            images = session.scalars(select(Evidence).where(Evidence.id.in_(item.evidence_ids), Evidence.order_id == order.id, Evidence.unit_id == item.unit_id)).all()
            if not item.note.strip() or len({e.id for e in images}) < 2:
                raise HTTPException(422, 'Hỏng/mất cần ghi chú và ít nhất hai ảnh bằng chứng riêng biệt')
    order.status = 'RETURN_PENDING'
    # Fee stops at the accepted admin confirmation, independent of remote retry duration.
    payload = {'actor': user['sub'], 'actual_at': now().isoformat(),
               'items': [i.model_dump(exclude={'evidence_ids'}) for i in data.items],
               'evidence': {i.unit_id: i.evidence_ids for i in data.items}}
    # Customer id owns the financial operation; actor is captured separately.
    return enqueue(session, data, {'sub': order.user_id}, 'RETURN', order.id, payload)


@router.post('/admin/rentals/{order_id}/evidence', status_code=201)
async def upload_evidence(order_id: str, unit_id: str, file: UploadFile = File(...), user=Depends(admin), session=Depends(db)):
    order = owned(session, order_id, user)
    ids = {a['unit_id'] for i in session.scalars(select(Item).where(Item.order_id == order.id)) for a in i.allocations}
    if unit_id not in ids or order.status != 'HANDED_OVER':
        raise HTTPException(409, 'Thiết bị không thuộc đơn đang thuê')
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, 'Ảnh tối đa 5 MB')
    try:
        image = Image.open(io.BytesIO(content), formats=['JPEG', 'PNG', 'WEBP'])
        image.verify()
        if image.format not in ('JPEG', 'PNG', 'WEBP'):
            raise ValueError()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, 'Chỉ chấp nhận ảnh JPEG, PNG, WEBP hợp lệ')
    evidence_id = uid()
    content_hash = hashlib.sha256(content).hexdigest()
    if session.scalar(select(Evidence.id).where(Evidence.order_id == order.id, Evidence.unit_id == unit_id, Evidence.content_hash == content_hash)):
        raise HTTPException(409, 'Ảnh này đã được tải lên cho thiết bị; cần ảnh bằng chứng khác')
    path = Path(settings.evidence_path)
    path.mkdir(parents=True, exist_ok=True)
    filename = evidence_id + '.image'
    (path / filename).write_bytes(content)
    mime = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp'}[image.format]
    session.add(Evidence(id=evidence_id, order_id=order.id, unit_id=unit_id, actor=user['sub'], filename=filename, mime=mime, content_hash=content_hash))
    session.commit()
    return {'id': evidence_id}


@router.get('/evidence/{evidence_id}')
def evidence(evidence_id: str, user=Depends(identity), session=Depends(db)):
    e = session.get(Evidence, evidence_id)
    if not e:
        raise HTTPException(404)
    owned(session, e.order_id, user)
    return FileResponse(Path(settings.evidence_path) / e.filename, media_type=e.mime, headers={'Cache-Control': 'private, no-store'})


@router.get('/debts')
def debts(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=150),status:str|None=None,kind:str|None=None,customer_id:str|None=None,sort_by:str='id',sort_order:str='asc',user=Depends(identity),session=Depends(db)):
    query=scope_customer(select(Obligation),Obligation,user,customer_id)
    if search:query=query.where(or_(Obligation.id.ilike(search_pattern(search)),Obligation.order_id.ilike(search_pattern(search))))
    if status:query=query.where(Obligation.status==status)
    if kind:query=query.where(Obligation.kind==kind)
    query=sorted_query(query,{'id':Obligation.id,'amount':Obligation.amount,'status':Obligation.status,'kind':Obligation.kind},sort_by,sort_order,Obligation.id)
    result=paginate(session,query,page,page_size,lambda row:dict(id=row[0].id,order_id=row[0].order_id,kind=row[0].kind,amount=row[0].amount,status=row[0].status,**({'detail':row[0].detail,'user_id':row[0].user_id} if user['role']=='ADMIN' else {})))
    from sqlalchemy import func
    result['outstanding']=session.scalar(scope_customer(select(func.coalesce(func.sum(Obligation.amount),0)).where(Obligation.status=='UNPAID'),Obligation,user,customer_id))
    return result


@router.post('/debts/pay', status_code=202)
def pay_debts(data: OperationInput, user=Depends(identity), session=Depends(db)):
    old = existing(session, data, user, 'DEBT')
    if old:
        return operation_view(old)
    session.get(User, user['sub'], with_for_update=True)
    debts = session.scalars(select(Obligation).where(Obligation.user_id == user['sub'], Obligation.status == 'UNPAID').with_for_update()).all()
    if not debts:
        raise HTTPException(409, 'Không có công nợ')
    if any(d.batch_id for d in debts):
        raise HTTPException(409, 'Công nợ đã có phiên thanh toán đang hoạt động')
    for d in debts:
        d.batch_id = data.operation_id
    return enqueue(session, data, user, 'DEBT', None, {'amount': sum(d.amount for d in debts), 'expires_at': (now() + timedelta(minutes=10)).isoformat()})


@router.get('/receipts')
def receipts(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=150),customer_id:str|None=None,sort_by:str='created_at',sort_order:str='desc',user=Depends(identity),session=Depends(db)):
    query=scope_customer(select(Receipt),Receipt,user,customer_id)
    if search:query=query.where(Receipt.id.ilike(search_pattern(search)))
    query=sorted_query(query,{'created_at':Receipt.created_at,'id':Receipt.id},sort_by,sort_order,Receipt.id)
    return paginate(session,query,page,page_size,lambda row:dict(id=row[0].id,created_at=row[0].created_at,snapshot=row[0].snapshot))


@router.get('/receipts/{receipt_id}/pdf')
def receipt_pdf(receipt_id: str, user=Depends(identity), session=Depends(db)):
    r = session.get(Receipt, receipt_id)
    if not r or (r.user_id != user['sub'] and user['role'] != 'ADMIN'):
        raise HTTPException(404)
    # Render only stored snapshot. PDF generation never updates receipt data.
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    font = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    if Path(font).exists() and 'VN' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('VN', font))
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, invariant=1)
    pdf.setFont('VN' if Path(font).exists() else 'Helvetica', 11)
    lines = ['CHỨNG TỪ THANH TOÁN', f'Số: {r.id}', f'Khách hàng: {r.snapshot["customer"]}',
             f'Email: {r.snapshot["email"]}', f'Giao dịch: {r.payment_id}',
             f'Loại: {r.snapshot["kind"]}', f'Số tiền: {r.snapshot["amount"]:,} VND',
             f'Xác minh: {r.snapshot["verified_at"]}', r.snapshot['notice']]
    y = 790
    for line in lines:
        pdf.drawString(40, y, line)
        y -= 26
    for item in r.snapshot.get('content', []):
        if y < 60:
            pdf.showPage()
            pdf.setFont('VN' if Path(font).exists() else 'Helvetica', 11)
            y = 790
        label = f'{item.get("name", item.get("kind", ""))}: {item.get("quantity", "")} {item.get("daily_rate", item.get("amount", ""))} VND'
        pdf.drawString(40, y, label[:100])
        y -= 24
    pdf.save()
    return Response(buffer.getvalue(), media_type='application/pdf', headers={'Content-Disposition': f'attachment; filename="receipt-{r.id}.pdf"', 'Cache-Control': 'private, no-store'})


class PaymentEvent(BaseModel):
    event_id: str = Field(max_length=100)
    payment_id: str
    reference: str
    kind: str


@router.post('/internal/payment-events', dependencies=[Depends(internal)])
def payment_event(data: PaymentEvent, session=Depends(db)):
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))'), {'id': data.event_id})
    old = session.get(Saga, data.event_id)
    if old:
        return {'accepted': True}
    if data.kind == 'RENTAL':
        order = session.get(Order, data.reference, with_for_update=True)
        user_id, order_id = (order.user_id, order.id) if order else (None, None)
    elif data.kind == 'EXTENSION':
        ext = session.get(Extension, data.reference)
        order = session.get(Order, ext.order_id, with_for_update=True) if ext else None
        user_id, order_id = (order.user_id, order.id) if order else (None, None)
    else:
        batch = session.get(Saga, data.reference)
        user_id, order_id = (batch.user_id, None) if batch else (None, None)
    if not user_id:
        raise HTTPException(409, 'Reference not found; retry delivery')
    session.add(Saga(id=data.event_id, user_id=user_id, order_id=order_id, kind='PAYMENT', fingerprint=fingerprint(data.model_dump()), payload=data.model_dump()))
    session.add(Outbox(id=data.event_id, payload=data.model_dump()))
    session.commit()
    return {'accepted': True}


@router.get('/admin/dashboard', dependencies=[Depends(admin)])
def dashboard(session=Depends(db)):
    from sqlalchemy import func
    return dict(orders=[dict(status=s, count=c) for s, c in session.execute(select(Order.status, func.count()).group_by(Order.status))],
                outstanding=session.scalar(select(func.coalesce(func.sum(Obligation.amount), 0)).where(Obligation.status == 'UNPAID')),
                pending_operations=session.scalar(select(func.count()).select_from(Saga).where(Saga.state == 'PENDING')))


@router.get('/admin/operations',dependencies=[Depends(admin)])
def admin_operations(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=150),status:str|None=None,kind:str|None=None,sort_by:str='created_at',sort_order:str='desc',session=Depends(db)):
    query=select(Saga)
    if search:query=query.where(or_(Saga.id.ilike(search_pattern(search)),Saga.order_id.ilike(search_pattern(search))))
    if status:query=query.where(Saga.state==status)
    if kind:query=query.where(Saga.kind==kind)
    query=sorted_query(query,{'created_at':Saga.created_at,'updated_at':Saga.updated_at,'attempts':Saga.attempts,'state':Saga.state},sort_by,sort_order,Saga.id)
    return paginate(session,query,page,page_size,lambda row:diagnostic_view(row[0]))


@router.get('/admin/operations/{operation_id}',dependencies=[Depends(admin)])
def admin_operation_detail(operation_id:str,session=Depends(db)):
    op=session.get(Saga,operation_id)
    if not op:raise HTTPException(404,'Không tìm thấy thao tác.')
    result=diagnostic_view(op)
    if op.order_id:
        order=session.get(Order,op.order_id)
        result['compensation']=order.refund_status if order else None
    return result
