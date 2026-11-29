import hashlib
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from common.runtime import Session, admin, db, fingerprint, internal, now, settings
from common.http import call
from app.models import Payment, Transaction, Event, Refund
from app.gateway import gateway_api, payment_url, verify

stop = threading.Event()


def record_verified(session, payment, params):
    transaction_id = params['vnp_TransactionNo']
    existing = session.get(Transaction, transaction_id)
    if existing:
        return False
    duplicate = payment.status == 'PAID'
    session.add(Transaction(id=transaction_id, payment_id=payment.id, amount=payment.amount, pay_date=params.get('vnp_PayDate', '')))
    session.flush()
    if duplicate:
        key = 'surplus-' + transaction_id
        session.add(Refund(id=key, payment_id=payment.id, transaction_id=transaction_id, amount=payment.amount, gateway_request_id=uuid.uuid4().hex))
    else:
        payment.status = 'PAID'
        key = hashlib.sha256(('paid:' + payment.id).encode()).hexdigest()
        session.add(Event(id=key, payment_id=payment.id, payload={'event_id': key, 'payment_id': payment.id, 'reference': payment.reference, 'kind': payment.kind}))
    return True


def tick():
    with Session() as session:
        events = [(e.id, e.payload) for e in session.scalars(select(Event).where(~Event.delivered).limit(30))]
        refunds = [r.id for r in session.scalars(select(Refund).where(Refund.status.in_(['PENDING', 'UNKNOWN', 'PROCESSING'])).limit(10))]
        pending = [p.id for p in session.scalars(select(Payment).where(Payment.status == 'PENDING', Payment.created_at < now() - timedelta(minutes=2)).limit(10))]
    for event_id, payload in events:
        try:
            call('rental', 'POST', '/internal/payment-events', payload)
            with Session.begin() as session:
                session.get(Event, event_id).delivered = True
        except Exception:
            pass
    if not settings.vnpay_hash_secret or not settings.gateway_network_enabled:
        return
    for payment_id in pending:
        try:
            with Session() as session:
                p = session.get(Payment, payment_id)
                session.expunge(p)
            data = gateway_api(p)
            if data.get('vnp_ResponseCode') == '00' and data.get('vnp_TransactionStatus') == '00':
                with Session.begin() as session:
                    payment = session.get(Payment, payment_id, with_for_update=True)
                    record_verified(session, payment, data)
        except Exception:
            pass
    for refund_id in refunds:
        reconcile_refund(refund_id)


def reconcile_refund(refund_id):
    # A session-level advisory lock survives commits, but is released on process death.
    from common.runtime import engine
    with engine.connect() as lock:
        acquired = lock.scalar(text('SELECT pg_try_advisory_lock(hashtextextended(:id, 0))'), {'id': refund_id})
        lock.commit()
        if not acquired:
            return
        try:
            with Session.begin() as session:
                r = session.get(Refund, refund_id, with_for_update=True)
                if r.status not in ('PENDING', 'UNKNOWN', 'PROCESSING'):
                    return
                p, t = session.get(Payment, r.payment_id), session.get(Transaction, r.transaction_id)
                uncertain = r.status != 'PENDING'
                r.status = 'UNKNOWN'  # durable before remote call; never blind resend after timeout.
                session.flush()
                for entity in (r, p, t):
                    session.expunge(entity)
            data = gateway_api(p) if uncertain else gateway_api(p, t, r)
            transaction_type = data.get('vnp_TransactionType')
            status = data.get('vnp_TransactionStatus')
            verified = data.get('vnp_ResponseCode') == '00' and transaction_type in ('02', '03')
            with Session.begin() as session:
                saved = session.get(Refund, refund_id, with_for_update=True)
                saved.detail = {k: v for k, v in data.items() if k != 'vnp_SecureHash'}
                if verified and status == '00':
                    saved.status = 'REFUNDED'
                elif verified and status in ('05', '06'):
                    saved.status = 'PROCESSING'
                else:
                    saved.status = 'UNKNOWN'
        except Exception:
            # UNKNOWN remains durable for reconciliation, not a claim of failure/success.
            pass
        finally:
            lock.execute(text('SELECT pg_advisory_unlock(hashtextextended(:id, 0))'), {'id': refund_id})
            lock.commit()


def worker():
    while not stop.wait(15):
        try:
            tick()
        except Exception:
            print('payment-reconciliation: retry scheduled', flush=True)


@asynccontextmanager
async def lifespan(app):
    stop.clear()
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join(timeout=2)

app = FastAPI(title='Payment Service', lifespan=lifespan)
from common.observability import RequestMetrics,router as metrics_router
app.add_middleware(RequestMetrics)
app.include_router(metrics_router)


@app.get('/health')
def health(session=Depends(db)):
    session.execute(text('SELECT 1'))
    return {'status': 'ok', 'service': 'payment'}


class PaymentInput(BaseModel):
    operation_id: str = Field(min_length=8, max_length=100)
    reference: str = Field(max_length=100)
    kind: str = Field(pattern=r'^(RENTAL|EXTENSION|DEBT)$')
    user_id: str
    amount: int = Field(gt=0, le=1_000_000_000_000)
    expires_at: datetime


