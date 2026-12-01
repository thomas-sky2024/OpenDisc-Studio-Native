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

## Current continuation state

The real macOS continuation is documented in [NATIVE_AUDIT.md](NATIVE_AUDIT.md), including exact tests and remaining acceptance criteria for N1–N9. The supplied ZIP created a new 408-file Git baseline here; upstream history was not supplied.

Implemented since the N2 snapshot: runtime discovery and actual Create Project GUI verification; non-destructive project revisions/undo and title/track/chapter editing; AppKit source editor and geometry-to-HTML canvas; AVFoundation preview checks; byte-equivalent Swift Audio CD mastering; cancellable serial jobs with streamed logs and child cleanup; an independently verified RLE port; and standalone ARM64 packaging with the Python backend, tools, Chromium, licenses and corresponding source.

Next work must use the remaining-criteria table in the audit. Preserve the Python reference and add independent fixtures before replacing further modules. BD-J/Xlet/BDJO, full Swift UDF/HDMV migration, reboot recovery, richer canvas/graph tools and distribution notarization remain outstanding. Keep physical-player/CD-Text tests separate from software integrity checks.

Future product milestones: UHD/BD-J and DVD-Video authoring are not implemented; retain as roadmap, not claimed capabilities.

## Validation boundary

The old Linux logs remain historical. Real Apple SDK, local GUI, AVFoundation, full Python regression and relocated-backend results are in NATIVE_AUDIT.md. Optical media/hardware certification and remote CI are not covered by these local checks. The GitHub workflow has not been pushed or triggered here.

## Visual menu development update — 2026-11-28

Source 0.4.0 adds New Visual alongside New Code, with five layouts × five styles, project-derived pages, film-scoped stream targets, linked-page editing, state/background properties and bounded Undo/Redo. HTML/CSS/YAML remain the compiler source; untouched visual folders can reopen via their checksum-guarded JSON model. See [menu guide](MENU_AUTHORING.md) and [test evidence](verification/visual-designer/README.md).

29 Swift tests passed against the real Apple SDK. Python regression: 118 modules/1378 cases/10 skips; one CD module failed while the CLI was rebuilding and passed all nine cases on sequential retry. Final designer regressions and five canonical HDMV representative builds passed. Native interaction is tested off-screen only; live mouse/trackpad acceptance and physical Green House playback remain pending. BD-J remains rejected. User explicitly deferred installers; do not present the preliminary 0.4.0 app as the final source release.

## Node workspace follow-up — 2026-11-28

User feedback identified blocked element selection and unclear page-name/heading behavior. Replaced layered hit regions with one AppKit canvas surface and added Layers. Native name-field edits update the graph and untouched default heading without changing action IDs. Added bundled Noto Sans/Liberation Sans family, bold/italic and font export.

Connections is now the first final-step workspace: editable page button ports, page/film/chapter/track destinations, derived film-end edges, distinct ownership lines, draggable persisted node positions and Undo. Layout uses the same model. Remote D-pad edges are still generated spatially by the compiler; individual directional-port editing remains future work. No installer or BD-J runtime was added. See [node guide](NODE_MENU_DESIGNER.md); exact test evidence is recorded separately.

Node update verification: all 38 Swift cases and 118 Python modules (1379 cases, 10 platform skips) passed. Native hosting hit routes, pointer handlers, text-field rename and Undo are tested off-screen. Seven-page HDMV/font sample and source reopen passed. [Raw evidence](verification/node-designer/README.md) records scope and remaining acceptance. Implementation commits: 0f42bda and 045e74d.

## Runnable app and keyboard focus — 2026-11-28

User reported typed text going to Terminal. The actual raw SwiftPM process had prohibited activation; launch/window policy now sets regular activation. Built standalone arm64 .app 0.4.1, no DMG, with latest frontend and bundled-font preference. Background self-check launches are not always granted foreground focus and are not treated as successful keyboard acceptance. A concrete app was provided for user input confirmation; see [evidence](verification/keyboard-app/README.md). Do not close the user's earlier draft/process during testing.

## Menu simulation budget — 2026-11-28

