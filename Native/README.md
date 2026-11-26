# OpenDisc Studio Native N2+ (development clone)
GPL-3.0. Separate clone of N1/S. Existing Python authoring/mux/ISO/CD engine retained. No MCP, physical burning or automatic main-media transcoding.

## Install and run on macOS
Requires macOS 14+ and selected Xcode/Swift SDK, existing S Python environment, FFmpeg/FFprobe, tsMuxeR and Chromium for menu build. Extract as `~/Downloads/Bluray-burn/OpenDisc-Studio-Native-N2`. Keep N1 and S intact. Set OPENDISC_BACKEND to the new root and OPENDISC_PYTHON to the existing executable, or choose them in Settings. From root run `cd Native && swift test && swift run OpenDiscNative`. GUI requires Apple SDK; Linux tests only cover StudioCore.

## Project creation (N1 correction)
- New Empty: saves a new .bdproj without a video. Add an AVC title later.
- Import AVC: raw .264/.h264/.avc; each selected file is one title.
- Import Containers: explicit FFmpeg stream copy for MP4/MOV/MKV/M2TS/TS/M4V, exactly one AVC video stream, compatible AC-3/E-AC-3/DTS/PCM and PGS/SRT when supported. No encoder invoked; H.264 Annex B conversion changes framing. Container metadata such as chapters is not imported. Obvious stream start offsets and inconsistent frame rates block import; elementary stream extraction cannot guarantee all timing/HD audio constraints. No unsupported audio/subtitle stream is silently dropped. AAC and HEVC are rejected; prepare compliant streams externally. Imported elementary media is in a sibling `*-Media-*` folder; keep it with the project. Original media never overwritten. Failed import removes derived media created by that attempt.
- Project opens automatically after successful creation. Inspector can rename a title, append compatible audio/subtitle, add a chapter timestamp or append a raw AVC title. Each edit requires saving a new project copy, not overwriting source. Chapter syntax is checked but full duration bounds require authoring validation. No reorder/delete/undo or graph editor yet.

## Native workspaces
- Script Menu: edit HTML/CSS/YAML; validate manifest, build, test compiled project, verify assets; optional WebKit draft preview of inline HTML only (not Jinja expansion or external CSS/assets). JS disabled, restrictive CSP, navigation delegate. Use trusted sources; not a complete OS sandbox. Chromium compiled preview remains authoritative. Inspect button geometry/action on compiled page PNG (main/pop-up) from menu-model.json. No Metal or visual editing.
- Project: AVFoundation/AVKit local file preview where supported. Raw AVC, MKV, HD audio etc may not play. This is not Blu-ray playback/validation.
- Audio CD: native streaming RIFF PCM waveform and sample/sector count; Python M4 still validates and writes BIN/CUE/WAV/CUE. Track trim/gap editor remains S.
- Mastering: existing Python S export/verify; extra native CryptoKit SHA-256 for a selected file (not full mastering validation). Jobs serial, background, no queue or cancellation. Do not close app during processing or edit media while building.
- Settings: separate backend preference key from N1. Existing Python executable preference retained.

## Development bundle
`bash Native/build-macos.sh` builds an ad-hoc signed .app locally; `bash Native/build-dmg.sh` wraps it in a developer DMG. Neither is self-contained: source and Python remain required. No distribution signing/notarization, no prebuilt macOS binaries included. Scripts syntax checked on Linux only.

## Verification and remaining milestones
N1 fixed and tested with real synthetic AVC+AC3 MP4; N2 partial (media import/inspector); N3 partial (draft WebKit, validation, compiled preview); N4 read-only bounds inspector only; N5 local AVKit preview source, not GPU benchmarked; N6 Swift PCM parser and waveform, not a native export engine; N7 native file hash source, no native queue/ISO builder; N8 unchanged Python HDMV, no BD-J; N9 developer .app/DMG scripts only. 7 Swift XCTest and 11 Python bridge/import tests pass in Linux. GUI source parses for macOS target but not type-checked, built or run with macOS SDK; native Apple-only APIs and DMG remain unverified. No physical disc or complete Blu-ray playback validation. Full S regression not rerun. See test files for actual assertions.
