#!/usr/bin/env python3
"""Read-only media preflight for an existing .bdproj; run from repository root."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.disc_model import load_disc_project
from core.media_preflight import scan_project, report_lines


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('project')
    p.add_argument('--lang', choices=['en', 'de'], default='en')
    args = p.parse_args()
    try:
        project = load_disc_project(args.project)
        from core.professional_media import project_reports
        reports = list(project_reports(project))
        for report in reports:
            print(report.text())
        findings = scan_project(project)
        for line in report_lines(findings, args.lang):
            print(line)
        return 1 if any(f.level == 'error' for f in findings) or any(r.blocked for r in reports) else 0
    except Exception as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
