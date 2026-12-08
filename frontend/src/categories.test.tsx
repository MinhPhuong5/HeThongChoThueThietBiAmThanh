import {quoteFixture} from './test-quote-fixture';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {Categories} from './categories';
import {Catalog,Cart} from './catalog';
import {AppContext,type CartItem} from './context';
import {Inventory} from './admin';
import {useState} from 'react';

afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear();sessionStorage.clear();});
const category={id:'cat-id',code:'TEST',name:'Danh mục thử',description:'',status:'ACTIVE',product_count:3,created_at:'',updated_at:''};

it('rejects excessive detail quantities until corrected and counts existing cart items',async()=>{
 const product={id:'item',stock_count:2,name:'Loa giới hạn',description:'',image_url:'',daily_rate:120000,active:true};
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/categories')?[category]:[product]})));
 function Harness(){const [cart,setCart]=useState<CartItem[]>([{type:product,quantity:1}]);return <AppContext.Provider value={{user:{id:'cat-customer',name:'Customer',email:'c@example.test',role:'CUSTOMER'},setUser:vi.fn(),cart,setCart}}><MemoryRouter><Catalog/><output aria-label="Trong giỏ">{cart[0].quantity}</output></MemoryRouter></AppContext.Provider>;}
 render(<Harness/>);
 fireEvent.click(await screen.findByRole('button',{name:'Chi tiết Loa giới hạn'}));
 expect(screen.getByLabelText('Số lượng')).toHaveAttribute('max','1');
 fireEvent.change(screen.getByLabelText('Số lượng'),{target:{value:'6'}});
 expect(screen.getByLabelText('Số lượng')).toHaveValue(6);
 expect(screen.getByRole('alert')).toHaveTextContent('Số lượng không được lớn hơn 1 sản phẩm.');
 expect(screen.getByRole('button',{name:'Thêm vào giỏ thuê'})).toBeDisabled();
 expect(screen.getByLabelText('Trong giỏ')).toHaveTextContent('1');
 fireEvent.change(screen.getByLabelText('Số lượng'),{target:{value:'1'}});
 expect(screen.queryByRole('alert')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Thêm vào giỏ thuê'}));
 expect(screen.getByLabelText('Trong giỏ')).toHaveTextContent('2');
 expect(screen.getByRole('button',{name:'Thêm Loa giới hạn vào giỏ'})).toBeDisabled();
 fireEvent.click(screen.getByRole('button',{name:'Chi tiết Loa giới hạn'}));
 expect(screen.getByLabelText('Số lượng')).toBeDisabled();
 expect(screen.getByRole('button',{name:'Thêm vào giỏ thuê'})).toBeDisabled();
});

it('shows server counts, searches and sends category activation updates through the gateway',async()=>{
 const fetcher=vi.fn().mockResolvedValue({ok:true,json:async()=>[category]});vi.stubGlobal('fetch',fetcher);
 render(<Categories/>);
 expect(await screen.findByText('Danh mục thử')).toBeInTheDocument();
 expect(screen.getByText('3')).toBeInTheDocument();
 fireEvent.change(screen.getByLabelText('Tìm danh mục'),{target:{value:'TEST'}});
 await waitFor(()=>expect(fetcher.mock.calls.some(([url])=>url==='/api/equipment/admin/categories?q=TEST')).toBe(true));
 fireEvent.click(screen.getByRole('button',{name:'Ngừng hoạt động'}));
 await waitFor(()=>expect(fetcher.mock.calls.some(([url,options])=>url==='/api/equipment/admin/categories/cat-id/status'&&options.method==='PATCH'&&JSON.parse(options.body).status==='INACTIVE')).toBe(true));
});

it('keeps the category form open and displays duplicate code validation from the API',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async(_url:string,options:RequestInit)=>options.method==='POST'?{ok:false,json:async()=>({detail:'Mã danh mục đã tồn tại'})}:{ok:true,json:async()=>[category]}));
 render(<Categories/>);
 fireEvent.click(screen.getByRole('button',{name:'Thêm danh mục'}));
 fireEvent.change(screen.getByLabelText('Mã danh mục'),{target:{value:'TEST'}});
 fireEvent.change(screen.getByLabelText('Tên danh mục'),{target:{value:'Danh mục mới'}});
 fireEvent.submit(screen.getByLabelText('Mã danh mục').closest('form')!);
 expect(await screen.findByRole('alert')).toHaveTextContent('Mã danh mục đã tồn tại');
 expect(screen.getByRole('dialog')).toBeInTheDocument();
});

