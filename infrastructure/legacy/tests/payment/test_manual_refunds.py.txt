import binascii,hashlib,hmac,io,json,os,sys,uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode
import httpx,pytest
from PIL import Image
from sqlalchemy import select,func,text
from sqlalchemy.exc import DBAPIError
sys.path.insert(0,'/code')
from common.runtime import Session,settings,now
from app.models import Payment,Transaction,Refund,RefundHistory,RefundOperation,RefundEvidence,Event
from app.vietqr import payload as qr_payload,png as qr_png

assert settings.vnpay_tmn_code=='TESTONLY','Use the isolated test stack'
ACTORS=json.loads(os.environ['REFUND_TEST_ACTORS'])
INTERNAL={'X-Service-Token':settings.internal_token}

def auth(role):return ACTORS[role]['headers']
def uid():return uuid.uuid4().hex
@pytest.fixture
def client():
    with httpx.Client(base_url=settings.payment_url,timeout=20) as c:yield c

def signed_ipn(client,payment,transaction=None):
    params=dict(vnp_TmnCode='TESTONLY',vnp_TxnRef=payment['id'],vnp_Amount=str(payment['amount']*100),vnp_ResponseCode='00',vnp_TransactionStatus='00',vnp_TransactionNo=transaction or str(uuid.uuid4().int)[:18],vnp_PayDate=now().strftime('%Y%m%d%H%M%S'))
    params['vnp_SecureHash']=hmac.new(settings.vnpay_hash_secret.encode(),urlencode(sorted(params.items())).encode(),hashlib.sha512).hexdigest()
    result=client.get('/vnpay/ipn',params=params);assert result.json()['RspCode'] in ('00','02'),result.text
    return params

def funded(client):
    key=uid();body=dict(operation_id=key,reference=uid(),kind='RENTAL',user_id=ACTORS['customer1']['id'],amount=200000,expires_at=(now()+timedelta(minutes=10)).isoformat())
    created=client.post('/internal/payments',headers=INTERNAL,json=body);assert created.status_code==200,created.text
    payment={**body,'id':key};signed_ipn(client,payment);return payment

@pytest.fixture
def refund(client):
    payment=funded(client);data={'operation_id':'refund-'+uid(),'payment_id':payment['id'],'reason':'CANCELLATION'}
    response=client.post('/internal/refunds',headers=INTERNAL,json=data);assert response.status_code==200,response.text
    return response.json()['id'],payment,data

def bank(client,key,number='0123456789',**extra):
    return client.put('/refunds/'+key+'/bank-info',headers=auth('customer1'),json=dict(operation_id=uid(),bank_bin='970436',bank_name='Vietcombank',account_number=number,account_holder='KH TEST',**extra))
def claim(client,key,role='admin1',operation=None):return client.post('/admin/refunds/'+key+'/claim',headers=auth(role),json={'operation_id':operation or uid()})
def evidence(client,key,role='admin1',operation=None,raw=None):
    if raw is None:
        data=io.BytesIO();Image.new('RGB',(17,17),'blue').save(data,format='PNG');raw=data.getvalue()
    return client.post('/admin/refunds/'+key+'/evidence',headers=auth(role),data={'operation_id':operation or uid()},files={'file':('proof.png',raw,'image/png')})
def confirmation(evidence_id,reference=None):return dict(operation_id=uid(),sender_bank_bin='970436',bank_transaction_ref=reference or ('TEST-'+uid()),transferred_at=now().isoformat(),evidence_ids=[evidence_id],checked_in_banking_app=True,note='Synthetic test confirmation, no money moved')

def test_obligation_is_backend_owned_idempotent_and_not_customer_debt(client,refund):
    key,payment,data=refund
    assert client.get('/refunds/'+key,headers=auth('customer1')).json()['status']=='AWAITING_BANK_INFO'
    assert client.post('/internal/refunds',headers=INTERNAL,json=data).json()['id']==key
    assert client.post('/internal/refunds',headers=INTERNAL,json={**data,'operation_id':uid()}).json()['id']==key
    with Session() as db:
        rows=db.scalars(select(Refund).where(Refund.payment_id==payment['id'])).all();assert len(rows)==1 and rows[0].amount==200000
        assert db.get(Payment,payment['id']).status=='PAID'
    invalid=client.put('/refunds/'+key+'/bank-info',headers=auth('customer1'),json={'operation_id':uid(),'bank_name':'TEST BANK','account_number':'123456','account_holder':'TEST','amount':1})
    assert invalid.status_code==422

