import tempfile
import unittest
from pathlib import Path
from src.history import BatteryHistory


class HistoryTests(unittest.TestCase):
    def test_persists_and_calculates_discharge(self):
        with tempfile.TemporaryDirectory() as folder:
            history = BatteryHistory(Path(folder) / 'history.json')
            device = {'id': 'mouse', 'battery': 90, 'charging': False}
            for i in range(61):
                device['battery'] = 90 - i // 10
                history.record([device], 1000 + i * 60)
            summary = history.summary(device)
            self.assertEqual(summary['dischargeRatePerHour'], 6)
            self.assertEqual(summary['remainingHours'], 14)
            loaded = BatteryHistory(Path(folder) / 'history.json')
            self.assertEqual(loaded.summary(device)['readings'], 7)

    def test_flat_reading_does_not_divide_by_zero(self):
        with tempfile.TemporaryDirectory() as folder:
            history = BatteryHistory(Path(folder) / 'history.json')
            device = dict(id='x', battery=50)
            history.record([device], 1000)
            history.record([device], 1600)
            self.assertIsNone(history.summary(device)['remainingHours'])

    def test_gap_and_sleep_do_not_create_estimates(self):
        with tempfile.TemporaryDirectory() as folder:
            history = BatteryHistory(Path(folder) / 'history.json')
            history.record([dict(id='x', battery=90)], 1000)
            history.record([dict(id='x', battery=70)], 4600)
            self.assertTrue(history.points['x'][-1][3])
            self.assertIsNone(history.summary(dict(id='x', battery=70))['remainingHours'])
            history.record([dict(id='x', battery=20, asleep=True)], 4700)
            self.assertEqual(len(history.points['x']), 2)

    def test_charge_prediction_and_retention(self):
        from src.history import KEEP_SECONDS
        with tempfile.TemporaryDirectory() as folder:
            history = BatteryHistory(Path(folder) / 'history.json')
            for i in range(7):
                device = dict(id='x', battery=20+i, charging=True)
                history.record([device], 1000+i*60)
            self.assertIsNotNone(history.summary(device)['toFullHours'])
            self.assertIsNone(history.summary(device)['remainingHours'])
            history.record([], 2000+KEEP_SECONDS)
            self.assertEqual(history.points, {})

    def test_restart_stale_and_malformed_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'history.json'
            history = BatteryHistory(path)
            history.record([dict(id='x', battery=50)], 1000)
            history = BatteryHistory(path)
            history.record([dict(id='x', battery=40)], 1060)
            self.assertTrue(history.points['x'][-1][3])
            history.record([dict(id='x', battery=30, measuredAt=500)], 1100)
            self.assertEqual(len(history.points['x']), 2)
            path.write_text('[]', encoding='utf-8')
            self.assertEqual(BatteryHistory(path).points, {})