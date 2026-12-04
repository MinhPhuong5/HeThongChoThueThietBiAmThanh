"""New owned revenue ledger; no financial-history import."""
from alembic import op
from common.runtime import Base
from app import models
revision='rev0001'
down_revision=None
branch_labels=None
depends_on=None
def upgrade():
    Base.metadata.create_all(op.get_bind())
    op.execute("CREATE FUNCTION immutable_revenue() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Revenue facts are immutable'; END $$")
    for table in ('revenue_events','revenue_entries'):
        op.execute(f'CREATE TRIGGER revenue_readonly BEFORE UPDATE OR DELETE ON {table} FOR EACH STATEMENT EXECUTE FUNCTION immutable_revenue()')
def downgrade():
    raise RuntimeError('Revenue history must be preserved')
