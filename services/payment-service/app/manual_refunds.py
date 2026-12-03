"""Manual bank-transfer obligations. This module never initiates a transfer."""
import hashlib
import io
import os
import re
import uuid
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from fastapi import APIRouter,Depends,File,Form,HTTPException,Query,Response,UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field,field_validator
from PIL import Image,UnidentifiedImageError
from sqlalchemy import func,or_,select,text
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from common.runtime import Session,admin,db,fingerprint,identity,internal,now
from common.pagination import paginate,search_pattern,sorted_query
from app.models import Payment,Transaction,Event,Refund,RefundOperation,RefundHistory,RefundEvidence
from app.vietqr import BANKS,BANK_SOURCE,payload as qr_payload,png as qr_png

MANUAL='MANUAL_BANK_TRANSFER'
TERMINAL=('COMPLETED','REFUNDED')
EVIDENCE=Path(os.environ.get('REFUND_EVIDENCE_PATH','/data/refund-evidence'))


def no_store(response:Response):response.headers['Cache-Control']='no-store'
router=APIRouter(dependencies=[Depends(no_store)])


def audit(session,row,actor,action,previous=None,detail=None):
    session.add(RefundHistory(id=str(uuid.uuid4()),refund_id=row.id,actor=actor,action=action,from_status=previous,to_status=row.status,detail=detail or {}))


def aggregate(session,rental_id):
    rows=session.scalars(select(Refund).where(Refund.rental_id==rental_id)).all()
    states=[r.status for r in rows]
    if states and all(s in TERMINAL for s in states):return 'COMPLETED'
    for state in ('NEEDS_REVIEW','PROCESSING','PENDING','AWAITING_BANK_INFO'):
        if state in states:return state
    return 'NEEDS_REVIEW'


def publish(session,row):
    if not row.rental_id:return
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,0))'),{'key':'refund-order:'+row.rental_id})
    session.flush()
    revision=session.scalar(text("SELECT nextval('manual_refund_event_seq')"))
    session.add(Event(id=hashlib.sha256(f'refund:{row.rental_id}:{revision}'.encode()).hexdigest(),payment_id=row.payment_id,payload={'event_type':'REFUND_UPDATED','rental_id':row.rental_id,'customer_id':row.customer_id,'status':aggregate(session,row.rental_id),'revision':revision}))


def create_obligation(session,payment,transaction,operation_id,reason='SAGA_COMPENSATION',rental_id=None,customer_name='',customer_email=''):
    # Caller holds the owning payment row lock. Each received transaction reserves at most its amount.
    existing=session.scalar(select(Refund).where(Refund.transaction_id==transaction.id).order_by(Refund.created_at,Refund.id).limit(1))
    if existing:return existing
    if payment.status!='PAID' or transaction.payment_id!=payment.id or transaction.amount<=0:
        raise HTTPException(409,'Chưa xác minh khoản tiền thực tế đã thu.')
    reserved=session.scalar(select(func.coalesce(func.sum(Refund.amount),0)).where(Refund.transaction_id==transaction.id))
    if reserved+transaction.amount>transaction.amount:raise HTTPException(409,'Khoản tiền này đã có nghĩa vụ hoàn.')
    number=session.scalar(text("SELECT nextval('manual_refund_code_seq')"))
    row=Refund(id=operation_id,payment_id=payment.id,transaction_id=transaction.id,amount=transaction.amount,method=MANUAL,code='RF'+f'{number:012d}',customer_id=payment.user_id,customer_name=customer_name,customer_email=customer_email,rental_id=rental_id or (payment.reference if payment.kind=='RENTAL' else None),business_key='transaction:'+transaction.id,reason=reason,status='AWAITING_BANK_INFO',gateway_request_id=uuid.uuid4().hex,detail={})
    session.add(row);session.flush();audit(session,row,'service','OBLIGATION_CREATED');publish(session,row);return row


