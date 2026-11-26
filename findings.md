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
