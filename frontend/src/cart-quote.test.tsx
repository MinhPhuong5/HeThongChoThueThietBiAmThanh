import {useState} from 'react';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {AppContext,type CartItem} from './context';
import {Cart} from './catalog';

afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals();localStorage.clear();sessionStorage.clear();});
it('repairs an expired draft, follows the live clock and moves return when pickup changes',async()=>{
 let now=Date.parse('2026-12-05T13:04:15+07:00');vi.spyOn(Date,'now').mockImplementation(()=>now);
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>quote(100000)}));
 const product={id:'product',name:'Loa',description:'',image_url:'',active:true,daily_rate:100000};
 render(<AppContext.Provider value={{user:null,setUser:()=>{},cart:[{type:product,quantity:1}],setCart:()=>{},rentalWindow:{start:'2026-11-28T20:30',end:'2026-11-30T14:00'}}}><MemoryRouter><Cart/></MemoryRouter></AppContext.Provider>);
 expect(screen.getByLabelText('Ngày nhận')).toHaveValue('2026-12-05');expect(screen.getByLabelText('Giờ nhận')).toHaveValue('14:30');
 expect(screen.getByLabelText('Ngày trả')).toHaveValue('2026-12-06');expect(screen.getByLabelText('Giờ trả')).toHaveValue('14:30');
 now=Date.parse('2026-12-05T14:00:01+07:00');fireEvent.focus(window);
 await waitFor(()=>expect(screen.getByLabelText('Giờ nhận')).toHaveValue('15:30'));
 expect(screen.getByLabelText('Giờ trả')).toHaveValue('15:30');
 fireEvent.change(screen.getByLabelText('Ngày nhận'),{target:{value:'2026-12-09'}});
 await waitFor(()=>expect(screen.getByLabelText('Ngày trả')).toHaveValue('2026-12-10'));
 expect(screen.getByLabelText('Ngày trả')).toHaveAttribute('min','2026-12-10');
 expect(screen.getByLabelText('Giờ trả').querySelector('option[value="15:00"]')).toBeDisabled();
});
function Harness({address='Số 12 phố Thái Hà, Phường Đống Đa, Hà Nội'}:{address?:string}={}){
 const [cart,setCart]=useState<CartItem[]>([{type:{id:'product',name:'Loa cũ',description:'',image_url:'',active:true,daily_rate:100000},quantity:2}]);
 return <AppContext.Provider value={{user:{id:'quote-customer',name:'Customer',email:'customer@example.test',role:'CUSTOMER'},setUser:()=>{},cart,setCart,rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00',deliveryAddress:address}}}><MemoryRouter initialEntries={['/cart']}><Routes><Route path="/cart" element={<Cart/>}/><Route path="/rentals" element={<p>Đơn đã nhận</p>}/></Routes></MemoryRouter></AppContext.Provider>;
}
function quote(price:number,valid=true){return {items:[{type_id:'product',name:'Loa hiện tại',image_url:'',daily_rate:price,active:true,max_quantity:valid?4:0,stock_count:valid?4:0,quantity:2,rentable:valid,issue:valid?null:'Danh mục đã ngừng hoạt động.'}],valid,quote_token:valid?'signed-'+price:null,daily_total:price*2,rental_total:price*2,shipping_fee:30000,total:price*2+30000,rental_days:1};}

it('keeps excessive input visible but rejects it until the user corrects the quantity',async()=>{
 const current=quote(100000);current.items[0].max_quantity=2;current.items[0].stock_count=2;
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>current}));render(<Harness/>);
 const input=await screen.findByLabelText('Số lượng Loa hiện tại');
 expect(input).toHaveAttribute('max','2');fireEvent.change(input,{target:{value:'6'}});
 expect(input).toHaveValue(6);
 expect(screen.getByRole('alert')).toHaveTextContent('Số lượng không được lớn hơn 2 sản phẩm.');
 expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeDisabled();
 fireEvent.change(input,{target:{value:'2'}});
 expect(screen.queryByRole('alert')).not.toBeInTheDocument();
 await waitFor(()=>expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeEnabled());
});

