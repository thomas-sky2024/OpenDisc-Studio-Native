# Modified 2026-11-25 for local Milestone 1E (GPL-3.0).
"""Read-only CLI. Run from project root with PYTHONPATH=."""
import argparse
import json
from modules.burn import get_backend
from modules.burn.diagnostics import hardware_report, sha256_file, timestamp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', help='SHA-256 of a regular ISO/image file')
    parser.add_argument('--compare', help='Compare hash of a separately read-back regular image file (requires --iso)')
    parser.add_argument('--drives', action='store_true', help='Query drive and inserted disc without writing')
    args = parser.parse_args()
    if not (args.drives or args.iso) or (args.compare and not args.iso):
        parser.error('Use --drives and/or --iso; --compare requires --iso')
    out = {'timestamp_utc': timestamp()}
    code = 0
    try:
        if args.drives:
            backend = get_backend()
            if backend is None or backend.unavailable_reason():
                raise RuntimeError('Burn backend unavailable')
            out['backend'] = backend.name
            out['simulated'] = backend.name == 'fake'
            out['drives'] = [hardware_report(d, backend.media_info(d)) for d in backend.list_drives()]
        if args.iso:
            out['source_sha256'] = sha256_file(args.iso)
        if args.compare:
            out['readback_sha256'] = sha256_file(args.compare)
            out['identical'] = out['source_sha256'] == out['readback_sha256']
            code = 0 if out['identical'] else 2
    except Exception as exc:
        out['error'] = str(exc)
        code = 1
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
