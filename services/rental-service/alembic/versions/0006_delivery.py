"""Snapshot delivery address and flat shipping fee on new rental orders."""
from alembic import op
import sqlalchemy as sa
revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('rental_orders',sa.Column('delivery_address',sa.String(500),nullable=True))
    op.add_column('rental_orders',sa.Column('shipping_fee',sa.BigInteger(),nullable=False,server_default='0'))
    op.create_check_constraint('rental_shipping_nonnegative','rental_orders','shipping_fee >= 0')
def downgrade():
    raise RuntimeError('Forward-only delivery snapshots')
