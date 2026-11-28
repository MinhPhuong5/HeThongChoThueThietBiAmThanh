import sys
import uuid
from pathlib import Path
import httpx
import pytest

sys.path.insert(0, '/code')
from common.runtime import Session, settings
from app.models import User
from sqlalchemy import select


@pytest.fixture(scope='session')
def actor():
    key = uuid.uuid4().hex[:12]
    data = {'email': f'test-{key}@example.test', 'password': uuid.uuid4().hex, 'name': 'Integration Admin'}
    with httpx.Client(base_url=settings.rental_url, timeout=15) as client:
        response = client.post('/auth/register', json=data)
        assert response.status_code == 201, response.text
        with Session.begin() as session:
            session.scalar(select(User).where(User.email == data['email'])).role = 'ADMIN'
        response = client.post('/auth/login', json={'email': data['email'], 'password': data['password']})
        assert response.status_code == 200
        return response.json()


@pytest.fixture
def headers(actor):
    return {'Authorization': 'Bearer ' + actor['access_token']}


@pytest.fixture
def internal_headers():
    return {'X-Service-Token': settings.internal_token}


@pytest.fixture
def equipment():
    with httpx.Client(base_url=settings.equipment_url, timeout=15) as client:
        yield client


@pytest.fixture
def rental():
    with httpx.Client(base_url=settings.rental_url, timeout=15) as client:
        yield client


@pytest.fixture
def stock(equipment, headers):
    def create(count=2):
        prefix = 'T' + uuid.uuid4().hex[:7].upper()
        t = equipment.post('/admin/types', headers=headers, json=dict(name=prefix, category_id=equipment.get('/categories').json()[0]['id'], daily_rate=240000, damaged_rate=500000, lost_rate=2000000))
        assert t.status_code == 201, t.text
        type_id = t.json()['id']
        units = []
        for i in range(count, 0, -1):
            u = equipment.post('/admin/units', headers=headers, json=dict(type_id=type_id, code=f'{prefix}-{i:04d}'))
            assert u.status_code == 201, u.text
            units.append(u.json())
        return type_id, sorted(units, key=lambda u: u['code'])
    return create
