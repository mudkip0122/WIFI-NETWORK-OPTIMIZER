from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from wifi_optimizer.analysis.coverage import estimate_coverage, summarize_points
from wifi_optimizer.collector import CollectorConfig, WiFiCollector
from wifi_optimizer.demo import example_measurement, seed_demo
from wifi_optimizer.optimization.recommendations import diagnose, placement_advice
from wifi_optimizer.storage import MeasurementStore


class DemoTests(unittest.TestCase):
    def test_collector_to_history_heatmap_and_recommendation(self):
        with TemporaryDirectory() as directory:
            db = Path(directory) / 'demo.sqlite3'
            seed_demo(db)
            with MeasurementStore(db) as store:
                space = store.list_spaces()[0]['id']
                location = next(point for point in store.list_locations(space) if point['name'] == '복도 끝')
            collector = WiFiCollector(CollectorConfig(location_id=location['id']),
                                      db_path=db, data_kind='example', log_dir=directory,
                                      measure=example_measurement(location))
            try:
                collector.start(max_samples=1)
                result = collector.results.get(timeout=5)
                self.assertEqual(result['storage']['status'], 'saved')
                self.assertEqual(result['data_kind'], 'example')
                self.assertEqual(result['location']['id'], location['id'])
            finally:
                self.assertTrue(collector.close(timeout=5))
            with MeasurementStore(db, readonly=True) as store:
                self.assertEqual(store.list_measurements(data_kind='real'), [])
                self.assertEqual(store.survey_access_points(space), [])
                self.assertEqual(len(store.list_measurements(data_kind='example')), 16)
                ap, = store.survey_access_points(space, data_kind='example')
                points = summarize_points(store.survey_rows(space, ap['bssid'], ap['band'],
                                                           data_kind='example'))
                self.assertEqual(ap['samples'], 16)
                self.assertEqual(len(points), 5)
                weak = next(point for point in points if point.id == location['id'])
                self.assertEqual(weak.counts['rssi'], 4)
                coverage = estimate_coverage(points, 6, 4)
                self.assertEqual(coverage.assessed, 600)
                self.assertTrue(coverage.regions)
                self.assertIn('2.4 GHz', ' '.join(diagnose(weak)))
                self.assertIn('복도 끝', placement_advice(points))
