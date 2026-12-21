"""Reproducible example readings for the offline GUI demonstration."""
from datetime import datetime, timezone
from itertools import cycle

from .analysis.quality import evaluate_quality
from .storage import MeasurementStore


POINTS = {
    'AP 근처': (0, 0, -47, 3, 18, 0),
    '출입구': (6, 0, -66, 7, 25, 0),
    '벽 뒤': (0, 4, -84, 23, 46, 1),
    '복도 끝': (6, 4, -88, 32, 66, 2),
    '중앙': (3, 2, -69, 9, 30, 0),
}


def _ping(target, count, delay, missed):
    received = count - missed
    return {'target': target, 'status': 'ok' if not missed else 'partial',
            'attempted': count, 'sent': count, 'received': received,
            'send_errors': 0, 'packet_loss_percent': 100 * missed / count,
            'min_ms': delay, 'avg_ms': delay, 'max_ms': delay}


def example_measurement(location=None):
    """Return a collector callback with small repeat-to-repeat variation."""
    _, _, rssi, gateway, external, missed = POINTS.get((location or {}).get('name'), POINTS['중앙'])
    offsets = cycle((-1, 0, 1))

    def measure(interface, target, count, speed, *, stop_event=None):
        stamp = datetime.now(timezone.utc).isoformat()
        offset = next(offsets)
        loss_count = min(missed, count - 1)
        transfers = {'status': 'not_requested'}
        if speed:
            transfers = {'status': 'ok',
                         'download': {'status': 'ok', 'mbps': 96 + (rssi + 47)},
                         'upload': {'status': 'ok', 'mbps': 20 + (rssi + 47) / 4}}
        result = {
            'status': 'partial' if loss_count else 'ok', 'data_kind': 'example',
            'started_at': stamp, 'finished_at': stamp, 'warnings': [],
            'wifi': {'interface': interface or '예제 Wi-Fi', 'ssid': 'Demo-WiFi',
                     'bssid': '02:00:00:00:00:01', 'rssi_dbm': rssi + offset,
                     'rssi_source': 'example', 'signal_percent': min(100, 2 * (rssi + offset + 100)),
                     'channel': 36, 'band': '5 GHz', 'timestamp': stamp},
            'ping': {'gateway': _ping('192.0.2.1', count, gateway + offset, loss_count),
                     'external': _ping(target, count, external + offset, loss_count)},
            'speed': transfers,
        }
        result['quality'] = evaluate_quality(result)
        return result

    return measure


def seed_demo(path):
    """Populate a fresh demo database with three examples at each point."""
    with MeasurementStore(path) as store:
        space = store.create_space('예제 실습실', width=6, height=4)
        for name, (x, y, *_profile) in POINTS.items():
            location = store.create_location(space, name, x=x, y=y)
            session = store.create_session(data_kind='example')
            measure = example_measurement({'name': name})
            for sequence in range(1, 4):
                store.save_measurement(session, measure(None, '1.1.1.1', 4, False),
                                       sequence=sequence, location_id=location, repeat_group_id=session)
            store.finish_session(session)
