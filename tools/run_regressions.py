#!/usr/bin/env python3
"""Run every Python test module in isolation; never use an optical drive.

Keeps Qt object lifetimes and a failed module from hiding subsequent results.
JSON and raw logs preserve failures, skips, crashes and timeouts independently.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--timeout', type=int, default=180)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, PYTHONPATH=str(root), OPENBDAUTH_FAKE_BURNER='1', QT_QPA_PLATFORM='offscreen')
    results = []
    inventory = []
    for name in subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0'):
        if not name:
            continue
        p = root / name
        raw = p.read_bytes()
        if p.suffix == '.py':
            ast.parse(raw, filename=name)
        inventory.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    (out / 'source-inventory.json').write_text(json.dumps(inventory, indent=2))
    for path in sorted((root / 'tests').glob('test_*.py')):
        begin = time.monotonic()
        log = out / (path.stem + '.txt')
        with log.open('w') as stream:
            try:
                result = subprocess.run([sys.executable, '-m', 'unittest', 'tests.' + path.stem, '-v'], cwd=root, env=env,
                                        stdout=stream, stderr=subprocess.STDOUT, timeout=args.timeout)
                status = result.returncode
            except subprocess.TimeoutExpired:
                status = 'timeout'
        text = log.read_text(errors='replace')
        count = re.search(r'Ran (\d+) tests?', text)
        skipped = re.search(r'skipped=(\d+)', text)
        failures = re.search(r'failures=(\d+)', text)
        errors = re.search(r'errors=(\d+)', text)
        row = dict(module=path.stem, status=status, tests=int(count[1]) if count else None,
                   skipped=int(skipped[1]) if skipped else 0, failures=int(failures[1]) if failures else 0,
                   errors=int(errors[1]) if errors else 0, seconds=round(time.monotonic() - begin, 3))
        results.append(row)
        print(json.dumps(row), flush=True)
        (out / 'results.json').write_text(json.dumps(results, indent=2))
    return int(any(r['status'] != 0 for r in results))


if __name__ == '__main__':
    sys.exit(main())
