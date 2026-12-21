"""Tk front end for the shared periodic Wi-Fi collector."""
import argparse
import json
from pathlib import Path
import queue
from tempfile import TemporaryDirectory
import time
from collections import deque
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import matplotlib.pyplot as plt
import numpy as np
from wifi_optimizer.collector import CollectorConfig, WiFiCollector
from wifi_optimizer.visualization.dashboard import Dashboard
from wifi_optimizer.visualization.graphs import RealTimeGraphs


class WifiMonitorApp:
    def __init__(self, root, auto_start=True, *, db_path=None, demo=False):
        self.root = root
        self.db_path = db_path
        self.data_kind = 'example' if demo else 'real'
        root.title("Wi-Fi 품질 모니터링 · 예제 모드" if demo else "Wi-Fi 품질 모니터링")
        root.geometry("1000x760")
        root.minsize(900, 660)
        self.collector = None
        self.selected_location = None
        self.location_label = tk.StringVar(value='측정 위치: 미지정 (일반 모니터링)')
        self.closing = self.stopping = False
        self.last_quality = self.connection_key = None
        self.started_at = time.monotonic()
        self.x_data, self.y_data = deque(maxlen=100), deque(maxlen=100)
        self.interface = tk.StringVar()
        self.target = tk.StringVar(value="1.1.1.1")
        self.interval = tk.StringVar(value="5")
        self.status = tk.StringVar(value="측정 대기")
        self.errors = tk.StringVar()
        self.storage_status = tk.StringVar(value="측정 결과는 로컬 DB에 자동 저장됩니다.")
        settings = ttk.Frame(root, padding=10)
        settings.pack()
        self.entries = []
        for col, (label, variable) in enumerate([
            ("인터페이스 (빈칸: 자동)", self.interface),
            ("외부 Ping IPv4", self.target), ("측정 후 대기 (초)", self.interval),
        ]):
            ttk.Label(settings, text=label).grid(row=0, column=col, padx=8)
            entry = ttk.Entry(settings, textvariable=variable, width=22)
            entry.grid(row=1, column=col, padx=8)
            self.entries.append(entry)
        controls = ttk.Frame(root)
        location_bar = ttk.Frame(root)
        location_bar.pack(fill='x', padx=10)
        ttk.Label(location_bar, textvariable=self.location_label).pack(side='left')
        ttk.Button(location_bar, text='공간 / 지점 선택', command=self.show_locations).pack(side='right')
        ttk.Button(location_bar, text='공간 분석', command=self.show_survey).pack(side='right', padx=5)
        ttk.Button(location_bar, text='위치 해제', command=lambda: self.select_location(None)).pack(side='right')
        controls.pack()
        self.start_btn = ttk.Button(controls, text="자동 측정 시작", command=self.start)
        self.stop_btn = ttk.Button(controls, text="중지", command=self.stop, state="disabled")
        speed_label = '속도 예제 1회 예약' if demo else '속도 포함 1회 예약 (약 12 MB)'
        self.speed_btn = ttk.Button(controls, text=speed_label,
                                    command=self.request_speed, state="disabled")
        for button in (self.start_btn, self.stop_btn, self.speed_btn):
            button.pack(side="left", padx=5)
        ttk.Label(root, textvariable=self.status, wraplength=920).pack(pady=5)
        ttk.Label(root, textvariable=self.storage_status, wraplength=920).pack()
        if demo:
            ttk.Label(root, text='예제 모드 · 생성한 데이터를 임시 DB에 저장합니다.',
                      foreground='#772457').pack()
        self.dashboard = Dashboard(root)
        self.dashboard.pack(fill="x", padx=10, pady=6)
        plt.rc("font", family="Malgun Gothic")
        plt.rcParams["axes.unicode_minus"] = False
        self.graphs = RealTimeGraphs(root)
        self.fig = self.graphs.fig
        footer = ttk.Frame(root, padding=8)
        footer.pack(side='bottom')
        for label, callback in [("최근 결과 JSON 저장", self.save_quality),
                                ("저장 기록 조회", self.show_history),
                                ("신호 요약 저장", self.save_report), ("신호 추세", self.analyze_trend)]:
            ttk.Button(footer, text=label, command=callback).pack(side="left", padx=5)
        ttk.Label(root, text="중지 시 진행 중인 측정 단계가 끝날 때까지 기다립니다.").pack(side='bottom')
        ttk.Label(root, textvariable=self.errors, justify="left", wraplength=860).pack(side='bottom')
        self.graphs.pack(fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.timer = root.after(100, self.poll)
        if auto_start:
            root.after(0, self.start)

    def database_path(self):
        from wifi_optimizer.storage import DEFAULT_DB_PATH
        return DEFAULT_DB_PATH if self.db_path is None else self.db_path

    def start(self):
        if self.closing or (self.collector and self.collector.running):
            return
        try:
            config = CollectorConfig(self.interface.get().strip() or None, self.target.get().strip(),
                                     4, float(self.interval.get()),
                                     self.selected_location['id'] if self.selected_location else None)
            if self.collector and (self.collector.config != config or self.collector.closing):
                if not self.collector.close():
                    self.start_btn.config(state='disabled')
                    self.status.set('이전 세션 저장 마무리 중')
                    self.root.after(150, self.start)
                    return
                self.collector = None
                self.graphs.history.clear()
                self.x_data.clear()
                self.y_data.clear()
                self.connection_key = None
                self.graphs.draw()
            if self.collector is None:
                measure = None
                if self.data_kind == 'example':
                    from wifi_optimizer.demo import example_measurement
                    measure = example_measurement(self.selected_location)
                log_dir = self.database_path().parent if measure else 'logs'
                self.collector = WiFiCollector(config, db_path=self.database_path(),
                                               measure=measure, data_kind=self.data_kind, log_dir=log_dir)
            self.collector.start()
        except (ValueError, OSError) as exc:
            self.status.set(f"시작 실패: {exc}")
            return
        self.stopping = False
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.speed_btn.config(state="normal")
        for entry in self.entries:
            entry.config(state="disabled")
        self.status.set("예제 데이터 생성 중" if self.data_kind == 'example'
                        else "자동 측정 시작 · Wi-Fi / Ping / 손실 수집 중")

    def stop(self):
        if self.collector:
            self.stopping = True
            self.collector.stop()
            self.stop_btn.config(state="disabled")
            self.speed_btn.config(state="disabled")
            self.status.set("중지 요청됨 · 진행 중인 단계 종료 대기")

    def request_speed(self):
        if self.collector and self.collector.request_speed():
            self.status.set("속도 포함 1회 측정 예약됨 · 현재 측정 뒤 실행")
        else:
            self.status.set("이미 예약됐거나 자동 측정이 중지되어 있습니다.")

    def show_result(self, result):
        self.last_quality = result
        self.dashboard.show_result(result)
        storage = result.get("storage", {})
        if storage.get("status") == "saved":
            self.storage_status.set(f"DB 저장 완료 · 기록 #{storage['measurement_id']}")
        else:
            self.storage_status.set(f"DB 저장 실패 · {storage.get('error', '저장 상태 확인 불가')}")
        self.status.set(f"#{result['sequence']} · {result['status']} · "
                        f"소요 {result['duration_seconds']:.1f}초")
        self.graphs.show_result(result, time.monotonic() - self.started_at)
        wifi = result.get("wifi")
        if wifi:
            key = (wifi["interface"], wifi["bssid"], wifi["ssid"], wifi["band"])
            if key != self.connection_key:
                self.x_data.clear()
                self.y_data.clear()
                self.connection_key = key
            if wifi["signal_percent"] is not None:
                self.x_data.append(time.monotonic() - self.started_at)
                self.y_data.append(wifi["signal_percent"])
        lines = [result['error']] if result.get('error') else []
        ranges = []
        for name, value in result.get("ping", {}).items():
            if value.get("error"):
                lines.append(f"{name}: {value['error']}")
            low, high = value.get('min_ms'), value.get('max_ms')
            if low is not None and high is not None:
                label = '게이트웨이' if name == 'gateway' else '외부'
                ranges.append(f'{label} {low:g}~{high:g} ms')
        if ranges:
            lines.insert(0, 'Ping 최소~최대 · ' + ' / '.join(ranges))
        speed = result.get("speed", {})
        for direction in ("download", "upload"):
            transfer = speed.get(direction) or {}
            if transfer.get("error"):
                lines.append(f"{direction}: {transfer['error']}")
        lines.extend(result.get("warnings", []))
        self.errors.set("\n".join(lines))

    def poll(self):
        if self.collector:
            while True:
                try:
                    self.show_result(self.collector.results.get_nowait())
                except queue.Empty:
                    break
            if self.collector.storage_failures:
                self.storage_status.set(
                    f"DB 저장 오류 누적 {self.collector.storage_failures}회 · 일부 기록이 저장되지 않았을 수 있습니다. "
                    f"{self.collector.storage_error}")
            if not self.collector.running:
                if not self.collector.closing:
                    self.start_btn.config(state="normal")
                self.stop_btn.config(state="disabled")
                self.speed_btn.config(state="disabled")
                for entry in self.entries:
                    entry.config(state="normal")
                if self.stopping:
                    self.status.set("측정 중지됨 · 표시된 값은 마지막 측정 기록")
            elif self.stopping:
                self.status.set("중지 요청됨 · 진행 중인 단계 종료 대기")
        if self.closing and (not self.collector or not self.collector.running):
            if self.collector:
                if not self.collector.close():
                    self.timer = self.root.after(200, self.poll)
                    return
                if self.collector.storage_failures:
                    messagebox.showwarning("DB 저장 오류", self.storage_status.get())
            plt.close(self.fig)
            self.root.destroy()
            return
        self.timer = self.root.after(200, self.poll)

    def close(self):
        self.closing = True
        self.stop()

    def save_quality(self):
        if self.last_quality is None:
            messagebox.showinfo("저장 불가", "완료된 측정이 없습니다.")
            return
        self.save_text(json.dumps(self.last_quality, ensure_ascii=False, indent=2), ".json")

    def show_history(self):
        from wifi_optimizer.visualization.history import HistoryWindow
        existing = getattr(self, 'history_window', None)
        if existing is not None and existing.window.winfo_exists():
            existing.window.lift()
            return
        self.history_window = HistoryWindow(self.root, self.database_path(), data_kind=self.data_kind)

    def select_location(self, point):
        if self.collector and self.collector.running:
            messagebox.showinfo('측정 중', '중지를 누르고 측정 종료 후 위치를 변경해 주세요.')
            return False
        self.selected_location = point
        self.location_label.set(
            f"측정 위치: {point['space_name']} / {point['name']} · "
            f"({point['x']}, {point['y']}) {point['coordinate_unit']}" if point else
            '측정 위치: 미지정 (일반 모니터링)')
        return True

    def show_locations(self):
        from wifi_optimizer.visualization.locations import LocationWindow
        LocationWindow(self.root, self.database_path(), self.select_location, data_kind=self.data_kind)

    def show_survey(self):
        from wifi_optimizer.visualization.survey import SurveyWindow

        existing = getattr(self, 'survey_window', None)
        if existing is not None and existing.window.winfo_exists():
            existing.window.lift()
            return
        space_id = self.selected_location['space_id'] if self.selected_location else None
        self.survey_window = SurveyWindow(self.root, self.database_path(), space_id,
                                          data_kind=self.data_kind)

    def save_text(self, text, extension):
        path = filedialog.asksaveasfilename(defaultextension=extension)
        if path:
            try:
                with open(path, "w", encoding="utf-8") as output:
                    output.write(text)
            except OSError as exc:
                messagebox.showerror("저장 실패", str(exc))

    def save_report(self):
        if not self.y_data:
            messagebox.showinfo("저장 불가", "신호 표본이 없습니다.")
            return
        self.save_text(f"최근 {len(self.y_data)}개 표본\n평균: {np.mean(self.y_data):.2f}%\n"
                       f"최소: {min(self.y_data)}%\n최대: {max(self.y_data)}%\n", ".txt")

    def analyze_trend(self):
        if len(self.y_data) < 2:
            messagebox.showinfo("분석 불가", "표본 2개 이상이 필요합니다.")
            return
        slope = np.polyfit(self.x_data, self.y_data, 1)[0]
        messagebox.showinfo("신호 추세", f"최근 신호 변화: {slope:.3f} %/초")


def main():
    parser = argparse.ArgumentParser(description='Wi-Fi 품질 모니터링')
    database = parser.add_mutually_exclusive_group()
    database.add_argument('--db', type=Path, help='측정 기록을 저장할 SQLite 경로')
    database.add_argument('--demo', action='store_true', help='가상 측정값으로 오프라인 시연')
    args = parser.parse_args()
    root = tk.Tk()
    if args.demo:
        from wifi_optimizer.demo import seed_demo
        with TemporaryDirectory(prefix='wifi-demo-') as directory:
            path = Path(directory) / 'demo.sqlite3'
            seed_demo(path)
            WifiMonitorApp(root, db_path=path, demo=True)
            root.mainloop()
    else:
        WifiMonitorApp(root, db_path=args.db)
        root.mainloop()


if __name__ == "__main__":
    main()
