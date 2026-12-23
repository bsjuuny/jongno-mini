import live,json
from unittest.mock import patch
now=live.datetime.now(live.KST)
stamp=now.strftime('%Y%m%d%H%M%S')
def sample(host,path):
 if host=='swopenapi.seoul.go.kr':
  if 'realtimePosition/' in path:return b'{"realtimePositionList":[]}'
  return json.dumps(dict(realtimeArrivalList=[dict(subwayId='1001',statnNm='종로5가',updnLine='상행',recptnDt=stamp,trainLineNm='종로행',arvlMsg2='접근')])).encode()
 assert host=='ws.bus.go.kr'
 return ('<r><headerCd>0</headerCd>'+''.join(f'<itemList><gpsX>{x}</gpsX><gpsY>37.5709</gpsY><vehId>private-id{path.split("busRouteId=")[-1]}</vehId><congetion>3</congetion><dataTm>{t}</dataTm></itemList>' for x,t in [(127.001,stamp),(126,stamp),(127.001,'20200101000000')])+'</r>').encode()
with patch.object(live.vault,'load',return_value=dict(rail='dummyrail',precision='dummybus')),patch.object(live.crowd,'load',return_value={}),patch.object(live,'get',sample):
 with patch.object(live,'get',side_effect=sample) as calls:
  assert live.query([])['vehicles']==[] and calls.call_count==6
  assert live.query()['vehicles'][0][4]=='262' and calls.call_count==7
  assert len(live.query(['262','262'])['vehicles'])==1 and calls.call_count==7
 d=live.query(['101','103','104','105'])
 assert len(d['vehicles'])==4 and d['vehicles'][0][3]=='여유'
 assert {v[4] for v in d['vehicles']}=={'101','103','104','105'}
 assert '접근' in d['rail'] and 'private-id' not in str(d) and 'dummy' not in str(d)
with patch.object(live,'HTTPConnection') as conn:
 try:live.get('unknown.example','/')
 except ValueError:pass
 else:raise AssertionError()
 conn.assert_not_called()
print('PASS')

rows=[dict(subwayId='1001',statnNm='종로5가',updnLine=direction,recptnDt=stamp,trainLineNm='소요산행',arvlCd=code,barvlDt=seconds,arvlMsg2=msg) for direction,code,seconds,msg in [('상행','3','0','전역 출발'),('하행','5','60','전역 도착'),('상행','99','0','[2]번째 전역 (종각)'),('상행','1','120','도착')]]
a,b=live.arrivals(rows)
assert a['items'][0]['status']=='종로3가 출발' and a['items'][0]['eta'] is None
assert b['items'][0]['status']=='동대문 도착' and b['items'][0]['eta']==int(now.timestamp())+60
assert all(i['eta'] is None for i in a['items'])
print('rail codes PASS')

# Distinguish trains sharing a destination without trusting arbitrary identifiers.
sample_trains=[dict(rows[0],btrainNo=n) for n in ('0012','0034',None,'0','invalid')]
assert [r['train'] for r in live.arrivals(sample_trains)[0]['items']]==['0012','0034','','','']
print('train identifiers PASS')

def position(station,state,train='0092',direction='0',age=0):
 dt=now-live.timedelta(seconds=age)
 return dict(subwayId='1001',trainNo=train,updnLine=direction,trainSttus=state,statnNm=station,statnTnm='의정부',recptnDt=dt.strftime('%Y-%m-%d %H:%M:%S'))

