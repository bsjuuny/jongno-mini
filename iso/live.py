"""Local viewer. Windows DPAPI."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.client import HTTPConnection
from urllib.parse import quote,urlencode,unquote
from pathlib import Path
from datetime import datetime,timezone,timedelta
import crowd
import re,os,time,json,math,vault,hmac,secrets
from xml.etree import ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
KST=timezone(timedelta(hours=9))
# Seoul OA-15262, 2026-11-02
ROUTES={'100100001': '01A', '106000004': '01B', '100100549': '100', '100100006': '101', '100100007': '102', '100100008': '103', '100100009': '104', '100100010': '105', '100100012': '107', '100100014': '109', '104000009': '111', '100100019': '140', '100100022': '143', '100100023': '144', '100100029': '150', '100100030': '151', '100100031': '152', '100100033': '160', '100100034': '162', '100100036': '171', '100100037': '172', '110000002': '173', '100100038': '201', '100100186': '2012', '100100189': '2014', '100100190': '2015', '100100039': '202', '100100191': '2112', '100100204': '2233', '100100042': '260', '100100043': '261', '100100044': '262', '100100046': '270', '100100047': '271', '100100048': '272', '100100049': '273', '100100051': '301', '100100061': '370', '100100068': '420', '100100409': '421', '100100605': '463', '100100082': '507', '100100086': '601', '100100089': '604', '100100450': '7011', '100100446': '7025', '100100110': '710', '100100111': '720', '100100112': '721', '100100499': '7212', '110000005': '8101', '100100593': 'N13', '100100610': 'N15', '100100592': 'N16', '100100586': 'N26', '100100591': 'N30', '104000011': 'N31', '117000002': 'N51', '100100588': 'N62', '123000013': 'N73', '100900010': '종로03', '100900004': '종로07', '100900005': '종로08', '100900009': '종로12'}
def get(host,path):
 if (host,path.split('?')[0])!=('ws.bus.go.kr','/api/rest/buspos/getBusPosByRtid') and not (host=='swopenapi.seoul.go.kr' and path.startswith('/api/subway/')):raise ValueError()
 conn=HTTPConnection(host,timeout=7)
 try:
  conn.request('GET',path)
  resp=conn.getresponse()
  if resp.status in (401,403):raise PermissionError()
  if resp.status==429:raise OverflowError()
  if resp.status!=200:raise ValueError()
  return resp.read(1000000)
 finally:conn.close()
def recent(value):
 try:ts=datetime.strptime(re.sub('[^0-9]','',value)[:14],'%Y%m%d%H%M%S').replace(tzinfo=KST)
 except (TypeError,ValueError):return None
 return ts if -60<=(datetime.now(KST)-ts).total_seconds()<=300 else None
def rail(key):
 path='/api/subway/'+quote(key,safe='')+'/json/realtimeStationArrival/0/10/'+quote('종로5가')
 rows=json.loads(get('swopenapi.seoul.go.kr',path))['realtimeArrivalList']
 return arrivals(rows)

def arrivals(rows):
 out=[]
 for direction,toward,prior in [('상행','동대문','종로3가'),('하행','종로3가','동대문')]:
  items=[]
  for r in rows:
   if str(r.get('subwayId'))!='1001' or r.get('statnNm')!='종로5가' or r.get('updnLine')!=direction:continue
   ts=recent(r.get('recptnDt'))
   if ts is None:continue
   dest=str(r.get('trainLineNm') or '').split(' - ')[0][:16]
   code=str(r.get('arvlCd',''))
   msg=str(r.get('arvlMsg2') or '')[:40]
   try:sec=int(r.get('barvlDt') or 0)
   except (ValueError,TypeError):sec=0
   eta=int(ts.timestamp())+sec if 0<sec<=7200 and code not in ('1','2') else None
   status={'0':'종로5가 진입','1':'종로5가 도착','2':'종로5가 출발','3':prior+' 출발','4':prior+' 진입','5':prior+' 도착'}.get(code)
   if not status and not re.search(r'분\s*후|초\s*후',msg):status=msg.replace('전역 출발',prior+' 출발') if msg.strip()=='전역 출발' else msg
   number=str(r.get('btrainNo') or '').strip()
   train=number if re.fullmatch(r'[0-9]{1,12}',number) and int(number)>0 else ''
   items.append(dict(dest=dest,train=train,code=code,status=status or '',source=int(ts.timestamp()),eta=eta))
  out.append(dict(toward=toward,items=items))
 return out

def rail_result(data):
 messages=[r['status'] for side in data for r in side['items'] if r['status']]
 return dict(arrivals=data,rail=' / '.join(messages) or '도착 시간 확인 중')

def only_rail(max_age=15):
 try:
  key=vault.load().get('rail')
  if not key:return dict(rail='지하철 키 필요')
  d=rail_result(rail(key,max_age=max_age))
  if any(v in json.dumps(d,ensure_ascii=False) for v in (key,unquote(key),quote(key,safe=''))):return dict(rail='응답 차단')
  return d
 except Exception:return dict(rail='도착 정보 조회 실패')

def route(key,rid):
 path='/api/rest/buspos/getBusPosByRtid?'+urlencode(dict(serviceKey=unquote(key),busRouteId=rid))
 raw=get('ws.bus.go.kr',path)
 if b'<!' in raw:raise ValueError()
 doc=ET.fromstring(raw)
 if doc.findtext('.//headerCd')!='0':raise ValueError()
 out=[]
 for row in doc.findall('.//itemList'):
  ts=recent(row.findtext('dataTm'))
  if not ts:continue
  try:
   x=(float(row.findtext('gpsX'))-127.0011763)*88343
   y=(float(row.findtext('gpsY'))-37.5709298)*110989
  except (TypeError,ValueError):continue
  if math.hypot(x,y)<=1000:out.append((row.findtext('vehId') or (rid,x,y),ts,x,y,{'3':'여유','4':'보통','5':'혼잡','6':'매우 혼잡'}.get(row.findtext('congetion'),'정보 없음')))
 return out
from urllib.parse import parse_qs
from threading import Lock,BoundedSemaphore
from functools import wraps
def cached(func,ttl=85):
 cache={};locks={}
 lock=Lock()
 @wraps(func)
 def read(key,*args,max_age=ttl):
  with lock:guard=locks.setdefault(args,Lock())
  with guard:
   now=time.monotonic()
   if args in cache and now-cache[args][0]<max_age:
    return cache[args][1]
   result=func(key,*args)
   cache[args]=(now,result)
   return result
 return read
route=cached(route)
rail=cached(rail,15)
# The browser needs a stable token only for this server session.
session_secret=secrets.token_bytes(32)
def vehicle_token(uid):
 if not isinstance(uid,str):return ''
 return hmac.digest(session_secret,uid.encode(),'sha256').hex()[:24]

def query(numbers=('262',),bus_age=85,rail_age=15):
 ids=[rid for rid,n in ROUTES.items() if n in numbers]
 try:s=vault.load()
 except Exception:return dict(rail='금고 열기 실패',bus='금고 열기 실패',vehicles=[])
 k,b=s.get('rail'),s.get('precision')
 d=dict(rail='지하철 키 필요',bus='공공데이터포털 키 필요',vehicles=[])
 with ThreadPoolExecutor(6) as pool:
  occupancy=pool.submit(crowd.load)
  train=pool.submit(rail,k,max_age=rail_age) if k else None
  jobs=[pool.submit(route,b,i,max_age=bus_age) for i in ids] if b else []
  if train:
   try:d.update(rail_result(train.result()))
   except Exception:d['rail']='도착 정보 조회 실패'
  if not ids:d['bus']='버스 조회 꺼짐'
  if jobs:
   unique={};ok=0;d["checked"]=[]
   for rid,job in zip(ids,jobs):
    try:rows=job.result()
    except Exception:continue
    ok+=1;d["checked"].append(ROUTES[rid])
    for uid,ts,x,y,load in rows:
     if uid not in unique or ts>unique[uid][0]:unique[uid]=(ts,x,y,load,ROUTES[rid])
   d['vehicles']=[[round(x),round(y),ts.strftime('%H:%M:%S'),load,number,vehicle_token(uid),int(ts.timestamp())] for uid,(ts,x,y,load,number) in unique.items()]
   d['bus']=f'{ok}/{len(ids)}개 노선 · 반경 내 {len(unique)}대' if ok else '버스 조회 실패'
   if unique:d['bus']+='\n최근 제공 '+max(v[2] for v in d['vehicles'])
  d['crowd']=occupancy.result()
 for key in (k,b):
  if key and any(v in json.dumps(d,ensure_ascii=False) for v in (key,unquote(key),quote(key,safe=''))):
   return dict(rail='응답 차단',bus='응답 차단',vehicles=[])
 return d
# Per-route locks coalesce overlapping subscriptions, even with different route lists.
streams=BoundedSemaphore(12)
snapshot_lock=Lock()
def snapshot(numbers,period):
 with snapshot_lock:return query(numbers,period-1,59)

class Viewer(BaseHTTPRequestHandler):
 def stream(self,numbers,period):
  if not streams.acquire(False):return self.send_error(503)
  try:
   self.send_response(200)
   self.send_header('Content-Type','text/event-stream; charset=utf-8')
   self.send_header('Cache-Control','no-store')
   self.send_header('Connection','close')
   self.end_headers()
   self.connection.settimeout(10)
   bus_due=rail_due=0
   while True:
    now=time.monotonic()
    if now>=bus_due:
     bus_due=now+period
     rail_due=now+60
     data=snapshot(numbers,period)
     kind='fleet'
    elif now>=rail_due:
     rail_due=now+60
     data=only_rail(59)
     kind='rail'
    else:
     self.wfile.write(b': heartbeat\n\n')
     self.wfile.flush()
     time.sleep(min(10,bus_due-now,rail_due-now))
     continue
    self.wfile.write(('event: '+kind+'\ndata: '+json.dumps(data)+'\n\n').encode())
    self.wfile.flush()
  except (ConnectionError,TimeoutError):pass
  finally:streams.release()

 def log_message(self,*args):pass
 def do_GET(self):
  if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.send_error(403)
  if self.path=='/rail':
   if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):return self.send_error(403)
   body=json.dumps(only_rail()).encode();kind='application/json'
  elif self.path.split('?')[0] in ('/live','/events'):
   if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):return self.send_error(403)
   nums=parse_qs(self.path.partition('?')[2],keep_blank_values=True).get('routes',['262'])[0]
   numbers=set(nums.split(',')) if nums else set()
   if not numbers.issubset(ROUTES.values()):return self.send_error(400)
   period=parse_qs(self.path.partition('?')[2]).get('period',['180'])[0]
   if period not in ('90','180','300'):return self.send_error(400)
   if self.path.split('?')[0]=='/events':return self.stream(numbers,int(period))
   body=json.dumps(snapshot(numbers,int(period))).encode();kind='application/json'
  elif self.path=='/':
   body=Path(__file__).with_name('Jongno.html').read_bytes();kind='text/html'
  else:return self.send_error(404)
  self.send_response(200);self.send_header('Content-Type',kind+'; charset=utf-8')
  self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
if __name__=='__main__':
 print('http://127.0.0.1:8791/')
 server=ThreadingHTTPServer(('127.0.0.1',8791),Viewer)
 if '--open' in __import__('sys').argv:
  import webbrowser
  webbrowser.open('http://127.0.0.1:8791/')
 server.serve_forever()



