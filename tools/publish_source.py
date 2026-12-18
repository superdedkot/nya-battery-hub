"""Publish reviewed source only; deliberately does not create release tags."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
commands = [
    ['git', 'diff', '--cached', '--check'],
    ['git', 'commit', '-m', 'Initial public source: Nya Battery Hub 0.1.0'],
    ['git', 'remote', 'add', 'origin', 'https://github.com/superdedkot/nya-battery-hub.git'],
    ['git', 'push', '-u', 'origin', 'main'],
]
with (root / 'publish-source.log').open('w', encoding='utf-8') as log:
    for command in commands:
        result = subprocess.run(command, cwd=root, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', timeout=180)
        log.write(str(command) + '\n' + result.stdout + '\n')
        log.flush()
        if result.returncode:
            raise SystemExit(result.returncode)