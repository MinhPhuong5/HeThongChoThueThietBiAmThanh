"""One-time DDL snapshot exporter. Refuses to overwrite an existing snapshot."""
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
for name in ('rental', 'equipment', 'payment'):
    service = root / 'services' / f'{name}-service'
    target = service / 'alembic' / 'schema_0001.sql'
    if target.exists():
        raise SystemExit(f'{target.name} already exists; write a new migration instead.')
    source = '''from pathlib import Path
import sys
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql
sys.path.insert(0, str(Path.cwd().parents[0]))
from common.runtime import Base
from app import models
dialect=postgresql.dialect()
statements=[]
if 'reservations' in Base.metadata.tables: statements.append('CREATE EXTENSION IF NOT EXISTS btree_gist;')
for table in Base.metadata.sorted_tables:
    statements.append(str(CreateTable(table).compile(dialect=dialect))+';')
    for index in sorted(table.indexes,key=lambda i:i.name): statements.append(str(CreateIndex(index).compile(dialect=dialect))+';')
Path('alembic/schema_0001.sql').write_text('\\n'.join(statements),encoding='utf-8')
'''
    env = {**os.environ, 'DATABASE_URL': 'postgresql+psycopg://unused@localhost/unused', 'INTERNAL_TOKEN': 'offline-schema-export', 'SERVICE_NAME': name}
    subprocess.run([sys.executable, '-c', source], cwd=service, env=env, check=True)
print('Initial schemas frozen; no database connection used.')
