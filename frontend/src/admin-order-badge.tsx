import {useEffect,useState} from 'react';
import {api} from './api';

export function AdminOrderBadge(){
 const [count,setCount]=useState(0);
 useEffect(()=>{
  let active=true,pending=false;const controller=new AbortController();
  async function refresh(){
   if(pending)return;pending=true;
   try{const result=await api<{total:number}>('rental','/rentals?status=CONFIRMED&page=1&page_size=1',{signal:controller.signal});if(active)setCount(Number.isInteger(result.total)?Math.max(0,result.total):0);}
   catch{/* Retain the last confirmed count during a temporary connection failure. */}
   finally{pending=false;}
  }
  const update=()=>{void refresh();};update();const timer=setInterval(update,5000);
  window.addEventListener('focus',update);window.addEventListener('echo-rent:orders-changed',update);
  return()=>{active=false;controller.abort();clearInterval(timer);window.removeEventListener('focus',update);window.removeEventListener('echo-rent:orders-changed',update);};
 },[]);
 return count>0?<span className="admin-order-count" aria-label={`${count} đơn chờ bàn giao`} title={`${count} đơn chờ bàn giao`}>{count>99?'99+':count}</span>:null;
}
