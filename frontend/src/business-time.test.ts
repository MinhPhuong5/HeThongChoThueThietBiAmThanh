import {expect,it} from 'vitest';
import {businessIso,businessCalendar,businessDays} from './business-time';

it('sends Vietnam calendar selections as the same UTC instant independently of device DST',()=>{
 expect(businessIso('2026-11-28T18:00')).toBe('2026-11-28T11:00:00.000Z');
 expect(businessIso('2026-03-08T08:00')).toBe('2026-03-08T01:00:00.000Z');
 expect(businessIso('2026-10-25T21:30')).toBe('2026-10-25T14:30:00.000Z');
 expect(businessCalendar('2026-11-28T23:00:00Z')).toBe('2026-11-29T06:00');
 expect(businessDays('2026-03-08T08:00','2026-03-09T08:00')).toBe(1);
});
