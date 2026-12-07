import {afterEach,expect,it} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {RevenueTimeline,RevenueComposition} from './revenue-charts';
afterEach(cleanup);
const amounts={rental:2000000,overdue:100000,compensation:400000,total:2500000};
it('fits a month of stacked data in one SVG and reveals exact amounts on focus',()=>{
 const periods=Array.from({length:29},(_,i)=>({...amounts,period:`2026-11-${String(i+1).padStart(2,'0')}T00:00:00`}));
 const {container}=render(<RevenueTimeline periods={periods} grain="day"/>);
 const bars=container.querySelectorAll('.revenue-column');expect(bars).toHaveLength(29);
 expect(container.querySelectorAll('.revenue-axis').length).toBeLessThan(20);
 fireEvent.focus(bars[28]);expect(screen.getByRole('tooltip')).toHaveTextContent('29/11');
 expect(screen.getByRole('tooltip')).toHaveTextContent('2.500.000');
 expect(screen.getByRole('tooltip')).toHaveTextContent('400.000');
 const segments=bars[0].querySelectorAll('rect[fill]:not([fill="transparent"])');
 const heights=Array.from(segments).map(r=>Number(r.getAttribute('height')));
 expect(heights[0]/heights[2]).toBeCloseTo(5);
 fireEvent.blur(bars[28]);expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
});
it('labels aggregated quarters and handles empty/zero values without invalid SVG',()=>{
 const {container,rerender}=render(<RevenueTimeline periods={[]} grain="day"/>);
 expect(screen.getByText('Chưa có doanh thu trong khoảng này')).toBeInTheDocument();
 rerender(<RevenueTimeline periods={[{rental:0,overdue:0,compensation:0,total:0,period:'2026-10-01'}]} grain="quarter"/>);
 expect(screen.getByText('Q4/2026')).toBeInTheDocument();
 expect(container.innerHTML).not.toMatch(/NaN|Infinity/);
});
it('keeps exact composition amounts and displays a neutral ring with no data',()=>{
 const {container,rerender}=render(<RevenueComposition amounts={amounts}/>);
 expect(screen.getByText('2.000.000 VND')).toBeInTheDocument();
 expect(screen.getByText('80%')).toBeInTheDocument();
 const arcs=container.querySelectorAll('circle[pathLength]');
 expect(arcs[0].getAttribute('stroke-dasharray')).toBe('80 20');
 expect(arcs[1].getAttribute('stroke-dashoffset')).toBe('-80');
 rerender(<RevenueComposition amounts={{rental:0,overdue:0,compensation:0,total:0}}/>);
 expect(container.innerHTML).not.toMatch(/NaN|Infinity/);
 expect(screen.getAllByText('0%')).toHaveLength(4);
});

