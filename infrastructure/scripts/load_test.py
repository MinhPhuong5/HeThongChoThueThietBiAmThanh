"""Bounded load against the isolated local gateway. Prints results, never writes reports."""
import argparse,asyncio,json,statistics,subprocess,time,uuid,re
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[2]
COMPOSE=['docker','compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']
BASE='http://127.0.0.1:18090'
def fixture():
    return json.loads(subprocess.check_output([*COMPOSE,'exec','-T','rental','python','/tests/browser_fixture.py','prepare-load'],cwd=ROOT,text=True))
def sql(service,statement):
    return subprocess.check_output([*COMPOSE,'exec','-T',service+'-db','psql','-U',service,'-d',service+'_db','-At','-c',statement],cwd=ROOT,text=True).strip()
def percentile(values,p):return round(sorted(values)[max(0,min(len(values)-1,int((len(values)-1)*p)))],2) if values else 0
async def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seconds',type=int,default=10);parser.add_argument('--levels',type=int,nargs='+',default=[10,25,50,100]);args=parser.parse_args()
    if not 1<=args.seconds<=60 or any(n not in (10,25,50,100) for n in args.levels):raise ValueError('Use bounded, reviewed load levels only.')
    data=fixture();timeout=httpx.Timeout(20)
    async with httpx.AsyncClient(base_url=BASE,timeout=timeout,limits=httpx.Limits(max_connections=120,max_keepalive_connections=110)) as client:
        async def login(role):
            result=await client.post('/api/auth/login',json={k:data[role][k] for k in ('email','password')});result.raise_for_status();return {'Authorization':'Bearer '+result.json()['access_token']}
        customer,admin=await login('customer'),await login('admin')
        schedule={'start_at':data['start']+'T10:00:00+07:00','end_at':data['end']+'T10:00:00+07:00','items':[{'type_id':data['product']['id'],'quantity':1}]}
        operation_ids=[];order_ids=[]
        containers=subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.project=audio-rental-tests'],cwd=ROOT,text=True).splitlines()
        def docker_sample():
            rows=subprocess.check_output(['docker','stats','--no-stream','--format','{{json .}}',*containers],cwd=ROOT,text=True).splitlines()
            return list(map(json.loads,rows))
        def memory_bytes(value):
            match=re.match(r'([0-9.]+)([KMGT]?i?B)',value.strip().split('/')[0].strip())
            if not match:return 0
            return float(match[1])*{'B':1,'kB':1000,'KB':1000,'KiB':1024,'MB':1000000,'MiB':1048576,'GB':1000000000,'GiB':1073741824,'TB':1000000000000,'TiB':1099511627776}.get(match[2],1)
        for level in args.levels:
            samples=[];peak_db={};finished=asyncio.Event();pressure=asyncio.Event()
            async def monitor():
                while not finished.is_set():
                    try:
                        rows=await asyncio.to_thread(docker_sample);samples.extend(rows)
                        if any(float(row['MemPerc'].rstrip('%'))>90 for row in rows):pressure.set()
                        health=await client.get('/api/rental/admin/system',headers=admin)
                        if health.status_code==200:
                            for name,metric in health.json()['services'].items():peak_db[name]=max(peak_db.get(name,0),metric.get('database_connections',0))
                    except (httpx.HTTPError,subprocess.SubprocessError,ValueError):pass
                    if not finished.is_set():await asyncio.sleep(.5)
            monitor_task=asyncio.create_task(monitor())
            times=[];codes={};timeouts=0;business=0;started=time.monotonic();deadline=started+args.seconds
            async def request(method,path,headers=customer,**kwargs):
                nonlocal timeouts,business
                before=time.monotonic()
                try:
                    response=await client.request(method,path,headers=headers,**kwargs);codes[response.status_code]=codes.get(response.status_code,0)+1
                    if response.status_code==409:business+=1
                    return response
                except httpx.HTTPError:timeouts+=1;return None
                finally:times.append((time.monotonic()-before)*1000)
            async def user(index):
                await asyncio.sleep(index/max(1,level)*2)
                login_response=await request('POST','/api/auth/login',json={k:data['load_accounts'][index][k] for k in ('email','password')})
                if login_response is None or login_response.status_code!=200:return
                user_headers={'Authorization':'Bearer '+login_response.json()['access_token']}
                # One stable intent is submitted twice. Replay must not create a second order.
                quote=await request('POST','/api/equipment/cart/quote',headers=user_headers,json=schedule)
                if quote is not None and quote.status_code==200 and quote.json().get('valid'):
                    oid=uuid.uuid4().hex;operation_ids.append(oid);payload={**schedule,'quote_token':quote.json()['quote_token'],'operation_id':oid}
                    results=await asyncio.gather(request('POST','/api/rental/rentals',headers=user_headers,json=payload),request('POST','/api/rental/rentals',headers=user_headers,json=payload))
                    accepted=[r.json()['order_id'] for r in results if r is not None and r.status_code==202]
                    if accepted:
                        assert len(set(accepted))==1,'Duplicate orders for one intent';order_ids.append(accepted[0])
                while time.monotonic()<deadline and not pressure.is_set():
                    for path,headers in [('/api/equipment/catalog?page=1',user_headers),('/api/equipment/catalog?search='+data['product']['name'],user_headers),('/api/equipment/catalog/'+data['product']['id'],user_headers),('/demo/products/accessory-01.svg',user_headers),('/api/rental/rentals?page_size=20',user_headers),('/api/rental/admin/customers?page_size=20',admin)]:
                        await request('GET',path,headers)
                    await request('GET','/api/equipment/availability',headers=user_headers,params={'type_id':data['product']['id'],'start_at':schedule['start_at'],'end_at':schedule['end_at']})
                    await request('POST','/api/equipment/cart/quote',headers=user_headers,json=schedule)
            await asyncio.gather(*(user(i) for i in range(level)))
            elapsed=time.monotonic()-started
            health=await client.get('/api/rental/admin/system',headers=admin);health.raise_for_status();metrics=health.json()
            finished.set();await monitor_task
            peak={}
            for row in samples:
                name=row['Name'];item=peak.setdefault(name,{'Name':name,'peak_cpu_percent':0,'peak_memory_bytes':0,'peak_memory_percent':0,'samples':0})
                item['peak_cpu_percent']=max(item['peak_cpu_percent'],float(row['CPUPerc'].rstrip('%')));item['peak_memory_bytes']=max(item['peak_memory_bytes'],round(memory_bytes(row['MemUsage'])));item['peak_memory_percent']=max(item['peak_memory_percent'],float(row['MemPerc'].rstrip('%')));item['samples']+=1
            resources=list(peak.values())
            assert resources and peak_db,'Resource/DB sampling unavailable; cannot claim a complete load measurement'
            scoped=','.join("'"+oid+"'" for oid in operation_ids)
            pending=int(sql('rental',f"SELECT count(*) FROM saga_operations WHERE id IN ({scoped}) AND state='PENDING'")) if scoped else 0
            errors=timeouts+sum(n for code,n in codes.items() if code>=500 or code in (401,403,429))
            print(json.dumps({'users':level,'elapsed_seconds':round(elapsed,2),'requests':len(times),'rps':round(len(times)/elapsed,2),'mean_ms':round(statistics.mean(times),2),'p50_ms':percentile(times,.5),'p95_ms':percentile(times,.95),'p99_ms':percentile(times,.99),'system_errors':errors,'timeouts':timeouts,'business_conflicts':business,'http_codes':codes,'resource_sampling':'sampled peaks during load, approximately every 2-3 seconds','resources':resources,'peak_db_connections':peak_db,'global_business_queue':metrics['business_queue'],'load_pending':pending,'query_timings':{name:metric.get('query_timing') for name,metric in metrics['services'].items()}},ensure_ascii=False),flush=True)
            if errors/max(1,len(times))>.1:print('STOP: system error rate exceeded 10%; do not increase load.',flush=True);break
            if pressure.is_set():print('STOP: memory pressure exceeded 90%.',flush=True);break
        # Let durable workers finish without extending business TTLs or changing their algorithms.
        deadline=time.monotonic()+90
        unfinished=set(operation_ids)
        while unfinished and time.monotonic()<deadline:
            for oid in list(unfinished):
                op=await client.get('/api/rental/operations/'+oid,headers=admin)
                if op.status_code==200 and op.json()['state'] in ('COMPLETED','FAILED'):unfinished.remove(oid)
            if unfinished:await asyncio.sleep(1)
        ids=','.join("'"+oid+"'" for oid in operation_ids)
        assert len(set(order_ids))==len(order_ids),'Same order created for distinct accepted IDs'
        assert not unfinished,'Workers did not settle within the bounded observation window'
        assert int(sql('rental',f'SELECT count(*) FROM saga_operations WHERE id IN ({ids})'))==len(operation_ids)
        assert sql('equipment',"SELECT count(*) FROM reservations a JOIN reservations b ON a.unit_id=b.unit_id AND a.id<b.id AND a.active AND b.active AND tstzrange(a.start_at,a.end_at,'[)') && tstzrange(b.start_at,b.end_at,'[)')")=='0'
        order_filter=','.join("'"+oid+"'" for oid in order_ids)
        assert int(sql('rental',f'SELECT count(*) FROM rental_orders WHERE id IN ({order_filter})'))==len(order_ids)
        assert sql('rental',"SELECT count(*) FROM (SELECT order_id,kind,count(*) FROM workflow_records WHERE order_id IN ("+order_filter+") AND kind IN ('HANDOVER','RETURN') GROUP BY order_id,kind HAVING count(*)>1) q")=="0"
        print(json.dumps({'correctness':'PASS','stable_intents':len(operation_ids),'unique_orders':len(order_ids),'overlapping_active_reservations':0,'unfinished_intents':0,'duplicate_handover_return_records':0}),flush=True)
if __name__=='__main__':asyncio.run(main())
