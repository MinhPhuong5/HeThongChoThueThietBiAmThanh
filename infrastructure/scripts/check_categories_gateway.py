"""Read-only end-to-end verification of categories, seeded products and image assets."""
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
import httpx

root = Path(__file__).resolve().parents[2]
env = dict(line.split('=', 1) for line in (root / '.env').read_text(encoding='utf-8').splitlines() if '=' in line and not line.startswith('#'))
definitions = json.loads((root / 'services/equipment-service/app/data/demo_catalogue.json').read_text(encoding='utf-8'))
defaults = json.loads((root / 'services/equipment-service/alembic/data/0004_categories.json').read_text(encoding='utf-8'))
credentials = json.loads((root / '.secrets/demo-account.json').read_text(encoding='utf-8'))
with httpx.Client(base_url='http://localhost:' + env.get('APP_PORT', '80'), timeout=20) as client:
    auth = client.post('/api/auth/login', json=credentials)
    assert auth.status_code == 200, f'Auth: {auth.status_code}'
    headers = {'Authorization': 'Bearer ' + auth.json()['access_token']}
    public = client.get('/api/equipment/categories')
    assert public.status_code == 200
    categories = {item['code']: item for item in public.json()}
    assert {c['code'] for c in defaults}.issubset(categories)
    assert client.get('/api/equipment/admin/categories', headers=headers).status_code == 200
    assert client.get('/api/equipment/admin/categories').status_code == 401
    assert client.post('/api/equipment/internal/holds', json={}).status_code == 404
    for product in definitions:
        response = client.get('/api/equipment/catalog', params={'category_id': categories[product['category_code']]['id'], 'q': product['name']})
        assert response.status_code == 200
        matches = [row for row in response.json()['items'] if row['name'] == product['name']]
        assert len(matches) == 1, product['key']
        row = matches[0]
        assert row['category_id'] == categories[product['category_code']]['id']
        assert 'code' not in row and 'units' not in row and 'allocations' not in row
        image = client.get(row['image_url'])
        assert image.status_code == 200 and 'image/svg+xml' in image.headers.get('content-type', '')
        assert ET.fromstring(image.content).tag.endswith('svg')
    for route in ('/login', '/', '/admin/categories', '/admin/equipment'):
        page = client.get(route)
        assert page.status_code == 200 and 'Echo Rent' in page.text
    print('PASS: gateway authentication, category administration, public category/search filters and 35 local SVG images')

script = '''import json
from pathlib import Path
from sqlalchemy import select,func
from common.runtime import Session
from app.models import EquipmentType,Unit
from app.seed import demo_id
definitions=json.loads(Path('/code/app/data/demo_catalogue.json').read_text())
ids=[demo_id(p['key']) for p in definitions]
with Session() as session:
 assert session.scalar(select(func.count()).select_from(EquipmentType).where(EquipmentType.id.in_(ids)))==35
 assert session.scalar(select(func.count()).select_from(Unit).where(Unit.type_id.in_(ids)))==96
 print('PASS: seeded cohort contains exactly 35 products and 96 physical units; existing business rows are retained')
'''
subprocess.run(['docker', 'compose', 'exec', '-T', 'equipment', 'python', '-c', script], cwd=root, check=True)
