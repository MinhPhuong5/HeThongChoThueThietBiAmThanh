import sys
sys.path.insert(0,'/code')
import io
import uuid
import httpx
from PIL import Image
from sqlalchemy import select
from common.runtime import Session,settings
from app.models import EquipmentType,EquipmentCategory,Unit,History

def test_equipment_pagination_over_200_and_stable_ties():
    assert settings.vnpay_tmn_code=='TESTONLY'
    key=uuid.uuid4().hex[:10]
    with Session.begin() as db:
        category=db.scalar(select(EquipmentCategory).where(EquipmentCategory.status=='ACTIVE'))
        for i in range(215):
            db.add(EquipmentType(name=f'Page {key} {i:03}',category_id=category.id,daily_rate=100000,damaged_rate=0,lost_rate=0,active=True))
    rows=[]
    with httpx.Client(base_url=settings.equipment_url) as client:
        for page in range(1,12):
            response=client.get('/catalog',params={'search':key,'page':page,'sort_by':'daily_rate'})
            assert response.status_code==200,response.text
            data=response.json();assert data['total']==215 and data['total_pages']==11
            rows+=data['items']
        assert len(rows)==215 and len({r['id'] for r in rows})==215
        assert [r['id'] for r in rows]==sorted(r['id'] for r in rows)
        assert client.get('/catalog',params={'page_size':101}).status_code==422
        assert client.get('/catalog',params={'sort_by':'__invalid__'}).status_code==422
        assert client.get('/catalog',params={'search':'%_'+key}).json()['total']==0
