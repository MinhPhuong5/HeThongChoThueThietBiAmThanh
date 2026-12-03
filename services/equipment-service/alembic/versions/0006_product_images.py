"""Durable image identity; existing product images and metadata remain untouched."""
from alembic import op
import sqlalchemy as sa
revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('product_images',sa.Column('id',sa.String(36),primary_key=True),sa.Column('type_id',sa.String(36),sa.ForeignKey('equipment_types.id'),nullable=False),sa.Column('operation_id',sa.String(100),nullable=False,unique=True),sa.Column('image_url',sa.Text(),nullable=False,unique=True),sa.Column('content_hash',sa.String(64),nullable=False),sa.Column('actor',sa.String(36),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False))
    op.create_index('ix_product_images_type_id','product_images',['type_id'])

def downgrade():
    raise RuntimeError('Use a forward migration; destructive downgrade disabled.')
