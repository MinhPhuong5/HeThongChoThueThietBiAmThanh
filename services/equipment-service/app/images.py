"""Explicit admin uploads only. Existing images are never replaced or downloaded."""
import hashlib
import io
import os
import re
import shutil
import uuid
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from common.runtime import Session, admin, db, fingerprint
from starlette.concurrency import run_in_threadpool
from common.pagination import paginate
from sqlalchemy import select, text
from app.models import EquipmentType, Operation, ProductImage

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


@router.get('/admin/types/{type_id}/images',dependencies=[Depends(admin)])
def images(type_id:str,page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),session=Depends(db)):
    if not session.get(EquipmentType,type_id):raise HTTPException(404,'Không tìm thấy sản phẩm.')
    return paginate(session,select(ProductImage).where(ProductImage.type_id==type_id).order_by(ProductImage.created_at,ProductImage.id),page,page_size,lambda r:dict(id=r[0].id,image_url=r[0].image_url,created_at=r[0].created_at))


@router.get('/admin/image-operations/{operation_id}',dependencies=[Depends(admin)])
def image_operation(operation_id:str,session=Depends(db)):
    operation=session.get(Operation,'image:'+operation_id)
    if not operation:raise HTTPException(404,'Chưa tìm thấy ảnh đã tải.')
    return operation.result


@router.post('/admin/types/{type_id}/image')
async def upload(type_id:str,file:UploadFile=File(...),operation_id:str|None=Form(None,min_length=8,max_length=100),set_primary:bool=Form(True),actor=Depends(admin)):
    raw=await file.read(5*1024*1024+1)
    if len(raw)>5*1024*1024:raise HTTPException(413,'Ảnh tối đa 5 MB.')
    return await run_in_threadpool(store_image,type_id,raw,operation_id,set_primary,actor)


def store_image(type_id,raw,operation_id,set_primary,actor):
    # Release transaction locks before returning to the ASGI event loop.
    with Session() as session:
        return store_image_transaction(type_id,raw,operation_id,set_primary,actor,session)


def store_image_transaction(type_id,raw,operation_id,set_primary,actor,session):
    digest=hashlib.sha256(raw).hexdigest()
    operation_id=operation_id or str(uuid.uuid4())
    key='image:'+operation_id
    signature=fingerprint(dict(type_id=type_id,content_hash=digest,set_primary=set_primary))
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:id,0))'),{'id':key})
    previous=session.get(Operation,key)
    if previous:
        if previous.fingerprint!=signature:raise HTTPException(409,'Mã upload đã dùng với ảnh hoặc sản phẩm khác.')
        return previous.result
    product=session.get(EquipmentType,type_id,with_for_update=True)
    if not product:raise HTTPException(404,'Không tìm thấy sản phẩm.')
    try:
        with Image.open(io.BytesIO(raw)) as photo:
            if photo.format not in ('JPEG','PNG','WEBP') or photo.width*photo.height>20_000_000:raise ValueError()
            photo.verify()
        with Image.open(io.BytesIO(raw)) as photo:
            output=io.BytesIO();photo.convert('RGB').save(output,format='WEBP',quality=90)
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,'Chọn ảnh JPEG, PNG hoặc WebP hợp lệ, tối đa 20 megapixel.')
    duplicate=session.scalar(select(ProductImage).where(ProductImage.type_id==type_id,ProductImage.content_hash==digest))
    if duplicate:
        if set_primary or not product.image_url:product.image_url=duplicate.image_url
        result=dict(id=duplicate.id,type_id=type_id,image_url=duplicate.image_url,primary_image_url=product.image_url)
        session.add(Operation(id=key,fingerprint=signature,result=result));session.commit()
        return result
    ROOT.mkdir(parents=True,exist_ok=True)
    filename=hashlib.sha256((type_id+':'+operation_id+':'+digest).encode()).hexdigest()+'.webp'
    path=ROOT/filename
    try:
        try:
            with path.open('xb') as target:target.write(output.getvalue())
        except FileExistsError:
            if path.read_bytes()!=output.getvalue():raise HTTPException(409,'File upload chưa nhất quán; cần kiểm tra lại.')
        url='/api/equipment/media/products/'+filename
        if set_primary or not product.image_url:product.image_url=url
        row=ProductImage(type_id=type_id,operation_id=operation_id,image_url=url,content_hash=digest,actor=actor['sub'])
        session.add(row);session.flush()
        result=dict(id=row.id,type_id=type_id,image_url=url,primary_image_url=product.image_url)
        session.add(Operation(id=key,fingerprint=signature,result=result));session.commit()
    except Exception:
        session.rollback()
        # COMMIT may have succeeded before its acknowledgement was lost. Keep
        # the immutable file; retry resolves the ledger or reuses these bytes.
        raise
    return result
