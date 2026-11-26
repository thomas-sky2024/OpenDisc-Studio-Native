#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ $(uname -s) == Darwin ]] || { echo 'Requires macOS'; exit 1; }
OUT="${OPENDISC_DIST:-$PWD/dist}"
APP="$OUT/OpenDisc Studio Native.app"
[[ -d "$APP" ]] || { echo 'Run build-macos.sh first'; exit 1; }
VERSION=$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$APP/Contents/Info.plist")
DEST="$OUT/OpenDisc Studio Native ${VERSION}-arm64.dmg"
[[ ! -e "$DEST" ]] || { echo 'Existing DMG will not be overwritten'; exit 1; }
STAGE=$(mktemp -d "$OUT/.dmg-stage.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
ditto "$APP" "$STAGE/OpenDisc Studio Native.app"
ln -s /Applications "$STAGE/Applications"
if [[ -f "$APP/Contents/Resources/Backend/runtime.json" ]]; then
  printf '%s\n' "OpenDisc Studio Native ${VERSION} · Apple Silicon. Drag the app to Applications." 'Includes the local Python S backend, tools and Chromium. Ad-hoc signed developer build; not notarized.' 'GPL license texts, dependency inventory and corresponding source are in the app Contents/Resources folder.' > "$STAGE/README.txt"
else
  printf '%s\n' 'Developer frontend: requires the separate source checkout and Python environment. Not notarized.' > "$STAGE/README.txt"
fi
codesign --verify --deep --strict "$APP"
hdiutil create -srcfolder "$STAGE" -volname 'OpenDisc Studio Native' -format UDZO "$DEST"
hdiutil verify "$DEST"
