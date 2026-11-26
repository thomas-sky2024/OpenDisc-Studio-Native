# Milestone 1D+ — Professional profile inspection (GPL-3.0)

Base: M1D, with M1A/M1B retained. English UI additions (M1C skipped). Project menu → Authoring profile. Default for existing projects is Blu-ray HD. Select Inspect media for a read-only report, or import directly into the Disc workspace. Invalid/unsupported direct imports are blocked; valid paths are retained. Reports show actual values, external mastering suggestions, and whether the limitation is the standard or the current authoring engine. Export rechecks current files. UHD, Data, CD profiles are inspection only; do not try to export them. The original Prepare workspace is still present for explicit use, but direct import no longer automatically resamples WAV or extracts MP4 audio. Menu assets/subtitles can still be rendered by the original authoring engine. The existing muxer may adjust transport stream/headers; this is not byte-identical bitstream certification.

HD AVC and MVC remain existing authoring paths. MPEG-2/VC-1 are detected, not muxed; HEVC is recognized for UHD inspection only. No automatic container demux or multitrack selection. The full BD-ROM and UHD specifications are not incorporated; these are conservative metadata checks/reference presets, not certification, exhaustive allowed combinations or proof of hardware playback. Raw AVC timing can be ambiguous; MVC verification stays with existing pair checks. HDR10/HD audio metadata screening is limited; no HDR10+/DV/Atmos/DTS:X certification. Imported media inspection is synchronous (FFprobe timeout 20s per file); export inspection runs in worker thread. No real media burning was performed. Qt tests were not run (PySide6 unavailable in test environment). Existing project schema retains optional authoring_profile field; old versions ignore it. Save As for testing.

Reference public technical background: https://us.blu-raydisc.com/ultrahd-benefits/ ; https://journal.smpte.org/periodicals/SMPTE%20Motion%20Imaging%20Journal/125/5/12/ ; ITU-R BS.2159-3 (BD-ROM audio formats). Reference suggestions are not a replacement for full licensed specifications.

Run from M1DPlus directory with M1A venv:
```
PYTHONPATH=. ../OpenDisc-Studio-M1A/.venv/bin/python tests/test_milestone1dp_media.py -v
PYTHONPATH=. ../OpenDisc-Studio-M1A/.venv/bin/python tests/test_milestone1dp_gui.py -v
../OpenDisc-Studio-M1A/.venv/bin/python tools/inspect_media.py --profile bd-hd /path/to/master.hevc
OPENBDAUTH_FAKE_BURNER=1 ../OpenDisc-Studio-M1A/.venv/bin/python main.py
```
Inspection CLI exits 1 for blocked authoring, including inspection-only profiles. Use output text for guidance. No conversion command is executed.
