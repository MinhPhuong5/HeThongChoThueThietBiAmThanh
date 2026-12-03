"""Test-only setup/time travel/signed callback. Never imported by application code."""
import json,sys,uuid
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
sys.path[:0]=['/code','/tests/integration']
import httpx
from sqlalchemy import select
from common.runtime import Session,settings
from app.models import User,Order
assert settings.vnpay_tmn_code=='TESTONLY','Fixture requires isolated TESTONLY deployment'
action=sys.argv[1]
if action in ('prepare','prepare-load'):
    key=uuid.uuid4().hex[:10];password=uuid.uuid4().hex
    accounts={}
    with httpx.Client(base_url=settings.rental_url,timeout=30) as rental,httpx.Client(base_url=settings.equipment_url,timeout=30) as equipment:
        for role in ('admin','customer'):
            data={'name':f'Browser {role} {key}','email':f'browser-{role}-{key}@example.test','password':password}
            created=rental.post('/auth/register',json=data);created.raise_for_status()
            if role=='admin':
                with Session.begin() as db:db.get(User,created.json()['id']).role='ADMIN'
            login=rental.post('/auth/login',json={'email':data['email'],'password':password});login.raise_for_status()
            accounts[role]={**data,'id':created.json()['id']}
            if role=='admin':headers={'Authorization':'Bearer '+login.json()['access_token']}
        category=equipment.post('/admin/categories',headers=headers,json={'code':'BROWSER_'+key.upper(),'name':'Browser category '+key}).json()
        product=equipment.post('/admin/types',headers=headers,json={'name':'Browser product '+key,'category_id':category['id'],'description':'Browser fixture','daily_rate':100000,'damaged_rate':200000,'lost_rate':600000,'image_url':'/demo/products/accessory-01.svg'})
        product.raise_for_status();product=product.json()
        load_accounts=[]
        if action=='prepare-load':
            for i in range(100):
                account={'name':f'Load {key} {i}','email':f'load-{key}-{i}@example.test','password':password}
                rental.post('/auth/register',json=account).raise_for_status();load_accounts.append(account)
        for i in range(1,201 if action=='prepare-load' else 4):equipment.post('/admin/units',headers=headers,json={'type_id':product['id'],'code':f'BW{key.upper()}-{i:04}'}).raise_for_status()
    start=(datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))+timedelta(days=4)).replace(hour=10,minute=0,second=0,microsecond=0)
    print(json.dumps({**accounts,'load_accounts':load_accounts,'product':product,'category':category,'start':start.strftime('%Y-%m-%d'),'end':(start+timedelta(days=1)).strftime('%Y-%m-%d'),'extended':(start+timedelta(days=2)).strftime('%Y-%m-%d')}))
elif action=='paid':
    from test_sagas import simulated_ipn
    with Session() as db:payment=db.get(Order,sys.argv[2]).payment_id
    simulated_ipn(payment)
elif action=='ready':
    with Session.begin() as db:db.get(Order,sys.argv[2]).start_at=datetime.now(timezone.utc)-timedelta(minutes=1)
elif action=='late':
    with Session.begin() as db:
        order=db.get(Order,sys.argv[2]);order.start_at=datetime.now(timezone.utc)-timedelta(days=2);order.end_at=datetime.now(timezone.utc)-timedelta(hours=4)
elif action=='extension-paid':
    from test_sagas import simulated_ipn
    from app.models import Extension
    with Session() as db:payment=db.scalar(select(Extension).where(Extension.order_id==sys.argv[2])).payment_id
    simulated_ipn(payment)
elif action in ('price','category'):
    import jwt
    from pathlib import Path
    with Session() as db:admin_id=db.scalar(select(User.id).where(User.role=='ADMIN'))
    token=jwt.encode({'sub':admin_id,'role':'ADMIN','iat':datetime.now(timezone.utc),'exp':datetime.now(timezone.utc)+timedelta(minutes=5),'iss':settings.jwt_issuer,'aud':settings.jwt_audience},Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
    headers={'Authorization':'Bearer '+token}
    with httpx.Client(base_url=settings.equipment_url) as client:
        if action=='category':
            client.patch('/admin/categories/'+sys.argv[2]+'/status',headers=headers,json={'status':sys.argv[3]}).raise_for_status();raise SystemExit(0)
        data=client.get('/catalog/'+sys.argv[2]).json()
        data.update(daily_rate=int(sys.argv[3]),damaged_rate=200000,lost_rate=600000)
        data.pop('id',None)
        client.put('/admin/types/'+sys.argv[2],headers=headers,json=data).raise_for_status()
elif action=='diagnostic':
    from app.models import Saga
    key='browser-diagnostic-'+uuid.uuid4().hex
    with Session.begin() as db:db.add(Saga(id=key,user_id=sys.argv[2],kind='RETURN',state='FAILED',fingerprint='0'*64,payload={'secret':'sensitive-placeholder'},error='secret=sensitive-placeholder'))
    print(key)
elif action=='manual-refund':
    from test_sagas import simulated_ipn
    customer_id=sys.argv[2]
    with Session() as db:
        customer=db.get(User,customer_id);assert customer is not None
        profile={'customer_name':customer.name,'customer_email':customer.email}
    internal={'X-Service-Token':settings.internal_token};payment_id='browser-manual-'+uuid.uuid4().hex
    with httpx.Client(base_url=settings.payment_url,timeout=20) as payment:
        payment.post('/internal/payments',headers=internal,json={'operation_id':payment_id,'reference':uuid.uuid4().hex,'kind':'DEBT','user_id':customer_id,'amount':120000,'expires_at':(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()}).raise_for_status()
        simulated_ipn(payment_id)
        result=payment.post('/internal/refunds',headers=internal,json={'operation_id':'browser-refund-'+uuid.uuid4().hex,'payment_id':payment_id,'reason':'SAGA_COMPENSATION',**profile});result.raise_for_status()
        print(json.dumps(result.json()))
else:raise SystemExit('Unknown fixture action')
