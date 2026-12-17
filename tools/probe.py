import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.devices import scan
try:
    data = scan()
except Exception as exc:
    data = {'error': str(exc)}
Path(__file__).resolve().parents[1].joinpath('live-probe.json').write_text(
    json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')