"""Canonical 44-byte RIFF/PCM WAV staging for tsMuxeR A_LPCM muxing. GPL-3.0."""
import hashlib
import os
import re
import struct
import tempfile
from pathlib import Path
from typing import Optional, Tuple

_PCM_SUBFORMAT_GUID = b"\x01\x00\x00\x00\x00\x00\x10\x00\x80\x00\x00\xaa\x00\x38\x9b\x71"
_COPY_CHUNK = 4 * 1024 * 1024


def inspect_pcm_wav(wav_path: str) -> Tuple[bool, int, int, int, int, int]:
    """Return (is_canonical_44, channels, sample_rate, bits_per_sample, data_offset, data_size)."""
    file_size = os.path.getsize(wav_path)
    with open(wav_path, "rb") as f:
        riff = f.read(12)
        if len(riff) < 12 or riff[:4] != b"RIFF" or riff[8:12] != b"WAVE":
            raise ValueError(f"Unsupported WAV container (expected RIFF/WAVE): {wav_path}")

        pos = 12
        fmt_info = None
        data_offset = None
        data_size = None

        while pos + 8 <= file_size:
            f.seek(pos)
            header = f.read(8)
            if len(header) < 8:
                break
            cid = header[:4]
            csz = struct.unpack_from("<I", header, 4)[0]
            payload_pos = pos + 8
            if cid == b"fmt ":
                if csz < 16 or payload_pos + csz > file_size:
                    raise ValueError(f"Invalid WAV fmt chunk: {wav_path}")
                fmt_bytes = f.read(min(csz, 64))
                w_format, channels, sample_rate, _byte_rate, _block_align, bits = struct.unpack_from("<HHIIHH", fmt_bytes, 0)
                if w_format == 0xFFFE:
                    if csz < 40 or len(fmt_bytes) < 40:
                        raise ValueError(f"Invalid WAVE_FORMAT_EXTENSIBLE header: {wav_path}")
                    valid_bits = struct.unpack_from("<H", fmt_bytes, 18)[0]
                    subformat = fmt_bytes[24:40]
                    if subformat != _PCM_SUBFORMAT_GUID:
                        raise ValueError(f"Unsupported non-PCM extensible WAV subformat: {wav_path}")
                    if valid_bits and valid_bits != bits:
                        bits = valid_bits
                elif w_format != 1:
                    raise ValueError(f"Unsupported non-PCM WAV format tag 0x{w_format:04x}: {wav_path}")
                if bits not in (16, 24) or channels < 1 or sample_rate <= 0:
                    raise ValueError(f"Unsupported LPCM parameters ({bits}-bit, {channels} ch, {sample_rate} Hz): {wav_path}")
                fmt_info = (w_format, csz, channels, sample_rate, bits)
            elif cid == b"data":
                data_offset = payload_pos
                data_size = min(csz, max(0, file_size - payload_pos))
                break

            pos = payload_pos + csz + (csz & 1)

    if fmt_info is None or data_offset is None or data_size is None:
        raise ValueError(f"Incomplete WAV header (missing fmt or data chunk): {wav_path}")

    w_format, fmt_size, channels, sample_rate, bits = fmt_info
    block_align = channels * (bits // 8)
    # Trim any trailing non-aligned pad byte
    data_size = (data_size // block_align) * block_align
    is_canonical = (w_format == 1 and fmt_size == 16 and data_offset == 44)
    return is_canonical, channels, sample_rate, bits, data_offset, data_size


def ensure_canonical_pcm_wav(wav_path: str, work_dir: Optional[str] = None) -> str:
    """
    tsMuxeR mis-aligns 24-bit LPCM when a WAV uses WAVE_FORMAT_EXTENSIBLE (0xFFFE)
    or metadata chunks (bext/JUNK/LIST) before 'data'. Stream-copy the exact PCM
    samples into a canonical 44-byte RIFF/PCM WAV inside work_dir when needed.
    """
    if not os.path.isfile(wav_path):
        return wav_path

    is_canonical, channels, sample_rate, bits, data_offset, data_size = inspect_pcm_wav(wav_path)
    if is_canonical:
        return wav_path

    target_dir = work_dir or tempfile.gettempdir()
    os.makedirs(target_dir, exist_ok=True)
    st = os.stat(wav_path)
    key = f"{os.path.abspath(wav_path)}:{st.st_size}:{st.st_mtime_ns}".encode("utf-8")
    digest = hashlib.sha256(key).hexdigest()[:12]
    stem = re.sub(r"[^a-zA-Z0-9_\-]", "_", Path(wav_path).stem) or "audio"
    out_path = os.path.join(target_dir, f"{stem}_{digest}_pcm.wav")

    expected_size = 44 + data_size
    if os.path.isfile(out_path) and os.path.getsize(out_path) == expected_size:
        return out_path

    if expected_size > 0xFFFFFFFF:
        raise ValueError(f"Canonical WAV exceeds 4 GB RIFF limit: {wav_path}")

    block_align = channels * (bits // 8)
    byte_rate = sample_rate * block_align
    fmt = struct.pack("<HHIIHH", 1, channels, sample_rate, byte_rate, block_align, bits)
    header = (
        b"RIFF"
        + struct.pack("<I", 36 + data_size)
        + b"WAVEfmt "
        + struct.pack("<I", 16)
        + fmt
        + b"data"
        + struct.pack("<I", data_size)
    )

    tmp_path = out_path + ".tmp"
    with open(wav_path, "rb") as fin, open(tmp_path, "wb") as fout:
        fout.write(header)
        fin.seek(data_offset)
        remaining = data_size
        while remaining > 0:
            chunk = fin.read(min(_COPY_CHUNK, remaining))
            if not chunk:
                break
            fout.write(chunk)
            remaining -= len(chunk)
        if remaining != 0:
            raise ValueError(f"Truncated WAV data chunk while staging {wav_path}")
    os.replace(tmp_path, out_path)
    return out_path
