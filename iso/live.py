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
 if (host!='ws.bus.go.kr' or path.split('?')[0] not in ('/api/rest/buspos/getBusPosByRtid','/api/rest/buspos/getBusPosByVehId','/api/rest/buspos/getLowBusPosByRtid')) and not (host=='swopenapi.seoul.go.kr' and path.startswith('/api/subway/')):raise ValueError()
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
def station_arrivals(key):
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

def position_rows(key,line=1):
 path='/api/subway/'+quote(key,safe='')+'/json/realtimePosition/0/1000/'+quote(f'{line}호선')
 return json.loads(get('swopenapi.seoul.go.kr',path))['realtimePositionList']

def train_id(value):
 v=str(value or '').strip()
 return str(int(v)) if re.fullmatch(r'[0-9]{1,12}',v) and int(v)>0 else ''

def merge_positions(data,rows):
 # Deduplicate over the full line first. A newer downstream report retires
 # a train that an older station report still puts at the platform.
 latest={}
 for row in rows:
  if not isinstance(row,dict) or str(row.get('subwayId'))!='1001':continue
  num=train_id(row.get('trainNo'))
  direction=str(row.get('updnLine'))
  state=str(row.get('trainSttus'))
  station=str(row.get('statnNm') or '').strip()
  ts=recent(row.get('recptnDt'))
  if not num or not ts or not station or direction not in ('0','1') or state not in ('0','1','2','3'):continue
  idx=int(direction)
  prior,following=('종로3가','동대문') if idx==0 else ('동대문','종로3가')
  key=(idx,num)
  rank=(int(ts.timestamp()),{prior:1,'종로5가':2,following:3}.get(station,0),{'3':-1,'0':0,'1':1,'2':2}[state])
  if key in latest and latest[key][0]>=rank:continue
  code=None
  if station=='종로5가':code=state
  elif station==prior:code={'0':'4','1':'5','2':'3'}.get(state)
  elif station==following and state=='3':code='2'
  latest[key]=(rank,code,row,prior)
 for (idx,num),((stamp,_,_),code,row,prior) in latest.items():
  items=data[idx]['items']
  matches=[r for r in items if train_id(r['train'])==num]
  old=max(matches,key=lambda r:r['source'],default=None)
  if old and old['source']>stamp and (old['code'] in ('0','1','2','3','4','5') or code is None):continue
  order={'4':0,'5':1,'3':2,'0':3,'1':4,'2':5}
  if old and old['source']==stamp and code and order.get(old['code'],-1)>order[code]:continue
  if code is None:
   # Keep future ETA rows for trains still outside the three-station area.
   items[:]=[r for r in items if r not in matches or r['code']=='99']
   continue
  estimate=next((r for r in sorted(matches,key=lambda r:-r['source']) if r['eta'] and r['eta']>stamp),None)
  eta=estimate['eta'] if estimate else None
  dest=str(row.get('statnTnm') or '').strip()[:16]
  dest=old['dest'] if old and old['dest'] else (dest+'행' if dest and not dest.endswith('행') else dest)
  status={'0':'종로5가 진입','1':'종로5가 도착','2':'종로5가 출발','3':prior+' 출발','4':prior+' 진입','5':prior+' 도착'}[code]
  items[:]=[r for r in items if r not in matches]
  items.append(dict(train=str(row['trainNo']).strip().zfill(4),dest=dest,code=code,status=status,source=stamp,
                    eta=eta if code not in ('1','2') else None,etaSource=estimate['source'] if estimate else None,position=True))
 return data

def consolidate(items):
 # One train may have an ETA and a separate status in the arrival feed.
 merged={}
 for item in sorted(items,key=lambda r:r['source'],reverse=True):
  number=train_id(item['train'])
  if not number:
   yield item
   continue
  merged.setdefault(number,[]).append(item)
 for number,group in merged.items():
  current=next((r for r in group if r['code'] in ('0','1','2','3','4','5')),group[0])
  result=dict(current,train=number.zfill(4))
  if current['code'] not in ('1','2'):
   estimate=next((r for r in group if r['eta']),None)
   if estimate:
    result.update(eta=estimate['eta'],etaSource=estimate.get('etaSource') or estimate['source'])
  if current['code']=='99' and not result['status']:
   result['status']=next((r['status'] for r in group if r['status']),'')
  yield result

# Only forward reports for platforms present in the diorama.
def network_positions(line,rows):
 stations={'종로5가'} if line==1 else set()
 stations.update(name for name,lines in NEARBY.values() if line in lines)
 latest={}
 for r in rows:
  if not isinstance(r,dict) or str(r.get('subwayId'))!=str(1000+line):continue
  num=train_id(r.get('trainNo'))
  ts=recent(r.get('recptnDt'))
  direction=str(r.get('updnLine'))
  state=str(r.get('trainSttus'))
  if not num or not ts or direction not in ('0','1') or state not in ('0','1','2','3'):continue
  source=int(ts.timestamp())
  if num in latest and source<latest[num]['source']:continue
  latest[num]=dict(line=line,train=num,station=str(r.get('statnNm') or '').split('(')[0].strip(),
                   direction=int(direction),state=int(state),source=source,dest=str(r.get('statnTnm') or '')[:16])
 now=time.time()
 return [r for r in latest.values() if r['station'] in stations and now-r['source']<=120]

