"""Verify same-origin authentication on the running gateway using local demo credentials."""
import json
import os
from pathlib import Path
import httpx

root = Path(__file__).resolve().parents[2]
credentials = json.loads((root / '.secrets/demo-account.json').read_text(encoding='utf-8'))
env = dict(line.split('=',1) for line in (root/'.env').read_text(encoding='utf-8').splitlines() if '=' in line and not line.startswith('#'))
with httpx.Client(base_url=os.environ.get('AUTH_GATEWAY_URL', 'http://localhost:'+env.get('APP_PORT','80')), timeout=20) as client:
    response = client.post('/api/auth/login', json=credentials)
    assert response.status_code == 200, f'Login status: {response.status_code}'
    assert 'no-store' in response.headers.get('cache-control', ''), 'Login response is cacheable'
    account = response.json()
    identity = client.get('/api/auth/me', headers={'Authorization': f'Bearer {account["access_token"]}'})
    assert identity.status_code == 200, f'Identity status: {identity.status_code}'
    assert 'no-store' in identity.headers.get('cache-control', ''), 'Identity response is cacheable'
    assert identity.json()['id'] == account['user']['id'], 'Identity mismatch'
    print('PASS: relative login and authenticated identity through gateway')
    response = client.post('/api/auth/register', json={})
    assert response.status_code == 422, f'Registration validation status: {response.status_code}'
    print('PASS: registration reaches backend validation without creating an account')
    response = client.post('/api/rental/auth/login', json=credentials)
    assert response.status_code == 200, f'Legacy login status: {response.status_code}'
    print('PASS: legacy auth route remains compatible')
    response = client.get('/login')
    assert response.status_code == 200 and '<div id="root">' in response.text, 'Frontend unavailable'
    print('PASS: frontend login page remains available')
    response = client.get('/api/equipment/catalog')
    assert response.status_code == 200, f'Catalogue status: {response.status_code}'
    assert 'no-store' in response.headers.get('cache-control', ''), 'Catalogue response is cacheable'
    print('PASS: login, identity and business API responses prohibit cache storage')
