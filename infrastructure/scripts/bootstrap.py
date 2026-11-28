"""Create local development secrets only when absent. Never overwrite configuration."""
import secrets
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

root = Path(__file__).resolve().parents[2]
keys = root / '.secrets'
keys.mkdir(exist_ok=True)
private = keys / 'private.pem'
public = keys / 'public.pem'
if not private.exists():
    if public.exists():
        raise SystemExit('Public key exists without private key; refusing to replace keys.')
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
environment = root / '.env'
if not environment.exists():
    content = (root / '.env.example').read_text(encoding='utf-8')
    for name in ('RENTAL_DB_PASSWORD', 'EQUIPMENT_DB_PASSWORD', 'PAYMENT_DB_PASSWORD', 'INTERNAL_TOKEN'):
        content = content.replace(f'{name}=CHANGE_ME', f'{name}={secrets.token_hex(32)}')
    environment.write_text(content, encoding='utf-8')
print('Local .env and RSA keys ready; no secrets printed.')
