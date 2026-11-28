import io
from PIL import Image

def test_valid_upload_immutable_paths_and_validation(stock,equipment,headers):
    type_id,_=stock(1)
    def photo(color):
        out=io.BytesIO();Image.new('RGB',(30,30),color).save(out,format='PNG');return out.getvalue()
    def upload(raw,name='photo.png'):
        return equipment.post(f'/admin/types/{type_id}/image',headers=headers,files={'file':(name,raw,'image/png')})
    first=upload(photo('red'));assert first.status_code==200,first.text
    url=first.json()['image_url'];path=url.removeprefix('/api/equipment')
    original=equipment.get(path);assert original.status_code==200 and original.headers['content-type']=='image/webp'
    second=upload(photo('blue'));assert second.status_code==200 and second.json()['image_url']!=url
    assert equipment.get(path).content==original.content
    assert equipment.get('/catalog/'+type_id).json()['image_url']==second.json()['image_url']
    assert upload(b'<svg onload="alert(1)"></svg>','attack.svg').status_code==422
    assert upload(b'x'*(5*1024*1024+1)).status_code==413
    assert equipment.post(f'/admin/types/{type_id}/image',files={'file':('x.png',photo('red'),'image/png')}).status_code==401
