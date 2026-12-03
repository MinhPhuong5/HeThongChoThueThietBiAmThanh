"""Durable orchestration. Remote actions are idempotent; no HTTP inside a DB transaction."""
import threading
import time
from common.observability import request_id as request_context,operation_id as operation_context,business_kind,worker_alive,log
from datetime import datetime, timedelta
import httpx
from sqlalchemy import select, text
from common.http import call
from common.policy import days, late_fee
from common.runtime import Session, engine, now
from app.models import Extension, Item, Obligation, Order, Outbox, Receipt, Record, Saga, User

stop = threading.Event()


def patch(operation_id, **fields):
    with Session.begin() as session:
        op = session.get(Saga, operation_id, with_for_update=True)
        if op.kind not in ('PAYMENT','DEBT') and any(k in fields for k in ('step','state')):
            op.step_history=[*op.step_history,dict(step=op.step,state=op.state,at=now().isoformat())][-100:]
        for key, value in fields.items():
            setattr(op, key, value)


def complete(operation_id, result=None):
    patch(operation_id, state='COMPLETED', result=result or {}, error=None)


def receipt(session, payment, user_id, content):
    if not session.scalar(select(Receipt).where(Receipt.payment_id == payment['id'])):
        account = session.get(User, user_id)
        session.add(Receipt(user_id=user_id, payment_id=payment['id'], snapshot={
            'payment_id': payment['id'], 'kind': payment['kind'], 'amount': payment['amount'],
            'customer': account.name, 'email': account.email, 'verified_at': now().isoformat(), 'content': content,
            'notice': 'Chứng từ thanh toán; không phải hóa đơn VAT điện tử.'}))


def get(operation_id):
    with Session() as session:
        op = session.get(Saga, operation_id)
        session.expunge(op)
        return op


def booking(op):
    p = op.payload
    with Session() as session:
        cancelled = session.get(Order, op.order_id).status in ('CANCEL_PENDING', 'CANCELLED')
    if cancelled:
        complete(op.id, {'order_id': op.order_id})
        return
    if op.step == 'START':
        result = call('equipment', 'POST', '/internal/holds', dict(operation_id=op.id + '-hold', order_id=op.order_id,
                      start_at=p['start_at'], end_at=p['end_at'], items=p['items'], expected_rates=p.get('expected_rates')))
        with Session.begin() as session:
            order = session.get(Order, op.order_id, with_for_update=True)
            if not order.group_id:
                order.group_id = result['group_id']
                order.daily_total = sum(i['daily_rate'] * i['quantity'] for i in result['items'])
                order.total = order.daily_total * days(order.start_at, order.end_at)
                for item in result['items']:
                    session.add(Item(order_id=order.id, **item, allocations=[u for u in result['allocations'] if u['type_id'] == item['type_id']]))
            saved = session.get(Saga, op.id)
            saved.step_history=[*saved.step_history,dict(step='START',state='COMPLETED',at=now().isoformat())]
            saved.step, saved.result = 'ALLOCATED', result
        op = get(op.id)
    if op.step == 'ALLOCATED':
        with Session() as session:
            order = session.get(Order, op.order_id)
            amount = order.total
            cancelled = order.status in ('CANCEL_PENDING', 'CANCELLED')
        if cancelled:
            complete(op.id, {'order_id': op.order_id})
            return
        payment = call('payment', 'POST', '/internal/payments', dict(operation_id=op.id + '-pay', reference=op.order_id,
                       kind='RENTAL', user_id=op.user_id, amount=amount, expires_at=op.result['expires_at']))
        with Session.begin() as session:
            order = session.get(Order, op.order_id, with_for_update=True)
            order.payment_id, order.payment_url = payment['id'], payment['url']
        complete(op.id, {'order_id': op.order_id})


