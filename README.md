# OpenDisc Studio Native

**N2+ development snapshot — macOS / Apple Silicon authoring workstation**

GPL-3.0 derivative of OpenBDAuth. The SwiftUI/AppKit frontend calls the retained Python S authoring engine via a local CLI bridge. The original OpenBDAuth documentation is preserved in [README.upstream.md](README.upstream.md), [German README](README.de.md) and [CHANGELOG.md](CHANGELOG.md). See [LICENSE](LICENSE) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). This is an independent source snapshot, not the upstream Git history or an official upstream release.

## Start here

- [Developer handoff / roadmap](docs/NATIVE_HANDOFF.md) — current state, priorities, acceptance criteria.
- [AGENTS.md](AGENTS.md) — instructions for Codex and other coding agents.
- [Native README](Native/README.md) — current implementation and limitations.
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

For the existing Mac environment, replace the `OPENDISC_PYTHON` value with `$HOME/Downloads/Bluray-burn/OpenDisc-Studio-M1A/.venv/bin/python` and skip new environment setup if its dependencies are already installed. Set the backend root and Python executable in Settings if launching from Finder. Local `.app`/`.dmg` scripts are `Native/build-macos.sh` and `Native/build-dmg.sh`; they are development packaging, not standalone/notarized distribution.

## Workflow

Import pre-encoded Blu-ray-compatible media (raw AVC or explicit container stream copy), create a menu from HTML/CSS/YAML, validate and simulate it, then export ISO/BDMV. Audio CD masters are BIN/CUE or WAV/CUE. Open Burning Suite is a separate external burning application, not a dependency or integrated engine. No automatic main-media transcoding. Legacy Python GUI is retained as reference (`python main.py`, fake burner recommended for development).

## Status

N2+ is a partial native migration. SwiftUI/AppKit/WebKit/AVKit code needs macOS SDK validation. No Metal editor, complete native CD/ISO/HDMV engine, BD-J runtime, UHD authoring, or self-contained distribution yet. MCP is intentionally deferred. Do not mistake BDMV simulation or checksum verification for physical disc playback certification.
