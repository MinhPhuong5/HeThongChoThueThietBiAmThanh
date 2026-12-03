"""Owned-DB fault injection: commit may succeed before its acknowledgement is lost."""
import hashlib,io,sys,uuid
import pytest
from PIL import Image
from sqlalchemy import select,func
sys.path.insert(0,'/code')
from common.runtime import Session
from app.models import EquipmentType,EquipmentCategory,ProductImage
from app.images import ROOT,store_image

@pytest.mark.parametrize('committed',[False,True])
def test_product_upload_commit_uncertainty_preserves_retryable_file(monkeypatch,committed):
    with Session.begin() as db:
        category=db.scalar(select(EquipmentCategory.id).where(EquipmentCategory.status=='ACTIVE'))
        product=EquipmentType(category_id=category,name='Commit fault '+uuid.uuid4().hex,daily_rate=100000,damaged_rate=200000,lost_rate=300000)
        db.add(product);db.flush();key=product.id
    image=Image.new('RGB',(13,13),'purple');raw=io.BytesIO();image.save(raw,format='PNG');normalized=io.BytesIO();image.save(normalized,format='WEBP',quality=90)
    operation=uuid.uuid4().hex;actor={'sub':str(uuid.uuid4()),'role':'ADMIN'};original=Session.class_.commit
    def lost_ack(db):
        if committed:original(db)
        raise ConnectionError('Injected lost database acknowledgement')
    with monkeypatch.context() as scoped:
        scoped.setattr(Session.class_,'commit',lost_ack)
        with pytest.raises(ConnectionError):store_image(key,raw.getvalue(),operation,True,actor)
    survived=True
    with Session() as db:
        record=db.scalar(select(ProductImage).where(ProductImage.operation_id==operation))
        assert bool(record)==committed
        if record:
            path=ROOT/record.image_url.rsplit('/',1)[-1];survived=path.is_file()
            # Repair only this synthetic fixture if the baseline implementation
            # deleted its committed file; still report the assertion as FAILED.
            if not survived:
                with path.open('xb') as out:out.write(normalized.getvalue())
    assert survived,'A committed image was deleted after an uncertain COMMIT'
    result=store_image(key,raw.getvalue(),operation,True,actor)
    assert (ROOT/result['image_url'].rsplit('/',1)[-1]).is_file()
    with Session() as db:assert db.scalar(select(func.count()).select_from(ProductImage).where(ProductImage.operation_id==operation))==1
