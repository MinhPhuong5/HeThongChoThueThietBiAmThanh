import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {ProductForm} from './product-editor';
import {AppContext} from './context';
import {api} from './api';
import {HttpError} from './http-errors';
vi.mock('./api',()=>({api:vi.fn(),token:()=> 'original-token'}));
beforeEach(()=>{vi.mocked(api).mockResolvedValue({items:[],total:0,page:1,page_size:20,pages:0});});
afterEach(()=>{cleanup();localStorage.clear();vi.resetAllMocks();});
const category={id:'category',code:'CAT',name:'Category',description:'',status:'ACTIVE' as const,product_count:0,created_at:'',updated_at:''};
const product={id:'saved-product',name:'Loa test',category_id:category.id,brand:'',description:'',image_url:'',daily_rate:100000,damaged_rate:0,lost_rate:0,active:true};
function editor(close=vi.fn()){
 render(<AppContext.Provider value={{user:{id:'editor-admin',role:'ADMIN',name:'Admin',email:'a@test.vn'},setUser:()=>{},cart:[],setCart:()=>{}}}><ProductForm value={null} categories={[category]} onClose={close}/></AppContext.Provider>);return close;
}
async function fill(){fireEvent.change(screen.getByLabelText('Tên thiết bị'),{target:{value:product.name}});fireEvent.change(screen.getByRole('combobox'),{target:{value:category.id}});}

it('retains the original create operation and resolves a lost response before retrying',async()=>{
 vi.mocked(api).mockRejectedValueOnce(new TypeError('Network response lost'));const close=editor();await fill();fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await screen.findByText('Network response lost');
 const first=vi.mocked(api).mock.calls[0];const operation=JSON.parse(first[2]!.body as string).operation_id;expect(operation).toBeTruthy();
 vi.mocked(api).mockResolvedValueOnce(product);fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await waitFor(()=>expect(close).toHaveBeenCalledTimes(1));
 expect(vi.mocked(api).mock.calls[1][1]).toBe('/admin/product-operations/'+operation);expect(vi.mocked(api).mock.calls.filter(([,path,options])=>path==='/admin/types'&&options?.method==='POST')).toHaveLength(1);
});

it('keeps fields and shows the specific name conflict, then saves the corrected name',async()=>{
 vi.mocked(api).mockRejectedValueOnce(new HttpError('Tên sản phẩm đã tồn tại. Vui lòng sử dụng tên khác.',409));const close=editor();await fill();fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await screen.findByText(/Tên sản phẩm đã tồn tại/);expect(screen.getByLabelText('Tên thiết bị')).toHaveValue(product.name);
 fireEvent.change(screen.getByLabelText('Tên thiết bị'),{target:{value:'Tên mới'}});vi.mocked(api).mockResolvedValueOnce(product);fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await waitFor(()=>expect(close).toHaveBeenCalled());
 const posts=vi.mocked(api).mock.calls.filter(([,path,options])=>path==='/admin/types'&&options?.method==='POST');expect(JSON.parse(posts[0][2]!.body as string).operation_id).toBe(JSON.parse(posts[1][2]!.body as string).operation_id);
});

it('retains the resolved product ID when a subsequent edited payload conflicts',async()=>{
 let creates=0,updates=0;
 vi.mocked(api).mockImplementation(async(_service,path,options)=>{
  if(path==='/admin/types'&&options?.method==='POST'){creates++;throw new TypeError('Lost create response');}
  if(path.startsWith('/admin/product-operations/'))return product as never;
  if(path==='/admin/types/'+product.id&&options?.method==='PUT'){updates++;if(updates===1)throw new HttpError('Tên sản phẩm đã tồn tại.',409);return {...product,name:'Tên hợp lệ'} as never;}
  return {items:[],total:0,page:1,page_size:20,pages:0} as never;
 });
 const close=editor();await fill();fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await screen.findByText('Lost create response');
 fireEvent.change(screen.getByLabelText('Tên thiết bị'),{target:{value:'Tên vừa sửa'}});fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await screen.findByText('Tên sản phẩm đã tồn tại.');
 expect(screen.getByRole('dialog',{name:'Chỉnh sửa loại thiết bị'})).toBeVisible();expect(creates).toBe(1);
 fireEvent.change(screen.getByLabelText('Tên thiết bị'),{target:{value:'Tên hợp lệ'}});fireEvent.click(screen.getByRole('button',{name:'Lưu loại thiết bị'}));await waitFor(()=>expect(close).toHaveBeenCalled());expect(creates).toBe(1);expect(updates).toBe(2);
});

