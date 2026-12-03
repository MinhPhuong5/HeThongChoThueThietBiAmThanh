import {api,token} from './api';
import {HttpError} from './http-errors';

// Persist identity only. Bank accounts, transaction form contents and File bytes stay in memory.
const memory=new Map<string,string>();
const flights=new Map<string,Promise<Record<string,unknown>>>();
const storageKey=(owner:string,refund:string,kind:string)=>`echo-rent:refund-action:${owner}:${refund}:${kind}`;
function currentSession(original:string|null){if(token()!==original)throw new Error('Phiên đăng nhập đã thay đổi. Đăng nhập lại tài khoản ban đầu để kiểm tra kết quả.');}
export function acknowledgeRefundAction(owner:string,refund:string,kind:string){const key=storageKey(owner,refund,kind);memory.delete(key);try{localStorage.removeItem(key);}catch{/* Optional storage. */}}
export function executeRefundAction(owner:string,refund:string,kind:string,path:string,payload:Record<string,unknown>|FormData,method='POST'){
 const key=storageKey(owner,refund,kind);if(flights.has(key))return flights.get(key)!;const credential=token();
 const flight=(async()=>{let operation:string|undefined;try{const stored=JSON.parse(localStorage.getItem(key)||'null');if(typeof stored?.operation_id==='string')operation=stored.operation_id;}catch{/* Recover from memory. */}operation=operation||memory.get(key);const existing=Boolean(operation);operation=operation||crypto.randomUUID();memory.set(key,operation);try{localStorage.setItem(key,JSON.stringify({operation_id:operation,refund_id:refund,kind}));}catch{/* Never store the payload as a fallback. */}
  try{
   if(existing){let result:Record<string,unknown>|undefined;try{result=await api<Record<string,unknown>>('payment',`/refund-operations/${operation}`);}catch(e){if(!(e instanceof HttpError&&e.status===404))throw e;}currentSession(credential);if(result){if((result.refund_id||result.id)!==refund)throw new Error('Kết quả thao tác không thuộc yêu cầu hoàn tiền này.');return result;}}
   currentSession(credential);let body:BodyInit;if(payload instanceof FormData){payload.set('operation_id',operation);body=payload;}else body=JSON.stringify({...payload,operation_id:operation});const result=await api<Record<string,unknown>>('payment',path,{method,body});currentSession(credential);return result;
  }catch(e){if(!(e instanceof HttpError)||e.status===401||e.status>=500)throw new Error(`${(e as Error).message} Chưa xác định kết quả ghi nhận; kiểm tra trạng thái trước khi thử lại. Không chuyển khoản lại khi chưa kiểm tra lịch sử ngân hàng.`);throw e;}
 })().finally(()=>flights.delete(key));flights.set(key,flight);return flight;
}