it('requires explicit acceptance for stale prices and rechecks immediately before creating the order',async()=>{
 let currentPrice=200000;
 const fetcher=vi.fn().mockImplementation(async(url:string)=>({ok:true,json:async()=>url.endsWith('/cart/quote')?quote(currentPrice):{operation_id:'created',order_id:'order',state:'PENDING',kind:'BOOKING',step:'START',error:null,result:{}}}));
 vi.stubGlobal('fetch',fetcher);render(<Harness/>);
 expect(await screen.findByText('Giá thuê đã cập nhật')).toBeInTheDocument();
 expect(screen.getByText(/100.000.*200.000/)).toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Xác nhận giá mới'}));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeEnabled());
 currentPrice=300000;
 fireEvent.click(screen.getByRole('button',{name:'Xác nhận đặt thuê'}));
 expect(await screen.findByText(/200.000.*300.000/)).toBeInTheDocument();
 expect(fetcher.mock.calls.some(([url])=>url==='/api/rental/rentals')).toBe(false);
 fireEvent.click(screen.getByRole('button',{name:'Xác nhận giá mới'}));
 fireEvent.click(screen.getByRole('button',{name:'Xác nhận đặt thuê'}));
 expect(await screen.findByText('Đơn đã nhận')).toBeInTheDocument();
 const request=fetcher.mock.calls.find(([url])=>url==='/api/rental/rentals')!;
 const payload=JSON.parse(request[1].body);
 expect(payload.delivery_address).toBe('Số 12 phố Thái Hà, Phường Đống Đa, Hà Nội');
 expect(payload).not.toHaveProperty('shipping_fee');
 expect(payload.quote_token).toBe('signed-300000');
 expect(payload.start_at).toBe('2027-01-10T03:00:00.000Z');
});

it('retains unavailable items and quantity instead of deleting or reducing them',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>quote(100000,false)}));
 render(<Harness/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Danh mục đã ngừng hoạt động');
 expect(screen.getByLabelText('Số lượng Loa hiện tại')).toHaveValue(2);
 expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeDisabled();
});

it('keeps the draft and blocks confirmation when refresh fails',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new TypeError('Gateway timeout')));
 render(<Harness/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Gateway timeout');
 expect(screen.getByLabelText('Số lượng Loa cũ')).toHaveValue(2);
 expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeDisabled();
});


it('ignores a quote response after the cart was unmounted',async()=>{
 let finish!:(value:unknown)=>void;const setCart=vi.fn();
 vi.stubGlobal('fetch',vi.fn().mockImplementation(()=>new Promise(resolve=>{finish=resolve;})));
 const view=render(<AppContext.Provider value={{user:{id:'old-owner',name:'Old',email:'old@example.test',role:'CUSTOMER'},setUser:()=>{},cart:[{type:{id:'product',name:'Old',description:'',image_url:'',active:true,daily_rate:100000},quantity:2}],setCart,rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00'}}}><MemoryRouter><Cart/></MemoryRouter></AppContext.Provider>);
 view.unmount();finish({ok:true,json:async()=>quote(200000)});
 await new Promise(resolve=>setTimeout(resolve,0));expect(setCart).not.toHaveBeenCalled();
});

it('requires a full delivery address and shows exactly one flat shipping charge',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>quote(100000)}));render(<Harness address=""/>);
 await screen.findByText('30.000 VND');expect(screen.getByText('230.000 VND')).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeDisabled();
 fireEvent.change(screen.getByLabelText('Số nhà, tên phố'),{target:{value:'Số 12 phố Thái Hà'}});
 expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeDisabled();
 fireEvent.change(screen.getByLabelText('Phường (Hà Nội)'),{target:{value:'dong-da'}});
 await waitFor(()=>expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeEnabled());
 expect(screen.getByText('Số 12 phố Thái Hà, Phường Đống Đa, Hà Nội')).toBeInTheDocument();
 fireEvent.change(screen.getByLabelText('Ngõ / ngách'),{target:{value:'45'}});
 fireEvent.change(screen.getByLabelText('Ghi chú giao hàng'),{target:{value:'Gọi trước 15 phút'}});
 expect(screen.getByText('Số 12 phố Thái Hà, Ngõ 45, Phường Đống Đa, Hà Nội (Ghi chú: Gọi trước 15 phút)')).toBeInTheDocument();
 expect(screen.getAllByText('30.000 VND')).toHaveLength(1);
});
