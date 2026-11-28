import sys
import uuid
from datetime import timedelta
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session as SQLSession
sys.path.insert(0,'/code')
from common.runtime import engine,now
from app.models import User,Order,Receipt,Obligation,Saga


@pytest.fixture
def session():
    with engine.connect() as connection:
        transaction=connection.begin()
        session=SQLSession(bind=connection,join_transaction_mode='create_savepoint',expire_on_commit=False)
        yield session
        session.close();transaction.rollback()


def setup(session):
    u=User(email=uuid.uuid4().hex+'@persistence.test',name='Snapshot test',password_hash='unused-test-hash')
    session.add(u);session.flush()
    order=Order(user_id=u.id,start_at=now(),end_at=now()+timedelta(days=1))
    session.add(order);session.flush()
    return u,order


def test_receipt_update_rejected_by_database(session):
    user,_=setup(session)
    r=Receipt(user_id=user.id,payment_id=uuid.uuid4().hex,snapshot={'amount':100000})
    session.add(r);session.flush()
    with pytest.raises(DBAPIError,match='immutable'):
        session.execute(text("UPDATE receipts SET snapshot = '{}'::jsonb WHERE id=:id"),{'id':r.id})


def test_receipt_delete_rejected_by_database(session):
    user,_=setup(session)
    r=Receipt(user_id=user.id,payment_id=uuid.uuid4().hex,snapshot={'amount':100000})
    session.add(r);session.flush()
    with pytest.raises(DBAPIError,match='immutable'):
        session.execute(text('DELETE FROM receipts WHERE id=:id'),{'id':r.id})


def test_idempotency_cannot_cross_target_order(session):
    from app.routes import existing,OperationInput
    from common.runtime import fingerprint
    from fastapi import HTTPException
    user,order=setup(session)
    body=OperationInput(operation_id=uuid.uuid4().hex)
    session.add(Saga(id=body.operation_id,user_id=user.id,order_id=order.id,kind='CANCEL',fingerprint=fingerprint(body.model_dump(mode='json')),payload={}))
    session.flush()
    assert existing(session,body,{'sub':user.id},'CANCEL',order.id)
    with pytest.raises(HTTPException) as error:
        existing(session,body,{'sub':user.id},'CANCEL',uuid.uuid4().hex)
    assert error.value.status_code==409
