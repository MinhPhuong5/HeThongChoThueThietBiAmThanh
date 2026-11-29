import {businessInstant} from './business-time';
import {useEffect,useRef,useState} from 'react';

const times=Array.from({length:28},(_,index)=>`${String(8+Math.floor(index/2)).padStart(2,'0')}:${index%2?'30':'00'}`);
export function isRentalSlot(value:string){
 return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)&&times.includes(value.slice(11))&&(()=>{try{return Number.isFinite(businessInstant(value).getTime());}catch{return false;}})();
}
function parts(value:string){return {day:value.slice(0,10),time:times.includes(value.slice(11,16))?value.slice(11,16):''};}

export function RentalDateTime({label,dateLabel,timeLabel,value,onChange,describedBy,disabled=false}:{label:string;dateLabel:string;timeLabel:string;value:string;onChange:(value:string)=>void;describedBy?:string;disabled?:boolean}){
 const [selection,setSelection]=useState(()=>parts(value));
 const emitted=useRef(value);
 useEffect(()=>{if(value!==emitted.current){setSelection(parts(value));emitted.current=value;}},[value]);
 function update(next:{day:string;time:string}){
  setSelection(next);
  const result=next.day&&next.time?`${next.day}T${next.time}`:'';
  emitted.current=result;onChange(result);
 }
 return <fieldset className="rental-date-time" disabled={disabled}><legend>{label}</legend><div className="rental-date-time-fields"><input required type="date" aria-label={dateLabel} aria-describedby={describedBy} value={selection.day} onInput={e=>update({...selection,day:e.currentTarget.value})} onChange={e=>update({...selection,day:e.target.value})}/><select required aria-label={timeLabel} aria-describedby={describedBy} value={selection.time} onChange={e=>update({...selection,time:e.target.value})}><option value="">Chọn giờ</option>{times.map(time=><option key={time} value={time}>{time}</option>)}</select></div></fieldset>;
}
