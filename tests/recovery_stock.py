import sys
import uuid
from pathlib import Path
from datetime import timedelta
import httpx
import jwt
sys.path.insert(0,'/code')
from common.runtime import Session,now,settings
from app.auth import hasher
from app.models import User
assert settings.vnpay_tmn_code=='TESTONLY'
with Session.begin() as session:
    u=User(email=uuid.uuid4().hex+'@recovery.test',name='Recovery setup',password_hash=hasher.hash(uuid.uuid4().hex),role='ADMIN')
    session.add(u);session.flush();user_id=u.id
token=jwt.encode(dict(sub=user_id,role='ADMIN',iat=now(),exp=now()+timedelta(hours=1),iss=settings.jwt_issuer,aud=settings.jwt_audience),Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
headers={'Authorization':'Bearer '+token}
prefix='R'+uuid.uuid4().hex[:7]
t=httpx.post(settings.equipment_url+'/admin/types',headers=headers,json=dict(name=prefix,category_id=httpx.get(settings.equipment_url+'/categories').json()[0]['id'],daily_rate=100000,damaged_rate=200000,lost_rate=1000000));t.raise_for_status()
type_id=t.json()['id']
u=httpx.post(settings.equipment_url+'/admin/units',headers=headers,json=dict(type_id=type_id,code=prefix+'-0001'));u.raise_for_status()
print(type_id)
