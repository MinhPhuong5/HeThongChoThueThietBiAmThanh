"""Enforce immutable receipts and reject duplicate evidence content."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('compensation_evidence', sa.Column('content_hash', sa.String(64), nullable=True))
    op.create_unique_constraint('unique_evidence_content', 'compensation_evidence', ['order_id', 'unit_id', 'content_hash'])
    op.execute("""CREATE FUNCTION reject_receipt_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN RAISE EXCEPTION 'Receipts are immutable'; END; $$""")
    op.execute('CREATE TRIGGER immutable_receipt BEFORE UPDATE OR DELETE ON receipts FOR EACH ROW EXECUTE FUNCTION reject_receipt_mutation()')


def downgrade():
    raise RuntimeError('Destructive downgrade disabled; use a forward migration')
