"""Local configuration/TLS smoke test. No production database or public domain."""
import datetime,ipaddress,json,os,secrets,subprocess,time
from pathlib import Path
import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
ROOT=Path(__file__).resolve().parents[2]
env={**os.environ,'APP_VERSION':'2026.12.02-rc1','DOMAIN_NAME':'localhost','SECRETS_DIR':str(ROOT/'.secrets'),'TLS_DIR':str(ROOT/'.secrets/tls-test'),'PRODUCT_IMAGES_DIR':str(ROOT/'.test-artifacts/prod-products')}
command=['docker','compose','--env-file','.env','-f','docker-compose.yml','-f','docker-compose.production.yml','config','--format','json']
config=json.loads(subprocess.check_output(command,cwd=ROOT,env=env))
assert all(not s.get('ports') for name,s in config['services'].items() if name!='nginx')
assert any(v['target']=='/data/legacy-refund-evidence' and v['type']=='volume' for v in config['services']['revenue']['volumes'])
assert not any('refund-evidence' in v.get('source','') or 'refund-evidence' in v['target'] for name in ('frontend','nginx') for v in config['services'][name].get('volumes',[]))
assert {p['target'] for p in config['services']['nginx']['ports']}=={80,443}
for name in ('rental','equipment','revenue','frontend'):assert config['services'][name]['image'].endswith(':2026.12.02-rc1')
for name in ('rental','equipment','revenue'):assert 'migrate' not in ' '.join(config['services'][name]['command'])
tls=ROOT/'.secrets/tls-test';tls.mkdir(parents=True,exist_ok=True)
key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')]);now=datetime.datetime.now(datetime.timezone.utc)
cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1)).not_valid_after(now+datetime.timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False).sign(key,hashes.SHA256())
(tls/'privkey.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));(tls/'privkey.pem').chmod(0o600)
(tls/'fullchain.pem').write_bytes(cert.public_bytes(serialization.Encoding.PEM))
container='echo-tls-check-'+secrets.token_hex(4)
try:
    subprocess.run(['docker','run','-d','--name',container,'-e','DOMAIN_NAME=localhost','-p','127.0.0.1:18443:443','-p','127.0.0.1:18092:80','-v',str(ROOT/'infrastructure/nginx/production.conf.template')+':/etc/nginx/templates/default.conf.template:ro','-v',str(tls)+':/certs:ro','nginx:1.28-alpine'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    ready=False
    with httpx.Client(verify=str(tls/'fullchain.pem'),trust_env=False) as client:
        for _ in range(30):
            try:
                response=client.get('https://127.0.0.1:18443/api/rental/internal/metrics')
                if response.status_code==404:ready=True;break
            except httpx.HTTPError:time.sleep(.2)
        assert ready,'TLS handshake or internal-route protection failed'
        assert client.get('http://127.0.0.1:18092/').status_code==308
    print('PASS: production Compose, version tags, explicit migrations, private DB ports, local verified TLS, HTTP redirect and protected internal routes. No real server/domain tested.')
finally:subprocess.run(['docker','rm','-f',container],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
