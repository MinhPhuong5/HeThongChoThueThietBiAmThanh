"""Large datasets are created only inside the explicitly isolated test deployment."""
import uuid
from datetime import timedelta
import httpx
import pytest
from sqlalchemy import delete
from common.runtime import Session,settings,now
from app.models import User,Order,Obligation,Receipt,Saga,Record

@pytest.fixture(scope='module')
def dataset():
    assert settings.vnpay_tmn_code=='TESTONLY','Refuse fixture outside isolated tests'
    key=uuid.uuid4().hex[:10];owner=str(uuid.uuid4());order_ids=[]
    with Session.begin() as db:
        for i in range(215):
            uid=owner if i==0 else str(uuid.uuid4())
            db.add(User(id=uid,email=f'page-{key}-{i:03}@example.test',name=f'Page {key} {i:03}',password_hash='test-only-unusable',role='CUSTOMER'))
        db.flush()
        for i in range(215):
            oid=str(uuid.uuid4());order_ids.append(oid)
            db.add(Order(id=oid,user_id=owner,status=('HANDED_OVER' if i==0 else 'RETURN_PENDING' if i==1 else 'RETURNED'),start_at=now(),end_at=now()+timedelta(days=1),total=100,daily_total=100))
        db.flush()
        for i,oid in enumerate(order_ids):
            db.add(Obligation(user_id=owner,order_id=oid,kind='DAMAGED',amount=100,status='UNPAID',detail={'note':'pagination fixture'}))
            db.add(Receipt(user_id=owner,payment_id=f'page-{key}-{i}',snapshot={'amount':100,'kind':'RENTAL','customer':key}))
            db.add(Saga(id=f'page-{key}-{i:03}',user_id=owner,order_id=oid,kind='RETURN',state='COMPLETED',step='START',fingerprint='0'*64,payload={},error=None))
            db.add(Record(order_id=order_ids[0],actor=owner,kind='RETURN',detail={}))
    return key,owner,order_ids

def pages(client,path,headers,params):
    rows=[]
    for page in range(1,12):
        response=client.get(path,headers=headers,params={**params,'page':page,'page_size':20})
        assert response.status_code==200,response.text
        data=response.json();assert data['page']==page and data['total']==215 and data['total_pages']==11
        rows+=data['items']
    assert len(rows)==215 and len({r.get('id',r.get('operation_id')) for r in rows})==215
    return rows

def test_admin_customer_aggregate_search_sort_and_large_pagination(rental,headers,dataset):
    key,owner,_=dataset
    rows=pages(rental,'/admin/customers',headers,{'search':key,'sort_by':'name','sort_order':'asc'})
    assert [r['name'] for r in rows]==sorted(r['name'] for r in rows)
    detail=rental.get('/admin/customers/'+owner,headers=headers).json()
    assert (detail['total_orders'],detail['active_orders'],detail['outstanding'])==(215,2,21500)
    assert not {'password_hash','password','token','payload'}&detail.keys()
    assert rental.get('/admin/customers',headers=headers,params={'search':key,'has_debt':'true'}).json()['total']==1
    assert rental.get('/admin/customers',headers=headers,params={'search':key,'has_debt':'false'}).json()['total']==214

@pytest.mark.parametrize('path',['/rentals','/debts','/receipts'])
def test_historical_lists_past_200(rental,headers,dataset,path):
    _,owner,_=dataset
    pages(rental,path,headers,{'customer_id':owner})
    assert rental.get(path,headers=headers,params={'page_size':101}).status_code==422
    assert rental.get(path,headers=headers,params={'sort_by':'payload;drop table users'}).status_code==422

def test_operation_and_record_pagination_diagnostics(rental,headers,dataset):
    key,_,ids=dataset
    rows=pages(rental,'/admin/operations',headers,{'search':'page-'+key})
    assert all('payload' not in r and 'fingerprint' not in r and r['kind_label']=='Trả thiết bị' for r in rows)
    pages(rental,f'/rentals/{ids[0]}/history',headers,{})

def test_customer_cannot_query_admin_or_foreign_scope(rental,headers,dataset):
    key,owner,ids=dataset
    body={'email':f'guard-{uuid.uuid4().hex}@example.test','name':'Page customer','password':uuid.uuid4().hex}
    assert rental.post('/auth/register',json=body).status_code==201
    login=rental.post('/auth/login',json={k:body[k] for k in ('email','password')}).json()
    auth={'Authorization':'Bearer '+login['access_token']}
    for path in ['/admin/customers','/admin/customers/'+owner,'/admin/operations','/admin/operations/page-'+key+'-001']:
        assert rental.get(path,headers=auth).status_code==403
    for path in ['/rentals','/debts','/receipts']:
        assert rental.get(path,headers=auth,params={'customer_id':owner}).status_code==403
    assert rental.get(f'/rentals/{ids[0]}/history',headers=auth).status_code==404
