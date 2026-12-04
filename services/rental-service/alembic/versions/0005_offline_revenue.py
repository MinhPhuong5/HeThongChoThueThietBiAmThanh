"""Offline bookings; preserve all legacy facts and quarantine their operations."""
from alembic import op
import sqlalchemy as sa
revision='0005'
down_revision='0004'
branch_labels=None
depends_on=None

def upgrade():
    connection=op.get_bind()
    # Never silently reinterpret an in-flight financial/physical workflow.
    if connection.scalar(sa.text("SELECT count(*) FROM saga_operations WHERE state='PENDING'")) or connection.scalar(sa.text("SELECT count(*) FROM rental_orders WHERE status NOT IN ('RETURNED','CANCELLED','EXPIRED','FAILED')")) or connection.scalar(sa.text("SELECT count(*) FROM rental_extensions WHERE status='PENDING_PAYMENT'")):
        raise RuntimeError('Legacy workflows require an explicit operator resolution before cutover')
    for table in ('rental_orders','saga_operations'):
        op.add_column(table,sa.Column('workflow_version',sa.String(20),nullable=False,server_default='LEGACY'))
        op.alter_column(table,'workflow_version',server_default='OFFLINE_V1')
    for name in ('handover_at','returned_at'):
        op.add_column('rental_orders',sa.Column(name,sa.DateTime(timezone=True),nullable=True))
    for name in ('overdue_amount','compensation_amount'):
        op.add_column('rental_orders',sa.Column(name,sa.BigInteger(),nullable=False,server_default='0'))
    op.add_column('rental_items',sa.Column('category_id',sa.String(36),nullable=True))
    op.add_column('rental_items',sa.Column('category_name',sa.String(150),nullable=True))
    op.add_column('rental_items',sa.Column('rental_amount',sa.BigInteger(),nullable=False,server_default='0'))
    op.execute("""CREATE FUNCTION protect_legacy_finance() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Archived financial history is read-only'; END $$""")
    for table in ('rental_extensions','financial_obligations'):
        op.execute(f'CREATE TRIGGER legacy_readonly BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH STATEMENT EXECUTE FUNCTION protect_legacy_finance()')

def downgrade():
    raise RuntimeError('Forward-only migration; legacy history must be preserved')