def extension(op):
    with Session() as session:
        cancelled = session.get(Order, op.order_id).status in ('CANCEL_PENDING', 'CANCELLED')
    if cancelled:
        with Session.begin() as session:
            session.get(Extension, op.payload['extension_id']).status = 'FAILED'
        complete(op.id)
        return
    if op.step == 'START':
        result = call('equipment', 'POST', f'/internal/orders/{op.order_id}/extend', {'operation_id': op.id + '-hold', 'end_at': op.payload['end_at']})
        with Session.begin() as session:
            e = session.get(Extension, op.payload['extension_id'], with_for_update=True)
            e.group_id = result['group_id']
            saved = session.get(Saga, op.id)
            saved.step_history=[*saved.step_history,dict(step='START',state='COMPLETED',at=now().isoformat())]
            saved.step, saved.result = 'ALLOCATED', result
        op = get(op.id)
    with Session() as session:
        e = session.get(Extension, op.payload['extension_id'])
        amount = e.amount
    payment = call('payment', 'POST', '/internal/payments', dict(operation_id=op.id + '-pay', reference=op.payload['extension_id'],
                   kind='EXTENSION', user_id=op.user_id, amount=amount, expires_at=op.result['expires_at']))
    with Session.begin() as session:
        e = session.get(Extension, op.payload['extension_id'], with_for_update=True)
        e.payment_id, e.payment_url = payment['id'], payment['url']
    complete(op.id, {'extension_id': e.id})


def verify_payment(op):
    payment = call('payment', 'GET', '/internal/payments/' + op.payload['payment_id'])
    if payment['status'] != 'PAID' or payment['user_id'] != op.user_id:
        raise ValueError('Payment is not verified')
    kind, ref = payment['kind'], payment['reference']
    if kind == 'DEBT':
        with Session.begin() as session:
            session.get(User, op.user_id, with_for_update=True)
            debts = session.scalars(select(Obligation).where(Obligation.batch_id == ref).with_for_update()).all()
            valid = debts and all(d.status == 'UNPAID' for d in debts) and sum(d.amount for d in debts) == payment['amount']
            if valid:
                for d in debts:
                    d.status = 'PAID'
                receipt(session, payment, op.user_id, [{'kind': d.kind, 'amount': d.amount, 'order_id': d.order_id} for d in debts])
        if not valid:
            # Same batch may already be settled by a prior delivery; receipt makes this idempotent.
            with Session() as session:
                settled = session.scalar(select(Receipt.id).where(Receipt.payment_id == payment['id']))
            if not settled:
                call('payment', 'POST', '/internal/refunds', {'operation_id': op.id + '-refund', 'payment_id': payment['id'],'reason':'SAGA_COMPENSATION'})
        complete(op.id)
        return
    with Session() as session:
        ext = session.get(Extension, ref) if kind == 'EXTENSION' else None
        order = session.get(Order, ext.order_id if ext else ref)
        if not order:
            raise ValueError('Unknown payment reference')
        order_id, status = order.id, order.status
        group_id = ext.group_id if ext else order.group_id
        expected = ext.amount if ext else order.total
        already = ext.status == 'CONFIRMED' if ext else order.status in ('CONFIRMED', 'HANDED_OVER', 'RETURNED')
    if expected != payment['amount']:
        raise ValueError('Amount mismatch')
    if already:
        complete(op.id)
        return
    failed = status in ('CANCEL_PENDING', 'CANCELLED', 'EXPIRED', 'FAILED')
    if not failed:
        try:
            call('equipment', 'POST', f'/internal/groups/{group_id}/confirm', {'operation_id': op.id + '-confirm'})
        except httpx.HTTPStatusError as error:
            if error.response.status_code not in (404, 409):
                raise
            failed = True
    if failed:
        obligation=call('payment', 'POST', '/internal/refunds', {'operation_id': op.id + '-refund', 'payment_id': payment['id'],'rental_id':order_id,'reason':'SAGA_COMPENSATION'})
        with Session.begin() as session:
            order = session.get(Order, order_id, with_for_update=True)
            if not order.refund_revision:order.refund_status = 'COMPLETED' if obligation['status'] in ('COMPLETED','REFUNDED') else obligation['status']
            if kind == 'RENTAL' and order.status == 'PENDING_PAYMENT':
                order.status = 'EXPIRED'
            if ext:
                session.get(Extension, ref).status = 'FAILED'
        # Finish compensation after durable handoff; bank transfer has its own lifecycle.
        complete(op.id,{'refund_id':obligation['id'],'order_id':order_id})
        return
    with Session.begin() as session:
        order = session.get(Order, order_id, with_for_update=True)
        # Cancellation/handover requests are serialized by the API against active verification operations.
        if ext:
            e = session.get(Extension, ref, with_for_update=True)
            e.status, order.end_at = 'CONFIRMED', e.new_end
        else:
            order.status = 'CONFIRMED'
        content = [dict(name=i.name, quantity=i.quantity, daily_rate=i.daily_rate) for i in session.scalars(select(Item).where(Item.order_id == order.id))]
        receipt(session, payment, op.user_id, content)
    complete(op.id)


