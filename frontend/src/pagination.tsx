import {useCallback,useEffect,useMemo,useState} from 'react';
import {api} from './api';
import {useApp} from './context';
export type Page<T>={items:T[];page:number;page_size:number;total:number;total_pages:number;outstanding?:number;pending_count?:number};
export function PriceSort({params,change}:{params:Record<string,string>;change:(name:string,value:string)=>void}){
 return <label className="price-sort">Sắp xếp giá<select aria-label="Sắp xếp giá" value={params.sort_by==='daily_rate'?params.sort_order||'asc':''} onChange={e=>{change('sort_by',e.target.value?'daily_rate':'name');change('sort_order',e.target.value||'asc');}}><option value="">Mặc định</option><option value="asc">Giá thấp đến cao</option><option value="desc">Giá cao đến thấp</option></select></label>;
}
export function pageData<T>(data:Page<T>|T[]):Page<T>{return Array.isArray(data)?{items:data,page:1,page_size:20,total:data.length,total_pages:1}:data;}
export function usePage<T>(service:string,path:string,initial:Record<string,string>={},poll=0,enabled=true){
 const {user}=useApp();const key=`echo-rent:list:${user?.id}:${service}:${path}:${initial.customer_id||''}`;
 const defaults=useMemo(()=>{try{const saved=JSON.parse(localStorage.getItem(key)||'{}');return {...initial,...Object.fromEntries(Object.entries(saved||{}).filter(([,v])=>typeof v==='string'&&v!==''))} as Record<string,string>;}catch{return initial;}},[key]);
 const [state,setState]=useState({key,params:defaults});
 const params=state.key===key?state.params:defaults;
 const setParams=(update:(p:Record<string,string>)=>Record<string,string>)=>setState(previous=>({key,params:update(previous.key===key?previous.params:defaults)}));
 useEffect(()=>{setState(previous=>previous.key===key?previous:{key,params:defaults});},[key,defaults]);
 const [dataKey,setDataKey]=useState(key);
 const [data,setData]=useState<Page<T>>({items:[],page:1,page_size:20,total:0,total_pages:0}),[error,setError]=useState(''),[loading,setLoading]=useState(true),[revision,setRevision]=useState(0);
 const serialized=JSON.stringify(params);
 const reload=useCallback(()=>setRevision(n=>n+1),[]);
 useEffect(()=>{try{localStorage.setItem(key,serialized);}catch{/* Keep filters in memory. */}},[key,serialized]);
 useEffect(()=>{if(!enabled)return;let active=true;const controller=new AbortController();setLoading(true);const query=new URLSearchParams(Object.fromEntries(Object.entries(params).filter(([,v])=>v!=='')));if(initial.customer_id)query.set('customer_id',initial.customer_id);if(!query.has('page'))query.set('page','1');if(!query.has('page_size'))query.set('page_size','20');
 api<Page<T>|T[]>(service,`${path}?${query}`,{signal:controller.signal}).then(value=>{if(active){const result=pageData(value);if(result.total_pages&&result.page>result.total_pages){setParams(p=>({...p,page:String(result.total_pages)}));return;}setData(result);setDataKey(key);setError('');}}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;controller.abort();};},[key,service,path,serialized,revision,enabled]);
 useEffect(()=>{if(!poll)return;const timer=setInterval(reload,poll);return()=>clearInterval(timer);},[poll,reload]);
 const change=(name:string,value:string)=>setParams(p=>{const next:Record<string,string>={...p,page:'1'};if(value)next[name]=value;else delete next[name];return next;});
 return {data:dataKey===key?data:{items:[],page:1,page_size:20,total:0,total_pages:0},rows:dataKey===key?data.items:[],error:dataKey===key?error:'',loading,params,change,reload,setPage:(page:number)=>setParams(p=>({...p,page:String(page)}))};
}
export function Pagination({data,onPage,onSize,loading=false}:{data:Page<unknown>;onPage:(n:number)=>void;onSize?:(n:number)=>void;loading?:boolean}){return <div className="pagination" aria-label="Phân trang"><span>{data.total} kết quả · Trang {data.page}/{Math.max(1,data.total_pages)}</span>{onSize&&<select aria-label="Số kết quả mỗi trang" value={data.page_size} onChange={e=>onSize(Number(e.target.value))}>{[20,50,100].map(n=><option key={n} value={n}>{n} / trang</option>)}</select>}<button disabled={loading||data.page<=1} onClick={()=>onPage(data.page-1)}>Trước</button><button disabled={loading||data.page>=data.total_pages} onClick={()=>onPage(data.page+1)}>Sau</button></div>;}
export function ListSearch({value,onChange}:{value:string;onChange:(v:string)=>void}){return <label className="list-search">Tìm kiếm<input type="search" value={value} onChange={e=>onChange(e.target.value)} placeholder="Tìm kiếm…"/></label>;}
export function ListSort({params,change,options}:{params:Record<string,string>;change:(name:string,value:string)=>void;options:[string,string][]}){return <div className="list-filters"><label>Sắp xếp<select value={params.sort_by||options[0][0]} onChange={e=>change('sort_by',e.target.value)}>{options.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label><label>Thứ tự<select value={params.sort_order||'desc'} onChange={e=>change('sort_order',e.target.value)}><option value="desc">Giảm dần</option><option value="asc">Tăng dần</option></select></label></div>;}
