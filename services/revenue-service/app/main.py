from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, ConfigDict, model_validator
from sqlalchemy import select, text, func, case
from common.runtime import db, internal, admin, fingerprint
from common.observability import RequestMetrics, router as metrics_router
from app.models import SourceEvent, Entry
from app.excel import workbook

app=FastAPI(title='Revenue Service')
app.add_middleware(RequestMetrics)
app.include_router(metrics_router)
VN=ZoneInfo('Asia/Ho_Chi_Minh')

class Line(BaseModel):
    model_config=ConfigDict(extra='forbid')
    kind: Literal['RENTAL','OVERDUE','COMPENSATION','SHIPPING']
    product_id: str=Field(min_length=1,max_length=36)
    product_name: str=Field(min_length=1,max_length=150)
    category_id: str=Field(min_length=1,max_length=36)
    category_name: str=Field(min_length=1,max_length=150)
    daily_rate: int=Field(strict=True,gt=0,le=10**12)
    amount: int=Field(strict=True,gt=0,le=10**15)
    quantity: int=Field(strict=True,ge=0,le=10000)

class Event(BaseModel):
    model_config=ConfigDict(extra='forbid')
    source_id: str=Field(min_length=8,max_length=100,pattern=r'^[A-Za-z0-9-]+$')
    order_id: str=Field(min_length=1,max_length=36)
    customer_id: str=Field(min_length=1,max_length=36)
    stage: Literal['HANDOVER','RETURN']
    occurred_at: datetime
    total: int=Field(strict=True,ge=0,le=10**15)
    delivery_address: str|None=Field(default=None,min_length=10,max_length=500)
    shipping_fee: int=Field(default=0,strict=True,ge=0,le=10**12)
    lines: list[Line]=Field(max_length=90)
    @model_validator(mode='after')
    def validate_business(self):
        if self.delivery_address is not None:
            self.delivery_address=self.delivery_address.strip()
            if len(self.delivery_address)<10:raise ValueError('Delivery address required')
        if sum(l.amount for l in self.lines if l.kind=='SHIPPING')!=self.shipping_fee:raise ValueError('Shipping line totals differ')
        if self.shipping_fee and not self.delivery_address:raise ValueError('Delivery address required for shipping')
        if not self.occurred_at.tzinfo:raise ValueError('Timezone required')
        if sum(l.amount for l in self.lines)!=self.total:raise ValueError('Line totals differ')
        if len({(l.kind,l.product_id) for l in self.lines})!=len(self.lines):raise ValueError('Duplicate product line')
        if self.stage=='HANDOVER' and (not any(l.kind=='RENTAL' for l in self.lines) or any(l.kind not in ('RENTAL','SHIPPING') or (not l.quantity if l.kind=='RENTAL' else l.quantity!=0) for l in self.lines)):raise ValueError('Handover requires rental lines')
        if self.stage=='RETURN' and (self.shipping_fee or any(l.kind in ('RENTAL','SHIPPING') or l.quantity for l in self.lines)):raise ValueError('Return only records final charges')
        return self

@app.get('/health')
def health(session=Depends(db)):
    session.execute(text('SELECT 1'))
    return {'status':'ok','service':'revenue'}

@app.post('/internal/events',dependencies=[Depends(internal)])
def record(data:Event,session=Depends(db)):
    body=data.model_dump(mode='json',exclude={'delivery_address','shipping_fee'} if data.delivery_address is None and data.shipping_fee==0 else set());digest=fingerprint(body)
    # Serialize the business identity too: different event IDs cannot duplicate a handover.
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,0))'),{'key':data.order_id})
    old=session.scalar(select(SourceEvent).where((SourceEvent.id==data.source_id)|((SourceEvent.order_id==data.order_id)&(SourceEvent.stage==data.stage))))
    if old:
        if old.id!=data.source_id or old.fingerprint!=digest:raise HTTPException(409,'Source business event already recorded with different data')
        return {'accepted':True,'source_id':old.id}
    session.add(SourceEvent(id=data.source_id,order_id=data.order_id,stage=data.stage,fingerprint=digest,delivery_address=data.delivery_address,shipping_fee=data.shipping_fee));session.flush()
    for line in data.lines:
        session.add(Entry(source_id=data.source_id,order_id=data.order_id,customer_id=data.customer_id,occurred_at=data.occurred_at,delivery_address=data.delivery_address,**line.model_dump()))
    session.commit()
    return {'accepted':True,'source_id':data.source_id}

