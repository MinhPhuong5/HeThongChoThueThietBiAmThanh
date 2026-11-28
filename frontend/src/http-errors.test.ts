import {afterEach,expect,it,vi} from 'vitest';
import {api,authenticatedFetch} from './api';
import {setToken,token} from './session';

afterEach(()=>{setToken(null);sessionStorage.clear();vi.unstubAllGlobals();vi.restoreAllMocks();});

it('expires one session only once when simultaneous protected requests return 401',async()=>{
 setToken('old-session');const expired=vi.fn();window.addEventListener('echo-rent:session-expired',expired);
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:401,json:async()=>({detail:'Phiên hết hạn'})}));
 await Promise.allSettled([api('rental','/rentals'),api('rental','/debts'),authenticatedFetch('rental','/evidence/image')]);
 expect(token()).toBeNull();expect(expired).toHaveBeenCalledTimes(1);
 window.removeEventListener('echo-rent:session-expired',expired);
});

it('retains credentials for forbidden requests and temporary gateway errors',async()=>{
 setToken('valid-session');
 const fetcher=vi.fn().mockResolvedValueOnce({ok:false,status:403,json:async()=>({detail:'Không đủ quyền'})}).mockResolvedValueOnce({ok:false,status:503,json:async()=>({detail:'Tạm ngừng'})});
 vi.stubGlobal('fetch',fetcher);
 await expect(api('rental','/admin/customers')).rejects.toMatchObject({status:403});
 await expect(api('rental','/rentals')).rejects.toMatchObject({status:503});
 expect(token()).toBe('valid-session');
});

it('ignores a delayed 401 from a request sent before a new login',async()=>{
 setToken('old-session');let complete!:(value:unknown)=>void;
 vi.stubGlobal('fetch',vi.fn().mockImplementation(()=>new Promise(resolve=>{complete=resolve;})));
 const request=api('rental','/rentals');
 setToken('new-session');
 complete({ok:false,status:401,json:async()=>({detail:'Old session expired'})});
 await expect(request).rejects.toMatchObject({status:401});
 expect(token()).toBe('new-session');
});
