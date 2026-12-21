# Wi-Fi 무선 네트워크 품질 분석 및 최적화 시스템

Windows에서 Wi-Fi 신호, 지연과 패킷 손실을 측정하고 SQLite에 저장합니다. 한 화면에서 현재 연결과 품질 점수를 확인하고, 공간별 측정값으로 Heatmap을 만들어 음영지역과 개선 방법을 확인할 수 있습니다.

## 시작하기

Windows와 Python 3.13(Tcl/Tk 포함)을 사용합니다. 기존 `.venv`가 다른 PC의 Python을 가리키면 새 가상환경을 만든 뒤 해당 경로로 실행하세요.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "matplotlib>=3.10,<4" "numpy>=2.2,<3"
.\.venv\Scripts\python.exe -m wifi_optimizer --check
.\.venv\Scripts\python.exe gui.py
```

연결 없이 시연하려면 `gui.py --demo`로 실행하세요. 예제 공간에 다섯 지점의 반복 측정값이 준비되어 있습니다. 새 예제도 임시 SQLite에 저장되며 창을 닫으면 삭제됩니다. `gui.py --db data/field.sqlite3`로 실측 파일을 별도 지정할 수 있습니다.

## 측정 및 분석

1. 모니터링 창이 열리면 SSID, RSSI, 채널, 대역과 게이트웨이·외부 Ping 및 손실을 확인합니다. 그래프에서 최근 100개 측정값의 지표를 바꿀 수 있습니다. 다운로드·업로드는 **속도 포함 1회 예약**에서 측정합니다.
2. **중지 → 공간 / 지점 선택**에서 공간 크기와 지점을 등록하고 적용합니다. 각 지점에서 **자동 측정 시작**을 누르고 반복 측정합니다. 다음 지점으로 이동할 때는 측정을 중지하고 새 지점을 적용합니다.
3. **저장 기록 조회**에서 최근 기록과 원본 결과를 확인합니다. 실측 기본 DB는 `data/wifi_optimizer.sqlite3`입니다.
4. **공간 분석**에서 공간, AP와 지표(RSSI, 외부 Ping, 품질 점수)를 선택합니다. 최근에 저장된 값을 반영하려면 **측정 기록 새로고침**을 누릅니다.
5. 각 지점이나 표의 행을 선택해 평균, 표본 수 및 개선 제안을 확인합니다. 기본 음영 기준은 RSSI **−75 dBm 미만** 또는 품질 **60점 미만**입니다.

연결된 무선 인터페이스가 여러 개면 화면 상단에서 이름을 지정하세요. RSSI 출처가 `native_wifi`이면 드라이버 조회값이고, `estimated_from_signal`이면 신호 비율을 환산한 값입니다. 단일 HTTPS 전송의 처리량은 해당 측정 경로와 서버의 영향을 받습니다.

Heatmap은 지표별로 일직선에 놓이지 않은 세 지점 이상에서 만들 수 있습니다. 역거리 가중 보간은 실측 지점의 볼록껍질 안에서 수행하며, 지도는 보간 범위 밖을 회색으로 표시합니다. 음영 비율의 분모는 판정 가능한 격자입니다. 품질 점수는 유효한 지표의 가중치를 다시 정규화해 계산하고, 화면에 사용한 지표를 표시합니다. 진단은 측정값에 근거한 원인 후보와 개선 방향을 제안합니다.

## 명령줄과 테스트

```powershell
.\.venv\Scripts\python.exe -m wifi_optimizer --wifi --json
.\.venv\Scripts\python.exe -m wifi_optimizer --measure --speed
.\.venv\Scripts\python.exe -m wifi_optimizer --monitor --interval 5 --samples 3
.\.venv\Scripts\python.exe -m wifi_optimizer --history --limit 20
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
```

`wifi_optimizer/collectors`에서 Windows 측정, `storage`에서 SQLite 저장, `analysis`에서 품질 평가와 공간 보간, `optimization`에서 진단, `visualization`에서 화면 표시를 담당합니다. 기존 Visualizer는 `python "Wi-Fi Signal Strength Visualizer.py"`로 실행합니다.

## 최종 산출물

- [16주 계획](plan.md) · [시스템 구성도](docs/architecture.md) · [SQLite 설계](docs/database-design.md)
- [검증 결과 및 현장 테스트 절차](docs/final-validation.md) · [발표 시연 순서](docs/final-demo.md)
- [최종 발표 호환용 PPTX](outputs/presentation/WiFi_Final_Talk_Compatible_2026.pptx) · [발표용 PDF](outputs/presentation/WiFi_Final_Talk_Backup_2026.pdf) · [시연 영상 MP4](outputs/presentation/WiFi_Final_Demo_2026.mp4)
- [GitHub 저장소](https://github.com/mudkip0122/WIFI-NETWORK-OPTIMIZER)
