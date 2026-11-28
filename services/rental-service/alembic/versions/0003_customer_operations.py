"""Add read-only customer state and operation diagnostics; preserve all history."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision='0003'
down_revision='0002'
branch_labels=None
depends_on=None


def upgrade():
    op.add_column('users',sa.Column('status',sa.String(20),nullable=False,server_default='ACTIVE'))
    op.create_check_constraint('user_status_valid','users',"status IN ('ACTIVE','INACTIVE')")
    op.add_column('saga_operations',sa.Column('updated_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    op.add_column('saga_operations',sa.Column('last_attempt_at',sa.DateTime(timezone=True),nullable=True))
    op.add_column('saga_operations',sa.Column('step_history',postgresql.JSONB(),nullable=False,server_default=sa.text("'[]'::jsonb")))
    op.execute('UPDATE saga_operations SET updated_at=created_at')
    op.create_index('ix_rental_orders_created_id','rental_orders',['created_at','id'])
    op.create_index('ix_rental_orders_user_status','rental_orders',['user_id','status','created_at'])
    op.create_index('ix_users_name_id','users',['name','id'])
    op.create_index('ix_saga_kind_state_created','saga_operations',['kind','state','created_at'])
    op.create_index('ix_obligations_user_status','financial_obligations',['user_id','status'])
    op.create_index('ix_receipts_user_created','receipts',['user_id','created_at'])


def downgrade():
    raise RuntimeError('Destructive downgrade disabled; restore or use a forward migration.')
