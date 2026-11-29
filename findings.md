# Findings

Baseline has SwiftUI/AppKit shell and Foundation Process bridge to Python. Swift PCM waveform is read-only. N2 project edits save separate copies; no history/reorder/delete. Menu geometry is read-only. BD-J/UHD unsupported; HDMV retained in Python. Bundle scripts require external source and Python.

Read full root AGENTS.md, README.md, Native/README.md and docs/NATIVE_HANDOFF.md from supplied ZIP. Additional script_menu/AGENTS.md applies before menu source changes. Historical Linux results do not prove macOS build.

## Audit findings
- Default backend points to nonexistent `OpenDisc-Studio-Native-N2`; Finder launches would fail without settings.
- UI allows arbitrary media in Import AVC, producing old-style rejection; distinguish file types and explicit container workflow.
- Project selection/opened state lacks persisted editing/history; every operation prompts a new file.
- No cancellation; Process waits to finish and subprocess children can outlive UI.
- Draft preview ignores CSS/Jinja/assets. Source dirty state can be lost on app termination.
- Bundle has no icon/file associations/licenses/backend/runtime, remains dependent on source folder.
- Swift build baseline succeeded against real SDK with cache paths under /tmp, 7 tests.

## Subtitle formatting investigation
Track.extra survives project/legacy adapters. MetaBuilder converts SRT via srt_to_sup with fixed style; Native inspector only attaches/languages tracks. Existing PGS writer has one ODS segment, so large objects require fragmentation. Source SRT must remain untouched; preview must decode serialized SUP including palette/RLE/placement.

PGS palette required video-range BT.709 conversion (FFmpeg pgssubdec uses CCIR BT.709). FFmpeg overlay first frame can precede subtitle; independent image comparison samples at 0.5s. Hash-based SUP names intentionally replace legacy fixed names, preventing differently styled tracks from colliding. GUI control unavailable; no screen acceptance claimed.

Visual authoring: existing menu-model.json is compiled output, not editable source. Introduce visual-design.json alongside generated HTML/CSS/YAML; SHA-256 source inventory prevents reopening a code-modified folder in visual mode and losing changes. All saves create new folders. Project context supplies stable title/chapter/track IDs. Existing build enforces 1–24 buttons/page, opaque backgrounds, isolated button states, no dynamic CSS/JS; no BD-J.

Five layouts and five independent styles validated in all 25 combinations. Representative canonical HDMV builds exposed two appearance defects: script palette slots were exhausted by antialiasing before focus colors, and generic button CSS overrode per-element normal border colors. Reserved dominant colors across script states and raised selector specificity; decoded HDMV focus/border pixels now match within four RGB values for all five representatives. Legacy shape-color priorities remain unchanged.

Style changes preserve geometry/text/actions. Native history coalesces continuous drags, and large bridge documents use private payload files. Final Native tests: 20 core + 9 app tests on macOS 27.2 SDK. Full Python run: 118 modules/1378 cases/10 skips, with CD parity processes killed during concurrent Swift build; sequential rerun passed all nine cases. No unsupported physical/UI/distribution success inferred.

User screenshot: no element is selected, so only page properties appear; canvas uses `.position` before gestures, giving each positioned element a parent-sized interaction region. Later elements can intercept earlier elements. Repair with one AppKit hit surface using exact element rectangles and add a visible layer list. Page display name and heading label are independent today; synchronize the default heading when renaming while preserving explicitly customized headings and stable IDs/actions.

Implemented native Connections workspace backed directly by VisualMenuDocument actions; page button ports are editable, film-end edges derive from end_mode/order and asset membership is a distinct dashed relationship. Node positions are visual-only metadata and survive source reopen without changing disc actions. Font family/regular-bold/italic use copied redistributable Noto Sans and Liberation Sans files/licenses; legacy JSON defaults remain accepted.

Final interaction evidence includes NSView hitTest through the hosting tree, followed by real AppKit mouse-handler calls, plus NSTextField editing delegate updates. This covers event delivery and state/inspector changes off-screen; live interactive acceptance remains separate. All 118 Python modules and 38 Swift cases passed after the fixes.

Real running raw SwiftPM app PID 40689 reported activationPolicy=2 (.prohibited), isActive=false, bundle path Native/.build/out/Products/Debug/OpenDiscNative. This explains keyboard staying in Terminal despite a visible window. Prior off-screen hit/delegate tests bypassed OS activation and did not cover this failure. Enforce .regular in app launch delegate and window attachment; verify foreground ownership/key event delivery in a separate .app process, without touching the user's existing draft. Apple activation policy reference: https://developer.apple.com/documentation/appkit/nsapplication/activationpolicy-swift.enum .

Final runnable app: Native/dist/0.4.1-ready/OpenDisc Studio Native.app. Full backend/fonts included, arm64, ad-hoc deep/strict signature, 29 relocated CLI workflows passed. Automatic foreground activation is context-dependent on macOS; failed background probes are explicitly recorded. Pending user typing confirmation is distinct from passed off-screen text-binding tests.

HDMV failure log contains zero errors/warnings but 10001 states and truncated=true. Script compiler, visual check CLI and mastering explicitly cap at 10000 while simulator default is 50000. Existing BFS checks budget only before expanding a state, so a single expansion can overshoot and exact-budget completion is marked truncated. Player snapshots retain chapter/start-mark plus live VM registers and stream preferences, so many chapter/track/menu combinations can exceed 10k legitimately. Actual saved source/project candidates found under Downloads/silent; inspect read-only and rebuild only in a new workspace folder.

Actual saved menu compiled to a persistent simulation disc. Old 10k traversal truncates at 10001; 50k still truncates. Diagnostic cap 200k completes at 79059 states in 21.619 s with no errors/warnings, all nine pages and the title reached. State profiling shows old chapter scratch values contribute combinations; preserve conservative snapshots rather than weakening state equivalence. Use one bounded 100000-state policy across compiler/check/mastering and enforce the limit when admitting a new unique state, not before draining known states.

Latest saved user VisualMenu-fianl source at09:44:26 already contains nine pages, background assets, custom Vietnamese text/buttons and no Disc Settings page. User clarifies that newer edits are missing after closing/reopening. Designer edits currently live only in @State; Create Source exports a new folder, Command-S routes to code save, Cancel/quit do not guard Designer state, and no draft autosave exists. Search app-specific temporary save/restyle payloads and hidden staging before declaring newer edits unrecoverable. Do not silently overwrite the known-good saved source.

Recovery search completed: no newer visual-design JSON, hidden staging source or app-specific temporary payload was found in the searched user folders/temp locations. Designer is closed/reopened, so do not claim missing in-memory edits recovered. Known-good source remains at09:44:26; 29 original files hash unchanged. Implement revisioned local autosave with copied backgrounds, source-specific recovery, Command-S routing, close/quit flush, stable sheet presentation, recent source locations and a stale-source Build guard.


Reported MP4 has nominal24000/1001 and average386665200/16127161 (tiny rounding difference) but actual presentation timestamps contain307 duplicates,581 one-tick steps and888 double steps over107407 packets. DTS remains regular. Exact average comparison is both overstrict and insufficient; inspect PTS before stripping the container. Raw SPS VUI tick rate is48000/1001, fixed_frame_rate_flag0; existing0.1-near48 rule incorrectly returns24. Fix import and mux mapping together. A separate tsMuxeR23.976 remux validates107407 frames/4479.766944s with unchanged VCL picture hashes; no encoded pictures changed. SPS metadata-filter attempt failed low_delay inference and was discarded.
