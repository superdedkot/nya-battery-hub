"""Adapter for the bundled GPL BatteryHub headless collector."""
import json
from pathlib import Path
import subprocess
import time


def normalize(payload):
    devices = {}
    for row in payload.get('devices', []):
        value = row.get('battery')
        battery = value if type(value) is int and 0 <= value <= 100 else None
        key = row.get('container') or row['id']
        item = dict(id=row['id'], name=row.get('name') or 'Bluetooth-устройство',
                    present=bool(row.get('present')), battery=battery,
                    source=str(row.get('source') or ''), transport='Bluetooth')
        old = devices.get(key)
        if old:
            old['present'] |= item['present']
            if old['battery'] is None and battery is not None:
                old.update(battery=battery, source=item['source'])
        else:
            devices[key] = item
    return dict(devices=sorted(devices.values(), key=lambda d: d['name'].casefold()),
                warnings=payload.get('warnings', []), at=time.time(), error='')


def scan():
    executable = Path(__file__).resolve().parent / 'native' / 'batteryhub-json.exe'
    if not executable.is_file():
        raise RuntimeError('В пакете отсутствует сборщик BatteryHub. Требуется полная сборка плагина.')
    try:
        result = subprocess.run(
            [str(executable)], capture_output=True, timeout=90, cwd=str(executable.parent),
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        raise RuntimeError('Сборщик BatteryHub не завершил опрос за 90 секунд.') from None
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace').strip() or
                           'Сборщик BatteryHub завершился с ошибкой')
    return normalize_batteryhub(json.loads(result.stdout.decode('utf-8-sig')))


def normalize_batteryhub(rows):
    if not isinstance(rows, list):
        raise ValueError('BatteryHub вернул неверный формат данных')
    devices = []
    for row in rows:
        value = row.get('percent')
        connected = row.get('connected') is True
        battery = value if type(value) is int and 0 <= value <= 100 and connected else None
        measured = row.get('measuredAt')
        measured = measured if type(measured) is int and measured > 0 else None
        devices.append(dict(
            id=str(row['key']), name=str(row.get('name') or 'Устройство'),
            battery=battery, present=connected, connected=connected,
            charging=row.get('charging') is True, asleep=row.get('asleep') is True,
            full=row.get('full') is True, transport=str(row.get('via') or ''),
            kind=str(row.get('kind') or 'other'), detail=str(row.get('detail') or ''),
            level=str(row.get('level') or ''), millivolts=row.get('millivolts') or None,
            chargingKnown=(row['chargingKnown'] if type(row.get('chargingKnown')) is bool else
                           (None if str(row['key']).startswith(('audeze:', 'eweadn:')) and
                            not row.get('charging') else True)),
            awaitingReport=row.get('awaitingReport') is True,
            graceSec=row.get('graceSec'), measuredAt=measured,
            source='BatteryHub · ' + str(row.get('via') or 'драйвер устройства')))
    return dict(devices=sorted(devices, key=lambda d: d['name'].casefold()),
                warnings=[], at=time.time(), error='', collector='BatteryHub')