import {quoteFixture} from './test-quote-fixture';
import {setToken,token} from './session';
import {afterEach,describe,expect,it,vi} from 'vitest';
import {useState} from 'react';
import axios from 'axios';
vi.mock('axios',()=>({default:{post:vi.fn(),get:vi.fn(),isAxiosError:(error:unknown)=>Boolean((error as {isAxiosError?:boolean})?.isAxiosError)}}));
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Route,Routes} from 'react-router-dom';
import App,{Auth,Guard,AppRoutes} from './App';
import {AppContext} from './context';
import {Badge} from './components';
import {Cart,Catalog} from './catalog';
import {money,api,type User} from './api';

afterEach(()=>{cleanup();vi.resetAllMocks();vi.unstubAllGlobals();sessionStorage.clear();localStorage.clear();setToken(null);});
function context(user:User|null=null){return {user,setUser:vi.fn(),cart:[],setCart:vi.fn()};}
function SessionTestApp(){
 const [user,setUser]=useState<User|null>(null);
 return <AppContext.Provider value={{...context(),user,setUser}}><MemoryRouter initialEntries={['/login']}><AppRoutes/></MemoryRouter></AppContext.Provider>;
}
describe('Route authorization',()=>{
 it.each(['/','/cart','/login'])('opens the admin dashboard when restoring an admin session at %s',async(path)=>{
   setToken('admin-entry-test-token');
   sessionStorage.setItem('echo-rent:route:admin-entry','/cart');
   vi.mocked(axios.get).mockResolvedValue({data:{id:'admin-entry',name:'Admin',email:'admin@example.test',role:'ADMIN'}});
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/admin/dashboard')?{orders:[],outstanding:0,pending_operations:0}:[]})));
   window.history.replaceState(null,'',path);
   render(<App/>);
   expect(await screen.findByRole('main',{name:'Tổng quan'})).toBeInTheDocument();
   expect(window.location.pathname).toBe('/admin');
   expect(screen.queryByRole('heading',{level:1})).not.toBeInTheDocument();
   expect(screen.queryByRole('button',{name:'Xem tất cả'})).not.toBeInTheDocument();
   await screen.findByText('Chưa có thao tác');
 });
 it('sends a fresh admin login to management even when the requested return page is the customer catalogue',async()=>{
   vi.mocked(axios.post).mockResolvedValue({data:{access_token:'fresh-admin-test-token',user:{id:'fresh-admin',name:'Admin',email:'admin@example.test',role:'ADMIN'}}});
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/admin/dashboard')?{orders:[],outstanding:0,pending_operations:0}:[]})));
   render(<SessionTestApp/>);
   fireEvent.change(screen.getByLabelText('Email'),{target:{value:'admin@example.test'}});
   fireEvent.change(screen.getByLabelText('Mật khẩu'),{target:{value:'long-test-password'}});
   fireEvent.submit(screen.getByLabelText('Email').closest('form')!);
   expect(await screen.findByRole('main',{name:'Tổng quan'})).toBeInTheDocument();
   expect(screen.getByRole('navigation',{name:'Chức năng quản trị'})).toBeInTheDocument();
   expect(screen.queryByRole('button',{name:'Xem tất cả'})).not.toBeInTheDocument();
   await screen.findByText('Chưa có thao tác');
 });

 it('restores dates before rendering the cart and keeps navigation on the selected page',async()=>{
   setToken('navigation-test-token');
   const account={id:'navigation-user',name:'Customer',email:'c@example.test',role:'CUSTOMER'};
   const type={id:'item',name:'Giỏ đã lưu',description:'',image_url:'',daily_rate:120000,active:true};
   localStorage.setItem('echo-rent:draft:navigation-user',JSON.stringify({cart:[{type,quantity:2}],rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00'}}));
   vi.mocked(axios.get).mockResolvedValue({data:account});
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string,options:RequestInit)=>({ok:true,json:async()=>url.endsWith('/cart/quote')?quoteFixture(options):url.includes('/availability?')?{available:4}:[]})));
   window.history.replaceState(null,'','/cart');
   const first=render(<App/>);
   expect(await screen.findByLabelText('Ngày nhận')).toHaveValue('2027-01-10');
   expect(screen.getByLabelText('Ngày trả')).toHaveValue('2027-01-11');
   fireEvent.click(screen.getByRole('link',{name:'Đơn thuê của tôi'}));
   expect(await screen.findByRole('main',{name:'Đơn thuê của tôi'})).toBeInTheDocument();
   expect(window.location.pathname).toBe('/rentals');
   expect(screen.queryByRole('link',{name:'Công nợ của tôi'})).not.toBeInTheDocument();
   expect(screen.queryByRole('link',{name:'Chứng từ thanh toán'})).not.toBeInTheDocument();
   first.unmount();
   render(<App/>);
   expect(await screen.findByRole('main',{name:'Đơn thuê của tôi'})).toBeInTheDocument();
   expect(window.location.pathname).toBe('/rentals');
   fireEvent.click(screen.getByRole('link',{name:/Giỏ thuê/}));
   expect(await screen.findByLabelText('Ngày nhận')).toHaveValue('2027-01-10');
   expect(screen.getByLabelText('Số lượng Giỏ đã lưu')).toHaveValue(2);
   fireEvent.change(screen.getByLabelText('Phường (Hà Nội)'),{target:{value:'dong-da'}});
   fireEvent.change(screen.getByLabelText('Số nhà, tên phố'),{target:{value:'Số 12 phố Thái Hà'}});
   await waitFor(()=>expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeEnabled());
   expect(screen.queryByText(/Còn .*thiết bị/)).not.toBeInTheDocument();
 });

 it('keeps the session and current page when identity restoration has a temporary network error',async()=>{
   setToken('network-test-token');
   vi.mocked(axios.get).mockRejectedValueOnce({isAxiosError:true,response:{status:503}}).mockResolvedValue({data:{id:'customer',name:'Customer',email:'c@example.test',role:'CUSTOMER'}});
   window.history.replaceState(null,'','/cart');
   render(<App/>);
   expect(await screen.findByRole('alert')).toHaveTextContent('Không thể khôi phục phiên');
   expect(token()).toBe('network-test-token');
   expect(window.location.pathname).toBe('/cart');
   fireEvent.click(screen.getByRole('button',{name:'Thử lại'}));
   expect(await screen.findByRole('main',{name:'Giỏ thuê'})).toBeInTheDocument();
   expect(window.location.pathname).toBe('/cart');
 });
 it('returns to the rental cart with its draft after signing back into an expired session',async()=>{
   const account={id:'resume',name:'Customer',email:'c@example.test',role:'CUSTOMER'};
   const type={id:'item',name:'Loa đã chọn',description:'',image_url:'',daily_rate:120000,active:true};
   localStorage.setItem('echo-rent:draft:resume',JSON.stringify({cart:[{type,quantity:2}],rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00'}}));
   setToken('expired-resume-token');
   vi.mocked(axios.get).mockRejectedValue({isAxiosError:true,response:{status:401}});
   vi.mocked(axios.post).mockResolvedValue({data:{access_token:'resumed-token',user:account}});
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string,options:RequestInit)=>({ok:true,json:async()=>url.endsWith('/cart/quote')?quoteFixture(options):{available:4}})));
   window.history.replaceState(null,'','/cart');
   render(<App/>);
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   fireEvent.change(screen.getByLabelText('Email'),{target:{value:'c@example.test'}});
   fireEvent.change(screen.getByLabelText('Mật khẩu'),{target:{value:'long-test-password'}});
   fireEvent.submit(screen.getByLabelText('Email').closest('form')!);
   expect(await screen.findByText('Loa đã chọn')).toBeInTheDocument();
   expect(window.location.pathname).toBe('/cart');
   expect(screen.getByLabelText('Số lượng Loa đã chọn')).toHaveValue(2);
   expect(screen.getByLabelText('Ngày nhận')).toHaveValue('2027-01-10');
   fireEvent.change(screen.getByLabelText('Phường (Hà Nội)'),{target:{value:'dong-da'}});
   fireEvent.change(screen.getByLabelText('Số nhà, tên phố'),{target:{value:'Số 12 phố Thái Hà'}});
   await waitFor(()=>expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeEnabled());
   expect(screen.queryByText(/Còn .*thiết bị/)).not.toBeInTheDocument();
 });

 it('restores the admin session after reload and exposes a labelled logout action',async()=>{
   sessionStorage.setItem('token','admin-session-test-token');
   vi.mocked(axios.get).mockResolvedValue({data:{id:'admin',name:'Admin',email:'admin@example.test',role:'ADMIN'}});
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/admin/dashboard')?{orders:[],outstanding:0,pending_operations:0}:[]})));
   window.history.replaceState(null,'','/admin');
   render(<App/>);
   expect(await screen.findByRole('main',{name:'Tổng quan'})).toBeInTheDocument();
   expect(screen.getByRole('navigation',{name:'Chức năng quản trị'})).toBeInTheDocument();
   expect(screen.queryByRole('navigation',{name:'Chức năng khách hàng'})).not.toBeInTheDocument();
   expect(screen.queryByRole('link',{name:'Khám phá thiết bị'})).not.toBeInTheDocument();
   expect(screen.queryByRole('link',{name:/Giỏ thuê/})).not.toBeInTheDocument();
   expect(screen.getByRole('link',{name:'Quản lý đơn thuê'})).toBeInTheDocument();
   expect(screen.getByRole('link',{name:'Thiết bị & bảng giá'})).toBeInTheDocument();
   expect(screen.queryByText('KHÔNG GIAN QUẢN TRỊ')).not.toBeInTheDocument();
   expect(screen.queryByText('Quản lý đơn thuê, tài sản và các thao tác đang xử lý.')).not.toBeInTheDocument();
   expect(screen.queryByText('Âm thanh chuyên nghiệp')).not.toBeInTheDocument();
   expect(screen.queryByText('Nhận & trả:',{exact:false})).not.toBeInTheDocument();
   expect(axios.get).toHaveBeenCalledWith('/api/auth/me',{headers:{Authorization:'Bearer admin-session-test-token'}});
   const logout=screen.getByRole('button',{name:'Đăng xuất'});
   expect(logout).toHaveTextContent('Đăng xuất');
   fireEvent.click(logout);
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   expect(sessionStorage.getItem('token')).toBeNull();
 });
 it('clears an expired session and shows login when backend rejects identity',async()=>{
   sessionStorage.setItem('token','expired-test-token');
   vi.mocked(axios.get).mockRejectedValue({isAxiosError:true,response:{status:401}});
   window.history.replaceState(null,'','/admin');
   render(<App/>);
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   expect(sessionStorage.getItem('token')).toBeNull();
 });
 it('moves from standalone login into the app and removes navigation on logout',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.includes('/auth/login')?{access_token:'unit-login-token',user:{id:'1',name:'Customer',email:'c@example.test',role:'CUSTOMER'}}:[]})));
   vi.mocked(axios.post).mockResolvedValue({data:{access_token:'unit-login-token',user:{id:'1',name:'Customer',email:'c@example.test',role:'CUSTOMER'}}});
   render(<SessionTestApp/>);
   fireEvent.change(screen.getByLabelText('Email'),{target:{value:'c@example.test'}});
   fireEvent.change(screen.getByLabelText('Mật khẩu'),{target:{value:'long-test-password'}});
   fireEvent.submit(screen.getByLabelText('Email').closest('form')!);
   expect(await screen.findByRole('main',{name:'Khám phá thiết bị'})).toBeInTheDocument();
   expect(screen.getByRole('link',{name:'Đơn thuê của tôi'})).toBeInTheDocument();
   expect(token()).toBe('unit-login-token');
   expect(sessionStorage.getItem('token')).toBe('unit-login-token');
   expect(localStorage.getItem('token')).toBeNull();
   fireEvent.click(screen.getByRole('button',{name:'Đăng xuất'}));
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
   expect(token()).toBeNull();
   expect(sessionStorage.getItem('token')).toBeNull();
   expect(axios.post).toHaveBeenCalledWith('/api/auth/login',{email:'c@example.test',password:'long-test-password'});
 });
 it('allows a guest visitor to browse products on the home page',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>[]}));
   render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   expect(screen.getByRole('main',{name:'Khám phá thiết bị'})).toBeInTheDocument();
   expect(screen.getByRole('link',{name:'Đăng nhập'})).toBeInTheDocument();
   expect(screen.getByRole('link',{name:/Giỏ thuê/})).toBeInTheDocument();
   await screen.findByText('Chưa có thiết bị trong danh mục');
 });
 it('redirects a guest visitor to login when opening the cart',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>[]}));
   render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   await screen.findByText('Chưa có thiết bị trong danh mục');
   fireEvent.click(screen.getByRole('link',{name:/Giỏ thuê/}));
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
 });
 it('redirects a guest visitor to login when adding a product to cart from card or detail modal',async()=>{
   const product={id:'guest-speaker',name:'Loa thử nghiệm',description:'Mô tả',image_url:'',daily_rate:100000,stock_count:3,active:true};
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/categories')?[]:[product]})));
   const first=render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   fireEvent.click(await screen.findByRole('button',{name:'Thêm Loa thử nghiệm vào giỏ'}));
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   first.unmount();
   render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   fireEvent.click(await screen.findByRole('button',{name:'Chi tiết Loa thử nghiệm'}));
   fireEvent.click(screen.getByRole('button',{name:'Thêm vào giỏ thuê'}));
   expect(await screen.findByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
 });
 it('opens standalone registration directly',()=>{
   render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/register']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   expect(screen.getByLabelText('Họ và tên')).toBeRequired();
   expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
   fireEvent.click(screen.getByRole('button',{name:'Đăng nhập'}));
   expect(screen.getByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
 });
 it('does not render the application shell when a visitor opens an admin URL',()=>{
   render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/admin/equipment']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   expect(screen.getByRole('heading',{name:'Đăng nhập'})).toBeInTheDocument();
   expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
 });
 it('shows catalogue and application navigation only after authentication',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>[]}));
   render(<AppContext.Provider value={context({id:'1',name:'Customer',email:'c@example.test',role:'CUSTOMER'})}><MemoryRouter initialEntries={['/']}><AppRoutes/></MemoryRouter></AppContext.Provider>);
   expect(screen.getByRole('main',{name:'Khám phá thiết bị'})).toBeInTheDocument();
   expect(screen.getByRole('link',{name:'Đơn thuê của tôi'})).toBeInTheDocument();
   await screen.findByText('Chưa có thiết bị trong danh mục');
 });
 it('redirects unauthenticated user to login',()=>{render(<AppContext.Provider value={context()}><MemoryRouter initialEntries={['/private']}><Routes><Route path="/private" element={<Guard>Private</Guard>}/><Route path="/login" element={<p>Login required</p>}/></Routes></MemoryRouter></AppContext.Provider>);expect(screen.getByText('Login required')).toBeInTheDocument();});
 it('denies customer access to admin view',()=>{render(<AppContext.Provider value={context({id:'1',name:'Customer',email:'c@example.test',role:'CUSTOMER'})}><MemoryRouter initialEntries={['/admin']}><Routes><Route path="/admin" element={<Guard admin>Admin inventory</Guard>}/><Route path="/" element={<p>Catalogue</p>}/></Routes></MemoryRouter></AppContext.Provider>);expect(screen.getByText('Catalogue')).toBeInTheDocument();expect(screen.queryByText('Admin inventory')).not.toBeInTheDocument();});
});
describe('Authentication forms',()=>{
 it('offers registration with required customer fields',()=>{render(<MemoryRouter><Auth/></MemoryRouter>);fireEvent.click(screen.getByRole('button',{name:'Đăng ký ngay'}));expect(screen.getByLabelText('Họ và tên')).toBeRequired();expect(screen.getByLabelText('Email')).toHaveAttribute('type','email');expect(screen.getByLabelText('Mật khẩu')).toHaveAttribute('minlength','10');expect(screen.queryByLabelText('Vai trò')).not.toBeInTheDocument();});
 it('shows backend authentication failure and enables retry',async()=>{vi.mocked(axios.post).mockRejectedValue({isAxiosError:true,response:{status:401,data:{detail:'Email hoặc mật khẩu không đúng'}}});render(<MemoryRouter><Auth/></MemoryRouter>);fireEvent.change(screen.getByLabelText('Email'),{target:{value:'c@example.test'}});fireEvent.change(screen.getByLabelText('Mật khẩu'),{target:{value:'long-test-password'}});fireEvent.submit(screen.getByLabelText('Email').closest('form')!);expect(await screen.findByRole('alert')).toHaveTextContent('Email hoặc mật khẩu không đúng');await waitFor(()=>expect(screen.getByRole('button',{name:'Đăng nhập'})).toBeEnabled());});
});
describe('API and payment display',()=>{
 it('updates datetime values from native input events and loads availability',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string,options:RequestInit)=>({ok:true,json:async()=>url.endsWith('/cart/quote')?quoteFixture(options):{available:4}})));
   const value={...context(),cart:[{type:{id:'type-test',name:'Micro test',description:'',image_url:'',daily_rate:150000,active:true},quantity:2}]};
   render(<AppContext.Provider value={value}><MemoryRouter><Cart/></MemoryRouter></AppContext.Provider>);
   const start=screen.getByLabelText('Ngày nhận') as HTMLInputElement;
   const end=screen.getByLabelText('Ngày trả') as HTMLInputElement;
   // Accessibility/autofill can update the DOM value before dispatching input.
   start.value='2027-01-10';fireEvent.input(start);fireEvent.change(screen.getByLabelText('Giờ nhận'),{target:{value:'10:00'}});
   end.value='2027-01-11';fireEvent.input(end);fireEvent.change(screen.getByLabelText('Giờ trả'),{target:{value:'10:00'}});
   fireEvent.change(screen.getByLabelText('Phường (Hà Nội)'),{target:{value:'dong-da'}});
   fireEvent.change(screen.getByLabelText('Số nhà, tên phố'),{target:{value:'Số 12 phố Thái Hà'}});
   await waitFor(()=>expect(screen.getByRole('button',{name:'Đăng nhập để đặt thuê'})).toBeEnabled());
   expect(screen.queryByText(/Còn .*thiết bị/)).not.toBeInTheDocument();
 });
 it('formats integer VND without fractional currency',()=>{expect(money(240000)).toBe('240.000 VND');});
 it('translates reservation status',()=>{render(<Badge status="PENDING_PAYMENT"/>);expect(screen.getByText('Lịch sử: chờ thanh toán')).toBeInTheDocument();});
 it('sends bearer identity to backend',async()=>{setToken('test-token-unit-only');const fetcher=vi.fn().mockResolvedValue({ok:true,json:async()=>[]});vi.stubGlobal('fetch',fetcher);await api('rental','/rentals');expect((fetcher.mock.calls[0][1].headers as Headers).get('Authorization')).toBe('Bearer test-token-unit-only');});
 it('maps Pydantic validation errors to a readable message',async()=>{vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:422,json:async()=>({detail:[{msg:'Chọn mốc 30 phút'}]})}));await expect(api('rental','/rentals')).rejects.toThrow('Chọn mốc 30 phút');});
});


