import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen} from '@testing-library/react';
import {api} from './api';
import {AdminProductMediaProvider,ProductIdentity} from './product-media';
vi.mock('./api',()=>({api:vi.fn()}));
afterEach(()=>{cleanup();vi.resetAllMocks();});
it('maps paginated products to photos by ID while retaining historical names',async()=>{
 vi.mocked(api).mockImplementation(async(_service,path)=>path.includes('page=2&')?{items:[{id:'second',name:'Same name',image_url:'/second.webp'}],total_pages:2} as never:{items:[{id:'first',name:'Same name',image_url:'/first.webp'}],total_pages:2} as never);
 render(<AdminProductMediaProvider><ProductIdentity productId="first" name="Tên trong đơn"/><ProductIdentity productId="second" name="Thiết bị ngừng hoạt động"/></AdminProductMediaProvider>);
 expect(await screen.findByAltText('Tên trong đơn')).toHaveAttribute('src','/first.webp');
 expect(await screen.findByAltText('Thiết bị ngừng hoạt động')).toHaveAttribute('src','/second.webp');
 expect(api).toHaveBeenCalledTimes(2);
});
it('uses a placeholder when a photo fails without hiding the product or its physical code',()=>{
 render(<ProductIdentity productId="product" name="Loa" imageUrl="/missing.webp"><code>LOA-00000001</code></ProductIdentity>);
 fireEvent.error(screen.getByAltText('Loa'));
 expect(screen.queryByRole('img')).not.toBeInTheDocument();expect(screen.getByLabelText('Ảnh Loa')).toBeInTheDocument();expect(screen.getByText('LOA-00000001')).toBeInTheDocument();
});
