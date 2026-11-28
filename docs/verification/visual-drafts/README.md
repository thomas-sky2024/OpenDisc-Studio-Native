# Visual drafts and recovery — 2026-11-28

The user's saved Visual source still contained the nine-page design at09:44:26 with backgrounds, Vietnamese labels and the Disc Settings page already removed. User confirmed that newer edits were missing and Designer was closed/reopened. Searches of saved sources and application-specific temporary JSON/staging did not find those newer edits. This update does not claim to restore edits that were never saved. The original project/source29-file hash inventory was checked unchanged.

## Change

Designer now saves an independent local draft after350ms of inactivity, with explicit Save Design/Command-S and Save & Close. Application quit awaits a flush; project switching is blocked while Designer is active. Each project/source has serialized append-only atomic JSON revisions (last20), a cross-instance lock and checksum-named copies of backgrounds. A damaged latest JSON falls back to an intact previous revision. Unfinished geometry/colors/navigation can be preserved without compiler validation. Export remains strict and writes a new folder.

A sheet request captures project/source/recovery together, avoiding stale presentation parameters. Opening checks recovery before autosaving any initial state, so a source/template cannot replace a newer draft just by being opened. Recovery can restore the draft even when the exported source is unavailable; target refresh is separate. Compatible project copies can locate drafts by film IDs. The current source path, recent visual sources and Recover Design menu expose where work is stored. A newer draft blocks Build and source edits until exported.

## Verification

Apple SDK checks:31 core +17 app cases passed (48 total), including the final package build. Python regressions:119 modules/1385 cases, including10 platform skips, all modules passed. The arm64 app is0.4.3/build12; deep/strict ad-hoc signature passed. The338 production Swift/Python files in its corresponding-source archive match the checkout bytes. All30 relocated standalone workflows passed, including target refresh, visual save/load/build/simulation, subtitle preview/style, BDMV/ISO generation/readback and audio-CD image verification. The AAC rejection workflow is an expected failure. No original video was encoded; fixtures are synthetic. The SDK suite covers draft persistence, background/text/styles/buttons/deleted-page/node metadata, corrupt/failed saves, bounded revisions, independent store instances, incomplete designs, and export through the real Python backend after the original image was removed. AppKit tests exercise actual text bindings and Save routing, closing/reopening a hosting window without overwriting the existing draft, and project-switch guards.

These are off-screen native event/model tests, not a claim of foreground keyboard acceptance, OS force-quit/power-loss testing or physical player playback. A crash before a pending save completes can still lose the latest keystrokes. Background caches are retained; only JSON revision count is pruned. Ad-hoc signing is local developer packaging, not notarization. No DMG, burning, main-media transcoding or BD-J runtime was added.

Implementation commits:74310c4 (target catalog) and d02724f (native draft store, recovery, save/close routing and tests).

Artifact: `Native/dist/0.4.3-draft-recovery/OpenDisc Studio Native.app`. Original29-file inventory was rechecked unchanged after final tests. No DMG.
