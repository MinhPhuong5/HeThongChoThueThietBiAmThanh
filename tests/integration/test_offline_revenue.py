"""Live REST + PostgreSQL regression for the offline three-service contract."""
import io,time,uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from zipfile import ZipFile
import httpx,pytest
from sqlalchemy import select
from common.runtime import Session,settings,now
from app.models import Order,Saga,Item,Obligation
from common.policy import late_fee

def uid():return str(uuid.uuid4())
def period():
    from zoneinfo import ZoneInfo
    d=(now().astimezone(ZoneInfo('Asia/Ho_Chi_Minh'))+timedelta(days=3)).replace(hour=10,minute=0,second=0,microsecond=0)
    return d,d+timedelta(days=1)
def wait(rental,headers,response):
    assert response.status_code==202,response.text
    op=response.json()
    for _ in range(100):
        op=rental.get('/operations/'+op['operation_id'],headers=headers).json()
        if op['state']!='PENDING':break
        time.sleep(.15)
    assert op['state']=='COMPLETED',op
    return op
def book(rental,equipment,headers,items,start=None,end=None):
    s,e=period();s=start or s;e=end or e
    body=dict(delivery_address="12 Đường Kiểm Thử, Phường Demo, TP. Hồ Chí Minh",start_at=s.isoformat(),end_at=e.isoformat(),items=items)
    quote=equipment.post('/cart/quote',json=body)
    assert quote.status_code==200,quote.text
    assert quote.json()['valid'],quote.text
    op=wait(rental,headers,rental.post('/rentals',headers=headers,json={**body,'operation_id':uid(),'quote_token':quote.json()['quote_token']}))
    return rental.get('/rentals/'+op['order_id'],headers=headers).json()
def hand(rental,headers,order):
    codes=[a['code'] for i in order['items'] for a in i['allocations']]
    body=dict(operation_id=uid(),unit_codes=codes)
    wait(rental,headers,rental.post('/admin/rentals/'+order['id']+'/handover',headers=headers,json=body))
    return body


def test_admin_can_handover_future_order_immediately_without_changing_customer_dates(rental,equipment,headers,stock):
    product,_=stock(1)
    order=book(rental,equipment,headers,[dict(type_id=product,quantity=1)])
    before=now()
    hand(rental,headers,order)
    handed=rental.get('/rentals/'+order['id'],headers=headers).json()
    assert handed['status']=='HANDED_OVER' and handed['handover_at']
    assert handed['start_at']==order['start_at'] and handed['end_at']==order['end_at']
    from datetime import datetime
    assert before<=datetime.fromisoformat(handed['handover_at'])<datetime.fromisoformat(order['start_at'])
    assert equipment.get('/catalog/'+product).json()['stock_count']==0
    assert sum(e['amount'] for e in events(headers,order['id']))==order['total']
    result,_=returned(rental,headers,order)
    assert result['status']=='RETURNED' and result['overdue_amount']==0
    assert equipment.get('/catalog/'+product).json()['stock_count']==1


def test_early_handover_does_not_steal_an_earlier_confirmed_reservation(rental,equipment,headers,stock):
    product,_=stock(1)
    start,end=period()
    earlier=book(rental,equipment,headers,[dict(type_id=product,quantity=1)],start-timedelta(days=1),start)
    later=book(rental,equipment,headers,[dict(type_id=product,quantity=1)],start,end)
    codes=[a['code'] for i in later['items'] for a in i['allocations']]
    response=rental.post('/admin/rentals/'+later['id']+'/handover',headers=headers,json=dict(operation_id=uid(),unit_codes=codes))
    assert response.status_code==202,response.text
    operation=response.json()
    for _ in range(100):
        operation=rental.get('/operations/'+operation['operation_id'],headers=headers).json()
        if operation['state']!='PENDING':break
        time.sleep(.15)
    assert operation['state']=='FAILED'
    assert rental.get('/rentals/'+later['id'],headers=headers).json()['status']=='CONFIRMED'
    assert rental.get('/rentals/'+earlier['id'],headers=headers).json()['status']=='CONFIRMED'
    assert equipment.get('/catalog/'+product).json()['stock_count']==1
def returned(rental,headers,order,conditions=None):
    body=dict(operation_id=uid(),items=conditions or [dict(unit_id=a['unit_id'],condition='NORMAL') for i in order['items'] for a in i['allocations']])
    wait(rental,headers,rental.post('/admin/rentals/'+order['id']+'/return',headers=headers,json=body))
    return rental.get('/rentals/'+order['id'],headers=headers).json(),body
def events(headers,order_id):
    with httpx.Client(base_url=settings.revenue_url,timeout=15) as c:
        for _ in range(80):
            result=c.get('/admin/entries',headers=headers,params={'search':order_id}).json()
            with Session() as db:pending=db.scalar(select(Saga.id).where(Saga.order_id==order_id,Saga.kind=='REVENUE_SYNC',Saga.state=='PENDING'))
            if not pending:return result['items']
            time.sleep(.15)
        pytest.fail('Revenue obligation did not drain')

