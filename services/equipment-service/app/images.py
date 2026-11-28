"""Explicit admin uploads only. Existing images are never replaced or downloaded."""
import io
import os
import re
import shutil
import uuid
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from common.runtime import admin, db
from app.models import EquipmentType

router=APIRouter()
ROOT=Path(os.environ.get('PRODUCT_IMAGES_PATH','/data/products'))


def initialize_images():
    ROOT.mkdir(parents=True,exist_ok=True)
    for source in Path('/seed/products').glob('*'):
        if source.is_file():
            try:
                with (ROOT/source.name).open('xb') as target, source.open('rb') as original:
                    shutil.copyfileobj(original,target)
            except FileExistsError:
                pass


@router.get('/media/products/{filename}')
def image(filename:str):
    if not re.fullmatch(r'[A-Za-z0-9_-]+\.(?:png|jpg|webp|svg)',filename):raise HTTPException(404)
    path=ROOT/filename
    if not path.is_file():raise HTTPException(404)
    return FileResponse(path,media_type={'.webp':'image/webp','.jpg':'image/jpeg','.png':'image/png','.svg':'image/svg+xml'}[path.suffix],headers={'Cache-Control':'public, max-age=86400','X-Content-Type-Options':'nosniff'})


@router.post('/admin/types/{type_id}/image',dependencies=[Depends(admin)])
async def upload(type_id:str,file:UploadFile=File(...),session=Depends(db)):
    product=session.get(EquipmentType,type_id,with_for_update=True)
    if not product:raise HTTPException(404,'Không tìm thấy sản phẩm.')
    raw=await file.read(5*1024*1024+1)
    if len(raw)>5*1024*1024:raise HTTPException(413,'Ảnh tối đa 5 MB.')
    try:
        with Image.open(io.BytesIO(raw)) as photo:
            if photo.format not in ('JPEG','PNG','WEBP') or photo.width*photo.height>20_000_000:raise ValueError()
            photo.verify()
        with Image.open(io.BytesIO(raw)) as photo:
            output=io.BytesIO();photo.convert('RGB').save(output,format='WEBP',quality=90)
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,'Chọn ảnh JPEG, PNG hoặc WebP hợp lệ, tối đa 20 megapixel.')
    ROOT.mkdir(parents=True,exist_ok=True)
    filename=uuid.uuid4().hex+'.webp'
    path=ROOT/filename
    path.write_bytes(output.getvalue())
    try:
        product.image_url='/api/equipment/media/products/'+filename
        session.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {'image_url':product.image_url}
