import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,it,expect,vi} from 'vitest';
import {Inventory} from './admin';
import {AppContext} from './context';
const category={id:'category',code:'CAT',name:'Loa',description:'',status:'ACTIVE',product_count:0,created_at:'',updated_at:''};
const key=(owner:string,path='types')=>`echo-rent:list:${owner}:equipment:/admin/${path}:`;
function view(owner:string){return <AppContext.Provider value={{user:{id:owner,role:'ADMIN',name:owner,email:'a@test.vn'},setUser:()=>{},cart:[],setCart:()=>{}}}><Inventory/></AppContext.Provider>;}
function setup(){const fetcher=vi.fn(async(url:string)=>({ok:true,json:async()=>url.includes('/admin/categories')?[category]:{items:[],page:1,page_size:20,total:0,total_pages:0}}));vi.stubGlobal('fetch',fetcher);return fetcher;}
afterEach(()=>{cleanup();localStorage.clear();vi.unstubAllGlobals();});

it('restores each tab filter and removes category_id when selecting all',async()=>{
 localStorage.setItem(key('admin-a'),JSON.stringify({category_id:category.id,page:'3',search:'speaker'}));localStorage.setItem(key('admin-a','units'),JSON.stringify({search:'UNIT'}));const fetcher=setup();render(view('admin-a'));
 const select=screen.getByRole('combobox',{name:/Danh mục/});await waitFor(()=>expect(select).toHaveValue(category.id));
 await waitFor(()=>expect(fetcher.mock.calls.some(([u])=>u.includes('category_id=category')&&u.includes('search=speaker'))).toBe(true));
 fireEvent.click(screen.getByRole('button',{name:'Thiết bị vật lý'}));expect(select).toHaveValue('');
 fireEvent.click(screen.getByRole('button',{name:'Loại thiết bị & giá'}));expect(select).toHaveValue(category.id);fireEvent.change(select,{target:{value:''}});
 await waitFor(()=>{const params=JSON.parse(localStorage.getItem(key('admin-a'))!);expect(params.category_id).toBeUndefined();expect(params.page).toBe('1');expect(params.search).toBe('speaker');});
});

it('changes account without sending or displaying the previous account filter',async()=>{
 localStorage.setItem(key('admin-a'),JSON.stringify({category_id:category.id}));localStorage.setItem(key('admin-b'),JSON.stringify({search:'other-owner'}));const fetcher=setup();const rendered=render(view('admin-a'));await waitFor(()=>expect(screen.getByRole('combobox',{name:/Danh mục/})).toHaveValue(category.id));fetcher.mockClear();rendered.rerender(view('admin-b'));
 expect(screen.getByRole('combobox',{name:/Danh mục/})).toHaveValue('');await waitFor(()=>expect(fetcher.mock.calls.some(([u])=>u.includes('search=other-owner'))).toBe(true));expect(fetcher.mock.calls.some(([u])=>u.includes('category_id=category'))).toBe(false);
});

it('clears an invalid saved category instead of leaving an invisible filter',async()=>{
 localStorage.setItem(key('admin-a'),JSON.stringify({category_id:'deleted-category'}));const fetcher=setup();render(view('admin-a'));expect(await screen.findByRole('alert')).toHaveTextContent('Danh mục đã lưu không còn tồn tại');await waitFor(()=>expect(JSON.parse(localStorage.getItem(key('admin-a'))!).category_id).toBeUndefined());await waitFor(()=>expect(fetcher.mock.calls.at(-1)?.[0]).not.toContain('category_id='));
});
