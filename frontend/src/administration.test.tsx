import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen} from '@testing-library/react';
import {SystemHealth} from './administration';
import {Schedule} from './admin';
import {api} from './api';
import {AppContext} from './context';
vi.mock('./api',()=>({api:vi.fn(),date:(value:string)=>value,money:(value:number)=>String(value)}));
afterEach(()=>{cleanup();vi.resetAllMocks();localStorage.clear();});

it('shows operational warnings separately from critical service failures',async()=>{
 vi.mocked(api).mockResolvedValue({services:{equipment:{status:'unavailable'}},gateway:true,business_queue:{pending:0,oldest_seconds:0,max_attempts:0},backup:null,alerts:[{code:'OFFSITE_NOT_CONFIGURED',level:'warning'},{code:'SERVICE_OR_DATABASE_UNAVAILABLE',level:'critical',service:'equipment'}],at:'2026-12-04T10:00:00+07:00'});
 render(<SystemHealth/>);
 expect(await screen.findByRole('status')).toHaveTextContent('Chưa cấu hình backup ngoài máy');
 expect(screen.getByRole('status')).toHaveClass('warning');
 expect(screen.getByRole('alert')).toHaveTextContent('equipment: Dịch vụ hoặc database không phản hồi');
 expect(screen.getByRole('alert')).toHaveClass('error');
});

it('does not describe a failed schedule request as an empty rental schedule',async()=>{
 vi.mocked(api).mockRejectedValue(new Error('Dịch vụ tạm thời chưa sẵn sàng.'));
 render(<AppContext.Provider value={{user:{id:'schedule-admin',name:'Admin',email:'a@example.test',role:'ADMIN'},setUser:vi.fn(),cart:[],setCart:vi.fn()}}><Schedule/></AppContext.Provider>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Dịch vụ tạm thời chưa sẵn sàng.');
 expect(screen.queryByText('Chưa có lịch thuê')).not.toBeInTheDocument();
});
