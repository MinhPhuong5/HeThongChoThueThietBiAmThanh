import {HANOI_WARDS,formatDeliveryAddress,parseDeliveryAddress} from './hanoi-wards';
import {QuantityPicker} from './quantity-picker';
import {usePage,Pagination,PriceSort} from './pagination';
import {businessIso,businessMillis,businessDays} from './business-time';
import {executeIntent,acknowledgeIntent} from './intents';
import {useCallback,useEffect,useRef,useState} from 'react';
import {Link,useLocation,useNavigate} from 'react-router-dom';
import {ArrowLeft,Banknote,AudioLines,Check,X,Headphones,Mic,Plus,Search,Speaker,Trash2} from 'lucide-react';
import {api,post,money,date,operationId,waitOperation,type Category,type EquipmentType,type Operation} from './api';
import {ErrorBox,Empty,Modal} from './components';
import {useApp} from './context';
import {readCatalogFilter,saveCatalogFilter} from './workspace-state';
import {RentalDateTime,isRentalSlot,normalizeRentalWindow,rentalBounds,nextRentalSlot} from './rental-date-time';

export function EquipmentVisual({name}:{name:string}){const Icon=/micro|mic/i.test(name)?Mic:/tai nghe|headphone/i.test(name)?Headphones:/mixer|bàn trộn/i.test(name)?AudioLines:Speaker;return <div className="equipment-visual"><div className="visual-ring"/><Icon size={90} strokeWidth={1.3}/></div>;}
function quantityMessage(value:string,maximum:number){
 const number=Number(value);
 if(!value.trim()||!Number.isInteger(number)||number<1)return 'Vui lòng nhập số lượng là số nguyên lớn hơn 0.';
 if(number>maximum)return `Số lượng không được lớn hơn ${maximum} sản phẩm.`;
 return '';
}
function QuantityError({message,id}:{message:string;id:string}){return message?<p className="quantity-error" role="alert" id={id}>{message}</p>:null;}
export function Catalog(){
 const {user}=useApp();const navigate=useNavigate();const location=useLocation();
 const [savedFilter]=useState(()=>readCatalogFilter(user?.id));
 const [categories,setCategories]=useState<Category[]>([]),[categoryError,setCategoryError]=useState('');
 const listing=usePage<EquipmentType>('equipment','/catalog',{q:savedFilter.search,category_id:savedFilter.category},30000);const types=listing.rows,error=listing.error||categoryError,loading=listing.loading;
 const [search,setSearch]=useState(savedFilter.search),[category,setCategory]=useState(savedFilter.category),[selected,setSelected]=useState<EquipmentType|null>(null),[quantity,setQuantity]=useState('1'),[added,setAdded]=useState('');
 const {cart,setCart}=useApp();
 const [cartNotice,setCartNotice]=useState<{name:string;quantity:number}|null>(null);
 useEffect(()=>{if(!cartNotice)return;const timer=setTimeout(()=>{setCartNotice(null);setAdded('');},3500);return()=>clearTimeout(timer);},[cartNotice]);
 useEffect(()=>{const refresh=()=>listing.reload();window.addEventListener('focus',refresh);return()=>window.removeEventListener('focus',refresh);},[listing.reload]);
 useEffect(()=>{saveCatalogFilter(user?.id,search,category);},[user?.id,search,category]);
 useEffect(()=>{api<Category[]>('equipment','/categories').then(setCategories).catch(e=>setCategoryError(e.message));},[]);
 const cartRef=useRef(cart);cartRef.current=cart;
 const stockLimit=(t:EquipmentType)=>Number.isInteger(t.stock_count)?Math.max(0,Math.min(100,t.stock_count!)):0;
 const remaining=(t:EquipmentType)=>Math.max(0,stockLimit(t)-(cart.find(i=>i.type.id===t.id)?.quantity||0));
 function add(t:EquipmentType,q=1){
  if(!t.active)return false;
  if(!user){navigate('/login',{state:{from:location.pathname+location.search}});return false;}
  const current=cartRef.current,existing=current.find(i=>i.type.id===t.id),nextQuantity=(existing?.quantity||0)+q;
  if(!Number.isInteger(q)||q<1||nextQuantity>stockLimit(t))return false;
  const next=existing?current.map(i=>i.type.id===t.id?{...i,type:t,quantity:nextQuantity}:i):[...current,{type:t,quantity:q}];
  cartRef.current=next;setCart(next);setAdded(t.id);setCartNotice({name:t.name,quantity:q});return true;
 }
 const selectedProduct=selected?(types.find(t=>t.id===selected.id)||selected):null;
 const selectedInactive=Boolean(selectedProduct&&!selectedProduct.active);
 const selectedRemaining=selectedProduct?remaining(selectedProduct):0;
 const selectedQuantityError=selectedInactive?'':quantityMessage(quantity,selectedRemaining);
 return <>{cartNotice&&<div className="cart-added-popup" role="status" aria-live="polite" aria-atomic="true"><span className="cart-added-icon"><Check size={21} aria-hidden="true"/></span><div><strong>Đã thêm vào giỏ thuê</strong><p>{cartNotice.name} × {cartNotice.quantity}</p></div><button type="button" className="icon-button" aria-label="Đóng thông báo thêm vào giỏ" onClick={()=>{setCartNotice(null);setAdded('');}}><X size={17}/></button></div>}<div className="section-heading catalog-heading"><label className="search"><Search size={18} aria-hidden="true"/><input aria-label="Tìm thiết bị" placeholder="Tìm sản phẩm…" value={search} onChange={e=>(setSearch(e.target.value),listing.change('q',e.target.value))}/>{search&&<button type="button" className="search-clear" aria-label="Xóa tìm kiếm" onClick={e=>{e.preventDefault();setSearch('');listing.change('q','');}}><X size={16} aria-hidden="true"/></button>}</label><PriceSort params={listing.params} change={listing.change}/></div>
 <div className="category-bar" aria-label="Danh mục sản phẩm"><div className="category-list">{categories.map(item=><button key={item.id} className={category===item.id?'active':''} aria-pressed={category===item.id} onClick={()=>(setCategory(item.id),listing.change('category_id',item.id))}>{item.name}</button>)}</div><button className={!category?'active':''} aria-pressed={!category} onClick={()=>(setCategory(''),listing.change('category_id',''))}>Xem tất cả</button></div>
 <ErrorBox message={error}/>
 <div className="product-grid">{types.map(t=><article className={`product-card${t.active?'':' product-card-discontinued'}`} key={t.id}><button className="product-image" onClick={()=>{setSelected(t);setQuantity('1');}} aria-label={`Chi tiết ${t.name}`}>{t.image_url?<img src={t.image_url} alt={t.name}/>:<EquipmentVisual name={t.name}/>}</button><div className="product-body"><h3><button className="text-button" onClick={()=>{setSelected(t);setQuantity('1');}}>{t.name}</button></h3><p className="description">{t.description}</p>{!t.active?<small className="product-availability product-discontinued">Sản phẩm ngưng hoạt động</small>:<small className="product-availability">{t.stock_count===undefined?'Chưa tải được số lượng':`Còn ${t.stock_count} sản phẩm`}</small>}<div className="product-footer"><div><strong>{money(t.daily_rate)}</strong><small>/ 24 giờ</small></div><button className="add-button" disabled={!t.active||remaining(t)<1} aria-label={`Thêm ${t.name} vào giỏ`} onClick={()=>add(t)}>{added===t.id?<Check size={20}/>:<Plus size={20}/>}</button></div></div></article>)}</div>
 {loading&&<p>Đang tải sản phẩm…</p>}{!loading&&!error&&!types.length&&<Empty>{search||category?'Không có sản phẩm phù hợp':'Chưa có thiết bị trong danh mục'}</Empty>}
 <Pagination data={listing.data} onPage={listing.setPage} onSize={n=>listing.change('page_size',String(n))} loading={loading}/>
 {selected&&<Modal title={selected.name} onClose={()=>setSelected(null)}>{selected.image_url?<img className="product-detail-image" src={selected.image_url} alt={selected.name}/>:<EquipmentVisual name={selected.name}/>}<p className="product-detail-brand">{selected.brand}</p><h3 className="product-detail-price">{money(selected.daily_rate)} <small>/ 24 giờ</small></h3>{selectedInactive&&<p className="product-discontinued-notice" role="status">Sản phẩm ngưng hoạt động</p>}{selected.description&&<section className="product-detail-description" aria-label="Mô tả sản phẩm"><h3>Mô tả sản phẩm</h3><p>{selected.description}</p></section>}{Object.keys(selected.specifications||{}).length>0&&<h3>Thông số kỹ thuật</h3>}<dl className="product-specs">{Object.entries(selected.specifications||{}).map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl><div className="quantity-field"><span>Số lượng</span><QuantityPicker label="Số lượng" value={quantity} max={selectedInactive?0:selectedRemaining} disabled={selectedInactive} invalid={Boolean(selectedQuantityError)} describedBy="catalog-quantity-error" onChange={setQuantity}/></div><QuantityError id="catalog-quantity-error" message={selectedQuantityError}/><button className="primary" disabled={selectedInactive||Boolean(selectedQuantityError)} onClick={()=>{if(selectedProduct&&!selectedInactive&&!selectedQuantityError&&add(selectedProduct,Number(quantity)))setSelected(null);}}>{selectedInactive?'Sản phẩm ngưng hoạt động':'Thêm vào giỏ thuê'}</button></Modal>}
 </>;
}

function CartProductImage({src,name}:{src:string;name:string}){
 const [failed,setFailed]=useState(false);
 return <div className="cart-product-image">{src&&!failed?<img src={src} alt={name} onError={()=>setFailed(true)}/>:<Speaker aria-label={name} size={30}/>}</div>;
}

type CartQuote={items:{type_id:string;name?:string;image_url?:string;category_id?:string;active?:boolean;daily_rate?:number;stock_count?:number;max_quantity?:number;quantity:number;rentable:boolean;issue:string|null}[];valid:boolean;daily_total:number;rental_total:number;shipping_fee:number;total:number;rental_days:number;quote_token:string|null;schedule_issue?:string|null};
export function Cart(){
 const {cart,setCart,user,rentalWindow,setRentalWindow}=useApp();const navigate=useNavigate();
 const [initialWindow]=useState(()=>normalizeRentalWindow(rentalWindow?.start||'',rentalWindow?.end||''));
 const [clock,setClock]=useState(Date.now);
 const [start,setStart]=useState(initialWindow.start),[end,setEnd]=useState(initialWindow.end),[error,setError]=useState(''),[busy,setBusy]=useState(false),[verifying,setVerifying]=useState(false),[quote,setQuote]=useState<CartQuote|null>(null);
 const [quantityDrafts,setQuantityDrafts]=useState<Record<string,string>>({});
 const [initialAddress]=useState(()=>parseDeliveryAddress(typeof rentalWindow?.deliveryAddress==='string'?rentalWindow.deliveryAddress:''));
 const [wardCode,setWardCode]=useState(initialAddress.wardCode),[street,setStreet]=useState(initialAddress.street),[alley,setAlley]=useState(initialAddress.alley),[addressNote,setAddressNote]=useState(initialAddress.note);
 const address=formatDeliveryAddress({wardCode,street,alley,note:addressNote});
 const addressValid=Boolean(wardCode)&&street.trim().length>=3&&address.length>=10&&address.length<=500;
 const [priceChanges,setPriceChanges]=useState<{name:string;old:number;current:number}[]>([]);
 const cartRef=useRef(cart);cartRef.current=cart;
 const mounted=useRef(true);useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 const requestId=useRef(0),quoteRef=useRef<CartQuote|null>(null);
 const cartKey=JSON.stringify(cart.map(i=>({type_id:i.type.id,quantity:i.quantity})));
 const minimumStart=rentalBounds(clock);
 const minimumEnd=nextRentalSlot(businessMillis(start||minimumStart)+86400000);
 const validSchedule=isRentalSlot(start)&&isRentalSlot(end)&&start>=minimumStart&&end>=minimumEnd;
 useEffect(()=>{if(busy)return;const refresh=()=>{const current=Date.now();setClock(current);setStart(previous=>normalizeRentalWindow(previous,'',current).start);};refresh();const timer=setInterval(refresh,15000);window.addEventListener('focus',refresh);document.addEventListener('visibilitychange',refresh);return()=>{clearInterval(timer);window.removeEventListener('focus',refresh);document.removeEventListener('visibilitychange',refresh);};},[busy]);
 useEffect(()=>{if(!busy)setEnd(previous=>isRentalSlot(previous)&&previous>=minimumEnd?previous:minimumEnd);},[minimumEnd,busy]);
 function changeStart(value:string){if(!value){setStart('');return;}if(!isRentalSlot(value))return;const normalized=normalizeRentalWindow(value,end);setStart(normalized.start);setEnd(normalized.end);}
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
   setCart(previous=>previous.map(item=>{const row=fresh.items.find(row=>row.type_id===item.type.id);if(!row?.name||row.daily_rate===undefined)return item;return {...item,type:{...item.type,name:row.name,image_url:row.image_url||'',daily_rate:row.daily_rate,active:row.active??item.type.active,stock_count:row.stock_count??item.type.stock_count,category_id:row.category_id||item.type.category_id}};}));
   return {quote:fresh,changed:changes.length>0};
  }catch(e){if(id===requestId.current){setQuote(null);quoteRef.current=null;setError((e as Error).message);}throw e;}
  finally{if(id===requestId.current)setVerifying(false);}
 },[cartKey,start,end,validSchedule,setCart,user?.id]);
 useEffect(()=>{void refreshQuote().catch(()=>{});const refresh=()=>{void refreshQuote().catch(()=>{});};const timer=setInterval(refresh,30000);window.addEventListener('focus',refresh);return()=>{requestId.current++;clearInterval(timer);window.removeEventListener('focus',refresh);};},[refreshQuote]);
 const total=quote?.daily_total??cart.reduce((sum,item)=>sum+item.type.daily_rate*item.quantity,0);
 const rentalDays=quote?.rental_days??(validSchedule?businessDays(start,end):1);
 function quantityLimit(type:EquipmentType){return Math.max(0,Math.min(100,quote?.items.find(row=>row.type_id===type.id)?.max_quantity??type.stock_count??0));}
 function quantityValue(item:typeof cart[number]){return quantityDrafts[item.type.id]??String(item.quantity);}
 function cartQuantityError(item:typeof cart[number]){const row=quote?.items.find(row=>row.type_id===item.type.id);if((row?.max_quantity??item.type.stock_count)===undefined||(row?.issue&&quantityLimit(item.type)===0))return '';return quantityMessage(quantityValue(item),quantityLimit(item.type));}
 const invalidQuantity=cart.some(cartQuantityError);
 function changeQuantity(type:EquipmentType,value:string){
  setQuantityDrafts(previous=>({...previous,[type.id]:value}));
  if(quantityMessage(value,quantityLimit(type)))return;
  setCart(previous=>previous.map(item=>item.type.id===type.id?{...item,quantity:Number(value)}:item));
 }
 const backLink=<div className="cart-toolbar"><Link className="button cart-back" to="/"><ArrowLeft size={18} aria-hidden="true"/>Quay lại</Link></div>;
 if(!cart.length)return <>{backLink}<Empty>Giỏ thuê đang trống</Empty></>;
 async function book(){
  if(!user){navigate('/login');return;}if(!validSchedule||invalidQuantity||priceChanges.length)return;if(!addressValid){setError('Vui lòng chọn phường tại Hà Nội và nhập số nhà, tên phố.');return;}
  setBusy(true);setError('');
  try{
   const fresh=await refreshQuote();if(!fresh||fresh.changed||!fresh.quote.valid||!fresh.quote.quote_token)return;
   const op=await executeIntent(user.id,'BOOKING','new-rental','/rentals',{delivery_address:address.trim(),start_at:businessIso(start),end_at:businessIso(end),items:cartRef.current.map(i=>({type_id:i.type.id,quantity:i.quantity})),quote_token:fresh.quote.quote_token});
   if(!mounted.current)return;
   acknowledgeIntent(user.id,op.operation_id,op.state!=='COMPLETED');if(op.state==='COMPLETED')setCart([]);navigate(`/rentals?operation=${op.operation_id}`);
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 return <>{backLink}<div className="two-columns"><section className="panel"><h2>Thiết bị đã chọn</h2>{cart.map(i=><div className="cart-row" key={i.type.id}><CartProductImage key={i.type.image_url} src={i.type.image_url} name={i.type.name}/><div className="grow"><h3>{i.type.name}</h3><p>{money(i.type.daily_rate)} / ngày</p>{!cartQuantityError(i)&&quote?.items.find(row=>row.type_id===i.type.id)?.issue&&<ErrorBox message={quote.items.find(row=>row.type_id===i.type.id)!.issue!}/>}</div><div className="cart-quantity"><QuantityPicker label={`Số lượng ${i.type.name}`} value={quantityValue(i)} max={quantityLimit(i.type)} disabled={busy||i.type.active===false} invalid={Boolean(cartQuantityError(i))} describedBy={`quantity-error-${i.type.id}`} onChange={value=>changeQuantity(i.type,value)}/><QuantityError id={`quantity-error-${i.type.id}`} message={cartQuantityError(i)}/></div><button className="icon-button" aria-label={`Xóa ${i.type.name}`} disabled={busy} onClick={()=>setCart(cart.filter(x=>x.type.id!==i.type.id))}><Trash2 size={18}/></button></div>)}<h2>Lịch nhận và trả</h2><div className="form-grid"><RentalDateTime disabled={busy} label="Nhận thiết bị" dateLabel="Ngày nhận" timeLabel="Giờ nhận" value={start} min={minimumStart} onChange={changeStart}/><RentalDateTime disabled={busy} label="Trả thiết bị" dateLabel="Ngày trả" timeLabel="Giờ trả" value={end} min={minimumEnd} onChange={setEnd}/></div><fieldset className="address-fieldset"><legend>Địa chỉ giao hàng (TP. Hà Nội)</legend><div className="form-grid"><label>Phường (Hà Nội)<select aria-label="Phường (Hà Nội)" required disabled={busy} value={wardCode} onChange={e=>setWardCode(e.target.value)}><option value="">-- Chọn phường --</option>{HANOI_WARDS.map(w=><option key={w.code} value={w.code}>{w.name}</option>)}</select></label><label>Số nhà, tên phố<input aria-label="Số nhà, tên phố" required minLength={3} maxLength={200} disabled={busy} placeholder="VD: Số 12 phố Thái Hà" value={street} onChange={e=>setStreet(e.target.value)}/></label></div><div className="form-grid"><label>Ngõ / ngách (không bắt buộc)<input aria-label="Ngõ / ngách" maxLength={100} disabled={busy} placeholder="Bỏ trống nếu nhà mặt phố (VD: Ngõ 45)" value={alley} onChange={e=>setAlley(e.target.value)}/></label><label>Ghi chú giao hàng (không bắt buộc)<input aria-label="Ghi chú giao hàng" maxLength={150} disabled={busy} placeholder="VD: Gọi trước 15 phút, cổng sau…" value={addressNote} onChange={e=>setAddressNote(e.target.value)}/></label></div>{address&&<p className="hint address-preview">Địa chỉ đầy đủ: <strong>{address}</strong></p>}</fieldset><ErrorBox message={error||quote?.schedule_issue||''}/>{priceChanges.length>0&&<div className="price-changes" role="status"><strong>Giá thuê đã cập nhật</strong>{priceChanges.map(change=><p key={change.name}>{change.name}: {money(change.old)} → {money(change.current)} / ngày</p>)}<p>Tổng mới: {money(quote?.total??total*rentalDays)}</p><button onClick={()=>setPriceChanges([])}>Xác nhận giá mới</button></div>}</section><aside className="panel checkout"><h2>Tóm tắt đơn thuê</h2><div className="delivery-payment"><Banknote size={22} aria-hidden="true"/><div><strong>Thanh toán khi nhận hàng</strong></div></div><div className="summary-line"><span>Đơn giá mỗi ngày</span><strong>{money(total)}</strong></div><div className="summary-line"><span>Số ngày tạm tính</span><strong>{rentalDays}</strong></div><div className="summary-line"><span>Tiền thuê</span><strong>{money(quote?.rental_total??total*rentalDays)}</strong></div><div className="summary-line"><span>Phí giao hàng</span><strong>{quote?money(quote.shipping_fee):'…'}</strong></div><div className="summary-total"><span>Tổng cộng</span><strong>{quote?money(quote.total):'…'}</strong></div><button className="primary full" disabled={busy||verifying||invalidQuantity||!validSchedule||!quote?.valid||!addressValid||Boolean(priceChanges.length)} onClick={book}>{busy?'Đang xác minh…':verifying?'Đang cập nhật…':user?'Xác nhận đặt thuê':'Đăng nhập để đặt thuê'}</button></aside></div></>;
}
