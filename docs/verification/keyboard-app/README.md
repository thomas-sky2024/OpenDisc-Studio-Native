# Runnable app and keyboard activation — 2026-11-28

The user's real SwiftPM process reported activationPolicy=2 (.prohibited), isActive=false. Prior off-screen input/delegate tests did not check OS activation. Launch delegates and window attachment now request .regular before activation. The full 0.4.1 app has its own identity/resources and is opened through Finder/LaunchServices. GUI fonts prefer bundled assets even when another backend is configured.

## Evidence and limits

- `swift-tests.txt`: 38 actual Apple SDK tests passed.
- Standalone frozen backend: 29 relocated workflows passed, including font-styled visual menu, node positions, subtitles, menus and ISO readback. Final artifact rerun is recorded when complete.
- Final app is arm64 and passes deep/strict ad-hoc signature verification; no Developer ID/notarization or DMG was produced.
- Corresponding-Source.zip was refreshed and product Swift source bytes were compared with the checkout.
- `raw-activation-check.json`: background raw process became regular but was not foreground/key.
- `initial-bundle-keyboard-check.json`: initial full app did become active/key, but bulk synthetic posted keys did not establish input acceptance.
- A developer-app probe blocked in CoreText opening font files from the external checkout. Only that isolated test process was terminated; no user draft was closed. Full bundles now prefer their own font assets.
- Subsequent per-key dispatch probes were correctly rejected when macOS did not grant foreground/key focus to background launches. `background-activation-check.json` preserves this failure. Do not claim automated physical typing acceptance from those results.
- Manual user confirmation was requested against the concrete final app. No previous user process, project or draft was killed or modified.

`Native/test-keyboard-app.swift` opens a new opt-in instance. `KeyboardSmoke` uses an isolated in-memory design inside an actual SwiftUI sheet, checks foreground/key status, then dispatches local keys to the Text Editor and Page name field. It quits only its own instance and writes a new report. It does not inject global keyboard events or open a user's project. Activation refusal remains a failure, not a skipped/passed check.

Apple references: [activation policies](https://developer.apple.com/documentation/appkit/nsapplication/activationpolicy-swift.enum) and [macOS app activation requests](https://developer.apple.com/documentation/macos-release-notes/appkit-release-notes-for-macos-14). Apple states activation is a request and may not be honored; the production app uses the current activate API rather than deprecated focus-stealing options.

## Final packaged artifact

`Native/dist/0.4.1-ready/OpenDisc Studio Native.app`, version 0.4.1/build 10, arm64. Final relocated app passed all 29 CLI workflows (`standalone-workflows.json`); the intentionally rejected AAC import has the expected nonzero exit. Deep/strict signature passed (`signature.txt`). All 38 SDK cases passed. No main-media source changed and no DMG was produced.

Foreground keyboard acceptance remains pending manual user confirmation. A concrete app link and focused input question were provided while the final backend checks ran. No unanswered question was treated as successful input validation. Product source commits: 4e19cb8 and 9468b03; the final bundle's archived Swift source bytes were checked against the checkout.