def owned(session,refund_id,user,lock=False):
    row=session.get(Refund,refund_id,with_for_update=lock)
    if not row or (user['role']!='ADMIN' and row.customer_id!=user['sub']):raise HTTPException(404,'Không tìm thấy yêu cầu hoàn tiền.')
    return row


def manual(row):
    if row.method!=MANUAL:raise HTTPException(409,'Khoản hoàn gateway cũ cần xác minh riêng. Không được tự động hoàn thủ công lần nữa.')


def assigned(row,user):
    manual(row)
    if row.claimed_by!=user['sub']:raise HTTPException(409,'Yêu cầu đang do ADMIN khác xử lý hoặc chưa được tiếp nhận.')


def masked(bank):
    if not bank:return None
    account=bank.get('account_number','')
    return {'bank_bin':bank.get('bank_bin'),'bank_name':bank.get('bank_name',''),'account_holder':bank.get('account_holder',''),'account_masked':'*'*max(4,len(account)-4)+account[-4:]}


def view(row):
    return {'id':row.id,'code':row.code,'payment_id':row.payment_id,'rental_id':row.rental_id,'customer_id':row.customer_id,'customer_name':row.customer_name,'customer_email':row.customer_email,'reason':row.reason,'amount':row.amount,'method':row.method,'status':row.status,'created_at':row.created_at,'updated_at':row.updated_at,'processing_at':row.processing_at,'confirmed_at':row.confirmed_at,'claimed_by':row.claimed_by,'confirmed_by':row.confirmed_by,'bank':masked(row.bank_snapshot or row.bank_info),'bank_transaction_ref':row.bank_transaction_ref,'transferred_at':row.transferred_at,'wait_seconds':max(0,round((now()-row.created_at).total_seconds()))}


def operation(session,row,user,kind,data):
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,0))'),{'key':'refund-op:'+data.operation_id})
    old=session.get(RefundOperation,data.operation_id)
    if old:
        if old.refund_id!=row.id or old.actor!=user['sub'] or old.kind!=kind or old.fingerprint!=fingerprint(data.model_dump(mode='json')):raise HTTPException(409,'Mã thao tác đã được dùng với thông tin khác.')
        return old.result
    return None


def done(session,row,user,kind,data,result=None):
    result=result or {'id':row.id,'code':row.code,'status':row.status}
    session.add(RefundOperation(id=data.operation_id,refund_id=row.id,actor=user['sub'],kind=kind,fingerprint=fingerprint(data.model_dump(mode='json')),result=result))
    try:session.commit()
    except IntegrityError as error:
        constraint=getattr(getattr(error.orig,'diag',None),'constraint_name',None);session.rollback()
        if constraint=='uq_manual_bank_transfer':raise HTTPException(409,'Mã giao dịch tại ngân hàng và ngày này đã được dùng cho yêu cầu hoàn khác.')
        raise HTTPException(409,'Thao tác xung đột với dữ liệu đã được ghi nhận. Kiểm tra trạng thái trước khi thử lại.')
    return result


class ActionInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    operation_id:str=Field(min_length=8,max_length=100)


class BankInput(ActionInput):
    bank_bin:str|None=Field(default=None,pattern=r'^\d{6}$')
    bank_name:str=Field(min_length=2,max_length=150)
    account_number:str=Field(min_length=3,max_length=64,pattern=r'^[A-Za-z0-9]+$')
    account_holder:str=Field(min_length=2,max_length=150)
    @field_validator('account_holder','bank_name')
    @classmethod
    def trim_name(cls,value):
        value=' '.join(value.split())
        if len(value)<2:raise ValueError('Thông tin nhận tiền không được để trống.')
        return value


class ReviewInput(ActionInput):
    note:str=Field(min_length=10,max_length=2000)


class ReopenInput(ReviewInput):
    verified_no_transfer:bool