describe('Product category navigation',()=>{
 it('combines API categories with search and can return to all products',async()=>{
   const products=[{id:'speaker',name:'Loa hội trường',category_id:'speakers',description:'',image_url:'',daily_rate:100000,active:true},{id:'mic',name:'Micro hội nghị',category_id:'microphones',description:'',image_url:'',daily_rate:50000,active:true}];
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>{const parsed=new URL(url,'http://localhost');return {ok:true,json:async()=>parsed.pathname.endsWith('/categories')?[{id:'speakers',name:'Loa',status:'ACTIVE'},{id:'microphones',name:'Micro',status:'ACTIVE'}]:products.filter(p=>(!parsed.searchParams.get('category_id')||p.category_id===parsed.searchParams.get('category_id'))&&p.name.toLowerCase().includes(parsed.searchParams.get('q')||''))};}));
   const catalogue=render(<AppContext.Provider value={context()}><MemoryRouter><Catalog/></MemoryRouter></AppContext.Provider>);
   fireEvent.click(await screen.findByRole('button',{name:'Loa'}));
   expect(screen.getByRole('button',{name:'Loa hội trường'})).toBeInTheDocument();
   await waitFor(()=>expect(screen.queryByRole('button',{name:'Micro hội nghị'})).not.toBeInTheDocument());
   fireEvent.change(screen.getByLabelText('Tìm thiết bị'),{target:{value:'micro'}});
   expect(await screen.findByText('Không có sản phẩm phù hợp')).toBeInTheDocument();
   fireEvent.click(screen.getByRole('button',{name:'Xem tất cả'}));
   expect(await screen.findByRole('button',{name:'Micro hội nghị'})).toBeInTheDocument();
   expect(screen.queryByRole('button',{name:'Loa hội trường'})).not.toBeInTheDocument();
   expect(screen.queryByText('AUDIO EQUIPMENT')).not.toBeInTheDocument();
   catalogue.unmount();
   render(<AppContext.Provider value={context()}><MemoryRouter><Catalog/></MemoryRouter></AppContext.Provider>);
   expect(screen.getByLabelText('Tìm thiết bị')).toHaveValue('micro');
   expect(await screen.findByRole('button',{name:'Micro hội nghị'})).toBeInTheDocument();
   fireEvent.click(screen.getByRole('button',{name:'Xóa tìm kiếm'}));
   expect(screen.getByLabelText('Tìm thiết bị')).toHaveValue('');
   expect(await screen.findByRole('button',{name:'Loa hội trường'})).toBeInTheDocument();
 });
 it('shows discontinued products in catalog with description view only and blocks quantity and renting',async()=>{
   const product={id:'old-speaker',name:'Loa cũ ngừng bán',category_id:'speakers',brand:'Echo',description:'Mô tả chi tiết loa cũ',image_url:'',daily_rate:120000,stock_count:5,active:false};
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/categories')?[]:[product]})));
   const setCart=vi.fn();
   render(<AppContext.Provider value={{...context({id:'1',name:'Customer',email:'c@example.test',role:'CUSTOMER'}),setCart}}><MemoryRouter><Catalog/></MemoryRouter></AppContext.Provider>);
   expect(await screen.findByText('Sản phẩm ngưng hoạt động')).toBeInTheDocument();
   expect(screen.getByRole('button',{name:'Thêm Loa cũ ngừng bán vào giỏ'})).toBeDisabled();
   fireEvent.click(screen.getByRole('button',{name:'Chi tiết Loa cũ ngừng bán'}));
   expect(screen.getByRole('region',{name:'Mô tả sản phẩm'})).toHaveTextContent('Mô tả chi tiết loa cũ');
   expect(screen.getByRole('status')).toHaveTextContent('Sản phẩm ngưng hoạt động');
   expect(screen.getByLabelText('Số lượng')).toBeDisabled();
   expect(screen.getByRole('button',{name:'Tăng số lượng'})).toBeDisabled();
   expect(screen.getByRole('button',{name:'Giảm số lượng'})).toBeDisabled();
   expect(screen.getByRole('button',{name:'Sản phẩm ngưng hoạt động'})).toBeDisabled();
   expect(setCart).not.toHaveBeenCalled();
 });
});
