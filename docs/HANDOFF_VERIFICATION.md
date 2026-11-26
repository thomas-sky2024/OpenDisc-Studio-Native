# Historical Linux handoff log

Current Mac verification is in [NATIVE_AUDIT.md](NATIVE_AUDIT.md). The supplied GitHub handoff ZIP contains 408 baseline files here; the 404 count below is the previous author’s snapshot count.

# Original handoff verification

Fresh local verification, Linux x86_64:
- `PYTHONPATH=. python tests/test_native_bridge.py -v`: 5 passed.
- `PYTHONPATH=. python tests/test_native_n2.py -v`: 6 passed (real synthetic FFmpeg AVC/AC-3 sample and AAC rejection/rollback).
- `cd Native && swift test`: 7 XCTest passed using Swift 6.2.1.
- `bash -n` checked both packaging scripts individually.

The 404-file baseline is the supplied N2 ZIP; no implementation changes were made for this handoff. Not run: full S suite, Apple SDK build, actual GUI/playback, CI, physical disc tests, notarization. The GitHub Actions native workflow is a manual development check and has not run here.
