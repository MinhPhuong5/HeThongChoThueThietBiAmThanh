"""Create real test customers, dedicated stock and bookings through public APIs.

Explicit operator command only. Existing orders/products/users are never reset.
Credentials are saved privately; stable operation IDs make interrupted runs resumable.
"""
import argparse
from datetime import datetime,timedelta
import json
from pathlib import Path
import secrets
import subprocess
import sys
import time
import uuid
from zoneinfo import ZoneInfo
import httpx
from seed_revenue_demo import ROOT,operator_headers,wait_ready
from backup.snapshots import private,open_snapshot,key_bytes
import tempfile

VN=ZoneInfo('Asia/Ho_Chi_Minh')

def save(path,data,secret=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    if secret and not path.exists():path.touch();private(path)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def request(client,method,path,headers=None,**kwargs):
    for attempt in range(8):
        response=client.request(method,path,headers=headers,**kwargs)
        if response.status_code not in (429,502,503,504):break
        time.sleep(min(12,2+attempt*2))
    response.raise_for_status()
    return response.json()

def find(items,key,value):return next((row for row in items if row[key]==value),None)

def customer_tokens(compose,accounts):
    code="""import sys,json,jwt
from pathlib import Path
from datetime import timedelta
from common.runtime import Session,settings,now
from app.models import User
result={}
with Session() as db:
 for account in json.load(sys.stdin):
  user=db.get(User,account['id']);assert user and user.role=='CUSTOMER'
  result[user.id]=jwt.encode(dict(sub=user.id,role=user.role,iat=now(),exp=now()+timedelta(hours=2),iss=settings.jwt_issuer,aud=settings.jwt_audience),Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
print(json.dumps(result))
"""
    result=subprocess.run([*compose,'exec','-T','rental','python','-c',code],input=json.dumps(accounts),cwd=ROOT,check=True,capture_output=True,text=True)
    return json.loads(result.stdout)

def wait_operation(client,headers,operation):
    for _ in range(90):
        current=request(client,'GET','/api/rental/operations/'+operation['operation_id'],headers)
        if current['state']=='COMPLETED':return current
        if current['state']=='FAILED':raise RuntimeError('Demo operation failed: '+current['operation_id'])
        time.sleep(1)
    raise RuntimeError('Operation still pending; rerun with the same saved plan')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');p.add_argument('--backup',type=Path);args=p.parse_args()
    if not args.apply:print('Preview: 4 CUSTOMER accounts, 3 dedicated products, 18 physical units, 12 bookings across the next 29 days; cancel 2 before handover. Use --apply to persist.');return
    compose=['docker','compose','-p','audio-rental','-f','docker-compose.yml']
    if args.backup:
        with tempfile.TemporaryDirectory() as folder:manifest=open_snapshot(args.backup,Path(folder),key_bytes(ROOT/'.secrets/backup.key'))
        if manifest.get('project')!='audio-rental':raise RuntimeError('Wrong backup project')
    else:subprocess.run([sys.executable,'infrastructure/scripts/backup/snapshots.py','backup','--project','audio-rental','--compose','docker-compose.yml'],cwd=ROOT,check=True)
    headers=operator_headers(compose)
    state_path=ROOT/'storage/operations/workflow-demo-audio-rental.json'
    credential_path=ROOT/'.secrets/workflow-demo-accounts.json'
    state=json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {'version':1,'orders':[]}
    if credential_path.exists():accounts=json.loads(credential_path.read_text(encoding='utf-8'))['accounts']
    else:
        accounts=[dict(email=f'demo.user{i:02d}@echo-rent.local',name=f'Khách kiểm thử {i:02d}',password=secrets.token_urlsafe(24)) for i in range(1,5)]
        save(credential_path,{'accounts':accounts},True)
    with httpx.Client(base_url='http://127.0.0.1:8001',timeout=30,trust_env=False) as client:
        wait_ready(client,headers)
        for account in accounts:
            existing=request(client,'GET','/api/rental/admin/customers',headers,params={'search':account['email']})
            user=find(existing['items'],'email',account['email'])
            if not user:user=request(client,'POST','/api/auth/register',json={k:account[k] for k in ('email','name','password')})
            account['id']=user['id'];save(credential_path,{'accounts':accounts},True)
        tokens=customer_tokens(compose,accounts)
        categories=request(client,'GET','/api/equipment/admin/categories',headers)
        category=find(categories,'code','DEMO_WORKFLOW')
        if not category:category=request(client,'POST','/api/equipment/admin/categories',headers,json=dict(code='DEMO_WORKFLOW',name='Thiết bị kiểm thử liên thông',description='Dữ liệu dùng thử luồng đặt thuê và lịch thiết bị',status='ACTIVE'))
        definitions=[('Loa','DWLOA',180000),('Micro','DWMIC',80000),('Mixer','DWMIX',140000)]
        products=[]
        for name,prefix,rate in definitions:
            title=f'DEMO - {name} kiểm thử liên thông'
            listing=request(client,'GET','/api/equipment/admin/types',headers,params={'search':title})
            product=find(listing['items'],'name',title)
            if not product:product=request(client,'POST','/api/equipment/admin/types',headers,json=dict(operation_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'echo-workflow-'+prefix)),name=title,category_id=category['id'],brand='Echo Rent Demo',description='Sản phẩm riêng để kiểm thử, không thay đổi thiết bị hiện có.',daily_rate=rate,damaged_rate=rate*3,lost_rate=rate*12,active=True))
            products.append(product)
            for n in range(1,7):
                code=f'{prefix}-{n:08d}'
                units=request(client,'GET','/api/equipment/admin/units',headers,params={'type_id':product['id'],'search':code})
                if not find(units['items'],'code',code):request(client,'POST','/api/equipment/admin/units',headers,json={'type_id':product['id'],'code':code})
        if not state['orders']:
            start=datetime.now(VN)+timedelta(minutes=75)
            start=start.replace(second=0,microsecond=0)
            start+=timedelta(minutes=(-start.minute)%30)
            if start.hour<8:start=start.replace(hour=8,minute=0)
            if start.hour>21 or (start.hour==21 and start.minute>30):start=(start+timedelta(days=1)).replace(hour=8,minute=0)
            for i,offset in enumerate([0,1,2,3,5,7,10,14,18,22,26,28]):
                begin=start+timedelta(days=offset)
                items=[dict(type_id=products[i%3]['id'],quantity=1+i%2)]
                if i%4==0:items.append(dict(type_id=products[(i+1)%3]['id'],quantity=1))
                state['orders'].append(dict(operation_id=str(uuid.uuid4()),cancel_operation_id=str(uuid.uuid4()),customer_id=accounts[i%4]['id'],start_at=begin.isoformat(),end_at=(begin+timedelta(days=1+i%3)).isoformat(),items=items,cancel=i in (3,11)))
            save(state_path,state)
        for index,planned in enumerate(state['orders']):
            auth={'Authorization':'Bearer '+tokens[planned['customer_id']]}
            old=client.get('/api/rental/operations/'+planned['operation_id'],headers=auth)
            if old.status_code==404:
                body={k:planned[k] for k in ('start_at','end_at','items')}
                quote=request(client,'POST','/api/equipment/cart/quote',json=body)
                if not quote['valid']:raise RuntimeError('Demo quote is not available: '+str(index+1))
                planned['body']={**body,'operation_id':planned['operation_id'],'quote_token':quote['quote_token']};save(state_path,state)
                operation=request(client,'POST','/api/rental/rentals',auth,json=planned['body'])
            else:old.raise_for_status();operation=old.json()
            result=wait_operation(client,auth,operation)
            planned['order_id']=result.get('order_id') or planned.get('order_id')
            if not planned['order_id']:raise RuntimeError('Missing durable booking result')
            save(state_path,state)
            if planned['cancel']:
                cancelled=request(client,'POST',f"/api/rental/rentals/{planned['order_id']}/cancel",auth,json={'operation_id':planned['cancel_operation_id']})
                wait_operation(client,auth,cancelled)
            print(json.dumps({'booking':index+1,'order_id':planned['order_id'],'customer_id':planned['customer_id'],'cancelled':planned['cancel']}),flush=True)
        orders=[request(client,'GET','/api/rental/rentals/'+o['order_id'],headers) for o in state['orders']]
        schedule=request(client,'GET','/api/equipment/admin/schedule',headers,params={'search':'DEMO -','page_size':100})
        assert len(schedule['items'])==schedule['total']
        summary={status:sum(o['status']==status for o in orders) for status in sorted({o['status'] for o in orders})}
        login=request(client,'POST','/api/auth/login',json={k:accounts[0][k] for k in ('email','password')})
        assert login['user']['id']==accounts[0]['id'] and login['user']['role']=='CUSTOMER'
        print(json.dumps({'applied':True,'accounts':4,'dedicated_products':3,'dedicated_units':18,'orders':len(orders),'statuses':summary,'active_schedule_rows':schedule['total'],'first_pickup':state['orders'][0]['start_at'],'last_pickup':state['orders'][-1]['start_at'],'first_order':state['orders'][0]['order_id'],'credential_file':str(credential_path)},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
