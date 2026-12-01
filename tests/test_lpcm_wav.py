"""Canonical RIFF/PCM WAV staging and tsMuxeR 24-bit LPCM parity tests. GPL-3.0."""
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from core.meta_builder import MetaBuilder
from core.project_state import ProjectState
from modules.lpcm_wav import ensure_canonical_pcm_wav, inspect_pcm_wav

ROOT = Path(__file__).resolve().parents[1]
_PCM_GUID = b"\x01\x00\x00\x00\x00\x00\x10\x00\x80\x00\x00\xaa\x00\x38\x9b\x71"


def _canonical_wav_bytes(pcm: bytes, channels: int = 2, rate: int = 48000, bits: int = 24) -> bytes:
    align = channels * (bits // 8)
    fmt = struct.pack("<HHIIHH", 1, channels, rate, rate * align, align, bits)
    return (
        b"RIFF"
        + struct.pack("<I", 36 + len(pcm))
        + b"WAVEfmt "
        + struct.pack("<I", 16)
        + fmt
        + b"data"
        + struct.pack("<I", len(pcm))
        + pcm
    )


def _extensible_bext_wav_bytes(pcm: bytes, channels: int = 2, rate: int = 48000, bits: int = 24) -> bytes:
    align = channels * (bits // 8)
    fmt_ext = (
        struct.pack("<HHIIHH", 0xFFFE, channels, rate, rate * align, align, bits)
        + struct.pack("<HH", 22, bits)
        + struct.pack("<I", 0x3)
        + _PCM_GUID
    )
    bext = b"bext" + struct.pack("<I", 602) + b"\x00" * 602
    junk = b"JUNK" + struct.pack("<I", 28) + b"\x00" * 28
    body = b"WAVE" + junk + b"fmt " + struct.pack("<I", len(fmt_ext)) + fmt_ext + bext + b"data" + struct.pack("<I", len(pcm)) + pcm
    return b"RIFF" + struct.pack("<I", len(body)) + body


class LpcmWavTests(unittest.TestCase):
    def test_canonical_wav_is_reused_without_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pcm = bytes((i * 17) & 0xFF for i in range(48000 * 6))
            wav = root / "clean.wav"
            wav.write_bytes(_canonical_wav_bytes(pcm))
            work = root / "work"
            work.mkdir()
            self.assertEqual(ensure_canonical_pcm_wav(str(wav), str(work)), str(wav))
            self.assertEqual(list(work.iterdir()), [])

    def test_extensible_bext_wav_stages_exact_pcm_and_rejects_float(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pcm = bytes(((i * 31) ^ 0x5A) & 0xFF for i in range(48000 * 6))
            ext_wav = root / "daw_export.wav"
            ext_wav.write_bytes(_extensible_bext_wav_bytes(pcm))
            is_canon, ch, sr, bits, off, size = inspect_pcm_wav(str(ext_wav))
            self.assertFalse(is_canon)
            self.assertEqual((ch, sr, bits, size), (2, 48000, 24, len(pcm)))
            self.assertNotEqual(off, 44)

            work = root / "work"
            staged = Path(ensure_canonical_pcm_wav(str(ext_wav), str(work)))
            self.assertNotEqual(staged, ext_wav)
            self.assertTrue(staged.parent == work)
            s_canon, _, _, _, s_off, s_size = inspect_pcm_wav(str(staged))
            self.assertTrue(s_canon)
            self.assertEqual((s_off, s_size), (44, len(pcm)))
            self.assertEqual(staged.read_bytes()[44:], pcm)

            # MetaBuilder wires staged canonical WAV path into job.meta
            proj = ProjectState()
            proj.video_base = str(root / "v.264")
            proj.audio_tracks.append({"path": str(ext_wav), "lang": "eng"})
            meta = MetaBuilder(proj, lpcm_dir=str(work)).generate_title_meta_content(proj)
            self.assertIn(str(staged).replace("\\", "/"), meta)

            # Reject IEEE float (wFormatTag = 3)
            flt = root / "float.wav"
            fmt = struct.pack("<HHIIHH", 3, 2, 48000, 48000 * 8, 8, 32)
            flt.write_bytes(b"RIFF" + struct.pack("<I", 44) + b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", 8) + b"\x00" * 8)
            with self.assertRaisesRegex(ValueError, "non-PCM"):
                ensure_canonical_pcm_wav(str(flt), str(work))

    def test_tsmuxer_muxes_staged_24bit_lpcm_bit_exact(self):
        ffmpeg = ROOT / "tools" / "macos" / "ffmpeg"
        tsmuxer = ROOT / "tools" / "macos" / "tsMuxeR"
        if not (ffmpeg.exists() and tsmuxer.exists()):
            self.skipTest("Bundled ffmpeg/tsMuxeR required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1 second of recognizable 24-bit ramp pattern (not zero, odd offset in extensible WAV)
            pcm = bytearray()
            for n in range(48000):
                left = ((n * 73) % 400000) - 200000
                right = -left
                pcm.extend(int(left).to_bytes(3, "little", signed=True))
                pcm.extend(int(right).to_bytes(3, "little", signed=True))
            pcm_bytes = bytes(pcm)

            ext_wav = root / "ext.wav"
            ext_wav.write_bytes(_extensible_bext_wav_bytes(pcm_bytes))
            staged = ensure_canonical_pcm_wav(str(ext_wav), str(root / "work"))

            vid = root / "v.264"
            subprocess.run(
                [str(ffmpeg), "-v", "error", "-f", "lavfi", "-i", "color=s=1920x1080:r=24",
                 "-frames:v", "24", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-f", "h264", str(vid)],
                check=True
            )
            meta = root / "job.meta"
            meta.write_text(
                f'MUXOPT --blu-ray\nV_MPEG4/ISO/AVC, "{vid}", fps=24, insertSEI, contSPS\nA_LPCM, "{staged}", lang=eng\n',
                encoding="utf-8"
            )
            out = root / "bdmv"
            subprocess.run([str(tsmuxer), str(meta), str(out)], check=True, capture_output=True)
            dec = subprocess.run(
                [str(ffmpeg), "-v", "error", "-i", str(out / "BDMV" / "STREAM" / "00000.m2ts"),
                 "-map", "0:a:0", "-f", "s24le", "-acodec", "pcm_s24le", "pipe:1"],
                check=True, capture_output=True
            )
            self.assertEqual(dec.stdout, pcm_bytes)


if __name__ == "__main__":
    unittest.main()
