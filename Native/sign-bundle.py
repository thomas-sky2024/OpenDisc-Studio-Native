#!/usr/bin/env python3
"""Ad-hoc sign copied Mach-O dependencies before sealing the development app."""
from pathlib import Path
import subprocess
import sys

app = Path(sys.argv[1]).resolve()
magic = {b'\xcf\xfa\xed\xfe', b'\xfe\xed\xfa\xcf', b'\xce\xfa\xed\xfe', b'\xfe\xed\xfa\xce', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca', b'\xca\xfe\xba\xbf', b'\xbf\xba\xfe\xca'}
count = 0
for path in app.rglob('*'):
    if path.is_symlink() or not path.is_file(): continue
    with path.open('rb') as stream: header = stream.read(4)
    if header in magic:
        subprocess.run(['codesign', '--force', '--sign', '-', str(path)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        count += 1
for path in sorted((p for p in app.rglob('*') if p.is_dir() and not p.is_symlink() and p.suffix in ('.framework', '.app', '.xpc', '.bundle')), key=lambda p: len(p.parts), reverse=True):
    subprocess.run(['codesign', '--force', '--sign', '-', str(path)], check=True)
subprocess.run(['codesign', '--force', '--sign', '-', str(app)], check=True)
subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
print(f'Ad-hoc signed {count} Mach-O files and the app; distribution notarization not performed.')