A real nine-page/19-chapter/two-audio/one-subtitle source needed 79,059 finite states. Old per-caller 10k overrides caused incomplete verification despite no findings. Compiler/Test/mastering now use the same bounded100k default, and the queue enforces an exact budget without premature completion/truncation errors. Live state distinctions remain unchanged; late real errors and unfinished runs are still rejected. Exact saved source Build + Test passed and matched a larger-budget exhaustive reference; originals were hash-checked unchanged. App0.4.2 rebuilds the frozen backend. See [test evidence](verification/simulation-limit/README.md). No DMG requested.

Simulation fix final verification:119 Python modules/1384 cases/10 skips,38 SDK cases and29 relocated standalone workflows passed. Exact saved user menu rebuilt through packaged backend at79059 states without truncation, matching the exhaustive reference; originals hash-checked unchanged. App0.4.2/build11 arm64 signed/verified. Existing .app processes must be restarted to use the updated frozen backend.


## Visual draft protection (0.4.3, 2026-11-28)

User reported newer edits absent after closing/reopening Designer. Known-good exported source remains intact; no newer saved source/temp payload was found. Pre-update unsaved edits are not claimed recovered. Designer now has local revisioned autosave, copied background assets, Save Design/Command-S, Save & Close and async quit flush. Source export remains new-folder-only and strict; incomplete designs can still be saved as drafts. Open Visual offers recent sources; Recover Design finds source/date-specific drafts including compatible project copies. Source-open failures do not silently seed a template. Newer drafts block building/editing the older exported source until Export Source. See [draft evidence](verification/visual-drafts/README.md) for final checks and limitations. No DMG.

Final0.4.3 verification:48 SDK cases,119 Python modules/1385 cases/10 skips,30 relocated standalone workflows passed. App build12 at `Native/dist/0.4.3-draft-recovery/OpenDisc Studio Native.app`; arm64 deep/strict signature and338 production-source archive files verified. Original29-file hashes unchanged. Live keyboard/OS force-quit and physical player acceptance remain unverified.


## Video import timing (0.4.4, 2026-11-29)

Investigated a reported1080p24 MP4 rejection. Nominal/average rates differ only by rounding, but actual PTS contain duplicates and irregular gaps. App now checks the full PTS grid before lossless container extraction, tolerates one timescale tick, and reports the specific ambiguity without silently retiming. A second reproduced bug mapped raw48000/1001 tick rates to24; VideoTools and MetaBuilder now preserve23.976. Synthetic and actual-file imports and tsMuxeR cadence were checked. Prepared a separate raw stream for the user, with immutable original and unchanged coded-picture payload. No encoding or original-project replacement. New app0.4.4/build13; no DMG. Verification results are recorded in [video timing evidence](verification/video-timing/README.md).

Final0.4.4 verification:120 Python modules/1395 cases/10 skips,48 SDK cases,31 relocated standalone workflows passed. Actual prepared stream fully decoded107407 frames in4479.766958s without errors, drops or duplicates; original unchanged. App build13 arm64 deep/strict signature and340 archived production files verified. Use the updated app for fractional raw input; prepared diagnostic media are outside Git. Physical-player/BDA conformance remains unverified.

## Added-title visual menu repair (0.4.5, 2026-11-29)

Adding a film previously blocked visual source reopening before the order editor could be shown. Editor load now accepts additive project titles, Swift appends new IDs after the authored order, and the review step exposes the new playback sequence. Layout, text, artwork and links stay intact; the reconciled draft requires Export Source before building. Recovery discovery accepts project revisions with added films, and resumed drafts refresh their order. Export remains strict and Code checksums remain enforced.

The user's target changed to `/Users/tt/Downloads/state organs/the-truth.bdproj` with Silent Harvest plus State Organs. A separate 15-page menu was prepared from `/Users/tt/Downloads/silent/VisualMenu-fianl`, preserving its nine pages and adding six State Organs pages and a film-selection button. Originals were hash-checked. Native UI confirmed automatic order repair in the old source and both films in the new source. A navigation probe completed 251,985 states, exceeding the old100k cap; the shared bounded cap is now500k, with incomplete runs still rejected. Final build15 is packaged separately under `Native/dist/0.4.5-film-order-verified`; no DMG. See the film-order verification record for final checks and scope.
