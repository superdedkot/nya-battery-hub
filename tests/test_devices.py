import unittest
from src.devices import normalize


class DeviceTests(unittest.TestCase):
    def test_unknown_is_not_zero(self):
        for value in (None, '', '80', True, -1, 101, [80]):
            with self.subTest(value=value):
                self.assertIsNone(normalize({'devices': [dict(id='x', battery=value)]})['devices'][0]['battery'])

    def test_zero_and_full_charge(self):
        for value in (0, 100):
            self.assertEqual(normalize({'devices': [dict(id='x', battery=value)]})['devices'][0]['battery'], value)

    def test_container_deduplication(self):
        rows = [dict(id='a', container='same', battery=None),
                dict(id='b', container='same', battery=77, present=True, source='Battery')]
        devices = normalize({'devices': rows})['devices']
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]['battery'], 77)
        self.assertTrue(devices[0]['present'])

    def test_empty(self):
        self.assertEqual(normalize({})['devices'], [])


if __name__ == '__main__':
    unittest.main()