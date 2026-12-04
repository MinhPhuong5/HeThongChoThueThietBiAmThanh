import json,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
from fastapi import APIRouter,Depends
from sqlalchemy import select,func
from common.runtime import Session,admin,now
from common.http import call
from common.observability import technical_metrics
from app.models import Saga

router=APIRouter(prefix='/admin/system',dependencies=[Depends(admin)])
def threshold(name,default):return float(os.environ.get(name,str(default)))
@router.get('')
def system():
    limits={'worker_seconds':threshold('ALERT_WORKER_SECONDS',90),'saga_seconds':threshold('ALERT_SAGA_SECONDS',300),'retry_attempts':threshold('ALERT_RETRY_ATTEMPTS',10),'disk_warning_percent':threshold('ALERT_DISK_WARNING_PERCENT',80),'disk_critical_percent':threshold('ALERT_DISK_CRITICAL_PERCENT',90),'error_rate':threshold('ALERT_ERROR_RATE',0.05),'backup_hours':threshold('ALERT_BACKUP_HOURS',26)}
    services={'rental':technical_metrics()};alerts=[]
    def fetch(name):
        try:return name,call(name,'GET','/internal/metrics')
        except Exception:return name,{'service':name,'status':'unavailable'}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for name,result in pool.map(fetch,['equipment','revenue']):services[name]=result
    try:
        response=httpx.get('http://nginx/api/rental/health',timeout=3);gateway=response.status_code==200
    except Exception:gateway=False
    if not gateway:alerts.append({'code':'GATEWAY_UNAVAILABLE','level':'critical'})
    for name,metrics in services.items():
        if metrics['status']!='ok':alerts.append({'service':name,'code':'SERVICE_OR_DATABASE_UNAVAILABLE','level':'critical'})
        age=metrics.get('worker_age_seconds')
        if name!='revenue' and (age is None or age>limits['worker_seconds']):alerts.append({'service':name,'code':'WORKER_STALE','level':'critical'})
        used=metrics.get('resources',{}).get('disk_used_percent',0)
        if used>=limits['disk_warning_percent']:alerts.append({'service':name,'code':'DISK_SPACE','level':'critical' if used>=limits['disk_critical_percent'] else 'warning'})
        if metrics.get('requests_5m',0)>=20 and metrics.get('error_rate',0)>limits['error_rate']:alerts.append({'service':name,'code':'API_ERROR_RATE','level':'warning'})
    with Session() as db:
        rows=db.execute(select(func.count(),func.min(Saga.created_at),func.max(Saga.attempts)).where(Saga.state=='PENDING',Saga.workflow_version=='OFFLINE_V1')).one()
        oldest=max(0,(now()-rows[1]).total_seconds()) if rows[1] else 0
        queue={'pending':rows[0],'oldest_seconds':round(oldest),'max_attempts':rows[2] or 0}
    if oldest>limits['saga_seconds']:alerts.append({'code':'SAGA_STALLED','level':'warning'})
    if queue['max_attempts']>=limits['retry_attempts']:alerts.append({'code':'SAGA_RETRY_LIMIT','level':'critical'})
    try:
        backup=json.loads((Path('/data/operations')/('backup-status-'+os.environ.get('APP_PROJECT_NAME','audio-rental')+'.json')).read_text())
        from datetime import datetime
        age=(now()-datetime.fromisoformat(backup['at'])).total_seconds()/3600
        if not backup.get('verified') or age>limits['backup_hours']:alerts.append({'code':'BACKUP_FAILED_OR_STALE','level':'warning'})
    except (OSError,ValueError,KeyError):backup=None;alerts.append({'code':'BACKUP_NOT_VERIFIED','level':'warning'})
    if backup and not backup.get('offsite_configured'):alerts.append({'code':'OFFSITE_NOT_CONFIGURED','level':'warning'})
    elif backup and not backup.get('offsite_verified'):alerts.append({'code':'OFFSITE_NOT_VERIFIED','level':'warning'})
    return {'services':services,'gateway':gateway,'business_queue':queue,'backup':backup,'thresholds':limits,'alerts':alerts,'at':now()}
