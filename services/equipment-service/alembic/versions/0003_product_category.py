"""Persist product categories for catalogue navigation."""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('equipment_types', sa.Column('category', sa.String(100), nullable=False, server_default='Khác'))
    op.execute("""UPDATE equipment_types SET category = CASE
        WHEN lower(name) ~ '(micro|mic)' THEN 'Micro'
        WHEN lower(name) ~ '(mixer|bàn trộn)' THEN 'Bàn trộn'
        WHEN lower(name) ~ '(tai nghe|headphone)' THEN 'Tai nghe'
        WHEN lower(name) ~ '(loa|speaker)' THEN 'Loa'
        ELSE 'Khác' END""")


def downgrade():
    raise RuntimeError('Destructive downgrade disabled; use a forward migration')
