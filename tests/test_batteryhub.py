import unittest
from src.devices import normalize_batteryhub


class BatteryHubTests(unittest.TestCase):
    def test_dongle(self):
        data = normalize_batteryhub([dict(key='audeze:4B18', name='Maxwell Xbox',
            percent=61, connected=True, via='2.4 GHz dongle')])
        self.assertEqual(data['devices'][0]['battery'], 61)
        self.assertEqual(data['devices'][0]['transport'], '2.4 GHz dongle')

    def test_unknown_and_disconnected(self):
        for percent, connected in [(-1, True), (61, False), (True, True), (101, True)]:
            self.assertIsNone(normalize_batteryhub([dict(key='x', percent=percent,
                connected=connected)])['devices'][0]['battery'])

    def test_zero_is_real_and_timestamp_is_preserved(self):
        device = normalize_batteryhub([dict(key='x', percent=0, connected=True,
            measuredAt=1700000000, asleep=True)])['devices'][0]
        self.assertEqual(device['battery'], 0)
        self.assertEqual(device['measuredAt'], 1700000000)
        self.assertTrue(device['asleep'])

    def test_extended_fields_are_preserved(self):
        device = normalize_batteryhub([dict(key='x', percent=40, connected=True,
            via='receiver', millivolts=3800, graceSec=60, level='Good')])['devices'][0]
        self.assertEqual(device['millivolts'], 3800)
        self.assertEqual(device['graceSec'], 60)
        self.assertEqual(device['level'], 'Good')