base=live.arrivals([dict(rows[0],btrainNo='92',barvlDt='70',arvlCd='99')])
up,down=live.merge_positions(base,[position('종로3가','2'),position('종로3가','1',age=20),position('동대문','1',direction='1'),position('종로5가','1',age=400)])
assert len(up['items'])==len(down['items'])==1
assert up['items'][0]['code']=='3' and up['items'][0]['eta']==int(now.timestamp())+70
earlier=(now-live.timedelta(seconds=17)).strftime('%Y%m%d%H%M%S')
eta_rows=live.arrivals([dict(rows[0],btrainNo='92',barvlDt='90',arvlCd='99',recptnDt=earlier)])
merged=live.merge_positions(eta_rows,[position('종로3가','2')])
record=list(live.consolidate(merged[0]['items']))[0]
assert record['source']-record['etaSource']==17
assert down['items'][0]['code']=='5' and down['items'][0]['position']
for state in ('0','1','2'):
 a=live.merge_positions(live.arrivals([]),[position('종로5가',state),position('종로3가','2',age=1)])
 assert a[0]['items'][0]['code']==state
passed=live.merge_positions(live.arrivals([]),[position('동대문','0'),position('종로5가','1',age=9)])
assert not passed[0]['items']
newer=live.arrivals([dict(rows[0],btrainNo='0092',arvlCd='2')])
assert live.merge_positions(newer,[position('종로5가','0',age=20)])[0]['items'][0]['code']=='2'
with patch.object(live,'station_arrivals',side_effect=TimeoutError),patch.object(live,'position_rows',return_value=[position('종로5가','0')]):
 side=live.rail.__wrapped__('dummy')[0][0]
 assert not side['hasArrivals'] and side['hasPositions'] and side['items'][0]['code']=='0'
with patch.object(live,'station_arrivals',return_value=live.arrivals(rows)),patch.object(live,'position_rows',side_effect=TimeoutError):
 side=live.rail.__wrapped__('dummy')[0][0]
 assert side['hasArrivals'] and not side['hasPositions'] and side['items']
combined=list(live.consolidate(live.arrivals([dict(rows[0],btrainNo='92',arvlCd='99',barvlDt='89'),dict(rows[0],btrainNo='0092')])[0]['items']))
assert len(combined)==1 and combined[0]['code']=='3' and combined[0]['eta']==int(now.timestamp())+89
print('positions, deduplication, ETA, direction and fallback PASS')

# A delayed route report can be superseded by a newer vehicle-specific report.
rid='100100044'
def bus_report(tm,x,primary=False):
 a,b=('gpsX','gpsY') if primary else ('tmX','tmY')
 return f'<r><headerCd>0</headerCd><itemList><{a}>{x}</{a}><{b}>37.57093</{b}><dataTm>{tm}</dataTm><vehId>27201</vehId></itemList></r>'.encode()
past=(now-live.timedelta(seconds=58)).strftime('%Y%m%d%H%M%S')
with patch.dict(live.auxiliary,{},clear=True),patch.object(live,'get',side_effect=[bus_report(past,127.001,True),bus_report(stamp,127.002),bus_report(past,127.001,True)]) as calls:
 a=live.route.__wrapped__('dummy',rid)
 assert a[0][-1]=='차량별' and a[0][2]>60 and 'getBusPosByVehId' in calls.call_args.args[1]
 assert live.route.__wrapped__('dummy',rid)==a and calls.call_count==3
with patch.dict(live.auxiliary,{},clear=True),patch.object(live,'get',side_effect=[TimeoutError(),bus_report(stamp,127.002)]) as calls:
 assert live.route.__wrapped__('dummy',rid)[0][-1]=='저상버스'
 assert 'getLowBusPosByRtid' in calls.call_args.args[1]
print('vehicle cross-check, backup coordinates, cache PASS')

