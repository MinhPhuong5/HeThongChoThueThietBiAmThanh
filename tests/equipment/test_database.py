import sys
import uuid
from datetime import timedelta
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

sys.path.insert(0, '/code')
from common.runtime import Session, now
from app.main import expire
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


def test_expiration_releases_all_units_atomically(session):
    g, u, r = setup(session)
    expire(session)
    session.flush()
    assert g.status == 'EXPIRED'
    assert not r.active
    # Released interval becomes allocatable while historical reservation is retained.
    session.add(Reservation(group_id=g.id, unit_id=u.id, start_at=r.start_at, end_at=r.end_at))
    session.flush()


def test_confirmation_after_expiry_rejected(session):
    from app.main import confirm, Action
    from fastapi import HTTPException
    g, u, r = setup(session)
    with pytest.raises(HTTPException) as error:
        confirm(g.id, Action(operation_id=uuid.uuid4().hex), session)
    assert error.value.status_code == 409


def test_equipment_database_owner_and_migration(session):
    from sqlalchemy import text
    assert session.scalar(text('select current_database()')) == 'equipment_db'
    assert session.scalar(text('select version_num from alembic_version')) == '0007'


def test_availability_counts_effective_holds_without_expiration_writes(session):
    from app.main import availability
    g,u,r=setup(session)
    assert availability(u.type_id,r.start_at,r.end_at,session)['available']==1
    assert g.status=='HELD' and r.active, 'Read endpoint must not mutate expiration state'
    g.status='CONFIRMED';session.flush()
    assert availability(u.type_id,r.start_at,r.end_at,session)['available']==0, 'Confirmed reservation never expires by hold TTL'
    assert availability(u.type_id,r.end_at,r.end_at+timedelta(days=1),session)['available']==1, 'Half-open intervals remain adjacent'
    u.condition='DAMAGED';session.flush()
    assert availability(u.type_id,r.end_at,r.end_at+timedelta(days=1),session)['available']==0
