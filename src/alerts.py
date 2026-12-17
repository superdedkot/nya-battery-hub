"""Per-device low-battery speech policy, using fresh collector data only."""
import asyncio
import time
from astra_plugin_sdk.proto import plugin_pb2


class BatteryAlerts:
    def __init__(self):
        self.last_attempt = {}
        self.warned = set()
        self.status = ''

    async def check(self, data, host, now=None, clock=None):
        now = time.time() if now is None else now
        clock = time.monotonic() if clock is None else clock
        if data.get('error') or not data.get('at') or not 0 <= now - data['at'] <= 120:
            return
        for device in data.get('devices', []):
            key, level = device.get('id'), device.get('battery')
            measured = device.get('measuredAt')
            if (not key or type(level) is not int or not 0 <= level <= 100 or
                    not device.get('connected') or device.get('asleep') or device.get('awaitingReport') or
                    not isinstance(measured, (int, float)) or not 0 <= now - measured <= 120):
                continue
            # A fresh recovery above the low threshold starts a new discharge cycle.
            # Keep the last attempt to prevent jitter around 10% spamming the voice.
            if level > 10:
                self.warned.discard(key)
                continue
            if device.get('charging') or device.get('full'):
                continue
            if key in self.warned and level == 10:
                continue
            if key in self.last_attempt and clock - self.last_attempt[key] < 600:
                continue
            if host is None:
                self.status = 'Озвучивание недоступно: нет подключения к Astra.'
                return
            self.last_attempt[key] = clock
            name = ' '.join(str(device.get('name') or 'Устройство').split())[:100]
            text = f'Низкий заряд: {name} — {level} процентов. Пора поставить устройство на зарядку.'
            try:
                response = await asyncio.wait_for(host.speak(text), timeout=90)
                if response.outcome == plugin_pb2.PLUGIN_SPEECH_OUTCOME_NOT_SPOKEN:
                    self.status = 'Astra не озвучила напоминание. Проверьте разрешение «Говорить» и включённый голос.'
                else:
                    # STOPPED counts too: do not immediately repeat speech the user stopped.
                    self.warned.add(key)
                    self.status = ''
            except Exception as exc:
                self.status = f'Напоминание голосом недоступно: {exc}'