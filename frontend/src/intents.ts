import {api,post,token,type Operation} from './api';
import {HttpError} from './http-errors';

export type Intent={id:string;owner:string;kind:string;target:string;path:string;payload:Record<string,unknown>;state:'UNCERTAIN'|'PENDING'|'COMPLETED'|'FAILED'|'REJECTED';acknowledged?:boolean;cart_pending?:boolean;started_at:string;updated_at:string;error?:string;operation?:Operation};
const key=(owner:string)=>`echo-rent:intents:${owner}`;
const memory=new Map<string,Intent[]>();
const flights=new Map<string,Promise<Operation>>();
const active=(i:Intent)=>i.state==='UNCERTAIN'||i.state==='PENDING';
function canonical(value:unknown):string{
 if(Array.isArray(value))return '['+value.map(canonical).join(',')+']';
 if(value&&typeof value==='object')return '{'+Object.entries(value).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>JSON.stringify(k)+':'+canonical(v)).join(',')+'}';
 return JSON.stringify(value);
}
export function sameBusinessPayload(kind:string,left:Record<string,unknown>,right:Record<string,unknown>){
 if(kind!=='BOOKING')return canonical(left)===canonical(right);
 const terms=(body:Record<string,unknown>)=>({delivery_address:String(body.delivery_address||'').trim(),start_at:body.start_at,end_at:body.end_at,items:[...((body.items||[]) as {type_id:string;quantity:number}[])].sort((a,b)=>a.type_id.localeCompare(b.type_id))});
 return canonical(terms(left))===canonical(terms(right));
}
export function listIntents(owner:string){
 try{const rows=JSON.parse(localStorage.getItem(key(owner))||'null');if(Array.isArray(rows))return rows.filter((i:Intent)=>i.owner===owner&&typeof i.id==='string'&&i.payload&&typeof i.path==='string'&&i.path.startsWith('/')&&!i.path.startsWith('//')) as Intent[];}catch{/* Use in-memory recovery if storage is disabled. */}
 return memory.get(owner)||[];
}
function save(intent:Intent){
 const rows=listIntents(intent.owner).filter(i=>i.id!==intent.id);rows.push({...intent,updated_at:new Date().toISOString()});
 memory.set(intent.owner,rows);
 try{localStorage.setItem(key(intent.owner),JSON.stringify(rows));}catch{/* Keep stable IDs at least for the lifetime of this page. */}
 window.dispatchEvent(new CustomEvent('echo-rent:intents-changed'));
}
function current(intent:Intent){return listIntents(intent.owner).find(i=>i.id===intent.id)||intent;}
function ensureSession(credential:ReturnType<typeof token>){if(token()!==credential)throw new Error('Phiên đăng nhập đã thay đổi. Vui lòng kiểm tra yêu cầu trong tài khoản ban đầu.');}
function recordOperation(intent:Intent,operation:Operation){
 const latest=current(intent);
 if((latest.state==='COMPLETED'||latest.state==='FAILED')&&operation.state!=='COMPLETED'&&operation.state!=='FAILED')return latest.operation||operation;
 save({...latest,operation,state:operation.state==='COMPLETED'?'COMPLETED':operation.state==='FAILED'?'FAILED':'PENDING',cart_pending:operation.state==='FAILED'?false:latest.cart_pending,error:operation.error||undefined});
 return operation;
}
export async function reconcileIntent(owner:string,id:string){
 const intent=listIntents(owner).find(i=>i.id===id);if(!intent)throw new Error('Không tìm thấy yêu cầu của tài khoản này.');
 try{
  const operation=await api<Operation>('rental',`/operations/${id}`);
  return recordOperation(intent,operation);
 }catch(error){if(error instanceof HttpError&&error.status===404)return null;throw error;}
}
async function send(intent:Intent,credential:ReturnType<typeof token>){
 ensureSession(credential);
 save({...intent,state:'UNCERTAIN',error:undefined});
 try{
  const operation=await post<Operation>('rental',intent.path,{...intent.payload,operation_id:intent.id});
  const result=recordOperation(intent,operation);
  ensureSession(credential);return result;
 }catch(error){
  const definite=error instanceof HttpError&&error.status>=400&&error.status<500&&error.status!==401&&error.status!==408&&error.status!==429;
  const latest=current(intent);if(latest.state!=='COMPLETED'&&latest.state!=='FAILED')save({...latest,state:definite?'REJECTED':'UNCERTAIN',error:(error as Error).message});
  throw error;
 }
}
export function executeIntent(owner:string,kind:string,target:string,path:string,payload:Record<string,unknown>):Promise<Operation>{
 const credential=token();
 const scope=`${owner}:${target}`;
 if(flights.has(scope))return flights.get(scope)!;
 const flight=(async()=>{
  const unresolved=listIntents(owner).filter(i=>i.target===target&&(active(i)||(i.state==='COMPLETED'&&(!i.acknowledged||i.cart_pending))));
  for(const existing of unresolved){
   const operation=await reconcileIntent(owner,existing.id);
   ensureSession(credential);
   if(operation?.state==='FAILED')continue;
   if(operation?.state==='COMPLETED'&&existing.kind!==kind){acknowledgeIntent(owner,existing.id);continue;}
   if(existing.kind!==kind||existing.path!==path||!sameBusinessPayload(kind,existing.payload,payload))throw new Error('Kiểm tra kết quả yêu cầu trước khi thay đổi hoặc gửi yêu cầu mới.');
   if(operation)return operation;
   return send(existing,credential);
  }
  const now=new Date().toISOString();
  const intent:Intent={id:crypto.randomUUID(),owner,kind,target,path,payload:JSON.parse(JSON.stringify(payload)),state:'UNCERTAIN',acknowledged:false,started_at:now,updated_at:now};
  return send(intent,credential);
 })().finally(()=>flights.delete(scope));
 flights.set(scope,flight);return flight;
}
export async function resendIntent(owner:string,id:string){
 const credential=token();
 const existing=listIntents(owner).find(i=>i.id===id&&active(i));if(!existing)throw new Error('Yêu cầu không còn chờ xử lý.');
 const operation=await reconcileIntent(owner,id);
 ensureSession(credential);
 if(operation)return operation;
 return executeIntent(owner,existing.kind,existing.target,existing.path,existing.payload);
}
export function noteOperation(owner:string,operation:Operation){
 const existing=listIntents(owner).find(i=>i.id===operation.operation_id);
 if(existing)recordOperation(existing,operation);
}
export function acknowledgeIntent(owner:string,id:string,retainCart=false){const intent=listIntents(owner).find(i=>i.id===id);if(intent)save({...intent,acknowledged:true,cart_pending:retainCart});}

window.addEventListener('echo-rent:operation-updated',event=>{const {owner,operation}=(event as CustomEvent).detail;noteOperation(owner,operation);});
