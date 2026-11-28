import {test,expect,type Page} from '@playwright/test';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
const root=resolve(import.meta.dirname,'../..');
function fixture(action:string,...args:string[]){return execFileSync('docker',['compose','-p','audio-rental-tests','--env-file','.env','--env-file','.secrets/test-gateway.env','-f','docker-compose.yml','-f','docker-compose.test.yml','exec','-T','rental','python','/tests/browser_fixture.py',action,...args],{cwd:root,encoding:'utf8'}).trim();}
type Setup={admin:{email:string;password:string};customer:{id:string;email:string;password:string;name:string};product:{id:string;name:string};category:{id:string;name:string};start:string;end:string;extended:string};
let data:Setup;
test.beforeEach(()=>{data=JSON.parse(fixture('prepare'));});
async function login(page:Page,role:'admin'|'customer'='customer'){
 await page.goto('/login');await page.getByLabel('Email',{exact:true}).fill(data[role].email);await page.getByLabel('Mật khẩu',{exact:true}).fill(data[role].password);await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();
 await expect(page).toHaveURL(role==='admin'?/\/admin$/:/18090\/$/);
}
async function cart(page:Page){
 await page.getByLabel('Tìm thiết bị').fill(data.product.name);await page.getByRole('button',{name:`Thêm ${data.product.name} vào giỏ`}).click();await page.getByRole('link',{name:/Giỏ thuê/}).click();
 await page.getByLabel('Ngày nhận',{exact:true}).fill(data.start);await page.getByLabel('Giờ nhận',{exact:true}).selectOption('10:00');await page.getByLabel('Ngày trả',{exact:true}).fill(data.end);await page.getByLabel('Giờ trả',{exact:true}).selectOption('10:00');
 await expect(page.getByRole('button',{name:'Xác nhận đặt thuê',exact:true})).toBeEnabled();
}
async function booking(page:Page){const response=page.waitForResponse(r=>r.url().endsWith('/api/rental/rentals')&&r.request().method()==='POST');await page.getByRole('button',{name:'Xác nhận đặt thuê',exact:true}).click();const result=await (await response).json();expect(result.order_id).toBeTruthy();await expect(page).toHaveURL(/\/rentals/);await expect(page.getByText('Đang kiểm tra và phân bổ thiết bị…')).toHaveCount(0);return result.order_id as string;}
async function layout(page:Page){expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);}
test('customer register, search, details, draft, create once, logout and recover',async({page})=>{
 await page.goto('/register');await page.getByLabel('Họ và tên').fill('Browser register');await page.getByLabel('Email',{exact:true}).fill(`new-${Date.now()}@example.test`);await page.getByLabel('Mật khẩu',{exact:true}).fill(data.customer.password);await page.getByRole('button',{name:'Đăng ký tài khoản',exact:true}).click();await expect(page).toHaveURL(/18090\/$/);await layout(page);
 await page.getByLabel('Tìm thiết bị').fill(data.product.name);await page.getByRole('button',{name:`Chi tiết ${data.product.name}`}).click();await expect(page.getByRole('dialog')).toBeVisible();await page.getByLabel('Đóng',{exact:true}).click();
 await cart(page);await page.getByLabel(`Số lượng ${data.product.name}`).fill('2');await page.reload();await expect(page.getByLabel(`Số lượng ${data.product.name}`)).toHaveValue('2');await expect(page.getByLabel('Giờ nhận')).toHaveValue('10:00');await layout(page);const id=await booking(page);await expect(page.getByText(id.slice(0,8).toUpperCase(),{exact:false}).first()).toBeVisible();
 if((page.viewportSize()?.width||0)<1000)await page.getByLabel('Mở menu').click();await page.getByRole('button',{name:'Đăng xuất',exact:true}).click();await expect(page).toHaveURL(/login/);expect(await page.evaluate(()=>Object.entries(localStorage).some(([k,v])=>k.includes('token')||v.includes('access_token')))).toBe(false);
});
test('admin role, customers, operations, inventory and image upload',async({page})=>{
 await login(page,'admin');await expect(page.getByRole('heading',{name:'Tổng quan vận hành'})).toBeVisible();await layout(page);
 await page.goto('/admin/equipment');await page.getByRole('searchbox',{name:'Tìm kiếm',exact:true}).fill(data.product.name);await page.getByRole('button',{name:'Chỉnh sửa',exact:true}).click();await expect(page.getByRole('dialog')).toBeVisible();await page.getByLabel('Giá thuê / 24 giờ (VND)',{exact:true}).fill('110000');
 await page.getByLabel('Ảnh sản phẩm',{exact:true}).setInputFiles({name:'test.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAwAAAAMCAIAAADZF8uwAAAAF0lEQVR4nGP8z0AYMBGhhmFUEQOdgwAAz+ABFyTybdUAAAAASUVORK5CYII=','base64')});await page.getByRole('button',{name:'Lưu loại thiết bị',exact:true}).click();await expect(page.getByRole('dialog')).toHaveCount(0);
 await page.goto('/admin/customers');await page.getByRole('searchbox',{name:'Tìm kiếm',exact:true}).fill(data.customer.email);await page.getByRole('button',{name:'Chi tiết',exact:true}).click();await expect(page.getByRole('dialog')).toBeVisible();await page.getByRole('button',{name:'Công nợ & bồi thường',exact:true}).click();await expect(page.getByText('Không có khoản công nợ')).toBeVisible();await page.getByLabel('Đóng',{exact:true}).click();
 await page.goto('/admin/operations');await expect(page.getByRole('heading',{name:'Thao tác hệ thống'})).toBeVisible();await layout(page);await page.goto('/admin/schedule');await layout(page);
});
test('lost booking response reconciles same intent and admin handover and normal early return',async({page})=>{
 await login(page);await cart(page);let orderId='';let intercepted=false;
 await page.route('**/api/rental/rentals',async route=>{if(route.request().method()!=='POST'||intercepted){await route.continue();return;}intercepted=true;const response=await route.fetch();orderId=(await response.json()).order_id;await route.abort('connectionreset');});
 await page.getByRole('button',{name:'Xác nhận đặt thuê',exact:true}).click();await expect.poll(()=>orderId).not.toBe('');await page.unroute('**/api/rental/rentals');await page.reload();await expect.poll(()=>page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.startsWith('echo-rent:intents:')).flatMap(([,v])=>JSON.parse(v)).filter(i=>i.kind==='BOOKING').length)).toBe(1);await expect.poll(()=>page.evaluate(async(id)=>{const r=await fetch('/api/rental/rentals/'+id,{headers:{Authorization:'Bearer '+sessionStorage.getItem('token')}});return (await r.json()).payment_url;},orderId)).toBeTruthy();
 fixture('paid',orderId);fixture('ready',orderId);
 await page.evaluate(()=>sessionStorage.clear());await page.goto('/login');await login(page,'admin');await page.goto('/rentals');await page.getByRole('searchbox',{name:'Tìm kiếm',exact:true}).fill(orderId);await expect(page.getByText('Đã xác nhận',{exact:true}).first()).toBeVisible();await page.getByRole('button',{name:'Bàn giao',exact:true}).click();await page.getByRole('dialog').getByRole('checkbox').check();await page.getByRole('button',{name:'Hoàn tất bàn giao',exact:true}).click();await expect(page.getByRole('dialog')).toHaveCount(0);await page.getByRole('button',{name:'Xác nhận trả',exact:true}).click();await page.getByRole('button',{name:'Xác nhận đã nhận trả',exact:true}).click();await expect(page.getByRole('dialog')).toHaveCount(0);await expect(page.getByText('Đã trả',{exact:true})).toBeVisible();
});
test('expired session preserves draft, 403 and network errors preserve valid session',async({page,context})=>{
 await login(page);await cart(page);await page.route('**/api/equipment/cart/quote',route=>route.fulfill({status:403,contentType:'application/json',body:JSON.stringify({detail:'Không đủ quyền'})}));await page.reload();await expect(page.getByRole('alert').filter({hasText:'Không đủ quyền'})).toBeVisible();await expect(page).toHaveURL(/cart/);await page.unroute('**/api/equipment/cart/quote');
 await context.setOffline(true);await page.getByLabel('Giờ trả',{exact:true}).selectOption('10:30');await expect(page.getByRole('alert').first()).toBeVisible();await context.setOffline(false);await expect(page).toHaveURL(/cart/);
 await page.evaluate(()=>{for(const key of Object.keys(sessionStorage))if(key.includes('token'))sessionStorage.setItem(key,'expired.invalid.token');});await page.reload();await expect(page).toHaveURL(/login/);await page.getByLabel('Email',{exact:true}).fill(data.customer.email);await page.getByLabel('Mật khẩu',{exact:true}).fill(data.customer.password);await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();await expect(page).toHaveURL(/cart/);await expect(page.getByLabel(`Số lượng ${data.product.name}`)).toHaveValue('1');
});
