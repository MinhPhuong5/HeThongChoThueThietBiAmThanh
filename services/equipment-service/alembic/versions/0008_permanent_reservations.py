"""Confirmed reservations have no payment expiry. Legacy rows are untouched."""
from alembic import op
import sqlalchemy as sa
revision='0008'
down_revision='0007'
branch_labels=None
depends_on=None
def upgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM allocation_groups WHERE status='HELD'")):
        raise RuntimeError('Resolve legacy payment holds explicitly before cutover')
    op.alter_column('allocation_groups','expires_at',nullable=True)
def downgrade():
    raise RuntimeError('Forward-only migration')
