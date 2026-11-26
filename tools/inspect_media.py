#!/usr/bin/env python3
"""Read-only single-file inspection; exit 1 if blocked for authoring."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.professional_media import PROFILES, inspect_file
from core.media_import import classify_file

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file')
    p.add_argument('--profile', choices=PROFILES, default='bd-hd')
    p.add_argument('--kind', choices=['video','audio','subtitle','mvc'])
    args=p.parse_args()
    kind=args.kind or (None if Path(args.file).suffix.lower()=='.mp4' else classify_file(args.file))
    report=inspect_file(args.file,args.profile,kind)
    print(report.text())
    return int(report.blocked)

if __name__=='__main__':
    sys.exit(main())
