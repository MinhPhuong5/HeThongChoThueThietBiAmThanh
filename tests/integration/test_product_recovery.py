import io,uuid
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import httpx
from common.runtime import settings


def body(equipment,headers,type_id):
    data=equipment.get('/admin/types',params={'search':equipment.get('/catalog/'+type_id).json()['name']},headers=headers).json()['items']
    return next(row for row in data if row['id']==type_id)


def test_product_create_retry_resolves_original_payload_and_unique_update(stock,equipment,headers):
    first,_=stock(1);second,_=stock(1);original=body(equipment,headers,first);other=body(equipment,headers,second)
    created={**original,'name':'Retry '+uuid.uuid4().hex,'operation_id':uuid.uuid4().hex}
    def create(_):return httpx.post(settings.equipment_url+'/admin/types',headers=headers,json=created)
    with ThreadPoolExecutor(3) as pool:responses=list(pool.map(create,range(3)))
    assert [r.status_code for r in responses]==[201]*3
    ids={r.json()['id'] for r in responses};assert len(ids)==1
    resolved=equipment.get('/admin/product-operations/'+created['operation_id'],headers=headers)
    assert resolved.json()['id'] in ids
    assert equipment.get('/admin/types',headers=headers,params={'search':created['name']}).json()['total']==1
    assert equipment.post('/admin/types',headers=headers,json={**created,'name':'Changed'}).status_code==409
    assert equipment.post('/admin/types',headers=headers,json={**created,'operation_id':uuid.uuid4().hex}).status_code==409
    failed=equipment.put('/admin/types/'+first,headers=headers,json={**original,'name':other['name']})
    assert failed.status_code==409 and failed.headers['x-error-code']=='PRODUCT_NAME_EXISTS'
    assert 'Tên sản phẩm đã tồn tại' in failed.text and 'PostgreSQL' not in failed.text
    assert equipment.get('/catalog/'+first).json()['name']==original['name']
    assert equipment.put('/admin/types/'+first,headers=headers,json=original).status_code==200
    renamed={**original,'name':'Updated '+uuid.uuid4().hex}
    assert equipment.put('/admin/types/'+first,headers=headers,json=renamed).status_code==200
    assert equipment.put('/admin/types/'+first,json=renamed).status_code==401


def test_concurrent_product_rename_has_one_winner(stock,equipment,headers):
    ids=[stock(1)[0] for _ in range(2)];rows=[body(equipment,headers,i) for i in ids];name='Same '+uuid.uuid4().hex
    def send(i):return httpx.put(settings.equipment_url+'/admin/types/'+ids[i],headers=headers,json={**rows[i],'name':name})
    with ThreadPoolExecutor(2) as pool:responses=list(pool.map(send,range(2)))
    assert sorted(r.status_code for r in responses)==[200,409]
    assert equipment.get('/admin/types',headers=headers,params={'search':name}).json()['total']==1


def test_image_replay_gallery_and_primary_are_durable(stock,equipment,headers):
    product,_=stock(1);original=body(equipment,headers,product)['image_url']
    def photo(color):
        data=io.BytesIO();Image.new('RGB',(15,15),color).save(data,format='PNG');return data.getvalue()
    operation=uuid.uuid4().hex;raw=photo('red')
    def send(_):return httpx.post(settings.equipment_url+f'/admin/types/{product}/image',headers=headers,data={'operation_id':operation,'set_primary':'false'},files={'file':('red.png',raw,'image/png')})
    with ThreadPoolExecutor(3) as pool:responses=list(pool.map(send,range(3)))
    assert [r.status_code for r in responses]==[200]*3
    assert len({r.json()['image_url'] for r in responses})==1
    assert equipment.get('/admin/image-operations/'+operation,headers=headers).json()==responses[0].json()
    gallery=equipment.get(f'/admin/types/{product}/images',headers=headers).json();assert gallery['total']==1
    current=equipment.get('/catalog/'+product).json()['image_url']
    assert current==(original or responses[0].json()['image_url'])
    wrong=equipment.post(f'/admin/types/{product}/image',headers=headers,data={'operation_id':operation,'set_primary':'false'},files={'file':('blue.png',photo('blue'),'image/png')})
    assert wrong.status_code==409
    assert equipment.get(responses[0].json()['image_url'].removeprefix('/api/equipment')).status_code==200
    invalid=equipment.post(f'/admin/types/{product}/image',headers=headers,data={'operation_id':uuid.uuid4().hex},files={'file':('fake.png',b'not an image','image/png')})
    assert invalid.status_code==422
    assert equipment.get(f'/admin/types/{product}/images',headers=headers).json()['total']==1