def filters(start:date|None=None,end:date|None=None,category_id:str|None=None,product_id:str|None=None,kind:Literal['RENTAL','OVERDUE','COMPENSATION','SHIPPING']|None=None,search:str=Query(default='',max_length=100)):
    if start and end and start>end:raise HTTPException(422,'Ngày kết thúc phải từ ngày bắt đầu')
    terms=[]
    if start:terms.append(Entry.occurred_at>=datetime.combine(start,time.min,VN))
    if end:terms.append(Entry.occurred_at<datetime.combine(end+timedelta(days=1),time.min,VN))
    if category_id:terms.append(Entry.category_id==category_id)
    if product_id:terms.append(Entry.product_id==product_id)
    if kind:terms.append(Entry.kind==kind)
    if search:terms.append(Entry.order_id.ilike('%'+search.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'))
    return terms

def aggregates():
    return [func.coalesce(func.sum(case((Entry.kind==k,Entry.amount),else_=0)),0).label(k.lower()) for k in ('RENTAL','OVERDUE','COMPENSATION','SHIPPING')]+[func.coalesce(func.sum(Entry.quantity),0).label('quantity')]

def totals(row):
    d=dict(row._mapping);d={k:int(v) if k in ('rental','overdue','compensation','shipping','quantity') else v for k,v in d.items()}
    d['rental_revenue']=d['rental']+d['overdue'];d['total']=d['rental_revenue']+d['compensation']+d['shipping']
    return d

def report(session,terms,grain):
    bucket=func.date_trunc(grain,func.timezone('Asia/Ho_Chi_Minh',Entry.occurred_at)).label('period')
    summary=totals(session.execute(select(*aggregates()).where(*terms)).one())
    periods=[{**totals(r),'period':r.period.isoformat()} for r in session.execute(select(bucket,*aggregates()).where(*terms).group_by(bucket).order_by(bucket))]
    products=[totals(r) for r in session.execute(select(Entry.product_id,Entry.product_name,Entry.category_id,Entry.category_name,*aggregates()).where(*terms).group_by(Entry.product_id,Entry.product_name,Entry.category_id,Entry.category_name).order_by(Entry.product_name))]
    categories=[totals(r) for r in session.execute(select(Entry.category_id,Entry.category_name,*aggregates()).where(*terms).group_by(Entry.category_id,Entry.category_name).order_by(Entry.category_name))]
    # IDs remain stable across snapshot renames; merge versions for truthful rankings.
    ranking={}
    for p in products:
        key=p['product_id'];r=ranking.setdefault(key,{**p,**{k:0 for k in ('quantity','rental','overdue','compensation','shipping','rental_revenue','total')}})
        if r['category_id']!=p['category_id']:r['category_id']='';r['category_name']='Nhiều danh mục'
        for k in ('quantity','rental','overdue','compensation','shipping','rental_revenue','total'):r[k]+=p[k]
    return dict(summary=summary,periods=periods,products=products,categories=categories,top_quantity=sorted((p for p in ranking.values() if p['quantity']>0),key=lambda p:(-p['quantity'],p['product_id']))[:10],top_revenue=sorted((p for p in ranking.values() if p['rental_revenue']>0),key=lambda p:(-p['rental_revenue'],p['product_id']))[:10],timezone='Asia/Ho_Chi_Minh',grain=grain)

@app.get('/admin/report',dependencies=[Depends(admin)])
def overview(grain:Literal['day','month','quarter','year']='day',terms=Depends(filters),session=Depends(db)):
    return report(session,terms,grain)

def entry_view(e):
    return {k:getattr(e,k) for k in ('id','source_id','order_id','customer_id','kind','amount','occurred_at','recorded_at','product_id','product_name','category_id','category_name','daily_rate','quantity','delivery_address')}

@app.get('/admin/entries',dependencies=[Depends(admin)])
def entries(page:int=Query(default=1,ge=1),page_size:int=Query(default=20,ge=1,le=100),terms=Depends(filters),session=Depends(db)):
    count=session.scalar(select(func.count()).select_from(Entry).where(*terms))
    rows=session.scalars(select(Entry).where(*terms).order_by(Entry.occurred_at.desc(),Entry.id).offset((page-1)*page_size).limit(page_size))
    return dict(items=[entry_view(e) for e in rows],total=count,page=page,page_size=page_size,total_pages=max(1,(count+page_size-1)//page_size))

@app.get('/admin/options',dependencies=[Depends(admin)])
def options(session=Depends(db)):
    # Reports use immutable category snapshots. A moved product can belong to
    # several historical categories, without changing its past revenue.
    products=select(Entry.product_id,func.max(Entry.product_name),func.array_agg(Entry.category_id.distinct())).group_by(Entry.product_id).order_by(func.max(Entry.product_name),Entry.product_id)
    return dict(products=[dict(id=i,name=n,category_ids=sorted(categories)) for i,n,categories in session.execute(products)],categories=[dict(id=i,name=n) for i,n in session.execute(select(Entry.category_id,func.max(Entry.category_name)).group_by(Entry.category_id).order_by(func.max(Entry.category_name),Entry.category_id))])

@app.get('/admin/export',dependencies=[Depends(admin)])
def export(grain:Literal['day','month','quarter','year']='day',terms=Depends(filters),session=Depends(db)):
    # Export every matching row, independent of UI pagination; bounded against memory abuse.
    if session.scalar(select(func.count()).select_from(Entry).where(*terms))>100000:raise HTTPException(422,'Vui lòng thu hẹp khoảng thời gian xuất')
    r=report(session,terms,grain)
    sheets=[('Tong quan',[['Chỉ tiêu','VND'],*[[k,v] for k,v in r['summary'].items()],['Ghi chú','Giá trị ghi nhận theo nghiệp vụ; không theo dõi tiền thực thu'],['Múi giờ','Asia/Ho_Chi_Minh']]),('Theo thoi gian',[['Kỳ','Tiền thuê','Quá hạn','Bồi thường','Doanh thu cho thuê','Phí giao hàng','Tổng ghi nhận'],*[[p['period'],p['rental'],p['overdue'],p['compensation'],p['rental_revenue'],p['shipping'],p['total']] for p in r['periods']]]),('San pham',[['Mã sản phẩm','Sản phẩm','Danh mục','Lượt thiết bị thuê','Doanh thu cho thuê','Bồi thường','Phí giao hàng'],*[[p['product_id'],p['product_name'],p['category_name'],p['quantity'],p['rental_revenue'],p['compensation'],p['shipping']] for p in r['products']]]),('Chi tiet',[['Mã đơn','Khách hàng','Loại','Sản phẩm','Danh mục','Số tiền VND','Số lượng','Giá/ngày','Phát sinh (VN)','Ghi nhận (VN)','Sự kiện nguồn','Địa chỉ giao hàng'],*[[e.order_id,e.customer_id,e.kind,e.product_name,e.category_name,e.amount,e.quantity,e.daily_rate,e.occurred_at.astimezone(VN).isoformat(),e.recorded_at.astimezone(VN).isoformat(),e.source_id,e.delivery_address or ''] for e in session.scalars(select(Entry).where(*terms).order_by(Entry.occurred_at,Entry.id))]])]
    sheets.append(('Theo danh muc',[['Danh mục','Số thiết bị thuê','Doanh thu cho thuê','Bồi thường','Phí giao hàng','Tổng ghi nhận'],*[[p['category_name'],p['quantity'],p['rental_revenue'],p['compensation'],p['shipping'],p['total']] for p in r['categories']]]))
    for title,key in [('Top so luong','top_quantity'),('Top doanh thu','top_revenue')]:
        sheets.append((title,[['Sản phẩm','Danh mục','Số thiết bị thuê','Doanh thu cho thuê'],*[[p['product_name'],p['category_name'],p['quantity'],p['rental_revenue']] for p in r[key]]]))
    return Response(workbook(sheets),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="echo-rent-revenue.xlsx"','Cache-Control':'private, no-store'})
