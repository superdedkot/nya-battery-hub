"""Run the packaged adapter, not the workspace copy."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

root = Path(__file__).resolve().parents[1]
bundle = root / 'nya-akum-0.1.0-windows-x64.astraplugin'
with tempfile.TemporaryDirectory(prefix='nya-akum-') as directory:
    with zipfile.ZipFile(bundle) as archive:
        archive.extractall(directory)
        assert 'src/native/batteryhub-json.exe' in archive.namelist()
        assert 'src/native/batteryhub-source.tar' in archive.namelist()
        assert 'LICENSE' in archive.namelist()
    result = subprocess.run([sys.executable, '-c',
        'import json; from src.devices import scan; print(json.dumps(scan(), ensure_ascii=True))'],
        cwd=directory, capture_output=True, timeout=100)
    report = dict(exit=result.returncode, stdout=result.stdout.decode('utf-8', errors='replace'),
                  stderr=result.stderr.decode('utf-8', errors='replace'))
    (root / 'bundle-probe.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    sys.exit(result.returncode)