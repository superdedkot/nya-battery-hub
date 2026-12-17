import json
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from src.taskbar import TaskbarDisplay


class TaskbarTests(unittest.TestCase):
    def test_disabled_by_default_publish_and_switch(self):
        with tempfile.TemporaryDirectory() as folder:
            display = TaskbarDisplay(folder)
            self.assertFalse(display.enabled)
            data = dict(devices=[dict(id='x', battery=30)], at=123)
            with patch('src.taskbar.subprocess.Popen') as spawn:
                process = MagicMock(); process.poll.return_value = None
                spawn.return_value = process
                display.set_enabled(True, data)
                self.assertEqual(spawn.call_count, 1)
                display.set_enabled(True, data)
                self.assertEqual(spawn.call_count, 1)
                self.assertEqual(json.loads(display.cache.read_text())['devices'][0]['battery'], 30)
                display.set_enabled(False, data)
                process.wait.assert_called()
                self.assertFalse(TaskbarDisplay(folder).enabled)

    def test_invalid_toggle(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                TaskbarDisplay(folder).set_enabled('true', {})

    def test_position_persists_without_starting_renderer(self):
        with tempfile.TemporaryDirectory() as folder:
            display = TaskbarDisplay(folder)
            self.assertEqual(display.state()['position'], 1000)
            with patch('src.taskbar.subprocess.Popen') as spawn:
                display.set_position(780, {})
                spawn.assert_not_called()
                display.set_enabled(False, {})
            self.assertEqual(TaskbarDisplay(folder).state()['position'], 780)
            display.set_position(8000, {})
            self.assertEqual(TaskbarDisplay(folder).position, 8000)
            for value in [-1, 8001, True, '1000', 1.5]:
                with self.assertRaises(ValueError):
                    display.set_position(value, {})

    def test_legacy_settings_keep_position_or_use_new_default(self):
        with tempfile.TemporaryDirectory() as folder:
            display = TaskbarDisplay(folder)
            display.settings.write_text('{"enabled": false}', encoding='utf-8')
            self.assertEqual(TaskbarDisplay(folder).position, 1000)
            display.settings.write_text('{"position": 260}', encoding='utf-8')
            self.assertEqual(TaskbarDisplay(folder).position, 260)
            display.settings.write_text('{"position": 9000}', encoding='utf-8')
            self.assertEqual(TaskbarDisplay(folder).position, 8000)