# OpenDisc Native development

## Goal
Complete N1–N9 incrementally with Apple SDK builds and evidence; preserve S as the reference, originals and project compatibility. No MCP, no burning, no automatic main-media encoding.

## Phases
1. [in progress] Audit supplied N2 baseline, actual arm64 macOS build, full regression and Create Project reproduction.
2. [pending] Fix build/runtime defects and verify GUI creation success/error workflows.
3. [pending] N2 native project editing, history, safe saves, keyboard/drag-drop.
4. [pending] N3–N5 menu authoring, canvas and playback; verify each change.
5. [pending] N6 byte-equivalent CD module; N7 queue/cancellation/storage and export verification.
6. [pending] N8 independently verified binary migration and BD-J investigation; no unsupported completion claims.
7. [pending] N9 app/DMG, dependency/license audit, performance and packaging checks.

## Decisions
- Existing directory was N1 without Git; preserve it at sibling OpenDisc-Studio-Native-before-n2-20261126.
- Extract attached N2 ZIP into current Native folder. Git baseline contains exactly ZIP files.
- Real host: arm64 macOS 27.2.1, Apple Swift 6.4.2, selected Xcode SDK.

## Errors
- docs/NATIVE_HANDOFF.md missing in old N1 directory: resolved by using supplied N2 ZIP.
