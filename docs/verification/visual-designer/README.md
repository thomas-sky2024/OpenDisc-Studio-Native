# Visual menu verification — 2026-11-28

Source update 0.4.0 on arm64 macOS 27.2.1, Swift 6.4.2, actual macOS 27.2 SDK. No new installer was produced for this final source; the user deferred packaging.

- `swift-tests.txt`: 20 core + 9 native app tests passed. App tests host SwiftUI/AppKit off-screen and verify hydrated editor/scroll containers/command routing. They do not exercise a live mouse/trackpad session.
- `regressions-initial.json`: 118 Python modules, 1378 cases, 10 platform skips. All modules except native CD parity passed initially. Preserve its seven process exits (-9) in `cd-parity-initial.txt`; a Swift rebuild was running concurrently. No definitive OS cause is asserted.
- `cd-parity-recheck.txt`: all nine native CD parity cases passed sequentially after SDK builds completed and CLI signature verification passed. No CD production code changed.
- `designer-tests.txt`: final 15 cases passed after the CSS normal-border fix, including palette/readback checks, source edit protection, local asset copies, scoped track actions and all 25 layout/style combinations.
- `representative-previews.json`: five canonical seven-page HDMV builds/simulations passed. Focus and normal-border RGB pixels from decoded IGS were compared to requested colors with tolerance 4. Representative raster outputs and contact sheet live outside Git in `Visual-Designer-Styles-Final` beside the repository; media is not committed.

Palette regression coverage retains existing shape priorities and reserves dominant script-state colors before antialiasing consumes remaining slots. Normal button border CSS uses a per-element selector with enough specificity to override generic defaults. Both problems were detected in rendered output and fixed before final previews.

The final source is not represented by the preliminary packaged app built earlier in this task. The new relocated-bundle test cases are retained for future packaging. Interactive UI acceptance, physical player playback, BD-J runtime and a signed/notarized distribution remain unverified or unimplemented. No original media was transcoded; no optical media was written or erased.

Implementation commits: `e19e880` (source compiler/state palette) and `20b40fc` (native wizard and history). Documentation changes are recorded separately.
