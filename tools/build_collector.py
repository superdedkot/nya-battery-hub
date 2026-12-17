"""Build pinned upstream without changing its source; save results despite shell issues."""
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'third_party' / 'Wireless-Device-Battery-Monitor'
status = ROOT / 'collector-build.json'
try:
    with (ROOT / 'collector-build.log').open('wb') as log:
        result = subprocess.run(['cargo', 'build', '--locked', '--release', '--bin', 'batteryhub-json'],
                                cwd=UPSTREAM, stdout=log, stderr=subprocess.STDOUT, timeout=1200)
    if result.returncode:
        raise RuntimeError(f'cargo build exited {result.returncode}; see collector-build.log')
    (ROOT / 'src/native').mkdir(exist_ok=True)
    shutil.copy2(UPSTREAM / 'target/release/batteryhub-json.exe', ROOT / 'src/native/batteryhub-json.exe')
    shutil.copy2(UPSTREAM / 'LICENSE', ROOT / 'LICENSE')
    source_archive = ROOT / 'src/native/batteryhub-source.tar'
    subprocess.run(['git', 'archive', '--format=tar', '-o', str(source_archive),
                    '64b34d0edbbde8bab4440e606ced49ee2c56f811'], cwd=UPSTREAM, check=True)
    result = subprocess.run([str(ROOT / 'src/native/batteryhub-json.exe')], capture_output=True, timeout=90)
    (ROOT / 'batteryhub-live.json').write_bytes(result.stdout)
    (ROOT / 'batteryhub-live-error.log').write_bytes(result.stderr)
    data = json.loads(result.stdout.decode('utf-8-sig')) if result.returncode == 0 else None
    status.write_text(json.dumps(dict(build=True, probeExit=result.returncode, devices=data), indent=2), encoding='utf-8')
except Exception as exc:
    status.write_text(json.dumps(dict(error=str(exc)), indent=2), encoding='utf-8')