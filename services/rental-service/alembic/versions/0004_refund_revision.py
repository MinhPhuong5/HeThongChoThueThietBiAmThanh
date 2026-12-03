"""Order refund projection revision; financial truth remains in Payment Service."""
from alembic import op
import sqlalchemy as sa
revision='0004'
down_revision='0003'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('rental_orders',sa.Column('refund_revision',sa.BigInteger(),nullable=False,server_default='0'))

def downgrade():
    raise RuntimeError('Use a forward migration; destructive downgrade disabled.')
