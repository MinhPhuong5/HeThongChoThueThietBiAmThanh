"""Test-only controls; never copied into application images or exposed as HTTP APIs."""
import hashlib
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import httpx
import jwt
from sqlalchemy import select
sys.path.insert(0, '/code')
from common.runtime import Session, now, settings

step, key = sys.argv[1:3]
assert settings.service_name in ('rental','equipment','payment')


def eventually(fn):
    for _ in range(int(float(os.environ.get('RECOVERY_TIMEOUT_SECONDS','40'))/.4)):
        value = fn()
        if value:
            return value
        time.sleep(.4)
    raise AssertionError('Recovery condition not met')


if step == 'expire':
    assert settings.service_name == 'equipment'
    from app.models import Group
    from app.main import expire
    with Session.begin() as session:
        group = session.get(Group, key, with_for_update=True)
        assert group.status == 'HELD'
        group.expires_at = now()-timedelta(seconds=1)
        session.flush()
        expire(session)
        assert group.status == 'EXPIRED'
    print('Expired original hold; no replacement allocated.')
elif step == 'ipn':
    assert settings.service_name == 'payment' and settings.vnpay_tmn_code == 'TESTONLY'
    from app.gateway import sign
    p = httpx.get(settings.payment_url+'/internal/payments/'+key,headers={'X-Service-Token':settings.internal_token}).json()
    params = dict(vnp_TmnCode='TESTONLY',vnp_TxnRef=key,vnp_Amount=str(p['amount']*100),vnp_ResponseCode='00',vnp_TransactionStatus='00',vnp_TransactionNo=str(uuid.uuid4().int)[:15],vnp_PayDate=now().astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%Y%m%d%H%M%S'))
    params['vnp_SecureHash']=sign(params)
    response=httpx.get(settings.payment_url+'/vnpay/ipn',params=params)
    assert response.json()['RspCode']=='00'
    print('Signed simulated provider IPN accepted; NOT a real Sandbox transaction.')
elif step == 'pre-refund':
    assert settings.service_name=='payment' and settings.vnpay_tmn_code=='TESTONLY'
    response=httpx.post(settings.payment_url+'/internal/refunds',headers={'X-Service-Token':settings.internal_token},json={'operation_id':'existing-'+key,'payment_id':key,'reason':'EXPIRED_RESERVATION'})
    assert response.status_code==200 and response.json()['id']=='existing-'+key
    print('Pre-existing durable obligation recorded before Rental resumes.')
else:
    assert settings.service_name == 'rental' and settings.vnpay_tmn_code == 'TESTONLY'
    from app.auth import hasher
    from app.models import User, Saga, Order, Receipt
    if step == 'prepare':
        with Session.begin() as session:
            user=User(email=key+'@recovery.test',name='Recovery test',password_hash=hasher.hash(uuid.uuid4().hex),role='ADMIN')
            session.add(user);session.flush();user_id=user.id
            session.add(Saga(id=key+'-context',user_id=user_id,kind='TEST_CONTEXT',state='COMPLETED',fingerprint=hashlib.sha256(key.encode()).hexdigest(),payload={}))
    with Session() as session:
        context=session.get(Saga,key+'-context')
        user_id=context.user_id
        payload=context.payload
    token=jwt.encode(dict(sub=user_id,role='ADMIN',iat=now(),exp=now()+timedelta(hours=1),iss=settings.jwt_issuer,aud=settings.jwt_audience),Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
    headers={'Authorization':'Bearer '+token}
    if step == 'prepare':
        # Equipment may be offline: create catalogue data before the simulated outage instead.
        type_id=sys.argv[3]
        start=(now().astimezone(ZoneInfo('Asia/Ho_Chi_Minh'))+timedelta(days=6)).replace(hour=10,minute=0,second=0,microsecond=0)
        data=dict(operation_id=key,start_at=start.isoformat(),end_at=(start+timedelta(days=1)).isoformat(),items=[dict(type_id=type_id,quantity=1)])
        from common.quotes import sign_quote,cart_terms
        data['quote_token']=sign_quote({**cart_terms(start,start+timedelta(days=1),data['items']),'rates':{type_id:100000},'expires_at':(now()+timedelta(minutes=2)).timestamp()},settings.internal_token)
        response=httpx.post(settings.rental_url+'/rentals',headers=headers,json=data)
        assert response.status_code==202,response.text
        with Session.begin() as session:
            session.get(Saga,key+'-context').payload={'order_id':response.json()['order_id']}
        print('Booking durably accepted during Equipment outage.')
    elif step == 'stock':
        raise AssertionError('stock must use the dedicated setup script')
    elif step == 'pending':
        with Session() as session:
            op=session.get(Saga,key)
            assert op.state=='PENDING' and op.attempts>0
        print('Pending Saga and retry counter survived restart.')
    elif step == 'booked':
        def completed():
            with Session() as session:
                op=session.get(Saga,key)
                assert op.state!='FAILED',op.error
                return op.state=='COMPLETED'
        eventually(completed)
        with Session() as session:
            order=session.get(Order,payload['order_id'])
            print(order.payment_id)
    elif step == 'confirmed':
        def confirmed():
            with Session() as session:
                return session.get(Order,payload['order_id']).status=='CONFIRMED'
        eventually(confirmed)
        with Session() as session:
            order=session.get(Order,payload['order_id'])
            assert len(session.scalars(select(Receipt).where(Receipt.payment_id==order.payment_id)).all())==1
        print('Recovered paid booking exactly once after Rental container restart.')
    elif step == 'late-refund':
        def refunded():
            with Session() as session:
                order=session.get(Order,payload['order_id'])
                return order.refund_status=='AWAITING_BANK_INFO'
        eventually(refunded)
        with Session() as session:
            order=session.get(Order,payload['order_id'])
            assert order.status=='EXPIRED'
            assert not session.scalar(select(Receipt.id).where(Receipt.payment_id==order.payment_id))
            payment_id=order.payment_id
        def handed_off():
            with Session() as session:
                return session.scalar(select(Saga).where(Saga.kind=='PAYMENT',Saga.payload['payment_id'].astext==payment_id,Saga.state=='COMPLETED'))
        operation=eventually(handed_off)
        assert operation.result['refund_id']=='existing-'+payment_id
        with httpx.Client(base_url=settings.payment_url) as client:
            response=client.get('/internal/refunds/'+operation.result['refund_id'],headers={'X-Service-Token':settings.internal_token})
            assert response.status_code==200 and response.json()['status']=='AWAITING_BANK_INFO'
        print('Late paid expired hold creates durable refund; no substitute or receipt.')
