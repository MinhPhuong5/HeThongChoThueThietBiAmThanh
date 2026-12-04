import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {Revenue} from './revenue';
import {api,authenticatedFetch} from './api';
vi.mock('./api',()=>({api:vi.fn(),authenticatedFetch:vi.fn(),money:(v:number)=>`${v} VND`,date:(v:string)=>v}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();vi.unstubAllGlobals();});
const sums={rental:100,overdue:10,compensation:50,rental_revenue:110,total:160,quantity:2};
const product={...sums,product_id:'p',product_name:'Loa snapshot',category_id:'c',category_name:'Loa'};
it('shows separate compensation, charts and rankings and sends quarter/category filters to Revenue only',async()=>{
 vi.mocked(api).mockImplementation(async(service,path)=>{
  expect(service).toBe('revenue');
  if(path.startsWith('/admin/options'))return {products:[{id:'p',name:'Loa snapshot'}],categories:[{id:'c',name:'Loa'}]} as never;
  if(path.startsWith('/admin/entries'))return {items:[],total:0,total_pages:1} as never;
  return {summary:sums,periods:[{...sums,period:'2026-12-03T00:00:00'}],products:[product],categories:[product],top_quantity:[product],top_revenue:[product]} as never;
 });
 render(<Revenue/>);
 expect(await screen.findByRole('img',{name:'Cơ cấu tiền thuê, quá hạn và bồi thường'})).toBeInTheDocument();
 expect(screen.getByRole('heading',{name:'Top sản phẩm được thuê'})).toBeInTheDocument();
 expect(screen.getByText('Tiền bồi thường')).toBeInTheDocument();
 const callsBeforeEditing=vi.mocked(api).mock.calls.length;
 fireEvent.change(screen.getByLabelText('Thống kê theo'),{target:{value:'quarter'}});
 fireEvent.change(screen.getByLabelText('Danh mục'),{target:{value:'c'}});
 expect(vi.mocked(api).mock.calls.length).toBe(callsBeforeEditing);
 expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('grain=quarter'))).toBe(false);
 fireEvent.click(screen.getByRole('button',{name:'Lọc'}));
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('grain=quarter')&&p.includes('category_id=c'))).toBe(true));
 expect(screen.queryByText('Tổng tiền thực thu')).not.toBeInTheDocument();
});
it('shows report errors and disables export instead of presenting stale financial totals',async()=>{
 vi.mocked(api).mockRejectedValue(new Error('Không đủ quyền xem doanh thu'));
 render(<Revenue/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Không đủ quyền xem doanh thu');
 expect(screen.getByRole('button',{name:'Xuất Excel'})).toBeDisabled();
 expect(screen.queryByRole('img')).not.toBeInTheDocument();
});

it('keeps exports on the applied filters and resets pagination only after clicking Filter',async()=>{
 vi.mocked(api).mockImplementation(async(_service,path)=>{
  if(path.startsWith('/admin/options'))return {products:[],categories:[]} as never;
  if(path.startsWith('/admin/entries'))return {items:[],total:21,total_pages:2} as never;
  return {summary:sums,periods:[],products:[],categories:[],top_quantity:[],top_revenue:[]} as never;
 });
 vi.mocked(authenticatedFetch).mockResolvedValue({blob:async()=>new Blob(['excel'])} as Response);
 vi.stubGlobal('URL',class extends URL{static createObjectURL(){return 'blob:export';}static revokeObjectURL(){}});
 vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(()=>{});
 render(<Revenue/>);
 await screen.findByRole('img',{name:'Cơ cấu tiền thuê, quá hạn và bồi thường'});
 fireEvent.click(screen.getByRole('button',{name:'Sau'}));
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('page=2'))).toBe(true));
 fireEvent.change(screen.getByLabelText('Mã đơn'),{target:{value:'DEMO-applied'}});
 expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('DEMO-applied'))).toBe(false);
 fireEvent.click(screen.getByRole('button',{name:'Xuất Excel'}));
 await waitFor(()=>expect(authenticatedFetch).toHaveBeenCalled());
 expect(vi.mocked(authenticatedFetch).mock.calls.at(-1)?.[1]).not.toContain('DEMO-applied');
 fireEvent.click(screen.getByRole('button',{name:'Lọc'}));
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('DEMO-applied')&&p.includes('page=1'))).toBe(true));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Xuất Excel'})).toBeEnabled());
 fireEvent.click(screen.getByRole('button',{name:'Xuất Excel'}));
 await waitFor(()=>expect(vi.mocked(authenticatedFetch).mock.calls.at(-1)?.[1]).toContain('DEMO-applied'));
});
