"""Persist validation results independently of terminal shell integration."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
results = []
cli = r'C:\Users\temny\.cargo\bin\astra-plugin.exe'
commands = [
    ('unit-tests', [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v']),
    ('js-check', ['node', '--check', str(ROOT / 'ui/app.js')]),
    ('device-probe', [sys.executable, '-c', 'import json; from src.devices import scan; print(json.dumps(scan(), ensure_ascii=True, indent=2))']),
    ('check', [cli, 'check', str(ROOT), '--strict']),
    ('sdk-test', [cli, 'test', str(ROOT)]),
    ('build', [cli, 'build', str(ROOT)]),
]
for name, args in commands:
    try:
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env['PATH']
        result = subprocess.run(args, capture_output=True, timeout=180, env=env)
        (ROOT / (name + '.log')).write_bytes(result.stdout + result.stderr)
        results.append(dict(step=name, exit=result.returncode))
    except Exception as exc:
        results.append(dict(step=name, error=str(exc)))
    (ROOT / 'validation.json').write_text(json.dumps(results, indent=2), encoding='utf-8')