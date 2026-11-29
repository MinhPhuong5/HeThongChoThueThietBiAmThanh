import {useState} from 'react';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {AppContext,type CartItem} from './context';
import {Cart} from './catalog';

afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear();sessionStorage.clear();});
function Harness(){
 const [cart,setCart]=useState<CartItem[]>([{type:{id:'product',name:'Loa cũ',description:'',image_url:'',active:true,daily_rate:100000},quantity:2}]);
 return <AppContext.Provider value={{user:{id:'quote-customer',name:'Customer',email:'customer@example.test',role:'CUSTOMER'},setUser:()=>{},cart,setCart,rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00'}}}><MemoryRouter initialEntries={['/cart']}><Routes><Route path="/cart" element={<Cart/>}/><Route path="/rentals" element={<p>Đơn đã nhận</p>}/></Routes></MemoryRouter></AppContext.Provider>;
}
function quote(price:number,valid=true){return {items:[{type_id:'product',name:'Loa hiện tại',image_url:'',daily_rate:price,active:true,quantity:2,rentable:valid,issue:valid?null:'Danh mục đã ngừng hoạt động.'}],valid,quote_token:valid?'signed-'+price:null,daily_total:price*2,total:price*2,rental_days:1};}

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
