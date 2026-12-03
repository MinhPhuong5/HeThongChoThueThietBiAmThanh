import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {Refunds} from './refunds';
import {AppContext} from './context';
afterEach(()=>{cleanup();localStorage.clear();vi.unstubAllGlobals();});

it('shows only masked recipient data and no admin transfer or evidence controls to a customer',async()=>{
 const refund={id:'refund',code:'RF000000000001',customer_id:'customer',customer_name:'Khách test',rental_id:'order',amount:200000,reason:'CANCELLATION',method:'MANUAL_BANK_TRANSFER',status:'PROCESSING',created_at:'2026-12-02T01:00:00Z',wait_seconds:60,claimed_by:'admin',bank:{bank_name:'Vietcombank',bank_bin:'970436',account_holder:'KH TEST',account_masked:'******6789'},history:[]};
 const fetcher=vi.fn(async(url:string)=>({ok:true,json:async()=>url.includes('refund-banks')?{items:[]}:url.includes('/history')?{items:[],page:1,page_size:20,total:0,total_pages:0}:url.includes('/refunds?')?{items:[refund],page:1,page_size:20,total:1,total_pages:1,outstanding:200000,pending_count:1}:refund}));vi.stubGlobal('fetch',fetcher);
 render(<AppContext.Provider value={{user:{id:'customer',name:'Khách test',email:'c@test.vn',role:'CUSTOMER'},setUser:()=>{},cart:[],setCart:()=>{}}}><Refunds/></AppContext.Provider>);
 fireEvent.click(await screen.findByRole('button',{name:'Chi tiết hoàn tiền'}));expect(await screen.findByText(/\*\*\*\*\*\*6789/)).toBeInTheDocument();expect(screen.queryByRole('button',{name:'Tiếp nhận xử lý'})).not.toBeInTheDocument();expect(screen.queryByLabelText('Bằng chứng chuyển khoản')).not.toBeInTheDocument();expect(screen.queryByLabelText('Số tài khoản nhận tiền')).not.toBeInTheDocument();await waitFor(()=>expect(fetcher.mock.calls.some(([url])=>url.includes('/admin/refund'))).toBe(false));
});
