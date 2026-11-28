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
if action=='prepare':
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
        for i in range(1,4):equipment.post('/admin/units',headers=headers,json={'type_id':product['id'],'code':f'BW{key.upper()}-{i:04}'}).raise_for_status()
    start=(datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))+timedelta(days=4)).replace(hour=10,minute=0,second=0,microsecond=0)
    print(json.dumps({**accounts,'product':product,'category':category,'start':start.strftime('%Y-%m-%d'),'end':(start+timedelta(days=1)).strftime('%Y-%m-%d'),'extended':(start+timedelta(days=2)).strftime('%Y-%m-%d')}))
elif action=='paid':
    from test_sagas import simulated_ipn
    with Session() as db:payment=db.get(Order,sys.argv[2]).payment_id
    simulated_ipn(payment)
elif action=='ready':
    with Session.begin() as db:db.get(Order,sys.argv[2]).start_at=datetime.now(timezone.utc)-timedelta(minutes=1)
elif action=='late':
    with Session.begin() as db:db.get(Order,sys.argv[2]).end_at=datetime.now(timezone.utc)-timedelta(hours=1)
elif action=='extension-paid':
    from test_sagas import simulated_ipn
    from app.models import Extension
    with Session() as db:payment=db.scalar(select(Extension).where(Extension.order_id==sys.argv[2])).payment_id
    simulated_ipn(payment)
else:raise SystemExit('Unknown fixture action')
