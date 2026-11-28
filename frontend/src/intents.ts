import {api,post,type Operation} from './api';
import {HttpError} from './http-errors';

export type Intent={id:string;owner:string;kind:string;target:string;path:string;payload:Record<string,unknown>;state:'UNCERTAIN'|'PENDING'|'COMPLETED'|'FAILED'|'REJECTED';started_at:string;updated_at:string;error?:string;operation?:Operation};
const key=(owner:string)=>`echo-rent:intents:${owner}`;
const memory=new Map<string,Intent[]>();
const flights=new Map<string,Promise<Operation>>();
const active=(i:Intent)=>i.state==='UNCERTAIN'||i.state==='PENDING';
function canonical(value:unknown):string{
 if(Array.isArray(value))return '['+value.map(canonical).join(',')+']';
 if(value&&typeof value==='object')return '{'+Object.entries(value).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>JSON.stringify(k)+':'+canonical(v)).join(',')+'}';
 return JSON.stringify(value);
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
export async function reconcileIntent(owner:string,id:string){
 const intent=listIntents(owner).find(i=>i.id===id);if(!intent)throw new Error('Không tìm thấy yêu cầu của tài khoản này.');
 try{
  const operation=await api<Operation>('rental',`/operations/${id}`);
  save({...intent,operation,state:operation.state==='COMPLETED'?'COMPLETED':operation.state==='FAILED'?'FAILED':'PENDING',error:operation.error||undefined});
  return operation;
 }catch(error){if(error instanceof HttpError&&error.status===404)return null;throw error;}
}
async function send(intent:Intent){
 save({...intent,state:'UNCERTAIN',error:undefined});
 try{
  const operation=await post<Operation>('rental',intent.path,{...intent.payload,operation_id:intent.id});
  save({...intent,operation,state:operation.state==='COMPLETED'?'COMPLETED':operation.state==='FAILED'?'FAILED':'PENDING'});
  return operation;
 }catch(error){
  const definite=error instanceof HttpError&&error.status>=400&&error.status<500&&error.status!==401&&error.status!==408&&error.status!==429;
  save({...intent,state:definite?'REJECTED':'UNCERTAIN',error:(error as Error).message});
  throw error;
 }
}
export function executeIntent(owner:string,kind:string,target:string,path:string,payload:Record<string,unknown>):Promise<Operation>{
 const scope=`${owner}:${target}`;
 if(flights.has(scope))return flights.get(scope)!;
 const flight=(async()=>{
  const unresolved=listIntents(owner).filter(i=>i.target===target&&active(i));
  for(const existing of unresolved){
   const operation=await reconcileIntent(owner,existing.id);
   if(operation&&operation.state!=='PENDING')continue;
   if(existing.kind!==kind||existing.path!==path||canonical(existing.payload)!==canonical(payload))throw new Error('Yêu cầu trước đang được xác minh. Kiểm tra trạng thái trước khi thay đổi hoặc gửi yêu cầu mới.');
   if(operation)return operation;
   return send(existing);
  }
  const now=new Date().toISOString();
  const intent:Intent={id:crypto.randomUUID(),owner,kind,target,path,payload:JSON.parse(JSON.stringify(payload)),state:'UNCERTAIN',started_at:now,updated_at:now};
  return send(intent);
 })().finally(()=>flights.delete(scope));
 flights.set(scope,flight);return flight;
}
export async function resendIntent(owner:string,id:string){
 const existing=listIntents(owner).find(i=>i.id===id&&active(i));if(!existing)throw new Error('Yêu cầu không còn chờ xử lý.');
 const operation=await reconcileIntent(owner,id);
 if(operation)return operation;
 return executeIntent(owner,existing.kind,existing.target,existing.path,existing.payload);
}
export function noteOperation(owner:string,operation:Operation){
 const existing=listIntents(owner).find(i=>i.id===operation.operation_id);
 if(existing)save({...existing,operation,state:operation.state==='COMPLETED'?'COMPLETED':operation.state==='FAILED'?'FAILED':'PENDING',error:operation.error||undefined});
}

window.addEventListener('echo-rent:operation-updated',event=>{const {owner,operation}=(event as CustomEvent).detail;noteOperation(owner,operation);});