def rail(key):
 network={}
 with ThreadPoolExecutor(6) as pool:
  arrivals_job=pool.submit(station_arrivals,key)
  jobs={i:pool.submit(position_rows,key,i) for i in range(1,6)}
  try:data=arrivals_job.result();has_arrivals=True
  except Exception:data=arrivals([]);has_arrivals=False
  for line,job in jobs.items():
   try:
    rows=job.result()
    if not isinstance(rows,list):continue
    network[str(line)]=network_positions(line,rows)
    if line==1:data=merge_positions([dict(side,items=list(side['items'])) for side in data],rows)
   except Exception:continue
  if not network and not has_arrivals:raise ValueError('rail feeds unavailable')
  for side in data:
   side['items']=list(consolidate(side['items']))
   side.update(hasPositions='1' in network,hasArrivals=has_arrivals)
  return data,network

def rail_result(result):
 data,network=result
 messages=[r['status'] for side in data for r in side['items'] if r['status']]
 return dict(arrivals=data,network=network,rail=' / '.join(messages) or '도착 시간 확인 중')

def only_rail(max_age=15):
 try:
  key=vault.load().get('rail')
  if not key:return dict(rail='지하철 키 필요')
  d=rail_result(rail(key,max_age=max_age))
  if any(v in json.dumps(d,ensure_ascii=False) for v in (key,unquote(key),quote(key,safe=''))):return dict(rail='응답 차단')
  return d
 except Exception:return dict(rail='열차 위치·도착 조회 실패')

def bus_rows(key,rid,method,uid=None):
 params=dict(serviceKey=unquote(key))
 if uid is None:params['busRouteId']=rid
 else:params['vehId']=uid
 raw=get('ws.bus.go.kr','/api/rest/buspos/'+method+'?'+urlencode(params))
 if b'<!' in raw:raise ValueError()
 doc=ET.fromstring(raw)
 code=doc.findtext('.//headerCd')
 if code in ('20','21','22','30','31'):raise PermissionError()
 if code!='0':raise ValueError()
 out=[]
 for row in doc.findall('.//itemList'):
  ts=recent(row.findtext('dataTm'))
  if not ts:continue
  try:
   x=(float(row.findtext('gpsX') or row.findtext('tmX'))-127.0011763)*88343
   y=(float(row.findtext('gpsY') or row.findtext('tmY'))-37.5709298)*110989
  except (TypeError,ValueError):continue
  vehicle=row.findtext('vehId') or (rid,x,y)
  if uid is not None and (uid!=vehicle or math.hypot(x,y)>5000):continue
  if math.hypot(x,y)<=1000 or uid is not None:
   out.append((vehicle,ts,x,y,{'3':'여유','4':'보통','5':'혼잡','6':'매우 혼잡'}.get(row.findtext('congetion'),'정보 없음')))
 return out

# The per-route cache lock also guards these bounded fallback records.
auxiliary={}
def route(key,rid):
 now=time.monotonic()
 state=auxiliary.setdefault(rid,dict(next=0,rows=[],mode=''))
 try:rows=bus_rows(key,rid,'getBusPosByRtid')
 except (PermissionError,OverflowError):raise
 except Exception:
  if now>=state['next'] or state['mode']!='low':
   state.update(next=now+60,mode='low',rows=[])
   state['rows']=bus_rows(key,rid,'getLowBusPosByRtid')
  if not state['rows']:raise
  return [(*row,'저상버스') for row in state['rows'] if (datetime.now(KST)-row[1]).total_seconds()<=300]
 by_id={r[0]:r for r in rows}
 if state['mode']=='vehicle':
  for r in state['rows']:
   if r[0] in by_id and r[1]>by_id[r[0]][1]:by_id[r[0]]=(*r,'차량별')
 stale=[r for r in by_id.values() if isinstance(r[0],str) and (datetime.now(KST)-r[1]).total_seconds()>45]
 if stale and now>=state['next']:
  uid=min(stale,key=lambda r:r[1])[0]
  state.update(next=now+60,mode='vehicle')
  try:
   extra=bus_rows(key,rid,'getBusPosByVehId',uid)
   if extra:
    newest=max(extra,key=lambda r:r[1])
    if newest[1]>by_id[uid][1]:
     by_id[uid]=(*newest,'차량별')
     state['rows']=[r[:5] for r in by_id.values() if len(r)>5]
  except Exception:pass
 return [r for r in by_id.values() if math.hypot(r[2],r[3])<=1000]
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
   except Exception:d['rail']='열차 위치·도착 조회 실패'
  if not ids:d['bus']='버스 조회 꺼짐'
  if jobs:
   unique={};ok=0;checks=set();d["checked"]=[]
   for rid,job in zip(ids,jobs):
    try:rows=job.result()
    except Exception:continue
    ok+=1;d["checked"].append(ROUTES[rid])
    for uid,ts,x,y,load,*source in rows:
     checks.update(source)
     if uid not in unique or ts>unique[uid][0]:unique[uid]=(ts,x,y,load,ROUTES[rid])
   d['vehicles']=[[round(x),round(y),ts.strftime('%H:%M:%S'),load,number,vehicle_token(uid),int(ts.timestamp())] for uid,(ts,x,y,load,number) in unique.items()]
   d['bus']=f'{ok}/{len(ids)}개 노선 · 반경 내 {len(unique)}대' if ok else '버스 조회 실패'
   if checks:d['bus']+=' · 보조 '+', '.join(sorted(checks))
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
 with snapshot_lock:return query(numbers,period-1,19)

