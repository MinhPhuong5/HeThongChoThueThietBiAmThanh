from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from common.runtime import admin, db
from common.pagination import paginate, search_pattern, sorted_query
from app.models import User, Order, Obligation

router=APIRouter(prefix='/admin/customers',tags=['Customers'],dependencies=[Depends(admin)])


def customer_query():
    orders=select(Order.user_id,func.count().label('orders'),func.count().filter(Order.status.in_(['HANDED_OVER','RETURN_PENDING'])).label('active')).group_by(Order.user_id).subquery()
    debts=select(Obligation.user_id,func.sum(Obligation.amount).label('outstanding')).where(Obligation.status=='UNPAID').group_by(Obligation.user_id).subquery()
    return select(User,func.coalesce(orders.c.orders,0),func.coalesce(orders.c.active,0),func.coalesce(debts.c.outstanding,0)).outerjoin(orders,orders.c.user_id==User.id).outerjoin(debts,debts.c.user_id==User.id).where(User.role=='CUSTOMER')


def view(row):
    user,orders,active,outstanding=row
    return dict(id=user.id,name=user.name,email=user.email,status=user.status,created_at=user.created_at,total_orders=orders,active_orders=active,outstanding=outstanding)


@router.get('')
def customers(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),search:str=Query(default='',max_length=254),status:str|None=None,has_debt:bool|None=None,sort_by:str='created_at',sort_order:str='desc',session=Depends(db)):
    query=customer_query()
    if search:query=query.where(or_(User.name.ilike(search_pattern(search)),User.email.ilike(search_pattern(search))))
    if status:query=query.where(User.status==status)
    if has_debt is not None:
        exists=select(Obligation.id).where(Obligation.user_id==User.id,Obligation.status=='UNPAID').exists()
        query=query.where(exists if has_debt else ~exists)
    query=sorted_query(query,{'name':User.name,'email':User.email,'created_at':User.created_at,'status':User.status},sort_by,sort_order,User.id)
    return paginate(session,query,page,page_size,view)


@router.get('/{customer_id}')
def customer(customer_id:str,session=Depends(db)):
    row=session.execute(customer_query().where(User.id==customer_id)).first()
    if not row:raise HTTPException(404,'Không tìm thấy khách hàng.')
    return view(row)
