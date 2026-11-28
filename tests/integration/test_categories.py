from page_helpers import all_rows
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import httpx
import pytest
from common.runtime import settings


@pytest.fixture
def category(equipment, headers):
    data = dict(code='CAT_' + uuid.uuid4().hex.upper(), name='Danh mục ' + uuid.uuid4().hex[:8], description='Integration category')
    response = equipment.post('/admin/categories', headers=headers, json=data)
    assert response.status_code == 201, response.text
    return response.json()


def product(equipment, headers, category_id, name=None):
    data = dict(name=name or 'Product-' + uuid.uuid4().hex, category_id=category_id,
                brand='Test brand', specifications={'Channels': '2'}, description='Test product',
                daily_rate=120000, damaged_rate=200000, lost_rate=800000)
    return equipment.post('/admin/types', headers=headers, json=data)


def test_create_edit_duplicate_and_search_category(category, equipment, headers):
    duplicate = {key: category[key] for key in ('code', 'name', 'description', 'status')}
    assert equipment.post('/admin/categories', headers=headers, json=duplicate).status_code == 409
    duplicate['name'] = 'Renamed category ' + uuid.uuid4().hex
    edited = equipment.put('/admin/categories/' + category['id'], headers=headers, json=duplicate)
    assert edited.status_code == 200
    assert edited.json()['updated_at'] >= category['updated_at']
    rows = equipment.get('/admin/categories', headers=headers, params={'q': duplicate['code']}).json()
    assert [r['id'] for r in rows] == [category['id']]
    assert rows[0]['name'] == duplicate['name']
    assert equipment.delete('/admin/categories/' + category['id'], headers=headers).status_code == 405


def test_category_duplicate_race_is_database_enforced(category, headers):
    data = dict(code='RACE_' + uuid.uuid4().hex.upper(), name='Concurrent category')
    def create(_):
        return httpx.post(settings.equipment_url + '/admin/categories', headers=headers, json=data).status_code
    with ThreadPoolExecutor(2) as executor:
        assert sorted(executor.map(create, range(2))) == [201, 409]


def test_product_category_fk_and_metadata(category, equipment, headers):
    created = product(equipment, headers, category['id'])
    assert created.status_code == 201, created.text
    row = equipment.get('/catalog/' + created.json()['id']).json()
    assert row['category_id'] == category['id']
    assert row['brand'] == 'Test brand' and row['specifications'] == {'Channels': '2'}
    assert product(equipment, headers, str(uuid.uuid4())).status_code == 422
    assert product(equipment, headers, '').status_code == 422
    counts = equipment.get('/admin/categories', headers=headers, params={'q': category['code']}).json()
    assert counts[0]['product_count'] == 1


def test_filter_search_and_combination(category, equipment, headers):
    key = uuid.uuid4().hex
    a = product(equipment, headers, category['id'], 'Find-' + key).json()
    product(equipment, headers, category['id'], 'Other-' + key)
    other = equipment.post('/admin/categories', headers=headers, json={'code': 'OTHER_' + uuid.uuid4().hex.upper(), 'name': 'Another'}).json()
    product(equipment, headers, other['id'], 'Find-Other-' + key)
    filtered = all_rows(equipment, '/catalog', params={'category_id': category['id']})
    assert len(filtered) == 2 and all(t['category_id'] == category['id'] for t in filtered)
    assert len(all_rows(equipment, '/catalog', params={'q': key})) == 3
    combined = all_rows(equipment, '/catalog', params={'category_id': category['id'], 'q': 'find-' + key})
    assert [t['id'] for t in combined] == [a['id']]
    assert all_rows(equipment, '/catalog', params={'q': '%_' + key}) == []
    admin = all_rows(equipment, '/admin/types', headers=headers, params={'category_id': category['id'], 'q': 'find-' + key})
    assert [t['id'] for t in admin] == [a['id']]


