# 종로5가역 디오라마

[실행 안내](iso/README.md) · [전체 지도](iso/preview.png) · [버스 정류장](iso/street.png)

Windows에서 `iso` 폴더의 **디오라마 실행.cmd**를 열면 됩니다. 열려 있는 서버를 종료하려면 해당 콘솔에서 Ctrl+C를 누르세요.

| 위치 | 용도 |
| --- | --- |
| `iso/Jongno.html` | 저장된 교통 정보로 지도 열기 |
| `iso/Jongno-Market.blend` | 현재 Blender 모형 |
| `iso/인증키 금고.cmd` | Windows 사용자별 키 등록 |

인증키는 프로젝트 밖의 Windows 사용자 금고에 보관됩니다. 실시간 조회 시 교통 API 인증키가 HTTP 평문으로 전송될 수 있습니다. 신뢰하는 네트워크에서 이용하세요.

## 실시간 데이터와 API 설정

1. [서울시 지하철 실시간 도착정보](https://data.seoul.go.kr/dataList/OA-12764/A/1/datasetView.do)에서 지하철 전용 인증키를 신청합니다.
2. [서울특별시 버스위치정보조회 서비스](https://www.data.go.kr/data/15000332/openapi.do) 활용 신청 후 공공데이터포털의 인증키를 준비합니다. 현재 프로그램은 서울시 노선별 위치 조회 서비스를 사용합니다.
3. Windows에서 `iso/인증키 금고.cmd`를 열고 두 키를 각 입력란에 저장합니다. Python 3.10 이상과 Tk가 필요합니다. 키는 Windows DPAPI로 암호화되어 `%LOCALAPPDATA%\JongnoMini\settings.dpapi`에 보관됩니다.
4. `iso/디오라마 실행.cmd`를 실행해 [로컬 화면](http://127.0.0.1:8791/)을 엽니다. HTML을 직접 열면 교통과 혼잡도는 저장본을 사용하고 날씨는 온라인으로 조회합니다.

**주의** 두 교통 서비스에 요청할 때 현재 프로그램은 HTTP를 사용합니다. 키가 전송 경로에 평문으로 노출될 수 있으므로 신뢰하는 네트워크에서만 이용하세요. 아래 주소의 중괄호는 자리표시자입니다. 실제 키를 문서나 코드, 캡처 화면에 넣지 마세요.

| 자료와 출처 | 화면에서 사용하는 값 | 조회 주기 |
| --- | --- | --- |
| [서울 지하철](https://data.seoul.go.kr/dataList/OA-12764/A/1/datasetView.do) | 1호선 종로5가 양방향 진입·도착·출발, 전역 상태, 도착 예정 시간 | 화면 표시 중 약 1분, 서버 캐시 15초 |
| [서울 버스](https://www.data.go.kr/data/15000332/openapi.do) | 선택 노선의 차량 GPS, 제공 시각, 차내 혼잡도 | 기본 262번, 3분마다 노선별 요청, 서버 캐시 85초 |
| [서울시 실시간 도시데이터](https://data.seoul.go.kr/dataVisual/seoul/guide.do) | 5개 구역의 혼잡 단계와 인구 갱신 시각 | 버스 갱신 때 확인, 5분 캐시, 별도 키 없음 |
| [Open-Meteo](https://open-meteo.com/en/docs) | 기온과 기상 코드, 자동 조명 밝기 | 브라우저에서 10분마다, 키 없음 |

### 프로그램이 호출하는 URL

브라우저는 로컬 서버의 `/live?routes=262`에서 교통과 혼잡도를 함께 받고 `/rail`에서 지하철만 갱신합니다. [live.py](iso/live.py)가 노선 번호를 노선 ID로 바꿉니다. 예를 들어 262번의 ID는 `100100044`입니다.

```text
http://swopenapi.seoul.go.kr/api/subway/{지하철키}/json/realtimeStationArrival/0/10/종로5가
http://ws.bus.go.kr/api/rest/buspos/getBusPosByRtid?serviceKey={공공데이터포털키}&busRouteId={노선ID}
```

[crowd.py](iso/crowd.py)는 서울시 공개 안내 페이지에 접속한 뒤 해당 페이지의 두 요청을 사용합니다. 페이지 구조가 바뀌면 조회가 중단될 수 있습니다. 한글과 키는 요청 시 URL 인코딩합니다.

```text
https://data.seoul.go.kr/dataVisual/seoul/guide.do
https://data.seoul.go.kr/SeoulRtd/api/hotspot-category?page=1&category=전체보기&count=121&sort=false
https://data.seoul.go.kr/SeoulRtd/refresh
```

날씨는 [종로5가역 좌표의 현재 기상 조회](https://api.open-meteo.com/v1/forecast?latitude=37.57093&longitude=127.00118&current=temperature_2m,weather_code,is_day&timezone=Asia%2FSeoul)를 사용합니다.

## 전철 움직임 보기

**승강장 확대**로 1호선 양방향 선로를 봅니다. 실시간 화면의 열차 모형은 최근 2분 안에 수신한 상태를 기준으로 전역 접근, 진입, 정차, 출발을 표현합니다. 서울시 생성 시각을 기준으로 하며 열차의 위치와 속도는 시각적 연출입니다. 도착 예정 시각이 지나도 도착이나 출발을 임의로 확정하지 않습니다. 조회 사이에 지나간 상태는 빠질 수 있습니다.

**운행 시연**은 실제 열차 정보와 분리된 양방향 반복 애니메이션입니다. **시연 종료**로 돌아옵니다. HTML을 직접 열면 시연이 기본이며 로컬 서버로 열면 실제 응답을 우선합니다. 오른쪽 안내는 시연 중에도 원래 정보를 유지합니다.

## 거리와 버스 승객 보기

웹 화면에서 **먹거리 골목**, **광장시장 버스 정류장**, **출입구**, **버스 확대**를 선택해 보세요. **사람** 버튼으로 보행자와 승객을 함께 숨기거나 표시합니다. 전체 지도에서는 움직임을 멈추고 확대하면 재생합니다. 시스템의 동작 줄이기 설정을 따릅니다.

| 거리 혼잡도 | 구역별 보행자 | 주변 정류장 한 곳당 대기 인원 | 출입구 한 곳당 이동 인원 |
| --- | ---: | ---: | ---: |
| 여유 | 14 | 2 | 1 |
| 보통 | 35 | 3 | 2 |
| 약간 붐빔 | 58 | 5 | 3 |
| 붐빔 | 88 | 6 | 4 |

인원과 동선은 모형 연출입니다. 각 정류장은 265m 이내의 가장 가까운 구역 중심을 기준으로 하며, 종로5가역은 종로·청계 지표를 우선하고 없으면 광장시장 지표를 사용합니다. 혼잡도 수신 실패 또는 1시간 초과 시 거리 인원을 숨깁니다.

버스는 차량별 `congetion` 값에 따라 한쪽 창가에 여유 2명, 보통 4명, 혼잡 6명, 매우 혼잡 7명을 그립니다. 정보가 없으면 기본 3명을 그리고 차내 안내는 정보 없음으로 유지합니다. 승객 수는 실제 탑승 인원과 다릅니다. 이 동작은 웹 화면에 적용되며 Blender 파일은 기존 저장본입니다.

## 로컬 보관 파일

현재 배포 압축파일은 `Jongno-Isometric.zip`입니다. 이전 배포본은 `archive/packages`에 모았습니다. 이전 프로젝트와 지도 원본, 제작 도구는 `archive`에 있습니다. 기존 제작 스크립트는 초기 버전 기준이므로 최신 모형을 그대로 재생성하지 못할 수 있습니다.

Git에는 이 안내서와 현재 배포 구성, 제외 규칙만 기본 포함됩니다. ZIP과 보관 자료 및 로컬 제작 도구는 제외합니다. 업로드 전 `git status --short`로 목록을 다시 확인하세요.