def cancel(op):
    # Persist every refund obligation BEFORE releasing stock. Transfer completion is independent.
    with Session.begin() as session:
        order=session.get(Order,op.order_id,with_for_update=True)
        ids=[order.payment_id] if order.payment_id else []
        ids+=list(session.scalars(select(Extension.payment_id).where(Extension.order_id==order.id,Extension.payment_id.is_not(None))))
        saved=session.get(Saga,op.id);saved.payload={**saved.payload,'payment_ids':sorted(set(saved.payload['payment_ids']+ids))}
        customer=session.get(User,order.user_id);profile={'customer_name':customer.name,'customer_email':customer.email}
    op=get(op.id);refunds=[]
    for payment_id in op.payload['payment_ids']:
        payment=call('payment','GET','/internal/payments/'+payment_id)
        if payment['status']=='PAID':
            refunds.append(call('payment','POST','/internal/refunds',{'operation_id':'cancel-'+payment_id,'payment_id':payment_id,'rental_id':op.order_id,'reason':'CANCELLATION',**profile}))
    if op.step=='START':
        call('equipment','POST',f'/internal/orders/{op.order_id}/release',{'operation_id':op.id+'-release'})
    with Session.begin() as session:
        order=session.get(Order,op.order_id,with_for_update=True);order.status='CANCELLED'
        if refunds and not order.refund_revision:
            order.refund_status='COMPLETED' if all(r['status'] in ('COMPLETED','REFUNDED') for r in refunds) else 'NEEDS_REVIEW' if any(r['status']=='NEEDS_REVIEW' for r in refunds) else 'AWAITING_BANK_INFO'
        saved=session.get(Saga,op.id);saved.step_history=[*saved.step_history,dict(step=saved.step,state='COMPLETED',at=now().isoformat())];saved.step='RELEASED'
    complete(op.id,{'refunds':refunds})


def handover(op):
    payload = {**op.payload, 'operation_id': op.id}
    result = call('equipment', 'POST', f'/internal/orders/{op.order_id}/handover', payload)
    with Session.begin() as session:
        order = session.get(Order, op.order_id, with_for_update=True)
        if payload.get('end_at'):
            session.add(Record(order_id=order.id, kind='SCHEDULE_ADJUSTMENT', actor=payload['actor'], detail={'old_end': order.end_at.isoformat(), 'new_end': payload['end_at']}))
            order.end_at = datetime.fromisoformat(payload['end_at'])
        order.status = 'HANDED_OVER'
        session.add(Record(order_id=order.id, kind='HANDOVER', actor=payload['actor'], detail={**payload, 'actual_at': now().isoformat()}))
        saved=session.get(Saga,op.id)
        saved.step_history=[*saved.step_history,dict(step=saved.step,state='COMPLETED',at=now().isoformat())]
        saved.state='COMPLETED'


def replacement(op):
    result = call('equipment', 'POST', f'/internal/orders/{op.order_id}/replace', {**op.payload, 'operation_id': op.id})
    with Session.begin() as session:
        order = session.get(Order, op.order_id, with_for_update=True)
        for item in session.scalars(select(Item).where(Item.order_id == order.id)):
            item.allocations = [dict(unit_id=result['new_unit_id'], type_id=result['type_id'], code=result['code']) if a['unit_id'] == result['old_unit_id'] else a for a in item.allocations]
        order.status = 'CONFIRMED'
        session.add(Record(order_id=order.id, kind='REPLACEMENT', actor=op.payload['actor'], detail={**op.payload, **result}))
        saved=session.get(Saga,op.id)
        saved.step_history=[*saved.step_history,dict(step=saved.step,state='COMPLETED',at=now().isoformat())]
        saved.state='COMPLETED'


