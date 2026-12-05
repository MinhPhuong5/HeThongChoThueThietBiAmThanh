"""Delivery is an owned order snapshot; customers cannot waive the flat fee."""
import uuid
from datetime import timedelta
import httpx
from common.runtime import settings
from test_offline_revenue import period,book,hand,returned,events

ADDRESS='12 Đường Kiểm Thử, Phường Demo, TP. Hồ Chí Minh'

def test_address_required_and_client_cannot_override_shipping(rental,equipment,headers,stock):
    product,_=stock(3);start,end=period()
    cart=dict(start_at=start.isoformat(),end_at=end.isoformat(),items=[dict(type_id=product,quantity=2)])
    quote=equipment.post('/cart/quote',json=cart).json()
    assert quote['shipping_fee']==30000 and quote['total']==quote['rental_total']+30000
    payload={**cart,'operation_id':str(uuid.uuid4()),'quote_token':quote['quote_token']}
    assert rental.post('/rentals',headers=headers,json=payload).status_code==422
    for address in ('          ','ngắn','x'*501):
        assert rental.post('/rentals',headers=headers,json={**payload,'delivery_address':address}).status_code==422
    assert rental.post('/rentals',headers=headers,json={**payload,'delivery_address':ADDRESS,'shipping_fee':0}).status_code==422
    longer=equipment.post('/cart/quote',json={**cart,'end_at':(end+timedelta(days=3)).isoformat()}).json()
    assert longer['shipping_fee']==30000 and longer['total']==longer['rental_total']+30000

def test_shipping_recorded_once_with_address_without_inflating_product_rankings(rental,equipment,headers,stock):
    first,_=stock(2);second,_=stock(3)
    order=book(rental,equipment,headers,[dict(type_id=first,quantity=2),dict(type_id=second,quantity=3)])
    assert order['shipping_fee']==30000 and order['total']==order['rental_total']+30000
    assert order['delivery_address']==ADDRESS
    assert events(headers,order['id'])==[]
    hand(rental,headers,order)
    recorded=events(headers,order['id'])
    assert sum(e['amount'] for e in recorded if e['kind']=='SHIPPING')==30000
    assert all(e['delivery_address']==ADDRESS for e in recorded)
    assert sum(e['quantity'] for e in recorded)==5
    with httpx.Client(base_url=settings.revenue_url,timeout=15) as client:
        report=client.get('/admin/report',headers=headers,params={'search':order['id']}).json()
        assert report['summary']['shipping']==30000
        assert report['summary']['rental_revenue']==order['rental_total']
        assert sum(p['shipping'] for p in report['products'])==30000
        assert sum(p['quantity'] for p in report['top_quantity'])==5
        shipping=client.get('/admin/report',headers=headers,params={'search':order['id'],'kind':'SHIPPING'}).json()
        assert shipping['summary']['total']==30000 and shipping['summary']['quantity']==0
        assert shipping['top_quantity']==[] and shipping['top_revenue']==[]
    returned(rental,headers,order)
    assert sum(e['amount'] for e in events(headers,order['id']) if e['kind']=='SHIPPING')==30000
