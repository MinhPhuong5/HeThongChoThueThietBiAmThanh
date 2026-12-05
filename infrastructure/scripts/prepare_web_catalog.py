"""Prepare 10 real models per business category, source photos and provenance."""
import hashlib,io,json,time
from collections import Counter
from pathlib import Path
import httpx
from PIL import Image
from collect_web_catalog import ROOT,PATH,PAGES,fetch

PLAN=ROOT/'storage/operations/real-web-catalog-20261204.json'
def save(plan):PLAN.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
 if PLAN.exists():plan=json.loads(PLAN.read_text(encoding='utf-8'))
 elif (ROOT/'infrastructure/data/web-products-20261204.json').exists():
  plan={'version':1,'products':json.loads((ROOT/'infrastructure/data/web-products-20261204.json').read_text(encoding='utf-8'))['products']};save(plan)
 else:
  discovered=json.loads(PATH.read_text(encoding='utf-8'));products=[]
  for category in PAGES:
   rows=discovered[category]['rows'];chosen=[];brands=Counter()
   for limit in (2,4,10):
    for row in rows:
     if row in chosen or brands[row['brand']]>=limit:continue
     if category=='AMPLIFIER' and any(k in row['name'].lower() for k in ('pmp ','powermate')):continue
     chosen.append(row);brands[row['brand']]+=1
     if len(chosen)==10:break
    if len(chosen)==10:break
   assert len(chosen)==10,category
   for row in chosen:row['category_source_url']=discovered[category]['url']
   products.extend(chosen)
  plan={'version':1,'products':products};save(plan)
 with httpx.Client(follow_redirects=True,timeout=45) as client:
  for i,p in enumerate(plan['products']):
   if p.get('local_image') and (ROOT/p['local_image']).is_file():continue
   # A retailer card binds the model name, product link and image ID together.
   # Use that same published photo at the retailer's standard 600px size.
   p['image_url']=p['image_url'].replace('/thumb220x220/','/padthumb600x600/')
   raw=fetch(client,p['image_url']).content
   with Image.open(io.BytesIO(raw)) as image:
    assert image.format in ('JPEG','PNG','WEBP') and min(image.size)>=150,(p['name'],image.size)
    p['image_dimensions']=list(image.size);extension={'JPEG':'jpg','PNG':'png','WEBP':'webp'}[image.format]
    image.verify()
   assert len(raw)<=5*1024*1024
   digest=hashlib.sha256(raw).hexdigest();target=ROOT/'storage/operations/web-catalog-images'/f'{digest}.{extension}'
   target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
   p['local_image']=target.relative_to(ROOT).as_posix();p['image_sha256']=digest
   save(plan);print(json.dumps({'prepared':i+1,'of':len(plan['products']),'category':p['category'],'name':p['name'],'pixels':p['image_dimensions']}),flush=True)
   time.sleep(1)
 assert len(plan['products'])==80 and len({p['source_url'] for p in plan['products']})==80
 print(json.dumps({'ready':True,'counts':dict(Counter(p['category'] for p in plan['products']))}),flush=True)

if __name__=='__main__':main()
