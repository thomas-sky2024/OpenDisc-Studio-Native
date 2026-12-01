# Adding a film to an existing visual menu

Reproduced the reported Film list changed error by saving a visual source, importing another title and reopening the source through the actual native bridge. Regression tests failed before the change.

The editor accepts additive film changes when opening a checksum-verified source. Swift appends current project titles after the existing authored sequence, opens the order review and marks the source as requiring export. Draft discovery works for project revisions with the original film IDs plus added titles. Missing/duplicate IDs are not silently removed. Save/export still validates every current title exactly once.

Validation completed so far:

- 20 Python visual-designer tests passed, including canonical HDMV render/compile/simulation, source preservation, bridge loading after import and rejection of deleted IDs.
- 51 Apple SDK Swift tests passed (33 StudioCore, 18 StudioApp), including preservation of custom order/layout/connections, recovery after an added title and an actual source-open/autosave/needs-export round trip in the hosted designer.
- Five simulation-limit regressions passed with the new shared500k cap, retaining exact-boundary handling, incomplete-run rejection, invalid-budget rejection and detection of late navigation errors.
- Initial build14 passed33 relocated standalone CLI workflows, including added-film source load/save. Final build15 includes the higher simulation cap and is checked separately.
- Native UI verified build14 version0.4.5, loaded the actual two-film project, opened the old nine-page source without the error, showed the added title in Film order and blocked the old source from build until export. Opened the separately prepared15-page source and visibly confirmed both film buttons.

The first actual two-film build hit the prior100,000-state cap with no navigation errors or warnings, so it was correctly rejected. A separate navigation probe retaining film/chapter/stream choices completed251,985 states at a1m bound. The shared application limit is now500k; the final actual rendered build is checked at that bound. The probe uses generated button graphics and is not substituted for final rendered-asset/readback verification.

Generated builds and user-specific reports live outside Git in `/Users/tt/Downloads/Bluray-burn/Film-Order-Fix-20261129`. No main video/audio encoding or disc burning was performed.
