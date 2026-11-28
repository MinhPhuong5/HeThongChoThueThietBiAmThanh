import {useEffect,useState,type FormEvent} from 'react';
import {Plus,Search} from 'lucide-react';
import {api,post,type Category} from './api';
import {Action,Empty,ErrorBox,Modal} from './components';

export function Categories(){
 const [rows,setRows]=useState<Category[]>([]),[search,setSearch]=useState(''),[error,setError]=useState('');
 const [editing,setEditing]=useState<Category|null>(null),[creating,setCreating]=useState(false);
 const load=()=>api<Category[]>('equipment',`/admin/categories?q=${encodeURIComponent(search)}`).then(setRows).catch(e=>setError(e.message));
 useEffect(()=>{let active=true;api<Category[]>('equipment',`/admin/categories?q=${encodeURIComponent(search)}`).then(data=>{if(active){setRows(data);setError('');}}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;};},[search]);
 return <><div className="section-heading"><h1>Danh mục sản phẩm</h1><button className="primary" onClick={()=>setCreating(true)}><Plus size={18}/>Thêm danh mục</button></div>
 <label className="search category-search"><Search size={18} aria-hidden="true"/><input aria-label="Tìm danh mục" placeholder="Tìm tên hoặc mã danh mục…" value={search} onChange={e=>setSearch(e.target.value)}/></label>
 <ErrorBox message={error}/><div className="panel table-scroll"><table><thead><tr><th>Mã</th><th>Tên danh mục</th><th>Sản phẩm</th><th>Trạng thái</th><th>Thao tác</th></tr></thead><tbody>{rows.map(row=><tr key={row.id}><td>{row.code}</td><td>{row.name}</td><td>{row.product_count}</td><td>{row.status==='ACTIVE'?'Hoạt động':'Ngừng hoạt động'}</td><td><div className="category-actions"><button onClick={()=>setEditing(row)}>Chỉnh sửa</button><Action onClick={async()=>{await api('equipment',`/admin/categories/${row.id}/status`,{method:'PATCH',body:JSON.stringify({status:row.status==='ACTIVE'?'INACTIVE':'ACTIVE'})});await load();}}>{row.status==='ACTIVE'?'Ngừng hoạt động':'Kích hoạt lại'}</Action></div></td></tr>)}</tbody></table>{!rows.length&&!error&&<Empty>Không có danh mục phù hợp</Empty>}</div>
 {(creating||editing)&&<CategoryForm value={editing} onClose={()=>{setCreating(false);setEditing(null);load();}}/>}</>;
}

function CategoryForm({value,onClose}:{value:Category|null;onClose:()=>void}){
 const [data,setData]=useState({code:value?.code||'',name:value?.name||'',description:value?.description||'',status:value?.status||'ACTIVE'}),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 async function submit(event:FormEvent){event.preventDefault();setBusy(true);setError('');try{if(value)await api('equipment',`/admin/categories/${value.id}`,{method:'PUT',body:JSON.stringify(data)});else await post('equipment','/admin/categories',data);onClose();}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 return <Modal title={value?'Chỉnh sửa danh mục':'Thêm danh mục'} onClose={onClose}><form onSubmit={submit}><label>Mã danh mục<input required minLength={2} maxLength={50} pattern="[A-Z][A-Z0-9_]+" value={data.code} onChange={e=>setData({...data,code:e.target.value.toUpperCase()})}/></label><label>Tên danh mục<input required minLength={2} maxLength={150} value={data.name} onChange={e=>setData({...data,name:e.target.value})}/></label><label>Mô tả<textarea maxLength={5000} value={data.description} onChange={e=>setData({...data,description:e.target.value})}/></label><label>Trạng thái<select value={data.status} onChange={e=>setData({...data,status:e.target.value as Category['status']})}><option value="ACTIVE">Hoạt động</option><option value="INACTIVE">Ngừng hoạt động</option></select></label><ErrorBox message={error}/><button className="primary" disabled={busy}>{busy?'Đang lưu…':'Lưu danh mục'}</button></form></Modal>;
}
