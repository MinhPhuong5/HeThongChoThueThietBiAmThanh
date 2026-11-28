"""Retire only fixtures created by our initial Equipment verification sessions; never delete rows."""
import re
import sys
import uuid
from pathlib import Path
from datetime import timedelta
import httpx
import jwt
from sqlalchemy import select
sys.path.insert(0,'/code')
from common.runtime import Session,now,settings
from app.models import User
with Session() as session:
    user=session.scalar(select(User).where(User.name=='Integration Admin',User.role=='ADMIN'))
    if not user:
        print('No legacy fixture account found.');raise SystemExit(0)
    user_id=user.id
token=jwt.encode(dict(sub=user_id,role='ADMIN',iat=now(),exp=now()+timedelta(minutes=10),iss=settings.jwt_issuer,aud=settings.jwt_audience),Path(settings.jwt_private_key_path).read_text(),algorithm='RS256')
with httpx.Client(base_url=settings.equipment_url,headers={'Authorization':'Bearer '+token,'X-Service-Token':settings.internal_token},timeout=15) as client:
    types=[t for t in client.get('/admin/types').json() if re.fullmatch(r'T[0-9A-F]{7}',t['name']) and t['active']]
    type_ids={t['id'] for t in types}
    units=[u for u in client.get('/admin/units').json() if u['type_id'] in type_ids]
    unit_ids={u['id'] for u in units}
    custody={u['custody_order'] for u in units if u['custody_order']}
    for order in custody:
        client.post('/internal/orders/'+order+'/return',json=dict(operation_id=uuid.uuid4().hex,actor=user_id,items=[dict(unit_id=u['id'],condition='NORMAL',note='End initial fixture verification') for u in units if u['custody_order']==order])).raise_for_status()
    groups={r['group_id'] for r in client.get('/admin/schedule').json() if r['unit_id'] in unit_ids}
    for group in groups:
        client.post('/internal/groups/'+group+'/release',json={'operation_id':uuid.uuid4().hex}).raise_for_status()
    for u in units:
        client.put('/admin/units/'+u['id'],json={'condition':'NORMAL','active':False,'note':'Retire initial automated test fixture'}).raise_for_status()
    for t in types:
        body={k:t[k] for k in ('name','category_id','brand','specifications','description','image_url','daily_rate','damaged_rate','lost_rate')};body['active']=False
        client.put('/admin/types/'+t['id'],json=body).raise_for_status()
print(f'Retired {len(types)} initial fixture types through APIs; all historical rows retained.')