@pytest.mark.parametrize('number',['123','1234567890123456789','ACCOUNT12345678901234567890'])
def test_bank_information_accepts_variable_length_and_masks_owner_response(client,refund,number):
    key,_,_=refund;response=bank(client,key,number);assert response.status_code==200,response.text
    detail=client.get('/refunds/'+key,headers=auth('customer1'));assert detail.status_code==200 and detail.headers['cache-control']=='no-store'
    result=detail.json();assert 'bank_info' not in result and 'bank_snapshot' not in result
    assert result['bank']['account_masked'].endswith(number[-4:]) and '*' in result['bank']['account_masked']
    assert bank(client,key,'999999999').status_code==200

def test_ownership_admin_authorization_and_internal_routes(client,refund):
    key,_,_=refund
    assert client.get('/refunds/'+key,headers=auth('customer2')).status_code==404
    assert client.get('/admin/refunds',headers=auth('customer1')).status_code==403
    assert client.post('/admin/refunds/'+key+'/claim',headers=auth('customer1'),json={'operation_id':uid()}).status_code==403
    assert client.put('/refunds/'+key+'/bank-info',headers=auth('customer2'),json={'operation_id':uid(),'bank_name':'BANK','account_number':'123456','account_holder':'TEST'}).status_code==404
    assert client.get('/internal/refunds/'+key).status_code==401
    assert client.get('/refunds',headers=auth('customer2'),params={'search':key}).json()['total']==0

def test_two_admin_claims_lock_snapshot_and_only_assignee_can_act(client,refund):
    key,_,_=refund;assert bank(client,key).status_code==200
    def send(role):return httpx.post(settings.payment_url+'/admin/refunds/'+key+'/claim',headers=auth(role),json={'operation_id':uid()},timeout=20)
    with ThreadPoolExecutor(2) as pool:responses=list(pool.map(send,['admin1','admin2']))
    assert sorted(r.status_code for r in responses)==[200,409]
    detail=client.get('/refunds/'+key,headers=auth('admin1')).json();assert detail['bank_snapshot']['account_number']=='0123456789'
    winner='admin1' if detail['claimed_by']==ACTORS['admin1']['id'] else 'admin2';loser='admin2' if winner=='admin1' else 'admin1'
    assert bank(client,key).status_code==409
    assert evidence(client,key,role=loser).status_code==409
    assert client.post('/admin/refunds/'+key+'/review',headers=auth(loser),json={'operation_id':uid(),'note':'Review before any transfer'}).status_code==409
    assert evidence(client,key,role=winner).status_code==200

def test_claim_replay_and_reopen_require_verification_and_audit(client,refund):
    key,_,_=refund;bank(client,key);operation=uid();assert claim(client,key,operation=operation).status_code==200;assert claim(client,key,operation=operation).status_code==200
    review={'operation_id':uid(),'note':'Transfer status is uncertain; inspect banking app'};assert client.post('/admin/refunds/'+key+'/review',headers=auth('admin1'),json=review).status_code==200
    reopen={'operation_id':uid(),'note':'Verified in test bank history: no transfer occurred','verified_no_transfer':False}
    assert client.post('/admin/refunds/'+key+'/reopen',headers=auth('admin1'),json=reopen).status_code==409
    reopen['verified_no_transfer']=True;assert client.post('/admin/refunds/'+key+'/reopen',headers=auth('admin1'),json=reopen).status_code==200
    assert bank(client,key,'9876543210').status_code==200;assert claim(client,key,role='admin2').status_code==200
    detail=client.get('/refunds/'+key,headers=auth('admin2')).json();assert detail['bank_snapshot']['account_number']=='9876543210'
    assert any(h['action']=='REOPENED_AFTER_VERIFICATION' for h in detail['history'])
    assert all('detail' not in h for h in client.get('/refunds/'+key,headers=auth('customer1')).json()['history'])

