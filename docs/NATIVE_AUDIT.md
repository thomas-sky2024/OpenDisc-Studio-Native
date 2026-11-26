# Native audit — 26 November 2026

## Scope and source

Supplied ZIP: OpenDisc-Studio-Native-GitHub-source.zip. It contains 408 tracked baseline files, including 285 Python files and 9 Swift files. The original checkout was N1 and had no Git metadata; it was preserved in the sibling OpenDisc-Studio-Native-before-n2-20261126 directory before importing the N2 ZIP. The Git baseline/tag records the supplied archive, not upstream history.

Every baseline tracked file has a SHA-256 inventory in the local audit cache; every Python file parsed without syntax errors. Manual review focused on native UI/state, process/CLI boundaries, import/rollback, project serialization/paths, script source/rendering, audio CD streaming and mastering/readback. This is repository-wide static and regression coverage, not a claim that tests prove every code path or disc-standard conformance. No private-key/token patterns were found in the tracked-source scan.

All root and script-menu AGENTS instructions, both READMEs and NATIVE_HANDOFF were read. The user request governs scope: no MCP, no physical burning, no automatic main A/V encoding, external Open Burning Suite handoff.

## Real environment and baseline

Actual arm64 macOS 27.2.1 (26B131), Xcode SDK macOS 27.2, Apple Swift 6.4.2. Debug and release GUI compiled using the Apple SDK; no Linux stubs. Initial sandbox failures involved Swift cache/dSYM/LaunchServices access, resolved with local cache paths and approved build execution. Existing Python was missing YAML/menu dependencies; the isolated project environment now has the declared dependencies and Playwright Chromium.

Create Project was verified through real native UI: New Empty saved/opened; AVC+AC-3 MP4 import opened with one title/one audio track; AAC import failed with actionable advice and retained the previous project. Failed output and Media folder were absent. Independent tests compare imported elementary payloads against FFmpeg stream-copy output and source SHA-256.

## Defects found and repaired

- Finder runtime discovery pointed at a nonexistent N2 folder; discovery now follows checkout/bundle paths and explicit settings.
- AVC selection accepted arbitrary containers; dedicated selection types and explicit stream-copy workflow now distinguish inputs.
- Legacy macOS tests compared /var and /private/var aliases, backend-selection tests conflicted with the fake-burner override, legacy export-worker tests missed an added metadata gate, and a new report modal stalled offscreen Prepare tests. Fixtures were corrected without removing media gates.
- A real PySide submenu wrapper lifetime defect was fixed by retaining the parented submenu.
- Real menu-to-master smoke testing exposed script PNG state/pop-up images being classified as subtitle streams. They now receive PNG integrity/geometry checks. Corrupt/oversized artwork still blocks export.
- Homebrew libudfread was installed but undiscovered by ctypes; local/bundled discovery now enables actual independent UDF readback.
- Source saves now detect another editor's disk changes, and close/quit protects unsaved disc/menu/album edits.

## Verification evidence

