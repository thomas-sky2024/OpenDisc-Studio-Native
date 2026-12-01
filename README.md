# OpenDisc Studio Native

**Native 0.4.8 development — macOS / Apple Silicon authoring workstation**

GPL-3.0 derivative of [OpenBDAuth](https://github.com/ZClassified/OpenBDAuth), based on a snapshot of **OpenBDAuth 1.36.0** (the last GPL-3.0 release; starting with OpenBDAuth 1.40.0, upstream is licensed under Apache-2.0 with the Commons Clause, so code from 1.40.0+ is not merged into this GPL-3.0 repository).

The SwiftUI/AppKit frontend calls the retained Python authoring engine via a local CLI bridge. The original OpenBDAuth documentation is preserved in [README.upstream.md](README.upstream.md), [German README](README.de.md) and [CHANGELOG.md](CHANGELOG.md). See [LICENSE](LICENSE) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). This is an independent fork/snapshot, not an official upstream release; please report native macOS frontend issues here and upstream engine issues against the original project where appropriate.

## Start here

- [Developer handoff / roadmap](docs/NATIVE_HANDOFF.md) — current state, priorities, acceptance criteria.
- [AGENTS.md](AGENTS.md) — instructions for Codex and other coding agents.
- [Native README](Native/README.md) — current implementation and limitations.
- [Visual menu guide](docs/MENU_AUTHORING.md) — native wizard, five layouts and five styles.
- [Script menu specification](script_menu/AGENTS.md) and [Vietnamese S guide](SCRIPT_MENU_VI.md) — HTML/CSS/YAML menu workflow.

## Local development on macOS

Requires macOS 14+ and a selected Apple Swift/Xcode SDK, Python 3.10+ (3.12 recommended), FFmpeg/FFprobe, and tsMuxeR for actual Blu-ray multiplexing. Chromium is needed for script menu builds. No binaries or Python environment are included in the repository. On the existing development Mac, an existing S-compatible Python environment may be reused.

From the repository root:

```bash
xcode-select -p
swift --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r script_menu/requirements.txt
.venv/bin/python -m playwright install chromium
# If needed, install FFmpeg with Homebrew and tsMuxeR using the existing tool installer:
# .venv/bin/python tools/fetch_tools.py macos
export OPENDISC_BACKEND="$PWD"
export OPENDISC_PYTHON="$PWD/.venv/bin/python"
export OPENBDAUTH_FAKE_BURNER=1
PYTHONPATH=. "$OPENDISC_PYTHON" tests/test_native_bridge.py -v
PYTHONPATH=. "$OPENDISC_PYTHON" tests/test_native_n2.py -v
cd Native
swift test
swift run OpenDiscNative
```

For the existing Mac environment, replace the `OPENDISC_PYTHON` value with `$HOME/Downloads/Bluray-burn/OpenDisc-Studio-M1A/.venv/bin/python` and skip new environment setup if its dependencies are already installed. Set the backend root and Python executable in Settings if launching from Finder. Local packaging scripts are `Native/build-macos.sh --standalone` and `Native/build-dmg.sh`. Standalone packaging includes the Python CLI runtime, tools and Chromium; it is ad-hoc signed and is not a notarized distribution. See Native/README.md for build dependencies.

## Workflow

Import pre-encoded Blu-ray-compatible media (raw AVC or explicit container stream copy), create a menu using the visual wizard or HTML/CSS/YAML, validate and simulate it, then export ISO/BDMV. Audio CD masters are BIN/CUE or WAV/CUE. Open Burning Suite is a separate external burning application, not a dependency or integrated engine. No automatic main-media transcoding. Legacy Python GUI is retained as reference (`python main.py`, fake burner recommended for development).

## Status

The native app now builds against the real Apple SDK and supports non-destructive title editing/history, an AppKit source editor and source-preserving menu canvas, AVFoundation preview, differential-tested Swift CD mastering, a cancellable job queue and a relocatable backend bundle. N1–N9 progress and exact evidence are recorded in [docs/NATIVE_AUDIT.md](docs/NATIVE_AUDIT.md); remaining items are explicitly listed in [docs/NATIVE_HANDOFF.md](docs/NATIVE_HANDOFF.md).

The Python S authoring engine remains the reference for BDMV, UDF/ISO and HDMV. The initial Swift HDMV/PGS RLE module is byte-equivalent in tested fixtures. BD-J runtime, UHD authoring, full Swift binary-engine migration, distribution notarization and physical disc playback certification remain outstanding. MCP is intentionally deferred.