def return_order(op):
    result = call('equipment', 'POST', f'/internal/orders/{op.order_id}/return', {k: v for k, v in {**op.payload, 'operation_id': op.id}.items() if k in ('items', 'actor', 'operation_id')})
    with Session.begin() as session:
        session.get(User, op.user_id, with_for_update=True)
        order = session.get(Order, op.order_id, with_for_update=True)
        actual = datetime.fromisoformat(op.payload['actual_at'])
        fee = late_fee(order.daily_total, order.end_at, actual)
        if fee:
            session.add(Obligation(user_id=order.user_id, order_id=order.id, kind='LATE_FEE', amount=fee, detail={'due': order.end_at.isoformat(), 'returned': actual.isoformat()}))
        for charge in result['charges']:
            if charge['amount']:
                session.add(Obligation(user_id=order.user_id, order_id=order.id, kind=charge['condition'], amount=charge['amount'], detail={**charge, 'evidence_ids': op.payload.get('evidence', {}).get(charge['unit_id'], [])}))
        order.status = 'RETURNED'
        session.add(Record(order_id=order.id, kind='RETURN', actor=op.payload['actor'], detail={**op.payload, 'charges': result['charges'], 'late_fee': fee}))
        saved=session.get(Saga,op.id)
        saved.step_history=[*saved.step_history,dict(step=saved.step,state='COMPLETED',at=now().isoformat())]
        saved.state='COMPLETED'


def debt(op):
    payment = call('payment', 'POST', '/internal/payments', dict(operation_id=op.id + '-pay', reference=op.id,
                   kind='DEBT', user_id=op.user_id, amount=op.payload['amount'], expires_at=op.payload['expires_at']))
    complete(op.id, payment)


def run(operation_id):
    rt=request_context.set(operation_id);ot=operation_context.set(operation_id);kt=business_kind.set('');started=time.monotonic()
    try:return _run(operation_id)
    finally:
        log('saga_attempt',duration_ms=round((time.monotonic()-started)*1000,2))
        request_context.reset(rt);operation_context.reset(ot);business_kind.reset(kt)


def _run(operation_id):
    with engine.connect() as lock:
        acquired = lock.scalar(text('SELECT pg_try_advisory_lock(hashtextextended(:id, 0))'), {'id': operation_id})
        lock.commit()
        if not acquired:
            return
        order_key, order_acquired = None, False
        try:
            op = get(operation_id)
            business_kind.set(op.kind)
            if op.state in ('COMPLETED', 'FAILED'):
                return
            if op.kind not in ('PAYMENT','DEBT'):
                patch(op.id,last_attempt_at=now())
            if op.order_id:
                order_key = 'order:' + op.order_id
                order_acquired = lock.scalar(text('SELECT pg_try_advisory_lock(hashtextextended(:id, 0))'), {'id': order_key})
                lock.commit()
                if not order_acquired:
                    return
            if op.kind == 'PAYMENT' and op.step == 'REFUND':
                result=call('payment','GET','/internal/refunds/'+op.result['refund_id'])
                with Session.begin() as session:
                    order=session.get(Order,op.result['order_id'],with_for_update=True)
                    if not order.refund_revision:order.refund_status='COMPLETED' if result['status'] in ('COMPLETED','REFUNDED') else 'NEEDS_REVIEW' if result['status']=='NEEDS_REVIEW' else 'PENDING'
                complete(op.id,op.result)
            else:
                {'BOOKING': booking, 'EXTENSION': extension, 'PAYMENT': verify_payment, 'CANCEL': cancel,
                 'HANDOVER': handover, 'REPLACE': replacement, 'RETURN': return_order, 'DEBT': debt}[op.kind](op)
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            if code in (400, 404, 409, 422):
                fail(operation_id, f'Remote rejected action ({code})')
            else:
                retry(operation_id, 'Dịch vụ thanh toán chưa sẵn sàng; hệ thống sẽ thử lại' if code == 503 else f'Dịch vụ tạm thời chưa sẵn sàng ({code}); đang đối soát')
        except Exception:
            retry(operation_id, 'Network or processing error; reconcile with same operation_id')
        finally:
            if order_acquired:
                lock.execute(text('SELECT pg_advisory_unlock(hashtextextended(:id, 0))'), {'id': order_key})
            lock.execute(text('SELECT pg_advisory_unlock(hashtextextended(:id, 0))'), {'id': operation_id})
            lock.commit()


