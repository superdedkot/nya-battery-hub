import asyncio
import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from src.plugin import NyaAkum
from astra_plugin_sdk.plugin import _CapabilityServicer
from astra_plugin_sdk.proto import plugin_pb2
from src.history import BatteryHistory


class PluginTests(unittest.IsolatedAsyncioTestCase):
    async def test_ui_position_setting_uses_cache(self):
        plugin = NyaAkum()
        with patch('src.plugin.scan') as scan:
            response = await _CapabilityServicer(plugin).CallFromUi(
                plugin_pb2.PluginUiCallRequest(method='set_taskbar_position',
                                               params_json='{"position":640}'), None)
        self.assertEqual(response.error, '')
        self.assertEqual(json.loads(response.result_json)['taskbar']['position'], 640)
        scan.assert_not_called()

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        path = Path(self.folder.name) / 'history.json'
        self.history_patch = patch('src.plugin.BatteryHistory', side_effect=lambda: BatteryHistory(path))
        self.history_patch.start()
        self.addCleanup(self.history_patch.stop)
        self.taskbar_patch = patch('src.plugin.TaskbarDisplay',
                                  side_effect=lambda: __import__('src.taskbar', fromlist=['TaskbarDisplay']).TaskbarDisplay(self.folder.name))
        self.taskbar_patch.start()
        self.addCleanup(self.taskbar_patch.stop)

    async def test_tool_filters_russian_mouse_and_reuses_cache(self):
        import time
        plugin = NyaAkum()
        plugin.data = dict(devices=[dict(id='x', name='X23', kind='mouse', battery=30),
                                   dict(id='y', name='Maxwell', kind='headset', battery=90)],
                           warnings=[], at=time.time(), error='')
        with patch('src.plugin.scan') as scan:
            result = await plugin.battery_status(device='мышка')
        scan.assert_not_called()
        self.assertEqual(len(result['devices']), 1)
        self.assertEqual(result['devices'][0]['battery'], 30)
        self.assertNotIn('points', result['devices'][0]['history'])

    async def test_monitor_starts_without_page_and_stops(self):
        plugin = NyaAkum()
        with patch('src.plugin.scan', return_value=dict(devices=[], warnings=[], at=123, error='')):
            await plugin.on_start()
            for _ in range(100):
                if plugin.data['at']:
                    break
                await asyncio.sleep(.01)
            self.assertEqual(plugin.data['at'], 123)
            await plugin.on_shutdown()
            self.assertTrue(plugin.background.done())

    async def test_tool_registered_and_dispatched_through_sdk(self):
        import time
        plugin = NyaAkum()
        plugin.data = dict(devices=[dict(id='x', name='Mouse', kind='mouse', battery=30)],
                           warnings=[], at=time.time(), error='')
        tools = await plugin.list_tools()
        self.assertIn('battery_status', str(tools))
        result = await plugin.call_tool('battery_status', '{"device":"mouse"}')
        self.assertIn('30', str(result))

    async def test_failed_read_keeps_last_data_marked_stale(self):
        import time
        plugin = NyaAkum()
        plugin.data = dict(devices=[dict(id='x', battery=30)], warnings=[], at=time.time(), error='')
        with patch('src.plugin.scan', side_effect=RuntimeError('offline')):
            await plugin.collect()
        self.assertEqual(plugin.data['devices'][0]['battery'], 30)
        self.assertTrue(plugin.public_device(plugin.data['devices'][0])['stale'])
    async def test_registers_page_and_desktop_widget(self):
        pages = await NyaAkum().get_ui_contributions()
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[0].slot, 'page.custom')
        self.assertTrue(pages[0].transparent)
        self.assertIn('Nya Battery Hub', str(pages[0]))
        self.assertEqual(pages[1].slot, 'desktop.widget')
        self.assertIn('compact', str(pages[1].to_proto()))
        self.assertIn('list', str(pages[1].to_proto()))

    async def test_widget_snapshot_uses_cache_and_omits_chart(self):
        plugin = NyaAkum()
        plugin.data['devices'] = [dict(id='x', battery=30)]
        with patch('src.plugin.scan') as scan:
            response = await _CapabilityServicer(plugin).CallFromUi(
                plugin_pb2.PluginUiCallRequest(method='widget_snapshot', params_json='{}'), None)
        scan.assert_not_called()
        payload = json.loads(response.result_json)
        self.assertEqual(payload['devices'][0]['battery'], 30)
        self.assertNotIn('points', payload['devices'][0]['history'])

    async def test_refresh_in_background(self):
        plugin = NyaAkum()
        data = dict(devices=[], warnings=[], at=123, error='')
        with patch('src.plugin.scan', return_value=data):
            response = await plugin.refresh()
            self.assertTrue(response['scanning'])
            await plugin.task
        self.assertEqual((await plugin.snapshot())['at'], 123)
        self.assertFalse((await plugin.snapshot())['scanning'])

    async def test_scan_error_is_visible(self):
        plugin = NyaAkum()
        with patch('src.plugin.scan', side_effect=RuntimeError('test error')):
            await plugin.refresh()
            await plugin.task
        self.assertEqual((await plugin.snapshot())['statusError'], 'test error')

    async def test_actual_sdk_ui_response_preserves_devices(self):
        plugin = NyaAkum()
        plugin.data = dict(devices=[dict(id='audeze:4B18', battery=91)],
                           warnings=[], at=123, error='')
        service = _CapabilityServicer(plugin)
        response = await service.CallFromUi(
            plugin_pb2.PluginUiCallRequest(method='snapshot', params_json='{}'), None)
        self.assertEqual(response.error, '')
        self.assertTrue(response.result_json, 'SDK must not discard the payload')
        payload = json.loads(response.result_json)
        self.assertEqual(payload['devices'][0]['battery'], 91)
        self.assertNotIn('error', payload)

    async def test_sdk_preserves_collector_failure_as_data(self):
        plugin = NyaAkum()
        plugin.data['error'] = 'Collector failed'
        response = await _CapabilityServicer(plugin).CallFromUi(
            plugin_pb2.PluginUiCallRequest(method='snapshot', params_json='{}'), None)
        self.assertEqual(json.loads(response.result_json)['statusError'], 'Collector failed')