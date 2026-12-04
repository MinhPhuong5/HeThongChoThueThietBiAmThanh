from page_helpers import all_rows
"""Real services and PostgreSQL; payment provider callbacks are signed simulations."""
import hashlib
import hmac
import io
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlparse
from zoneinfo import ZoneInfo
import httpx
import pytest
from PIL import Image
from sqlalchemy import select
from common.runtime import Session, settings
from app.models import Extension, Item, Obligation, Order, Receipt, Saga

VN = ZoneInfo('Asia/Ho_Chi_Minh')


def eventually(fn, timeout=45):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        last = fn()
        if last:
            return last
        time.sleep(.4)
    raise AssertionError(f'Condition not met within {timeout}s: {last}')


def wait(rental, headers, operation_id):
    def check():
        op = rental.get('/operations/' + operation_id, headers=headers).json()
        assert op.get('state') != 'FAILED', op
        return op if op.get('state') == 'COMPLETED' else None
    return eventually(check)


def simulated_ipn(payment_id):
    assert settings.vnpay_tmn_code == 'TESTONLY', 'Run only in isolated test project'
    with httpx.Client(base_url=settings.payment_url) as client:
        payment = client.get('/internal/payments/' + payment_id, headers={'X-Service-Token': settings.internal_token}).json()
        params = dict(vnp_TmnCode='TESTONLY', vnp_TxnRef=payment_id, vnp_Amount=str(payment['amount']*100), vnp_ResponseCode='00', vnp_TransactionStatus='00', vnp_TransactionNo=str(uuid.uuid4().int)[:15], vnp_PayDate=datetime.now(VN).strftime('%Y%m%d%H%M%S'))
        signature = hmac.new(settings.vnpay_hash_secret.encode(), urlencode(sorted(params.items())).encode(), hashlib.sha512).hexdigest()
        params['vnp_SecureHash'] = signature
        response = client.get('/vnpay/ipn', params=params)
        assert response.json()['RspCode'] == '00', response.text


def book(rental, headers, type_id, paid=True):
    start = (datetime.now(VN)+timedelta(days=4)).replace(hour=10, minute=0, second=0, microsecond=0)
    body = dict(operation_id=uuid.uuid4().hex, start_at=start.isoformat(), end_at=(start+timedelta(days=1)).isoformat(), items=[dict(type_id=type_id, quantity=1)])
    preview=httpx.post(settings.equipment_url+'/cart/quote',json={k:body[k] for k in ('start_at','end_at','items')})
    assert preview.status_code==200 and preview.json()['valid'],preview.text
    body['quote_token']=preview.json()['quote_token']
    response = rental.post('/rentals', headers=headers, json=body)
    assert response.status_code == 202, response.text
    op = response.json()
    wait(rental, headers, op['operation_id'])
    order_id = op['order_id']
    if paid:
        order = rental.get('/rentals/' + order_id, headers=headers).json()
        assert order['payment_url']
        payment_id = dict(parse_qsl(urlparse(order['payment_url']).query))['vnp_TxnRef']
        simulated_ipn(payment_id)
        eventually(lambda: rental.get('/rentals/' + order_id, headers=headers).json()['status'] == 'CONFIRMED')
    return order_id, body


def action(rental, headers, order_id, kind, data=None):
    body = {'operation_id': uuid.uuid4().hex, **(data or {})}
    response = rental.post(f'/admin/rentals/{order_id}/{kind}', headers=headers, json=body)
    assert response.status_code == 202, response.text
    wait(rental, headers, body['operation_id'])
    return response.json()


def prepare_handover(rental, headers, order_id):
    # Time travel in the owning Rental DB only, to exercise actual handover without waiting four days.
    with Session.begin() as session:
        session.get(Order, order_id, with_for_update=True).start_at = datetime.now(timezone.utc)-timedelta(minutes=1)
    order = rental.get('/rentals/' + order_id, headers=headers).json()
    codes = [a['code'] for i in order['items'] for a in i['allocations']]
    action(rental, headers, order_id, 'handover', {'unit_codes': codes})
    return order


