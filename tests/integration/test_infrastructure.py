import uuid
import httpx
import jwt
import pytest
from sqlalchemy import text
from common.runtime import Session, settings


@pytest.mark.parametrize('service', ['rental', 'equipment', 'revenue'])
def test_real_service_database_health(service):
    r = httpx.get(getattr(settings, service + '_url') + '/health')
    assert r.status_code == 200
    assert r.json() == {'status': 'ok', 'service': service}


def test_rental_migration_and_database_identity():
    with Session() as session:
        assert session.scalar(text('select current_database()')) == 'rental_db'
        assert session.scalar(text('select version_num from alembic_version')) == '0006'
        assert session.scalar(text("select count(*) from information_schema.tables where table_schema='public'")) >= 10


def test_rs256_issuer_and_audience(actor):
    from pathlib import Path
    claims = jwt.decode(actor['access_token'], Path(settings.jwt_public_key_path).read_text(), algorithms=['RS256'],
                        audience=settings.jwt_audience, issuer=settings.jwt_issuer)
    assert claims['role'] == 'ADMIN'


def test_registration_cannot_supply_role(rental):
    response = rental.post('/auth/register', json=dict(email=f'{uuid.uuid4().hex}@example.test', password='long-password-123', name='Customer', role='ADMIN'))
    assert response.status_code == 422


def test_auth_login_failure(rental):
    r = rental.post('/auth/login', json={'email': 'missing@example.test', 'password': 'wrong-long-password'})
    assert r.status_code == 401


@pytest.mark.parametrize('service,path', [('equipment', '/internal/reservations'), ('revenue', '/internal/events'), ('rental', '/admin/rentals/missing/handover')])
def test_internal_requires_service_identity(service, path):
    assert httpx.post(getattr(settings, service + '_url') + path, json={}).status_code == 401


def test_public_proxy_blocks_internal():
    for service in ('rental', 'equipment', 'revenue'):
        assert httpx.post(f'http://nginx/api/{service}/internal/anything', json={}).status_code == 404


def test_customer_cannot_admin(rental, equipment):
    data = dict(email=f'{uuid.uuid4().hex}@example.test', password=uuid.uuid4().hex, name='Customer')
    assert rental.post('/auth/register', json=data).status_code == 201
    login = rental.post('/auth/login', json={k: data[k] for k in ('email', 'password')}).json()
    assert equipment.get('/admin/units', headers={'Authorization': 'Bearer ' + login['access_token']}).status_code == 403
