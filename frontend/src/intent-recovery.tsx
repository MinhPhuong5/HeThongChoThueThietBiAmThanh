import {useEffect,useState} from 'react';
import {Link} from 'react-router-dom';
import {useApp} from './context';
import {listIntents,reconcileIntent,resendIntent,type Intent} from './intents';
import {ErrorBox} from './components';

const labels:Record<string,string>={BOOKING:'Tạo đơn thuê',EXTEND:'Gia hạn',CANCEL:'Hủy đơn',HANDOVER:'Bàn giao',REPLACE:'Thay thiết bị',RETURN:'Trả thiết bị'};
export function IntentRecovery(){
 const {user}=useApp();const [rows,setRows]=useState<Intent[]>([]),[error,setError]=useState(''),[busy,setBusy]=useState('');
 useEffect(()=>{
  if(!user)return;let alive=true;
  const read=()=>{if(alive)setRows(listIntents(user.id).filter(i=>i.state==='UNCERTAIN'||i.state==='PENDING'));};
  const check=async()=>{for(const item of listIntents(user.id).filter(i=>i.state==='UNCERTAIN'||i.state==='PENDING')){try{await reconcileIntent(user.id,item.id);}catch{/* Retain intent and credentials on temporary network errors. */}}read();};
  read();void check();const timer=setInterval(()=>void check(),5000);window.addEventListener('echo-rent:intents-changed',read);
  return()=>{alive=false;clearInterval(timer);window.removeEventListener('echo-rent:intents-changed',read);};
 },[user?.id]);
 if(!user||!rows.length)return null;
 async function act(item:Intent,resend:boolean){if(!user)return;setBusy(item.id);setError('');try{const op=resend?await resendIntent(user.id,item.id):await reconcileIntent(user.id,item.id);if(!op)setError('Chưa tìm thấy yêu cầu trên server. Có thể gửi lại đúng yêu cầu đã lưu.');}catch(e){setError((e as Error).message);}finally{setBusy('');}}
 return <section className="intent-recovery" aria-label="Yêu cầu đang xử lý"><strong>Yêu cầu đang xử lý</strong>{rows.map(item=><div className="intent-row" key={item.id}><span>{labels[item.kind]||'Thao tác'} · {item.state==='UNCERTAIN'?'Đang xác minh':'Đang xử lý'}</span><button disabled={Boolean(busy)} onClick={()=>void act(item,false)}>Kiểm tra</button>{item.state==='UNCERTAIN'&&<button disabled={Boolean(busy)} onClick={()=>void act(item,true)}>Gửi lại yêu cầu đã lưu</button>}{item.operation?.order_id&&<Link to="/rentals">Xem đơn</Link>}</div>)}<ErrorBox message={error}/></section>;
}