it('keeps date selection out of the catalogue and allows choosing product quantity',async()=>{
 const product={id:'item',stock_count:3,category_id:'cat-id',name:'Sản phẩm thử',description:'Mô tả',brand:'Demo',specifications:{Kênh:'2'},image_url:'/demo/test.svg',daily_rate:120000,active:true};
 const fetcher=vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/categories')?[category]:[product]}));
 vi.stubGlobal('fetch',fetcher);
 const setCart=vi.fn();
 render(<AppContext.Provider value={{user:{id:'cat-customer',name:'Customer',email:'c@example.test',role:'CUSTOMER'},setUser:vi.fn(),cart:[],setCart}}><MemoryRouter><Catalog/></MemoryRouter></AppContext.Provider>);
 expect(await screen.findByRole('button',{name:'Sản phẩm thử'})).toBeInTheDocument();
 expect(screen.queryByLabelText('Ngày nhận')).not.toBeInTheDocument();
 expect(screen.queryByLabelText('Ngày trả')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Chi tiết Sản phẩm thử'}));
 expect(screen.getByText('Demo')).toBeInTheDocument();
 expect(screen.getByText('Kênh')).toBeInTheDocument();
 fireEvent.change(screen.getByLabelText('Số lượng'),{target:{value:'2'}});
 fireEvent.click(screen.getByRole('button',{name:'Thêm vào giỏ thuê'}));
 expect(setCart).toHaveBeenCalledWith([{type:product,quantity:2}]);
 expect(fetcher.mock.calls.some(([url])=>url.includes('/availability'))).toBe(false);
});

it('checks availability in the rental cart and prevents booking unavailable quantities',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string,options:RequestInit)=>({ok:true,json:async()=>url.endsWith('/cart/quote')?quoteFixture(options,0):{available:0}})));
 const product={id:'item',category_id:'cat-id',name:'Sản phẩm thử',description:'',image_url:'',daily_rate:120000,active:true};
 render(<AppContext.Provider value={{user:null,setUser:vi.fn(),cart:[{type:product,quantity:1}],setCart:vi.fn()}}><MemoryRouter><Cart/></MemoryRouter></AppContext.Provider>);
 fireEvent.change(screen.getByLabelText('Ngày nhận'),{target:{value:'2027-01-10'}});
 fireEvent.change(screen.getByLabelText('Giờ nhận'),{target:{value:'10:00'}});
 fireEvent.change(screen.getByLabelText('Ngày trả'),{target:{value:'2027-01-11'}});
 fireEvent.change(screen.getByLabelText('Giờ trả'),{target:{value:'10:00'}});
 expect(screen.queryByText(/Còn .*thiết bị/)).not.toBeInTheDocument();
 expect(await screen.findByRole('button',{name:'Đăng nhập để đặt thuê'})).toBeDisabled();
});

