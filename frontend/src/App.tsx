import {Refunds} from './refunds';
import {Customers,Operations,SystemHealth} from './administration';
import {useEffect,useState,type FormEvent,type ReactNode} from 'react';
import {BrowserRouter,Link,NavLink,Navigate,Route,Routes,useNavigate,useLocation} from 'react-router-dom';
import {AudioLines,CalendarDays,ChevronRight,ClipboardList,FileText,Headphones,LayoutDashboard,LogOut,Menu,Package,ShoppingBag,Wallet,X} from 'lucide-react';
import {type User} from './api';
import {token,setToken} from './session';
import {login,registerAccount,currentUser,AuthError} from './auth-api';
import {useWorkspaceState,safeReturnPath,lastRoute,rememberRoute} from './workspace-state';
import {AppContext,useApp} from './context';
import {Catalog,Cart} from './catalog';
import {Debts,Receipts,Rentals} from './rentals';
import {Categories} from './categories';
import {IntentRecovery} from './intent-recovery';
import {Dashboard,Finance,Inventory,Schedule} from './admin';
import {ErrorBox} from './components';
import './styles.css';
import './auth.css';

export function Guard({children,admin=false}:{children:ReactNode;admin?:boolean}){const {user}=useApp();const location=useLocation();return !user?<Navigate to="/login" replace state={{from:location.pathname+location.search}}/>:admin&&user.role!=='ADMIN'?<Navigate to="/" replace/>:<>{children}</>;}

