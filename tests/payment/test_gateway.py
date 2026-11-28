"""Signed callback simulations against real PostgreSQL; NOT a real Sandbox transaction."""
import sys
import uuid
from datetime import timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session as SQLSession

sys.path.insert(0, '/code')
from common.runtime import db, engine, now, settings
from app.main import app
from app.gateway import sign, verify, canonical
from app.models import Event, Payment, Refund, Transaction


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(settings, 'vnpay_tmn_code', 'TESTONLY')
    monkeypatch.setattr(settings, 'vnpay_hash_secret', uuid.uuid4().hex)
    with engine.connect() as connection:
        transaction = connection.begin()
        session = SQLSession(bind=connection, join_transaction_mode='create_savepoint', expire_on_commit=False)
        app.dependency_overrides[db] = lambda: session
        client = TestClient(app)  # no lifespan worker: all gateway interactions are explicit test inputs.
        yield client, session
        app.dependency_overrides.clear()
        session.close()
        transaction.rollback()


def create(client):
    body = dict(operation_id=uuid.uuid4().hex, reference=uuid.uuid4().hex, kind='RENTAL', user_id=uuid.uuid4().hex, amount=240000, expires_at=(now()+timedelta(minutes=10)).isoformat())
    response = client.post('/internal/payments', headers={'X-Service-Token': settings.internal_token}, json=body)
    assert response.status_code == 200, response.text
    return body, response.json()


def ipn_params(payment, **changes):
    params = dict(vnp_TmnCode=settings.vnpay_tmn_code, vnp_TxnRef=payment['id'], vnp_Amount='24000000', vnp_ResponseCode='00', vnp_TransactionStatus='00', vnp_TransactionNo=str(uuid.uuid4().int)[:15], vnp_PayDate='20261121120000')
    params.update(changes)
    params['vnp_SecureHash'] = sign(params)
    return params


def test_url_hmac_amount_and_replay(setup):
    from urllib.parse import urlparse, parse_qsl
    client, _ = setup
    body, payment = create(client)
    params = dict(parse_qsl(urlparse(payment['url']).query))
    assert verify(params)
    assert params['vnp_Amount'] == '24000000'
    assert params['vnp_TxnRef'] == payment['id']
    assert client.post('/internal/payments', headers={'X-Service-Token': settings.internal_token}, json=body).json() == payment


def test_tampered_ipn_rejected(setup):
    client, session = setup
    _, payment = create(client)
    params = ipn_params(payment)
    params['vnp_Amount'] = '1'
    assert client.get('/vnpay/ipn', params=params).json()['RspCode'] == '97'
    assert session.get(Payment, payment['id']).status == 'PENDING'


def test_duplicate_ipn_exactly_once(setup):
    client, session = setup
    _, payment = create(client)
    params = ipn_params(payment)
    assert client.get('/vnpay/ipn', params=params).json()['RspCode'] == '00'
    assert client.get('/vnpay/ipn', params=params).json()['RspCode'] == '02'
    assert len(session.scalars(select(Transaction).where(Transaction.payment_id == payment['id'])).all()) == 1
    assert len(session.scalars(select(Event).where(Event.payment_id == payment['id'])).all()) == 1
    assert session.get(Payment, payment['id']).status == 'PAID'


def test_distinct_duplicate_charge_creates_surplus_refund(setup):
    client, session = setup
    _, payment = create(client)
    client.get('/vnpay/ipn', params=ipn_params(payment))
    client.get('/vnpay/ipn', params=ipn_params(payment))
    refunds = session.scalars(select(Refund).where(Refund.payment_id == payment['id'])).all()
    assert len(refunds) == 1 and refunds[0].amount == 240000
    assert refunds[0].status == 'PENDING'


def test_signed_wrong_amount_rejected(setup):
    client, _ = setup
    _, payment = create(client)
    assert client.get('/vnpay/ipn', params=ipn_params(payment, vnp_Amount='100')).json()['RspCode'] == '04'


def test_browser_redirect_does_not_mark_paid(setup):
    client, session = setup
    _, payment = create(client)
    assert client.get('/vnpay/return', params=ipn_params(payment)).status_code == 404
    assert session.get(Payment, payment['id']).status == 'PENDING'


def test_duplicate_parameters_rejected(setup):
    client, _ = setup
    _, payment = create(client)
    params = list(ipn_params(payment).items()) + [('vnp_Amount', '1')]
    assert client.get('/vnpay/ipn', params=params).json()['RspCode'] == '97'


def test_failed_gateway_transaction_does_not_pay(setup):
    client, session = setup
    _, payment = create(client)
    assert client.get('/vnpay/ipn', params=ipn_params(payment, vnp_TransactionStatus='02')).json()['RspCode'] == '00'
    assert session.get(Payment, payment['id']).status == 'PENDING'


def test_refund_request_durable_and_idempotent(setup):
    client, session = setup
    _, payment = create(client)
    client.get('/vnpay/ipn', params=ipn_params(payment))
    body = {'operation_id': uuid.uuid4().hex, 'payment_id': payment['id']}
    a = client.post('/internal/refunds', headers={'X-Service-Token': settings.internal_token}, json=body)
    b = client.post('/internal/refunds', headers={'X-Service-Token': settings.internal_token}, json=body)
    assert a.status_code == 200 and a.json() == b.json()
    assert a.json()['status'] == 'PENDING'
    assert len(session.scalars(select(Refund).where(Refund.payment_id == payment['id'])).all()) == 1


def test_refund_timeout_becomes_unknown_then_queries_before_any_resend(setup, monkeypatch):
    import httpx
    from sqlalchemy.orm import sessionmaker
    from app import main
    from common import runtime
    from contextlib import contextmanager
    from types import SimpleNamespace
    client, session = setup
    _, payment = create(client)
    client.get('/vnpay/ipn', params=ipn_params(payment))
    key = uuid.uuid4().hex
    client.post('/internal/refunds', headers={'X-Service-Token': settings.internal_token}, json={'operation_id': key, 'payment_id': payment['id']}).raise_for_status()
    factory = sessionmaker(bind=session.connection(), join_transaction_mode='create_savepoint', expire_on_commit=False)
    monkeypatch.setattr(main, 'Session', factory)
    # The outer rollback transaction retains the creation advisory xact lock.
    # Reuse its PostgreSQL connection for the lock path; commit remains owned by
    # the harness so no test rows escape rollback. Queries and locks are real PG.
    class TestLockConnection:
        def scalar(self, *args, **kwargs):
            return session.connection().scalar(*args, **kwargs)
        def execute(self, *args, **kwargs):
            return session.connection().execute(*args, **kwargs)
        def commit(self):
            pass
    @contextmanager
    def lock_connection():
        yield TestLockConnection()
    monkeypatch.setattr(runtime, 'engine', SimpleNamespace(connect=lock_connection))
    calls = []
    def timeout(payment, transaction=None, refund=None):
        calls.append('refund' if refund else 'query')
        raise httpx.ReadTimeout('simulated gateway timeout')
    monkeypatch.setattr(main, 'gateway_api', timeout)
    main.reconcile_refund(key)
    session.expire_all()
    assert session.get(Refund, key).status == 'UNKNOWN'
    main.reconcile_refund(key)
    assert calls == ['refund', 'query']
    assert session.get(Refund, key).status != 'REFUNDED'
