import {useEffect,useRef,useState} from 'react';
import {api,token,type Category,type EquipmentType} from './api';
import {HttpError} from './http-errors';
import {useApp} from './context';
import {Action,ErrorBox,Modal} from './components';
import {Pagination,usePage} from './pagination';

type Fields={name:string;category_id:string;brand:string;description:string;image_url:string;daily_rate:number;damaged_rate:number;lost_rate:number;active:boolean};
type Photo={id:string;name:string;hash:string;state:'WAITING'|'SUCCESS'|'FAILED'|'UNCERTAIN';primary?:boolean;url?:string;error?:string;file?:File};
type Draft={origin?:string;operation:string;productId?:string;fields:Fields;specs:string;photos:Photo[];pending?:Record<string,unknown>};
type ImageResult={id:string;type_id:string;image_url:string;primary_image_url:string};
const message=(error:unknown)=>(error as Error).message;
function requireSession(original:string|null){if(token()!==original)throw new Error('Phiên đăng nhập đã thay đổi. Đăng nhập lại tài khoản ban đầu để tiếp tục.');}

export function ProductForm({value,categories,onClose}:{value:EquipmentType|null;categories:Category[];onClose:()=>void}){
 const {user}=useApp();const key=`echo-rent:product-editor:${user?.id}:${value?.id||'new'}`;
 const [initial]=useState<Draft>(()=>{try{const d=JSON.parse(localStorage.getItem(key)||'null');if(d?.operation&&d.fields&&Array.isArray(d.photos))return d;}catch{/* Storage is optional. */}
  return {operation:crypto.randomUUID(),productId:value?.id,fields:{name:value?.name||'',category_id:value?.category_id||'',brand:value?.brand||'',description:value?.description||'',image_url:value?.image_url||'',daily_rate:value?.daily_rate||100000,damaged_rate:value?.damaged_rate||0,lost_rate:value?.lost_rate||0,active:value?.active??true},specs:Object.entries(value?.specifications||{}).map(([k,v])=>`${k}: ${v}`).join('\n'),photos:[]};});
 const [fields,setFields]=useState(initial.fields),[specs,setSpecs]=useState(initial.specs),[productId,setProductId]=useState(initial.productId),[photos,setPhotos]=useState<Photo[]>(initial.photos),[notice,setNotice]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[replaceCover,setReplaceCover]=useState(false),[selecting,setSelecting]=useState(false);
 const gallery=usePage<{id:string;image_url:string}>('equipment',`/admin/types/${productId||'pending'}/images`,{},0,Boolean(productId));
 const pending=useRef(initial.pending),idRef=useRef(productId),cover=useRef(fields.image_url),photosRef=useRef(photos),alive=useRef(true);
 const updatePhotos=(rows:Photo[])=>{photosRef.current=rows;setPhotos(rows);};
 function photoState(id:string,patch:Partial<Photo>){updatePhotos(photosRef.current.map(row=>row.id===id?{...row,...patch}:row));}
 const origin=initial.origin?.startsWith(`echo-rent:product-editor:${user?.id}:`)?initial.origin:key;
 function persist(){try{const serialized=JSON.stringify({origin,operation:initial.operation,productId:idRef.current,fields:{...fields,image_url:cover.current},specs,pending:pending.current,photos:photosRef.current.map(({file,...row})=>row)});for(const target of new Set([key,origin,...(idRef.current?[`echo-rent:product-editor:${user?.id}:${idRef.current}`]:[])]))localStorage.setItem(target,serialized);}catch{/* Never persist File bytes; continue in memory. */}}
 useEffect(()=>{persist();},[fields,specs,photos,productId]);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
 // Reopen an interrupted create by its stable operation ID, including after reload.
 useEffect(()=>{if(idRef.current||!pending.current)return;let active=true;api<EquipmentType>('equipment',`/admin/product-operations/${initial.operation}`).then(saved=>{if(active){idRef.current=saved.id;setProductId(saved.id);cover.current=saved.image_url;pending.current=undefined;setNotice('Thông tin sản phẩm đã được lưu. Bạn có thể tiếp tục tải ảnh.');}}).catch(()=>{});return()=>{active=false;};},[]);
 async function selectPhotos(files:FileList|null){if(!files)return;setError('');setSelecting(true);try{
  updatePhotos(photosRef.current.filter(p=>p.state!=='FAILED'));
  const selected=Array.from(files);if(selected.length+photosRef.current.filter(p=>p.file).length>20)throw new Error('Chọn tối đa 20 ảnh mỗi lần chỉnh sửa.');
  for(const file of selected){if(file.size>5*1024*1024){updatePhotos([...photosRef.current,{id:crypto.randomUUID(),name:file.name,hash:`oversize:${file.name}:${file.size}`,file,state:'FAILED',error:'Ảnh tối đa 5 MB. Chọn lại ảnh khác.'}]);continue;}const bytes=await file.arrayBuffer();const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(x=>x.toString(16).padStart(2,'0')).join('');if(!alive.current)return;
   const previous=photosRef.current.find(p=>p.hash===hash);if(previous){if(previous.state!=='SUCCESS')photoState(previous.id,{file});continue;}updatePhotos([...photosRef.current,{id:crypto.randomUUID(),name:file.name,hash,file,state:'WAITING'}]);
  }
 }catch(e){setError(message(e));}finally{setSelecting(false);}}
 async function uploadPhotos(credential:string|null){let failed=false;
  for(const row of [...photosRef.current]){if(row.state==='SUCCESS')continue;requireSession(credential);let result:ImageResult|undefined;
   try{
    if(row.state==='UNCERTAIN'){try{result=await api<ImageResult>('equipment',`/admin/image-operations/${row.id}`);}catch(e){if(!(e instanceof HttpError&&e.status===404))throw e;}requireSession(credential);}
    if(!result){if(!row.file){failed=true;photoState(row.id,{error:'Chọn lại đúng file này để tiếp tục.'});continue;}const primary=row.primary??(!cover.current||(replaceCover&&!photosRef.current.some(p=>p.state==='SUCCESS')));photoState(row.id,{primary,state:'UNCERTAIN',error:undefined});persist();const body=new FormData();body.append('file',row.file);body.append('operation_id',row.id);body.append('set_primary',String(primary));requireSession(credential);result=await api<ImageResult>('equipment',`/admin/types/${idRef.current}/image`,{method:'POST',body});}
    requireSession(credential);if(result.type_id!==idRef.current)throw new Error('Kết quả upload không thuộc sản phẩm này.');cover.current=result.primary_image_url;photoState(row.id,{state:'SUCCESS',url:result.image_url,error:undefined});gallery.reload();setFields(current=>({...current,image_url:result!.primary_image_url}));persist();
   }catch(e){const definite=e instanceof HttpError&&e.status>=400&&e.status<500&&![401,408,429].includes(e.status);photoState(row.id,{state:definite?'FAILED':'UNCERTAIN',error:message(e)});persist();failed=true;if(!definite)break;}
  }
  return !failed&&photosRef.current.every(p=>p.state==='SUCCESS');
 }
 async function run(uploadOnly=false){if(busy||selecting)return;setBusy(true);setError('');const credential=token();try{
  if(!uploadOnly){const specifications=Object.fromEntries(specs.split('\n').filter(l=>l.trim()).map(line=>{const i=line.indexOf(':');if(i<1)throw new Error('Thông số cần có dạng tên: giá trị');return [line.slice(0,i).trim(),line.slice(i+1).trim()];}));const body={...fields,image_url:cover.current,specifications};
   if(!idRef.current){let saved:EquipmentType|undefined;if(pending.current){try{saved=await api<EquipmentType>('equipment',`/admin/product-operations/${initial.operation}`);}catch(e){if(!(e instanceof HttpError&&e.status===404))throw e;}requireSession(credential);}
    if(!saved){pending.current=pending.current||body;persist();try{requireSession(credential);saved=await api<EquipmentType>('equipment','/admin/types',{method:'POST',body:JSON.stringify({...pending.current,operation_id:initial.operation})});}catch(e){if(e instanceof HttpError&&e.status>=400&&e.status<500&&![401,408,429].includes(e.status))pending.current=undefined;persist();throw e;}}
    requireSession(credential);const changed=JSON.stringify(pending.current)!==JSON.stringify(body);
    // Retain the confirmed identity even if saving subsequent edits fails.
    idRef.current=saved.id;setProductId(saved.id);pending.current=undefined;persist();
    if(changed){saved=await api<EquipmentType>('equipment',`/admin/types/${saved.id}`,{method:'PUT',body:JSON.stringify(body)});requireSession(credential);}
    cover.current=saved.image_url;persist();
   }else{requireSession(credential);const saved=await api<EquipmentType>('equipment',`/admin/types/${idRef.current}`,{method:'PUT',body:JSON.stringify(body)});requireSession(credential);cover.current=saved.image_url;}
   setNotice('Thông tin sản phẩm đã được lưu.');
  }
  requireSession(credential);const complete=await uploadPhotos(credential);if(!alive.current)return;
  if(complete){try{for(const target of new Set([key,origin,`echo-rent:product-editor:${user?.id}:${idRef.current}`]))localStorage.removeItem(target);}catch{/* Optional storage. */}window.dispatchEvent(new Event('echo-rent:products-changed'));onClose();}else setNotice('Thông tin sản phẩm đã được lưu. Một số ảnh chưa tải xong; chọn lại ảnh lỗi hoặc thử lại ảnh chưa tải.');
 }catch(e){setError(message(e));if(idRef.current)setNotice('Thông tin sản phẩm đã được lưu. Bạn có thể thử lại riêng phần ảnh.');}finally{if(alive.current)setBusy(false);}}
 return <Modal title={productId?'Chỉnh sửa loại thiết bị':'Thêm loại thiết bị'} onClose={onClose}><fieldset disabled={busy} style={{border:0,padding:0,margin:0}}><label>Tên thiết bị<input value={fields.name} onChange={e=>setFields({...fields,name:e.target.value})}/></label><label>Danh mục sản phẩm<select value={fields.category_id} onChange={e=>setFields({...fields,category_id:e.target.value})}><option value="">Chọn danh mục</option>{categories.map(c=><option key={c.id} value={c.id}>{c.name}{c.status==='INACTIVE'?' (ngừng hoạt động)':''}</option>)}</select></label><label>Thương hiệu<input maxLength={150} value={fields.brand} onChange={e=>setFields({...fields,brand:e.target.value})}/></label><label>Thông số kỹ thuật<textarea placeholder="Mỗi dòng: tên thông số: giá trị" value={specs} onChange={e=>setSpecs(e.target.value)}/></label><label>Mô tả sản phẩm<textarea aria-label="Mô tả sản phẩm" rows={5} maxLength={5000} placeholder="Công dụng, tính năng chính và nhu cầu thuê phù hợp." value={fields.description} onChange={e=>setFields({...fields,description:e.target.value})}/></label><label>Ảnh sản phẩm<input type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={e=>void selectPhotos(e.target.files)}/></label>{fields.image_url&&<img src={fields.image_url} alt="Ảnh đại diện hiện tại" style={{maxHeight:120,maxWidth:'100%'}}/>}<label className="checkbox"><input type="checkbox" checked={replaceCover} onChange={e=>setReplaceCover(e.target.checked)}/>Thay ảnh đại diện bằng ảnh tải lên đầu tiên</label><label>Đường dẫn ảnh HTTPS (tùy chọn)<input value={fields.image_url} onChange={e=>{cover.current=e.target.value;setFields({...fields,image_url:e.target.value});}}/></label>{([['daily_rate','Giá thuê / 24 giờ'],['damaged_rate','Bồi thường hỏng'],['lost_rate','Bồi thường mất']] as const).map(([k,l])=><label key={k}>{l} (VND)<input type="number" min={k==='daily_rate'?1:0} step={1000} value={fields[k]} onChange={e=>setFields({...fields,[k]:Number(e.target.value)})}/></label>)}<label className="checkbox"><input type="checkbox" checked={fields.active} onChange={e=>setFields({...fields,active:e.target.checked})}/>Đang hoạt động</label></fieldset>{productId&&<section><h3>Ảnh sản phẩm đã lưu</h3><ErrorBox message={gallery.error}/><div className="evidence-grid">{gallery.rows.map(image=><div key={image.id}><img src={image.image_url} alt="Ảnh sản phẩm đã lưu" style={{maxHeight:100,maxWidth:'100%'}}/><button disabled={busy} onClick={()=>{cover.current=image.image_url;setFields(current=>({...current,image_url:image.image_url}));}}>Dùng làm ảnh đại diện</button></div>)}</div><Pagination data={gallery.data} onPage={gallery.setPage} onSize={n=>gallery.change('page_size',String(n))}/></section>}{notice&&<p role="status">{notice}</p>}<ErrorBox message={error}/>{photos.map(p=><div key={p.id}><span>{p.name} · {p.state==='SUCCESS'?'Đã tải':p.state==='UNCERTAIN'?'Cần xác minh':p.state==='FAILED'?'Chưa tải được':'Chờ tải'}</span>{p.error&&<ErrorBox message={p.error}/>} {(p.state==='WAITING'||p.state==='FAILED')&&<button disabled={busy} onClick={()=>updatePhotos(photosRef.current.filter(row=>row.id!==p.id))}>Bỏ ảnh {p.name}</button>}</div>)}<Action className="primary" disabled={busy||selecting} onClick={()=>run()}>Lưu loại thiết bị</Action>{productId&&photos.some(p=>p.state!=='SUCCESS')&&<Action disabled={busy||selecting} onClick={()=>run(true)}>Thử lại ảnh chưa tải</Action>}</Modal>;
}
