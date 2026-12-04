"""Exercise production deploy/rollback locally with fresh DBs and independent test secrets."""
import json,secrets,subprocess,sys,uuid
from pathlib import Path
import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from backup.snapshots import ROOT,private
key=uuid.uuid4().hex[:10];project='echo-release-test-'+key
versions=['test-'+key+'-v1','test-'+key+'-v2']
directory=ROOT/'.secrets'/project;directory.mkdir(parents=True);private(directory)
rsa_key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
(directory/'private.pem').write_bytes(rsa_key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));private(directory/'private.pem')
(directory/'public.pem').write_bytes(rsa_key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
env=directory/'production.env'
values={name:secrets.token_hex(32) for name in ('RENTAL_DB_PASSWORD','EQUIPMENT_DB_PASSWORD','REVENUE_DB_PASSWORD','INTERNAL_TOKEN')}
values.update(APP_VERSION=versions[0],DOMAIN_NAME='localhost',SECRETS_DIR=directory.as_posix(),TLS_DIR=(ROOT/'.secrets/tls-test').as_posix(),PRODUCT_IMAGES_DIR=(ROOT/'.test-artifacts'/project/'products').as_posix())
env.write_text(''.join(name+'='+value+'\n' for name,value in values.items()));private(env)
artifacts=ROOT/'.test-artifacts';artifacts.mkdir(exist_ok=True)
override=artifacts/(project+'.yml');override.write_text('''services:
  nginx:
    ports: !override ["127.0.0.1:18092:80", "127.0.0.1:18443:443"]
networks:
  backend:
    ipam:
      config:
        - subnet: 10.232.34.0/24
'''.replace('10.232.34.0/24','10.232.'+str(int(key[:2],16)%250+1)+'.0/24'))
matrix=artifacts/(project+'-compat.json')
contract={v:{'rental':['0005'],'equipment':['0008'],'revenue':['rev0001']} for v in versions}
matrix.write_text(json.dumps(contract))
compose=['docker','compose','-p',project,'--env-file',str(env),'-f','docker-compose.yml','-f','docker-compose.production.yml','-f',str(override)]
def release(action,version,expected=0):
    result=subprocess.run([sys.executable,'infrastructure/scripts/release.py',action,'--version',version,'--project',project,'--env-file',str(env),'--compat-file',str(matrix),'--compose',str(override)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if (result.returncode==0)!=(expected==0):raise RuntimeError('Unexpected release result: '+result.stderr[-300:])
    return result
def scalar(statement):return subprocess.check_output([*compose,'exec','-T','rental-db','psql','-U','rental','-d','rental_db','-At','-c',statement],cwd=ROOT,text=True).strip()
try:
    if not (ROOT/'.secrets/tls-test/fullchain.pem').exists():raise ValueError('Run check_production.py first to prepare an isolated local TLS certificate.')
    release('deploy',versions[0])
    account={'email':'release-'+key+'@example.test','name':'Release proof','password':secrets.token_hex(16)}
    with httpx.Client(base_url='https://127.0.0.1:18443',verify=str(ROOT/'.secrets/tls-test/fullchain.pem'),trust_env=False) as client:
        registered=client.post('/api/auth/register',json=account);assert registered.status_code==201
        user_id=registered.json()['id']
    before=scalar("SELECT md5(string_agg(id||email||password_hash||role,',' ORDER BY id)) FROM users")
    release('deploy',versions[1]);assert scalar('SELECT count(*) FROM users')=='1'
    contract[versions[0]]['revenue']=['0001'];matrix.write_text(json.dumps(contract))
    rejected=release('rollback',versions[0],expected=1)
    assert 'Schema is incompatible' in rejected.stderr
    assert set(subprocess.check_output([*compose,'ps','--services','--status','running'],cwd=ROOT,text=True).splitlines())>={'rental','equipment','revenue','nginx'}
    contract[versions[0]]['revenue']=['rev0001'];matrix.write_text(json.dumps(contract))
    contract[versions[0]]['equipment']=['9999'];matrix.write_text(json.dumps(contract))
    rejected=release('rollback',versions[0],expected=1)
    assert 'incompatible' in rejected.stderr and 'downgrade' in rejected.stderr
    assert scalar('SELECT version_num FROM alembic_version')=='0005'
    contract[versions[0]]['equipment']=['0008'];matrix.write_text(json.dumps(contract))
    release('rollback',versions[0])
    assert scalar("SELECT md5(string_agg(id||email||password_hash||role,',' ORDER BY id)) FROM users")==before
    with httpx.Client(base_url='https://127.0.0.1:18443',verify=str(ROOT/'.secrets/tls-test/fullchain.pem'),trust_env=False) as client:
        response=client.post('/api/auth/login',json={k:account[k] for k in ('email','password')});assert response.status_code==200
        assert response.json()['user']['id']==user_id
        assert client.get('/api/rental/internal/metrics').status_code==404
    print('PASS: fresh production Compose deploy v1 -> v2 -> compatible rollback v1; incompatible schema refused; account/hash/IDs preserved; verified local TLS and private internal routes. No live database or public server used.',flush=True)
finally:
    subprocess.run([*compose,'stop'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
