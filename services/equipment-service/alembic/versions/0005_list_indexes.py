"""Stable pagination indexes; no seed data changes."""
from alembic import op
revision='0005'
down_revision='0004'
branch_labels=None
depends_on=None
def upgrade():
    op.create_index('ix_types_active_name_id','equipment_types',['active','name','id'])
    op.create_index('ix_units_type_condition_code','equipment_units',['type_id','condition','code'])
    op.create_index('ix_history_unit_created_id','equipment_condition_history',['unit_id','created_at','id'])
    op.create_index('ix_reservations_active_start_id','reservations',['active','start_at','id'])
def downgrade():
    raise RuntimeError('Use a forward migration; destructive downgrade disabled.')