class ConfirmInput(ActionInput):
    sender_bank_bin:str=Field(pattern=r'^\d{6}$')
    bank_transaction_ref:str=Field(min_length=3,max_length=100,pattern=r'^[A-Za-z0-9._/\-]+$')
    transferred_at:datetime
    evidence_ids:list[str]=Field(min_length=1,max_length=20)
    checked_in_banking_app:bool
    note:str=Field(default='',max_length=2000)
    @field_validator('bank_transaction_ref')
    @classmethod
    def normalize_reference(cls,value):return value.upper()
    @field_validator('evidence_ids')
    @classmethod
    def unique_evidence(cls,value):return sorted(set(value))


@router.get('/refund-banks')
def banks(user=Depends(identity)):
    return {'source':BANK_SOURCE['source'],'retrieved_on':BANK_SOURCE['retrieved_on'],'items':list(BANKS.values())}


def listing(session,user,page,page_size,search,status,reason,from_at,to_at,sort_by,sort_order):
    query=select(Refund)
    if user['role']!='ADMIN':query=query.where(Refund.customer_id==user['sub'])
    scope=query
    outstanding=scope.where(Refund.status.not_in(TERMINAL))
    # Count/sum the scoped subquery columns, not a cross join with all refunds.
    sub=outstanding.subquery();totals=session.execute(select(func.count(),func.coalesce(func.sum(sub.c.amount),0)).select_from(sub)).one()
    if search:
        pattern=search_pattern(search);query=query.where(or_(Refund.code.ilike(pattern),Refund.rental_id.ilike(pattern),Refund.customer_id.ilike(pattern),Refund.customer_name.ilike(pattern),Refund.customer_email.ilike(pattern)))
    if status:query=query.where(Refund.status==status)
    if reason:query=query.where(Refund.reason==reason)
    for name,value in (('from',from_at),('to',to_at)):
        if value is not None:
            if value.tzinfo is None:raise HTTPException(422,'Thời gian lọc phải có múi giờ.')
            query=query.where(Refund.created_at>=value) if name=='from' else query.where(Refund.created_at<=value)
    query=sorted_query(query,{'created_at':Refund.created_at,'amount':Refund.amount,'status':Refund.status,'code':Refund.code},sort_by,sort_order,Refund.id)
    result=paginate(session,query,page,page_size,lambda r:view(r[0]));result.update(pending_count=totals[0],outstanding=totals[1]);return result


@router.get('/refunds')
def mine(page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),search:str=Query('',max_length=150),status:str|None=None,reason:str|None=None,from_at:datetime|None=None,to_at:datetime|None=None,sort_by:str='created_at',sort_order:str='desc',user=Depends(identity),session=Depends(db)):
    return listing(session,user,page,page_size,search,status,reason,from_at,to_at,sort_by,sort_order)


@router.get('/admin/refunds')
def all_refunds(page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),search:str=Query('',max_length=150),status:str|None=None,reason:str|None=None,from_at:datetime|None=None,to_at:datetime|None=None,sort_by:str='created_at',sort_order:str='desc',user=Depends(admin),session=Depends(db)):
    return listing(session,user,page,page_size,search,status,reason,from_at,to_at,sort_by,sort_order)


@router.get('/refunds/{refund_id}')
def detail(refund_id:str,user=Depends(identity),session=Depends(db)):
    row=owned(session,refund_id,user);result=view(row)
    result['history_total']=session.scalar(select(func.count()).select_from(RefundHistory).where(RefundHistory.refund_id==row.id))
    result['history']=[{'action':h.action,'from_status':h.from_status,'to_status':h.to_status,'at':h.created_at,**({'actor':h.actor,'detail':h.detail} if user['role']=='ADMIN' else {})} for h in session.scalars(select(RefundHistory).where(RefundHistory.refund_id==row.id).order_by(RefundHistory.created_at.desc(),RefundHistory.id.desc()).limit(20))]
    if user['role']=='ADMIN':
        payment=session.get(Payment,row.payment_id)
        result.update(bank_info=row.bank_info,bank_snapshot=row.bank_snapshot,note=row.note,legacy_snapshot=row.legacy_snapshot,payment={'id':payment.id,'reference':payment.reference,'kind':payment.kind,'amount':payment.amount,'status':payment.status},evidence=[{'id':e.id,'created_at':e.created_at} for e in session.scalars(select(RefundEvidence).where(RefundEvidence.refund_id==row.id).order_by(RefundEvidence.created_at,RefundEvidence.id))])
    return result


