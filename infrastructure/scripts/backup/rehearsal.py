"""Restore proof with a genuinely pending business Saga, using isolated data only."""
import hashlib,json,subprocess,sys,time,uuid
from pathlib import Path
import httpx
from snapshots import ROOT
COMPOSE=['docker','compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml']
def run(command):
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:raise RuntimeError('Rehearsal step failed: '+result.stderr[-500:])
    return result.stdout.strip()
project='echo-restore-'+uuid.uuid4().hex[:10];key='backup-'+uuid.uuid4().hex;target=None
try:
    accounts=json.loads(run([*COMPOSE,'exec','-T','rental','python','/tests/browser_fixture.py','prepare']))
    with httpx.Client(base_url='http://127.0.0.1:18090') as source:
        auth=source.post('/api/auth/login',json={k:accounts['admin'][k] for k in ('email','password')});auth.raise_for_status();headers={'Authorization':'Bearer '+auth.json()['access_token']}
        product_url=run([*COMPOSE,'exec','-T','equipment-db','psql','-U','equipment','-d','equipment_db','-At','-c',"SELECT image_url FROM equipment_types WHERE image_url LIKE '/api/equipment/media/products/%' LIMIT 1"])
        evidence=run([*COMPOSE,'exec','-T','rental-db','psql','-U','rental','-d','rental_db','-At','-c','SELECT id FROM compensation_evidence LIMIT 1'])
        refund_evidence=run([*COMPOSE,'exec','-T','payment-db','psql','-U','payment','-d','payment_db','-At','-c','SELECT id FROM refund_evidence LIMIT 1'])
        refund_response=source.get('/api/payment/admin/refund-evidence/'+refund_evidence,headers=headers) if refund_evidence else None
        if refund_response is not None:refund_response.raise_for_status()
        refund_hash=hashlib.sha256(refund_response.content).hexdigest() if refund_response is not None else None
        product_hash=hashlib.sha256(source.get(product_url).content).hexdigest() if product_url else None
        evidence_hash=hashlib.sha256(source.get('/api/rental/evidence/'+evidence,headers=headers).content).hexdigest() if evidence else None
    type_id=run([*COMPOSE,'exec','-T','rental','python','/tests/recovery_stock.py'])
    run([*COMPOSE,'stop','equipment'])
    run([*COMPOSE,'exec','-T','rental','python','/tests/recovery_steps.py','prepare',key,type_id])
    snapshot=json.loads(run([sys.executable,'infrastructure/scripts/backup/snapshots.py','backup','--output','.test-artifacts/backups','--offsite','.test-artifacts/offsite-copy','--offsite-test']))
    restore_started=time.monotonic()
    restored=json.loads(run([sys.executable,'infrastructure/scripts/backup/snapshots.py','restore',snapshot['snapshot'],'--project',project,'--port','18091']))
    target=['docker','compose','-p',project]
    for filename in restored['compose_files']:target+=['-f',filename]
    container=run([*target,'ps','-q','rental'])
    run(['docker','cp','tests/recovery_steps.py',container+':/tmp/recovery_steps.py'])
    run([*target,'exec','-T','-e','RECOVERY_TIMEOUT_SECONDS=180','rental','python','/tmp/recovery_steps.py','booked',key])
    rental_assert="from common.runtime import Session;from app.models import Saga,Item;from sqlalchemy import select,func;db=Session();op=db.get(Saga,'"+key+"');assert op.state=='COMPLETED';assert db.scalar(select(func.count()).select_from(Item).where(Item.order_id==op.order_id))==1;print('PASS restored Saga completed once')"
    print(run([*target,'exec','-T','rental','python','-c',rental_assert]),flush=True)
    equipment_assert="from common.runtime import Session;from app.models import Group,Reservation;from sqlalchemy import select,func;db=Session();assert db.get(Group,'"+key+"-hold');assert db.scalar(select(func.count()).select_from(Reservation).where(Reservation.group_id=='"+key+"-hold'))==1;print('PASS restored reservation allocated once')"
    print(run([*target,'exec','-T','equipment','python','-c',equipment_assert]),flush=True)
    with httpx.Client(base_url='http://127.0.0.1:18091') as client:
        assert client.get('/login').status_code==200
        assert client.get('/api/rental/admin/system').status_code==401
        assert client.get('/api/rental/internal/metrics').status_code==404
        if product_url:
            photo=client.get(product_url);assert photo.status_code==200 and hashlib.sha256(photo.content).hexdigest()==product_hash
        if evidence:
            photo=client.get('/api/rental/evidence/'+evidence,headers=headers);assert photo.status_code==200 and hashlib.sha256(photo.content).hexdigest()==evidence_hash
            assert client.get('/api/rental/evidence/'+evidence).status_code==401
        if refund_evidence:
            photo=client.get('/api/payment/admin/refund-evidence/'+refund_evidence,headers=headers);assert photo.status_code==200 and hashlib.sha256(photo.content).hexdigest()==refund_hash
            assert client.get('/api/payment/admin/refund-evidence/'+refund_evidence).status_code==401
    print(json.dumps({'private_refund_evidence_verified':bool(refund_evidence),'offsite_copy_test':'checksum verified on same machine; not real offsite','backup_verified':True,'all_db_row_counts_and_file_hashes_verified':True,'pending_business_saga_recovered_once':True,'gateway_verified':True,'custom_product_image_verified':bool(product_url),'private_evidence_verified':bool(evidence),'rto_seconds':restored['rto_seconds'],'restore_project':project,'source_project':'audio-rental-tests','live_restore_overwrite':False,'rto_business_recovered_seconds':round(time.monotonic()-restore_started,2)}),flush=True)
finally:
    run([*COMPOSE,'up','-d','--wait','equipment','rental','nginx'])
    if target:run([*target,'stop'])
