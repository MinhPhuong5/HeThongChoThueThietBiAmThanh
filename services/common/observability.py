"""Small, process-local technical metrics. Never log headers, bodies or raw URLs."""
import contextvars,json,os,re,shutil,threading,time,uuid
from collections import deque
from datetime import datetime,timezone
from pathlib import Path
from fastapi import APIRouter,Depends
from sqlalchemy import text,event
from common.runtime import Session,internal,settings,engine

request_id=contextvars.ContextVar('request_id',default='')
operation_id=contextvars.ContextVar('operation_id',default='')
business_kind=contextvars.ContextVar('business_kind',default='')
recent=deque(maxlen=10000)
query_samples=deque(maxlen=10000)
metrics_lock=threading.Lock()
heartbeat=None
boot=time.monotonic()
last_cpu=None

@event.listens_for(engine,'before_cursor_execute')
def query_started(connection,cursor,statement,parameters,context,executemany):
    # Keep timing only; statements and parameters may contain customer data.
    context.echo_started=time.monotonic()

@event.listens_for(engine,'after_cursor_execute')
def query_finished(connection,cursor,statement,parameters,context,executemany):
    stamp=time.monotonic()
    with metrics_lock:query_samples.append((stamp,(stamp-context.echo_started)*1000))

def identifier(value):return value if value and re.fullmatch(r'[A-Za-z0-9_-]{8,120}',value) else ''
def log(event,**fields):
    allowed={'status','duration_ms','result','error_code','route','attempt','worker_age_seconds'}
    entry={'timestamp':datetime.now(timezone.utc).isoformat(),'service':settings.service_name,'level':'ERROR' if fields.get('status',0)>=500 or fields.get('error_code') else 'INFO','event':event,'request_id':request_id.get(),'operation_id':operation_id.get(),'business_kind':business_kind.get()}
    entry.update({k:v for k,v in fields.items() if k in allowed})
    print(json.dumps(entry,ensure_ascii=False),flush=True)

def worker_alive():
    global heartbeat
    heartbeat=time.monotonic()

class RequestMetrics:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        headers=dict(scope.get('headers',[]));rid=identifier(headers.get(b'x-request-id',b'').decode('ascii','ignore')) or uuid.uuid4().hex
        rt=request_id.set(rid);ot=operation_id.set(identifier(headers.get(b'x-operation-id',b'').decode('ascii','ignore')))
        started=time.monotonic();status=500;sent=False
        async def wrapped(message):
            nonlocal status,sent
            if message['type']=='http.response.start':
                status=message['status'];sent=True;message['headers']=[*message.get('headers',[]),(b'x-request-id',rid.encode())]
            await send(message)
        try:await self.app(scope,receive,wrapped)
        except Exception:
            # Do not send or log exception text: driver errors may contain configuration/PII.
            if not sent:
                await wrapped({'type':'http.response.start','status':500,'headers':[(b'content-type',b'application/json')]})
                await send({'type':'http.response.body','body':json.dumps({'detail':'Dịch vụ tạm thời chưa sẵn sàng.','request_id':rid}).encode()})
        finally:
            duration=round((time.monotonic()-started)*1000,2)
            route=getattr(scope.get('route'),'path','unmatched')
            with metrics_lock:recent.append((time.monotonic(),status,duration))
            log('http_request',status=status,duration_ms=duration,result='error' if status>=400 else 'ok',route=route,error_code='HTTP_'+str(status) if status>=500 else None)
            request_id.reset(rt);operation_id.reset(ot)

def resources():
    global last_cpu
    result={};stamp=time.monotonic()
    try:
        stats=dict(line.split() for line in Path('/sys/fs/cgroup/cpu.stat').read_text().splitlines());usage=int(stats['usage_usec'])
        if last_cpu:result['cpu_percent']=round((usage-last_cpu[1])/((stamp-last_cpu[0])*10000),2)
        last_cpu=(stamp,usage)
        result['memory_bytes']=int(Path('/sys/fs/cgroup/memory.current').read_text())
        limit=Path('/sys/fs/cgroup/memory.max').read_text().strip();result['memory_limit_bytes']=int(limit) if limit!='max' else None
    except (OSError,ValueError,KeyError):pass
    disk=shutil.disk_usage('/data' if Path('/data').exists() else '/')
    result.update(disk_used_percent=round(100*disk.used/disk.total,2),disk_free_bytes=disk.free)
    return result

def technical_metrics():
    stamp=time.monotonic()
    with metrics_lock:
        window=[r for r in recent if stamp-r[0]<=300]
        queries=sorted(r[1] for r in query_samples if stamp-r[0]<=300)
    result={'service':settings.service_name,'status':'ok','uptime_seconds':round(stamp-boot),'resources':resources(),'requests_5m':len(window),'errors_5m':sum(r[1]>=500 for r in window),'worker_age_seconds':round(stamp-heartbeat,2) if heartbeat is not None else None}
    result['error_rate']=round(result['errors_5m']/max(1,len(window)),4)
    result['query_timing']={'samples':len(queries),'mean_ms':round(sum(queries)/max(1,len(queries)),3),'p95_ms':round(queries[int((len(queries)-1)*.95)],3) if queries else None,'scope':'owned DB execute duration; bounded 5-minute process window; no SQL text retained'}
    try:
        with Session() as db:
            result['database_connections']=db.scalar(text('SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()'))
            result['database_max_connections']=int(db.scalar(text('SHOW max_connections')))
    except Exception:result['status']='database_unavailable'
    return result

router=APIRouter()
@router.get('/internal/metrics',dependencies=[Depends(internal)])
def metrics():return technical_metrics()