@router.get('/refund-operations/{operation_id}')
def get_operation(operation_id:str,user=Depends(identity),session=Depends(db)):
    row=session.get(RefundOperation,operation_id)
    if not row or row.actor!=user['sub']:raise HTTPException(404,'Chưa tìm thấy kết quả thao tác.')
    return row.result


@router.put('/refunds/{refund_id}/bank-info')
def bank_info(refund_id:str,data:BankInput,user=Depends(identity),session=Depends(db)):
    row=owned(session,refund_id,user,True)
    if row.customer_id!=user['sub']:raise HTTPException(403,'Chỉ khách hàng sở hữu yêu cầu được cung cấp thông tin nhận tiền.')
    old=operation(session,row,user,'BANK_INFO',data)
    if old:return old
    manual(row)
    if row.status not in ('AWAITING_BANK_INFO','PENDING') or row.claimed_by:raise HTTPException(409,'ADMIN đã tiếp nhận. Cần xác minh chưa chuyển tiền trước khi mở lại thông tin nhận tiền.')
    if data.bank_bin and data.bank_bin not in BANKS:raise HTTPException(422,'Mã ngân hàng không có trong danh sách. Chọn ngân hàng khác để nhập thông tin thủ công.')
    previous=row.status
    bank=data.model_dump(exclude={'operation_id'});bank['bank_name']=BANKS[data.bank_bin]['name'] if data.bank_bin else data.bank_name
    row.bank_info=bank;row.bank_info_at=now();row.status='PENDING';audit(session,row,user['sub'],'BANK_INFO_UPDATED',previous,{'bank':masked(bank)});publish(session,row);return done(session,row,user,'BANK_INFO',data)


@router.post('/admin/refunds/{refund_id}/claim')
def claim(refund_id:str,data:ActionInput,user=Depends(admin),session=Depends(db)):
    row=owned(session,refund_id,user,True);old=operation(session,row,user,'CLAIM',data)
    if old:return old
    manual(row)
    if row.status!='PENDING' or row.claimed_by or not row.bank_info:raise HTTPException(409,'Yêu cầu chưa đủ thông tin hoặc đã được ADMIN tiếp nhận.')
    row.claimed_by=user['sub'];row.bank_snapshot=dict(row.bank_info);row.processing_at=now();row.status='PROCESSING';audit(session,row,user['sub'],'CLAIMED','PENDING');publish(session,row);return done(session,row,user,'CLAIM',data)


@router.post('/admin/refunds/{refund_id}/review')
def review(refund_id:str,data:ReviewInput,user=Depends(admin),session=Depends(db)):
    row=owned(session,refund_id,user,True);old=operation(session,row,user,'REVIEW',data)
    if old:return old
    assigned(row,user)
    if row.status not in ('PROCESSING','NEEDS_REVIEW'):raise HTTPException(409,'Yêu cầu không ở trạng thái đang xử lý.')
    previous=row.status;row.status='NEEDS_REVIEW';audit(session,row,user['sub'],'NEEDS_REVIEW',previous,{'note':data.note});publish(session,row);return done(session,row,user,'REVIEW',data)


