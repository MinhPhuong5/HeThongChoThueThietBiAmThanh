"""Forward-only legacy financial migration, exclusively on an empty TESTONLY database."""
import sys
sys.path.insert(0,'/code')
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from common.runtime import Session,settings

assert settings.vnpay_tmn_code=='TESTONLY'
assert settings.service_name=='payment'
with Session() as db:
    assert db.scalar(text("SELECT to_regclass('public.alembic_version')")) is None, 'Requires a fresh database'
config=Config('alembic.ini');command.upgrade(config,'0001')
states=['PENDING','UNKNOWN','PROCESSING','REFUNDED']
with Session.begin() as db:
    for index,state in enumerate(states):
        args={'id':str(index),'status':state}
        db.execute(text("INSERT INTO payments VALUES (:id,:id,'RENTAL','legacy-owner',200000,'PAID',repeat('a',64),'',now(),now())"),args)
        db.execute(text("INSERT INTO gateway_transactions VALUES (:id,:id,200000,'20261202100000',now())"),args)
        db.execute(text("INSERT INTO refunds VALUES (:id,:id,:id,200000,:status,:id,'{\"remote_reference\":\"keep-me\"}',now())"),args)
    before={r['id']:dict(r) for r in db.execute(text('SELECT * FROM refunds')).mappings()}
command.upgrade(config,'head')
with Session() as db:
    for row in db.execute(text('SELECT * FROM refunds')).mappings():
        original=before[row['id']]
        for field,value in original.items():
            if field!='status':assert row[field]==value,(field,row['id'])
        assert row['status']==('REFUNDED' if original['status']=='REFUNDED' else 'NEEDS_REVIEW')
        assert row['legacy_snapshot']['status']==original['status']
        assert row['legacy_snapshot']['detail']==original['detail']
        assert row['method']=='GATEWAY_VNPAY' and row['customer_id']=='legacy-owner'
    assert db.scalar(text('SELECT count(*) FROM refund_history'))==4
command.upgrade(config,'head');command.check(config)
with Session() as db:assert db.scalar(text('SELECT count(*) FROM refund_history'))==4
try:command.downgrade(config,'0001')
except RuntimeError as error:assert 'cannot be downgraded' in str(error)
else:raise AssertionError('Unsafe financial downgrade accepted')
with Session() as db:assert db.scalar(text('SELECT version_num FROM alembic_version'))=='0002'
print('5 passed: legacy financial fields preserved; unknown outcomes frozen; idempotent migration/audit; no drift; unsafe downgrade refused')
