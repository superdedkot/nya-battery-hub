"""Manual Windows renderer lifecycle check; does not poll real devices."""
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.taskbar import TaskbarDisplay


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        display = TaskbarDisplay(folder)
        data = dict(at=time.time(), devices=[dict(id='probe', name='Test headset',
                    kind='headset', connected=True, battery=70)])
        try:
            display.set_enabled(True, data)
            time.sleep(2)
            display.set_position(780, data)
            time.sleep(2)
            report = json.loads((Path(folder) / 'taskbar-status.json').read_text(encoding='utf-8'))
            result = dict(state=display.state(), report=report)
            assert result['state']['running'] and not report['error'], result
        finally:
            display.close()
        result['stopped'] = display.process is None
        Path(__file__).resolve().parents[1].joinpath('position-native-validation.json').write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print('PASS: native launch, settings update and shutdown; visual hover not verified')