def test_qr_uses_frozen_account_amount_reference_and_crc(client,refund):
    key,_,_=refund;bank(client,key);assert claim(client,key).status_code==200
    detail=client.get('/refunds/'+key,headers=auth('admin1')).json();text=qr_payload(detail['bank_snapshot'],detail['amount'],detail['code'])
    assert text.startswith('00020101021238') and '970436' in text and '0123456789' in text and '5406200000' in text and ('ECHORENT '+detail['code']) in text
    assert int(text[-4:],16)==binascii.crc_hqx(text[:-4].encode('ascii'),0xffff)
    qr=client.get('/admin/refunds/'+key+'/qr',headers=auth('admin1'));assert qr.status_code==200 and qr.headers['content-type']=='image/png' and qr.headers['cache-control']=='no-store'
    assert Image.open(io.BytesIO(qr.content)).width>100
    assert client.get('/admin/refunds/'+key+'/qr',headers=auth('admin2')).status_code==409

def test_qr_unavailable_keeps_manual_information_accessible(client,refund):
    key,_,_=refund
    result=client.put('/refunds/'+key+'/bank-info',headers=auth('customer1'),json={'operation_id':uid(),'bank_name':'Ngân hàng nhập thủ công','account_number':'ACCOUNT12345678901234567890','account_holder':'KH TEST'})
    assert result.status_code==200;assert claim(client,key).status_code==200
    assert client.get('/admin/refunds/'+key+'/qr',headers=auth('admin1')).status_code==422
    assert client.get('/refunds/'+key,headers=auth('admin1')).json()['bank_snapshot']['account_number']=='ACCOUNT12345678901234567890'

@pytest.mark.parametrize('kind',['invalid','oversize'])
def test_private_evidence_content_limits_and_retry(client,refund,kind):
    key,_,_=refund;bank(client,key);claim(client,key)
    response=evidence(client,key,raw=b'fake png' if kind=='invalid' else b'x'*(5*1024*1024+1));assert response.status_code==(422 if kind=='invalid' else 413)
    operation=uid();first=evidence(client,key,operation=operation);assert first.status_code==200,first.text
    repeated=evidence(client,key,operation=operation);assert repeated.json()==first.json()
    duplicate=evidence(client,key);assert duplicate.json()['id']==first.json()['id']
    image=client.get('/admin/refund-evidence/'+first.json()['id'],headers=auth('admin1'));assert image.status_code==200 and image.headers['cache-control']=='no-store'
    assert client.get('/admin/refund-evidence/'+first.json()['id']).status_code==401
    assert client.get('/admin/refund-evidence/'+first.json()['id'],headers=auth('customer1')).status_code==403
    assert client.get('/admin/refund-evidence/'+first.json()['id'],headers=auth('customer2')).status_code==403
    with Session() as db:assert db.scalar(select(func.count()).select_from(RefundEvidence).where(RefundEvidence.refund_id==key))==1

def test_manual_confirmation_is_complete_idempotent_and_immutable(client,refund):
    key,_,_=refund;bank(client,key);claim(client,key);photo=evidence(client,key).json()['id'];body=confirmation(photo)
    missing={**body,'evidence_ids':[]};assert client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json=missing).status_code==422
    assert client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json={**body,'bank_transaction_ref':''}).status_code==422
    assert client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json={**body,'checked_in_banking_app':False}).status_code==422
    wrong=client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin2'),json=body);assert wrong.status_code==409
    def send(_):return httpx.post(settings.payment_url+'/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json=body,timeout=20)
    with ThreadPoolExecutor(3) as pool:responses=list(pool.map(send,range(3)))
    assert [r.status_code for r in responses]==[200]*3,[(r.status_code,r.text) for r in responses]
    assert client.get('/refund-operations/'+body['operation_id'],headers=auth('admin1')).json()['status']=='COMPLETED'
    assert client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json={**body,'bank_transaction_ref':'DIFFERENT'}).status_code==409
    assert client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json={**body,'operation_id':uid()}).status_code==409
    own=client.get('/refunds/'+key,headers=auth('customer1')).json();assert own['status']=='COMPLETED' and 'evidence' not in own and 'bank_info' not in own
    with Session() as db:
        assert db.scalar(select(func.count()).select_from(RefundHistory).where(RefundHistory.refund_id==key,RefundHistory.action=='TRANSFER_CONFIRMED_MANUALLY'))==1
        assert db.scalar(select(func.sum(Refund.amount)).where(Refund.transaction_id==db.get(Refund,key).transaction_id))==200000

