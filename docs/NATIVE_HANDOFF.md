# Native development handoff — 2026-11-26

## Baseline and guardrails

The `native-n2-baseline` Git tag represents the original 404-file Native N2 release snapshot. The original upstream Git history was not supplied; this repository starts from that snapshot. Previous Python S functionality and license/attribution files are preserved. No application source changes were made in the GitHub handoff commit.

- Target: professional macOS application, primarily Apple Silicon (user target macOS 27). SwiftUI + AppKit; use Apple frameworks and Metal when they offer measurable benefits.
- Hybrid bridge first; migrate backend modules individually after differential testing. Keep S as reference and preserve `.bdproj`, `.cdproj` and script-menu assets/schema compatibility.
- No automatic main video/audio transcoding; explicitly approved container demux uses stream copy, validates streams, never silently drops unsupported tracks. Menu assets may be rendered/encoded as required. Preserve originals. Never write or erase physical media in development/tests.
- Mastering exports ISO/BDMV or Audio CD BIN/CUE/WAV/CUE; external Open Burning Suite handles burning. No engine duplication or mandatory OBS dependency. No MCP until requested.
- Script source (HTML/CSS/YAML) authoritative; generated project/images are disposable outputs. Maintain CLI/JSON interfaces for AI agents, not UI automation. Reject unsupported effects or BD-J requests clearly; no silent downgrade.
- GPL obligations and original notices must be maintained. Audit third-party licenses before bundling/distribution.

## Source map

| Path | Responsibility |
|---|---|
| `Native/Package.swift` | Swift package (macOS 14+) |
| `Native/Sources/OpenDiscNative/App.swift` | Native workspace/state and bridge UI |
| `Native/Sources/OpenDiscNative/AppleViews.swift` | Apple-specific previews and views |
| `Native/Sources/StudioCore/Engine.swift` | Process/CLI bridge |
| `Native/Sources/StudioCore/PCM.swift` | Streaming PCM waveform analysis |
| `Native/Sources/StudioCore/MenuModel.swift` | Compiled menu model/geometry |
| `tools/native_bridge.py` | Native project creation/import/edit/inspect |
| `core/script_menu.py`, `script_menu/`, `tools/script_menu.py` | Script menu compiler, schema, templates and CLI |
| `modules/mastering.py`, `modules/master_readback.py`, `tools/master_disc.py` | ISO/mastering and readback |
| `modules/audio_cd.py`, `tools/audio_cd_master.py` | Audio CD validation/mastering |
| `core/`, `modules/`, `gui/` | Retained S engine and Qt reference interface |
| `tests/`, `Native/Tests/` | Regression suites |

## First task on actual Mac

1. Build with `cd Native && swift test && swift build`. Fix Apple SDK type-check/availability errors first, without masking them with Linux stubs. Then `swift run OpenDiscNative` with the correct `OPENDISC_BACKEND` and `OPENDISC_PYTHON`.
2. Reproduce original N1 error: `Engine exited with 1 / Expected supported Blu-ray video elementary stream or M2TS`. N2 provides New Empty and explicit Import Containers. Run native bridge tests and verify real AVC + AC-3 MP4 import, AAC rejection with actionable message, rollback and source SHA-256. N2 was not yet confirmed on user's Mac. Verify UI file selection and both success and error paths.
3. Run `PYTHONPATH=. OPENBDAUTH_FAKE_BURNER=1 QT_QPA_PLATFORM=offscreen python tools/test_script_release.py` with dependencies/Chromium installed; record passed, failed and skipped counts. `--gui` requests legacy Qt GUI tests if available. Keep real disc tests manual and separate.

## Remaining milestones (do not mark complete without evidence)

| Stage | Current state / next acceptance criteria |
|---|---|
| N1 | Core bridge and project fix exist. Confirm actual macOS build, launch, project creation and diagnostics. |
| N2 | Partial library and inspector. Complete reorder/delete/undo, non-destructive save, drag/drop, title/audio/subtitle/chapter editing, responsive layout and keyboard shortcuts. |
| N3 | HTML/CSS/YAML editor + inline WebKit draft, compiled Chromium preview. Add syntax highlighting, full template-aware preview with local assets, diagnostics and remote interaction; preserve canonical compiler output. |
| N4 | Read-only menu geometry. Implement editable canvas/selection/layers and pop-up preview; choose AppKit/Core Graphics/Metal based on measured needs. Avoid destructive HTML round-trip. |
| N5 | Local AVKit preview source. Verify playback and seeking on Mac, explicit unsupported-codec fallback, no silent conversion of master assets. |
| N6 | Native WAV parser/waveform only. Implement CD layout/editor and native BIN/CUE/WAV/CUE output with byte-exact PCM and independent readback against M4. Verify CUE semantics/physical compatibility separately. |
| N7 | Native SHA-256 source, Python export. Add cancellable job queue, storage preflight, safe staging/cache and verification; retain Python UDF builder until equivalent Swift module is proven. |
| N8 | Python HDMV retained; experimental popup. Port binary modules only with independent parser/fixture comparison, simulation and playback tests. BD-J runtime/Xlet/BDJO remains unimplemented. |
| N9 | Developer app/DMG scripts only. Build on ARM64 macOS, verify Finder launch and SDK, bundle legal dependencies, measure startup/RAM/preview performance against S; standalone packaging and signing/notarization remain. |

Future product milestones: UHD/BD-J and DVD-Video authoring are not implemented; retain as roadmap, not claimed capabilities.

## Validation boundary

Historical S release reports 360 selected tests; N2 did not rerun the full suite. N2 archived logs report 7 Swift and 11 Python tests on Linux. See handoff verification log for this repository's fresh tests. Apple SDK, actual GUI, playback, and optical media are not covered by Linux tests. No certification of BDA/Red Book compliance. The optional GitHub Native CI workflow is unrun until pushed and triggered.
