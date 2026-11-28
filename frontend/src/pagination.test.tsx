import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,it,expect,vi} from 'vitest';
import {Pagination,usePage} from './pagination';
import {AppContext} from './context';
function Fixture(){const p=usePage<{id:string}>('rental','/admin/customers');return <><input aria-label="search" value={p.params.search||''} onChange={e=>p.change('search',e.target.value)}/>{p.rows.map(r=><span key={r.id}>{r.id}</span>)}<Pagination data={p.data} onPage={p.setPage} loading={p.loading}/></>;}
const page=(id:string,n=1,total=215)=>({ok:true,json:async()=>({items:[{id}],page:n,page_size:20,total,total_pages:11})});
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear();});
it('requests next server page, resets on search and persists account-scoped filters',async()=>{
 const fetcher=vi.fn(async(url:string)=>page('row',Number(new URL(url,'http://test').searchParams.get('page'))));vi.stubGlobal('fetch',fetcher);
 const {unmount}=render(<Fixture/>);await screen.findByText('row');fireEvent.click(screen.getByText('Sau'));
 await waitFor(()=>expect(fetcher.mock.calls.some(([u])=>u.includes('page=2'))).toBe(true));await waitFor(()=>expect(screen.getByText('Sau')).toBeEnabled());
 fireEvent.change(screen.getByLabelText('search'),{target:{value:'needle'}});
 await waitFor(()=>expect(fetcher.mock.calls.at(-1)?.[0]).toContain('search=needle'));
 expect(fetcher.mock.calls.at(-1)?.[0]).toContain('page=1');unmount();render(<Fixture/>);expect(screen.getByLabelText('search')).toHaveValue('needle');
});
it('ignores an obsolete response after the search changes',async()=>{
 let resolve!:(r:ReturnType<typeof page>)=>void;vi.stubGlobal('fetch',vi.fn((url:string)=>url.includes('search=new')?Promise.resolve(page('new-result')):new Promise(r=>{resolve=r;})));
 render(<Fixture/>);fireEvent.change(screen.getByLabelText('search'),{target:{value:'new'}});await screen.findByText('new-result');await act(async()=>resolve(page('old-result')));expect(screen.queryByText('old-result')).not.toBeInTheDocument();
});
