import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react';
import {Revenue} from './revenue';
import {revenueExportFilename} from './revenue-export';
import {api,authenticatedFetch} from './api';
vi.mock('./api',()=>({api:vi.fn(),authenticatedFetch:vi.fn(),money:(v:number)=>`${v} VND`,date:(v:string)=>v}));
afterEach(()=>{cleanup();vi.resetAllMocks();vi.restoreAllMocks();vi.unstubAllGlobals();});
const sums={rental:100,overdue:10,compensation:50,rental_revenue:110,total:160,quantity:2};
const product={...sums,product_id:'p',product_name:'Loa snapshot',category_id:'c',category_name:'Loa'};
it('defaults both date boundaries to today in Vietnam when opening a new report',async()=>{
 vi.useFakeTimers();vi.setSystemTime(new Date('2026-12-05T18:30:00Z'));
 vi.mocked(api).mockImplementation(async(_service,path)=>path.startsWith('/admin/options')?{products:[],categories:[]} as never:path.startsWith('/admin/entries')?{items:[],total:0,total_pages:1} as never:{summary:sums,periods:[],products:[],categories:[],top_quantity:[],top_revenue:[]} as never);
 render(<Revenue/>);
 expect(screen.getByLabelText('Từ ngày')).toHaveValue('2026-12-06');expect(screen.getByLabelText('Đến ngày')).toHaveValue('2026-12-06');
 expect(vi.mocked(api).mock.calls.some(([,path])=>path.includes('/admin/report?start=2026-12-06&end=2026-12-06'))).toBe(true);
 cleanup();vi.useRealTimers();
});
it('limits products to the draft category and clears incompatible selections without applying filters',async()=>{
 vi.mocked(api).mockImplementation(async(_service,path)=>{
  if(path.startsWith('/admin/options'))return {products:[{id:'p',name:'Loa',category_ids:['c']},{id:'m',name:'Micro',category_ids:['d']},{id:'moved',name:'Sản phẩm chuyển danh mục',category_ids:['c','d']}],categories:[{id:'c',name:'Loa'},{id:'d',name:'Micro'},{id:'empty',name:'Trống'}]} as never;
  if(path.startsWith('/admin/entries'))return {items:[],total:0,total_pages:1} as never;
  return {summary:sums,periods:[],products:[],categories:[],top_quantity:[],top_revenue:[]} as never;
 });
 render(<Revenue/>);await screen.findByRole('option',{name:'Sản phẩm chuyển danh mục'});
 const category=screen.getByLabelText('Danh mục'),products=screen.getByLabelText('Sản phẩm');
 const count=vi.mocked(api).mock.calls.length;
 fireEvent.change(products,{target:{value:'m'}});fireEvent.change(category,{target:{value:'c'}});
 expect(products).toHaveValue('');expect(within(products).queryByRole('option',{name:'Micro'})).not.toBeInTheDocument();
 expect(within(products).getAllByRole('option')).toHaveLength(3);
 fireEvent.change(products,{target:{value:'moved'}});fireEvent.change(category,{target:{value:'d'}});
 expect(products).toHaveValue('moved');expect(within(products).queryByRole('option',{name:'Loa'})).not.toBeInTheDocument();
 fireEvent.change(category,{target:{value:'empty'}});expect(products).toHaveValue('');expect(within(products).getAllByRole('option')).toHaveLength(1);
 fireEvent.change(category,{target:{value:''}});expect(within(products).getAllByRole('option')).toHaveLength(4);
 expect(vi.mocked(api).mock.calls).toHaveLength(count);
 expect(screen.getByRole('button',{name:'Xuất Excel'}).closest('form')).toBe(screen.getByRole('button',{name:'Lọc'}).closest('form'));
});
it('shows separate compensation, charts and rankings and sends quarter/category filters to Revenue only',async()=>{
 vi.mocked(api).mockImplementation(async(service,path)=>{
  expect(service).toBe('revenue');
  if(path.startsWith('/admin/options'))return {products:[{id:'p',name:'Loa snapshot',category_ids:['c']}],categories:[{id:'c',name:'Loa'}]} as never;
  if(path.startsWith('/admin/entries'))return {items:[],total:0,total_pages:1} as never;
  return {summary:sums,periods:[{...sums,period:'2026-12-03T00:00:00'}],products:[product],categories:[product],top_quantity:[product],top_revenue:[product]} as never;
 });
 render(<Revenue/>);
 expect(await screen.findByRole('img',{name:'Cơ cấu tiền thuê, giao hàng, quá hạn và bồi thường'})).toBeInTheDocument();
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
 const filenames:string[]=[];
 vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(function(this:HTMLAnchorElement){filenames.push(this.download);});
 render(<Revenue/>);
 await screen.findByRole('img',{name:'Cơ cấu tiền thuê, giao hàng, quá hạn và bồi thường'});
 fireEvent.click(screen.getByRole('button',{name:'Sau'}));
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('page=2'))).toBe(true));
 fireEvent.change(screen.getByLabelText('Mã đơn'),{target:{value:'DEMO-applied'}});
 expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('DEMO-applied'))).toBe(false);
 fireEvent.click(screen.getByRole('button',{name:'Xuất Excel'}));
 await waitFor(()=>expect(authenticatedFetch).toHaveBeenCalled());
 expect(vi.mocked(authenticatedFetch).mock.calls.at(-1)?.[1]).not.toContain('DEMO-applied');
 expect(filenames.at(-1)).not.toContain('DEMO-applied');
 fireEvent.click(screen.getByRole('button',{name:'Lọc'}));
 await waitFor(()=>expect(vi.mocked(api).mock.calls.some(([,p])=>p.includes('DEMO-applied')&&p.includes('page=1'))).toBe(true));
 await waitFor(()=>expect(screen.getByRole('button',{name:'Xuất Excel'})).toBeEnabled());
 fireEvent.click(screen.getByRole('button',{name:'Xuất Excel'}));
 await waitFor(()=>expect(vi.mocked(authenticatedFetch).mock.calls.at(-1)?.[1]).toContain('DEMO-applied'));
 await waitFor(()=>expect(filenames.at(-1)).toContain('Ma-DEMO-applied'));
});

it('names exports with the applied range, grouping, readable scope and Vietnam export time',()=>{
 const filters={start:'2026-11-05',end:'2026-12-03',grain:'quarter',category_id:'c',product_id:'p',kind:'RENTAL',search:'ĐƠN/01:*?'};
 const options={categories:[{id:'c',name:'Loa'}],products:[{id:'p',name:'Loa Yamaha DBR12'}]};
 const filename=revenueExportFilename(filters,options,new Date('2026-12-04T08:45:12.345Z'));
 expect(filename).toBe('Echo-Rent_Doanh-thu_2026-11-05_den_2026-12-03_Theo-quy_DM-Loa_SP-Loa-Yamaha-DBR12_Tien-thue_Ma-dON-01_Xuat-20261204-154512-345.xlsx');
 expect(filename).not.toMatch(/[<>:"/\\|?*]/);
 const all=revenueExportFilename({...filters,category_id:'',product_id:'',kind:'',search:''},options,new Date('2026-12-04T08:45:12.346Z'));
 expect(all).toContain('Tat-ca-san-pham');expect(all).not.toBe(filename);
 const long=revenueExportFilename({...filters,search:'x'.repeat(500)},{categories:[{id:'c',name:'a'.repeat(500)}],products:[{id:'p',name:'b'.repeat(500)}]});
 expect(long.length).toBeLessThan(240);
});