def test_booking_snapshot_and_customer_redaction(stock, rental, equipment, headers, actor):
    t, units = stock(1)
    order_id, body = book(rental, headers, t)
    # Change current catalogue price; order snapshot must stay immutable.
    assert equipment.put('/admin/types/' + t, headers=headers, json=dict(name='Updated-'+uuid.uuid4().hex[:8], category_id=equipment.get('/catalog/'+t).json()['category_id'], daily_rate=999000, damaged_rate=500000, lost_rate=2000000)).status_code == 200
    with Session.begin() as session:
        from app.models import User
        session.get(User, actor['user']['id']).role = 'CUSTOMER'
    # Use a separately signed valid CUSTOMER JWT; client-supplied roles cannot change authorization.
    from pathlib import Path
    import jwt
    customer_token = jwt.encode(dict(sub=actor['user']['id'], role='CUSTOMER', iat=datetime.now(timezone.utc), exp=datetime.now(timezone.utc)+timedelta(minutes=5),iss=settings.jwt_issuer,aud=settings.jwt_audience), Path(settings.jwt_private_key_path).read_text(), algorithm='RS256')
    customer_headers = {'Authorization': 'Bearer '+customer_token}
    response = rental.get('/rentals/' + order_id, headers=customer_headers)
    assert response.json()['total'] == 240000
    assert units[0]['id'] not in response.text and units[0]['code'] not in response.text
    assert 'allocations' not in response.text
    receipts = all_rows(rental, '/receipts', headers=customer_headers)
    current = next(r for r in receipts if r['snapshot']['amount']==240000)
    before = current['snapshot']
    pdf = rental.get('/receipts/' + current['id'] + '/pdf', headers=customer_headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')
    assert next(r for r in all_rows(rental, '/receipts', headers=customer_headers) if r['id']==current['id'])['snapshot'] == before
    with Session.begin() as session:
        from app.models import User
        session.get(User, actor['user']['id']).role = 'ADMIN'


def test_cancel_handover_race(stock, rental, headers):
    t, units = stock(1)
    order_id, _ = book(rental, headers, t)
    with Session.begin() as session:
        session.get(Order, order_id).start_at=datetime.now(timezone.utc)-timedelta(minutes=1)
    def request(kind):
        path=f'/admin/rentals/{order_id}/handover' if kind=='handover' else f'/rentals/{order_id}/cancel'
        body={'operation_id':uuid.uuid4().hex}
        if kind=='handover':body['unit_codes']=[units[0]['code']]
        return httpx.post(settings.rental_url+path,headers=headers,json=body).status_code
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(request,['cancel','handover']))
    assert sorted(results)==[202,409],results


def test_early_return_no_refund_and_two_admins(stock, rental, headers):
    t, units=stock(1)
    order_id,_=book(rental,headers,t)
    prepare_handover(rental,headers,order_id)
    body={'items':[{'unit_id':units[0]['id'],'condition':'NORMAL'}]}
    def request(_):
        return httpx.post(settings.rental_url+f'/admin/rentals/{order_id}/return',headers=headers,json={**body,'operation_id':uuid.uuid4().hex}).status_code
    with ThreadPoolExecutor(2) as pool:results=list(pool.map(request,range(2)))
    assert sorted(results)==[202,409],results
    eventually(lambda:rental.get('/rentals/'+order_id,headers=headers).json()['status']=='RETURNED')
    order=rental.get('/rentals/'+order_id,headers=headers).json()
    assert order['refund_status'] is None
    assert rental.post('/rentals/'+order_id+'/cancel',headers=headers,json={'operation_id':uuid.uuid4().hex}).status_code==409


def test_return_evidence_debt_block_and_payment_batch_race(stock,rental,headers,actor):
    t,units=stock(1)
    order_id,_=book(rental,headers,t)
    prepare_handover(rental,headers,order_id)
    item={'unit_id':units[0]['id'],'condition':'DAMAGED','note':'Vỏ loa bị vỡ','evidence_ids':[]}
    assert rental.post(f'/admin/rentals/{order_id}/return',headers=headers,json={'operation_id':uuid.uuid4().hex,'items':[item]}).status_code==422
    for color in ('red','blue'):
        buffer=io.BytesIO();Image.new('RGB',(12,12),color).save(buffer,format='PNG')
        response=rental.post(f'/admin/rentals/{order_id}/evidence',params={'unit_id':units[0]['id']},headers=headers,files={'file':('test.png',buffer.getvalue(),'image/png')})
        assert response.status_code==201,response.text
        item['evidence_ids'].append(response.json()['id'])
    assert httpx.get(settings.rental_url+'/evidence/'+item['evidence_ids'][0]).status_code==401
    action(rental,headers,order_id,'return',{'items':[item]})
    # Unit condition snapshot and compensation are saved; current catalogue edits cannot change debt.
    debts=all_rows(rental, '/debts', headers=headers,params={'customer_id':actor['user']['id']})
    assert any(d['order_id']==order_id and d['amount']==500000 and d['status']=='UNPAID' for d in debts)
    start=(datetime.now(VN)+timedelta(days=5)).replace(hour=10,minute=0,second=0,microsecond=0)
    rejected=rental.post('/rentals',headers=headers,json={'operation_id':uuid.uuid4().hex,'start_at':start.isoformat(),'end_at':(start+timedelta(days=1)).isoformat(),'items':[{'type_id':t,'quantity':1}]})
    assert rejected.status_code==409
    def pay(_):
        return httpx.post(settings.rental_url+'/debts/pay',headers=headers,json={'operation_id':uuid.uuid4().hex})
    with ThreadPoolExecutor(2) as pool:responses=list(pool.map(pay,range(2)))
    assert sorted(r.status_code for r in responses)==[202,409]
    op=next(r.json() for r in responses if r.status_code==202)
    completed=wait(rental,headers,op['operation_id'])
    simulated_ipn(completed['result']['id'])
    eventually(lambda:all(d['status']=='PAID' for d in all_rows(rental, '/debts', headers=headers,params={'customer_id':actor['user']['id']})))