function Shell(){
 const {user,setUser,cart,setCart,setRentalWindow}=useApp();
 const location=useLocation();
 useEffect(()=>{if(user)rememberRoute(user.id,location.pathname+location.search);},[user?.id,location.pathname,location.search]);const [menu,setMenu]=useState(false);const isAdmin=user?.role==='ADMIN';const navigate=useNavigate();
 const nav=[{path:'/',label:'Khám phá thiết bị',icon:Headphones},{path:'/rentals',label:isAdmin?'Quản lý đơn thuê':'Đơn thuê của tôi',icon:ClipboardList},{path:'/debts',label:isAdmin?'Quản lý công nợ':'Công nợ của tôi',icon:Wallet},{path:'/receipts',label:'Chứng từ thanh toán',icon:FileText},{path:'/refunds',label:'Hoàn tiền',icon:Wallet}];
 const adminNav=[{path:'/admin/system',label:'Sức khỏe hệ thống',icon:LayoutDashboard},{path:'/admin/customers',label:'Khách hàng',icon:ClipboardList},{path:'/admin/operations',label:'Thao tác hệ thống',icon:LayoutDashboard},{path:'/admin/categories',label:'Danh mục sản phẩm',icon:Package},{path:'/admin',label:'Tổng quan',icon:LayoutDashboard},{path:'/rentals',label:'Quản lý đơn thuê',icon:ClipboardList},{path:'/debts',label:'Quản lý công nợ',icon:Wallet},{path:'/receipts',label:'Chứng từ thanh toán',icon:FileText},{path:'/admin/equipment',label:'Thiết bị & bảng giá',icon:Package},{path:'/admin/schedule',label:'Lịch thuê thiết bị',icon:CalendarDays},{path:'/refunds',label:'Hoàn tiền',icon:Wallet},{path:'/admin/finance',label:'Thanh toán',icon:Wallet}];
 return <div className="app-shell"><aside className={`sidebar ${menu?'open':''}`}><Link className="brand" to={isAdmin?'/admin':'/'} onClick={()=>setMenu(false)}><span><AudioLines/></span><div>Echo Rent</div></Link><button className="mobile-close icon-button" aria-label="Đóng menu" onClick={()=>setMenu(false)}><X/></button><div className="sidebar-content"><nav aria-label={isAdmin?'Chức năng quản trị':'Chức năng khách hàng'}>{(isAdmin?adminNav:nav).map(n=><NavLink key={n.path} to={n.path} end onClick={()=>setMenu(false)}><n.icon size={19}/>{n.label}</NavLink>)}</nav></div><div className="account">{user?<><div className="avatar">{user.name.slice(0,1).toUpperCase()}</div><div className="grow"><strong>{user.name}</strong><small>{isAdmin?'Quản trị viên':'Khách hàng'}</small></div><button className="logout-button" aria-label="Đăng xuất" onClick={()=>{setToken(null);setCart([]);setRentalWindow?.({start:'',end:''});setUser(null);navigate('/login',{replace:true});}}><LogOut size={18}/><span>Đăng xuất</span></button></>:<Link to="/login">Đăng nhập tài khoản <ChevronRight size={16}/></Link>}</div></aside>{menu&&<div className="mobile-backdrop" onClick={()=>setMenu(false)}/>}
 <div className="workspace"><header className={`topbar ${isAdmin?'admin-topbar':''}`}><button className="mobile-menu icon-button" aria-label="Mở menu" onClick={()=>setMenu(true)}><Menu/></button>{!isAdmin&&<><Link to="/cart" className="cart-link"><ShoppingBag size={19}/><span>Giỏ thuê</span><b>{cart.reduce((s,i)=>s+i.quantity,0)}</b></Link></>}</header><main className="main"><IntentRecovery/><Routes><Route path="/" element={isAdmin?<Navigate to="/admin" replace/>:<Catalog/>}/><Route path="/cart" element={isAdmin?<Navigate to="/admin" replace/>:<Cart/>}/><Route path="/rentals" element={<Guard><Rentals/></Guard>}/><Route path="/debts" element={<Guard><Debts/></Guard>}/><Route path="/receipts" element={<Guard><Receipts/></Guard>}/><Route path="/refunds" element={<Guard><Refunds/></Guard>}/><Route path="/admin" element={<Guard admin><Dashboard/></Guard>}/><Route path="/admin/system" element={<Guard admin><SystemHealth/></Guard>}/><Route path="/admin/customers" element={<Guard admin><Customers/></Guard>}/><Route path="/admin/operations" element={<Guard admin><Operations/></Guard>}/><Route path="/admin/categories" element={<Guard admin><Categories/></Guard>}/><Route path="/admin/equipment" element={<Guard admin><Inventory/></Guard>}/><Route path="/admin/schedule" element={<Guard admin><Schedule/></Guard>}/><Route path="/admin/finance" element={<Guard admin><Finance/></Guard>}/><Route path="/payment-return" element={<PaymentReturn/>}/><Route path="*" element={<div className="empty"><h1>Không tìm thấy trang</h1><Link to="/">Về danh mục thiết bị</Link></div>}/></Routes></main></div></div>;
}

function AuthLayout({children}:{children:ReactNode}){
 return <main className="auth-entry"><div className="auth-card"><header className="auth-entry-header"><Link className="auth-entry-brand" to="/login"><span><AudioLines size={26}/></span>Echo Rent</Link></header>{children}</div></main>;
}

export function AppRoutes(){
 const {user}=useApp();const location=useLocation();
 return <Routes><Route path="/login" element={<AuthLayout><Auth key="login"/></AuthLayout>}/><Route path="/register" element={<AuthLayout><Auth key="register" initialMode="register"/></AuthLayout>}/><Route path="/*" element={user?<Shell/>:<Navigate to="/login" replace state={{from:location.pathname+location.search}}/>}/></Routes>;
}

