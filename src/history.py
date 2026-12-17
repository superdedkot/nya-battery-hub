"""Small persistent battery history used by the page and Astra tool."""
import json
import os
import time
import math
from pathlib import Path

KEEP_SECONDS = 7 * 24 * 60 * 60


def history_path():
    root = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA') or str(Path.home())
    return Path(root) / 'Nya Battery Hub' / 'history.json'


class BatteryHistory:
    def __init__(self, path=None):
        self.path = Path(path) if path else history_path()
        self.points = {}
        self.last_seen = {}
        self.warning = ''
        self.load()

    def load(self):
        try:
            raw = json.loads(self.path.read_text(encoding='utf-8'))
            self.points = {str(k): [p for p in v if isinstance(p, list) and len(p) == 4
                           and type(p[0]) in (float, int) and math.isfinite(p[0])
                           and type(p[1]) is int and 0 <= p[1] <= 100
                           and type(p[2]) is bool and type(p[3]) is bool]
                           for k, v in raw.items() if isinstance(v, list)}
        except (OSError, ValueError, TypeError, AttributeError):
            self.points = {}

    def record(self, devices, now=None):
        now = float(now if now is not None else time.time())
        cutoff = now - KEEP_SECONDS
        self.points = {k: [p for p in v if cutoff <= p[0] <= now]
                       for k, v in self.points.items()}
        self.points = {k: v for k, v in self.points.items() if v}
        for device in devices:
            level = device.get('battery')
            if (type(level) is not int or not 0 <= level <= 100 or
                    not device.get('connected', True) or device.get('asleep') or
                    device.get('awaitingReport')):
                continue
            key = str(device.get('id', device.get('name', 'device')))
            series = self.points.setdefault(key, [])
            series[:] = [p for p in series if p[0] >= cutoff]
            charging = bool(device.get('charging'))
            measured = device.get('measuredAt')
            if measured and now - measured > 120:
                continue
            last = self.last_seen.get(key)
            gap = last is None or now < last or now - last > 180
            self.last_seen[key] = now
            if gap or not series or series[-1][1] != level or bool(series[-1][2]) != charging or now - series[-1][0] >= 600:
                series.append([now, level, charging, gap])
        self.save()

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_text(json.dumps(self.points, ensure_ascii=False), encoding='utf-8')
            temp.replace(self.path)
            self.warning = ''
        except OSError as exc:
            self.warning = f'Не удалось сохранить историю: {exc}'

    def summary(self, device):
        key = str(device.get('id', ''))
        series = self.points.get(key, [])
        result = {'readings': len(series), 'points': series,
                  'dischargeRatePerHour': None, 'chargeRatePerHour': None,
                  'remainingHours': None, 'toFullHours': None,
                  'batteryLifeHours': None, 'monitoredHours': 0}
        if len(series) < 2:
            return result
        totals = {False: [0, 0], True: [0, 0]}
        for before, after in zip(series, series[1:]):
            hours = (after[0] - before[0]) / 3600
            if hours <= 0 or hours > .3 or after[3] or before[2] != after[2]:
                continue
            change = after[1] - before[1]
            if (before[2] and change < 0) or (not before[2] and change > 0):
                continue
            totals[before[2]][0] += abs(change)
            totals[before[2]][1] += hours
        result['monitoredHours'] = round(sum(v[1] for v in totals.values()), 2)
        live = device.get('connected', True) and not device.get('asleep') and not device.get('awaitingReport')
        for charging, (change, hours) in totals.items():
            # Like BatteryHub: do not estimate from a tiny single-percent step.
            if change < 5 or hours + 1e-9 < (1/12 if charging else 1):
                continue
            rate = change / hours
            result['chargeRatePerHour' if charging else 'dischargeRatePerHour'] = round(rate, 2)
            if not charging:
                result['batteryLifeHours'] = round(100 / rate, 1)
            if live and type(device.get('battery')) is int and bool(device.get('charging')) == charging:
                result['toFullHours' if charging else 'remainingHours'] = round(
                    (100 - device['battery'] if charging else device['battery']) / rate, 1)
        return result
