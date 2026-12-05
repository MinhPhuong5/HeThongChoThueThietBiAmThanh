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
from app.models import Item, Order, Outbox, Record, Saga, User

stop = threading.Event()


def patch(operation_id, **fields):
    with Session.begin() as session:
        op = session.get(Saga, operation_id, with_for_update=True)
        if any(k in fields for k in ('step','state')):
            op.step_history=[*op.step_history,dict(step=op.step,state=op.state,at=now().isoformat())][-100:]
        for key, value in fields.items():
            setattr(op, key, value)


def complete(operation_id, result=None):
    patch(operation_id, state='COMPLETED', result=result or {}, error=None)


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
        result = call('equipment', 'POST', '/internal/reservations', dict(operation_id=op.id + '-hold', order_id=op.order_id,
                      start_at=p['start_at'], end_at=p['end_at'], items=p['items'], expected_rates=p.get('expected_rates')))
        with Session.begin() as session:
            order = session.get(Order, op.order_id, with_for_update=True)
            if not order.group_id:
                order.group_id = result['group_id']
                order.daily_total = sum(i['daily_rate'] * i['quantity'] for i in result['items'])
                order.total = order.daily_total * days(order.start_at, order.end_at) + order.shipping_fee
                for item in result['items']:
                    session.add(Item(order_id=order.id, **item, rental_amount=item['daily_rate']*item['quantity']*days(order.start_at,order.end_at), allocations=[u for u in result['allocations'] if u['type_id'] == item['type_id']]))
            saved = session.get(Saga, op.id)
            saved.step_history=[*saved.step_history,dict(step='START',state='COMPLETED',at=now().isoformat())]
            saved.step, saved.result = 'ALLOCATED', result
        op = get(op.id)
    if op.step == 'ALLOCATED':
        with Session.begin() as session:
            order=session.get(Order,op.order_id,with_for_update=True)
            order.status='CONFIRMED'
            saved=session.get(Saga,op.id);saved.state='COMPLETED';saved.result={'order_id':op.order_id}


def cancel(op):
    call('equipment','POST',f'/internal/orders/{op.order_id}/release',{'operation_id':op.id+'-release'})
    with Session.begin() as session:
        session.get(Order,op.order_id,with_for_update=True).status='CANCELLED'
        saved=session.get(Saga,op.id);saved.state='COMPLETED';saved.result={'order_id':op.order_id}


def revenue_obligation(session,op,order,stage,actual,lines):
    """Same transaction as the completed physical workflow, independent delivery Saga."""
    from common.runtime import fingerprint
    event_id=op.id+'-revenue'
    if stage=='HANDOVER' and order.shipping_fee:
        items=session.scalars(select(Item).where(Item.order_id==order.id).order_by(Item.type_id)).all()
        lines=[*lines,*[revenue_line(i,'SHIPPING',amount) for i,amount in zip(items,apportion(order.shipping_fee,items)) if amount]]
    payload=dict(delivery_address=order.delivery_address,shipping_fee=order.shipping_fee if stage=='HANDOVER' else 0,source_id=event_id,order_id=order.id,customer_id=order.user_id,stage=stage,occurred_at=actual.isoformat(),total=sum(l['amount'] for l in lines),lines=lines)
    session.add(Saga(id=event_id,user_id=order.user_id,order_id=order.id,kind='REVENUE_SYNC',payload=payload,fingerprint=fingerprint(payload)))
    session.add(Outbox(id=event_id,payload={'operation_id':event_id}))


def revenue_line(item,kind,amount):
    return dict(kind=kind,product_id=item.type_id,product_name=item.name,category_id=item.category_id,category_name=item.category_name,daily_rate=item.daily_rate,quantity=item.quantity if kind=='RENTAL' else 0,amount=amount)