@router.post('/admin/refunds/{refund_id}/reopen')
def reopen(refund_id:str,data:ReopenInput,user=Depends(admin),session=Depends(db)):
    row=owned(session,refund_id,user,True);old=operation(session,row,user,'REOPEN',data)
    if old:return old
    assigned(row,user)
    if row.status not in ('PROCESSING','NEEDS_REVIEW') or not data.verified_no_transfer:raise HTTPException(409,'Phải xác minh chưa chuyển tiền trước khi mở lại yêu cầu.')
    previous=row.status;old_snapshot=dict(row.bank_snapshot);row.claimed_by=None;row.bank_snapshot={};row.processing_at=None;row.status='PENDING' if row.bank_info else 'AWAITING_BANK_INFO';audit(session,row,user['sub'],'REOPENED_AFTER_VERIFICATION',previous,{'note':data.note,'previous_bank_snapshot':old_snapshot});publish(session,row);return done(session,row,user,'REOPEN',data)


@router.get('/admin/refunds/{refund_id}/qr')
def qr(refund_id:str,user=Depends(admin),session=Depends(db)):
    row=owned(session,refund_id,user);assigned(row,user)
    if row.status not in ('PROCESSING','NEEDS_REVIEW') or not row.bank_snapshot:raise HTTPException(409,'QR chỉ dùng cho thông tin nhận tiền đã khóa khi tiếp nhận.')
    try:raw=qr_payload(row.bank_snapshot,row.amount,row.code)
    except ValueError as error:raise HTTPException(422,str(error))
    return Response(qr_png(raw),media_type='image/png',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.post('/admin/refunds/{refund_id}/confirm')
def confirm(refund_id:str,data:ConfirmInput,user=Depends(admin),session=Depends(db)):
    row=owned(session,refund_id,user,True);old=operation(session,row,user,'CONFIRM',data)
    if old:return old
    assigned(row,user)
    if row.status not in ('PROCESSING','NEEDS_REVIEW') or not row.bank_snapshot:raise HTTPException(409,'Yêu cầu đã hoàn tất hoặc chưa được tiếp nhận hợp lệ.')
    if not data.checked_in_banking_app:raise HTTPException(422,'Xác nhận đã kiểm tra chuyển khoản thành công trong ứng dụng ngân hàng.')
    if data.sender_bank_bin not in BANKS:raise HTTPException(422,'Chọn đúng ngân hàng chuyển tiền từ danh sách.')
    if data.transferred_at.tzinfo is None or not row.created_at-timedelta(minutes=5)<=data.transferred_at<=now()+timedelta(minutes=5):raise HTTPException(422,'Thời điểm chuyển khoản không hợp lệ; nhập thời gian có múi giờ.')
    evidence=session.scalars(select(RefundEvidence).where(RefundEvidence.id.in_(data.evidence_ids),RefundEvidence.refund_id==row.id)).all()
    if len(evidence)!=len(data.evidence_ids):raise HTTPException(422,'Bằng chứng không thuộc yêu cầu này hoặc chưa tải thành công.')
    for item in evidence:
        path=EVIDENCE/item.filename
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=item.file_hash:raise HTTPException(409,'File bằng chứng chưa nhất quán. Kiểm tra trước khi xác nhận.')
    day=data.transferred_at.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date()
    session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,0))'),{'key':f'bank-transfer:{data.sender_bank_bin}:{data.bank_transaction_ref}:{day}'})
    duplicate=session.scalar(select(Refund.id).where(Refund.id!=row.id,Refund.sender_bank_bin==data.sender_bank_bin,Refund.bank_transaction_ref==data.bank_transaction_ref,Refund.transfer_day==day).limit(1))
    if duplicate:raise HTTPException(409,'Mã giao dịch tại ngân hàng và ngày này đã được dùng cho yêu cầu hoàn khác.')
    previous=row.status;row.status='COMPLETED';row.confirmed_by=user['sub'];row.confirmed_at=now();row.transferred_at=data.transferred_at;row.sender_bank_bin=data.sender_bank_bin;row.bank_transaction_ref=data.bank_transaction_ref;row.transfer_day=data.transferred_at.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date();row.note=data.note
    audit(session,row,user['sub'],'TRANSFER_CONFIRMED_MANUALLY',previous,{'bank_transaction_ref':data.bank_transaction_ref,'evidence_ids':data.evidence_ids,'note':data.note});publish(session,row);return done(session,row,user,'CONFIRM',data)


