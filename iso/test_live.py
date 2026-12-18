import live,json
from unittest.mock import patch
now=live.datetime.now(live.KST)
stamp=now.strftime('%Y%m%d%H%M%S')
def sample(host,path):
 if host=='swopenapi.seoul.go.kr':
  return json.dumps(dict(realtimeArrivalList=[dict(subwayId='1001',statnNm='종로5가',updnLine='상행',recptnDt=stamp,trainLineNm='종로행',arvlMsg2='접근')])).encode()
 assert host=='ws.bus.go.kr'
 return ('<r><headerCd>0</headerCd>'+''.join(f'<itemList><gpsX>{x}</gpsX><gpsY>37.5709</gpsY><vehId>private-id{path.split("busRouteId=")[-1]}</vehId><congetion>3</congetion><dataTm>{t}</dataTm></itemList>' for x,t in [(127.001,stamp),(126,stamp),(127.001,'20200101000000')])+'</r>').encode()
with patch.object(live.vault,'load',return_value=dict(rail='dummyrail',precision='dummybus')),patch.object(live.crowd,'load',return_value={}),patch.object(live,'get',sample):
 with patch.object(live,'get',side_effect=sample) as calls:
  assert live.query([])['vehicles']==[] and calls.call_count==1
  assert live.query()['vehicles'][0][4]=='262' and calls.call_count==2
  assert len(live.query(['262','262'])['vehicles'])==1 and calls.call_count==2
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
