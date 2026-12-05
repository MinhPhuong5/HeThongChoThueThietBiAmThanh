"""Delivery metadata and allocated shipping revenue; existing facts stay immutable."""
from alembic import op
import sqlalchemy as sa
revision='rev0002'
down_revision='rev0001'
branch_labels=None
depends_on=None
def upgrade():
    connection=op.get_bind()
    # The initial Revenue revision also supports fresh database creation from metadata.
    for table in ('revenue_events','revenue_entries'):
        columns={c['name'] for c in sa.inspect(connection).get_columns(table)}
        if 'delivery_address' not in columns:op.add_column(table,sa.Column('delivery_address',sa.String(500),nullable=True))
        if table=='revenue_events' and 'shipping_fee' not in columns:op.add_column(table,sa.Column('shipping_fee',sa.BigInteger(),nullable=False,server_default='0'))
    for check in sa.inspect(connection).get_check_constraints('revenue_entries'):
        if 'kind' in check['sqltext'] and 'SHIPPING' not in check['sqltext']:
            op.drop_constraint(check['name'],'revenue_entries',type_='check')
            op.create_check_constraint(check['name'],'revenue_entries',"kind IN ('RENTAL','OVERDUE','COMPENSATION','SHIPPING')")
    if not any('shipping_fee' in c['sqltext'] for c in sa.inspect(connection).get_check_constraints('revenue_events')):
        op.create_check_constraint('revenue_shipping_nonnegative','revenue_events','shipping_fee >= 0')
def downgrade():
    raise RuntimeError('Revenue facts must be preserved')