@router.post('/admin/refunds/{refund_id}/evidence')
async def upload_evidence(refund_id:str,file:UploadFile=File(...),operation_id:str=Form(...,min_length=8,max_length=100),supplement_note:str=Form('',max_length=2000),user=Depends(admin)):
    raw=await file.read(5*1024*1024+1)
    if len(raw)>5*1024*1024:raise HTTPException(413,'Bằng chứng tối đa 5 MB mỗi ảnh.')
    return await run_in_threadpool(store_evidence,refund_id,raw,operation_id,user,supplement_note)


def store_evidence(refund_id,raw,operation_id,user,supplement_note=''):
    digest=hashlib.sha256(raw).hexdigest()
    with Session() as session:
        row=owned(session,refund_id,user,True)
        session.execute(text('SELECT pg_advisory_xact_lock(hashtextextended(:key,0))'),{'key':'refund-op:'+operation_id})
        # The binary hash is part of the immutable operation fingerprint.
        old=session.get(RefundOperation,operation_id)
        signature=fingerprint({'operation_id':operation_id,'refund_id':refund_id,'content_hash':digest,**({'supplement_note':supplement_note} if supplement_note else {})})
        if old:
            if old.refund_id!=row.id or old.actor!=user['sub'] or old.kind!='EVIDENCE' or old.fingerprint!=signature:raise HTTPException(409,'Mã upload đã dùng với bằng chứng khác.')
            return old.result
        assigned(row,user)
        if row.status=='COMPLETED':
            if row.confirmed_by!=user['sub'] or len(supplement_note.strip())<10:raise HTTPException(409,'Bổ sung sau hoàn tất cần ADMIN đã xác nhận và ghi rõ lý do, không thay đổi giao dịch gốc.')
        elif row.status not in ('PROCESSING','NEEDS_REVIEW'):raise HTTPException(409,'Chỉ tải bằng chứng trong lúc tiếp tục ghi nhận giao dịch đang xử lý.')
        try:
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in ('JPEG','PNG','WEBP') or image.width*image.height>20_000_000:raise ValueError()
                image.verify()
            with Image.open(io.BytesIO(raw)) as image:
                buffer=io.BytesIO();image.convert('RGB').save(buffer,format='WEBP',quality=92)
        except (ValueError,OSError,UnidentifiedImageError,Image.DecompressionBombError):raise HTTPException(422,'Chọn ảnh JPG, PNG hoặc WebP hợp lệ, tối đa 20 megapixel.')
        existing=session.scalar(select(RefundEvidence).where(RefundEvidence.refund_id==row.id,RefundEvidence.content_hash==digest))
        try:
            if not existing:
                content=buffer.getvalue();name=hashlib.sha256((refund_id+':'+digest).encode()).hexdigest()+'.webp';EVIDENCE.mkdir(parents=True,exist_ok=True);path=EVIDENCE/name
                try:
                    with path.open('xb') as target:target.write(content)
                except FileExistsError:
                    if path.read_bytes()!=content:raise HTTPException(409,'File bằng chứng chưa nhất quán.')
                existing=RefundEvidence(id=str(uuid.uuid4()),refund_id=row.id,content_hash=digest,file_hash=hashlib.sha256(content).hexdigest(),filename=name,actor=user['sub']);session.add(existing);session.flush()
            result={'id':existing.id,'refund_id':row.id};session.add(RefundOperation(id=operation_id,refund_id=row.id,actor=user['sub'],kind='EVIDENCE',fingerprint=signature,result=result));audit(session,row,user['sub'],'EVIDENCE_ADDED_AFTER_COMPLETION' if row.status=='COMPLETED' else 'EVIDENCE_ATTACHED',row.status,{'evidence_id':existing.id,**({'note':supplement_note} if supplement_note else {})});session.commit();return result
        except Exception:
            session.rollback()
            # A lost COMMIT acknowledgement must never delete bank evidence
            # that may already be referenced by committed metadata/audit.
            raise


