// Calendar selections always denote Vietnam business time, never the device timezone.
export const BUSINESS_TIME_ZONE='Asia/Ho_Chi_Minh';
export function businessInstant(value:string){
 if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value))throw new Error('Chọn đủ ngày và giờ.');
 const instant=new Date(`${value}:00+07:00`);
 if(!Number.isFinite(instant.getTime()))throw new Error('Ngày giờ không hợp lệ.');
 return instant;
}
export const businessIso=(value:string)=>businessInstant(value).toISOString();
export const businessMillis=(value:string)=>businessInstant(value).getTime();
export function businessCalendar(value:string|Date){
 const parts=new Intl.DateTimeFormat('sv-SE',{timeZone:BUSINESS_TIME_ZONE,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(value));
 const p=Object.fromEntries(parts.map(part=>[part.type,part.value]));
 return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}
export function businessDays(start:string,end:string){return Math.max(1,Math.ceil((businessMillis(end)-businessMillis(start))/86400000));}
