import {businessInstant,businessCalendar,businessMillis} from './business-time';
import {useEffect,useRef,useState} from 'react';

const times=Array.from({length:28},(_,index)=>`${String(8+Math.floor(index/2)).padStart(2,'0')}:${index%2?'30':'00'}`);
export function isRentalSlot(value:string){
 return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)&&times.includes(value.slice(11))&&(()=>{try{return Number.isFinite(businessInstant(value).getTime());}catch{return false;}})();
}
function parts(value:string){return {day:value.slice(0,10),time:times.includes(value.slice(11,16))?value.slice(11,16):''};}

export function nextRentalSlot(instant:number){
 let rounded=Math.ceil(instant/1800000)*1800000;
 for(;;rounded+=1800000){const value=businessCalendar(new Date(rounded));if(isRentalSlot(value))return value;}
}
export function rentalBounds(now=Date.now()){return nextRentalSlot(now+3600000);}
export function normalizeRentalWindow(start:string,end:string,now=Date.now()){
 const minimum=rentalBounds(now);
 const nextStart=isRentalSlot(start)&&start>=minimum?start:minimum;
 const minimumEnd=nextRentalSlot(businessMillis(nextStart)+86400000);
 return {start:nextStart,end:isRentalSlot(end)&&end>=minimumEnd?end:minimumEnd};
}

export function RentalDateTime({label,dateLabel,timeLabel,value,onChange,describedBy,disabled=false,min=''}:{label:string;dateLabel:string;timeLabel:string;value:string;onChange:(value:string)=>void;describedBy?:string;disabled?:boolean;min?:string}){
 const [selection,setSelection]=useState(()=>parts(value));
 const emitted=useRef(value);
 useEffect(()=>{if(value!==emitted.current){setSelection(parts(value));emitted.current=value;}},[value]);
 function update(next:{day:string;time:string}){
  if(next.day&&min&&next.day<min.slice(0,10))return;
  if(next.day&&next.time&&min&&`${next.day}T${next.time}`<min)next={...next,time:times.find(time=>`${next.day}T${time}`>=min)||''};
  setSelection(next);
  const result=next.day&&next.time?`${next.day}T${next.time}`:'';
  emitted.current=result;onChange(result);
 }
 return <fieldset className="rental-date-time" disabled={disabled}><legend>{label}</legend><div className="rental-date-time-fields"><input required type="date" min={min.slice(0,10)||undefined} aria-label={dateLabel} aria-describedby={describedBy} value={selection.day} onInput={e=>update({...selection,day:e.currentTarget.value})} onChange={e=>update({...selection,day:e.target.value})}/><select required aria-label={timeLabel} aria-describedby={describedBy} value={selection.time} onChange={e=>update({...selection,time:e.target.value})}><option value="">Chọn giờ</option>{times.map(time=><option key={time} value={time} disabled={Boolean(min&&selection.day&&`${selection.day}T${time}`<min)}>{time}</option>)}</select></div></fieldset>;
}