def test_bank_transaction_reference_cannot_confirm_two_refunds(client,refund):
    first,_,_=refund;payment=funded(client);second=client.post('/internal/refunds',headers=INTERNAL,json={'operation_id':'refund-'+uid(),'payment_id':payment['id']}).json()['id'];reference='SHARED-'+uid()
    for key in (first,second):bank(client,key);claim(client,key)
    a=evidence(client,first).json()['id'];b=evidence(client,second).json()['id']
    assert client.post('/admin/refunds/'+first+'/confirm',headers=auth('admin1'),json=confirmation(a,reference)).status_code==200
    repeated=client.post('/admin/refunds/'+second+'/confirm',headers=auth('admin1'),json=confirmation(b,reference));assert repeated.status_code==409,repeated.text
    assert client.get('/refunds/'+second,headers=auth('admin1')).json()['status']=='PROCESSING'


def test_completed_refund_accepts_audited_evidence_addendum_only(client,refund):
    key,_,_=refund;bank(client,key);claim(client,key);photo=evidence(client,key).json()['id']
    body=confirmation(photo);assert client.post('/admin/refunds/'+key+'/confirm',headers=auth('admin1'),json=body).status_code==200
    before=client.get('/refunds/'+key,headers=auth('admin1')).json()
    data=io.BytesIO();Image.new('RGB',(19,19),'green').save(data,format='PNG')
    path='/admin/refunds/'+key+'/evidence';operation=uid()
    assert client.post(path,headers=auth('admin1'),data={'operation_id':operation},files={'file':('extra.png',data.getvalue(),'image/png')}).status_code==409
    fields={'operation_id':operation,'supplement_note':'Supplementary test proof, original transfer unchanged'}
    assert client.post(path,headers=auth('admin2'),data=fields,files={'file':('extra.png',data.getvalue(),'image/png')}).status_code==409
    result=client.post(path,headers=auth('admin1'),data=fields,files={'file':('extra.png',data.getvalue(),'image/png')});assert result.status_code==200,result.text
    assert client.post(path,headers=auth('admin1'),data=fields,files={'file':('extra.png',data.getvalue(),'image/png')}).json()==result.json()
    after=client.get('/refunds/'+key,headers=auth('admin1')).json()
    for field in ('amount','status','bank_snapshot','confirmed_by','confirmed_at','bank_transaction_ref'):assert before[field]==after[field]
    assert any(h['action']=='EVIDENCE_ADDED_AFTER_COMPLETION' for h in after['history'])
    for statement in ('UPDATE refunds SET amount=1 WHERE id=:id','DELETE FROM refunds WHERE id=:id','DELETE FROM refund_history WHERE refund_id=:id','DELETE FROM refund_evidence WHERE refund_id=:id','DELETE FROM refund_operations WHERE refund_id=:id'):
        with Session() as db:
            with pytest.raises(DBAPIError):db.execute(text(statement),{'id':key});db.commit()
            db.rollback()

def test_duplicate_provider_receipt_reserves_only_actual_surplus(client,refund):
    key,payment,_=refund;params=signed_ipn(client,payment);replayed=client.get('/vnpay/ipn',params=params);assert replayed.json()['RspCode']=='02'
    with Session() as db:
        received=db.scalar(select(func.sum(Transaction.amount)).where(Transaction.payment_id==payment['id']));reserved=db.scalar(select(func.sum(Refund.amount)).where(Refund.payment_id==payment['id']))
        assert received==reserved==400000
        rows=db.scalars(select(Refund).where(Refund.payment_id==payment['id'])).all();assert len(rows)==2 and all(r.method=='MANUAL_BANK_TRANSFER' for r in rows)

def test_legacy_gateway_rows_stay_review_only_and_no_refund_api_is_called(client,monkeypatch):
    from app.main import reconcile_refund
    from app import gateway
    payment=funded(client)
    with Session.begin() as db:
        transaction=db.scalar(select(Transaction).where(Transaction.payment_id==payment['id']));row=Refund(id='legacy-test-'+uid(),payment_id=payment['id'],transaction_id=transaction.id,amount=payment['amount'],status='NEEDS_REVIEW',method='GATEWAY_VNPAY',gateway_request_id=uid(),customer_id=ACTORS['customer1']['id'],legacy_snapshot={'status':'UNKNOWN','detail':{'reference':'preserved'}},detail={'reference':'preserved'});db.add(row);db.flush();key=row.id
    assert bank(client,key).status_code==409;assert claim(client,key).status_code==409
    called=[];monkeypatch.setattr(gateway.httpx,'Client',lambda *a,**kw:called.append(True));reconcile_refund(key)
    with pytest.raises(ValueError,match='vô hiệu hóa'):gateway.gateway_api(object(),object(),object())
    assert called==[]
    with Session() as db:
        saved=db.get(Refund,key);assert saved.status=='NEEDS_REVIEW' and saved.detail=={'reference':'preserved'}


