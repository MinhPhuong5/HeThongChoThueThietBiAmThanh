from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import uuid
import httpx
import pytest
from common.runtime import settings


def interval():
    start = datetime.now(timezone.utc) + timedelta(days=3)
    return start, start + timedelta(days=1)


def hold_payload(items, start=None, end=None, order_id=None):
    if start is None:
        start, end = interval()
    return dict(operation_id=uuid.uuid4().hex, order_id=order_id or uuid.uuid4().hex, start_at=start.isoformat(), end_at=end.isoformat(), items=[dict(type_id=t, quantity=q) for t, q in items])


def test_allocation_sorted_by_normalized_code(stock, equipment, internal_headers):
    t, units = stock(3)
    response = equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 2)]))
    assert response.status_code == 200, response.text
    assert [a['code'] for a in response.json()['allocations']] == [u['code'] for u in units[:2]]


def test_last_unit_race(stock, internal_headers):
    t, _ = stock(1)
    start, end = interval()
    def request(_):
        return httpx.post(settings.equipment_url + '/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)], start, end)).status_code
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(request, range(2)))
    assert sorted(results) == [200, 409]


def test_multiple_types_atomic_rollback(stock, equipment, internal_headers):
    t, _ = stock(1)
    missing, _ = stock(0)
    start, end = interval()
    rejected = equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1), (missing, 1)], start, end))
    assert rejected.status_code == 409
    accepted = equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)], start, end))
    assert accepted.status_code == 200


def test_operation_replay_and_payload_conflict(stock, equipment, internal_headers):
    t, _ = stock(2)
    body = hold_payload([(t, 1)])
    a = equipment.post('/internal/holds', headers=internal_headers, json=body)
    b = equipment.post('/internal/holds', headers=internal_headers, json=body)
    assert a.json() == b.json()
    body['items'][0]['quantity'] = 2
    assert equipment.post('/internal/holds', headers=internal_headers, json=body).status_code == 409


def test_half_open_adjacent_periods(stock, equipment, internal_headers):
    t, _ = stock(1)
    start, end = interval()
    assert equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)], start, end)).status_code == 200
    assert equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)], end, end + timedelta(days=1))).status_code == 200


def test_customer_catalog_contains_no_physical_identity(equipment, stock):
    t, units = stock(1)
    response = equipment.get('/catalog/' + t)
    assert response.status_code == 200
    assert set(response.json()) == {'id', 'name', 'category_id', 'brand', 'specifications', 'description', 'image_url', 'daily_rate', 'active'}
    assert units[0]['id'] not in response.text and units[0]['code'] not in response.text


def test_extension_conflict_preserves_old_schedule(stock, equipment, internal_headers):
    t, _ = stock(1)
    start, end = interval()
    body = hold_payload([(t, 1)], start, end)
    held = equipment.post('/internal/holds', headers=internal_headers, json=body).json()
    assert equipment.post('/internal/groups/' + held['group_id'] + '/confirm', headers=internal_headers, json={'operation_id': uuid.uuid4().hex}).status_code == 200
    assert equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)], end, end + timedelta(days=1))).status_code == 200
    result = equipment.post('/internal/orders/' + body['order_id'] + '/extend', headers=internal_headers, json={'operation_id': uuid.uuid4().hex, 'end_at': (end + timedelta(hours=2)).isoformat()})
    assert result.status_code == 409


def test_maintenance_rejects_future_reservation(stock, equipment, headers, internal_headers):
    t, units = stock(1)
    assert equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)])).status_code == 200
    result = equipment.put('/admin/units/' + units[0]['id'], headers=headers, json={'condition': 'MAINTENANCE', 'active': False, 'note': 'test scheduled maintenance'})
    assert result.status_code == 409