def test_disable_blocks_new_holds_but_preserves_existing_group(category, equipment, headers, internal_headers):
    t = product(equipment, headers, category['id']).json()
    code = 'CT' + uuid.uuid4().hex[:6].upper() + '-0001'
    assert equipment.post('/admin/units', headers=headers, json={'type_id': t['id'], 'code': code}).status_code == 201
    start = datetime.now(timezone.utc) + timedelta(days=4)
    payload = dict(operation_id=uuid.uuid4().hex, order_id=uuid.uuid4().hex, start_at=start.isoformat(),
                   end_at=(start + timedelta(days=1)).isoformat(), items=[{'type_id': t['id'], 'quantity': 1}])
    held = equipment.post('/internal/holds', headers=internal_headers, json=payload)
    assert held.status_code == 200
    group_id = held.json()['group_id']
    disabled = equipment.patch('/admin/categories/' + category['id'] + '/status', headers=headers, json={'status': 'INACTIVE'})
    assert disabled.status_code == 200
    assert not any(c['id'] == category['id'] for c in equipment.get('/categories').json())
    assert all_rows(equipment, '/catalog', params={'category_id': category['id']}) == []
    assert equipment.get('/catalog/' + t['id']).status_code == 404
    assert equipment.get('/availability', params={'type_id': t['id'], 'start_at': payload['start_at'], 'end_at': payload['end_at']}).status_code == 404
    new = {**payload, 'operation_id': uuid.uuid4().hex, 'order_id': uuid.uuid4().hex}
    assert equipment.post('/internal/holds', headers=internal_headers, json=new).status_code == 409
    assert equipment.post('/internal/holds', headers=internal_headers, json=payload).json() == held.json()
    assert equipment.post('/internal/groups/' + group_id + '/confirm', headers=internal_headers, json={'operation_id': uuid.uuid4().hex}).status_code == 200
    existing = equipment.get('/internal/groups/' + group_id, headers=internal_headers).json()
    assert existing['items'] == held.json()['items'] and existing['status'] == 'CONFIRMED'
    assert equipment.patch('/admin/categories/' + category['id'] + '/status', headers=headers, json={'status': 'ACTIVE'}).status_code == 200
    assert equipment.get('/catalog/' + t['id']).status_code == 200


def test_customer_permissions_and_no_unit_identity(category, equipment, rental, headers):
    credentials = dict(email=uuid.uuid4().hex + '@category.test', password=uuid.uuid4().hex, name='Category customer')
    assert rental.post('/auth/register', json=credentials).status_code == 201
    customer = {'Authorization': 'Bearer ' + rental.post('/auth/login', json={key: credentials[key] for key in ('email', 'password')}).json()['access_token']}
    for method, path, data in [('GET', '/admin/categories', None), ('POST', '/admin/categories', {'code': 'DENIED', 'name': 'Denied'}),
                               ('PUT', '/admin/categories/' + category['id'], {}), ('PATCH', '/admin/categories/' + category['id'] + '/status', {'status': 'INACTIVE'})]:
        assert equipment.request(method, path, headers=customer, json=data).status_code == 403
        assert equipment.request(method, path, json=data).status_code == 401
    t = product(equipment, headers, category['id']).json()
    code = 'NP' + uuid.uuid4().hex[:6].upper() + '-00000001'
    unit = equipment.post('/admin/units', headers=headers, json={'type_id': t['id'], 'code': code}).json()
    start = datetime.now(timezone.utc) + timedelta(days=2)
    for response in [equipment.get('/categories', headers=customer), equipment.get('/catalog', headers=customer, params={'category_id': category['id']}),
                     equipment.get('/catalog/' + t['id'], headers=customer), equipment.get('/availability', headers=customer, params={'type_id': t['id'], 'start_at': start.isoformat(), 'end_at': (start + timedelta(days=1)).isoformat()})]:
        assert response.status_code == 200
        assert unit['id'] not in response.text and code not in response.text
