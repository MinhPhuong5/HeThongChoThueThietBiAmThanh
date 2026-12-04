import uuid
from common.runtime import settings

def test_admin_technical_health_and_metrics_not_public(rental,equipment,headers,internal_headers):
    response=rental.get('/admin/system',headers=headers)
    assert response.status_code==200,response.text
    data=response.json();assert set(data['services'])=={'rental','equipment','revenue'}
    assert all(v['status']=='ok' and v['database_connections']>0 for v in data['services'].values())
    assert all('query_timing' in v and v['query_timing']['samples']>=0 for v in data['services'].values())
    assert data['gateway'] is True and data['thresholds']['disk_warning_percent']==80
    assert rental.get('/admin/system').status_code==401
    assert equipment.get('/internal/metrics').status_code==401
    assert equipment.get('/internal/metrics',headers=headers).status_code==401
    assert equipment.get('/internal/metrics',headers=internal_headers).json()['status']=='ok'
    raw=response.text.lower()
    assert not any(word in raw for word in ('password','private_key','database_url','hash_secret','bearer '))

def test_request_id_validation_and_correlation_header(equipment):
    rid=uuid.uuid4().hex
    response=equipment.get('/catalog',headers={'X-Request-ID':rid})
    assert response.status_code==200 and response.headers['x-request-id']==rid
    response=equipment.get('/catalog',headers={'X-Request-ID':'not safe value <script>'})
    assert response.status_code==200 and response.headers['x-request-id']!='not safe value <script>'
