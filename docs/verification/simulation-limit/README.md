# HDMV exploration state budget — 2026-11-28

The saved user source has nine pages, one film, 19 chapter marks, two audio tracks and one subtitle. Build previously forced exploration to stop at 10,000 states and correctly rejected incomplete verification. The zero-error result only applied to the portion explored.

## Diagnosis and correction

The exact saved menu was copied to a new workspace directory. Its 10k run stopped at 10,001 states; 50k also truncated. A diagnostic 200k budget completed at 79,059 states with zero errors/warnings, all nine pages/title reached and one existing informational subtitle-selection finding. State/register distinctions were preserved; no semantic register elision or media change was used to make it pass.

Compiler Build + Test, visual-menu Test and mastering now use one bounded default of 100,000 states. Limits are enforced when admitting an unseen state. Already discovered states can finish at the exact boundary, and adding more unseen states marks the run incomplete without overshooting the budget. Errors/warnings and truncation still block success where they did before. The compiler distinguishes simulation failure from an unfinished traversal in its error message; JSON includes max_states.

## Tests

`simulator-tests.txt`: 40 targeted cases passed, including a real 19-chapter/multiple-track simulation disc, exact-budget completion, strict admission bounds, invalid budgets and a finite graph whose navigation error appears beyond 10k states. The latter must fail at the larger default; increasing a budget must not hide late errors.

`old-10000.json`, `old-50000.json`, and `exhaustive-reference.json` preserve baseline measurements. `source-build.json` records the complete canonical Build + Test after the fix: 79,059 states, all pages/title, not truncated, no read problems, 109.021 s including raster rendering. It matches the exhaustive reference. Original project/source SHA256s were checked unchanged. The copied source, compiled projects and decoded HDMV contact sheet are outside Git under `HDMV-StateLimit-Check-20261128` beside the repository.

A few user-authored chapter labels are clipped inside their button rectangles in the decoded previews. The design was preserved; this navigation-limit fix does not claim typography/layout acceptance or change those labels.

Standalone app 0.4.2/build 11 uses a rebuilt frozen Python backend. Full regression and final packaged-source verification results are recorded separately when completed. No DMG, physical burn or main-media transcoding is part of this change. Software simulation does not certify physical player playback.

Implementation commits: bd7e6cb (bounded simulation) and c9d6f5e (app version/package assertion).

## Final results

- `regressions.json`: all 119 Python modules passed, 1384 cases including 10 platform skips.
- `swift-tests.txt`: 24 core + 14 app cases passed against the real macOS 27.2 SDK.
- `standalone-workflows.json`: 29 relocated packaged workflows passed, including an assertion that the frozen backend reports max_states=100000.
- `packaged-large-menu.json`: the actual copied source also built through the frozen .app backend, completed all 79059 states/9 pages/title1, not truncated/no read problems, in132.562s including rendering. Original hashes unchanged.
- `signature.txt`: final app deep/strict ad-hoc signature passed. Archived production Python source bytes match the checkout.

Final artifact: `Native/dist/0.4.2-simulation/OpenDisc Studio Native.app`, arm64 version0.4.2/build11. The ready compiled project is outside Git at `HDMV-StateLimit-Check-20261128/PackagedCompiled/compiled.bdproj`; keep its whole directory for relative menu assets. No original project was replaced.