export function Auth({initialMode='login'}:{initialMode?:'login'|'register'}){
 const {user,setUser,authNotice,setAuthNotice}=useApp();
 const navigate=useNavigate();const location=useLocation();
 function destination(account:User){
  const requested=safeReturnPath(location.state?.from)||lastRoute(account.id);
  const path=requested?.split(/[?#]/)[0];
  if(account.role==='ADMIN')return requested&&(path==='/admin'||path?.startsWith('/admin/')||['/rentals','/debts','/receipts','/refunds'].includes(path||''))?requested:'/admin';
  return requested&&path!=='/admin'&&!path?.startsWith('/admin/')?requested:'/';
 }
 const [register,setRegister]=useState(initialMode==='register');
 const [name,setName]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState('');
 const [error,setError]=useState(''),[busy,setBusy]=useState(false);
 if(user)return <Navigate to={destination(user)} replace/>;
 function switchMode(next:boolean){setRegister(next);setError('');navigate(next?'/register':'/login');}
 async function submit(e:FormEvent){
  e.preventDefault();setError('');setBusy(true);
  try{
   if(register)await registerAccount({name,email,password});
   const result=await login({email,password});
   setToken(result.access_token);setAuthNotice?.('');setUser(result.user);navigate(destination(result.user),{replace:true});
  }catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 return <section className="auth-form" aria-label="Tài khoản">
  <h2>{register?'Tạo tài khoản':'Đăng nhập'}</h2>
  <form onSubmit={submit}>
   {register&&<label>Họ và tên<input required minLength={2} maxLength={150} autoComplete="name" value={name} onChange={e=>setName(e.target.value)}/></label>}
   <label>Email<input required type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
   <label>Mật khẩu<input required type="password" minLength={10} maxLength={128} autoComplete={register?'new-password':'current-password'} value={password} onChange={e=>setPassword(e.target.value)}/></label>
   <ErrorBox message={error||authNotice||''}/>
   <button className="primary full" disabled={busy}>{busy?'Đang xử lý…':register?'Đăng ký tài khoản':'Đăng nhập'}</button>
  </form>
  <div className="auth-toggle">{!register&&<span>Chưa có tài khoản ?</span>}<button className="text-button" onClick={()=>switchMode(!register)}>{register?'Đăng nhập':'Đăng ký ngay'}</button></div>
 </section>;
}

function PaymentReturn(){return <section className="panel payment-return"><Wallet size={42}/><h1>Đã quay về từ VNPAY</h1><p>Hệ thống đang chờ xác minh giao dịch từ cổng thanh toán. Kết quả trên trình duyệt không được dùng để xác nhận đã thu tiền.</p><Link className="button primary" to="/rentals">Kiểm tra trạng thái đơn thuê</Link><Link className="button" to="/debts">Xem công nợ</Link></section>;}

export default function App(){
 const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(true),[restoreError,setRestoreError]=useState(''),[attempt,setAttempt]=useState(0);
 const workspace=useWorkspaceState(user?.id);
 const [authNotice,setAuthNotice]=useState('');
 useEffect(()=>{function expired(){setAuthNotice('Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.');setUser(null);}window.addEventListener('echo-rent:session-expired',expired);return()=>window.removeEventListener('echo-rent:session-expired',expired);},[]);
 useEffect(()=>{
  let active=true;setLoading(true);setRestoreError('');
  if(!token()){setLoading(false);return;}
  currentUser().then(account=>{if(active)setUser(account);}).catch(error=>{
   if(!active)return;
   if(error instanceof AuthError&&(error.status===401)){setToken(null);setAuthNotice('Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.');}
   else setRestoreError('Không thể khôi phục phiên. Vui lòng thử lại.');
  }).finally(()=>{if(active)setLoading(false);});
  return()=>{active=false;};
 },[attempt]);
 if(loading||!workspace.ready)return <div className="loading">Đang tải…</div>;
 if(restoreError)return <main className="auth-entry"><section className="auth-card"><ErrorBox message={restoreError}/><button className="primary full" onClick={()=>setAttempt(value=>value+1)}>Thử lại</button></section></main>;
 return <AppContext.Provider value={{user,setUser,authNotice,setAuthNotice,...workspace}}><BrowserRouter><AppRoutes/></BrowserRouter></AppContext.Provider>;
}