@router.get('/admin/refund-evidence/{evidence_id}')
def evidence_image(evidence_id:str,user=Depends(admin),session=Depends(db)):
    item=session.get(RefundEvidence,evidence_id)
    if not item:raise HTTPException(404,'Không tìm thấy bằng chứng.')
    path=EVIDENCE/item.filename
    if not re.fullmatch(r'[a-f0-9]{64}\.webp',item.filename) or not path.is_file():raise HTTPException(404,'Không tìm thấy bằng chứng.')
    return FileResponse(path,media_type='image/webp',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.get('/internal/refunds/order/{rental_id}',dependencies=[Depends(internal)])
def order_refunds(rental_id:str,session=Depends(db)):
    return {'rental_id':rental_id,'status':aggregate(session,rental_id),'items':[{'id':r.id,'status':r.status,'amount':r.amount} for r in session.scalars(select(Refund).where(Refund.rental_id==rental_id))]}


@router.get('/internal/refund-metrics',dependencies=[Depends(internal)])
def metrics(session=Depends(db)):
    states=dict(session.execute(select(Refund.status,func.count()).group_by(Refund.status)).all())
    amount=session.scalar(select(func.coalesce(func.sum(Refund.amount),0)).where(Refund.status.not_in(TERMINAL)))
    threshold=int(os.environ.get('ALERT_REFUND_PROCESSING_HOURS','24'))
    overdue=session.scalar(select(func.count()).select_from(Refund).where(Refund.method==MANUAL,Refund.status.in_(('PROCESSING','NEEDS_REVIEW')),Refund.processing_at<now()-timedelta(hours=threshold)))
    waiting_hours=int(os.environ.get('ALERT_REFUND_WAITING_HOURS','48'))
    waiting=session.scalar(select(func.count()).select_from(Refund).where(Refund.method==MANUAL,Refund.status=='AWAITING_BANK_INFO',Refund.created_at<now()-timedelta(hours=waiting_hours)))
    oldest=session.scalar(select(func.min(Event.created_at)).where(~Event.delivered,Event.payload['event_type'].astext=='REFUND_UPDATED'))
    delivery=session.scalar(select(func.count()).select_from(Event).where(~Event.delivered,Event.payload['event_type'].astext=='REFUND_UPDATED'))
    return {'waiting_bank_info_overdue':waiting,'waiting_hours':waiting_hours,'pending_refund_events':delivery,'oldest_refund_event_seconds':max(0,round((now()-oldest).total_seconds())) if oldest else 0,'states':states,'outstanding':amount,'overdue_processing':overdue,'processing_hours':threshold,'legacy_needs_review':session.scalar(select(func.count()).select_from(Refund).where(Refund.method!=MANUAL,Refund.status=='NEEDS_REVIEW'))}


@router.get('/refunds/{refund_id}/history')
def refund_history(refund_id:str,page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),user=Depends(identity),session=Depends(db)):
    row=owned(session,refund_id,user)
    query=select(RefundHistory).where(RefundHistory.refund_id==row.id).order_by(RefundHistory.created_at.desc(),RefundHistory.id.desc())
    def serialize(record):
        h=record[0];return dict(id=h.id,action=h.action,from_status=h.from_status,to_status=h.to_status,at=h.created_at,**({'actor':h.actor,'detail':h.detail} if user['role']=='ADMIN' else {}))
    return paginate(session,query,page,page_size,serialize)
