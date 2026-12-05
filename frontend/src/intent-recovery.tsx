import {useEffect,useState} from 'react';
import {Link,useNavigate} from 'react-router-dom';
import {useApp} from './context';
import {listIntents,reconcileIntent,resendIntent,acknowledgeIntent,sameBusinessPayload,type Intent} from './intents';
import {ErrorBox} from './components';
import {businessIso} from './business-time';

const labels:Record<string,string>={BOOKING:'Tạo đơn thuê',EXTEND:'Gia hạn',CANCEL:'Hủy đơn',HANDOVER:'Bàn giao',REPLACE:'Thay thiết bị',RETURN:'Trả thiết bị'};
export function IntentRecovery(){
 const {user,cart,setCart,rentalWindow}=useApp();const navigate=useNavigate();const [rows,setRows]=useState<Intent[]>([]),[error,setError]=useState(''),[busy,setBusy]=useState('');
 function matchesCart(item:Intent){try{return item.kind==='BOOKING'&&Boolean(cart.length&&rentalWindow?.start&&rentalWindow?.end)&&sameBusinessPayload('BOOKING',item.payload,{delivery_address:rentalWindow?.deliveryAddress||'',items:cart.map(i=>({type_id:i.type.id,quantity:i.quantity})),start_at:businessIso(rentalWindow!.start),end_at:businessIso(rentalWindow!.end)});}catch{return false;}}
 useEffect(()=>{
  if(!user)return;let alive=true;
  const read=()=>{if(alive)setRows(listIntents(user.id).filter(i=>i.state==='UNCERTAIN'||i.state==='PENDING'||(i.state==='COMPLETED'&&(!i.acknowledged||i.cart_pending))));};
  const check=async()=>{for(const item of listIntents(user.id).filter(i=>i.state==='UNCERTAIN'||i.state==='PENDING')){try{await reconcileIntent(user.id,item.id);}catch{/* Retain intent and credentials on temporary network errors. */}}read();};
  read();void check();const timer=setInterval(()=>void check(),5000);window.addEventListener('echo-rent:intents-changed',read);
  return()=>{alive=false;clearInterval(timer);window.removeEventListener('echo-rent:intents-changed',read);};
 },[user?.id]);
 useEffect(()=>{if(!user)return;const completed=rows.find(i=>i.state==='COMPLETED'&&(!i.acknowledged||i.cart_pending)&&matchesCart(i));if(completed){acknowledgeIntent(user.id,completed.id);setCart([]);if(!completed.acknowledged)navigate(`/rentals?operation=${completed.id}`);}},[rows,cart,rentalWindow?.start,rentalWindow?.end,rentalWindow?.deliveryAddress,user?.id]);
 if(!user||!rows.length)return null;
 async function act(item:Intent,resend:boolean){if(!user)return;setBusy(item.id);setError('');try{const op=resend?await resendIntent(user.id,item.id):await reconcileIntent(user.id,item.id);if(!op)setError('Chưa tìm thấy yêu cầu trên server. Có thể gửi lại đúng yêu cầu đã lưu.');}catch(e){setError((e as Error).message);}finally{setBusy('');}}
 function acknowledge(item:Intent){if(!user)return;if(matchesCart(item))setCart([]);acknowledgeIntent(user.id,item.id);}
 return <section className="intent-recovery" aria-label="Yêu cầu đang xử lý"><strong>Kết quả yêu cầu</strong>{rows.map(item=><div className="intent-row" key={item.id}><span>{labels[item.kind]||'Thao tác'} · {item.state==='COMPLETED'?'Đã hoàn tất':item.state==='UNCERTAIN'?'Đang xác minh':'Đang xử lý'}</span>{item.state!=='COMPLETED'&&<button disabled={Boolean(busy)} onClick={()=>void act(item,false)}>Kiểm tra</button>}{item.state==='UNCERTAIN'&&<button disabled={Boolean(busy)} onClick={()=>void act(item,true)}>Gửi lại yêu cầu đã lưu</button>}{item.operation?.order_id&&<Link to="/rentals" onClick={()=>{if(item.state==='COMPLETED')acknowledge(item);}}>Xem đơn</Link>}{item.state==='COMPLETED'&&<button onClick={()=>acknowledge(item)}>Đã xem kết quả</button>}</div>)}<ErrorBox message={error}/></section>;
}
