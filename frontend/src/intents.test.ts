import {afterEach,expect,it,vi} from 'vitest';
import {executeIntent,listIntents,reconcileIntent,resendIntent,acknowledgeIntent} from './intents';
import {api,post,token} from './api';
import {HttpError} from './http-errors';
vi.mock('./api',()=>({api:vi.fn(),post:vi.fn(),token:vi.fn()}));
afterEach(()=>{localStorage.clear();vi.resetAllMocks();});
const pending={operation_id:'',order_id:'order',kind:'BOOKING',state:'PENDING',step:'START',error:null,result:{}};

it('does not submit another address while the previous booking outcome is unknown',async()=>{
 vi.mocked(post).mockRejectedValueOnce(new TypeError('Response lost'));
 vi.mocked(api).mockRejectedValue(new HttpError('Not found',404));
 const body={start_at:'2027-01-10T03:00:00Z',end_at:'2027-01-11T03:00:00Z',items:[{type_id:'p',quantity:1}],delivery_address:'12 Đường Kiểm Thử, TP. Hồ Chí Minh'};
 await expect(executeIntent('address-owner','BOOKING','new','/rentals',body)).rejects.toThrow('Response lost');
 await expect(executeIntent('address-owner','BOOKING','new','/rentals',{...body,delivery_address:'99 Đường Kiểm Thử, TP. Hồ Chí Minh'})).rejects.toThrow('Kiểm tra kết quả');
 expect(post).toHaveBeenCalledTimes(1);
});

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

it('deduplicates simultaneous button clicks and only starts a new intent after the final result is acknowledged',async()=>{
 let done!:(value:unknown)=>void;
 vi.mocked(post).mockImplementation(()=>new Promise(resolve=>{done=resolve;}));
 const first=executeIntent('double-click','BOOKING','new','/rentals',{items:[]});
 const second=executeIntent('double-click','BOOKING','new','/rentals',{items:[]});
 const saved=listIntents('double-click')[0];done({...pending,operation_id:saved.id,state:'COMPLETED'});
 await Promise.all([first,second]);expect(post).toHaveBeenCalledTimes(1);
 acknowledgeIntent('double-click',saved.id);
 vi.mocked(post).mockResolvedValue({...pending,state:'COMPLETED'});
 await executeIntent('double-click','BOOKING','new','/rentals',{items:[]});
 expect(post).toHaveBeenCalledTimes(2);
 expect(listIntents('double-click')[1].id).not.toBe(saved.id);
});

it('does not create a second booking when the lost response was already completed before retry',async()=>{
 const body={start_at:'2027-01-01T03:00:00.000Z',end_at:'2027-01-02T03:00:00.000Z',items:[{type_id:'a',quantity:1}],quote_token:'old-quote'};
 vi.mocked(post).mockRejectedValueOnce(new TypeError('Lost response'));
 await expect(executeIntent('already-completed','BOOKING','new','/rentals',body)).rejects.toThrow();
 const saved=listIntents('already-completed')[0];vi.mocked(api).mockResolvedValue({...pending,operation_id:saved.id,state:'COMPLETED'});
 // A refreshed quote does not turn retrying the same cart into a new business intent.
 const recovered=await executeIntent('already-completed','BOOKING','new','/rentals',{...body,quote_token:'fresh-quote'});
 expect(recovered.operation_id).toBe(saved.id);expect(post).toHaveBeenCalledTimes(1);
 await executeIntent('already-completed','BOOKING','new','/rentals',{...body,quote_token:'another-quote'});expect(post).toHaveBeenCalledTimes(1);
});


it('never sends an old account intent with credentials changed while reconciling',async()=>{
 vi.mocked(token).mockReturnValue('original-session');
 vi.mocked(post).mockRejectedValueOnce(new TypeError('Offline'));
 await expect(executeIntent('switched-account','HANDOVER','order','/handover',{unit_codes:['A']})).rejects.toThrow();
 const saved=listIntents('switched-account')[0];
 let reject!:(reason:unknown)=>void;vi.mocked(api).mockImplementation(()=>new Promise((_resolve,fail)=>{reject=fail;}));
 const replay=resendIntent('switched-account',saved.id);
 vi.mocked(token).mockReturnValue('another-account-session');reject(new HttpError('Not found',404));
 await expect(replay).rejects.toThrow('đã thay đổi');expect(post).toHaveBeenCalledTimes(1);
});

it('preserves acknowledgment and terminal results when older responses arrive late',async()=>{
 vi.mocked(post).mockResolvedValue({...pending,operation_id:'late-result'});
 await executeIntent('late-result-owner','BOOKING','new','/rentals',{});
 const saved=listIntents('late-result-owner')[0];
 let complete!:(value:unknown)=>void;vi.mocked(api).mockImplementationOnce(()=>new Promise(resolve=>{complete=resolve;}));
 const stale=reconcileIntent(saved.owner,saved.id);
 acknowledgeIntent(saved.owner,saved.id,true);
 vi.mocked(api).mockResolvedValue({...pending,operation_id:saved.id,state:'COMPLETED'});
 await reconcileIntent(saved.owner,saved.id);acknowledgeIntent(saved.owner,saved.id);
 complete({...pending,operation_id:saved.id});await stale;
 const result=listIntents(saved.owner)[0];expect(result.state).toBe('COMPLETED');expect(result.acknowledged).toBe(true);expect(result.cart_pending).toBe(false);
});


it('allows the next distinct action after recovering a completed handover',async()=>{
 vi.mocked(post).mockRejectedValueOnce(new TypeError('Lost response'));
 await expect(executeIntent('next-action-owner','HANDOVER','order','/handover',{unit_codes:['A']})).rejects.toThrow();
 const saved=listIntents('next-action-owner')[0];
 vi.mocked(api).mockResolvedValue({...pending,operation_id:saved.id,kind:'HANDOVER',state:'COMPLETED'});
 vi.mocked(post).mockResolvedValue({...pending,kind:'RETURN'});
 await executeIntent('next-action-owner','RETURN','order','/return',{items:[]});
 expect(post).toHaveBeenCalledTimes(2);expect(vi.mocked(post).mock.calls[1][1]).toBe('/return');
 expect(listIntents(saved.owner).find(i=>i.id===saved.id)?.acknowledged).toBe(true);
});
