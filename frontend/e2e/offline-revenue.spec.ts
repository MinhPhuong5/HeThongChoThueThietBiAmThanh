import {test,expect,type Page} from '@playwright/test';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
const root=resolve(import.meta.dirname,'../..');
const compose=['compose','-p','echo-revenue-tests','-f','docker-compose.yml','-f','docker-compose.test.yml'];
function fixture(...args:string[]){return execFileSync('docker',[...compose,'exec','-T','rental','python','/tests/browser_fixture.py',...args],{cwd:root,encoding:'utf8'}).trim();}
let data:any;
test.beforeEach(()=>{data=JSON.parse(fixture('prepare'));});
async function login(page:Page,role:'admin'|'customer'){
 await page.goto('/login');await page.getByLabel('Email',{exact:true}).fill(data[role].email);await page.getByLabel('Mật khẩu',{exact:true}).fill(data[role].password);await page.getByRole('button',{name:'Đăng nhập',exact:true}).click();await expect(page).toHaveURL(role==='admin'?/\/admin$/:/18094\/$/);
}
async function book(page:Page){
 await page.getByLabel('Tìm thiết bị').fill(data.product.name);await page.getByRole('button',{name:`Thêm ${data.product.name} vào giỏ`}).click();await page.goto('/cart');
 await page.getByLabel('Ngày nhận',{exact:true}).fill(data.start);await page.getByLabel('Giờ nhận',{exact:true}).selectOption('10:00');await page.getByLabel('Ngày trả',{exact:true}).fill(data.end);await page.getByLabel('Giờ trả',{exact:true}).selectOption('10:00');
 await page.getByLabel('Địa chỉ giao hàng',{exact:true}).fill('12 Đường Kiểm Thử, Phường Demo, TP. Hồ Chí Minh');
 await page.reload();await expect(page.getByLabel('Địa chỉ giao hàng',{exact:true})).toHaveValue('12 Đường Kiểm Thử, Phường Demo, TP. Hồ Chí Minh');
 await expect(page.getByText('Khách hàng thanh toán trực tiếp khi nhận thiết bị.')).toBeVisible();
 const response=page.waitForResponse(r=>r.url().endsWith('/api/rental/rentals')&&r.request().method()==='POST');await page.getByRole('button',{name:'Xác nhận đặt thuê',exact:true}).click();const op=await (await response).json();await expect(page.locator('.order-card').filter({hasText:data.product.name})).toContainText('Đã xác nhận',{timeout:45000});await expect(page.locator('.order-card').filter({hasText:data.product.name})).toContainText('12 Đường Kiểm Thử, Phường Demo, TP. Hồ Chí Minh');return op.order_id as string;
}
test('offline booking, draft persistence and cancellation without payment UI',async({page})=>{
 await login(page,'customer');const id=await book(page);await page.reload();await expect(page.locator('.order-card')).toContainText(id.slice(0,8).toUpperCase());
 for(const label of ['Gia hạn','Thanh toán VNPAY','Công nợ của tôi','Chứng từ thanh toán','Hoàn tiền'])await expect(page.getByRole('link',{name:label,exact:true})).toHaveCount(0);
 await page.getByRole('button',{name:'Hủy đơn',exact:true}).click();await page.getByRole('button',{name:'Xác nhận hủy',exact:true}).click();await expect(page.locator('.order-card')).toContainText('Đã hủy',{timeout:45000});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
});
test('admin handover, return, revenue charts and Excel',async({page})=>{
 await login(page,'customer');const id=await book(page);fixture('ready',id);await page.evaluate(()=>sessionStorage.clear());await login(page,'admin');await page.goto('/rentals');await page.getByRole('searchbox',{name:'Tìm kiếm',exact:true}).fill(id);
 await page.getByRole('button',{name:'Bàn giao',exact:true}).click();for(const checkbox of await page.getByRole('dialog').getByRole('checkbox').all())await checkbox.check();await page.getByRole('button',{name:'Hoàn tất bàn giao',exact:true}).click();await expect(page.getByRole('dialog')).toHaveCount(0,{timeout:45000});await expect(page.locator('.order-card')).toContainText('Đang thuê');
 await expect(page.getByRole('button',{name:'Gia hạn',exact:true})).toHaveCount(0);await page.getByRole('button',{name:'Xác nhận trả',exact:true}).click();await page.getByRole('button',{name:'Xác nhận đã nhận trả',exact:true}).click();await expect(page.getByRole('dialog')).toHaveCount(0,{timeout:45000});await expect(page.locator('.order-card')).toContainText('Đã trả');
 await page.goto('/admin/revenue');await expect(page.getByRole('main',{name:'Quản lý doanh thu'})).toBeVisible();await page.getByLabel('Mã đơn',{exact:true}).fill(id);const filtered=page.waitForResponse(r=>r.url().includes('/api/revenue/admin/entries?')&&new URL(r.url()).searchParams.get('search')===id&&r.status()===200);await page.getByRole('button',{name:'Lọc',exact:true}).click();await filtered;await expect(page.getByRole('cell',{name:id,exact:true})).toHaveCount(2,{timeout:45000});await expect(page.getByRole('cell',{name:id,exact:true}).first()).toBeVisible();await expect(page.getByRole('cell',{name:'Phí giao hàng',exact:true})).toHaveCount(1);await expect(page.getByRole('cell',{name:'Phí giao hàng',exact:true})).toBeVisible();await expect(page.getByRole('cell',{name:'12 Đường Kiểm Thử, Phường Demo, TP. Hồ Chí Minh',exact:true})).toHaveCount(2);
 await expect(page.getByRole('img',{name:'Cơ cấu tiền thuê, giao hàng, quá hạn và bồi thường'})).toBeVisible();await page.getByLabel('Thống kê theo',{exact:true}).selectOption('quarter');await page.getByRole('button',{name:'Lọc',exact:true}).click();
 const download=page.waitForEvent('download');await page.getByRole('button',{name:'Xuất Excel',exact:true}).click();expect((await download).suggestedFilename()).toMatch(/\.xlsx$/);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBe(true);
});
