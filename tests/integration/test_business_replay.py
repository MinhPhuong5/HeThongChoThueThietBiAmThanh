import io,uuid
from datetime import datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
import httpx
import pytest
from PIL import Image
from sqlalchemy import select,func
from common.runtime import Session,settings,now
from app.models import Record,Obligation,Order,Extension,User
from test_sagas import book,wait,eventually

@pytest.fixture
def headers(rental):
    # Each scenario retains its own resulting debt; never clear debt to unblock another test.
    data={'email':'replay-'+uuid.uuid4().hex+'@example.test','name':'Replay admin','password':uuid.uuid4().hex}
    created=rental.post('/auth/register',json=data);assert created.status_code==201
    with Session.begin() as db:db.get(User,created.json()['id']).role='ADMIN'
    login=rental.post('/auth/login',json={k:data[k] for k in ('email','password')});assert login.status_code==200
    return {'Authorization':'Bearer '+login.json()['access_token']}

def test_handover_and_damaged_return_replay_create_one_record_and_debt(stock,rental,headers):
    product,units=stock(1);order_id,_=book(rental,headers,product)
    with Session.begin() as db:db.get(Order,order_id).start_at=now()-timedelta(minutes=1)
    handover={'operation_id':uuid.uuid4().hex,'unit_codes':[units[0]['code']],'end_at':None}
    def hand(_):return httpx.post(settings.rental_url+f'/admin/rentals/{order_id}/handover',headers=headers,json=handover).status_code
    with ThreadPoolExecutor(3) as pool:assert list(pool.map(hand,range(3)))==[202]*3
    wait(rental,headers,handover['operation_id']);assert hand(0)==202
    evidence=[]
    for color in ('green','yellow'):
        out=io.BytesIO();Image.new('RGB',(13,13),color).save(out,format='PNG')
        response=rental.post(f'/admin/rentals/{order_id}/evidence',params={'unit_id':units[0]['id']},headers=headers,files={'file':('proof.png',out.getvalue(),'image/png')})
        assert response.status_code==201,response.text;evidence.append(response.json()['id'])
    body={'operation_id':uuid.uuid4().hex,'items':[{'unit_id':units[0]['id'],'condition':'DAMAGED','note':'Replay damage evidence','evidence_ids':evidence}]}
    def send(_):return httpx.post(settings.rental_url+f'/admin/rentals/{order_id}/return',headers=headers,json=body).status_code
    with ThreadPoolExecutor(3) as pool:assert list(pool.map(send,range(3)))==[202]*3
    wait(rental,headers,body['operation_id'])
    assert send(0)==202
    changed={**body,'items':[{**body['items'][0],'note':'changed payload'}]}
    assert rental.post(f'/admin/rentals/{order_id}/return',headers=headers,json=changed).status_code==409
    with Session() as db:
        assert db.scalar(select(func.count()).select_from(Record).where(Record.order_id==order_id,Record.kind=='HANDOVER'))==1
        assert db.scalar(select(func.count()).select_from(Record).where(Record.order_id==order_id,Record.kind=='RETURN'))==1
        assert db.scalar(select(func.count()).select_from(Obligation).where(Obligation.order_id==order_id,Obligation.kind=='DAMAGED'))==1
        assert db.scalar(select(Obligation.amount).where(Obligation.order_id==order_id,Obligation.kind=='DAMAGED'))==500000

def test_unpaid_cancel_same_intent_concurrently_replays_safely(stock,rental,headers):
    product,_=stock(1);order_id,_=book(rental,headers,product,paid=False)
    body={'operation_id':uuid.uuid4().hex}
    def send(_):return httpx.post(settings.rental_url+f'/rentals/{order_id}/cancel',headers=headers,json=body).status_code
    with ThreadPoolExecutor(3) as pool:assert list(pool.map(send,range(3)))==[202]*3
    wait(rental,headers,body['operation_id']);assert send(0)==202
    assert rental.get('/rentals/'+order_id,headers=headers).json()['status']=='CANCELLED'


def test_extension_same_intent_has_one_extension(stock,rental,headers):
    product,_=stock(1);order_id,booking=book(rental,headers,product)
    # CONFIRMED can be committed just before the verifying Saga's terminal commit.
    # Wait for the actual idle precondition before testing concurrent extension replay.
    eventually(lambda: not any(op['state']=='PENDING' for op in rental.get('/rentals/'+order_id,headers=headers).json().get('operations',[])))
    body={'operation_id':uuid.uuid4().hex,'end_at':(datetime.fromisoformat(booking['end_at'])+timedelta(days=1)).isoformat()}
    def send(_):return httpx.post(settings.rental_url+f'/rentals/{order_id}/extensions',headers=headers,json=body)
    with ThreadPoolExecutor(3) as pool:responses=list(pool.map(send,range(3)))
    assert [r.status_code for r in responses]==[202]*3,[(r.status_code,r.text) for r in responses]
    wait(rental,headers,body['operation_id']);assert send(0).status_code==202
    with Session() as db:assert db.scalar(select(func.count()).select_from(Extension).where(Extension.order_id==order_id))==1
