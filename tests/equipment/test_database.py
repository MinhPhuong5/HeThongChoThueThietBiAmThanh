import sys
import uuid
from datetime import timedelta
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

sys.path.insert(0, '/code')
from common.runtime import Session, now
from app.models import EquipmentCategory, EquipmentType, Group, Reservation, Unit


@pytest.fixture
def session():
    with Session() as session:
        yield session
        session.rollback()


def setup(session):
    key = uuid.uuid4().hex
    t = EquipmentType(category_id=session.scalar(select(EquipmentCategory.id)), name=key, daily_rate=100000, damaged_rate=100000, lost_rate=200000)
    session.add(t)
    session.flush()
    u = Unit(type_id=t.id, code=key[:8] + '-00000001')
    g = Group(id=key, order_id=key, expires_at=now()-timedelta(seconds=1), snapshot={})
    session.add_all([u, g])
    session.flush()
    r = Reservation(group_id=g.id, unit_id=u.id, start_at=now()+timedelta(days=1), end_at=now()+timedelta(days=2))
    session.add(r)
    session.flush()
    return g, u, r


def test_exclusion_constraint_is_database_enforced(session):
    g, u, r = setup(session)
    with pytest.raises(IntegrityError):
        session.add(Reservation(group_id=g.id, unit_id=u.id, start_at=r.start_at, end_at=r.end_at))
        session.flush()


def test_confirmed_reservation_never_expires(session):
    g,u,r=setup(session)
    assert g.status=='CONFIRMED' and r.active
    assert g.expires_at<now()  # a historical timestamp never releases a confirmed reservation


def test_equipment_database_owner_and_migration(session):
    from sqlalchemy import text
    assert session.scalar(text('select current_database()')) == 'equipment_db'
    assert session.scalar(text('select version_num from alembic_version')) == '0008'


def test_availability_counts_effective_holds_without_expiration_writes(session):
    from app.main import availability
    g,u,r=setup(session)
    assert availability(u.type_id,r.start_at,r.end_at,session)['available']==0
    assert g.status=='CONFIRMED' and r.active, 'Read endpoint must not mutate expiration state'
    g.status='CONFIRMED';session.flush()
    assert availability(u.type_id,r.start_at,r.end_at,session)['available']==0, 'Confirmed reservation never expires by hold TTL'
    assert availability(u.type_id,r.end_at,r.end_at+timedelta(days=1),session)['available']==1, 'Half-open intervals remain adjacent'
    u.condition='DAMAGED';session.flush()
    assert availability(u.type_id,r.end_at,r.end_at+timedelta(days=1),session)['available']==0


def test_catalog_physical_stock_is_independent_of_draft_or_future_reservations(session):
    from app.main import catalog_stock
    _,unit,_=setup(session)
    product=session.get(EquipmentType,unit.type_id)
    def stock():
        session.flush()
        return catalog_stock(session,[product])[0]['stock_count']
    assert stock()==1  # A future booking does not change physical stock today.
    unit.custody_order=str(uuid.uuid4())
    assert stock()==0

    unit.custody_order=None
    assert stock()==1
    for condition in ('DAMAGED','LOST','MAINTENANCE'):
        unit.condition=condition
        assert stock()==0
    unit.condition='NORMAL';unit.active=False
    assert stock()==0


def test_quote_limit_counts_only_units_both_in_stock_and_free_for_the_schedule(session):
    from app.cart_quotes import QuoteInput,quote
    from app.main import availability
    _,reserved,reservation=setup(session)
    start=(now()+timedelta(days=3)).replace(hour=10,minute=0,second=0,microsecond=0)
    end=start+timedelta(days=1)
    reservation.start_at,reservation.end_at=start,end
    prefix=uuid.uuid4().hex[:8]
    session.add_all([Unit(type_id=reserved.type_id,code=prefix+'-00000001'),
        Unit(type_id=reserved.type_id,code=prefix+'-00000002',custody_order=str(uuid.uuid4()))])
    session.flush()
    result=quote(QuoteInput(start_at=start,end_at=end,items=[dict(type_id=reserved.type_id,quantity=2)]),session)
    assert result['items'][0]['stock_count']==2
    assert result['items'][0]['max_quantity']==1
    assert not result['valid'] and result['quote_token'] is None
    assert availability(reserved.type_id,start,end,session)['available']==1
