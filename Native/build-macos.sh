#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
MODE="${1:---standalone}"
[[ "$MODE" == --standalone || "$MODE" == --developer ]] || { echo 'Use --standalone or --developer' >&2; exit 1; }
if [[ $(uname -s) != Darwin ]]; then echo 'Requires macOS SDK and Swift toolchain.' >&2; exit 1; fi
xcrun --sdk macosx --show-sdk-path >/dev/null
swift test
swift build -c release
BIN="$(swift build -c release --show-bin-path)/OpenDiscNative"
OUT="${OPENDISC_DIST:-$PWD/dist}"
DEST="$OUT/OpenDisc Studio Native.app"
mkdir -p "$OUT"
if [[ -e "$DEST" ]]; then echo "Move existing app first: $DEST" >&2; exit 1; fi
STAGE=$(mktemp -d "$OUT/.native-build.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
APP="$STAGE/OpenDisc Studio Native.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/OpenDiscNative"
cp "$(dirname "$BIN")/StudioNativeCLI" "$APP/Contents/MacOS/StudioNativeCLI"
ICONSET="$STAGE/OpenDisc.iconset"
mkdir "$ICONSET"
for SIZE in 16 32 128 256 512; do
  sips -z "$SIZE" "$SIZE" "$ROOT/assets/icon/openbdauth_1024.png" --out "$ICONSET/icon_${SIZE}x${SIZE}.png" >/dev/null
  DOUBLE=$((SIZE * 2))
  sips -z "$DOUBLE" "$DOUBLE" "$ROOT/assets/icon/openbdauth_1024.png" --out "$ICONSET/icon_${SIZE}x${SIZE}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/OpenDisc.icns"
if [[ "$MODE" == --standalone ]]; then
  PYTHON="${OPENDISC_PACKAGE_PYTHON:-$ROOT/.venv/bin/python}"
  BROWSER="${OPENDISC_CHROMIUM_DIRECTORY:-}"
  if [[ -z "$BROWSER" ]]; then
    BROWSER=$(cd "$ROOT" && "$PYTHON" -c 'from pathlib import Path; p=sorted(Path(".cache/browsers").glob("chromium_headless_shell-*/chrome-headless-shell-mac-arm64"),key=lambda x:int(x.parent.name.rsplit("-",1)[1])); print(p[-1].resolve() if p else "")' </dev/null)
  fi
  [[ -n "$BROWSER" ]] || { echo 'Install Playwright Chromium into .cache/browsers first.' >&2; exit 1; }
  "$PYTHON" "$PWD/package-backend.py" "$APP/Contents/Resources/Backend" --chromium "$BROWSER"
else
  cp "$ROOT/LICENSE" "$APP/Contents/Resources/LICENSE"
  cp "$ROOT/THIRD_PARTY_LICENSES.md" "$APP/Contents/Resources/THIRD_PARTY_LICENSES.md"
fi
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>OpenDiscNative</string>
<key>CFBundleIdentifier</key><string>org.opendisc.studio.native</string>
<key>CFBundleName</key><string>OpenDisc Studio Native</string>
<key>CFBundleDisplayName</key><string>OpenDisc Studio Native</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.4.8</string>
<key>CFBundleVersion</key><string>20</string>
<key>CFBundleIconFile</key><string>OpenDisc.icns</string>
<key>NSHumanReadableCopyright</key><string>GPL-3.0. OpenBDAuth contributors and OpenDisc Studio Native contributors.</string>
<key>CFBundleDocumentTypes</key><array>
<dict><key>CFBundleTypeName</key><string>OpenDisc Blu-ray Project</string><key>CFBundleTypeRole</key><string>Editor</string><key>LSItemContentTypes</key><array><string>org.opendisc.project.bdproj</string></array></dict>
<dict><key>CFBundleTypeName</key><string>OpenDisc Audio CD Project</string><key>CFBundleTypeRole</key><string>Editor</string><key>LSItemContentTypes</key><array><string>org.opendisc.project.cdproj</string></array></dict>
</array>
<key>UTExportedTypeDeclarations</key><array>
<dict><key>UTTypeIdentifier</key><string>org.opendisc.project.bdproj</string><key>UTTypeConformsTo</key><array><string>public.json</string></array><key>UTTypeTagSpecification</key><dict><key>public.filename-extension</key><array><string>bdproj</string></array></dict></dict>
<dict><key>UTTypeIdentifier</key><string>org.opendisc.project.cdproj</string><key>UTTypeConformsTo</key><array><string>public.json</string></array><key>UTTypeTagSpecification</key><dict><key>public.filename-extension</key><array><string>cdproj</string></array></dict></dict>
</array>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint "$APP/Contents/Info.plist"
"${OPENDISC_PACKAGE_PYTHON:-$ROOT/.venv/bin/python}" "$PWD/sign-bundle.py" "$APP"
mv "$APP" "$DEST"
echo "Built: $DEST"
file "$DEST/Contents/MacOS/OpenDiscNative"