def test_booking_cancel_no_revenue(rental,equipment,headers,stock):
    t,units=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1)])
    assert o['status']=='CONFIRMED' and 'payment_url' not in o
    assert events(headers,o['id'])==[]
    wait(rental,headers,rental.post('/rentals/'+o['id']+'/cancel',headers=headers,json={'operation_id':uid()}))
    assert rental.get('/rentals/'+o['id'],headers=headers).json()['status']=='CANCELLED'
    assert events(headers,o['id'])==[]
    assert equipment.get('/availability',params=dict(type_id=t,start_at=o['start_at'],end_at=o['end_at'])).json()['available']==1

def test_handover_and_return_idempotent(rental,equipment,headers,stock):
    t,_=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1)])
    b=hand(rental,headers,o)
    wait(rental,headers,rental.post('/admin/rentals/'+o['id']+'/handover',headers=headers,json=b))
    entries=events(headers,o['id']);assert sum(e['amount'] for e in entries)==o['total']
    assert {e['kind'] for e in entries}=={'RENTAL','SHIPPING'}
    assert sum(e['amount'] for e in entries if e['kind']=='SHIPPING')==30000
    assert all(e['delivery_address']==o['delivery_address'] for e in entries)
    assert rental.post('/rentals/'+o['id']+'/cancel',headers=headers,json={'operation_id':uid()}).status_code==409
    r,b=returned(rental,headers,o)
    wait(rental,headers,rental.post('/admin/rentals/'+o['id']+'/return',headers=headers,json=b))
    assert r['status']=='RETURNED' and r['overdue_amount']==0 and r['returned_at']
    assert len(events(headers,o['id']))==2

def test_final_overdue_and_exact_product_apportionment(rental,equipment,headers,stock):
    t,_=stock(1);t2,_=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1),dict(type_id=t2,quantity=1)])
    hand(rental,headers,o)
    with Session.begin() as db:
        row=db.get(Order,o['id']);row.start_at=now()-timedelta(days=2);row.end_at=now()-timedelta(hours=3,minutes=10)
    r,_=returned(rental,headers,o)
    assert r['overdue_amount']==40000 and r['overdue_seconds']>=3*3600
    entries=events(headers,o['id']);assert sum(e['amount'] for e in entries if e['kind']=='OVERDUE')==40000
    assert sum(e['amount'] for e in entries if e['kind']=='RENTAL')==o['rental_total']
    with Session() as db:assert not db.scalar(select(Obligation.id).where(Obligation.order_id==o['id']))

def test_grace_period(rental,equipment,headers,stock):
    t,_=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1)]);hand(rental,headers,o)
    with Session.begin() as db:
        row=db.get(Order,o['id']);row.start_at=now()-timedelta(days=2);row.end_at=now()-timedelta(hours=1,minutes=59)
    r,_=returned(rental,headers,o);assert r['overdue_amount']==0
    assert all(e['kind']!='OVERDUE' for e in events(headers,o['id']))

@pytest.mark.parametrize('condition',['DAMAGED','LOST'])
def test_private_evidence_and_compensation(rental,equipment,headers,stock,condition):
    from PIL import Image
    t,units=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1)]);hand(rental,headers,o)
    unit=o['items'][0]['allocations'][0]['unit_id'];ids=[]
    for color in ['red','blue']:
        out=io.BytesIO();Image.new('RGB',(8,8),color).save(out,format='PNG')
        r=rental.post('/admin/rentals/'+o['id']+'/evidence',params={'unit_id':unit},headers=headers,files={'file':('x.png',out.getvalue(),'image/png')});assert r.status_code==201,r.text;ids.append(r.json()['id'])
    assert rental.get('/evidence/'+ids[0]).status_code==401
    invalid=dict(operation_id=uid(),items=[dict(unit_id=unit,condition=condition,note='Broken',evidence_ids=ids[:1])])
    assert rental.post('/admin/rentals/'+o['id']+'/return',headers=headers,json=invalid).status_code==422
    r,_=returned(rental,headers,o,[dict(unit_id=unit,condition=condition,note='Verified condition',evidence_ids=ids)])
    expected=500000 if condition=='DAMAGED' else 2000000
    assert r['compensation_amount']==expected
    entries=events(headers,o['id']);assert sum(e['amount'] for e in entries if e['kind']=='COMPENSATION')==expected
    assert equipment.get('/availability',params=dict(type_id=t,start_at=o['start_at'],end_at=o['end_at'])).json()['available']==0

