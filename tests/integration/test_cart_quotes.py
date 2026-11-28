from page_helpers import all_rows
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import uuid
import httpx
from common.runtime import settings
from common.policy import VN


def body(type_id):
    start=(datetime.now(VN)+timedelta(days=3)).replace(hour=10,minute=0,second=0,microsecond=0)
    return dict(start_at=start.isoformat(),end_at=(start+timedelta(days=1)).isoformat(),items=[dict(type_id=type_id,quantity=1)])


def test_quote_refreshes_prices_status_and_binds_acceptance(stock,equipment,rental,headers):
    t,_=stock(2)
    data=body(t)
    original=equipment.post('/cart/quote',json=data).json()
    assert original['valid'] and original['daily_total']==240000
    assert original['total']==240000 and 'available' not in original['items'][0]
    product=next(p for p in all_rows(equipment, '/admin/types', headers=headers) if p['id']==t)
    update={key:product[key] for key in ('name','category_id','brand','specifications','description','image_url','daily_rate','damaged_rate','lost_rate','active')}
    update['daily_rate']=350000
    assert equipment.put('/admin/types/'+t,headers=headers,json=update).status_code==200
    refreshed=equipment.post('/cart/quote',json=data).json()
    assert refreshed['daily_total']==350000 and refreshed['items'][0]['daily_rate']==350000
    # Accepted old terms cannot silently allocate at the newly changed price.
    response=rental.post('/rentals',headers=headers,json={**data,'quote_token':original['quote_token'],'operation_id':uuid.uuid4().hex})
    assert response.status_code==202,response.text
    import time
    for _ in range(50):
        op=rental.get('/operations/'+response.json()['operation_id'],headers=headers).json()
        if op['state']=='FAILED':break
        time.sleep(.2)
    assert op['state']=='FAILED'
    update['active']=False
    assert equipment.put('/admin/types/'+t,headers=headers,json=update).status_code==200
    inactive=equipment.post('/cart/quote',json=data).json()
    assert not inactive['valid'] and inactive['quote_token'] is None
    assert 'ngừng hoạt động' in inactive['items'][0]['issue']


def test_quote_signature_payload_expiration_and_ownership(stock,equipment,rental,headers):
    t,_=stock(1)
    data=body(t)
    quote=equipment.post('/cart/quote',json=data).json()
    assert rental.post('/rentals',headers=headers,json={**data,'operation_id':uuid.uuid4().hex,'quote_token':quote['quote_token']+'x'}).status_code==409
    altered={**data,'items':[dict(type_id=t,quantity=2)]}
    assert rental.post('/rentals',headers=headers,json={**altered,'operation_id':uuid.uuid4().hex,'quote_token':quote['quote_token']}).status_code==409
    operation_id=uuid.uuid4().hex
    payload={**data,'operation_id':operation_id,'quote_token':quote['quote_token']}
    def send(_):return httpx.post(settings.rental_url+'/rentals',headers=headers,json=payload)
    with ThreadPoolExecutor(3) as pool:responses=list(pool.map(send,range(3)))
    assert all(r.status_code==202 for r in responses)
    assert len({r.json()['order_id'] for r in responses})==1
    changed={**payload,'items':[dict(type_id=t,quantity=2)]}
    assert rental.post('/rentals',headers=headers,json=changed).status_code==409
    customer=dict(email=uuid.uuid4().hex+'@intent.test',password=uuid.uuid4().hex,name='Other customer')
    rental.post('/auth/register',json=customer).raise_for_status()
    other={'Authorization':'Bearer '+rental.post('/auth/login',json={k:customer[k] for k in ('email','password')}).json()['access_token']}
    assert rental.post('/rentals',headers=other,json=payload).status_code==409
    assert rental.get('/operations/'+operation_id,headers=other).status_code==404


def test_quote_without_schedule_refreshes_metadata_and_returns_no_booking_token(stock,equipment):
    t,_=stock(1)
    quote=equipment.post('/cart/quote',json={'items':[{'type_id':t,'quantity':1}]}).json()
    assert quote['items'][0]['daily_rate']==240000
    assert not quote['valid'] and quote['quote_token'] is None
    assert quote['availability_checked'] is False
