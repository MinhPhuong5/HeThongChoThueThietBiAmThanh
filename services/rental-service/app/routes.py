import io
import hashlib
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, model_validator
from reportlab.pdfgen import canvas
from sqlalchemy import select, text
from common.policy import days, validate_booking, validate_slot
from common.runtime import admin, db, fingerprint, identity, internal, now, settings
from app.models import Evidence, Extension, Item, Obligation, Order, Outbox, Receipt, Record, Saga, User, uid

router = APIRouter()


class OperationInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    operation_id: str = Field(min_length=8, max_length=64, pattern=r'^[a-zA-Z0-9-]+$')


def operation_view(op):
    # Never expose remote allocation payloads, physical codes or unit UUIDs.
    return dict(operation_id=op.id, order_id=op.order_id, kind=op.kind, state=op.state, step=op.step,
                attempts=op.attempts, error=op.error,
                result={k: v for k, v in (op.result or {}).items() if k in ('order_id', 'extension_id', 'id', 'url', 'status')})


def existing(session, data, user, kind, order_id=None):
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))'), {'id': data.operation_id})
    op = session.get(Saga, data.operation_id)
    if op and (op.kind != kind or (order_id is not None and op.order_id != order_id) or (op.user_id != user['sub'] and op.payload.get('actor') != user['sub']) or op.fingerprint != fingerprint(data.model_dump(mode='json'))):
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
              fingerprint=fingerprint(data.model_dump(mode='json')), payload=payload)
    session.add(op)
    session.add(Outbox(id=op.id, payload={'operation_id': op.id}))
    session.commit()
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
    order = Order(id=uid(), user_id=user['sub'], start_at=data.start_at, end_at=data.end_at)
    session.add(order)
    session.flush()
    return enqueue(session, data, user, 'BOOKING', order.id, data.model_dump(mode='json', exclude={'operation_id'}))


def order_view(session, order, is_admin):
    items = session.scalars(select(Item).where(Item.order_id == order.id)).all()
    result = dict(id=order.id, status=order.status, start_at=order.start_at, end_at=order.end_at,
                  total=order.total, daily_total=order.daily_total, payment_url=order.payment_url if order.status == 'PENDING_PAYMENT' else None,
                  refund_status=order.refund_status, created_at=order.created_at,
                  operations=[operation_view(op) for op in session.scalars(select(Saga).where(Saga.order_id == order.id, Saga.state.in_(['PENDING', 'FAILED'])).order_by(Saga.created_at.desc()).limit(5))],
                  items=[dict(type_id=i.type_id, name=i.name, quantity=i.quantity, daily_rate=i.daily_rate, **({'allocations': i.allocations} if is_admin else {})) for i in items],
                  extensions=[dict(id=e.id, old_end=e.old_end, new_end=e.new_end, amount=e.amount, status=e.status, payment_url=e.payment_url if e.status == 'PENDING_PAYMENT' else None) for e in session.scalars(select(Extension).where(Extension.order_id == order.id))])
    if is_admin:
        result['customer'] = dict(id=order.user_id, name=session.get(User, order.user_id).name, email=session.get(User, order.user_id).email)
        result['records'] = [dict(kind=r.kind, actor=r.actor, detail=r.detail, created_at=r.created_at) for r in session.scalars(select(Record).where(Record.order_id == order.id).order_by(Record.created_at))]
    return result


@router.get('/rentals')
def orders(user=Depends(identity), session=Depends(db)):
    query = select(Order).order_by(Order.created_at.desc()).limit(200)
    if user['role'] != 'ADMIN':
        query = query.where(Order.user_id == user['sub'])
    return [order_view(session, o, user['role'] == 'ADMIN') for o in session.scalars(query)]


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
def debts(user=Depends(identity), session=Depends(db)):
    query = select(Obligation).order_by(Obligation.id)
    if user['role'] != 'ADMIN':
        query = query.where(Obligation.user_id == user['sub'])
    return [dict(id=d.id, order_id=d.order_id, kind=d.kind, amount=d.amount, status=d.status,
                 **({'detail': d.detail, 'user_id': d.user_id} if user['role'] == 'ADMIN' else {})) for d in session.scalars(query)]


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
def receipts(user=Depends(identity), session=Depends(db)):
    query = select(Receipt).order_by(Receipt.created_at.desc())
    if user['role'] != 'ADMIN':
        query = query.where(Receipt.user_id == user['sub'])
    return [dict(id=r.id, created_at=r.created_at, snapshot=r.snapshot) for r in session.scalars(query)]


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


@router.get('/admin/operations', dependencies=[Depends(admin)])
def admin_operations(session=Depends(db)):
    return [operation_view(o) for o in session.scalars(select(Saga).order_by(Saga.created_at.desc()).limit(200))]
