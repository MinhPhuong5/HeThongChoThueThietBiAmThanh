"""Normalize categories without deleting existing products, stock or reservations."""
import json
import uuid
from pathlib import Path
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('equipment_categories',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('code', sa.String(50), nullable=False, unique=True),
        sa.Column('name', sa.String(150), nullable=False),
        sa.Column('description', sa.Text(), nullable=False, server_default=''),
        sa.Column('status', sa.String(20), nullable=False, server_default='ACTIVE'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('ACTIVE','INACTIVE')", name='category_status_valid'))
    op.add_column('equipment_types', sa.Column('category_id', sa.String(36), nullable=True))
    op.add_column('equipment_types', sa.Column('brand', sa.String(150), nullable=False, server_default=''))
    op.add_column('equipment_types', sa.Column('specifications', postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")))
    connection = op.get_bind()
    categories = json.loads((Path(__file__).parents[1] / 'data/0004_categories.json').read_text(encoding='utf-8'))
    for item in categories:
        category_id = str(uuid.uuid4())
        connection.execute(sa.text('INSERT INTO equipment_categories (id,code,name,description) VALUES (:id,:code,:name,:description)'),
                           dict(id=category_id, code=item['code'], name=item['name'], description=item['description']))
        for old_name in [item['name'], *item['legacy_names']]:
            connection.execute(sa.text('UPDATE equipment_types SET category_id=:id WHERE category=:name AND category_id IS NULL'),
                               dict(id=category_id, name=old_name))
    # Preserve custom legacy category names as separate records, too.
    for name in connection.execute(sa.text('SELECT DISTINCT category FROM equipment_types WHERE category_id IS NULL')).scalars():
        category_id = str(uuid.uuid4())
        connection.execute(sa.text('INSERT INTO equipment_categories (id,code,name) VALUES (:id,:code,:name)'),
                           dict(id=category_id, code='LEGACY_' + uuid.uuid4().hex[:12].upper(), name=name))
        connection.execute(sa.text('UPDATE equipment_types SET category_id=:id WHERE category=:name AND category_id IS NULL'), dict(id=category_id, name=name))
    op.alter_column('equipment_types', 'category_id', nullable=False)
    op.create_foreign_key('equipment_types_category_id_fkey', 'equipment_types', 'equipment_categories', ['category_id'], ['id'], ondelete='RESTRICT')
    op.create_index('ix_equipment_types_category_id', 'equipment_types', ['category_id'])
    op.drop_column('equipment_types', 'category')


def downgrade():
    raise RuntimeError('Destructive downgrade disabled; use a forward migration')
