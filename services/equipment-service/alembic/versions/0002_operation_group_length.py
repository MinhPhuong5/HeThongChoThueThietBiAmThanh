"""Allow allocation group keys derived from a Saga operation ID."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint('reservations_group_id_fkey', 'reservations', type_='foreignkey')
    op.alter_column('allocation_groups', 'id', type_=sa.String(100), existing_type=sa.String(36))
    op.alter_column('reservations', 'group_id', type_=sa.String(100), existing_type=sa.String(36))
    op.create_foreign_key('reservations_group_id_fkey', 'reservations', 'allocation_groups', ['group_id'], ['id'])


def downgrade():
    raise RuntimeError('Destructive downgrade disabled; use a forward migration')
