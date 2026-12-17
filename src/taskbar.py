"""Own only the optional left-taskbar renderer subprocess; never collect HID twice."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


class TaskbarDisplay:
    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'Nya Battery Hub'
        self.process = None
        self.error = ''
        self.enabled = False
        self.position = 1000
        self.cache = self.folder / 'taskbar-snapshot.json'
        self.settings = self.folder / 'taskbar-settings.json'
        try:
            saved = json.loads(self.settings.read_text(encoding='utf-8'))
            self.enabled = saved.get('enabled') is True
            if type(saved.get('position')) is int:
                self.position = max(0, min(8000, saved['position']))
        except (OSError, ValueError, AttributeError):
            pass

    def publish(self, data):
        self.folder.mkdir(parents=True, exist_ok=True)
        temp = self.cache.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(data, heartbeat=time.time()), ensure_ascii=False), encoding='utf-8')
        temp.replace(self.cache)

    def start(self):
        if self.process and self.process.poll() is None:
            return
        executable = Path(sys.executable)
        windowless = executable.with_name('pythonw.exe')
        self.process = subprocess.Popen(
            [str(windowless if windowless.exists() else executable),
             str(Path(__file__).with_name('tray_renderer.py')), str(self.cache), str(os.getpid())],
            cwd=str(Path(__file__).resolve().parent.parent),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

    def state(self):
        running = self.process is not None and self.process.poll() is None
        if self.enabled and self.process and not running and not self.error:
            self.error = 'Отображение Windows остановлено. Выключите и включите переключатель для повторного запуска.'
        status = self.folder / 'taskbar-status.json'
        try:
            report = json.loads(status.read_text(encoding='utf-8'))
            if self.process and report.get('pid') == self.process.pid:
                self.error = report.get('error', '')
        except (OSError, ValueError, AttributeError):
            pass
        return dict(enabled=self.enabled, running=running, position=self.position, statusError=self.error)

    def set_position(self, position, data):
        if type(position) is not int or not 0 <= position <= 8000:
            raise ValueError('Позиция должна быть целым числом от 0 до 8000')
        self.position = position
        self.publish(data)
        self.settings.write_text(json.dumps(dict(enabled=self.enabled, position=position)), encoding='utf-8')
        return self.state()

    def set_enabled(self, enabled, data, position=None):
        if type(enabled) is not bool:
            raise ValueError('Укажите true или false')
        if position is not None:
            if type(position) is not int or not 0 <= position <= 8000:
                raise ValueError('Позиция должна быть целым числом от 0 до 8000')
            self.position = position
        self.enabled = enabled
        self.error = ''
        try:
            self.publish(data)
            self.settings.write_text(json.dumps(dict(enabled=enabled, position=self.position)), encoding='utf-8')
            if enabled:
                self.start()
            else:
                self.close()
        except (OSError, ValueError) as exc:
            self.error = str(exc)
        return self.state()

    def close(self):
        if self.process and self.process.poll() is None:
            # Dedicated process owned by this instance, not another BatteryHub.
            try:
                (self.folder / f'tray-stop-{self.process.pid}').touch()
                self.process.wait(timeout=4)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                self.process.wait(timeout=4)
        self.process = None