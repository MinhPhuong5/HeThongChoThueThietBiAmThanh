"""Explicit, replay-safe demo revenue. Uses existing products and the Revenue event API.

No rental/customer/unit records are created. DEMO order/source IDs identify every
synthetic fact. This command is never called by start.bat or normal app startup.
"""
import argparse
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time as clock
from zoneinfo import ZoneInfo
from zipfile import ZipFile
import httpx

ROOT=Path(__file__).resolve().parents[2]
VN=ZoneInfo('Asia/Ho_Chi_Minh')

def run(command,**kwargs):
    return subprocess.run(command,cwd=ROOT,check=True,capture_output=True,text=True,encoding='utf-8',**kwargs).stdout

def operator_headers(compose):
    code="""import json,jwt;from pathlib import Path;from datetime import timedelta;from sqlalchemy import select;from common.runtime import Session,settings,now;from app.models import User
with Session() as db:
 user=db.scalar(select(User).where(User.role=='ADMIN'));assert user is not None,'An existing ADMIN is required'
 value=jwt.encode(dict(sub=user.id,role=user.role,iat=now(),exp=now()+timedelta(minutes=30),iss=settings.jwt_issuer,aud=settings.jwt_audience),Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
 print(json.dumps({'Authorization':'Bearer '+value}))
"""
    # Credentials stay in process memory, never in the saved plan or terminal.
    return json.loads(run([*compose,'exec','-T','rental','python','-c',code]))