def test_extension_requested_before_due_can_finish_after_due(stock,rental,headers):
    t,_=stock(1)
    order_id,_=book(rental,headers,t)
    order=rental.get('/rentals/'+order_id,headers=headers).json()
    new_end=datetime.fromisoformat(order['end_at'])+timedelta(days=1)
    body={'operation_id':uuid.uuid4().hex,'end_at':new_end.isoformat()}
    response=rental.post('/rentals/'+order_id+'/extensions',headers=headers,json=body)
    assert response.status_code==202,response.text
    wait(rental,headers,body['operation_id'])
    with Session.begin() as session:
        ext=session.scalar(select(Extension).where(Extension.order_id==order_id))
        payment_id=ext.payment_id
        # Move due before current time only in owning DB; original extension hold remains live.
        order=session.get(Order,order_id)
        order.start_at=datetime.now(timezone.utc)-timedelta(days=1)
        order.end_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    assert rental.post('/rentals/'+order_id+'/extensions',headers=headers,json={'operation_id':uuid.uuid4().hex,'end_at':(new_end+timedelta(days=1)).isoformat()}).status_code==409
    simulated_ipn(payment_id)
    eventually(lambda:rental.get('/rentals/'+order_id,headers=headers).json()['extensions'][0]['status']=='CONFIRMED')
    assert datetime.fromisoformat(rental.get('/rentals/'+order_id,headers=headers).json()['end_at'])==new_end


def test_inactive_category_rejects_new_booking_preserves_paid_order_lifecycle(stock, equipment, rental, headers):
    category = equipment.post('/admin/categories', headers=headers, json={'code': 'SAGA_' + uuid.uuid4().hex.upper(), 'name': 'Saga category'}).json()
    t, units = stock(2)
    data = next(row for row in all_rows(equipment, '/admin/types', headers=headers) if row['id'] == t)
    update = {key: data[key] for key in ('name', 'category_id', 'brand', 'description', 'specifications', 'image_url', 'daily_rate', 'damaged_rate', 'lost_rate', 'active')}
    update['category_id'] = category['id']
    assert equipment.put('/admin/types/' + t, headers=headers, json=update).status_code == 200
    order_id, body = book(rental, headers, t)
    before = rental.get('/rentals/' + order_id, headers=headers).json()
    assert equipment.patch('/admin/categories/' + category['id'] + '/status', headers=headers, json={'status': 'INACTIVE'}).status_code == 200
    after = rental.get('/rentals/' + order_id, headers=headers).json()
    assert after['items'] == before['items'] and after['total'] == before['total'] and after['status'] == 'CONFIRMED'
    # Same dates still have one free unit, so failure must be category policy.
    new = {**body, 'operation_id': uuid.uuid4().hex}
    response = rental.post('/rentals', headers=headers, json=new)
    assert response.status_code == 202, response.text
    failed = eventually(lambda: (op if (op := rental.get('/operations/' + new['operation_id'], headers=headers).json()).get('state') == 'FAILED' else None))
    assert failed['error'] == 'Remote rejected action (409)'
    assert equipment.get('/catalog/'+t).status_code == 404
    assert rental.get('/rentals/' + failed['order_id'], headers=headers).json()['status'] == 'FAILED'
    # Existing commitments remain serviceable even though new rentals are blocked.
    extension = {'operation_id': uuid.uuid4().hex, 'end_at': (datetime.fromisoformat(before['end_at']) + timedelta(days=1)).isoformat()}
    assert rental.post('/rentals/' + order_id + '/extensions', headers=headers, json=extension).status_code == 202
    wait(rental, headers, extension['operation_id'])
    with Session() as session:
        payment_id = session.scalar(select(Extension).where(Extension.order_id == order_id)).payment_id
    simulated_ipn(payment_id)
    eventually(lambda: rental.get('/rentals/' + order_id, headers=headers).json()['extensions'][0]['status'] == 'CONFIRMED')
    prepare_handover(rental, headers, order_id)
    order = rental.get('/rentals/' + order_id, headers=headers).json()
    allocations = [a for item in order['items'] for a in item['allocations']]
    action(rental, headers, order_id, 'return', {'items': [{'unit_id': a['unit_id'], 'condition': 'NORMAL', 'note': ''} for a in allocations]})
    assert rental.get('/rentals/' + order_id, headers=headers).json()['status'] == 'RETURNED'
