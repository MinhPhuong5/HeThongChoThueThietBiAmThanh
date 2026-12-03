"""Own order projection and restricted profile exchange; no foreign DB access."""
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select
from common.runtime import db,internal
from app.models import User,Order

router=APIRouter(dependencies=[Depends(internal)])


class ProfileRequest(BaseModel):
    ids:list[str]=Field(max_length=100)


@router.post('/internal/refund-customer-profiles')
def profiles(data:ProfileRequest,session=Depends(db)):
    return {'items':[{'id':user.id,'name':user.name,'email':user.email} for user in session.scalars(select(User).where(User.id.in_(data.ids)))]}


class RefundEvent(BaseModel):
    rental_id:str=Field(max_length=100)
    customer_id:str=Field(max_length=36)
    status:str=Field(pattern=r'^(AWAITING_BANK_INFO|PENDING|PROCESSING|NEEDS_REVIEW|COMPLETED)$')
    revision:int=Field(gt=0)


@router.post('/internal/refund-events')
def refund_event(data:RefundEvent,session=Depends(db)):
    order=session.get(Order,data.rental_id,with_for_update=True)
    if not order or order.user_id!=data.customer_id:raise HTTPException(404,'Không tìm thấy đơn thuê thuộc khách hàng này.')
    if data.revision<=order.refund_revision:return {'status':'ignored','revision':order.refund_revision}
    order.refund_status=data.status;order.refund_revision=data.revision
    session.commit();return {'status':'applied','revision':data.revision}