- Full isolated Python sweep: **114 modules, 1,345 tests, zero failing modules, 10 skips**. Raw module counts are in verification/python-full-results.json.
- Added after that sweep: three script-artwork preflight regressions, plus the CD default/null/unknown-field parity case. Relevant media/mastering suites were rerun (75 tests passed), and CD parity now has 9 passing tests. Aggregate latest-module coverage is 1,349 unique tests, including the 10 platform skips; this is not a single monolithic test invocation.
- Swift: **17 core tests + 5 app-state tests**, including real AVFoundation load/seek/fallback, process-group cancellation with an actual Python child, native CD cancellation cleanup, queue FIFO/failure/removal/continuation, geometry buffer saves and external source changes.
- D-pad Swift matches S over 100 deterministic random layouts; source geometry patch rebuilds through Chromium and passes HDMV simulation.
- Swift BIN/WAV/CUE payloads are byte-identical to M4 for tested gapless, silent/recorded pregap, trim/padding and metadata cases. S independently reads back native masters and rejects tampering.
- Swift HDMV/PGS RLE matches S byte-for-byte on 29 boundary/random fixtures, then decodes through the independent S decoder. Malformed streams are rejected strictly. The port is not yet substituted into the full Python pipeline.
- Relocated standalone backend: **17 CLI workflows passed with a system-only PATH**, including project creation/import/rejection, full Chromium/HDMV/pop-up compile/simulation, actual Blu-ray BDMV+ISO package, independent UDF readback, data ISO and CD masters. Warnings were explicitly permitted for the synthetic Blu-ray fixture only; product export blocks warnings by default.
- Final standalone **0.3.1** ARM64 app and DMG built. 132 nested Mach-O files ad-hoc signed; deep/strict signatures passed before and after relocated workflow tests. DMG checksum validated, mounted read-only, app signature and architecture verified and executable SHA-256 matched the source bundle. Licenses, runtime inventory, source archive and Applications link were checked. See verification/dmg-readback.json.
- Numeric-leading HTML IDs now use attribute selectors in source CSS patches and rebuild through Chromium; nonzero Data slice indices in RLE have an exact-byte regression.
- Final compiler build has zero warnings. The close-check delegate now forwards the original SwiftUI lifecycle delegate; a regression checks forwarding.
- Native accessibility UI verified the baseline Create Project success/error workflows. Follow-up visual inspection of the new workspaces could not finish: the computer-use service repeatedly returned cgWindowNotFound/expired continuation and two calls stalled far beyond the requested timeout. App-local instrumentation confirms its workspace window is visible and its process is a regular macOS app. This does **not** replace a visual review; new layout/light-dark/drag interactions remain manual acceptance items.
- Three-run local benchmark on the final executable: median workspace-ready callback **0.461 s / 105.4 MiB peak RSS** Native versus **0.702 s / 167.1 MiB** Qt reference. Native startup excludes the on-demand backend. Waveform task/process latency on the same 40-second stereo PCM fixture: **0.023 s Native / 0.155 s S**. These are local, multitasking-machine callback/process timings, not first-paint, GPU, audio-quality or general performance guarantees. See verification/benchmark.json.

Raw build/test logs and generated media stay in the ignored .cache folder or temporary directories. No source media, credentials, environments, app bundles or disc images are committed.

## Remaining acceptance criteria

| Stage | Delivered and tested | Still outstanding |
|---|---|---|
| N1 | Apple SDK GUI build/launch, runtime discovery, Create Project success/error, import rollback and source hashes | Broader user-device coverage |
| N2 | Disc revision history, safe copy, title reorder/delete, tracks/chapters, file drop, shortcuts and start/end links | Reboot/crash recovery, full free-form graph editor, final visual/interactive GUI acceptance |
| N3 | Native editor/highlighting/find/undo, canonical template/assets build, diagnostics, preview-page remote links | Live full-template incremental preview and richer line diagnostics |
| N4 | Raster states/layer selection, safe guides, geometry drag/resize to source CSS | Multi-selection/alignment and richer visual authoring |
| N5 | AVFoundation playable check, seek, fallback, immutable source | Broader codec/device performance matrix; complete Blu-ray playback is not provided |
| N6 | Native CD layout and export; byte-equivalent payload/CUE, independent readback and cancellation | Album-wide undo, burner/player CD-Text/INDEX compatibility tests |
| N7 | Serial queue/cancel/logs, capacity/storage gates, safe staging, hashes and UDF readback | Persistent jobs/recovery, full Swift UDF/ISO migration |
| N8 | Retained HDMV and experimental popup; independently verified Swift RLE | Full Swift binary authoring, BD-J/Xlet/BDJO/runtime, physical playback fixtures |
| N9 | ARM64 standalone developer packaging, nested signatures and licenses/source | Final visual GUI acceptance, Developer ID/notarization; broader distribution/device validation |

No milestone is claimed complete beyond its tested scope. Physical players, optical writes, BDA/Red Book certification, BD-J and UHD remain unverified/unimplemented as stated.
