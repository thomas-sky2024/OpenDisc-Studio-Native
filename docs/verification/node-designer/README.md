# Node Designer and selection repair — 2026-11-28

Source-only 0.4.0 update, arm64 macOS 27.2.1 with the actual macOS 27.2 SDK and Swift 6.4.2. Packaging remains deferred at the user’s request.

## Verified scope

Native tests exercise the AppKit pointer handlers inside a hosted SwiftUI window, exact hit regions for a button/heading/note, drag Undo/Redo, graph port wiring and header movement, and editing the native Page name text field. Shared model tests cover stable page IDs, custom heading preservation, scoped targets, protected sequence outputs, film end policies, asset membership and JSON round trips.

Python tests validate font allowlists/styles, legacy visual documents, node position bounds/targets, source-copy licenses/checksums and actual canonical HDMV rendering/simulation. The sample source with bold italic Liberation Sans, Vietnamese text and stored node positions builds seven menu pages. Preview and node-canvas PNGs live outside Git under `Node-Designer-Preview` beside the repository.

The full Python module results and final Swift/targeted logs are recorded alongside this note. Ten platform-specific Python skips are expected and must be distinguished from executed cases.

## Corrections during verification

- Positioned SwiftUI elements had parent-sized hit regions; the final canvas uses one bounded AppKit surface and a Layers list.
- Node drag snapping initially truncated floating-point values on grid boundaries. Rounding fixes the observed 8 px error.
- Native Noto font lookup used the family label instead of its PostScript name. The bundled TTF uses NotoSans-Regular; registration/lookup is tested.
- A test assumed SwiftUI Picker maps to NSPopUpButton. That platform representation assumption was removed; native font registration, text inspectors and rendered output are checked instead.
- Restricted Chromium initially failed macOS bootstrap registration. Rerunning with rendering access passed the targeted suite. No application change was made to bypass system security.

## Limits

These are off-screen automated AppKit/SwiftUI tests, not a completed interactive user acceptance run. Root SwiftUI off-screen snapshots have incomplete vibrancy/control rendering, so only the AppKit node canvas and canonical HDMV readback are used for visual inspection. No physical player result is inferred.

Graph wires edit activation actions. D-pad direction overrides are not in this graph release; the existing compiler computes remote navigation spatially. Film end/ownership edges are derived, not arbitrary editable links. Only the two bundled fonts are selectable; external font import, motion backgrounds, live disc preview and BD-J/Xlet runtime are not implemented. Source saves remain new-folder-only and full graph validity is checked before export.

## Final results

- `swift-tests.txt`: 24 core + 14 app cases passed without compiler warnings; hitTest confirms that the hosted hierarchy delivers canvas clicks and graph output-port clicks to the intended NSView.
- `regressions.json`: all 118 Python modules passed, 1379 cases including 10 platform-specific skips. Native CLI parity ran after SDK compilation completed; no retry was required in this full run.
- `python-targeted.txt`: all 64 targeted cases passed.
- `sample-verification.json`: seven-page canonical build/simulation passed without truncation/read problems. Source reopen confirmed node positions were retained.

Implementation commits: `0f42bda` (source fonts/metadata) and `045e74d` (native graph, selection, naming and tests). Node preview is an off-screen AppKit render of a test fixture, not a screenshot of physical Blu-ray playback.
