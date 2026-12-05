import {useState} from 'react';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {RentalDateTime,isRentalSlot,normalizeRentalWindow,rentalBounds} from './rental-date-time';

afterEach(cleanup);
it('replaces expired drafts using Vietnam time, lead time and opening hours',()=>{
 const now=Date.parse('2026-12-05T13:04:15+07:00');
 expect(normalizeRentalWindow('2026-11-28T20:30','2026-11-30T14:00',now)).toEqual({start:'2026-12-05T14:30',end:'2026-12-06T14:30'});
 expect(rentalBounds(Date.parse('2026-12-05T20:31:00+07:00'))).toBe('2026-12-06T08:00');
 expect(rentalBounds(Date.parse('2026-12-05T13:00:00+07:00'))).toBe('2026-12-05T14:00');
 expect(normalizeRentalWindow('2026-12-07T15:00','2026-12-07T16:00',now).end).toBe('2026-12-08T15:00');
});
it('disables past dates and earlier time slots and prevents typed past dates',()=>{
 const change=vi.fn();render(<RentalDateTime label="Nhận thiết bị" dateLabel="Ngày nhận" timeLabel="Giờ nhận" value="2026-12-05T14:30" min="2026-12-05T14:30" onChange={change}/>);
 expect(screen.getByLabelText('Ngày nhận')).toHaveAttribute('min','2026-12-05');
 expect(screen.getByRole('option',{name:'14:00'})).toBeDisabled();
 expect(screen.getByRole('option',{name:'14:30'})).toBeEnabled();
 fireEvent.change(screen.getByLabelText('Ngày nhận'),{target:{value:'2026-11-28'}});expect(change).not.toHaveBeenCalled();
});
function Picker(){const [value,setValue]=useState('');return <><RentalDateTime label="Nhận thiết bị" dateLabel="Ngày nhận" timeLabel="Giờ nhận" value={value} onChange={setValue}/><output aria-label="Lịch chọn">{value}</output></>;}

it('offers only whole and half hours within opening hours',()=>{
 render(<Picker/>);
 const options=Array.from((screen.getByLabelText('Giờ nhận') as HTMLSelectElement).options).map(option=>option.value).filter(Boolean);
 expect(options).toHaveLength(28);
 expect(options[0]).toBe('08:00');expect(options.at(-1)).toBe('21:30');
 expect(options.every(value=>/^\d{2}:(00|30)$/.test(value))).toBe(true);
 fireEvent.change(screen.getByLabelText('Ngày nhận'),{target:{value:'2027-01-10'}});
 fireEvent.change(screen.getByLabelText('Giờ nhận'),{target:{value:'10:30'}});
 expect(screen.getByLabelText('Lịch chọn')).toHaveTextContent('2027-01-10T10:30');
});

it('keeps a selected time when the date is chosen afterwards',()=>{
 render(<Picker/>);
 fireEvent.change(screen.getByLabelText('Giờ nhận'),{target:{value:'09:00'}});
 fireEvent.change(screen.getByLabelText('Ngày nhận'),{target:{value:'2027-01-10'}});
 expect(screen.getByLabelText('Lịch chọn')).toHaveTextContent('2027-01-10T09:00');
});

it('requires an explicit valid time for old drafts containing unsupported minutes',()=>{
 const change=vi.fn();
 render(<RentalDateTime label="Nhận thiết bị" dateLabel="Ngày nhận" timeLabel="Giờ nhận" value="2027-01-10T15:34" onChange={change}/>);
 expect(screen.getByLabelText('Ngày nhận')).toHaveValue('2027-01-10');
 expect(screen.getByLabelText('Giờ nhận')).toHaveValue('');
 expect(isRentalSlot('2027-01-10T15:34')).toBe(false);
 fireEvent.change(screen.getByLabelText('Giờ nhận'),{target:{value:'16:00'}});
 expect(change).toHaveBeenCalledWith('2027-01-10T16:00');
});