def test_refund_monitoring_is_private_and_never_changes_financial_state(client,refund):
    key,_,_=refund
    with Session.begin() as db:db.get(Refund,key).created_at=now()-timedelta(days=4)
    assert client.get('/internal/refund-metrics',headers=auth('customer1')).status_code==401
    metric=client.get('/internal/refund-metrics',headers=INTERNAL);assert metric.status_code==200
    data=metric.json();assert data['waiting_bank_info_overdue']>=1 and data['outstanding']>=200000
    assert not any(word in metric.text for word in ('account_number','account_holder','bank_snapshot'))
    bank(client,key);claim(client,key)
    with Session.begin() as db:db.get(Refund,key).processing_at=now()-timedelta(days=2)
    assert client.get('/internal/refund-metrics',headers=INTERNAL).json()['overdue_processing']>=1
    assert client.get('/refunds/'+key,headers=auth('admin1')).json()['status']=='PROCESSING'


def test_outbox_backlog_reserves_capacity_for_new_and_old_events(client):
    from app.main import outbox_batch
    payment=funded(client);stamp=now();fresh=[];old=[]
    with Session() as db:
        for index in range(35):
            a,b=uid(),uid();fresh.append(a);old.append(b)
            db.add(Event(id=a,payment_id=payment['id'],payload={},delivered=False,attempts=0,created_at=stamp+timedelta(seconds=index+1),next_attempt=stamp))
            db.add(Event(id=b,payment_id=payment['id'],payload={},delivered=False,attempts=99,created_at=stamp-timedelta(days=10),next_attempt=stamp-timedelta(days=10)))
        db.flush();batch=outbox_batch(db,stamp);ids=[row[0] for row in batch]
        assert len(ids)==len(set(ids))==30
        assert set(ids[:20])==set(fresh[-20:]), 'Latest fresh events must not wait behind stuck retries'
        assert len(set(ids)&set(old))==10, 'Older work must retain a guaranteed retry budget'
        db.rollback()  # Synthetic scheduler rows are never published or sent.


@pytest.mark.parametrize('committed',[False,True])
def test_refund_upload_commit_uncertainty_preserves_retryable_evidence(client,refund,monkeypatch,committed):
    from app.manual_refunds import store_evidence,EVIDENCE
    key,_,_=refund;bank(client,key);claim(client,key)
    image=Image.new('RGB',(13,13),'purple');raw=io.BytesIO();image.save(raw,format='PNG');normalized=io.BytesIO();image.save(normalized,format='WEBP',quality=92)
    operation=uid();actor={'sub':ACTORS['admin1']['id'],'role':'ADMIN'};original=Session.class_.commit
    def lost_ack(db):
        if committed:original(db)
        raise ConnectionError('Injected lost database acknowledgement')
    with monkeypatch.context() as scoped:
        scoped.setattr(Session.class_,'commit',lost_ack)
        with pytest.raises(ConnectionError):store_evidence(key,raw.getvalue(),operation,actor)
    survived=True
    with Session() as db:
        record=db.scalar(select(RefundEvidence).where(RefundEvidence.refund_id==key))
        assert bool(record)==committed
        if record:
            path=EVIDENCE/record.filename;survived=path.is_file()
            if not survived:
                assert hashlib.sha256(normalized.getvalue()).hexdigest()==record.file_hash
                with path.open('xb') as out:out.write(normalized.getvalue())
    assert survived,'Committed bank evidence was deleted after an uncertain COMMIT'
    result=store_evidence(key,raw.getvalue(),operation,actor)
    assert client.get('/admin/refund-evidence/'+result['id'],headers=auth('admin1')).status_code==200
    with Session() as db:assert db.scalar(select(func.count()).select_from(RefundEvidence).where(RefundEvidence.refund_id==key))==1