it('repairs unsupported old draft times without showing a warning by the booking button',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string,options:RequestInit)=>({ok:true,json:async()=>url.endsWith('/cart/quote')?quoteFixture(options):{available:4}})));
 const product={id:'item',name:'Sản phẩm thử',description:'',image_url:'',daily_rate:120000,active:true};
 render(<AppContext.Provider value={{user:null,setUser:vi.fn(),cart:[{type:product,quantity:1}],setCart:vi.fn(),rentalWindow:{start:'2027-01-10T15:34',end:'2027-01-11T10:00'}}}><MemoryRouter><Cart/></MemoryRouter></AppContext.Provider>);
 expect((screen.getByLabelText('Giờ nhận') as HTMLSelectElement).value).toMatch(/:(00|30)$/);
 expect(await screen.findByRole('button',{name:'Đăng nhập để đặt thuê'})).toBeDisabled();
 expect(screen.queryByRole('alert')).not.toBeInTheDocument();
 fireEvent.change(screen.getByLabelText('Giờ nhận'),{target:{value:'16:00'}});
 fireEvent.change(screen.getByLabelText('Phường (Hà Nội)'),{target:{value:'hoan-kiem'}});
 fireEvent.change(screen.getByLabelText('Số nhà, tên phố'),{target:{value:'Số 15 phố Hàng Bài'}});
   await waitFor(()=>expect(screen.getByRole('button',{name:'Đăng nhập để đặt thuê'})).toBeEnabled());
 expect(screen.queryByText(/Còn .*thiết bị/)).not.toBeInTheDocument();
});

it('shows physical stock in the catalogue regardless of the saved rental interval',async()=>{
 const product={id:'item',stock_count:3,name:'Sản phẩm thử',description:'',image_url:'',daily_rate:120000,active:true};
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/categories')?[category]:[product]})));
 render(<AppContext.Provider value={{user:null,setUser:vi.fn(),cart:[],setCart:vi.fn(),rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00'}}}><MemoryRouter><Catalog/></MemoryRouter></AppContext.Provider>);
 expect(await screen.findByText('Còn 3 sản phẩm')).toBeInTheDocument();
 expect(screen.queryByLabelText('Ngày nhận')).not.toBeInTheDocument();
});

it('uses category IDs from the API when editing a product and preserves its specifications',async()=>{
 const product={id:'item',category_id:'cat-id',name:'Sản phẩm quản lý',brand:'Demo',description:'Mô tả',specifications:{Kênh:'2'},image_url:'',daily_rate:120000,damaged_rate:200000,lost_rate:500000,active:true};
 const fetcher=vi.fn().mockImplementation(async(url:string,options:RequestInit)=>({ok:true,json:async()=>options.method==='PUT'?{}:url.endsWith('/admin/categories')?[category,{...category,id:'another',code:'OTHER',name:'Danh mục khác'}]:url.split('?')[0].endsWith('/admin/types')?{items:[product],page:1,page_size:20,total:1,total_pages:1}:[]}));
 vi.stubGlobal('fetch',fetcher);
 render(<Inventory/>);
 fireEvent.click(await screen.findByRole('button',{name:'Chỉnh sửa'}));
 fireEvent.change(screen.getByLabelText('Danh mục sản phẩm'),{target:{value:'another'}});
 fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));
 await waitFor(()=>expect(fetcher.mock.calls.some(([url,options])=>url==='/api/equipment/admin/types/item'&&options.method==='PUT'&&JSON.parse(options.body as string).category_id==='another'&&JSON.parse(options.body as string).specifications.Kênh==='2')).toBe(true));
});


it('shows zero and positive physical stock without requesting calendar availability',async()=>{
 const products=[{id:'first',stock_count:0,name:'Loa một',description:'',image_url:'',daily_rate:120000,active:true},{id:'second',stock_count:3,name:'Loa hai',description:'',image_url:'',daily_rate:100000,active:true}];
 const fetcher=vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/categories')?[category]:products}));vi.stubGlobal('fetch',fetcher);
 render(<AppContext.Provider value={{user:null,setUser:vi.fn(),cart:[],setCart:vi.fn(),rentalWindow:{start:'invalid',end:'invalid'}}}><MemoryRouter><Catalog/></MemoryRouter></AppContext.Provider>);
 expect(await screen.findByText('Còn 0 sản phẩm')).toBeInTheDocument();expect(screen.getByText('Còn 3 sản phẩm')).toBeInTheDocument();
 expect(fetcher.mock.calls.some(([url])=>url.includes('/availability'))).toBe(false);
});
