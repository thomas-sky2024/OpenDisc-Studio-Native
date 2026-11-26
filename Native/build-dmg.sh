#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ $(uname -s) == Darwin ]] || { echo 'Requires macOS'; exit 1; }
APP="$PWD/dist/OpenDisc Studio Native.app"
[[ -d "$APP" ]] || { echo 'Run build-macos.sh first'; exit 1; }
DEST="$PWD/dist/OpenDisc Studio Native N2-dev.dmg"
[[ ! -e "$DEST" ]] || { echo 'Existing DMG will not be overwritten'; exit 1; }
STAGE=$(mktemp -d "$PWD/dist/.dmg-stage.XXXXXX")
trap 'rm -rf "$STAGE"' EXIT
ditto "$APP" "$STAGE/OpenDisc Studio Native.app"
printf '%s\n' 'Developer preview: requires the separate N2 source tree and existing Python environment. Not notarized or self-contained.' > "$STAGE/README.txt"
hdiutil create -srcfolder "$STAGE" -volname 'OpenDisc Studio Native Dev' -format UDZO "$DEST"
hdiutil verify "$DEST"
