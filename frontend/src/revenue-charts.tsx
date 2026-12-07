import {useEffect,useRef,useState} from 'react';
import {money} from './api';
import {Empty} from './components';

type Amounts={shipping?:number;rental:number;overdue:number;compensation:number;total:number};
type Period=Amounts & {period:string};
const series=[
 {key:'rental',name:'Tiền thuê',color:'#07856e'},
 {key:'overdue',name:'Quá hạn',color:'#69bdb0'},
 {key:'compensation',name:'Bồi thường',color:'#e9b45c'},
 {key:'shipping',name:'Giao hàng',color:'#789bc6'},
] as const;

function compact(value:number){
 const unit=value>=1e9?1e9:value>=1e6?1e6:value>=1e3?1e3:1;
 return new Intl.NumberFormat('vi-VN',{maximumFractionDigits:1}).format(value/unit)+(unit===1e9?' tỷ':unit===1e6?' tr':unit===1e3?' k':'');
}
function periodLabel(value:string,grain:string){
 const [year,month,day]=value.slice(0,10).split('-');
 return grain==='year'?year:grain==='quarter'?`Q${Math.ceil(Number(month)/3)}/${year}`:grain==='month'?`${month}/${year}`:`${day}/${month}`;
}

export function RevenueTimeline({periods,grain}:{periods:Period[];grain:string}){
 const container=useRef<HTMLDivElement>(null);
 const [width,setWidth]=useState(680),[selected,setSelected]=useState<number|null>(null);
 useEffect(()=>{
  const node=container.current;if(!node||typeof ResizeObserver==='undefined')return;
  const observer=new ResizeObserver(([entry])=>setWidth(Math.max(180,entry.contentRect.width)));
  observer.observe(node);return()=>observer.disconnect();
 },[]);
 useEffect(()=>setSelected(null),[periods,grain]);
 const height=260,left=48,right=12,top=16,bottom=36,plotHeight=height-top-bottom,plotWidth=width-left-right;
 const peak=Math.max(4,...periods.map(p=>p.total));
 const magnitude=10**Math.floor(Math.log10(peak/4));
 const ceiling=Math.ceil(peak/4/magnitude)*magnitude*4;
 const step=plotWidth/Math.max(1,periods.length),barWidth=Math.min(32,step*.64);
 const tickEvery=Math.max(1,Math.ceil(periods.length/Math.max(2,Math.floor(plotWidth/72))));
 const active=selected===null?null:periods[selected];
 return <section className="panel revenue-timeline"><h2>Doanh thu theo thời gian</h2><div ref={container} className="revenue-plot" onMouseLeave={()=>setSelected(null)}>
  {periods.length?<><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Biểu đồ doanh thu theo thời gian">
   {[0,1,2,3,4].map(i=>{const y=top+plotHeight*(1-i/4);return <g key={i}><line x1={left} x2={width-right} y1={y} y2={y} className="revenue-gridline"/><text x={left-10} y={y+4} textAnchor="end" className="revenue-axis">{compact(ceiling*i/4)}</text></g>;})}
   {periods.map((p,i)=>{const x=left+step*(i+.5);let accumulated=0;return <g key={p.period} tabIndex={0} aria-label={`${periodLabel(p.period,grain)}: ${money(p.total)}`} onFocus={()=>setSelected(i)} onBlur={()=>setSelected(null)} onMouseEnter={()=>setSelected(i)} className="revenue-column">
    <rect x={x-step/2} y={top} width={step} height={plotHeight} fill="transparent"/>
    {selected===i&&<rect x={x-step/2} y={top} width={step} height={plotHeight} fill="#07856e" opacity=".05"/>}
    {series.map(s=>{const h=(p[s.key]??0)/ceiling*plotHeight;accumulated+=h;return <rect key={s.key} x={x-barWidth/2} y={height-bottom-accumulated} width={barWidth} height={h} fill={s.color}/>;})}
    {(i%tickEvery===0||i===periods.length-1&&periods.length-1-Math.floor((periods.length-1)/tickEvery)*tickEvery>=tickEvery*.65)&&<text x={x} y={height-12} textAnchor={i===0?'start':i===periods.length-1?'end':'middle'} className="revenue-axis">{periodLabel(p.period,grain)}</text>}
   </g>;})}
  </svg>{active&&<div className="revenue-tooltip" role="tooltip" style={{left:Math.max(0,Math.min(width-200,left+step*((selected??0)+.5)-100))}}><strong>{periodLabel(active.period,grain)}<span>{money(active.total)}</span></strong>{series.map(s=><div key={s.key}><span><i style={{background:s.color}}/>{s.name}</span><b>{money(active[s.key]??0)}</b></div>)}</div>}</>:<Empty>Chưa có doanh thu trong khoảng này</Empty>}
 </div><div className="revenue-legend">{series.map(s=><span key={s.key}><i style={{background:s.color}}/>{s.name}</span>)}</div></section>;
}

export function RevenueComposition({amounts}:{amounts:Amounts}){
 const total=series.reduce((sum,s)=>sum+(amounts[s.key]??0),0);let offset=0;
 return <section className="panel revenue-composition"><h2>Cơ cấu ghi nhận</h2><div className="revenue-donut"><svg viewBox="0 0 200 200" role="img" aria-label="Cơ cấu tiền thuê, giao hàng, quá hạn và bồi thường"><circle cx="100" cy="100" r="76" fill="none" stroke="#eef3f5" strokeWidth="22"/>{series.map(s=>{const percent=total?(amounts[s.key]??0)/total*100:0;const start=offset;offset+=percent;return <circle key={s.key} cx="100" cy="100" r="76" fill="none" stroke={s.color} strokeWidth="22" pathLength="100" strokeDasharray={`${percent} ${100-percent}`} strokeDashoffset={-start} transform="rotate(-90 100 100)"/>;})}</svg><div className="revenue-donut-total"><small>Tổng ghi nhận</small><strong title={money(total)}>{compact(total)} VND</strong></div></div><div className="revenue-breakdown">{series.map(s=><div key={s.key}><span><i style={{background:s.color}}/>{s.name}</span><strong>{money(amounts[s.key]??0)}</strong><small>{new Intl.NumberFormat('vi-VN',{maximumFractionDigits:1}).format(total?(amounts[s.key]??0)/total*100:0)}%</small></div>)}</div></section>;
}
