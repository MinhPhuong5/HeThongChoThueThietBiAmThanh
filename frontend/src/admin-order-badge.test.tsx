import {afterEach,expect,it,vi} from 'vitest';
import {act,cleanup,render,screen} from '@testing-library/react';
import {AdminOrderBadge} from './admin-order-badge';
import {api} from './api';
vi.mock('./api',()=>({api:vi.fn()}));
afterEach(()=>{cleanup();vi.useRealTimers();vi.resetAllMocks();});
it('loads confirmed-order counts, polls for new orders and clears after processing',async()=>{
 vi.useFakeTimers();let count=2;vi.mocked(api).mockImplementation(async()=>({total:count}) as never);
 render(<AdminOrderBadge/>);await act(async()=>{});
 expect(screen.getByLabelText('2 đơn chờ bàn giao')).toHaveTextContent('2');
 expect(api).toHaveBeenCalledWith('rental','/rentals?status=CONFIRMED&page=1&page_size=1',expect.any(Object));
 count=3;await act(async()=>{await vi.advanceTimersByTimeAsync(5000);});expect(screen.getByLabelText('3 đơn chờ bàn giao')).toHaveTextContent('3');
 count=0;await act(async()=>{window.dispatchEvent(new Event('echo-rent:orders-changed'));});expect(screen.queryByLabelText(/đơn chờ bàn giao/)).not.toBeInTheDocument();
});
