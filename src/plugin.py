"""Shared battery monitor, Astra page, assistant tool and desktop widget."""
import asyncio
import time
from contextlib import suppress
from dataclasses import replace
from astra_plugin_sdk import Field, Plugin, tool, ui_call, ui_page
from astra_plugin_sdk.capability_types import UiContribution

try:
    from astra_plugin_sdk.capability_types import DesktopWidget, WidgetFormat, WidgetSurface
except ImportError:
    # Astra 0.2.7 can run the page/tool surface with older Python SDKs that do
    # not know desktop widgets yet. Do not make the whole plugin unstartable
    # merely because this optional UI capability is unavailable.
    DesktopWidget = WidgetFormat = WidgetSurface = None
from .devices import scan
from .history import BatteryHistory
from .alerts import BatteryAlerts
from .taskbar import TaskbarDisplay


BATTERY_ICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="3" y="6" width="16" height="12" rx="3"/>'
    '<path d="M22 10v4M9 10a2.5 2.5 0 0 1 5 0c0 1.5-2.5 1.5-2.5 3"/>'
    '<circle cx="11.5" cy="15.5" r=".7" fill="currentColor" stroke="none"/></svg>'
)


@ui_page('main', 'Nya Battery Hub', 'index.html', icon_svg=BATTERY_ICON)
class NyaAkum(Plugin):
    def __init__(self):
        super().__init__()
        self.data = dict(devices=[], warnings=[], at=None, error='')
        self.lock = asyncio.Lock()
        self.task = None
        self.background = None
        self.history = BatteryHistory()
        self.alerts = BatteryAlerts()
        self.taskbar = TaskbarDisplay()

    async def get_ui_contributions(self):
        pages = [replace(page, transparent=True) for page in await super().get_ui_contributions()]
        if DesktopWidget is None:
            return pages
        widget = UiContribution.widget('battery', 'Nya Battery Hub', DesktopWidget(
            repeatable=True,
            formats=[
                WidgetFormat(id='compact', label='Заряд', url='widget.html',
                             default_w=2, default_h=2, min_w=2, min_h=2,
                             min_pixel_width=160, min_pixel_height=120),
                WidgetFormat(id='list', label='Все устройства', url='widget.html',
                             default_w=4, default_h=3, min_w=3, min_h=2,
                             min_pixel_width=250, min_pixel_height=160),
            ],
            surfaces=[WidgetSurface(id='details', label='Батареи · Nya Battery Hub',
                                    url='widget.html', kind='modal', width=740, height=620)],
            config_fields=[
                Field.dropdown('kind', 'Показывать', default='all', options=[
                    ('all', 'Все устройства'), ('mouse', 'Мышки'), ('headset', 'Наушники'),
                    ('keyboard', 'Клавиатуры'), ('gamepad', 'Геймпады'),
                ]),
                Field.text('device', 'Имя или ID устройства (пусто — все)', default=''),
                Field.toggle('disconnected', 'Показывать отключённые', default=True),
                Field.toggle('remaining', 'Оценка оставшегося времени', default=True),
            ],
        ))
        return [*pages, replace(widget, transparent=True, icon_svg=BATTERY_ICON)]

    @ui_call
    async def widget_snapshot(self):
        # Widget payload deliberately excludes the potentially large 7-day chart.
        payload = await self.snapshot()
        payload['devices'] = [self.public_device(device) for device in self.data.get('devices', [])]
        return payload

    @ui_call
    async def snapshot(self):
        # SDK treats top-level `error` as a transport envelope and discards
        # all other keys. Keep collector errors inside the application payload.
        payload = dict(self.data, scanning=self.task is not None and not self.task.done())
        payload['statusError'] = payload.pop('error', '')
        payload['alertStatus'] = self.alerts.status
        payload['taskbar'] = self.taskbar.state()
        return payload

    @ui_call
    async def set_taskbar(self, enabled, position=None):
        await asyncio.to_thread(self.taskbar.set_enabled, enabled, self.data, position)
        return await self.snapshot()

    @ui_call
    async def set_taskbar_position(self, position):
        await asyncio.to_thread(self.taskbar.set_position, position, self.data)
        return await self.snapshot()

    @ui_call
    async def refresh(self):
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.collect())
        return await self.snapshot()

    @tool('Узнать заряд мышки, наушников, клавиатуры или всех беспроводных устройств. '
          'Возвращает процент, подключение, свежесть и оценку автономности по истории. '
          'device: имя модели или mouse/headset/keyboard/gamepad; пусто — все. '
          'chargingKnown=null: состояние зарядки не сообщается. '
          'Не выдавать старые показания или прогноз за точное текущее измерение.')
    async def battery_status(self, device: str = ''):
        await self.ensure_fresh()
        devices = self.data.get('devices', [])
        wanted = device.strip().casefold()
        aliases = {'мышь': 'mouse', 'мышка': 'mouse', 'мышки': 'mouse',
                   'наушники': 'headset', 'наушников': 'headset', 'гарнитура': 'headset',
                   'клавиатура': 'keyboard', 'геймпад': 'gamepad'}
        wanted = aliases.get(wanted, wanted)
        if wanted:
            devices = [d for d in devices if wanted in d.get('name', '').casefold() or
                       wanted in d.get('kind', '').casefold()]
        return {'devices': [self.public_device(d) for d in devices],
                'polledAt': self.data.get('at'), 'statusError': self.data.get('error', ''),
                'matched': bool(devices), 'warnings': self.data.get('warnings', [])}

    async def ensure_fresh(self):
        if self.task and not self.task.done():
            await asyncio.shield(self.task)
        elif not self.data.get('at') or time.time() - self.data['at'] >= 60:
            self.task = asyncio.create_task(self.collect())
            await asyncio.shield(self.task)

    def public_device(self, device):
        result = dict(device)
        result['history'] = self.history.summary(device)
        result['history'].pop('points', None)
        result['stale'] = bool(self.data.get('error')) or not self.data.get('at') or time.time() - self.data['at'] > 120
        return result

    async def collect(self):
        if self.lock.locked():
            return self.data
        async with self.lock:
            try:
                data = await asyncio.to_thread(scan)
                await asyncio.to_thread(self.history.record, data.get('devices', []), data.get('at'))
                if self.history.warning:
                    data.setdefault('warnings', []).append(self.history.warning)
                for device in data.get('devices', []):
                    device['history'] = self.history.summary(device)
                self.data = data
                if self.taskbar.enabled:
                    try:
                        await asyncio.to_thread(self.taskbar.publish, self.data)
                    except OSError as exc:
                        self.taskbar.error = str(exc)
            except Exception as exc:
                self.data['error'] = str(exc)
                if self.taskbar.enabled:
                    with suppress(OSError):
                        await asyncio.to_thread(self.taskbar.publish, self.data)
        return self.data

    async def on_shutdown(self):
        if self.background:
            self.background.cancel()
            with suppress(asyncio.CancelledError):
                await self.background
        # A cancelled to_thread does not stop the HID subprocess; let its bounded read finish.
        if self.task and not self.task.done():
            await asyncio.shield(self.task)
        await asyncio.to_thread(self.taskbar.close)

    async def on_start(self):
        if self.taskbar.enabled:
            await asyncio.to_thread(self.taskbar.set_enabled, True, self.data)
        self.background = asyncio.create_task(self.monitor())

    async def monitor(self):
        while True:
            await self.ensure_fresh()
            await self.alerts.check(self.data, self.host)
            await asyncio.sleep(60)


if __name__ == '__main__':
    NyaAkum().run()