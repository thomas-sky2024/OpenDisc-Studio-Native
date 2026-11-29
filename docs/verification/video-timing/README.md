# Video timing import — 2026-11-29

## Reproduction

The reported MP4 has one H.264 High@4.0 video stream,1920x1080 progressive/yuv420p/BT.709 and no audio. Nominal rate24000/1001, average386665200/16127161: the relative rate difference is only3.1e-9. An exact metadata comparison alone does not establish VFR. However, all107407 packets were inspected:307 adjacent duplicate presentation timestamps,581 one-tick intervals and888 double-length intervals were found in sorted presentation order. DTS is nearly uniform, at3753–3755 ticks per packet with1/90000 timebase. The issue is the container presentation timeline, not a request to reduce resolution or blindly convert24fps.

## Correction

Container import now checks the full PTS grid (sorted to permit B-frame packet order), with at most one container tick of quantization error. Equal summaries no longer bypass actual irregular timing; differing summaries no longer reject genuinely regular timing by themselves. Missing/insufficient timestamps or a failed inspection remain blocked before output. The gate never retimes/encodes a user's media.

Raw AVC probe may report48000/1001 ticks rather than24000/1001 frames. The previous0.1-fps near48 threshold incorrectly chose24 for47.952; both probing and tsMuxeR configuration now select the correct fractional/integer nominal rate. Existing saved24fps projects are not silently rewritten.

## User-file preparation

A separate Annex B stream was explicitly copied into a workspace diagnostic folder. No picture was encoded. Original hash/mtime/size were checked unchanged. All107407 pictures were retained; a verification remux with explicit23.976 plus insertSEI/contSPS returned24000/1001 and4479.766944s in MPEG-TS. Re-extracted coded-picture NAL payload hashes matched byte for byte (107407 VCL units). The redundant verification media were removed; reports and the raw stream remain outside Git. A direct h264_metadata fixed-frame flag attempt failed validation and was not used; its empty output was removed.

The prepared raw stream is intended for Add AVC in the updated app, which recognizes23.976 and passes23.976 to tsMuxeR. Raw AVC discards the original MP4 timestamps; audio/subtitles must be checked for synchronization when attached. This file contains no audio. Import/mux success and decode checks do not establish complete GOP/HRD/BDA compliance or hardware playback.

## Verification

Targeted29 cases passed: PTS rounding/B-frame order, equal-summary VFR rejection, duplicates/missing/failed probes, cumulative drift, fractional/integer FPS and actual raw import. Real Apple SDK48 cases passed during packaging. Packaged0.4.4 also imports the actual raw stream at23.976 and rejects the original MP4 with a duplicate-PTS error. All120 Python modules/1395 cases passed, including10 platform skips. All31 relocated packaged workflows passed, including a real fractional-rate raw fixture. Full decode of the actual prepared stream completed107407 frames in4479.766958s with no decoder errors, no drops/duplicates. Original SHA256/size/mtime remained unchanged. App0.4.4/build13 isarm64, deep/strict ad-hoc signature verified;340 archived production-source files match the checkout.

Code commit:caf7b9a. No DMG, main-media encoding, physical burning or new authoring engine.

Package commit:bd2cad6. Artifact: `Native/dist/0.4.4-video-timing/OpenDisc Studio Native.app`. Software tests do not establish physical-player acceptance. No DMG.
