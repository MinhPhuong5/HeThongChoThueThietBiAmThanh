from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from common.runtime import admin, db, now
from app.models import EquipmentCategory, EquipmentType

router = APIRouter(tags=['Categories'])


class CategoryInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    code: str = Field(min_length=2, max_length=50, pattern=r'^[A-Z][A-Z0-9_]+$')
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default='', max_length=5000)
    status: Literal['ACTIVE', 'INACTIVE'] = 'ACTIVE'


class StatusInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['ACTIVE', 'INACTIVE']


def view(category, count=0):
    return {**{key: getattr(category, key) for key in ('id', 'code', 'name', 'description', 'status', 'created_at', 'updated_at')}, 'product_count': count}


def listing(session, q, active):
    counts = select(EquipmentType.category_id, func.count().label('count'))
    if active:
        counts = counts.where(EquipmentType.active)
    counts = counts.group_by(EquipmentType.category_id).subquery()
    query = select(EquipmentCategory, func.coalesce(counts.c.count, 0)).outerjoin(counts, counts.c.category_id == EquipmentCategory.id)
    if active:
        query = query.where(EquipmentCategory.status == 'ACTIVE')
    if q:
        pattern = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        query = query.where(or_(EquipmentCategory.name.ilike(pattern), EquipmentCategory.code.ilike(pattern)))
    return [view(category, count) for category, count in session.execute(query.order_by(EquipmentCategory.name))]


@router.get('/categories')
def customer_categories(q: str = Query(default='', max_length=150), session=Depends(db)):
    return listing(session, q, True)


@router.get('/admin/categories', dependencies=[Depends(admin)])
def admin_categories(q: str = Query(default='', max_length=150), session=Depends(db)):
    return listing(session, q, False)


def commit(session):
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, 'Mã danh mục đã tồn tại')


@router.post('/admin/categories', dependencies=[Depends(admin)], status_code=201)
def create_category(data: CategoryInput, session=Depends(db)):
    category = EquipmentCategory(**data.model_dump())
    session.add(category)
    commit(session)
    return view(category)


@router.put('/admin/categories/{category_id}', dependencies=[Depends(admin)])
def update_category(category_id: str, data: CategoryInput, session=Depends(db)):
    category = session.get(EquipmentCategory, category_id, with_for_update=True)
    if not category:
        raise HTTPException(404, 'Danh mục không tồn tại')
    for key, value in data.model_dump().items():
        setattr(category, key, value)
    category.updated_at = now()
    commit(session)
    count = session.scalar(select(func.count()).select_from(EquipmentType).where(EquipmentType.category_id == category.id))
    return view(category, count)


@router.patch('/admin/categories/{category_id}/status', dependencies=[Depends(admin)])
def change_status(category_id: str, data: StatusInput, session=Depends(db)):
    category = session.get(EquipmentCategory, category_id, with_for_update=True)
    if not category:
        raise HTTPException(404, 'Danh mục không tồn tại')
    category.status, category.updated_at = data.status, now()
    commit(session)
    count = session.scalar(select(func.count()).select_from(EquipmentType).where(EquipmentType.category_id == category.id))
    return view(category, count)
