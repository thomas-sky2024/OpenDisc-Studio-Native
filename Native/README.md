# OpenDisc Studio Native 0.3.1 (development)

SwiftUI + AppKit frontend for Apple Silicon, built and tested using the macOS 27.2 SDK. The retained Python S engine remains the authoring reference. Swift modules are introduced with differential tests. GPL-3.0; no MCP, physical burning UI or automatic main video/audio encoding.

## Build and run

From the repository root, install the declared Python dependencies and Playwright Chromium. For standalone packaging also install `Native/requirements-build.txt`.

```sh
.venv/bin/python -m pip install -r requirements.txt -r script_menu/requirements.txt -r Native/requirements-build.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/browsers" .venv/bin/python -m playwright install chromium
cd Native
swift test
swift run OpenDiscNative
```

The frontend locates the checkout and its `.venv` from the executable path. Explicit `OPENDISC_BACKEND` / `OPENDISC_PYTHON` override discovery; saved settings can select a separate reference checkout. The package declares macOS 14 as its minimum; actual testing in this session is macOS 27.2.1 arm64 only.

`bash Native/build-macos.sh --standalone` produces an app containing a frozen Python CLI runtime, S source/modules, FFmpeg/FFprobe, tsMuxeR, fonts and Chromium. `bash Native/build-dmg.sh` creates the disk image with an Applications link. Use `OPENDISC_DIST=/absolute/new/output` to build into a new directory. Existing apps/DMGs are never overwritten. `--developer` builds a frontend requiring the separate checkout. Bundle signing is ad-hoc; Developer ID distribution signing and notarization are not performed.

The standalone app includes `Licenses/native-runtime-inventory.json`, original notices and `Corresponding-Source.zip` under Contents/Resources. No Qt GUI is bundled; the complete reference GUI remains in the repository/source archive. Packaging copies all signed dependencies before sealing the app; runtime bytecode writes inside the signed bundle are disabled.

## Workspaces

- **Project:** New Empty, AVC elementary import, or explicit container stream copy. MP4/MOV/MKV/M2TS/TS/M4V must have one AVC video and compatible audio/subtitle streams. AAC/HEVC and timing ambiguities are rejected with advice. No unsupported track is silently dropped. Imported streams live beside the project in a Media folder. Originals remain unchanged.
- **Title inspector:** rename/reorder/delete titles, set first-play/end navigation, attach/reorder/remove audio and subtitle tracks, edit language, add/edit/remove chapters. Changes create private revision files. Undo/redo traverses those files; Save Copy writes a new `.bdproj`. Structural edits to compiled script menus are blocked; edit the original project and rebuild its script menu. Chapter duration bounds are checked when duration metadata exists; authoring preflight remains required.
- **Script Menu:** AppKit source editor with highlighting, find and text undo. Canonical Build + Test expands Jinja and local CSS/assets through Chromium, compiles and simulates HDMV. WebKit inline draft is explicitly limited. Canvas supports layer selection, source-raster states, title-safe guides, drag/size bounds and D-pad navigation. Apply to HTML appends/replaces a marked CSS geometry block in the source buffer; Save + Rebuild validates it. No generated PNG or compiled project is edited in place. Page actions navigate previews; title/stream actions are displayed, not full player emulation. CSS in a paginated template can affect every expansion of that template. External source changes block a save to prevent overwriting another editor's work.
- **Source playback:** AVFoundation/AVKit playable-file check, native transport/seek and actionable failure. Raw AVC and incompatible codecs require a separate compatible preview file. No preview conversion is performed. This is not Blu-ray navigation playback.
- **Audio CD:** album/track metadata, sample-frame trim, silent/recorded pregap, order, sector padding and streaming waveform. Swift exports BIN/CUE, WAV/CUE or both, with source hashes and staged publication; independent Python M4 readback is queued afterwards. PCM data and CUE match M4 in the tested cases. First pregap, minimum duration, capacity, metadata and source format gates remain enforced. CD-Text/subchannels and physical compatibility depend on the burner/player.
- **Mastering:** Python UDF/BDMV/ISO builder and independent UDF readback retained. Capacity/storage checks and safe staging remain authoritative. Queue captures the selected input/configuration. Native and Python jobs run serially, expose streamed logs, can be removed/cancelled, and continue after failures. TERM allows existing Python cleanup; unresponsive process groups are force-stopped after a grace period, so cleanup is best effort for a forced stop.

Close/quit protects unsaved menu, album and disc edits. Project revisions live in the temporary OpenDisc-Revisions directory; this is not reboot-proof recovery. Save a project copy for durable storage. Menu-source and CD-layout undo are text/system undo and explicit edits respectively; album-wide undo/history is not implemented.

## Validation

See [audit and evidence](../docs/NATIVE_AUDIT.md) for exact test counts, GUI observations, bundle smoke tests, benchmark method and remaining milestones. `Native/test-bundle.py` relocates the app and tests with a system-only PATH. `tools/run_regressions.py` runs every Python module independently and preserves raw logs, failures, skips and timeouts. `StudioNativeCLI` exposes differential-test commands for CD, menu navigation/source patches, PCM and HDMV/PGS RLE.

N8 remains partial: the Swift RLE codec is verified but the complete HDMV pipeline and UDF engine remain Python; BD-J/Xlet/BDJO and UHD are not implemented. Pop-up HDMV remains experimental until physical-player tests. No BDA/Red Book certification is claimed.