def allocate(amount,weights):
    total=sum(weights);result=[amount*w//total for w in weights]
    for i in sorted(range(len(weights)),key=lambda i:(-(amount*weights[i]%total),i))[:amount-sum(result)]:result[i]+=1
    return result

def build_plan(start,end,products,categories,project):
    prefix=f'DEMO-{start:%Y%m%d}-{end:%Y%m%d}'
    events=[];sequence=0;limit=datetime.combine(end,time.max,VN)
    for day in range((end-start).days+1):
        for index in range(2+day%4):
            number=sequence;sequence+=1
            order_id=f'{prefix}-{sequence:04d}'
            handover=datetime.combine(start+timedelta(days=day),time(8,30),VN)+timedelta(hours=2*index)
            duration=1+number%3
            selected=[products[(number*7+i*11)%len(products)] for i in range(min(1+number%3,len(products)))]
            # Very small catalogues can map different offsets to the same product.
            selected=list({p['id']:p for p in selected}.values())
            quantities=[1+(number+i)%3 for i in range(len(selected))]
            weights=[p['daily_rate']*q for p,q in zip(selected,quantities)]
            def line(p,kind,amount,quantity=0):
                return dict(kind=kind,product_id=p['id'],product_name=p['name'],category_id=p['category_id'],category_name=categories[p['category_id']],daily_rate=p['daily_rate'],quantity=quantity,amount=amount)
            address=f'{number%90+1} Đường Kiểm Thử, Phường Demo {number%5+1}, TP. Hồ Chí Minh'
            def event(stage,at,lines):
                return dict(delivery_address=address,shipping_fee=30000 if stage=='HANDOVER' else 0,source_id=f'{order_id}-{stage}',order_id=order_id,customer_id=f'DEMO-CUSTOMER-{number%12+1:02d}',stage=stage,occurred_at=at.isoformat(),total=sum(l['amount'] for l in lines),lines=lines)
            rental=[line(p,'RENTAL',w*duration,q) for p,w,q in zip(selected,weights,quantities)]
            shipping=[line(p,'SHIPPING',amount) for p,amount in zip(selected,allocate(30000,weights)) if amount]
            events.append(event('HANDOVER',handover,[*rental,*shipping]))
            late_hours=3+number%3 if number%4==0 else 0
            returned=handover+timedelta(days=duration,hours=late_hours)
            if returned<=limit:
                fee=int((Decimal(sum(weights))*max(0,late_hours-2)/Decimal(24)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
                charges=[line(p,'OVERDUE',amount) for p,amount in zip(selected,allocate(fee,weights)) if amount]
                if number%9==0:
                    product=selected[0];rate='lost_rate' if number%18==0 else 'damaged_rate'
                    if product[rate]:charges.append(line(product,'COMPENSATION',product[rate]))
                events.append(event('RETURN',returned,charges))
    totals={kind:sum(l['amount'] for e in events for l in e['lines'] if l['kind']==kind) for kind in ('RENTAL','OVERDUE','COMPENSATION','SHIPPING')}
    return dict(version=2,project=project,start=start.isoformat(),end=end.isoformat(),prefix=prefix,orders=sequence,events=events,expected=totals)

def deliver(compose,events):
    code="""import json,sys,httpx;from common.runtime import settings
events=json.load(sys.stdin)
with httpx.Client(base_url=settings.revenue_url,headers={'X-Service-Token':settings.internal_token},timeout=15) as client:
 for index,event in enumerate(events):
  response=client.post('/internal/events',json=event)
  if response.status_code!=200:raise RuntimeError('Demo event rejected at index '+str(index)+'; HTTP '+str(response.status_code))
print(json.dumps({'accepted':len(events)}))
"""
    return json.loads(run([*compose,'exec','-T','rental','python','-c',code],input=json.dumps(events)))

def verify(client,headers,plan):
    params=dict(start=plan['start'],end=plan['end'],search=plan['prefix'])
    expected=plan['expected'];summary=None
    for grain in ('day','month','quarter','year'):
        response=client.get('/api/revenue/admin/report',headers=headers,params={**params,'grain':grain});response.raise_for_status();report=response.json()
        summary=report['summary']
        assert all(summary[k.lower()]==amount for k,amount in expected.items())
        assert summary['rental_revenue']==expected['RENTAL']+expected['OVERDUE']
        assert summary['total']==sum(expected.values())
        assert sum(p['total'] for p in report['periods'])==summary['total']
        assert sum(p['total'] for p in report['products'])==summary['total']
        assert sum(p['total'] for p in report['categories'])==summary['total']
    response=client.get('/api/revenue/admin/entries',headers=headers,params={**params,'page_size':100});response.raise_for_status();first=response.json()
    assert first['total']==sum(len(e['lines']) for e in plan['events'])
    ids=set()
    for page in range(1,first['total_pages']+1):
        response=client.get('/api/revenue/admin/entries',headers=headers,params={**params,'page_size':100,'page':page});response.raise_for_status()
        for entry in response.json()['items']:assert entry['id'] not in ids;ids.add(entry['id'])
    response=client.get('/api/revenue/admin/export',headers=headers,params=params);response.raise_for_status()
    with ZipFile(io.BytesIO(response.content)) as workbook:assert len([n for n in workbook.namelist() if n.startswith('xl/worksheets/')])==7
    return dict(summary=summary,entries=len(ids),pages=first['total_pages'])

def wait_ready(client,headers):
    for _ in range(60):
        try:
            response=client.get('/api/revenue/admin/report',headers=headers)
            if response.status_code==200:return
            if response.status_code in (401,403):response.raise_for_status()
        except httpx.RequestError:pass
        clock.sleep(1)
    raise RuntimeError('Revenue did not become ready after backup; no demo event was sent')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',default='audio-rental')
    parser.add_argument('--url',default='http://127.0.0.1:8001')
    parser.add_argument('--start',type=date.fromisoformat)
    parser.add_argument('--end',type=date.fromisoformat)
    parser.add_argument('--backup',type=Path,help='Reuse an already verified pre-seed snapshot of this project')
    parser.add_argument('--apply',action='store_true',help='Back up the project, then persist the demo events')
    args=parser.parse_args()
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*',args.project):parser.error('Invalid project')
    end=args.end or datetime.now(VN).date()-timedelta(days=1);start=args.start or end-timedelta(days=28)
    if not 1<=(end-start).days+1<=90 or end>=datetime.now(VN).date():parser.error('Use 1–90 completed days before today')
    compose=['docker','compose','-p',args.project,'-f','docker-compose.yml']
    path=ROOT/'storage/operations'/f'revenue-demo-{args.project}-{start}-{end}.json'
    headers=operator_headers(compose)
    with httpx.Client(base_url=args.url,timeout=30,trust_env=False) as client:
        if path.exists():
            plan=json.loads(path.read_text(encoding='utf-8'))
            assert (plan['project'],plan['start'],plan['end'])==(args.project,start.isoformat(),end.isoformat())
        else:
            response=client.get('/api/equipment/categories');response.raise_for_status();categories={c['id']:c['name'] for c in response.json()}
            products=[];page=1
            while True:
                response=client.get('/api/equipment/admin/types',headers=headers,params=dict(status='ACTIVE',page_size=100,page=page));response.raise_for_status();data=response.json()
                products.extend(p for p in data['items'] if p['category_id'] in categories)
                if page>=data['total_pages']:break
                page+=1
            if not products:raise RuntimeError('No active products/categories available')
            plan=build_plan(start,end,products,categories,args.project)
            path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
        preview={k:plan[k] for k in ('start','end','prefix','orders','expected')}
        preview.update(events=len(plan['events']),entries=sum(len(e['lines']) for e in plan['events']),products=len({l['product_id'] for e in plan['events'] for l in e['lines']}),categories=len({l['category_id'] for e in plan['events'] for l in e['lines']}))
        print(json.dumps({'preview':preview,'plan_file':str(path)},ensure_ascii=False),flush=True)
        if not args.apply:return
        if args.backup:
            from backup.snapshots import open_snapshot,key_bytes
            with tempfile.TemporaryDirectory() as folder:
                manifest=open_snapshot(args.backup,Path(folder),key_bytes(ROOT/'.secrets/backup.key'))
            if manifest.get('project')!=args.project or 'revenue' not in manifest.get('databases',{}):raise RuntimeError('Backup belongs to a different project or architecture')
        else:
            subprocess.run([sys.executable,'infrastructure/scripts/backup/snapshots.py','backup','--project',args.project,'--compose','docker-compose.yml'],cwd=ROOT,check=True)
        wait_ready(client,headers)
        before=client.get('/api/revenue/admin/entries',headers=headers);before.raise_for_status();before_count=before.json()['total']
        deliver(compose,plan['events'])
        verified=verify(client,headers,plan)
        after=client.get('/api/revenue/admin/entries',headers=headers);after.raise_for_status();after_count=after.json()['total']
        deliver(compose,plan['events'])  # Exercise replay using exactly the persisted snapshot plan.
        # Concurrent real transactions must not be mistaken for duplicate demo rows.
        replay=client.get('/api/revenue/admin/entries',headers=headers,params={'search':plan['prefix']});replay.raise_for_status();assert replay.json()['total']==verified['entries']
        print(json.dumps({'applied':True,'before_entries':before_count,'after_entries':after_count,'replay_did_not_duplicate':True,'verified_day_month_quarter_year_and_excel':True,**verified},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
