import {ProductIdentity} from './product-media';
import {usePage,Pagination,ListSearch,ListSort} from './pagination';
import {businessIso} from './business-time';
import {executeIntent,acknowledgeIntent} from './intents';
import {RentalDateTime} from './rental-date-time';
import {useEffect,useState,type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {CalendarDays,ChevronDown,FileText,PackageCheck} from 'lucide-react';
import {api,authenticatedFetch,date,money,waitOperation,type Rental,type Unit,type Operation} from './api';
import {Action,Badge,Empty,ErrorBox,Modal} from './components';
import {useApp} from './context';

export function Rentals({customerId}:{customerId?:string}={}){
  const {user}=useApp();const isAdmin=user?.role==='ADMIN';const listing=usePage<Rental>('rental','/rentals',{sort_by:'created_at',sort_order:'desc',...(customerId?{customer_id:customerId}:{})},4000);const orders=listing.rows,error=listing.error,filter=listing.params.status||'ALL',setFilter=(v:string)=>listing.change('status',v==='ALL'?'':v),load=listing.reload;
  const [selected,setSelected]=useState<Rental|null>(null),[modal,setModal]=useState('');
  function open(order:Rental,action:string){setSelected(order);setModal(action);}
  return <><div className="rental-toolbar"><div className="tabs">{[['ALL','Tất cả'],['CONFIRMED','Sắp nhận'],['HANDED_OVER','Đang thuê'],['RETURNED','Đã hoàn tất']].map(([v,l])=><button className={filter===v?'active':''} key={v} onClick={()=>setFilter(v)}>{l}</button>)}</div>{!isAdmin&&<Link to="/" className="button primary">Đặt thuê thiết bị</Link>}</div><div className="rental-filters"><ListSearch value={listing.params.search||''} onChange={v=>listing.change('search',v)}/>
  <ListSort params={listing.params} change={listing.change} options={[['created_at','Ngày tạo'],['start_at','Ngày nhận'],['end_at','Ngày trả'],['total','Tổng tiền']]}/></div><ErrorBox message={error}/><div className="orders">{orders.map(o=><article className="panel order-card" key={o.id}><div className="order-header"><div><p className="eyebrow">ĐƠN THUÊ · {o.id.startsWith('ER-')?o.id:o.id.slice(0,8).toUpperCase()}</p>{isAdmin&&<strong>{o.customer?.name} · {o.customer?.email}</strong>}</div><Badge status={o.status}/></div><div className="order-content"><div className="order-items">{o.items.map(i=><div key={i.type_id}><ProductIdentity productId={i.type_id} name={i.name}><span className="muted">× {i.quantity}</span><p>{money(i.daily_rate)} / ngày</p>{isAdmin&&<div className="unit-codes">{i.allocations?.map(a=><code key={a.unit_id}>{a.code}</code>)}</div>}</ProductIdentity></div>)}{!o.items.length&&<p>Đang kiểm tra và phân bổ thiết bị…</p>}</div><div className="order-schedule">{o.delivery_address&&<p className="delivery-address">Giao đến: {o.delivery_address}</p>}{Boolean(o.shipping_fee)&&<p>Phí giao hàng: {money(o.shipping_fee!)}</p>}<p><CalendarDays size={17}/><span>Nhận: <strong>{date(o.start_at)}</strong></span></p><p><PackageCheck size={17}/><span>Hạn trả: <strong>{date(o.end_at)}</strong></span></p><h3>{money(o.total)}</h3></div></div>
  {o.operations?.map(op=>op.error&&<p className="hint" key={op.operation_id}>{op.error} · {op.state==='PENDING'?'Đang tiếp tục xử lý':'Thao tác không thành công'}</p>)}
  {o.status==='HANDED_OVER'&&<p>Để tiếp tục thuê sau hạn trả, vui lòng tạo đơn mới.</p>}{['HANDED_OVER','RETURN_PENDING'].includes(o.status)&&o.overdue_seconds>0&&<p>Quá hạn {Math.floor(o.overdue_seconds/3600)} giờ {Math.floor(o.overdue_seconds%3600/60)} phút · Phí dự kiến: <strong>{money(o.estimated_overdue)}</strong> (chốt khi hoàn tất trả).</p>}{o.status==='RETURNED'&&<p>Phí quá hạn: {money(o.overdue_amount)} · Bồi thường: {money(o.compensation_amount)}</p>}
  <div className="order-actions">{o.workflow_version==='OFFLINE_V1'&&o.status==='CONFIRMED'&&<button onClick={()=>open(o,'cancel')}>Hủy đơn</button>}{isAdmin&&o.workflow_version==='OFFLINE_V1'&&o.status==='CONFIRMED'&&<><button onClick={()=>open(o,'replace')}>Thay thiết bị</button><button className="primary" onClick={()=>open(o,'handover')}>Bàn giao</button></>}{isAdmin&&o.workflow_version==='OFFLINE_V1'&&o.status==='HANDED_OVER'&&<button className="primary" onClick={()=>open(o,'return')}>Xác nhận trả</button>}{isAdmin&&<button onClick={()=>open(o,'history')}><FileText size={16}/> Biên bản</button>}</div></article>)}</div>{!orders.length&&!error&&<Empty>Chưa có đơn thuê</Empty>}
  <Pagination data={listing.data} onPage={listing.setPage} onSize={n=>listing.change('page_size',String(n))} loading={listing.loading}/>{selected&&modal&&<RentalAction order={selected} action={modal} onClose={()=>{setModal('');load();}}/>}</>;
}

function RentalAction({order,action,onClose}:{order:Rental;action:string;onClose:()=>void}){
  const [end,setEnd]=useState(''),[codes,setCodes]=useState<string[]>([]),[units,setUnits]=useState<Unit[]>([]),[oldUnit,setOldUnit]=useState(''),[newUnit,setNewUnit]=useState(''),[note,setNote]=useState(''),[uploadError,setUploadError]=useState(''),[uploading,setUploading]=useState(false),[operation,setOperation]=useState<Operation|null>(null);
  const {user}=useApp();
  const allocations=order.items.flatMap(i=>(i.allocations||[]).map(a=>({...a,type_id:i.type_id,product_name:i.name})));
  const [conditions,setConditions]=useState<Record<string,{condition:string;note:string;evidence_ids:string[]}>>(()=>Object.fromEntries(allocations.map(a=>[a.unit_id,{condition:'NORMAL',note:'',evidence_ids:[]}])));
  const candidates=usePage<Unit>('equipment','/admin/units',{condition:'NORMAL',page_size:'100'},0,action==='replace');
  useEffect(()=>{setUnits(candidates.rows);},[candidates.rows]);
  const history=usePage<{id:string;kind:string;created_at:string;detail:Record<string,unknown>}>('rental',`/rentals/${order.id}/history`,{},0,action==='history');
  const titles:Record<string,string>={cancel:'Hủy đơn thuê',extend:'Gia hạn toàn bộ thiết bị',replace:'Thay thiết bị cùng loại',handover:'Xác nhận bàn giao',return:'Xác nhận trả toàn bộ',history:'Biên bản và lịch sử'};
  async function submit(path:string,body:Record<string,unknown>){if(!user)throw new Error('Vui lòng đăng nhập lại.');const op=await executeIntent(user.id,action.toUpperCase(),order.id,path,body);acknowledgeIntent(user.id,op.operation_id);setOperation(op);await waitOperation(op.operation_id,user.id);window.dispatchEvent(new Event('echo-rent:orders-changed'));onClose();}
  async function upload(unitId:string,files:FileList|null){if(!files)return;setUploading(true);setUploadError('');try{for(const file of Array.from(files)){const body=new FormData();body.append('file',file);const result=await api<{id:string}>('rental',`/admin/rentals/${order.id}/evidence?unit_id=${unitId}`,{method:'POST',body});setConditions(prev=>({...prev,[unitId]:{...prev[unitId],evidence_ids:[...prev[unitId].evidence_ids,result.id]}}));}}catch(e){setUploadError((e as Error).message);}finally{setUploading(false);}}
  function update(unitId:string,value:Partial<{condition:string;note:string}>){setConditions({...conditions,[unitId]:{...conditions[unitId],...value}});}
  return <Modal title={titles[action]} onClose={onClose} hideClose={action==='cancel'}>
  {user?.role==='ADMIN'&&['cancel','replace','history'].includes(action)&&<div className="admin-product-summary">{order.items.map(i=><ProductIdentity key={i.type_id} productId={i.type_id} name={i.name}><small>× {i.quantity}</small></ProductIdentity>)}</div>}
  {action==='cancel'&&<><p>Bạn có xác nhận muốn hủy đơn này không?</p><div className="modal-actions"><Action className="danger" onClick={()=>submit(`/rentals/${order.id}/cancel`,{})}>Xác nhận hủy</Action><button type="button" onClick={onClose}>Quay lại</button></div></>}
  {action==='handover'&&<><p>Kiểm tra thiết bị hoạt động và đối chiếu đủ mã vật lý trước khi xác nhận.</p>{allocations.map(a=><label className="checkbox" key={a.unit_id}><input type="checkbox" checked={codes.includes(a.code)} onChange={e=>setCodes(e.target.checked?[...codes,a.code]:codes.filter(c=>c!==a.code))}/><ProductIdentity productId={a.type_id} name={a.product_name}><code>{a.code}</code></ProductIdentity></label>)}<RentalDateTime label="Điều chỉnh hạn trả miễn phí (tùy chọn)" dateLabel="Ngày trả điều chỉnh" timeLabel="Giờ trả điều chỉnh" value={end} onChange={setEnd}/><p className="hint">Chỉ điều chỉnh tại bước bàn giao; lịch mới phải còn khả dụng.</p><Action className="primary" onClick={async()=>{if(codes.length!==allocations.length)throw new Error('Cần đối chiếu đủ thiết bị');await submit(`/admin/rentals/${order.id}/handover`,{unit_codes:codes,end_at:end?businessIso(end):null});}}>Hoàn tất bàn giao</Action></>}
  {action==='replace'&&<><label>Thiết bị cần thay<select value={oldUnit} onChange={e=>{setOldUnit(e.target.value);setNewUnit('');candidates.change('type_id',allocations.find(a=>a.unit_id===e.target.value)?.type_id||'');}}><option value="">Chọn mã thiết bị</option>{allocations.map(a=><option key={a.unit_id} value={a.unit_id}>{a.code}</option>)}</select></label><label>Thiết bị thay cùng loại<select value={newUnit} onChange={e=>setNewUnit(e.target.value)}><option value="">Chọn thiết bị thay</option>{units.filter(u=>u.id!==oldUnit&&u.type_id===allocations.find(a=>a.unit_id===oldUnit)?.type_id&&u.active&&u.condition==='NORMAL'&&!u.custody_order).map(u=><option key={u.id} value={u.id}>{u.code}</option>)}</select></label>{newUnit&&<ProductIdentity productId={units.find(u=>u.id===newUnit)?.type_id}><code>{units.find(u=>u.id===newUnit)?.code}</code></ProductIdentity>}<label>Lý do<textarea value={note} onChange={e=>setNote(e.target.value)}/></label><p className="hint">Lịch khả dụng sẽ được kiểm tra khi xác nhận. Nếu không có thiết bị phù hợp, hủy đơn trước bàn giao.</p><Action className="primary" onClick={async()=>{if(!oldUnit)throw new Error('Vui lòng chọn thiết bị cần thay.');if(!newUnit)throw new Error('Vui lòng chọn thiết bị thay cùng loại.');if(note.trim().length<3)throw new Error('Vui lòng nhập lý do thay thiết bị (ít nhất 3 ký tự).');await submit(`/admin/rentals/${order.id}/replace`,{old_unit_id:oldUnit,new_unit_id:newUnit,note:note.trim()});}}>Xác nhận thay thế</Action></>}
  {action==='return'&&<><p>Trả toàn bộ thiết bị một lần. Phí quá hạn được chốt khi hoàn tất trả thiết bị.</p>{allocations.map(a=><fieldset key={a.unit_id}><legend>{a.code}</legend><ProductIdentity productId={a.type_id} name={a.product_name}/><label>Tình trạng<select value={conditions[a.unit_id].condition} onChange={e=>update(a.unit_id,{condition:e.target.value})}><option value="NORMAL">Bình thường</option><option value="DAMAGED">Hỏng</option><option value="LOST">Mất</option></select></label>{conditions[a.unit_id].condition!=='NORMAL'&&<><label>Ghi chú bắt buộc<textarea value={conditions[a.unit_id].note} onChange={e=>update(a.unit_id,{note:e.target.value})}/></label><label>Ít nhất 2 ảnh, mỗi ảnh tối đa 5 MB<input type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={uploading} onChange={e=>upload(a.unit_id,e.target.files)}/></label><p>{conditions[a.unit_id].evidence_ids.length} ảnh đã tải</p></>}</fieldset>)}<ErrorBox message={uploadError}/>{!uploading&&<Action className="primary" onClick={()=>submit(`/admin/rentals/${order.id}/return`,{items:allocations.map(a=>({unit_id:a.unit_id,...conditions[a.unit_id]}))})}>Xác nhận đã nhận trả</Action>}</>}
  {action==='history'&&<><ErrorBox message={history.error}/>{history.rows.map(r=><div className="history" key={r.id}><div className="history-header"><strong>{recordTitle(r.kind)}</strong><span className="muted">{date(r.created_at)}</span></div><HistoryDetail detail={r.detail||{}}/><div className="evidence-grid">{Object.values(((r.detail||{}).evidence||{}) as Record<string,string[]>).flat().map(id=><EvidenceImage key={id} id={id}/>)}</div></div>)}<Pagination data={history.data} onPage={history.setPage} onSize={n=>history.change('page_size',String(n))}/></>}
  {operation&&<p className="hint">Mã thao tác: {operation.operation_id}. Thao tác tiếp tục được xử lý khi đóng hộp thoại.</p>}
  </Modal>;
}


function recordTitle(kind:string){
 return ({HANDOVER:'Biên bản bàn giao',RETURN:'Biên bản trả thiết bị',REPLACEMENT:'Thay thế thiết bị',SCHEDULE_ADJUSTMENT:'Điều chỉnh hạn trả'} as Record<string,string>)[kind]||kind;
}

function conditionText(condition:string){
 return ({NORMAL:'Bình thường',DAMAGED:'Hỏng',LOST:'Mất'} as Record<string,string>)[condition]||condition;
}

function HistoryDetail({detail}:{detail:Record<string,unknown>}){
 const unitCodes=Array.isArray(detail.unit_codes)?detail.unit_codes.filter((c):c is string=>typeof c==='string'):[];
 const charges=Array.isArray(detail.charges)?detail.charges.filter((c):c is {name?:string;condition?:string;amount?:number;note?:string}=>Boolean(c)&&typeof c==='object'):[];
 const rows:[string,ReactNode][]=[];
 if(typeof detail.actual_at==='string')rows.push(['Thời điểm thực tế',date(detail.actual_at)]);
 if(unitCodes.length)rows.push(['Mã thiết bị bàn giao',<div className="unit-codes">{unitCodes.map(c=><code key={c}>{c}</code>)}</div>]);
 if(typeof detail.delivery_address==='string'&&detail.delivery_address.trim())rows.push(['Địa chỉ giao hàng',detail.delivery_address]);
 if(typeof detail.shipping_fee==='number')rows.push(['Phí giao hàng',money(detail.shipping_fee)]);
 if(typeof detail.end_at==='string')rows.push(['Hạn trả điều chỉnh',date(detail.end_at)]);
 if(typeof detail.old_end==='string')rows.push(['Hạn trả cũ',date(detail.old_end)]);
 if(typeof detail.new_end==='string')rows.push(['Hạn trả mới',date(detail.new_end)]);
 if(typeof detail.code==='string')rows.push(['Mã thiết bị mới',<code>{detail.code}</code>]);
 if(typeof detail.note==='string'&&detail.note.trim())rows.push(['Ghi chú',detail.note]);
 if(typeof detail.late_fee==='number')rows.push(['Phí quá hạn',money(detail.late_fee)]);
 if(charges.length)rows.push(['Tình trạng thiết bị trả',<ul className="history-charges">{charges.map((c,idx)=><li key={idx}><strong>{c.name||'Thiết bị'}</strong> — {conditionText(c.condition||'')}{c.amount?` · Bồi thường: ${money(c.amount)}`:''}{c.note?` (${c.note})`:''}</li>)}</ul>]);
 if(typeof detail.operation_id==='string')rows.push(['Mã thao tác',<code>{detail.operation_id}</code>]);
 if(!rows.length)return null;
 return <dl className="history-details">{rows.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

function EvidenceImage({id}:{id:string}){
 const [url,setUrl]=useState(''),[error,setError]=useState('');
 useEffect(()=>{let objectUrl='';let active=true;authenticatedFetch('rental',`/evidence/${id}`).then(async r=>{objectUrl=URL.createObjectURL(await r.blob());if(active)setUrl(objectUrl);else URL.revokeObjectURL(objectUrl);}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;if(objectUrl)URL.revokeObjectURL(objectUrl);};},[id]);
 return error?<ErrorBox message={error}/>:url?<img className="evidence-photo" src={url} alt="Ảnh bằng chứng tình trạng thiết bị"/>:<p>Đang tải ảnh…</p>;
}
