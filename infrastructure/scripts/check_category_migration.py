"""Capture/verify unchanged business rows across the category forward migration."""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('mode', choices=['capture', 'verify'])
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
snapshot = root / '.secrets/category-migration-baseline.json'
script = '''import hashlib,json
from common.runtime import Session
from sqlalchemy import text
queries = {
 'products': 'SELECT id,name,description,image_url,daily_rate,damaged_rate,lost_rate,active FROM equipment_types ORDER BY id',
 'units': 'SELECT id,type_id,code,condition,active,custody_order FROM equipment_units ORDER BY id',
 'groups': 'SELECT id,order_id,snapshot FROM allocation_groups ORDER BY id',
 'reservations': 'SELECT id,group_id,unit_id,start_at,end_at FROM reservations ORDER BY id'
}
with Session() as session:
 result={}
 for name,query in queries.items():
  rows=[list(row) for row in session.execute(text(query))]
  result[name]={'count':len(rows),'sha256':hashlib.sha256(json.dumps(rows,sort_keys=True,default=str).encode()).hexdigest()}
 print(json.dumps(result))
'''
result = subprocess.run(['docker', 'compose', 'exec', '-T', 'equipment', 'python', '-c', script], cwd=root, capture_output=True, text=True, encoding='utf-8', check=True)
current = json.loads(result.stdout)
if args.mode == 'capture':
    if snapshot.exists():
        raise SystemExit('Baseline already exists; refusing to overwrite migration evidence.')
    snapshot.write_text(json.dumps(current, indent=2), encoding='utf-8')
    print('Captured counts and hashes of existing business rows before migration.')
else:
    assert current == json.loads(snapshot.read_text(encoding='utf-8')), 'Existing business rows changed across migration'
    print('PASS: products, physical units, group snapshots and reservation rows unchanged after migration.')
print({name: value['count'] for name, value in current.items()})
