import {useState} from 'react';
import {afterEach,expect,it} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {QuantityPicker} from './quantity-picker';

afterEach(cleanup);
function Picker({max=2,initial='1'}:{max?:number;initial?:string}){const [value,setValue]=useState(initial);return <QuantityPicker label="Số lượng" value={value} max={max} onChange={setValue}/>;}
it('blocks decrement below one and increment above stock for clicks and keyboard arrows',()=>{
 render(<Picker/>);const minus=screen.getByRole('button',{name:'Giảm số lượng'}),plus=screen.getByRole('button',{name:'Tăng số lượng'}),input=screen.getByLabelText('Số lượng');
 expect(minus).toBeDisabled();fireEvent.click(plus);expect(input).toHaveValue(2);expect(plus).toBeDisabled();
 fireEvent.keyDown(input,{key:'ArrowUp'});expect(input).toHaveValue(2);
 fireEvent.click(minus);expect(input).toHaveValue(1);expect(minus).toBeDisabled();
 fireEvent.keyDown(input,{key:'ArrowDown'});expect(input).toHaveValue(1);
});
it('disables both buttons and input when stock is zero',()=>{
 render(<Picker max={0}/>);expect(screen.getByLabelText('Số lượng')).toBeDisabled();
 expect(screen.getByRole('button',{name:'Giảm số lượng'})).toBeDisabled();expect(screen.getByRole('button',{name:'Tăng số lượng'})).toBeDisabled();
});
it('keeps excessive typed values visible, blocks increment and allows correction',()=>{
 render(<Picker/>);const input=screen.getByLabelText('Số lượng');fireEvent.change(input,{target:{value:'6'}});
 expect(input).toHaveValue(6);expect(screen.getByRole('button',{name:'Tăng số lượng'})).toBeDisabled();
 fireEvent.click(screen.getByRole('button',{name:'Giảm số lượng'}));expect(input).toHaveValue(5);
 fireEvent.change(input,{target:{value:''}});expect(screen.getByRole('button',{name:'Tăng số lượng'})).toBeDisabled();expect(screen.getByRole('button',{name:'Giảm số lượng'})).toBeDisabled();
});