def test_replacement_same_type_and_custody_guard(stock, equipment, headers, internal_headers):
    t, units = stock(3)
    other, others = stock(1)
    start, end = interval()
    body = hold_payload([(t, 1)], start, end)
    group = equipment.post('/internal/holds', headers=internal_headers, json=body).json()['group_id']
    equipment.post('/internal/groups/' + group + '/confirm', headers=internal_headers, json={'operation_id': uuid.uuid4().hex}).raise_for_status()
    path = '/internal/orders/' + body['order_id']
    replacement = dict(operation_id=uuid.uuid4().hex, old_unit_id=units[0]['id'], new_unit_id=others[0]['id'], actor='integration', note='replace physical unit')
    assert equipment.post(path + '/replace', headers=internal_headers, json=replacement).status_code == 409
    replacement.update(operation_id=uuid.uuid4().hex, new_unit_id=units[1]['id'])
    assert equipment.post(path + '/replace', headers=internal_headers, json=replacement).status_code == 200
    assert equipment.post(path + '/handover', headers=internal_headers, json=dict(operation_id=uuid.uuid4().hex, actor='integration', unit_codes=[units[1]['code']])).status_code == 200
    # Even a non-overlapping future booking cannot physically hand over a unit in custody.
    next_body = hold_payload([(t, 2)], end, end + timedelta(days=1))
    next_group = equipment.post('/internal/holds', headers=internal_headers, json=next_body).json()['group_id']
    equipment.post('/internal/groups/' + next_group + '/confirm', headers=internal_headers, json={'operation_id': uuid.uuid4().hex}).raise_for_status()
    r = equipment.post('/internal/orders/' + next_body['order_id'] + '/handover', headers=internal_headers, json=dict(operation_id=uuid.uuid4().hex, actor='integration', unit_codes=[units[0]['code'], units[1]['code']]))
    assert r.status_code == 409


def test_handover_adjustment_conflict(stock, equipment, internal_headers):
    t, units = stock(1)
    start, end = interval()
    body = hold_payload([(t, 1)], start, end)
    group = equipment.post('/internal/holds', headers=internal_headers, json=body).json()['group_id']
    equipment.post('/internal/groups/' + group + '/confirm', headers=internal_headers, json={'operation_id': uuid.uuid4().hex}).raise_for_status()
    equipment.post('/internal/holds', headers=internal_headers, json=hold_payload([(t, 1)], end, end + timedelta(days=1))).raise_for_status()
    result = equipment.post('/internal/orders/' + body['order_id'] + '/handover', headers=internal_headers, json=dict(operation_id=uuid.uuid4().hex, actor='integration', unit_codes=[units[0]['code']], end_at=(end + timedelta(hours=2)).isoformat()))
    assert result.status_code == 409


def test_lost_unit_blocks_future_handover_until_replacement(stock, equipment, internal_headers):
    t, units = stock(2)
    start, end = interval()
    first = hold_payload([(t, 1)], start, end)
    second = hold_payload([(t, 1)], end, end + timedelta(days=1))
    for body in (first, second):
        group = equipment.post('/internal/holds', headers=internal_headers, json=body).json()['group_id']
        equipment.post('/internal/groups/'+group+'/confirm', headers=internal_headers, json={'operation_id':uuid.uuid4().hex}).raise_for_status()
    path='/internal/orders/'+first['order_id']
    equipment.post(path+'/handover',headers=internal_headers,json=dict(operation_id=uuid.uuid4().hex,actor='test',unit_codes=[units[0]['code']])).raise_for_status()
    equipment.post(path+'/return',headers=internal_headers,json=dict(operation_id=uuid.uuid4().hex,actor='test',items=[dict(unit_id=units[0]['id'],condition='LOST',note='Evidence validated by Rental')])).raise_for_status()
    next_path='/internal/orders/'+second['order_id']
    assert equipment.post(next_path+'/handover',headers=internal_headers,json=dict(operation_id=uuid.uuid4().hex,actor='test',unit_codes=[units[0]['code']])).status_code==409
    equipment.post(next_path+'/replace',headers=internal_headers,json=dict(operation_id=uuid.uuid4().hex,actor='test',old_unit_id=units[0]['id'],new_unit_id=units[1]['id'],note='Replace lost scheduled unit')).raise_for_status()
    assert equipment.post(next_path+'/handover',headers=internal_headers,json=dict(operation_id=uuid.uuid4().hex,actor='test',unit_codes=[units[1]['code']])).status_code==200


def test_handover_adjusts_due_date_when_no_conflict(stock,equipment,internal_headers):
    t,units=stock(1)
    start,end=interval()
    body=hold_payload([(t,1)],start,end)
    group=equipment.post('/internal/holds',headers=internal_headers,json=body).json()['group_id']
    equipment.post('/internal/groups/'+group+'/confirm',headers=internal_headers,json={'operation_id':uuid.uuid4().hex}).raise_for_status()
    response=equipment.post('/internal/orders/'+body['order_id']+'/handover',headers=internal_headers,json=dict(operation_id=uuid.uuid4().hex,actor='test',unit_codes=[units[0]['code']],end_at=(end+timedelta(hours=2)).isoformat()))
    assert response.status_code==200
