import {afterEach,expect,it,vi} from 'vitest';
import {api,token} from './api';
import {HttpError} from './http-errors';
import {executeRefundAction,acknowledgeRefundAction} from './refund-actions';
vi.mock('./api',()=>({api:vi.fn(),token:vi.fn()}));
afterEach(()=>{localStorage.clear();vi.resetAllMocks();});

it('persists only operation identity and recovers a lost bank-info response without storing bank data',async()=>{
 vi.mocked(token).mockReturnValue('session');vi.mocked(api).mockRejectedValueOnce(new TypeError('Lost response'));
 const body={bank_bin:'970436',bank_name:'BANK',account_number:'01234567890123',account_holder:'PRIVATE TEST NAME'};
 await expect(executeRefundAction('customer-a','refund-a','BANK_INFO','/refunds/refund-a/bank-info',body,'PUT')).rejects.toThrow('Không chuyển khoản lại');
 const stored=localStorage.getItem('echo-rent:refund-action:customer-a:refund-a:BANK_INFO')!;expect(stored).not.toContain(body.account_number);expect(stored).not.toContain(body.account_holder);expect(stored).not.toContain(body.bank_bin);
 const id=JSON.parse(stored).operation_id;vi.mocked(api).mockResolvedValueOnce({id:'refund-a',status:'PENDING'});await executeRefundAction('customer-a','refund-a','BANK_INFO','/refunds/refund-a/bank-info',body,'PUT');expect(vi.mocked(api).mock.calls[1][1]).toBe('/refund-operations/'+id);expect(vi.mocked(api).mock.calls.filter(([,p,o])=>o?.method==='PUT')).toHaveLength(1);acknowledgeRefundAction('customer-a','refund-a','BANK_INFO');expect(localStorage.getItem('echo-rent:refund-action:customer-a:refund-a:BANK_INFO')).toBeNull();
});

it('deduplicates concurrent confirmation clicks and keeps the server operation ID stable',async()=>{
 vi.mocked(token).mockReturnValue('session');let finish!:(value:unknown)=>void;vi.mocked(api).mockImplementation(()=>new Promise(resolve=>{finish=resolve;}));
 const first=executeRefundAction('admin-a','refund-b','CONFIRM','/admin/refunds/refund-b/confirm',{bank_transaction_ref:'TEST-TXN'});const second=executeRefundAction('admin-a','refund-b','CONFIRM','/admin/refunds/refund-b/confirm',{bank_transaction_ref:'TEST-TXN'});finish({id:'refund-b',status:'COMPLETED'});await Promise.all([first,second]);expect(api).toHaveBeenCalledTimes(1);expect(JSON.parse(vi.mocked(api).mock.calls[0][2]!.body as string).operation_id).toBeTruthy();
});

it('never posts with a new account token after waiting for the old account operation lookup',async()=>{
 vi.mocked(token).mockReturnValue('old-session');vi.mocked(api).mockRejectedValueOnce(new TypeError('Offline'));await expect(executeRefundAction('admin-old','refund-c','CONFIRM','/confirm',{})).rejects.toThrow();
 let fail!:(error:unknown)=>void;vi.mocked(api).mockImplementationOnce(()=>new Promise((_resolve,reject)=>{fail=reject;}));const retry=executeRefundAction('admin-old','refund-c','CONFIRM','/confirm',{});vi.mocked(token).mockReturnValue('new-account-session');fail(new HttpError('Not found',404));await expect(retry).rejects.toThrow('Phiên đăng nhập đã thay đổi');expect(api).toHaveBeenCalledTimes(2);
});
