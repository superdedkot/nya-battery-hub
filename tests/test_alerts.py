import unittest
from unittest.mock import AsyncMock
from types import SimpleNamespace
from astra_plugin_sdk.proto import plugin_pb2
from src.alerts import BatteryAlerts


class AlertTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.alerts = BatteryAlerts()
        self.host = SimpleNamespace(speak=AsyncMock(return_value=SimpleNamespace(
            outcome=plugin_pb2.PLUGIN_SPEECH_OUTCOME_SPOKEN)))

    async def check(self, level, clock=0, **fields):
        device = dict(id='mouse', name='X23', battery=level, connected=True, measuredAt=1000)
        device.update(fields)
        await self.alerts.check(dict(at=1000, devices=[device]), self.host, now=1000, clock=clock)

    async def test_initial_ten_then_repeat_strictly_below_after_ten_minutes(self):
        await self.check(11)
        self.host.speak.assert_not_awaited()
        await self.check(10)
        self.host.speak.assert_awaited_once()
        await self.check(10, 600)
        self.assertEqual(self.host.speak.await_count, 1)
        await self.check(9, 599)
        self.assertEqual(self.host.speak.await_count, 1)
        await self.check(9, 600)
        self.assertEqual(self.host.speak.await_count, 2)
        await self.check(8, 1199)
        self.assertEqual(self.host.speak.await_count, 2)
        await self.check(0, 1200)
        self.assertEqual(self.host.speak.await_count, 3)
        self.assertIn('X23', self.host.speak.call_args.args[0])

    async def test_invalid_sleep_charging_and_disconnected_do_not_speak(self):
        for fields in [dict(connected=False), dict(asleep=True), dict(charging=True),
                       dict(full=True), dict(awaitingReport=True), dict(measuredAt=100),
                       dict(measuredAt=None)]:
            await self.check(5, **fields)
        await self.check(None)
        await self.check(True)
        self.host.speak.assert_not_awaited()

    async def test_no_spam_on_denial_or_stopped_speech(self):
        self.host.speak.side_effect = RuntimeError('permission denied')
        await self.check(10)
        self.assertIn('permission denied', self.alerts.status)
        await self.check(9, 60)
        self.assertEqual(self.host.speak.await_count, 1)
        self.host.speak.side_effect = None
        self.host.speak.return_value.outcome = plugin_pb2.PLUGIN_SPEECH_OUTCOME_STOPPED
        await self.check(10, 600)
        await self.check(10, 1200)
        self.assertEqual(self.host.speak.await_count, 2)

    async def test_new_discharge_cycle_and_threshold_jitter(self):
        await self.check(10)
        await self.check(11, 50)
        await self.check(10, 60)
        self.assertEqual(self.host.speak.await_count, 1)
        await self.check(10, 600)
        self.assertEqual(self.host.speak.await_count, 2)

    async def test_stale_or_failed_poll(self):
        for data in [dict(at=1), dict(at=1000, error='failed')]:
            data['devices'] = [dict(id='x', battery=5, connected=True, measuredAt=1000)]
            await self.alerts.check(data, self.host, now=1000, clock=0)
        self.host.speak.assert_not_awaited()

    async def test_not_spoken_response_and_independent_devices(self):
        self.host.speak.return_value.outcome = plugin_pb2.PLUGIN_SPEECH_OUTCOME_NOT_SPOKEN
        await self.check(8)
        self.assertIn('не озвучила', self.alerts.status)
        await self.check(8, 30)
        self.assertEqual(self.host.speak.await_count, 1)
        self.host.speak.return_value.outcome = plugin_pb2.PLUGIN_SPEECH_OUTCOME_SPOKEN
        await self.check(8, 60, id='headset', name='Maxwell')
        self.assertEqual(self.host.speak.await_count, 2)
        self.assertIn('Maxwell', self.host.speak.call_args.args[0])