# 종로5가역 디오라마

[실행 안내](iso/README.md) · [전체 지도](iso/preview.png) · [버스 정류장](iso/street.png)

Windows에서 `iso` 폴더의 **디오라마 실행.cmd**를 열면 됩니다. 열려 있는 서버를 종료하려면 해당 콘솔에서 Ctrl+C를 누르세요.

| 위치 | 용도 |
| --- | --- |
| `iso/Jongno.html` | 저장된 교통 정보로 지도 열기 |
| `iso/Jongno-Market.blend` | 현재 Blender 모형 |
| `iso/인증키 금고.cmd` | Windows 사용자별 키 등록 |

인증키는 프로젝트 밖의 Windows 사용자 금고에 보관됩니다. 실시간 조회 시 교통 API 인증키가 HTTP 평문으로 전송될 수 있습니다. 신뢰하는 네트워크에서 이용하세요.

## 로컬 보관 파일

현재 배포 압축파일은 `Jongno-Isometric.zip`입니다. 이전 배포본은 `archive/packages`에 모았습니다. 이전 프로젝트와 지도 원본, 제작 도구는 `archive`에 있습니다. 기존 제작 스크립트는 초기 버전 기준이므로 최신 모형을 그대로 재생성하지 못할 수 있습니다.

Git에는 이 안내서와 현재 배포 구성, 제외 규칙만 기본 포함됩니다. ZIP과 보관 자료 및 로컬 제작 도구는 제외합니다. 업로드 전 `git status --short`로 목록을 다시 확인하세요.
