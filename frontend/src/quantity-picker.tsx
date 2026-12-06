import {Minus,Plus} from 'lucide-react';

export function QuantityPicker({value,max,onChange,label,disabled=false,invalid=false,describedBy}:{value:string;max:number;onChange:(value:string)=>void;label:string;disabled?:boolean;invalid?:boolean;describedBy?:string}){
 const number=Number(value),whole=Boolean(value.trim())&&Number.isInteger(number)&&number>=1;
 const unavailable=disabled||max<1;
 return <div className="quantity-picker" role="group" aria-label={`Điều chỉnh ${label.toLowerCase()}`}>
  <button type="button" aria-label={`Giảm ${label.toLowerCase()}`} disabled={unavailable||!whole||number<=1} onClick={()=>{if(!unavailable&&whole&&number>1)onChange(String(number-1));}}><Minus size={17} aria-hidden="true"/></button>
  <input type="number" inputMode="numeric" min={1} max={max} step={1} value={value} disabled={unavailable} aria-label={label} aria-invalid={invalid} aria-describedby={describedBy} onChange={e=>onChange(e.target.value)} onKeyDown={e=>{if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();if(!unavailable&&whole){if(e.key==='ArrowUp'&&number<max)onChange(String(number+1));if(e.key==='ArrowDown'&&number>1)onChange(String(number-1));}}}}/>
  <button type="button" aria-label={`Tăng ${label.toLowerCase()}`} disabled={unavailable||!whole||number>=max} onClick={()=>{if(!unavailable&&whole&&number<max)onChange(String(number+1));}}><Plus size={17} aria-hidden="true"/></button>
 </div>;
}