# Two readers of overlapping routes must share the same upstream requests.
from threading import Thread
from urllib.request import urlopen
from urllib.error import HTTPError
import time
server=live.ThreadingHTTPServer(('127.0.0.1',0),live.Viewer)
Thread(target=server.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(server.server_port)
def subscribe(_):
 with urlopen(base+'/events?routes=262&period=10',timeout=5) as response:
  assert response.headers.get_content_type()=='text/event-stream'
  assert response.readline().strip()==b'event: fleet'
  return json.loads(response.readline()[6:])
try:
 from pathlib import Path
 for asset in ('app.js','model.js'):
  with urlopen(base+'/'+asset,timeout=5) as response:
   assert response.headers.get_content_type()=='text/javascript'
   assert response.read()==Path(__file__).with_name(asset).read_bytes()
 for private in ('model.json','../live.py'):
  try:urlopen(base+'/'+private,timeout=5)
  except HTTPError as err:assert err.code==404
  else:raise AssertionError('unexpected public file')
 with patch.object(live.vault,'load',return_value=dict(rail='test',precision='test')),patch.object(live.crowd,'load',return_value={}),patch.object(live,'route',live.cached(live.route.__wrapped__)),patch.object(live,'rail',live.cached(live.rail.__wrapped__)),patch.object(live,'get',side_effect=sample) as calls:
  with live.ThreadPoolExecutor(2) as pool:a,b=pool.map(subscribe,range(2))
  assert a==b and len(a['vehicles'][0][5])==24 and 'private-id' not in str(a)
  assert calls.call_count==7,calls.call_count
  with urlopen(base+'/live?routes=262') as response:assert json.load(response)==a
  assert calls.call_count==7
  for params in ['routes=INVALID','period=2']:
   try:urlopen(base+'/events?'+params)
   except HTTPError as err:assert err.code==400
   else:raise AssertionError('invalid subscription')
finally:
 server.shutdown();server.server_close()
print('shared SSE, vehicle privacy, fallback, validation PASS')

# Interchange feed must not combine different lines or stale stations.
def test_nearby_metro():
 from datetime import timedelta
 current=live.datetime.now(live.KST)
 def record(line,station,dt=current):
  return dict(subwayId=str(1000+line),statnNm=station,updnLine='상행',
              recptnDt=dt.strftime('%Y%m%d%H%M%S'),trainLineNm='방화행 - 종로3가방면',arvlMsg2='전역 도착')
 for idx,(name,lines) in live.NEARBY.items():
  rows=[record(n,name) for n in lines]+[record(7,name),record(1,'다른역')]
  text=live.nearby_text(rows,idx)
  assert all(f'{num}호선' in text for num in lines) and text.count('전역 도착')==len(lines)
  assert '전역 도착' not in live.nearby_text([record(lines[0],name,current-timedelta(seconds=180))],idx)
 with patch.object(live.vault,'load',return_value={}):
  assert live.nearby_station('1')['text']=='지하철 키 필요'
 with patch.object(live.vault,'load',return_value={'rail':'test-placeholder'}),patch.object(live,'get',return_value=json.dumps({'realtimeArrivalList':[record(2,'을지로4가')]}).encode()) as mocked:
  assert '2호선' in live.nearby_station('2')['text']
  assert '2호선' in live.nearby_station('2')['text']
  assert mocked.call_count==1
 print('Interchange names, lines, timestamps, cache and missing key PASS')
test_nearby_metro()

def test_network():
 def report(i,name,age=0):
  return dict(subwayId=1000+i,statnNm=name,trainNo='0011',trainSttus='2',updnLine='1',
              recptnDt=(now-live.timedelta(seconds=age)).strftime('%Y%m%d%H%M%S'))
 for name,lines in live.NEARBY.values():
  for i in lines:
   row=report(i,name,5)
   assert live.network_positions(i,[row,row])[0]['train']=='11'
   assert not live.network_positions(i,[report(i,name,130),report(7,name)])
   assert not live.network_positions(i,[report(i,'구간 밖'),row])
 def partial(key,line):
  if line!=4:raise TimeoutError
  return [report(line,'동대문')]
 with patch.object(live,'station_arrivals',side_effect=TimeoutError),patch.object(live,'position_rows',side_effect=partial):
  d=live.rail_result(live.rail.__wrapped__('dummy'))
  assert list(d['network'])==['4'] and d['network']['4'][0]['station']=='동대문'
 print('Network coverage, stale data, downstream retirement and partial outage PASS')
test_network()
