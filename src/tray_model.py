"""Pure tray identity and pixel helpers, independently testable without Explorer."""
import math


def premultiply_gdi_pixels(raw):
    """Black GDI backdrop becomes transparent; antialiased ink gains coverage alpha."""
    pixels = bytearray(raw)
    for offset in range(0, len(pixels), 4):
        pixels[offset + 3] = max(pixels[offset:offset + 3])
    return bytes(pixels)


class TrayDevices:
    def __init__(self):
        self.ids = {}
        self.next_id = 1

    def update(self, data, now):
        stamp = data.get('at')
        if (data.get('error') or type(stamp) not in (int, float) or
                not math.isfinite(stamp) or not 0 <= now - stamp < 120):
            return {}
        result = {}
        for device in data.get('devices', []):
            key = device.get('id')
            if not key or not device.get('connected'):
                continue
            if key not in self.ids:
                self.ids[key] = self.next_id
                self.next_id += 1
            result[self.ids[key]] = device
        return result


def tooltip(device):
    kinds = {'mouse': 'Мышь', 'headset': 'Наушники', 'keyboard': 'Клавиатура', 'gamepad': 'Геймпад'}
    level = device.get('battery')
    value = f'{level}%' if type(level) is int else 'нет данных'
    return f"{kinds.get(device.get('kind'), 'Устройство')} · {device.get('name', '')}: {value}"[:127]


def details(device):
    lines = [tooltip(device), 'Подключено' if device.get('connected') else 'Отключено']
    if device.get('asleep'):
        lines.append('Спит · последнее известное значение')
    elif device.get('awaitingReport'):
        lines.append('Ожидание нового отчёта')
    elif device.get('full'):
        lines.append('Полностью заряжено')
    elif device.get('charging'):
        lines.append('Зарядка / питание USB')
    elif device.get('chargingKnown') is None:
        lines.append('Состояние зарядки не сообщается')
    else:
        lines.append('Работа от батареи')
    if device.get('transport'):
        lines.append(str(device['transport']))
    history = device.get('history') or {}
    for key, label in [('remainingHours', 'До разряда'), ('toFullHours', 'До полного заряда')]:
        hours = history.get(key)
        if type(hours) in (int, float) and math.isfinite(hours) and hours >= 0:
            minutes = round(hours * 60)
            lines.append(f'{label}: ≈ {minutes // 60} ч {minutes % 60} мин')
    return '\n'.join(lines)


def strip_left(left, right, width, position):
    return left + max(0, min(position, right - left - width))