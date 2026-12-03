"""Prevent duplicate image content without rewriting the image registry migration."""
from alembic import op
revision='0007'
down_revision='0006'
branch_labels=None
depends_on=None

def upgrade():
    op.create_unique_constraint('uq_product_image_content','product_images',['type_id','content_hash'])

def downgrade():
    raise RuntimeError('Use a forward migration; destructive downgrade disabled.')
