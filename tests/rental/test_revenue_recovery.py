"""Lost acknowledgements after remote commits never repeat physical work or revenue."""
import sys,uuid
from datetime import timedelta
import httpx
from sqlalchemy import select,func
sys.path.insert(0,'/tests/integration')
from test_offline_revenue import book,returned,events
from common.runtime import Session,now,fingerprint,settings
from app.models import Order,Saga,Record
from app import sagas

def test_remote_commit_ack_loss_and_durable_revenue_delivery(monkeypatch):
    assert settings.test_mode
    # Reuse the same authenticated live fixture patterns without touching the main project.
    from app.models import User
    account=dict(email=uuid.uuid4().hex+'@recovery.test',password=uuid.uuid4().hex,name='Recovery')
    r=httpx.Client(base_url=settings.rental_url,timeout=15);eq=httpx.Client(base_url=settings.equipment_url,timeout=15)
    u=r.post('/auth/register',json=account).json()
    with Session.begin() as db:db.get(User,u['id']).role='ADMIN'
    login=r.post('/auth/login',json={k:account[k] for k in ('email','password')}).json();headers={'Authorization':'Bearer '+login['access_token']}
    category=eq.get('/categories').json()[0]['id']
    t=eq.post('/admin/types',headers=headers,json=dict(name='Recovery '+uuid.uuid4().hex,category_id=category,daily_rate=123457,damaged_rate=0,lost_rate=0)).json()
    unit=eq.post('/admin/units',headers=headers,json=dict(type_id=t['id'],code='RC'+uuid.uuid4().hex[:7]+'-0001')).json()
    o=book(r,eq,headers,[dict(type_id=t['id'],quantity=1)])
    opid=str(uuid.uuid4());payload=dict(unit_codes=[unit['code']],end_at=None,actor=u['id'])
    with Session.begin() as db:
        order=db.get(Order,o['id']);order.start_at=now()-timedelta(hours=1);order.status='HANDOVER_PENDING'
        db.add(Saga(id=opid,user_id=u['id'],order_id=o['id'],kind='HANDOVER',payload=payload,fingerprint=fingerprint(payload),next_attempt=now()+timedelta(hours=1)))
    real=sagas.call;lost=[]
    def timeout_after_commit(service,method,path,payload=None):
        result=real(service,method,path,payload)
        if service=='equipment' and path.endswith('/handover') and not lost:
            lost.append(True);raise httpx.ReadTimeout('test ACK lost')
        return result
    monkeypatch.setattr(sagas,'call',timeout_after_commit)
    sagas.run(opid)
    with Session() as db:
        assert db.get(Saga,opid).state=='PENDING'
        assert not db.scalar(select(Saga.id).where(Saga.order_id==o['id'],Saga.kind=='REVENUE_SYNC'))
    sagas.run(opid)
    with Session.begin() as db:
        assert db.get(Order,o['id']).status=='HANDED_OVER'
        assert db.scalar(select(func.count()).select_from(Record).where(Record.order_id==o['id'],Record.kind=='HANDOVER'))==1
        sync=db.get(Saga,opid+'-revenue');sync.next_attempt=now()+timedelta(hours=1)
    lost.clear()
    def revenue_ack_loss(service,method,path,payload=None):
        result=real(service,method,path,payload)
        if service=='revenue' and not lost:lost.append(True);raise httpx.ReadTimeout('test revenue ACK lost')
        return result
    monkeypatch.setattr(sagas,'call',revenue_ack_loss)
    sagas.run(opid+'-revenue');sagas.run(opid+'-revenue')
    recorded=events(headers,o['id']);assert len(recorded)==2 and sum(e['amount'] for e in recorded)==o['total']
    returned(r,headers,o)
    r.close();eq.close()
