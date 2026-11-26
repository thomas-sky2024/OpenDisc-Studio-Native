#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $(uname -s) != Darwin ]]; then echo 'Requires macOS SDK and Swift toolchain.' >&2; exit 1; fi
xcrun --sdk macosx --show-sdk-path >/dev/null
swift test
swift build -c release
BIN="$(swift build -c release --show-bin-path)/OpenDiscNative"
DEST="$PWD/dist/OpenDisc Studio Native.app"
mkdir -p "$PWD/dist"
if [[ -e "$DEST" ]]; then echo "Move existing app first: $DEST" >&2; exit 1; fi
STAGE=$(mktemp -d "$PWD/dist/.native-build.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
APP="$STAGE/OpenDisc Studio Native.app"
mkdir -p "$APP/Contents/MacOS"
cp "$BIN" "$APP/Contents/MacOS/OpenDiscNative"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>OpenDiscNative</string>
<key>CFBundleIdentifier</key><string>org.opendisc.studio.native.dev</string>
<key>CFBundleName</key><string>OpenDisc Studio Native</string>
<key>CFBundleDisplayName</key><string>OpenDisc Studio Native</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.2</string>
<key>CFBundleVersion</key><string>2</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint "$APP/Contents/Info.plist"
codesign --force --sign - "$APP"
mv "$APP" "$DEST"
echo "Built: $DEST"
file "$DEST/Contents/MacOS/OpenDiscNative"
