#!/usr/bin/env python3
"""Read-only mount, signature, architecture and payload checks for the developer DMG."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import tempfile


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path); parser.add_argument('original_app', type=Path); parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args(); image = args.image.resolve(); original = args.original_app.resolve()
    subprocess.run(['hdiutil', 'verify', str(image)], check=True)
    with tempfile.TemporaryDirectory(prefix='opendisc-dmg-readback-') as folder:
        mount = Path(folder) / 'mounted'; mount.mkdir()
        attached = False
        try:
            subprocess.run(['hdiutil', 'attach', '-readonly', '-nobrowse', '-mountpoint', str(mount), str(image)], check=True)
            attached = True
            app = mount / 'OpenDisc Studio Native.app'
            subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
            with (app / 'Contents/Info.plist').open('rb') as stream: info = plistlib.load(stream)
            assert info['CFBundleIdentifier'] == 'org.opendisc.studio.native'
            binary = app / 'Contents/MacOS/OpenDiscNative'
            arch = subprocess.check_output(['lipo', '-archs', str(binary)], text=True).strip(); assert arch == 'arm64'
            assert digest(binary) == digest(original / 'Contents/MacOS/OpenDiscNative')
            assert (app / 'Contents/Resources/Backend/runtime.json').is_file()
            assert (app / 'Contents/Resources/Licenses/native-runtime-inventory.json').is_file()
            assert (app / 'Contents/Resources/Corresponding-Source.zip').is_file()
            assert (mount / 'Applications').is_symlink() and (mount / 'Applications').readlink() == Path('/Applications')
            result = dict(image=image.name, bytes=image.stat().st_size, sha256=digest(image), app_version=info['CFBundleShortVersionString'],
                          architecture=arch, signature='ad-hoc; deep/strict verified after read-only mount', payload_matches=True)
            args.report.parent.mkdir(parents=True, exist_ok=True); args.report.write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps(result, indent=2))
        finally:
            if attached: subprocess.run(['hdiutil', 'detach', str(mount)], check=True)


if __name__ == '__main__': main()
