"""Nonempty legacy financial facts are archived, never imported into revenue."""
import ast,os,subprocess,sys,uuid
from pathlib import Path
import pytest
from sqlalchemy import create_engine,text
from sqlalchemy.exc import DBAPIError
from common.runtime import engine,settings

def test_nonempty_payment_archive_is_immutable_and_not_new_revenue():
    assert settings.test_mode
    name='echo_migration_'+uuid.uuid4().hex
    admin=engine.execution_options(isolation_level='AUTOCOMMIT')
    with admin.connect() as c:c.exec_driver_sql('CREATE DATABASE '+name)
    target=create_engine(engine.url.set(database=name))
    try:
        with target.begin() as c:
            for statement in Path('/legacy-schema/schema_0001.sql').read_text().split(';'):
                if statement.strip():c.execute(text(statement))
            c.execute(text("CREATE TABLE alembic_version(version_num varchar(32) PRIMARY KEY); INSERT INTO alembic_version VALUES ('0001')"))
            c.execute(text("INSERT INTO payments(id,reference,kind,user_id,amount,status,fingerprint,url,expires_at,created_at) VALUES ('p','order-original','RENTAL','customer-original',123456,'PAID','hash','historic-url',now(),now())"))
            c.execute(text("INSERT INTO gateway_transactions(id,payment_id,amount,pay_date,created_at) VALUES ('t','p',123456,'20301203090000',now())"))
            c.execute(text("INSERT INTO refunds(id,payment_id,transaction_id,amount,status,gateway_request_id,detail,created_at) VALUES ('r','p','t',123456,'REFUNDED','original-bank-ref',jsonb_build_object('original',true),now())"))
        tables=['payments','gateway_transactions','refunds','alembic_version']
        with target.connect() as c:before={t:c.execute(text(f'SELECT to_jsonb(t) FROM {t} t')).scalars().all() for t in tables}
        tree=ast.parse(Path('/cutover.py').read_text(encoding='utf-8'))
        ddl=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='archive' for t in n.targets))
        with target.connect() as c:c.execute(text(ddl));c.commit()
        env={**os.environ,'DATABASE_URL':target.url.render_as_string(hide_password=False)}
        result=subprocess.run([sys.executable,'-m','alembic','upgrade','head'],env=env,capture_output=True)
        assert result.returncode==0
        with target.connect() as c:
            assert {t:c.execute(text(f'SELECT to_jsonb(t) FROM legacy_payment.{t} t')).scalars().all() for t in tables}==before
            assert c.scalar(text('SELECT count(*) FROM revenue_entries'))==0
        with pytest.raises(DBAPIError,match='read-only'):
            with target.begin() as c:c.execute(text("UPDATE legacy_payment.payments SET amount=1 WHERE id='p'"))
    finally:
        target.dispose()
        assert name.startswith('echo_migration_') and len(name)==47
        with admin.connect() as c:c.exec_driver_sql('DROP DATABASE '+name+' WITH (FORCE)')
