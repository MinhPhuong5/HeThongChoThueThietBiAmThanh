"""Initial schema. This snapshot is immutable after first release."""
from alembic import op
from pathlib import Path

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    schema = Path(__file__).resolve().parents[1] / 'schema_0001.sql'
    for statement in schema.read_text(encoding='utf-8').split(';'):
        if statement.strip():
            op.execute(statement)

def downgrade():
    raise RuntimeError('Destructive downgrade disabled. Use a forward migration.')
