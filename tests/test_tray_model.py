import unittest
from src.tray_model import TrayDevices, premultiply_gdi_pixels, tooltip
from src.tray_model import details, strip_left


class TrayModelTests(unittest.TestCase):
    def test_details_unknown_charging_and_estimates(self):
        text = details(dict(name='Maxwell', kind='headset', connected=True, battery=0,
                            transport='dongle', history=dict(remainingHours=1.5)))
        for expected in ['Maxwell', 'Наушники', '0%', 'не сообщается', '1 ч 30 мин', 'dongle']:
            self.assertIn(expected, text)
        self.assertIn('Зарядка', details(dict(charging=True)))
        self.assertIn('Спит', details(dict(asleep=True)))

    def test_position_stays_within_taskbar(self):
        self.assertEqual(strip_left(0, 10000, 264, 8000), 8000)
        self.assertEqual(strip_left(0, 1920, 264, 8000), 1656)
        self.assertEqual(strip_left(0, 1920, 300, 780), 780)
        self.assertEqual(strip_left(0, 1000, 300, 1200), 700)
        self.assertEqual(strip_left(-1920, 0, 300, 260), -1660)

    def test_background_is_transparent_ink_is_premultiplied(self):
        raw=bytes([0,0,0,0, 255,255,255,0, 50,50,100,0])
        pixels=premultiply_gdi_pixels(raw)
        self.assertEqual(pixels[3],0)
        self.assertEqual(pixels[7],255)
        self.assertEqual(pixels[11],100)
        for i in range(0,len(pixels),4):
            self.assertLessEqual(max(pixels[i:i+3]),pixels[i+3])

    def test_stable_identifiers_across_order_and_disconnect(self):
        model=TrayDevices()
        mouse=dict(id='m',name='Mouse',kind='mouse',connected=True,battery=0)
        headset=dict(id='h',name='Maxwell',kind='headset',connected=True,battery=90)
        first=model.update(dict(at=1000,devices=[mouse,headset]),1000)
        reverse=model.update(dict(at=1000,devices=[headset,mouse]),1000)
        self.assertEqual(first,reverse)
        one=model.update(dict(at=1000,devices=[headset]),1000)
        self.assertEqual(one[2]['id'],'h')
        self.assertEqual(model.update(dict(at=None,devices=[mouse]),1000),{})
        self.assertEqual(model.update(dict(at=1000,error='failed',devices=[mouse]),1000),{})
        self.assertIn('Мышь',tooltip(mouse))
        self.assertIn('0%',tooltip(mouse))