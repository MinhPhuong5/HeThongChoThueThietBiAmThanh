import {afterEach,expect,it,vi} from 'vitest';
import {act,cleanup,renderHook,waitFor} from '@testing-library/react';
import {useWorkspaceState,safeReturnPath} from './workspace-state';

afterEach(()=>{cleanup();localStorage.clear();sessionStorage.clear();vi.restoreAllMocks();});
const item={type:{id:'speaker',name:'Loa thử',description:'',image_url:'',daily_rate:100000,active:true},quantity:2};

it('restores cart quantities and dates after reload and isolates drafts by account',async()=>{
 const first=renderHook(()=>useWorkspaceState('user-a'));
 act(()=>{first.result.current.setCart([item]);first.result.current.setRentalWindow({start:'2027-01-10T10:00',end:'2027-01-11T10:00',deliveryAddress:'12 Đường Kiểm Thử, TP. Hồ Chí Minh'});});
 await waitFor(()=>expect(JSON.parse(localStorage.getItem('echo-rent:draft:user-a')!).cart[0].quantity).toBe(2));
 await waitFor(()=>expect(JSON.parse(localStorage.getItem('echo-rent:draft:user-a')!).rentalWindow.deliveryAddress).toBe('12 Đường Kiểm Thử, TP. Hồ Chí Minh'));
 first.unmount();
 const next=renderHook(({id})=>useWorkspaceState(id),{initialProps:{id:'user-a'}});
 expect(next.result.current.cart).toEqual([item]);
 expect(next.result.current.rentalWindow.start).toBe('2027-01-10T10:00');
 next.rerender({id:'user-b'});
 expect(next.result.current.cart).toEqual([]);
 next.rerender({id:'user-a'});
 expect(next.result.current.cart).toEqual([item]);
});

it('keeps the app usable with corrupt drafts or unavailable browser storage',()=>{
 localStorage.setItem('echo-rent:draft:broken','invalid json');
 const view=renderHook(()=>useWorkspaceState('broken'));
 expect(view.result.current.cart).toEqual([]);
 vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Storage disabled');});
 act(()=>view.result.current.setCart([item]));
 expect(view.result.current.cart).toEqual([item]);
});

it('does not accept external or authentication URLs as a return page',()=>{
 expect(safeReturnPath('https://example.test')).toBeNull();
 expect(safeReturnPath('//example.test')).toBeNull();
 expect(safeReturnPath('/login')).toBeNull();
 expect(safeReturnPath('/cart')).toBe('/cart');
});