# One request per selected interchange, shared by all lines at the station.
NEARBY = {
 '1': ('동대문', (1, 4)),
 '2': ('을지로4가', (2, 5)),
 '3': ('동대문역사문화공원', (2, 4, 5)),
 '4': ('종로3가', (1, 3, 5)),
 '5': ('을지로3가', (2, 3)),
}

def nearby_text(rows, station):
 name, lines = NEARBY[station]
 groups = {}
 for row in rows:
  if not isinstance(row, dict) or str(row.get('statnNm','')).split('(')[0].strip()!=name:
   continue
  sid = str(row.get('subwayId'))
  if sid not in {str(1000+n) for n in lines}:continue
  stamp = recent(row.get('recptnDt'))
  if not stamp or (datetime.now(KST)-stamp).total_seconds()>120:continue
  direction=str(row.get('updnLine') or '')
  if direction not in ('내선','외선','상행','하행'):continue
  label=str(row.get('trainLineNm') or '').split(' - ')[0].strip()[:16]
  message=str(row.get('arvlMsg2') or '').strip()[:32]
  if not message:continue
  key=(int(sid)-1000,direction)
  if key not in groups:groups[key]=(stamp,label,message)
 if not groups:return '최근 2분 도착 정보 없음'
 result=[name+' · 서울시 제공 시각']
 for (line,direction),(stamp,label,message) in sorted(groups.items()):
  result.append(f'{line}호선 {direction} {label} · {message} ({stamp:%H:%M:%S})')
 return '\n'.join(result)

def nearby_fetch(key,station):
 name,_=NEARBY[station]
 path='/api/subway/'+quote(key,safe='')+'/json/realtimeStationArrival/0/30/'+quote(name)
 rows=json.loads(get('swopenapi.seoul.go.kr',path))['realtimeArrivalList']
 return nearby_text(rows,station)

nearby_cached=cached(nearby_fetch,20)
def nearby_station(station):
 try:
  key=vault.load().get('rail')
  if not key:return dict(text='지하철 키 필요')
  text=nearby_cached(key,station)
  if any(token and token in text for token in (key,unquote(key),quote(key,safe=''))):
   return dict(text='응답 차단')
  return dict(text=text)
 except Exception:
  return dict(text='도착 조회 실패')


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
   import select
   while True:
    if select.select([self.connection],[],[],0)[0]:break
    now=time.monotonic()
    if now>=bus_due:
     bus_due=now+period
     rail_due=now+20
     data=snapshot(numbers,period)
     kind='fleet'
    elif now>=rail_due:
     rail_due=now+20
     data=only_rail(19)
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
  if self.path.split('?')[0]=='/nearby':
   if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):return self.send_error(403)
   station=parse_qs(self.path.partition('?')[2]).get('station',[''])[0]
   if station not in NEARBY:return self.send_error(400)
   body=json.dumps(nearby_station(station)).encode();kind='application/json'
  elif self.path=='/rail':
   if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):return self.send_error(403)
   body=json.dumps(only_rail()).encode();kind='application/json'
  elif self.path.split('?')[0] in ('/live','/events'):
   if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):return self.send_error(403)
   nums=parse_qs(self.path.partition('?')[2],keep_blank_values=True).get('routes',['262'])[0]
   numbers=set(nums.split(',')) if nums else set()
   if not numbers.issubset(ROUTES.values()):return self.send_error(400)
   period=parse_qs(self.path.partition('?')[2]).get('period',['10'])[0]
   if period not in ('10','30','90','180','300'):return self.send_error(400)
   if self.path.split('?')[0]=='/events':return self.stream(numbers,int(period))
   body=json.dumps(snapshot(numbers,int(period))).encode();kind='application/json'
  elif self.path in ('/model.js','/app.js'):
   body=Path(__file__).with_name(self.path[1:]).read_bytes();kind='text/javascript'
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



