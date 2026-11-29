# OpenDisc Native development

## Goal
Complete N1–N9 incrementally with Apple SDK builds and evidence; preserve S as the reference, originals and project compatibility. No MCP, no burning, no automatic main-media encoding.

## Phases
1. [complete] Audit supplied N2 baseline, actual arm64 macOS build, full regression and Create Project reproduction.
2. [complete] Fix build/runtime defects and verify GUI creation success/error workflows.
3. [partial; tested core delivered] N2 native project editing, history, safe saves, keyboard/drag-drop.
4. [partial; code and module tests delivered, final visual QA pending] N3–N5 menu authoring, canvas and playback; verify each change.
5. [partial; CD/queue software acceptance verified] N6 byte-equivalent CD module; N7 queue/cancellation/storage and export verification.
6. [partial; RLE parity verified, BD-J not implemented] N8 independently verified binary migration and BD-J investigation; no unsupported completion claims.
7. [partial; developer app/DMG verified, distribution/visual acceptance pending] N9 app/DMG, dependency/license audit, performance and packaging checks.

## Decisions
- Existing directory was N1 without Git; preserve it at sibling OpenDisc-Studio-Native-before-n2-20261126.
- Extract attached N2 ZIP into current Native folder. Git baseline contains exactly ZIP files.
- Real host: arm64 macOS 27.2.1, Apple Swift 6.4.2, selected Xcode SDK.

## Errors
- docs/NATIVE_HANDOFF.md missing in old N1 directory: resolved by using supplied N2 ZIP.

## Final artifacts and outstanding acceptance
Native/dist/release/OpenDisc Studio Native.app and OpenDisc Studio Native 0.3.1-arm64.dmg are verified developer builds. See docs/NATIVE_AUDIT.md and docs/verification for exact evidence and remaining criteria. Final visual GUI acceptance was blocked by the computer-use service, not replaced by a test claim. No physical burning, MCP or automatic main-media encoding was added.

## Subtitle formatting and PGS preview (2026-11-27)
- [complete; tested] Per-track style validation and project persistence; same renderer for preview/export.
- [implemented; SDK compiled, interactive visual acceptance pending] Native sheet: font, size, color, outline, shadow, position, timing offset; cue selection and decoded PGS preview on light/dark/video still.
- [complete for tested software scope; GUI acceptance pending] Regression, Apple SDK and standalone tests passed. App and DMG 0.3.3 built; DMG checksum verified. Backend commit 2c4b4f5 and native UI commit bcd6b83. Interactive GUI acceptance remains pending after computer-use session failure; no physical playback claim.
- Scope: first formatting release; full cue text/timing editor and arbitrary external SUP decoding remain future work.

## Script Menu scrolling fix (2026-11-28)
- [complete; tested] Independent preview/inspector scroll, bounded 16:9 canvas, source visibility control and editor scrollbar.
- [complete for automated checks] Standalone app/DMG 0.3.5 built and verified. 24 Swift tests passed, including preview scrolling at 740×350 and 100 source files/400 code lines at 740×500. Interactive user acceptance remains pending.

## Dual menu authoring / visual wizard (2026-11-28)
- [complete; tested] Source design model, five layouts × five styles, project-aware pages, strict validation and HTML/CSS/YAML writer.
- [implemented; SDK/off-screen tests passed; live UI acceptance pending] Native wizard, canvas, properties/states/actions, linked pages, style changes, bounded Undo/Redo, new-folder save/reopen.
- [complete for automated scope] Compiler/simulation regressions and Apple SDK tests; evidence recorded with commits.
- [deferred by user] No new installer for this update. Physical playback and live mouse/trackpad acceptance remain pending.
- Decisions: retain HDMV compiler; BD-J rejected until runtime exists. Static page backgrounds; no invented independent play-all/single policy. Code edits never silently overwritten by visual model.

## Node-based menu editing and selection repair (2026-11-28)
- [implemented; SDK pointer/text edit checks passed] Exact canvas hit regions, Layers selection and synchronized default heading rename; stable IDs/custom headings preserved.
- [complete for tested scope] Two bundled font families, weight/italic controls, license-preserving source copy, legacy defaults and canonical HDMV export.
- [implemented; SDK model/pointer checks passed] Node workspace shares actions: editable ports, scoped connections, distinct membership/end edges, node positions and Undo.
- [complete for automated scope] 38 SDK tests, 118 Python modules/1379 cases/10 skips, 64 targeted cases, seven-page HDMV sample, documentation and commits. Live user/physical acceptance remains pending.
- No installer requested. Retain code authoring and strict HDMV/film scope validation; BD-J remains unsupported.

## Keyboard activation and runnable app (2026-11-28)
- [complete; measured] Real raw process had prohibited activation. Regular activation configured in launch/window lifecycle.
- [implemented; live manual acceptance pending] Isolated actual Designer sheet/key dispatch probe. Background activation refusal preserved as failed verification, not marked passed. User asked to try the concrete .app.
- [complete for packaging/automated backend scope] Standalone arm64 .app 0.4.1/build 10, 38 SDK tests, 29 final relocated workflows and deep/strict signature passed. No DMG. Keyboard typing still requires manual confirmation.

## HDMV simulation state limit (2026-11-28)
- [complete; tested] Exact saved source reproduced old 10k/50k truncation; exhaustive reference completed at79059 states.
- [complete; tested] Shared100k policy, strict admission/exact-boundary handling and explicit incomplete-verification errors; no state distinctions dropped.
- [complete for software scope] 119 Python modules/1384 cases/10 skips, 38 SDK tests, 29 packaged workflows, exact menu rebuilt by frozen backend. App0.4.2 signed/verified; original hashes unchanged. Physical playback remains unverified. No DMG.

## Visual draft persistence and missing recent edits (2026-11-28)
- [complete; investigation only] Saved source/temp search found no newer edits; user confirmed Designer closed/reopened. Known source remains intact; no lost-edit recovery claimed.
- [implemented; SDK tested] Durable visual autosave/recovery, copied backgrounds, Command-S and close/quit guards, recent sources and visible source path.
- [tested]48 SDK cases, real backend draft/export/reopen round trip,119 Python modules/1385 cases/10 skips;0.4.3 app built and signed. All30 relocated runtime workflows passed; arm64 app deep/strict signature and338 archived production-source files verified; no DMG.


## Video timing import (2026-11-29)
- [tested] Original-file packet diagnosis and lossless separate raw extraction; image payloads unchanged, original hash unchanged.
- [tested] Full container PTS check and corrected48000/1001→23.976 import/mux mapping;29 targeted/48 SDK cases and actual packaged-file checks passed.
- [complete for software scope]120 Python modules/1395 cases/10 skips,48 SDK cases,31 relocated workflows; full107407-frame decode with no errors/drops/duplicates.0.4.4 signed/source archive verified; original unchanged. Hardware playback unverified. No DMG.
