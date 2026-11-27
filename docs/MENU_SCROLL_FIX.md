# Script Menu scrolling — 0.3.5

User reported that the source file list/code editor could not scroll. The source browser now exposes scroll indicators and a draggable vertical split between files and code. The NSTextView has an explicit vertically unbounded text container/max size, width tracking, and vertical scrollbar; long source lines wrap. Native code selection, syntax highlighting, find and undo remain on the same NSTextView implementation. Scrolling does not change source contents or dirty state.

The adjacent compiled-preview inspector also gets a separate vertical scroll document, with a 16:9 bounded canvas. Test/Verify/Reveal/Open Compiled remain below that scroll document. Show Source hides/restores the left pane to make room for the preview. Inline draft remains a limited draft; its viewport is bounded at 300 points. No compiler/template/output changes.

## Validation

Actual Apple SDK arm64 build and 24 Swift tests passed (17 StudioCore + 7 StudioApp). Two new regression cases host SwiftUI in an off-screen AppKit window: (1) compiled-preview controls can overflow/scroll in a 740×350 workspace; (2) the source browser holds 100 file entries and scrolls to its bottom, while the editor renders 400 lines, scrolls its last character into view and retains the original text/clean state in a 740×500 workspace. These inspect real NSScrollView document/clip geometry, not source-string assertions.

This is automated off-screen layout verification, not a claim that trackpad/wheel input was manually tested in the running user app. Live computer-use was not retried after its previous hang/expiry. Visual acceptance on the user's screen remains pending. App/DMG are delivered under Native/dist/0.3.5-menu-scroll.
