"""Manual refunds; legacy gateway obligations are preserved and frozen for review."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision='0002'
down_revision='0001'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('gateway_events',sa.Column('attempts',sa.Integer(),nullable=False,server_default='0'))
    op.add_column('gateway_events',sa.Column('next_attempt',sa.DateTime(timezone=True),nullable=False,server_default=sa.text('now()')))
    op.add_column('gateway_events',sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.text('now()')))
    op.execute('CREATE SEQUENCE manual_refund_code_seq')
    op.execute('CREATE SEQUENCE manual_refund_event_seq')
    columns=[sa.Column('customer_name',sa.String(150),nullable=False,server_default=''),sa.Column('customer_email',sa.String(254),nullable=False,server_default=''),sa.Column('method',sa.String(30),nullable=False,server_default='GATEWAY_VNPAY'),sa.Column('code',sa.String(30)),sa.Column('customer_id',sa.String(36)),sa.Column('rental_id',sa.String(100)),sa.Column('business_key',sa.String(150)),sa.Column('reason',sa.String(40),nullable=False,server_default='LEGACY_REVIEW'),sa.Column('bank_info',postgresql.JSONB(),nullable=False,server_default=sa.text("'{}'::jsonb")),sa.Column('bank_snapshot',postgresql.JSONB(),nullable=False,server_default=sa.text("'{}'::jsonb")),sa.Column('claimed_by',sa.String(36)),sa.Column('confirmed_by',sa.String(36)),sa.Column('bank_info_at',sa.DateTime(timezone=True)),sa.Column('processing_at',sa.DateTime(timezone=True)),sa.Column('transferred_at',sa.DateTime(timezone=True)),sa.Column('confirmed_at',sa.DateTime(timezone=True)),sa.Column('sender_bank_bin',sa.String(6)),sa.Column('bank_transaction_ref',sa.String(100)),sa.Column('transfer_day',sa.Date()),sa.Column('note',sa.Text(),nullable=False,server_default=''),sa.Column('legacy_snapshot',postgresql.JSONB(),nullable=False,server_default=sa.text("'{}'::jsonb")),sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.text('now()'))]
    for column in columns:op.add_column('refunds',column)
    op.create_unique_constraint('uq_refunds_code','refunds',['code']);op.create_unique_constraint('uq_refunds_business_key','refunds',['business_key'])
    op.create_unique_constraint('uq_manual_bank_transfer','refunds',['sender_bank_bin','bank_transaction_ref','transfer_day'])
    op.create_check_constraint('refund_method_valid','refunds',"method IN ('GATEWAY_VNPAY','MANUAL_BANK_TRANSFER')")
    op.create_index('ix_refunds_customer_id','refunds',['customer_id']);op.create_index('ix_refunds_rental_id','refunds',['rental_id']);op.create_index('ix_refunds_customer_created_id','refunds',['customer_id','created_at','id'])
    op.create_table('refund_operations',sa.Column('id',sa.String(100),primary_key=True),sa.Column('refund_id',sa.String(100),sa.ForeignKey('refunds.id'),nullable=False),sa.Column('actor',sa.String(36),nullable=False),sa.Column('kind',sa.String(30),nullable=False),sa.Column('fingerprint',sa.String(64),nullable=False),sa.Column('result',postgresql.JSONB(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_refund_operations_refund_id','refund_operations',['refund_id'])
    op.create_table('refund_history',sa.Column('id',sa.String(36),primary_key=True),sa.Column('refund_id',sa.String(100),sa.ForeignKey('refunds.id'),nullable=False),sa.Column('actor',sa.String(100),nullable=False),sa.Column('action',sa.String(40),nullable=False),sa.Column('from_status',sa.String(30)),sa.Column('to_status',sa.String(30),nullable=False),sa.Column('detail',postgresql.JSONB(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_refund_history_refund_id','refund_history',['refund_id'])
    op.create_table('refund_evidence',sa.Column('id',sa.String(36),primary_key=True),sa.Column('refund_id',sa.String(100),sa.ForeignKey('refunds.id'),nullable=False),sa.Column('content_hash',sa.String(64),nullable=False),sa.Column('file_hash',sa.String(64),nullable=False),sa.Column('filename',sa.String(100),nullable=False,unique=True),sa.Column('actor',sa.String(36),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),sa.UniqueConstraint('refund_id','content_hash',name='uq_refund_evidence_content'))
    op.create_index('ix_refund_evidence_refund_id','refund_evidence',['refund_id'])
    # Never infer that a legacy remote call failed. Preserve every original reference/detail.
    op.execute("UPDATE refunds r SET customer_id=p.user_id,rental_id=CASE WHEN p.kind='RENTAL' THEN p.reference ELSE NULL END,code='RF'||upper(substr(md5(r.id),1,10)),legacy_snapshot=jsonb_build_object('status',r.status,'gateway_request_id',r.gateway_request_id,'detail',r.detail),status=CASE WHEN r.status IN ('PENDING','UNKNOWN','PROCESSING') THEN 'NEEDS_REVIEW' ELSE r.status END FROM payments p WHERE p.id=r.payment_id")
    op.execute("INSERT INTO refund_history (id,refund_id,actor,action,from_status,to_status,detail,created_at) SELECT substr(md5('legacy:'||id),1,8)||'-'||substr(md5('legacy:'||id),9,4)||'-'||substr(md5('legacy:'||id),13,4)||'-'||substr(md5('legacy:'||id),17,4)||'-'||substr(md5('legacy:'||id),21,12),id,'migration','LEGACY_PRESERVED',legacy_snapshot->>'status',status,jsonb_build_object('method',method),now() FROM refunds")

    op.execute("""CREATE FUNCTION guard_completed_manual_refund() RETURNS trigger AS $$ BEGIN
        IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Refund obligations are append-only'; END IF;
        IF OLD.status IN ('COMPLETED','REFUNDED') AND (to_jsonb(NEW)-'updated_at'-'customer_name'-'customer_email') IS DISTINCT FROM (to_jsonb(OLD)-'updated_at'-'customer_name'-'customer_email') THEN RAISE EXCEPTION 'Completed refund is immutable'; END IF;
        RETURN NEW; END; $$ LANGUAGE plpgsql""")
    op.execute("CREATE TRIGGER completed_refund_immutable BEFORE UPDATE OR DELETE ON refunds FOR EACH ROW EXECUTE FUNCTION guard_completed_manual_refund()")
    op.execute("""CREATE FUNCTION guard_refund_audit() RETURNS trigger AS $$ BEGIN RAISE EXCEPTION 'Refund audit records are immutable'; END; $$ LANGUAGE plpgsql""")
    for table in ('refund_history','refund_operations'):
        op.execute('CREATE TRIGGER '+table+'_immutable BEFORE UPDATE OR DELETE ON '+table+' FOR EACH ROW EXECUTE FUNCTION guard_refund_audit()')
    op.execute("""CREATE FUNCTION guard_refund_evidence() RETURNS trigger AS $$ BEGIN
        IF EXISTS (SELECT 1 FROM refunds WHERE id=OLD.refund_id AND status IN ('COMPLETED','REFUNDED')) THEN RAISE EXCEPTION 'Completed refund evidence is immutable'; END IF;
        RAISE EXCEPTION 'Evidence must be appended, never overwritten'; END; $$ LANGUAGE plpgsql""")
    op.execute('CREATE TRIGGER refund_evidence_immutable BEFORE UPDATE OR DELETE ON refund_evidence FOR EACH ROW EXECUTE FUNCTION guard_refund_evidence()')

def downgrade():
    raise RuntimeError('Manual financial schema cannot be downgraded to automatic gateway refunds.')
