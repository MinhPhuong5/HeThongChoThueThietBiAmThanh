import uuid
from datetime import datetime,timedelta
from urllib.parse import urlparse,parse_qsl
import httpx,pytest
from common.runtime import settings
from test_sagas import book,wait,eventually,simulated_ipn


@pytest.fixture
def customer(rental):
    data={'name':'Manual refund customer','email':'manual-'+uuid.uuid4().hex+'@example.test','password':uuid.uuid4().hex}
    registered=rental.post('/auth/register',json=data);assert registered.status_code==201
    logged=rental.post('/auth/login',json={k:data[k] for k in ('email','password')});assert logged.status_code==200
    return {'Authorization':'Bearer '+logged.json()['access_token']}


def idle(rental,headers,order):
    eventually(lambda:not any(op['state']=='PENDING' for op in rental.get('/rentals/'+order,headers=headers).json().get('operations',[])))


def cancel(rental,headers,order):
    operation=uuid.uuid4().hex;response=rental.post('/rentals/'+order+'/cancel',headers=headers,json={'operation_id':operation});assert response.status_code==202,response.text
    wait(rental,headers,operation);return operation


def test_cancel_paid_without_bank_details_releases_equipment_and_allows_new_booking(stock,rental,equipment,customer):
    product,_=stock(1);order,body=book(rental,customer,product);idle(rental,customer,order);operation=cancel(rental,customer,order)
    result=rental.get('/rentals/'+order,headers=customer).json();assert result['status']=='CANCELLED'
    availability=equipment.get('/availability',params={'type_id':product,'start_at':body['start_at'],'end_at':body['end_at']});assert availability.json()['available']==1
    with httpx.Client(base_url=settings.payment_url) as payment:
        refund=payment.get('/refunds',headers=customer,params={'search':order}).json();assert refund['total']==1 and refund['items'][0]['status']=='AWAITING_BANK_INFO' and refund['items'][0]['amount']==240000
        payment_id=refund['items'][0]['payment_id'];assert payment.get('/internal/payments/'+payment_id,headers={'X-Service-Token':settings.internal_token}).json()['status']=='PAID'
        assert payment.get('/refunds/'+refund['items'][0]['id'],headers=customer).json()['bank'] is None
    assert rental.get('/operations/'+operation,headers=customer).json()['state']=='COMPLETED'
    assert rental.get('/debts',headers=customer).json()['outstanding']==0
    # An outstanding refund is a system liability, never customer debt or an active cancel lock.
    next_order,_=book(rental,customer,product,paid=False);cancel(rental,customer,next_order)


def test_cancel_refunds_initial_and_confirmed_extension_once(stock,rental,customer):
    product,_=stock(1);order,body=book(rental,customer,product);idle(rental,customer,order)
    extension_id=uuid.uuid4().hex;end=(datetime.fromisoformat(body['end_at'])+timedelta(days=1)).isoformat()
    response=rental.post('/rentals/'+order+'/extensions',headers=customer,json={'operation_id':extension_id,'end_at':end});assert response.status_code==202,response.text;wait(rental,customer,extension_id)
    data=rental.get('/rentals/'+order,headers=customer).json();url=data['extensions'][0]['payment_url'];payment_id=dict(parse_qsl(urlparse(url).query))['vnp_TxnRef'];simulated_ipn(payment_id)
    eventually(lambda:rental.get('/rentals/'+order,headers=customer).json()['extensions'][0]['status']=='CONFIRMED');idle(rental,customer,order)
    operation=cancel(rental,customer,order);assert rental.post('/rentals/'+order+'/cancel',headers=customer,json={'operation_id':operation}).status_code==202
    with httpx.Client(base_url=settings.payment_url) as payment:
        refunds=payment.get('/refunds',headers=customer,params={'search':order}).json();assert refunds['total']==2
        assert sum(r['amount'] for r in refunds['items'])==480000
        assert all(r['method']=='MANUAL_BANK_TRANSFER' and r['status']=='AWAITING_BANK_INFO' for r in refunds['items'])
        assert len({r['payment_id'] for r in refunds['items']})==2
