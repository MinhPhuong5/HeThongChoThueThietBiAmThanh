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
from common.observability import worker_alive,log
from app.models import Payment, Transaction, Event, Refund
from app.gateway import gateway_api, payment_url, verify
from app.manual_refunds import router as manual_router,create_obligation,view as refund_view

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
        create_obligation(session,payment,session.get(Transaction,transaction_id),key,reason='OVERPAYMENT')
    else:
        payment.status = 'PAID'
        key = hashlib.sha256(('paid:' + payment.id).encode()).hexdigest()
        session.add(Event(id=key, payment_id=payment.id, payload={'event_id': key, 'payment_id': payment.id, 'reference': payment.reference, 'kind': payment.kind}))
    return True


def outbox_batch(session,stamp):
    due=select(Event).where(~Event.delivered,Event.next_attempt<=stamp)
    # Reserve space for both new events and the oldest outstanding work. A large
    # backlog of invalid/unavailable legacy deliveries must not hide new events.
    fresh=list(session.scalars(due.where(Event.attempts==0).order_by(Event.created_at.desc(),Event.id.desc()).limit(20)))
    older=list(session.scalars(due.where(Event.id.not_in([e.id for e in fresh])).order_by(Event.next_attempt,Event.created_at,Event.id).limit(30-len(fresh))))
    return [(e.id,e.payload) for e in fresh+older]


def tick():
    with Session() as session:
        events = outbox_batch(session,now())
        pending = [p.id for p in session.scalars(select(Payment).where(Payment.status == 'PENDING', Payment.created_at < now() - timedelta(minutes=2)).limit(10))]
    for event_id, payload in events:
        try:
            call('rental','POST','/internal/refund-events' if payload.get('event_type')=='REFUND_UPDATED' else '/internal/payment-events',payload)
            with Session.begin() as session:
                session.get(Event, event_id).delivered = True
        except Exception:
            with Session.begin() as session:
                event=session.get(Event,event_id,with_for_update=True)
                if event and not event.delivered:
                    event.attempts+=1;event.next_attempt=now()+timedelta(seconds=min(120,2**min(event.attempts,7)))
    enrich_refund_customers()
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


def reconcile_refund(refund_id):
    # Compatibility hook only: automatic gateway refund/query has been disabled.
    # Legacy unknown requests remain blocked for explicit external investigation.
    return None


def enrich_refund_customers():
    with Session() as session:
        ids=list(session.scalars(select(Refund.customer_id).where(Refund.customer_name=='',Refund.customer_id.is_not(None)).distinct().limit(100)))
    if not ids:return
    try:profiles=call('rental','POST','/internal/refund-customer-profiles',{'ids':ids})['items']
    except Exception:return
    with Session.begin() as session:
        for profile in profiles:
            for row in session.scalars(select(Refund).where(Refund.customer_id==profile['id'],Refund.customer_name=='').with_for_update()):
                row.customer_name=profile['name'];row.customer_email=profile['email']


def worker():
    worker_alive()
    while not stop.wait(15):
        try:
            tick();worker_alive()
        except Exception:
            log('payment_worker_retry',error_code='EVENT_DELIVERY_RETRY')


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
app.include_router(manual_router)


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
    rental_id: str | None = Field(default=None,max_length=100)
    reason: str = Field(default='SAGA_COMPENSATION',pattern=r'^(CANCELLATION|SAGA_COMPENSATION|EXPIRED_RESERVATION)$')
    customer_name: str = Field(default='',max_length=150)
    customer_email: str = Field(default='',max_length=254)
    operation_id: str = Field(min_length=8, max_length=100)
    payment_id: str


@app.post('/internal/refunds', dependencies=[Depends(internal)])
def refund(data: RefundInput, session=Depends(db)):
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))'), {'id': data.operation_id})
    r = session.get(Refund, data.operation_id)
    if r:
        if r.payment_id != data.payment_id:
            raise HTTPException(409, 'Conflicting operation')
        return {'id':r.id,'status':r.status,'method':r.method,'amount':r.amount}
    p = session.get(Payment, data.payment_id, with_for_update=True)
    if not p or p.status != 'PAID':
        raise HTTPException(409, 'Chưa xác minh thanh toán')
    t = session.scalar(select(Transaction).where(Transaction.payment_id == p.id).order_by(Transaction.created_at,Transaction.id).limit(1))
    if not t:raise HTTPException(409,'Chưa có giao dịch thu tiền đã xác minh.')
    r=create_obligation(session,p,t,data.operation_id,reason=data.reason,rental_id=data.rental_id,customer_name=data.customer_name,customer_email=data.customer_email)
    session.commit()
    return {'id':r.id,'status':r.status,'method':r.method,'amount':r.amount}



@app.get('/internal/refunds/{refund_id}', dependencies=[Depends(internal)])
def refund_status(refund_id: str, session=Depends(db)):
    r = session.get(Refund, refund_id)
    if not r:
        raise HTTPException(404, 'Refund not found')
    return dict(id=r.id, status=r.status, amount=r.amount)


@app.get('/admin/payments', dependencies=[Depends(admin)])
def admin_payments(session=Depends(db)):
    return [dict(id=p.id, reference=p.reference, kind=p.kind, amount=p.amount, status=p.status, created_at=p.created_at) for p in session.scalars(select(Payment).order_by(Payment.created_at.desc()).limit(300))]
