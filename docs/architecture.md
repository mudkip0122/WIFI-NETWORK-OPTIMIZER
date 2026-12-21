# 시스템 구조와 데이터 설계

## 구성도

```mermaid
flowchart TD
    UI[모니터링 화면과 위치 선택] --> Worker[수집 작업자]
    Worker --> Measurement[Wi-Fi, Ping, 요청 시 HTTPS 처리량]
    Measurement --> Quality[결과 정규화 및 품질 평가]
    Quality --> DB[(SQLite)]
    DB --> Queue[저장 상태를 포함한 결과 큐]
    Queue --> Live[대시보드와 실시간 그래프]
    DB --> History[저장 기록 조회]
    DB --> Spatial[AP·대역별 위치 평균]
    Spatial --> Heatmap[Heatmap과 음영지역]
    Spatial --> Rules[규칙 기반 진단과 AP·설정 개선 제안]
```

## 모듈 책임

| 경로 | 책임 |
|---|---|
| collectors | OS 명령·API 접근, 유한 타임아웃, 측정 결과 반환 |
| storage | 트랜잭션·스키마·조회, UI와 독립 |
| visualization/history.py | 별도 읽기 전용 연결과 작업자로 기록 목록·상세 조회 |
| analysis | 품질 점수, 공간 집계, 원인 후보 판별 |
| visualization | 상태·그래프·평면도·Heatmap 표시 |
| optimization | 진단 근거에 따른 개선 제안 |
| __main__.py | 환경 확인·Wi-Fi 조회·수동 측정·자동 수집 CLI 진입점 |

수집 작업자가 한 회차의 품질을 계산하고 SQLite 저장 결과를 큐에 넣습니다. 모니터링 화면은 큐를 읽습니다.
기록 조회는 읽기 전용 연결과 별도 작업자를 사용합니다. 공간 분석은 선택한 공간·AP·대역의 기록으로 지점 평균을 계산합니다.
속도 측정은 예약된 수집 주기에 순차 실행합니다. 예제 모드에서는 측정 함수에 가상 데이터를 연결하고 별도 임시 DB를 사용합니다.

## 데이터 모델 v1 (2026-09-29 확정)

상세 필드·관계·상태·저장 규칙은 [SQLite 저장 구조 v1](database-design.md)을 기준으로 한다.

- Space → Location: 공간과 고정 좌표. 위치를 지정하지 않은 측정도 허용한다.
- Session → Measurement: 실행 설정·실측/예제 구분과 호출별 원본 결과를 보존한다.
- AP → Measurement: BSSID로 식별하며 관측 당시 SSID·BSSID도 측정 행에 남긴다.
- Measurement → PingResult: 게이트웨이·외부 대상별 계수·RTT·손실·오류를 저장한다.
- Measurement → SpeedResult → SpeedTransfer: 해당 호출의 속도 결과와 방향별 실패를 보존한다.
- 품질 평가와 지표별 점수는 측정 원본 JSON에 보존한다. 공간 분석은 점수 필드가 없는 이전 기록을 조회할 때 점수를 계산한다.

측정값 누락은 NULL로 표현하고 전체 상태와 개별 측정 상태를 구분한다.
속도 결과를 다른 호출의 최신 Wi-Fi 샘플에 붙이지 않으며 연결 변경 경고를 함께 보존한다.

## 설계 제약

- Windows Native Wi-Fi API로 RSSI를 조회하고 필요한 경우 `netsh`의 신호 비율을 dBm으로 환산한다. 데이터 출처를 함께 저장한다.
- 대역은 가능한 경우 주파수 또는 명시된 대역에서 결정한다. 불명확한 채널은 unknown 처리한다.
- 보간된 영역과 실측 위치를 구분하고 측정 범위 밖을 확정된 커버리지로 표시하지 않는다.
- AP 이동 추천은 정성적인 방향 제안부터 구현한다. 벽·전파 모델 없는 최적 좌표 계산은 추가 범위다.
