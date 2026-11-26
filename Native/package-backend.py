#!/usr/bin/env python3
"""Bundle a relocatable, local-only Python CLI backend and its license inventory."""
import argparse
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--chromium', type=Path, required=True, help='Playwright headless shell directory')
    args = parser.parse_args()
    dest = args.destination.resolve()
    if dest.exists(): raise ValueError('Backend destination must be new')
    browser = args.chromium.resolve()
    if not (browser / 'chrome-headless-shell').is_file() or not (browser / 'LICENSE.headless_shell').is_file():
        raise ValueError('Expected official Playwright Chromium headless shell and license')
    cache = ROOT / '.cache/native-backend'; cache.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(cache / 'config'))
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir', '--console', '--name', 'OpenDiscBackend',
               '--distpath', str(cache / 'dist'), '--workpath', str(cache / 'build'), '--specpath', str(cache), '--paths', str(ROOT),
               '--collect-submodules', 'core', '--collect-submodules', 'modules', '--collect-submodules', 'mvctools',
               '--collect-all', 'playwright', '--add-data', str(ROOT / 'assets') + ':assets',
               '--exclude-module', 'PySide6', '--exclude-module', 'comtypes', '--exclude-module', 'tkinter',
               '--exclude-module', 'numpy', '--exclude-module', 'matplotlib', '--exclude-module', 'pytest',
               '--hidden-import', 'tools.visual_menu_check']
    packages = ['Pillow', 'playwright', 'Jinja2', 'PyYAML', 'jsonschema', 'beautifulsoup4', 'greenlet', 'attrs',
                'referencing', 'rpds-py', 'jsonschema-specifications', 'MarkupSafe', 'soupsieve', 'typing_extensions']
    for name in packages: command += ['--copy-metadata', name]
    command.append(str(ROOT / 'tools/native_job.py'))
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    dest.mkdir(parents=True)
    for name in ['core', 'modules', 'mvctools', 'script_menu', 'assets']:
        shutil.copytree(ROOT / name, dest / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'requirements.txt'))
    (dest / 'tools').mkdir()
    for name in ['native_job.py', 'native_bridge.py', 'runtime_diagnostics.py', 'inspect_media.py', 'script_menu.py',
                 'master_disc.py', 'audio_cd_master.py', 'visual_menu_check.py']:
        shutil.copy2(ROOT / 'tools' / name, dest / 'tools' / name)
    shutil.copytree(cache / 'dist/OpenDiscBackend', dest / '.runtime')
    shutil.copytree(browser, dest / '.browser')
    (dest / 'tools/macos').mkdir()
    for name in ['ffmpeg', 'ffprobe', 'tsMuxeR']:
        source = ROOT / 'tools/macos' / name
        subprocess.run(['lipo', '-verify_arch', 'arm64', str(source)], check=True)
        shutil.copy2(source, dest / 'tools/macos' / name)
    version = subprocess.check_output([str(dest / 'tools/macos/ffmpeg'), '-version'], text=True)
    if '--enable-nonfree' in version: raise ValueError('Non-redistributable FFmpeg build refused')
    shutil.copytree(ROOT / 'tools/macos/licenses', dest / 'tools/macos/licenses')
    (dest / 'tools/macos/licenses/ffmpeg-build.txt').write_text(version)
    paths = dict(python='.runtime/OpenDiscBackend', chromium='.browser/chrome-headless-shell')
    udf = next((p for p in [Path('/opt/homebrew/lib/libudfread.dylib'), Path('/usr/local/lib/libudfread.dylib')] if p.is_file()), None)
    if udf:
        (dest / '.libraries').mkdir(); shutil.copy2(udf.resolve(), dest / '.libraries/libudfread.dylib')
        paths['udfread'] = '.libraries/libudfread.dylib'
    (dest / 'runtime.json').write_text(json.dumps(paths, indent=2))
    licenses = dest.parent / 'Licenses'; licenses.mkdir()
    for name in ['LICENSE', 'THIRD_PARTY_LICENSES.md', 'README.upstream.md']:
        shutil.copy2(ROOT / name, licenses / name)
    shutil.copytree(ROOT / 'licenses', licenses / 'upstream')
    shutil.copy2(Path(sysconfig.get_path('stdlib')) / 'LICENSE.txt', licenses / 'Python-LICENSE.txt')
    inventory = []
    for name in packages + ['pyinstaller']:
        dist = metadata.distribution(name)
        row = dict(name=dist.metadata['Name'], version=dist.version,
                   license=dist.metadata.get('License-Expression') or dist.metadata.get('License') or 'See bundled license files',
                   urls=dist.metadata.get_all('Project-URL', []))
        inventory.append(row)
        folder = licenses / 'Python' / name; folder.mkdir(parents=True)
        for item in dist.files or []:
            if any(word in str(item).lower() for word in ('license', 'copying', 'notice', 'authors')):
                source = Path(dist.locate_file(item))
                if source.is_file():
                    relative = str(item).replace('../', '__/')
                    target = folder / relative; target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    # Dynamic libraries collected from Homebrew also retain their installed notices.
    homebrew = Path('/opt/homebrew/Cellar')
    if homebrew.is_dir():
        for formula in ['libudfread', 'openssl@3', 'libffi', 'xz', 'bzip2', 'zstd', 'zlib-ng']:
            folder = homebrew / formula
            for source in folder.glob('*/**/*'):
                if source.is_file() and source.name.lower().startswith(('license', 'copying', 'notice', 'authors')):
                    relative = source.relative_to(homebrew)
                    target = licenses / 'Homebrew' / relative; target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    (licenses / 'native-runtime-inventory.json').write_text(json.dumps(inventory, indent=2))
    # Exact application source, excluding ignored environments/media/builds.
    files = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    with zipfile.ZipFile(dest.parent / 'Corresponding-Source.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in filter(None, files): archive.write(ROOT / name, 'OpenDisc-Studio-Native/' + name)
    (licenses / 'NATIVE-RUNTIME.txt').write_text(
        'Native SwiftUI frontend and local Python S reference engine, GPL-3.0. Corresponding application source is beside this folder.\n'
        'Python dependencies retain their individual license texts and runtime inventory. Chromium notices are in Backend/.browser/LICENSE.headless_shell.\n'
        'FFmpeg/tsMuxeR notices and build configuration are in Backend/tools/macos/licenses. FFmpeg source: https://github.com/FFmpeg/FFmpeg/tree/n9.0.2 ; build scripts: https://git.martin-riedl.de/ffmpeg/build-script .\n'
        'tsMuxeR source: https://github.com/justdan96/tsMuxer/tree/2.7.0 . Chromium source: https://chromium.googlesource.com/chromium/src .\n'
        'Local developer bundle: ad-hoc signed, not notarized. No optical-drive integration or automatic main-media encoding.\n')
    print('Standalone backend:', dest)


if __name__ == '__main__': main()
