"""Nine separate authenticated workloads; bounded local TESTONLY data, terminal metrics only."""
import argparse,asyncio,json,subprocess,time,uuid,statistics
from datetime import datetime,timedelta
import httpx
from load_test import COMPOSE,ROOT,BASE,fixture,sql,percentile
SCENARIOS=('login','catalog','search-detail','availability-quote','booking','stock-race','admin','refunds','images')

async def main():
    parser=argparse.ArgumentParser();parser.add_argument('--label',required=True);parser.add_argument('--levels',type=int,nargs='+',default=[10,25,50,100]);parser.add_argument('--scenarios',nargs='+',choices=SCENARIOS,default=list(SCENARIOS));args=parser.parse_args()
    if any(x not in (10,25,50,100) for x in args.levels):raise ValueError('Reviewed levels only')
    data=await asyncio.to_thread(fixture)
    async with httpx.AsyncClient(base_url=BASE,timeout=45,limits=httpx.Limits(max_connections=120,max_keepalive_connections=110)) as client:
        async def login(account):
            response=await client.post('/api/auth/login',json={k:account[k] for k in ('email','password')});response.raise_for_status();return {'Authorization':'Bearer '+response.json()['access_token']}
        admin=await login(data['admin']);customer=await login(data['customer'])
        # Warm authentication is setup, excluded from ordinary website workloads.
        users=[]
        for offset in range(0,max(args.levels),4):users.extend(await asyncio.gather(*(login(a) for a in data['load_accounts'][offset:offset+4])))
        refund=json.loads(await asyncio.to_thread(subprocess.check_output,[*COMPOSE,'exec','-T','rental','python','/tests/browser_fixture.py','manual-refund',data['customer']['id']],cwd=ROOT,text=True))['id']
        product=data['product'];race=await client.post('/api/equipment/admin/types',headers=admin,json={'category_id':product['category_id'],'daily_rate':product['daily_rate'],'damaged_rate':200000,'lost_rate':600000,'name':'Load last unit '+uuid.uuid4().hex});race.raise_for_status();race=race.json()
        unit=await client.post('/api/equipment/admin/units',headers=admin,json={'type_id':race['id'],'code':'LD'+uuid.uuid4().hex[:8].upper()+'-0001'});unit.raise_for_status()
        for scenario in args.scenarios:
            for level in args.levels:
                timings={};codes={};errors=[];operations=[];samples=[];peak_db={};pressure=False;finished=asyncio.Event()
                async def measured(label,method,path,headers,**kw):
                    before=time.monotonic()
                    try:
                        response=await client.request(method,path,headers=headers,**kw);codes[response.status_code]=codes.get(response.status_code,0)+1
                        if response.status_code>=500 or response.status_code in (401,403,429):errors.append(str(response.status_code))
                        return response
                    except httpx.HTTPError:errors.append('timeout/network');return None
                    finally:timings.setdefault(label,[]).append((time.monotonic()-before)*1000)
                async def monitor():
                    nonlocal pressure
                    while not finished.is_set():
                        rows=await asyncio.to_thread(subprocess.check_output,['docker','stats','--no-stream','--format','{{json .}}',*containers],cwd=ROOT,text=True)
                        for row in map(json.loads,rows.splitlines()):
                            samples.append(row)
                            if float(row['MemPerc'].rstrip('%'))>90:pressure=True
                        health=await client.get('/api/rental/admin/system',headers=admin);health.raise_for_status()
                        for name,value in health.json()['services'].items():peak_db[name]=max(peak_db.get(name,0),value['database_connections'])
                        if not finished.is_set():await asyncio.sleep(.5)
                containers=(await asyncio.to_thread(subprocess.check_output,['docker','ps','-q','--filter','label=com.docker.compose.project=audio-rental-tests'],cwd=ROOT,text=True)).splitlines()
                task=asyncio.create_task(monitor());started=time.monotonic()
                # Disjoint periods avoid previous load holds reducing the next level's stock.
                day=datetime.fromisoformat(data['start'])+timedelta(days=7*args.levels.index(level))
                schedule={'start_at':day.strftime('%Y-%m-%d')+'T10:00:00+07:00','end_at':(day+timedelta(days=1)).strftime('%Y-%m-%d')+'T10:00:00+07:00','items':[{'type_id':race['id'] if scenario=='stock-race' else product['id'],'quantity':1}]}
                async def user(index):
                    headers=users[index]
                    if scenario=='login':
                        # Keep the gateway's rate and burst limits: enqueue the burst at 50/s,
                        # while password verification remains concurrently queued and bounded at 4.
                        await asyncio.sleep(index*.02)
                        await measured('login','POST','/api/auth/login',{},json={k:data['load_accounts'][index][k] for k in ('email','password')});return
                    if scenario in ('booking','stock-race'):
                        quote=await measured('quote','POST','/api/equipment/cart/quote',headers,json=schedule)
                        if quote is None or quote.status_code!=200 or not quote.json().get('valid'):return
                        operation=uuid.uuid4().hex;body={**schedule,'operation_id':operation,'quote_token':quote.json()['quote_token']}
                        responses=await asyncio.gather(*(measured('accept','POST','/api/rental/rentals',headers,json=body) for _ in range(2)))
                        ids=[r.json()['order_id'] for r in responses if r is not None and r.status_code==202]
                        assert len(set(ids))<=1,'Duplicate stable intent';operations.append((operation,headers,time.monotonic(),ids[0] if ids else None));return
                    for _ in range(3):
                        if pressure:return
                        if scenario=='catalog':await measured('catalog','GET','/api/equipment/catalog?page_size=20',headers)
                        elif scenario=='search-detail':
                            await measured('search','GET','/api/equipment/catalog',headers,params={'search':product['name']});await measured('detail','GET','/api/equipment/catalog/'+product['id'],headers)
                        elif scenario=='availability-quote':
                            await measured('availability','GET','/api/equipment/availability',headers,params={'type_id':product['id'],**{k:schedule[k] for k in ('start_at','end_at')}});await measured('quote','POST','/api/equipment/cart/quote',headers,json=schedule)
                        elif scenario=='admin':
                            await measured('inventory','GET','/api/equipment/admin/types?page_size=20',admin);await measured('orders','GET','/api/rental/rentals?page_size=20',admin)
                        elif scenario=='refunds':
                            await measured('refund-list','GET','/api/payment/admin/refunds?page_size=20',admin);await measured('refund-detail','GET','/api/payment/refunds/'+refund,customer)
                        elif scenario=='images':await measured('image','GET',product['image_url'],headers)
                await asyncio.gather(*(user(i) for i in range(level)));request_elapsed=time.monotonic()-started
                completed=[];states={};remaining=list(operations);deadline=time.monotonic()+90
                while remaining and time.monotonic()<deadline:
                    for operation,headers,before,order in list(remaining):
                        response=await client.get('/api/rental/operations/'+operation,headers=headers);response.raise_for_status();state=response.json()['state']
                        if state in ('COMPLETED','FAILED'):
                            completed.append((time.monotonic()-before)*1000);states[state]=states.get(state,0)+1;remaining.remove((operation,headers,before,order))
                    if remaining:await asyncio.sleep(.2)
                finished.set();await task;assert not remaining,'Saga did not settle within 90s'
                if scenario=='booking':assert len(operations)==level and states.get('COMPLETED',0)==level,'Not all sufficiently stocked stable booking intents completed'
                assert samples and peak_db,'Resource sampling incomplete'
                overlap=await asyncio.to_thread(sql,'equipment',"SELECT count(*) FROM reservations a JOIN reservations b ON a.unit_id=b.unit_id AND a.id<b.id AND a.active AND b.active AND tstzrange(a.start_at,a.end_at,'[)') && tstzrange(b.start_at,b.end_at,'[)')")
                assert overlap=='0','Overlapping physical allocation'
                if scenario=='stock-race':assert states.get('COMPLETED',0)==1,'Exactly one intent must win the last unit'
                health=(await client.get('/api/rental/admin/system',headers=admin)).json()
                values=[v for group in timings.values() for v in group]
                resource={}
                for row in samples:
                    item=resource.setdefault(row['Name'],{'cpu_peak_percent':0,'memory_peak_percent':0,'memory_usage':row['MemUsage']})
                    item['cpu_peak_percent']=max(item['cpu_peak_percent'],float(row['CPUPerc'].rstrip('%')));item['memory_peak_percent']=max(item['memory_peak_percent'],float(row['MemPerc'].rstrip('%')))
                print(json.dumps({'label':args.label,'scenario':scenario,'VU':level,'requests':len(values),'elapsed_seconds':round(request_elapsed,2),'rps':round(len(values)/request_elapsed,2),'timings':{k:{'count':len(v),'p50_ms':percentile(v,.5),'p95_ms':percentile(v,.95),'p99_ms':percentile(v,.99)} for k,v in timings.items()},'http_codes':codes,'system_errors':len(errors),'saga_completion_p95_ms':percentile(completed,.95),'saga_states':states,'unique_intents':len(operations),'overlap':0,'resources':resource,'peak_db_connections':peak_db,'business_queue':health['business_queue'],'query_timings':{k:v.get('query_timing') for k,v in health['services'].items()},'limitations':'Local bounded bursts; sampled peaks; Saga completion includes polling delay; no production/server SLO claim'},ensure_ascii=False),flush=True)
                if pressure or len(errors)/max(1,len(values))>.1:raise RuntimeError('Safety stop: memory >90% or system errors >10%; do not increase load')
if __name__=='__main__':asyncio.run(main())