def test_parallel_booking_no_overlap(rental,equipment,headers,stock,internal_headers):
    t,_=stock(1);s,e=period()
    def reserve(_):
        return equipment.post('/internal/reservations',headers=internal_headers,json=dict(operation_id=uid(),order_id=uid(),start_at=s.isoformat(),end_at=e.isoformat(),items=[dict(type_id=t,quantity=1)]))
    with ThreadPoolExecutor(2) as pool:responses=list(pool.map(reserve,range(2)))
    assert sorted(r.status_code for r in responses)==[200,409]

def test_new_order_does_not_transfer_custody(rental,equipment,headers,stock):
    t,_=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1)])
    s,e=period();s=e+timedelta(days=1);e=s+timedelta(days=1)
    new=book(rental,equipment,headers,[dict(type_id=t,quantity=1)],s,e)
    hand(rental,headers,o)
    response=rental.post('/admin/rentals/'+new['id']+'/handover',headers=headers,json=dict(operation_id=uid(),unit_codes=[a['code'] for i in new['items'] for a in i['allocations']]))
    assert response.status_code==202
    op=response.json()
    for _ in range(60):
        result=rental.get('/operations/'+op['operation_id'],headers=headers).json()
        if result['state']!='PENDING':break
        time.sleep(.2)
    assert result['state']=='FAILED'
    assert rental.get('/rentals/'+o['id'],headers=headers).json()['status']=='HANDED_OVER'
    returned(rental,headers,o);hand(rental,headers,new);returned(rental,headers,new)

def test_removed_endpoints_and_permissions(rental,headers,stock,equipment):
    for path in ['/debts','/receipts']:
        assert rental.get(path,headers=headers).status_code==404
    assert rental.post('/rentals/'+uid()+'/extensions',headers=headers,json={}).status_code==404
    assert rental.post('/internal/payment-events',json={}).status_code==404
    with httpx.Client(base_url=settings.revenue_url) as c:
        assert c.get('/admin/report').status_code==401
        assert c.post('/internal/events',json={}).status_code==401
    data=dict(email=uid()+'@example.test',password=uid(),name='Customer')
    assert rental.post('/auth/register',json=data).status_code==201
    customer=rental.post('/auth/login',json={k:data[k] for k in ('email','password')}).json()
    with httpx.Client(base_url=settings.revenue_url) as c:assert c.get('/admin/report',headers={'Authorization':'Bearer '+customer['access_token']}).status_code==403

def test_stats_timezone_quarter_and_excel(headers,internal_headers):
    source=uid();oid=uid()
    body=dict(source_id=source,order_id=oid,customer_id=uid(),stage='HANDOVER',occurred_at='2035-03-31T18:00:00+00:00',total=123456,lines=[dict(kind='RENTAL',product_id=uid(),product_name='=FORMULA',category_id=uid(),category_name='Snapshot',daily_rate=123456,quantity=1,amount=123456)])
    with httpx.Client(base_url=settings.revenue_url,timeout=15) as c:
        assert c.post('/internal/events',headers=internal_headers,json=body).status_code==200
        assert c.post('/internal/events',headers=internal_headers,json=body).status_code==200
        assert c.post('/internal/events',headers=internal_headers,json={**body,'source_id':uid()}).status_code==409
        changed={**body,'total':123457,'lines':[{**body['lines'][0],'amount':123457}]}
        assert c.post('/internal/events',headers=internal_headers,json=changed).status_code==409
        for grain in ['day','month','quarter','year']:
            r=c.get('/admin/report',headers=headers,params=dict(search=oid,start='2035-04-01',end='2035-04-01',grain=grain)).json()
            assert r['summary']['rental_revenue']==123456 and r['summary']['compensation']==0
            assert r['periods'][0]['period'].startswith('2035-04' if grain!='year' else '2035-01')
            assert r['top_quantity'][0]['quantity']==1
        x=c.get('/admin/export',headers=headers,params=dict(search=oid)).content
        with ZipFile(io.BytesIO(x)) as z:
            assert len([n for n in z.namelist() if n.startswith('xl/worksheets/')])==7
            xml=z.read('xl/worksheets/sheet4.xml').decode();assert '=FORMULA' in xml and '<f>' not in xml and '123456' in xml

def test_revenue_down_physical_operations_finish(rental,equipment,headers,stock):
    """Run separately with the Revenue container stopped by the host recovery test."""
    try:
        if httpx.get(settings.revenue_url+'/health',timeout=1).status_code==200:pytest.skip('Explicit outage phase only')
    except httpx.RequestError:pass
    t,_=stock(1);o=book(rental,equipment,headers,[dict(type_id=t,quantity=1)]);hand(rental,headers,o);r,_=returned(rental,headers,o)
    assert r['status']=='RETURNED'
    with Session() as db:
        pending=db.scalars(select(Saga).where(Saga.order_id==o['id'],Saga.kind=='REVENUE_SYNC')).all()
        assert len(pending)==2 and all(op.state=='PENDING' for op in pending)
