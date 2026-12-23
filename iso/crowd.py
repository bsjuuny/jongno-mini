"""Public Seoul crowd guide. No private credentials."""
import json,time,re
from http.client import HTTPSConnection
from urllib.parse import urlencode
from datetime import datetime,timezone,timedelta
areas=['광장(전통)시장','동대문역','DDP(동대문디자인플라자)','창덕궁·종묘','종로·청계 관광특구','동대문 관광특구']
levels=['여유','보통','약간 붐빔','붐빔']
cached={};last=-1000
def load():
 global last,cached
 if time.monotonic()-last<(300 if cached and not cached.get('delayed') else 60):return cached
 guide='/dataVisual/seoul/guide.do'
 def get(path):
  c=HTTPSConnection('data.seoul.go.kr',timeout=4)
  try:
   headers={'User-Agent':'JongnoMini/1.0'} if path==guide else {'Referer':'https://data.seoul.go.kr'+guide,'X-Requested-With':'XMLHttpRequest'}
   c.request('GET',path,headers=headers)
   r=c.getresponse()
   if r.status!=200:raise ValueError()
   raw=r.read(1000000)
   if path!=guide:return json.loads(raw)
  finally:c.close()
 try:
  get(guide)
  rows=get('/SeoulRtd/api/hotspot-category?'+urlencode(dict(page=1,category='전체보기',count=200,sort='false')))['row']
  stamp=get('/SeoulRtd/refresh')['pptln_time'][:16]
  age=(datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)-datetime.strptime(stamp,'%Y-%m-%d %H:%M')).total_seconds()
  if age< -120:raise ValueError()
  byname={r['area_nm']:r['area_congest_lvl'] for r in rows}
  cached=dict(time=stamp,delayed=age>3600,levels=[levels.index(byname[n])+1 if byname.get(n) in levels else 0 for n in areas])
  if not any(cached['levels']):cached={}
 except Exception:
  if cached:cached=dict(cached,delayed=True)
 last=time.monotonic()
 return cached
if __name__=='__main__':
 from pathlib import Path
 info=load();print(info)
 if info:Path('crowd_snapshot.json').write_text(json.dumps(info),'utf8')

