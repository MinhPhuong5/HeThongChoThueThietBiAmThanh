"""Run real historical migrations in a disposable DB owned by this test only."""
import os,subprocess,sys,uuid
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.exc import DBAPIError
from common.runtime import engine,settings

def test_offline_migration_refuses_pending_and_preserves_history():
    assert settings.test_mode
    name='echo_migration_'+uuid.uuid4().hex
    admin=engine.execution_options(isolation_level='AUTOCOMMIT')
    with admin.connect() as c:c.exec_driver_sql('CREATE DATABASE '+name)
    target=create_engine(engine.url.set(database=name))
    env={**os.environ,'DATABASE_URL':target.url.render_as_string(hide_password=False)}
    def migrate(revision):return subprocess.run([sys.executable,'-m','alembic','upgrade',revision],env=env,capture_output=True).returncode
    try:
        assert migrate('0004')==0
        with target.begin() as c:
            c.execute(text("INSERT INTO users(id,email,name,password_hash,role,created_at) VALUES ('u','legacy@example.test','Original name','original-hash','CUSTOMER',now())"))
            c.execute(text("INSERT INTO rental_orders(id,user_id,status,start_at,end_at,total,daily_total,created_at) VALUES ('o','u','RETURNED',now()-interval '2 day',now()-interval '1 day',240000,240000,now())"))
            c.execute(text("INSERT INTO rental_extensions(id,order_id,old_end,new_end,amount,status,payment_id) VALUES ('e','o',now()-interval '2 day',now()-interval '1 day',240000,'CONFIRMED','legacy-paid')"))
            c.execute(text("INSERT INTO financial_obligations(id,user_id,order_id,kind,amount,status,detail) VALUES ('d','u','o','DAMAGED',123456,'PAID','{\"note\":\"original evidence\"}')"))
            c.execute(text("INSERT INTO receipts(id,user_id,payment_id,snapshot,created_at) VALUES ('r','u','legacy-paid',jsonb_build_object('amount',240000),now())"))
            c.execute(text("INSERT INTO saga_operations(id,user_id,order_id,kind,state,step,fingerprint,payload,result,attempts,next_attempt,created_at) VALUES ('s','u','o','EXTENSION','COMPLETED','START','hash','{}','{}',0,now(),now())"))
        # Each legacy pending condition must fail atomically, with its original state intact.
        for table,column,busy,closed in [('rental_orders','status','CONFIRMED','RETURNED'),('saga_operations','state','PENDING','COMPLETED'),('rental_extensions','status','PENDING_PAYMENT','CONFIRMED')]:
            with target.begin() as c:c.execute(text(f"UPDATE {table} SET {column}=:value"),{'value':busy})
            assert migrate('head')!=0
            with target.connect() as c:
                assert c.scalar(text('SELECT version_num FROM alembic_version'))=='0004'
                assert c.scalar(text(f'SELECT {column} FROM {table}'))==busy
            with target.begin() as c:c.execute(text(f"UPDATE {table} SET {column}=:value"),{'value':closed})
        tables=['users','rental_extensions','financial_obligations','receipts']
        with target.connect() as c:before={t:c.execute(text(f'SELECT to_jsonb(t) FROM {t} t ORDER BY id')).scalars().all() for t in tables}
        assert migrate('head')==0
        with target.connect() as c:
            assert {t:c.execute(text(f'SELECT to_jsonb(t) FROM {t} t ORDER BY id')).scalars().all() for t in tables}==before
            assert c.scalar(text("SELECT workflow_version FROM rental_orders WHERE id='o'"))=='LEGACY'
            assert c.scalar(text("SELECT workflow_version FROM saga_operations WHERE id='s'"))=='LEGACY'
        for table in ('rental_extensions','financial_obligations'):
            with pytest.raises(DBAPIError,match='read-only'):
                with target.begin() as c:c.execute(text(f'UPDATE {table} SET amount=amount+1'))
    finally:
        target.dispose()
        assert name.startswith('echo_migration_') and len(name)==47
        with admin.connect() as c:c.exec_driver_sql('DROP DATABASE '+name+' WITH (FORCE)')
