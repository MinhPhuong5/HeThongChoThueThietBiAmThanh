import {useState} from 'react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {MemoryRouter,Routes,Route,Link} from 'react-router-dom';
import {AppContext,type CartItem} from './context';
import {Cart} from './catalog';
import {IntentRecovery} from './intent-recovery';
import {listIntents} from './intents';
let owner:string,state:string,loseResponse:boolean,posted:number,operation:string;
beforeEach(()=>{owner=crypto.randomUUID();state='COMPLETED';loseResponse=false;posted=0;operation='';
 vi.stubGlobal('fetch',vi.fn(async(url:string,options:RequestInit={})=>{
  if(url.endsWith('/rentals')&&options.method==='POST'){posted++;operation=JSON.parse(options.body as string).operation_id;if(loseResponse)throw new TypeError('Response lost');return {ok:true,json:async()=>({operation_id:operation,order_id:'order',kind:'BOOKING',state:'PENDING',step:'START',error:null,result:{}})};}
  if(url.includes('/operations/'))return {ok:true,json:async()=>({operation_id:operation,order_id:'order',kind:'BOOKING',state,step:'START',error:state==='FAILED'?'Unavailable':null,result:{}})};
  return {ok:true,json:async()=>({items:[{type_id:'product',name:'Loa',daily_rate:100000,max_quantity:4,stock_count:4,quantity:2,rentable:true,issue:null}],valid:true,quote_token:'signed',daily_total:200000,rental_total:200000,shipping_fee:30000,total:230000,rental_days:1})};
 }));
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear();});
function Harness(){const [cart,setCart]=useState<CartItem[]>([{type:{id:'product',name:'Loa',description:'',image_url:'',active:true,daily_rate:100000},quantity:2}]);return <AppContext.Provider value={{user:{id:owner,name:'Customer',email:'customer@example.test',role:'CUSTOMER'},setUser:()=>{},cart,setCart,rentalWindow:{start:'2027-01-10T10:00',end:'2027-01-11T10:00',deliveryAddress:'Số 12 phố Thái Hà, Phường Đống Đa, Hà Nội'}}}><MemoryRouter initialEntries={['/cart']}><IntentRecovery/><output aria-label="Cart quantity">{cart.reduce((n,i)=>n+i.quantity,0)}</output><Routes><Route path="/cart" element={<Cart/>}/><Route path="/rentals" element={<><h1>Đơn thuê</h1><Link to="/cart">Mở giỏ</Link></>}/></Routes></MemoryRouter></AppContext.Provider>;}
async function submit(){await waitFor(()=>expect(screen.getByRole('button',{name:'Xác nhận đặt thuê'})).toBeEnabled());fireEvent.click(screen.getByRole('button',{name:'Xác nhận đặt thuê'}));}
it('keeps an accepted draft until the backend completes, then clears it once',async()=>{
 render(<Harness/>);await submit();await screen.findByRole('heading',{name:'Đơn thuê'});expect(screen.getByLabelText('Cart quantity')).toHaveTextContent('2');fireEvent.click(screen.getByRole('button',{name:'Kiểm tra'}));await waitFor(()=>expect(screen.getByLabelText('Cart quantity')).toHaveTextContent('0'));expect(posted).toBe(1);
});
it('keeps items and quantity if allocation fails after the request was accepted',async()=>{
 state='FAILED';render(<Harness/>);await submit();await screen.findByRole('heading',{name:'Đơn thuê'});fireEvent.click(screen.getByRole('button',{name:'Kiểm tra'}));await waitFor(()=>expect(listIntents(owner)[0].state).toBe('FAILED'));expect(screen.getByLabelText('Cart quantity')).toHaveTextContent('2');fireEvent.click(screen.getByRole('link',{name:'Mở giỏ'}));expect(await screen.findByLabelText('Số lượng Loa')).toHaveValue(2);
});
it('recovers an already completed lost response without submitting a second booking',async()=>{
 loseResponse=true;render(<Harness/>);await submit();await screen.findByText('Response lost');fireEvent.click(screen.getByRole('button',{name:'Kiểm tra'}));await screen.findByRole('heading',{name:'Đơn thuê'});expect(screen.getByLabelText('Cart quantity')).toHaveTextContent('0');expect(posted).toBe(1);expect(listIntents(owner)[0].acknowledged).toBe(true);
});
it('preserves edited items and requires reviewing a recovered result before a new intent',async()=>{
 loseResponse=true;render(<Harness/>);await submit();await screen.findByText('Response lost');fireEvent.change(screen.getByLabelText('Số lượng Loa'),{target:{value:'3'}});fireEvent.click(screen.getByRole('button',{name:'Kiểm tra'}));await screen.findByText(/Đã hoàn tất/);await submit();await screen.findByText('Kiểm tra kết quả yêu cầu trước khi thay đổi hoặc gửi yêu cầu mới.');expect(posted).toBe(1);expect(screen.getByLabelText('Số lượng Loa')).toHaveValue(3);fireEvent.click(screen.getByRole('button',{name:'Đã xem kết quả'}));expect(screen.getByLabelText('Số lượng Loa')).toHaveValue(3);
});
