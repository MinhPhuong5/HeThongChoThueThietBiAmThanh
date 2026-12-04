"""Read-only acceptance of local data preservation, routes and offline revenue."""
import argparse,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
import httpx
from backup.snapshots import ROOT,counts,sql,open_snapshot,key_bytes
COMPOSE=['docker','compose','-p','audio-rental','--env-file','.env','-f','docker-compose.yml']

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--snapshot',type=Path,required=True);args=parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:manifest=open_snapshot(args.snapshot,Path(folder),key_bytes(ROOT/'.secrets/backup.key'))
    assert manifest['project']=='audio-rental'
    for service,head in {'rental':'0005','equipment':'0008','revenue':'rev0001'}.items():
        actual=counts(COMPOSE,service)
        for table,number in manifest['databases'][service]['counts'].items():assert actual[table]==number,(service,table,'row count differs from pre-upgrade snapshot')
        assert sql(COMPOSE,service,'SELECT version_num FROM alembic_version')==head
    # A short-lived local operator token, kept in subprocess memory; no passwords reset,
    # no role/account writes, no token printed or persisted.
    code="""import json,jwt;from pathlib import Path;from datetime import timedelta;from sqlalchemy import select;from common.runtime import Session,settings,now;from app.models import User
with Session() as db:
 user=db.scalar(select(User).where(User.role=='ADMIN'));assert user is not None
 value=jwt.encode(dict(sub=user.id,role=user.role,iat=now(),exp=now()+timedelta(minutes=3),iss=settings.jwt_issuer,aud=settings.jwt_audience),Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
 print(json.dumps({'Authorization':'Bearer '+value}))
"""
    headers=json.loads(subprocess.check_output([*COMPOSE,'exec','-T','rental','python','-c',code],cwd=ROOT,text=True))
    with httpx.Client(base_url='http://127.0.0.1:8001',timeout=30,trust_env=False) as client:
        for path in ('/login','/admin','/admin/revenue'):
            response=client.get(path);assert response.status_code==200 and '<div id="root">' in response.text
        assert client.get('/api/rental/internal/metrics').status_code==404
        assert client.get('/api/payment/admin/refunds').status_code==404
        refunds=client.get('/api/revenue/admin/report',headers=headers)
        assert refunds.status_code==200, 'Admin revenue route status: '+str(refunds.status_code)
        assert 'no-store' in {value.strip().lower() for value in refunds.headers.get('cache-control','').split(',')}, 'Revenue response must prohibit caching'
        for name,digest in manifest['files']['products'].items():
            response=client.get('/demo/products/'+name);assert response.status_code==200 and hashlib.sha256(response.content).hexdigest()==digest
        health=client.get('/api/rental/admin/system',headers=headers);assert health.status_code==200
        data=health.json();assert set(data['services'])=={'rental','equipment','revenue'} and all(v['status']=='ok' for v in data['services'].values())
        assert data['backup']['verified'] and 'refunds' not in data
        print(json.dumps({'local_gateway':8001,'schema_revisions':{'rental':'0005','equipment':'0008','revenue':'rev0001'},'pre_upgrade_table_counts_preserved':True,'product_files_http_hashes_preserved':len(manifest['files']['products']),'payment_routes_removed':True,'revenue_monitoring_available':True,'alerts':[a['code'] for a in data['alerts']],'data_mutations_by_check':0},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
