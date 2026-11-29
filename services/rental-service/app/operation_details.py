import re
from common.runtime import now

KIND_LABELS={'BOOKING':'Tạo đơn thuê','EXTENSION':'Gia hạn','CANCEL':'Hủy đơn','HANDOVER':'Bàn giao','REPLACE':'Thay thiết bị','RETURN':'Trả thiết bị'}
STEP_LABELS={'START':'Tiếp nhận yêu cầu','ALLOCATED':'Đã giữ chỗ thiết bị','RELEASED':'Đã giải phóng lịch','COMPLETED':'Hoàn tất'}


def safe_error(value):
    if not value:return None
    value=re.sub(r'(?i)(bearer\s+\S+|postgresql\S+|(?:password|secret|token|private_key)\s*[=:]\s*\S+)','[đã ẩn]',value)
    return value[:200]


def operation_view(op):
    return dict(operation_id=op.id,order_id=op.order_id,kind=op.kind,kind_label=KIND_LABELS.get(op.kind,'Thao tác hệ thống'),state=op.state,step=op.step,
                attempts=op.attempts,error=safe_error(op.error),
                result={k:v for k,v in (op.result or {}).items() if k in ('order_id','extension_id','id','url','status')})


def diagnostic_view(op):
    mode='COMPLETED' if op.state=='COMPLETED' else 'FAILED' if op.state=='FAILED' else 'NEEDS_ATTENTION' if op.attempts>=10 else 'WAITING_RETRY' if op.error and op.next_attempt>now() else 'WAITING_SERVICE' if op.error else 'PROCESSING'
    return {**operation_view(op),'mode':mode,'step_label':'Hoàn tất' if op.state=='COMPLETED' else STEP_LABELS.get(op.step,op.step),'service':('Equipment → Rental' if op.kind in ('HANDOVER','REPLACE','RETURN') else 'Equipment' if op.step=='START' and op.kind in ('BOOKING','EXTENSION','CANCEL') else 'Payment → Rental' if op.kind in ('PAYMENT','DEBT') or op.step in ('ALLOCATED','RELEASED','REFUND') else 'Rental'),
            'started_at':op.created_at,'updated_at':op.updated_at,'last_attempt_at':op.last_attempt_at,'next_attempt_at':op.next_attempt if op.state=='PENDING' else None,
            'completed_steps':op.step_history,'compensation':(op.result or {}).get('compensation_status'),'history_available_since':'instrumentation rollout'}