def apportion(amount,items):
    """Largest remainders in integers: product totals equal the official order fee."""
    weights=[i.daily_rate*i.quantity for i in items];total=sum(weights)
    values=[amount*w//total for w in weights]
    for n in sorted(range(len(items)),key=lambda n:(-(amount*weights[n]%total),items[n].type_id))[:amount-sum(values)]:values[n]+=1
    return values


def sync_revenue(op):
    result=call('revenue','POST','/internal/events',op.payload)
    complete(op.id,result)


def handover(op):
    payload = {**op.payload, 'operation_id': op.id}
    result = call('equipment', 'POST', f'/internal/orders/{op.order_id}/handover', payload)
    with Session.begin() as session:
        order = session.get(Order, op.order_id, with_for_update=True)
        if payload.get('end_at'):
            session.add(Record(order_id=order.id, kind='SCHEDULE_ADJUSTMENT', actor=payload['actor'], detail={'old_end': order.end_at.isoformat(), 'new_end': payload['end_at']}))
            order.end_at = datetime.fromisoformat(payload['end_at'])
        actual=datetime.fromisoformat(result['actual_at'])
        order.status = 'HANDED_OVER'
        order.handover_at=actual
        items=session.scalars(select(Item).where(Item.order_id==order.id).order_by(Item.type_id)).all()
        revenue_obligation(session,op,order,'HANDOVER',actual,[revenue_line(i,'RENTAL',i.rental_amount) for i in items])
        session.add(Record(order_id=order.id, kind='HANDOVER', actor=payload['actor'], detail={**payload, 'delivery_address':order.delivery_address,'shipping_fee':order.shipping_fee,'actual_at': actual.isoformat()}))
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
        actual = datetime.fromisoformat(result['actual_at'])
        fee=late_fee(order.daily_total,order.end_at,actual)
        items=session.scalars(select(Item).where(Item.order_id==order.id).order_by(Item.type_id)).all()
        lines=[revenue_line(i,'OVERDUE',amount) for i,amount in zip(items,apportion(fee,items)) if amount]
        for item in items:
            compensation=sum(c['amount'] for c in result['charges'] if c['type_id']==item.type_id)
            if compensation:lines.append(revenue_line(item,'COMPENSATION',compensation))
        order.status='RETURNED';order.returned_at=actual;order.overdue_amount=fee
        order.compensation_amount=sum(c['amount'] for c in result['charges'])
        session.add(Record(order_id=order.id,kind='RETURN',actor=op.payload['actor'],detail={**op.payload,'actual_at':actual.isoformat(),'charges':result['charges'],'late_fee':fee}))
        revenue_obligation(session,op,order,'RETURN',actual,lines)
        saved=session.get(Saga,op.id)
        saved.step_history=[*saved.step_history,dict(step=saved.step,state='COMPLETED',at=now().isoformat())]
        saved.state='COMPLETED'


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
            if op.workflow_version!='OFFLINE_V1' or op.state in ('COMPLETED', 'FAILED'):
                return
            patch(op.id,last_attempt_at=now())
            if op.order_id and op.kind!='REVENUE_SYNC':
                order_key = 'order:' + op.order_id
                order_acquired = lock.scalar(text('SELECT pg_try_advisory_lock(hashtextextended(:id, 0))'), {'id': order_key})
                lock.commit()
                if not order_acquired:
                    return
            {'BOOKING':booking,'CANCEL':cancel,'HANDOVER':handover,'REPLACE':replacement,'RETURN':return_order,'REVENUE_SYNC':sync_revenue}[op.kind](op)
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            if code in (400, 404, 409, 422) and get(operation_id).kind!='REVENUE_SYNC':
                fail(operation_id, f'Remote rejected action ({code})')
            else:
                retry(operation_id, f'Dịch vụ tạm thời chưa sẵn sàng ({code}); hệ thống sẽ thử lại')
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


def fail(operation_id,error):
    op=get(operation_id)
    with Session.begin() as session:
        saved=session.get(Saga,operation_id,with_for_update=True);saved.state='FAILED';saved.error=error
        order=session.get(Order,op.order_id,with_for_update=True) if op.order_id else None
        if order and op.kind=='BOOKING':order.status='FAILED'
        elif order and op.kind in ('HANDOVER','REPLACE','CANCEL'):order.status='CONFIRMED'
        elif order and op.kind=='RETURN':order.status='HANDED_OVER'


def tick():
    with Session.begin() as session:
        for event in session.scalars(select(Outbox).join(Saga, Saga.id==Outbox.id).where(Outbox.state == 'PENDING',Saga.workflow_version=='OFFLINE_V1').with_for_update(skip_locked=True).limit(100)):
            # Outbox dispatches to the durable saga queue in the same owned database.
            # A crash after dispatch is safe: pending sagas are independently scanned.
            event.state = 'DISPATCHED'
    with Session() as session:
        ids = list(session.scalars(select(Saga.id).where(Saga.state == 'PENDING', Saga.workflow_version=='OFFLINE_V1', Saga.next_attempt <= now()).order_by(Saga.created_at).limit(30)))
    for operation_id in ids:
        run(operation_id)


def worker():
    while not stop.wait(2):
        try:
            tick()
            worker_alive()
        except Exception:
            log('worker_retry',error_code='SAGA_RECOVERY_RETRY')
