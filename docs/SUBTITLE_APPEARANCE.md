# Subtitle appearance and serialized PGS preview — 0.3.3

Select Project → title → Subtitles → SRT track → Format & PGS Preview…. Change font, size, #RRGGBB color, black outline/shadow, left/center alignment, bottom margin and track-wide timing offset. White · Outline · Shadow is a readable starting preset. Choose a cue, Update PGS Preview, then Apply to Track and Save Copy. Original SRT/video/audio stay unchanged.

Styles live in the existing Track.extra.subtitle_style dictionary; old projects have defaults. Undo/revisions and relocation preserve the settings. SUP inputs remain unchanged. Compiled menu projects retain the existing structural-edit gate: edit the source project and rebuild.

The preview serializes the selected cue to SUP, then parses PCS placement, palette, fragmented ODS and RLE into a 1920×1080 transparent PNG. It does not draw substitute SwiftUI text. Video stills are optional AVFoundation reference frames from a separately chosen MP4/MOV/M4V whose first frame must match the title. Dark/light backgrounds and a safe-area overlay are available. Update after changing cue/settings. Apply requires the current preview and rejects an externally modified source SRT by SHA-256.

MetaBuilder passes the same style plus the title FPS to full-track PGS export. Generated filenames include a content/style/fps digest so differing tracks/styles cannot silently overwrite one another. Palette conversion uses BT.709 video-range YCbCr, matching FFmpeg's PGS decoder. Large bitmap data is split into legal-size ODS segments. Out-of-order/overlapping cues and out-of-range shifted timestamps are rejected; each rendered cue must fit the safe area. This first release has no full cue-text editor, automatic line wrapping, glyph-coverage audit, background box or arbitrary external SUP player. Preview checks the selected bitmap; exporting checks the remaining bitmaps.

## Verification

- Actual arm64 Apple SDK build and 22 Swift tests passed.
- 35 targeted Python tests passed: persistence/source preservation/stale-source rejection, meta-to-SUP integration with title FPS, shifted timestamps, style-dependent filenames, outline/shadow, safe-area/timing failures, ODS fragmentation, a literal independently constructed PGS fixture, and decoding generated SUP with bundled FFmpeg.
- Full Python regression: 117 modules, 1363 test cases, 10 skips. Initial failures: ISO mount denied in sandbox (test_burn), expected legacy SUP filenames (test_export_cleanup), missing default Playwright browser path (three menu modules). Updated filename tests to assert collision-resistant names and metadata references; reran all five modules successfully with correct browser path and required mount access. Initial results and follow-up logs are retained in verification/subtitle-0.3.3.
- Relocated standalone app: 23 CLI workflows passed with system-only PATH, including Vietnamese SRT attach → serialized PGS preview → style save → compiled menu → BDMV/ISO export/readback. No physical writing. A test's floating-point comparison was changed to use tolerance.
- Native UI compiled, but interactive visual acceptance remains pending: computer-use launch hung and expired its session. No visual-GUI success is claimed. The generated PGS contrast sample was visually inspected separately on light/dark backgrounds.
- Green House playback, continuous synchronized subtitle preview and distribution notarization remain unverified/not implemented.
