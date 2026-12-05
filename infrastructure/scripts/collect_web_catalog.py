"""Fetch real retailer product cards and cache image sources for operator import."""
import html,json,re,time
from pathlib import Path
from urllib.parse import urljoin
import httpx

ROOT=Path(__file__).resolve().parents[2]
PATH=ROOT/'storage/operations/web-catalog-discovery.json'
PAGES={'MIXER': 'https://www.thomannmusic.com/analogue_mixing_desks.html', 'SPEAKER': 'https://www.thomannmusic.com/active_loudspeakers_fr.html', 'MICROPHONE': 'https://www.thomannmusic.com/dynamic_microphones.html', 'ACCESSORY': 'https://www.thomannmusic.com/microphone_stands.html', 'AMPLIFIER': 'https://www.thomann.de/de/alle-produkte-der-kategorie-verstaerker-endstufen.html', 'PLAYER': 'https://www.thomann.de/de/alle-produkte-der-kategorie-cd-player.html', 'RECORDING': 'https://www.thomann.de/de/usb_audio_interfaces.html', 'PROCESSOR': 'https://www.thomann.de/de/alle-produkte-der-kategorie-effektgeraete.html'}

def fetch(client,url):
 for attempt in range(5):
  response=client.get(url)
  if response.status_code not in (429,503):response.raise_for_status();return response
  delay=max(int(response.headers.get('Retry-After','0')) if response.headers.get('Retry-After','').isdigit() else 0,30*(attempt+1))
  print(json.dumps({'retry':response.status_code,'wait_seconds':delay,'url':url}),flush=True);time.sleep(delay)
 response.raise_for_status()

def cards(response,code):
 rows=[]
 for block in re.split(r'<div class="fx-product-list-entry"',response.text)[1:]:
  def field(pattern):
   match=re.search(pattern,block,re.S)
   return html.unescape(re.sub('<[^>]+>','',match.group(1)).strip()) if match else ''
  brand=field(r'class="title__manufacturer">(.*?)</span>');model=field(r'class="title__name">(.*?)</span>')
  href=field(r'class="product__image" href="([^"]+)"');image=field(r'data-srcset="([^"]+)"')
  if brand and model and href and image and not any(t in model.lower() for t in ['b-stock','bundle','set','pack']):
   rows.append(dict(category=code,name=brand+' '+model,brand=brand,model=model,source_url=urljoin(str(response.url),href.split('?')[0]),image_url=image))
 return list({p['source_url']:p for p in rows}.values())

def main():
 data=json.loads(PATH.read_text(encoding='utf-8')) if PATH.exists() else {}
 with httpx.Client(follow_redirects=True,timeout=45) as client:
  for code,page in PAGES.items():
   if len(data.get(code,{}).get('rows',[]))>=10:continue
   response=fetch(client,page);rows=cards(response,code)
   data[code]=dict(url=str(response.url),status=response.status_code,rows=rows)
   PATH.parent.mkdir(parents=True,exist_ok=True);PATH.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
   print(json.dumps({'category':code,'found':len(rows),'names':[p['name'] for p in rows[:10]]}),flush=True)
   time.sleep(3)
 if any(len(data[c]['rows'])<10 for c in PAGES):raise RuntimeError('Some categories need additional sources')

if __name__=='__main__':main()