@app.post('/internal/payments', dependencies=[Depends(internal)])
def create_payment(data: PaymentInput, session=Depends(db)):
    body = data.model_dump(mode='json')
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))'), {'id': data.operation_id})
    existing = session.get(Payment, data.operation_id)
    if existing:
        if existing.fingerprint != fingerprint(body):
            raise HTTPException(409, 'operation_id đã dùng với dữ liệu khác')
        return dict(id=existing.id, url=existing.url, status=existing.status)
    if data.expires_at.tzinfo is None or data.expires_at <= now():
        raise HTTPException(409, 'Phiên đã hết hạn')
    try:
        url = payment_url(data.operation_id, data.amount, data.expires_at)
    except ValueError as error:
        raise HTTPException(503, str(error))
    p = Payment(id=data.operation_id, reference=data.reference, kind=data.kind, user_id=data.user_id,
                amount=data.amount, expires_at=data.expires_at, fingerprint=fingerprint(body), url=url)
    session.add(p)
    session.commit()
    return dict(id=p.id, url=p.url, status=p.status)


@app.get('/internal/payments/{payment_id}', dependencies=[Depends(internal)])
def payment_status(payment_id: str, session=Depends(db)):
    p = session.get(Payment, payment_id)
    if not p:
        raise HTTPException(404, 'Payment not found')
    return dict(id=p.id, reference=p.reference, kind=p.kind, user_id=p.user_id, amount=p.amount, status=p.status, expires_at=p.expires_at.isoformat())


@app.get('/vnpay/ipn')
def ipn(request: Request, session=Depends(db)):
    pairs = list(request.query_params.multi_items())
    if len(pairs) != len({k for k, _ in pairs}):
        return {'RspCode': '97', 'Message': 'Duplicate parameter'}
    params = dict(pairs)
    if not verify(params) or params.get('vnp_TmnCode') != settings.vnpay_tmn_code:
        return {'RspCode': '97', 'Message': 'Invalid signature'}
    p = session.get(Payment, params.get('vnp_TxnRef', ''), with_for_update=True)
    if not p:
        return {'RspCode': '01', 'Message': 'Order not found'}
    if params.get('vnp_Amount') != str(p.amount * 100):
        return {'RspCode': '04', 'Message': 'Invalid amount'}
    if params.get('vnp_ResponseCode') != '00' or params.get('vnp_TransactionStatus') != '00':
        return {'RspCode': '00', 'Message': 'Acknowledged; not paid'}
    if not params.get('vnp_TransactionNo', '').isdigit():
        return {'RspCode': '99', 'Message': 'Invalid transaction'}
    changed = record_verified(session, p, params)
    session.commit()
    return {'RspCode': '00' if changed else '02', 'Message': 'Confirmed' if changed else 'Already confirmed'}


class RefundInput(BaseModel):
    operation_id: str = Field(min_length=8, max_length=100)
    payment_id: str


@app.post('/internal/refunds', dependencies=[Depends(internal)])
def refund(data: RefundInput, session=Depends(db)):
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))'), {'id': data.operation_id})
    r = session.get(Refund, data.operation_id)
    if r:
        if r.payment_id != data.payment_id:
            raise HTTPException(409, 'Conflicting operation')
        return {'id': r.id, 'status': r.status}
    p = session.get(Payment, data.payment_id, with_for_update=True)
    if not p or p.status != 'PAID':
        raise HTTPException(409, 'Chưa xác minh thanh toán')
    t = session.scalar(select(Transaction).where(Transaction.payment_id == p.id).order_by(Transaction.created_at).limit(1))
    existing = session.scalar(select(Refund).where(Refund.transaction_id == t.id))
    if existing:
        return {'id': existing.id, 'status': existing.status}
    r = Refund(id=data.operation_id, payment_id=p.id, transaction_id=t.id, amount=p.amount, gateway_request_id=uuid.uuid4().hex)
    session.add(r)
    session.commit()
    return {'id': r.id, 'status': r.status}


@app.get('/internal/refunds/{refund_id}', dependencies=[Depends(internal)])
def refund_status(refund_id: str, session=Depends(db)):
    r = session.get(Refund, refund_id)
    if not r:
        raise HTTPException(404, 'Refund not found')
    return dict(id=r.id, status=r.status, amount=r.amount)


@app.get('/admin/payments', dependencies=[Depends(admin)])
def admin_payments(session=Depends(db)):
    return [dict(id=p.id, reference=p.reference, kind=p.kind, amount=p.amount, status=p.status, created_at=p.created_at) for p in session.scalars(select(Payment).order_by(Payment.created_at.desc()).limit(300))]


@app.get('/admin/refunds', dependencies=[Depends(admin)])
def admin_refunds(session=Depends(db)):
    return [dict(id=r.id, payment_id=r.payment_id, amount=r.amount, status=r.status, detail=r.detail) for r in session.scalars(select(Refund).order_by(Refund.created_at.desc()).limit(300))]
