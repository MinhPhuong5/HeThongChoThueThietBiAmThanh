import {afterEach,expect,it,vi} from 'vitest';
import {executeIntent,listIntents,reconcileIntent,resendIntent} from './intents';
import {api,post} from './api';
import {HttpError} from './http-errors';
vi.mock('./api',()=>({api:vi.fn(),post:vi.fn()}));
afterEach(()=>{localStorage.clear();vi.resetAllMocks();});
const pending={operation_id:'',order_id:'order',kind:'BOOKING',state:'PENDING',step:'START',error:null,result:{}};

it('reuses the original ID and exact payload when a committed request loses its response',async()=>{
 vi.mocked(post).mockRejectedValueOnce(new TypeError('Network response lost'));
 await expect(executeIntent('lost-response','BOOKING','new','/rentals',{items:[{type_id:'a',quantity:1}]})).rejects.toThrow('lost');
 const saved=listIntents('lost-response')[0];
 expect(saved.state).toBe('UNCERTAIN');
 vi.mocked(api).mockRejectedValue(new HttpError('Not found',404));
 vi.mocked(post).mockResolvedValue({...pending,operation_id:saved.id});
 await resendIntent('lost-response',saved.id);
 expect(vi.mocked(post).mock.calls[1][2]).toEqual(vi.mocked(post).mock.calls[0][2]);
 expect(listIntents('lost-response')).toHaveLength(1);
});

it('queries an accepted operation after login without posting the action again',async()=>{
 vi.mocked(post).mockRejectedValueOnce(new HttpError('Expired',401));
 await expect(executeIntent('expired-owner','RETURN','order','/admin/rentals/order/return',{items:[]})).rejects.toThrow('Expired');
 const saved=listIntents('expired-owner')[0];
 vi.mocked(api).mockResolvedValue({...pending,operation_id:saved.id});
 await reconcileIntent('expired-owner',saved.id);
 expect(post).toHaveBeenCalledTimes(1);
 expect(listIntents('different-owner')).toEqual([]);
});

it('blocks changing payload or action while the earlier operation is unresolved',async()=>{
 vi.mocked(post).mockRejectedValueOnce(new TypeError('Offline'));
 await expect(executeIntent('conflict-owner','HANDOVER','order','/admin/rentals/order/handover',{unit_codes:['A']})).rejects.toThrow();
 vi.mocked(api).mockRejectedValue(new HttpError('Not found',404));
 await expect(executeIntent('conflict-owner','HANDOVER','order','/admin/rentals/order/handover',{unit_codes:['B']})).rejects.toThrow('trước');
 await expect(executeIntent('conflict-owner','CANCEL','order','/rentals/order/cancel',{})).rejects.toThrow('trước');
 expect(post).toHaveBeenCalledTimes(1);
});

it('deduplicates simultaneous button clicks and only starts a new intent after a final result',async()=>{
 let done!:(value:unknown)=>void;
 vi.mocked(post).mockImplementation(()=>new Promise(resolve=>{done=resolve;}));
 const first=executeIntent('double-click','BOOKING','new','/rentals',{items:[]});
 const second=executeIntent('double-click','BOOKING','new','/rentals',{items:[]});
 const saved=listIntents('double-click')[0];done({...pending,operation_id:saved.id,state:'COMPLETED'});
 await Promise.all([first,second]);expect(post).toHaveBeenCalledTimes(1);
 vi.mocked(post).mockResolvedValue({...pending,state:'COMPLETED'});
 await executeIntent('double-click','BOOKING','new','/rentals',{items:[]});
 expect(post).toHaveBeenCalledTimes(2);
 expect(listIntents('double-click')[1].id).not.toBe(saved.id);
});
