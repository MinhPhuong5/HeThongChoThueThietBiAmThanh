export type Category={id:string;code:string;name:string;description:string;status:'ACTIVE'|'INACTIVE';product_count:number;created_at:string;updated_at:string};
export type User = {id:string; name:string; email:string; role:'ADMIN'|'CUSTOMER'};
export type EquipmentType = {stock_count?:number; id:string; name:string; description:string; category_id?:string; brand?:string; specifications?:Record<string,string>; image_url:string; daily_rate:number; damaged_rate?:number; lost_rate?:number; active:boolean};
export type Unit = {id:string; type_id:string; code:string; condition:string; active:boolean; custody_order:string|null};
export type Allocation = {unit_id:string; type_id:string; code:string};
export type Rental = {delivery_address?:string|null;shipping_fee?:number;rental_total?:number;workflow_version:string;handover_at:string|null;returned_at:string|null;estimated_overdue:number;overdue_seconds:number;overdue_amount:number;compensation_amount:number;id:string; status:string; start_at:string; end_at:string; total:number; daily_total:number; refund_status:string|null; payment_url:string|null; created_at:string; operations?:Operation[]; items:{type_id:string;name:string;quantity:number;daily_rate:number;allocations?:Allocation[]}[]; extensions:{id:string;new_end:string;amount:number;status:string;payment_url:string|null}[]; customer?:User; records?:{kind:string;detail:Record<string,unknown>;created_at:string}[]};
export type Operation = {operation_id:string;order_id:string|null;kind:string;state:string;step:string;error:string|null;result:{url?:string;id?:string}};
export type Debt = {id:string;order_id:string;kind:string;amount:number;status:string;detail?:Record<string,unknown>};
export type Receipt = {id:string;created_at:string;snapshot:{customer:string;amount:number;kind:string;payment_id:string}};

import {token} from './session';
import {HttpError,rejectExpiredSession} from './http-errors';
export {token} from './session';
export async function authenticatedFetch(service:string,path:string,options:RequestInit={}):Promise<Response>{
  const headers = new Headers(options.headers);
  if(!(options.body instanceof FormData) && options.body) headers.set('Content-Type','application/json');
  headers.set('X-Request-ID',crypto.randomUUID());
  if(typeof options.body==='string')try{const id=JSON.parse(options.body).operation_id;if(typeof id==='string')headers.set('X-Operation-ID',id);}catch{/* Non-JSON request. */}
  const sentToken=token();
  if(sentToken) headers.set('Authorization',`Bearer ${sentToken}`);
  const response = await fetch(`/api/${service}${path}`,{...options,headers,cache:'no-store'});
  if(!response.ok){
    const data = await response.json().catch(()=>({detail:`HTTP ${response.status}`}));
    const message = typeof data.detail==='string'? data.detail : Array.isArray(data.detail)? data.detail.map((e:{msg:string})=>e.msg).join('; '):'Không thể thực hiện thao tác';
    rejectExpiredSession(response.status,sentToken);
    throw new HttpError(message,response.status,data.detail);
  }
  return response;
}
export async function api<T>(service:string,path:string,options:RequestInit={}):Promise<T>{return (await authenticatedFetch(service,path,options)).json();}
export function post<T>(service:string,path:string,body:unknown){return api<T>(service,path,{method:'POST',body:JSON.stringify(body)});}
export const operationId = () => crypto.randomUUID();
export const money = (value:number) => new Intl.NumberFormat('vi-VN',{style:'currency',currency:'VND',maximumFractionDigits:0}).format(value);
export const date = (value:string) => new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short',timeZone:'Asia/Ho_Chi_Minh'}).format(new Date(value));
export const statusLabels:Record<string,string> = {RESERVING:'Đang đặt trước',PENDING_PAYMENT:'Lịch sử: chờ thanh toán',CONFIRMED:'Đã xác nhận',HANDED_OVER:'Đang thuê',RETURNED:'Đã trả',CANCELLED:'Đã hủy',CANCEL_PENDING:'Đang hủy',HANDOVER_PENDING:'Đang bàn giao',RETURN_PENDING:'Đang nhận trả',REPLACE_PENDING:'Đang thay thế',EXPIRED:'Hết thời gian giữ chỗ',FAILED:'Không thành công',AWAITING_BANK_INFO:'Chờ thông tin nhận tiền',NEEDS_REVIEW:'Đang xác minh',REFUND_PENDING:'Chờ hoàn tiền',REFUNDED:'Đã hoàn tiền',PAID:'Đã thanh toán',UNPAID:'Chưa thanh toán',PENDING:'Đang xử lý',COMPLETED:'Hoàn tất',UNKNOWN:'Đang đối soát',PROCESSING:'Đang xử lý hoàn tiền',NORMAL:'Bình thường',DAMAGED:'Hỏng',LOST:'Mất',MAINTENANCE:'Bảo trì',RENTAL:'Tiền thuê',EXTENSION:'Gia hạn',DEBT:'Công nợ',LATE_FEE:'Phí quá hạn'};
export async function download(path:string,filename:string){
  const response=await authenticatedFetch('rental',path);
  if(!response.ok) throw new Error('Không tải được tài liệu');
  const url=URL.createObjectURL(await response.blob()); const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export async function waitOperation(id:string,owner?:string):Promise<Operation>{
  for(let i=0;i<20;i++){
    const op=await api<Operation>('rental',`/operations/${id}`);
    if(owner)window.dispatchEvent(new CustomEvent('echo-rent:operation-updated',{detail:{owner,operation:op}}));
    if(op.state==='FAILED') throw new Error(op.error||'Thao tác không thành công');
    if(op.state==='COMPLETED') return op;
    await new Promise(r=>setTimeout(r,1000));
  }
  throw new Error('Thao tác đã được lưu và đang tiếp tục xử lý. Xem trạng thái trong danh sách đơn.');
}
