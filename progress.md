# Progress

2026-11-26 Asia/Ho_Chi_Minh: preserved N1, imported attached N2, created Git baseline/tag. Read handoff and inspected all native source, packaging scripts, bridge/import code and native tests. Apple SDK verification and regression next.

Baseline Apple SDK debug GUI compiled; all 7 Swift tests passed. Release dSYM generation denied by sandbox; retry with approved unsandboxed build. 11 Python native tests passed using existing environment. Selected S suite initially failed due missing PyYAML; created isolated project .venv with system-site-packages and installed declared dependencies. Chromium being installed locally. Sandboxed GUI launch lacks LaunchServices connection; testing signed app outside sandbox next.

GUI baseline verified via native accessibility: New Empty → saved/opened, Import Containers AVC+AC3 → 1 title/1 audio, AAC → actionable rejection with prior project retained. Confirmed rejected output and Media folders absent. GUI tool initially timed out; reset restored connection. 408 baseline tracked files indexed with SHA-256; all 285 Python files parsed without syntax errors. Release arm64 app built/ad-hoc signed, LaunchServices launch verified. Selected regression stopped at 2 macOS test-fixture path aliases; fixture now uses canonical `.resolve()` matching actual engine behavior. Full per-module regression started with structured results and raw logs.