def retry(operation_id, error):
    op = get(operation_id)
    patch(operation_id, state='PENDING', attempts=op.attempts + 1, error=error,
          next_attempt=now() + timedelta(seconds=min(120, 2 ** min(op.attempts, 7))))


def fail(operation_id, error):
    op = get(operation_id)
    # Holds expire independently. Never allocate substitutes after expiration.
    with Session.begin() as session:
        if op.kind == 'DEBT':
            session.get(User, op.user_id, with_for_update=True)
            for obligation in session.scalars(select(Obligation).where(Obligation.batch_id == op.id, Obligation.status == 'UNPAID').with_for_update()):
                obligation.batch_id = None
        saved = session.get(Saga, operation_id, with_for_update=True)
        saved.state, saved.error = 'FAILED', error
        order = session.get(Order, op.order_id, with_for_update=True) if op.order_id else None
        if op.kind == 'BOOKING' and order:
            expired = op.result.get('expires_at') and datetime.fromisoformat(op.result['expires_at']) <= now()
            order.status = 'EXPIRED' if expired else 'FAILED'
        elif op.kind == 'EXTENSION':
            session.get(Extension, op.payload['extension_id']).status = 'FAILED'
        elif op.kind in ('HANDOVER', 'REPLACE') and order:
            order.status = 'CONFIRMED'
        elif op.kind == 'RETURN' and order:
            order.status = 'HANDED_OVER'


def sweep():
    with Session() as session:
        operations = [(o.id, o.payload) for o in session.scalars(select(Saga).where(Saga.kind == 'DEBT'))]
        extensions = [(e.id, e.group_id) for e in session.scalars(select(Extension).where(Extension.status == 'PENDING_PAYMENT', Extension.group_id.is_not(None)))]
        orders = [(o.id, o.group_id) for o in session.scalars(select(Order).where(Order.status == 'PENDING_PAYMENT', Order.group_id.is_not(None)))]
    for batch_id, data in operations:
        if datetime.fromisoformat(data['expires_at']) <= now():
            with Session.begin() as session:
                for debt in session.scalars(select(Obligation).where(Obligation.batch_id == batch_id, Obligation.status == 'UNPAID').with_for_update()):
                    debt.batch_id = None
    for entity_id, group_id in orders + extensions:
        try:
            group = call('equipment', 'GET', f'/internal/groups/{group_id}')
            if group['status'] in ('EXPIRED', 'RELEASED'):
                with Session.begin() as session:
                    if (entity_id, group_id) in orders:
                        o = session.get(Order, entity_id, with_for_update=True)
                        if o.status == 'PENDING_PAYMENT':
                            o.status = 'EXPIRED'
                    else:
                        e = session.get(Extension, entity_id, with_for_update=True)
                        if e.status == 'PENDING_PAYMENT':
                            e.status = 'FAILED'
        except Exception:
            pass


def tick():
    with Session.begin() as session:
        for event in session.scalars(select(Outbox).where(Outbox.state == 'PENDING').with_for_update(skip_locked=True).limit(100)):
            # Outbox dispatches to the durable saga queue in the same owned database.
            # A crash after dispatch is safe: pending sagas are independently scanned.
            event.state = 'DISPATCHED'
    with Session() as session:
        ids = list(session.scalars(select(Saga.id).where(Saga.state == 'PENDING', Saga.next_attempt <= now()).order_by(Saga.created_at).limit(30)))
    for operation_id in ids:
        run(operation_id)
    sweep()


def worker():
    while not stop.wait(2):
        try:
            tick()
            worker_alive()
        except Exception:
            log('worker_retry',error_code='SAGA_RECOVERY_RETRY')
