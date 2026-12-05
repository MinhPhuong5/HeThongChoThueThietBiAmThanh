import {usePage,Pagination} from './pagination';
import {businessIso,businessMillis,businessDays} from './business-time';
import {executeIntent,acknowledgeIntent} from './intents';
import {useCallback,useEffect,useRef,useState} from 'react';
import {Link,useNavigate} from 'react-router-dom';
import {AudioLines,Check,Headphones,Mic,Plus,Search,Speaker,Trash2} from 'lucide-react';
import {api,post,money,date,operationId,waitOperation,type Category,type EquipmentType,type Operation} from './api';
import {ErrorBox,Empty,Modal} from './components';
import {useApp} from './context';
import {readCatalogFilter,saveCatalogFilter} from './workspace-state';
import {RentalDateTime,isRentalSlot} from './rental-date-time';

export function EquipmentVisual({name}:{name:string}){const Icon=/micro|mic/i.test(name)?Mic:/tai nghe|headphone/i.test(name)?Headphones:/mixer|bàn trộn/i.test(name)?AudioLines:Speaker;return <div className="equipment-visual"><div className="visual-ring"/><Icon size={90} strokeWidth={1.3}/></div>;}
export function Catalog(){
 const {user}=useApp();
 const [savedFilter]=useState(()=>readCatalogFilter(user?.id));
 const [categories,setCategories]=useState<Category[]>([]),[categoryError,setCategoryError]=useState('');
 const listing=usePage<EquipmentType>('equipment','/catalog',{q:savedFilter.search,category_id:savedFilter.category});const types=listing.rows,error=listing.error||categoryError,loading=listing.loading;
 const [search,setSearch]=useState(savedFilter.search),[category,setCategory]=useState(savedFilter.category),[selected,setSelected]=useState<EquipmentType|null>(null),[quantity,setQuantity]=useState(1),[added,setAdded]=useState('');
 const {cart,setCart,rentalWindow}=useApp();
 const [available,setAvailable]=useState<Record<string,number>>({});
 useEffect(()=>{setAvailable({});if(!rentalWindow||!isRentalSlot(rentalWindow.start)||!isRentalSlot(rentalWindow.end)||rentalWindow.end<=rentalWindow.start)return;let active=true;Promise.all(types.map(async t=>{const params=new URLSearchParams({type_id:t.id,start_at:businessIso(rentalWindow.start),end_at:businessIso(rentalWindow.end)});const result=await api<{available:number}>('equipment',`/availability?${params}`);return [t.id,result.available] as const;})).then(rows=>{if(active)setAvailable(Object.fromEntries(rows));}).catch(()=>{if(active)setAvailable({});});return()=>{active=false;};},[types,rentalWindow?.start,rentalWindow?.end]);
 useEffect(()=>{saveCatalogFilter(user?.id,search,category);},[user?.id,search,category]);
 useEffect(()=>{api<Category[]>('equipment','/categories').then(setCategories).catch(e=>setCategoryError(e.message));},[]);
 function add(t:EquipmentType,q=1){setCart(cart.some(i=>i.type.id===t.id)?cart.map(i=>i.type.id===t.id?{...i,quantity:Math.min(100,i.quantity+q)}:i):[...cart,{type:t,quantity:q}]);setAdded(t.id);setTimeout(()=>setAdded(''),1600);}
 return <><div className="section-heading catalog-heading"><label className="search"><Search size={18} aria-hidden="true"/><input aria-label="Tìm thiết bị" placeholder="Tìm sản phẩm…" value={search} onChange={e=>(setSearch(e.target.value),listing.change('q',e.target.value))}/></label></div>
 <div className="category-bar" aria-label="Danh mục sản phẩm"><div className="category-list">{categories.map(item=><button key={item.id} className={category===item.id?'active':''} aria-pressed={category===item.id} onClick={()=>(setCategory(item.id),listing.change('category_id',item.id))}>{item.name}</button>)}</div><button className={!category?'active':''} aria-pressed={!category} onClick={()=>(setCategory(''),listing.change('category_id',''))}>Xem tất cả</button></div>
 <ErrorBox message={error}/>
 <div className="product-grid">{types.map(t=><article className="product-card" key={t.id}><button className="product-image" onClick={()=>{setSelected(t);setQuantity(1);}} aria-label={`Chi tiết ${t.name}`}>{t.image_url?<img src={t.image_url} alt={t.name}/>:<EquipmentVisual name={t.name}/>}</button><div className="product-body"><h3><button className="text-button" onClick={()=>{setSelected(t);setQuantity(1);}}>{t.name}</button></h3><p className="description">{t.description}</p>{available[t.id]!==undefined&&<small className="product-availability">Còn {available[t.id]} thiết bị theo lịch đã chọn</small>}<div className="product-footer"><div><strong>{money(t.daily_rate)}</strong><small>/ 24 giờ</small></div><button className="add-button" aria-label={`Thêm ${t.name} vào giỏ`} onClick={()=>add(t)}>{added===t.id?<Check size={20}/>:<Plus size={20}/>}</button></div></div></article>)}</div>
 {loading&&<p>Đang tải sản phẩm…</p>}{!loading&&!error&&!types.length&&<Empty>{search||category?'Không có sản phẩm phù hợp':'Chưa có thiết bị trong danh mục'}</Empty>}
 <Pagination data={listing.data} onPage={listing.setPage} onSize={n=>listing.change('page_size',String(n))} loading={loading}/>
 {selected&&<Modal title={selected.name} onClose={()=>setSelected(null)}>{selected.image_url?<img className="product-detail-image" src={selected.image_url} alt={selected.name}/>:<EquipmentVisual name={selected.name}/>}<p>{selected.brand}</p><p>{selected.description}</p><dl className="product-specs">{Object.entries(selected.specifications||{}).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl><h3>{money(selected.daily_rate)} / 24 giờ</h3><label>Số lượng<input type="number" min={1} max={100} value={quantity} onChange={e=>setQuantity(Number(e.target.value))}/></label><button className="primary" disabled={quantity<1||quantity>100} onClick={()=>{add(selected,quantity);setSelected(null);}}>Thêm vào giỏ thuê</button></Modal>}
 </>;
}

type CartQuote={items:{type_id:string;name?:string;image_url?:string;category_id?:string;active?:boolean;daily_rate?:number;quantity:number;rentable:boolean;issue:string|null}[];valid:boolean;daily_total:number;rental_total:number;shipping_fee:number;total:number;rental_days:number;quote_token:string|null;schedule_issue?:string|null};
export function Cart(){
 const {cart,setCart,user,rentalWindow,setRentalWindow}=useApp();const navigate=useNavigate();
 const [start,setStart]=useState(rentalWindow?.start||''),[end,setEnd]=useState(rentalWindow?.end||''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[verifying,setVerifying]=useState(false),[quote,setQuote]=useState<CartQuote|null>(null);
 const [address,setAddress]=useState(typeof rentalWindow?.deliveryAddress==='string'?rentalWindow.deliveryAddress:'');
 const [priceChanges,setPriceChanges]=useState<{name:string;old:number;current:number}[]>([]);
 const cartRef=useRef(cart);cartRef.current=cart;
 const mounted=useRef(true);useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 const requestId=useRef(0),quoteRef=useRef<CartQuote|null>(null);
 const cartKey=JSON.stringify(cart.map(i=>({type_id:i.type.id,quantity:i.quantity})));
 const validSchedule=isRentalSlot(start)&&isRentalSlot(end)&&businessMillis(end)>businessMillis(start);
 useEffect(()=>{setRentalWindow?.({start,end,deliveryAddress:address});},[start,end,address,setRentalWindow]);
 const refreshQuote=useCallback(async()=>{
  const id=++requestId.current;setVerifying(true);setError('');
  const snapshot=cartRef.current;if(!snapshot.length){setQuote(null);setVerifying(false);return null;}
  try{
   const body={items:snapshot.map(i=>({type_id:i.type.id,quantity:i.quantity})),...(validSchedule?{start_at:businessIso(start),end_at:businessIso(end)}:{})};
   const fresh=await post<CartQuote>('equipment','/cart/quote',body);
   if(id!==requestId.current)return null;
   const changes=fresh.items.filter(row=>row.daily_rate!==undefined&&snapshot.some(i=>i.type.id===row.type_id&&i.type.daily_rate!==row.daily_rate)).map(row=>({name:row.name||snapshot.find(i=>i.type.id===row.type_id)!.type.name,old:snapshot.find(i=>i.type.id===row.type_id)!.type.daily_rate,current:row.daily_rate!}));
   if(changes.length)setPriceChanges(changes);
   quoteRef.current=fresh;setQuote(fresh);
   setCart(previous=>previous.map(item=>{const row=fresh.items.find(row=>row.type_id===item.type.id);if(!row?.name||row.daily_rate===undefined)return item;return {...item,type:{...item.type,name:row.name,image_url:row.image_url||'',daily_rate:row.daily_rate,active:row.active??item.type.active,category_id:row.category_id||item.type.category_id}};}));
   return {quote:fresh,changed:changes.length>0};
  }catch(e){if(id===requestId.current){setQuote(null);quoteRef.current=null;setError((e as Error).message);}throw e;}
  finally{if(id===requestId.current)setVerifying(false);}
 },[cartKey,start,end,validSchedule,setCart,user?.id]);
 useEffect(()=>{void refreshQuote().catch(()=>{});const refresh=()=>{void refreshQuote().catch(()=>{});};const timer=setInterval(refresh,30000);window.addEventListener('focus',refresh);return()=>{requestId.current++;clearInterval(timer);window.removeEventListener('focus',refresh);};},[refreshQuote]);
 const total=quote?.daily_total??cart.reduce((sum,item)=>sum+item.type.daily_rate*item.quantity,0);
 const rentalDays=quote?.rental_days??(validSchedule?businessDays(start,end):1);
 if(!cart.length)return <><Empty>Giỏ thuê đang trống</Empty><Link className="button primary" to="/">Khám phá thiết bị</Link></>;
 async function book(){
  if(!user){navigate('/login');return;}if(!validSchedule||priceChanges.length)return;if(address.trim().length<10){setError('Vui lòng nhập địa chỉ giao hàng đầy đủ.');return;}
  setBusy(true);setError('');
  try{
   const fresh=await refreshQuote();if(!fresh||fresh.changed||!fresh.quote.valid||!fresh.quote.quote_token)return;
   const op=await executeIntent(user.id,'BOOKING','new-rental','/rentals',{delivery_address:address.trim(),start_at:businessIso(start),end_at:businessIso(end),items:cartRef.current.map(i=>({type_id:i.type.id,quantity:i.quantity})),quote_token:fresh.quote.quote_token});
   if(!mounted.current)return;
   acknowledgeIntent(user.id,op.operation_id,op.state!=='COMPLETED');if(op.state==='COMPLETED')setCart([]);navigate(`/rentals?operation=${op.operation_id}`);
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 return <><div className="two-columns"><section className="panel"><h2>Thiết bị đã chọn</h2>{cart.map(i=><div className="cart-row" key={i.type.id}><Speaker/><div className="grow"><h3>{i.type.name}</h3><p>{money(i.type.daily_rate)} / ngày</p>{quote?.items.find(row=>row.type_id===i.type.id)?.issue&&<ErrorBox message={quote.items.find(row=>row.type_id===i.type.id)!.issue!}/>}</div><input aria-label={`Số lượng ${i.type.name}`} disabled={busy} type="number" min={1} max={100} value={i.quantity} onChange={e=>setCart(cart.map(x=>x.type.id===i.type.id?{...x,quantity:Math.max(1,Math.min(100,Number(e.target.value)))}:x))}/><button className="icon-button" aria-label={`Xóa ${i.type.name}`} disabled={busy} onClick={()=>setCart(cart.filter(x=>x.type.id!==i.type.id))}><Trash2 size={18}/></button></div>)}<h2>Lịch nhận và trả</h2><div className="form-grid"><RentalDateTime disabled={busy} label="Nhận thiết bị" dateLabel="Ngày nhận" timeLabel="Giờ nhận" value={start} onChange={setStart}/><RentalDateTime disabled={busy} label="Trả thiết bị" dateLabel="Ngày trả" timeLabel="Giờ trả" value={end} onChange={setEnd}/></div><label>Địa chỉ giao hàng<textarea aria-label="Địa chỉ giao hàng" required minLength={10} maxLength={500} disabled={busy} placeholder="Số nhà, đường, phường/xã, tỉnh/thành phố" value={address} onChange={e=>setAddress(e.target.value)}/></label><ErrorBox message={error||quote?.schedule_issue||''}/>{priceChanges.length>0&&<div className="price-changes" role="status"><strong>Giá thuê đã cập nhật</strong>{priceChanges.map(change=><p key={change.name}>{change.name}: {money(change.old)} → {money(change.current)} / ngày</p>)}<p>Tổng mới: {money(quote?.total??total*rentalDays)}</p><button onClick={()=>setPriceChanges([])}>Xác nhận giá mới</button></div>}</section><aside className="panel checkout"><h2>Tóm tắt đơn thuê</h2><p>Khách hàng thanh toán trực tiếp khi nhận thiết bị.</p><div className="summary-line"><span>Đơn giá mỗi ngày</span><strong>{money(total)}</strong></div><div className="summary-line"><span>Số ngày tạm tính</span><strong>{rentalDays}</strong></div><div className="summary-line"><span>Tiền thuê</span><strong>{money(quote?.rental_total??total*rentalDays)}</strong></div><div className="summary-line"><span>Phí giao hàng</span><strong>{quote?money(quote.shipping_fee):'…'}</strong></div><div className="summary-total"><span>Tổng cộng</span><strong>{quote?money(quote.total):'…'}</strong></div><button className="primary full" disabled={busy||verifying||!validSchedule||!quote?.valid||address.trim().length<10||Boolean(priceChanges.length)} onClick={book}>{busy?'Đang xác minh…':verifying?'Đang cập nhật…':user?'Xác nhận đặt thuê':'Đăng nhập để đặt thuê'}</button><Link to="/">Tiếp tục chọn thiết bị</Link></aside></div></>;
}
