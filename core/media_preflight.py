# Modified 2026-11-25 for local Milestone 1D (GPL-3.0).
"""Read-only, bounded metadata scan before authoring. Not a BD conformance certifier."""
import json
import os
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Optional

from core.media_paths import (media_refs, MEDIA_VIDEO, MEDIA_VIDEO_MVC, MEDIA_AUDIO,
                              MEDIA_SUBTITLE, MEDIA_BG_IMAGE, MEDIA_BG_VIDEO, MEDIA_BG_AUDIO)
from modules.external_tools import FFPROBE, NO_CONSOLE, find_tool
from core.translations import tr

AUDIO_CODECS = {'.wav': {'pcm_s16le', 'pcm_s24le', 'pcm_s32le', 'pcm_f32le', 'pcm_f64le'},
                '.ac3': {'ac3', 'eac3'}, '.eac3': {'ac3', 'eac3'}, '.ec3': {'ac3', 'eac3'},
                '.dts': {'dts'}, '.dtshd': {'dts'}, '.dts-hd': {'dts'},
                '.thd': {'truehd', 'mlp'}, '.truehd': {'truehd', 'mlp'}, '.mlp': {'mlp'}}

@dataclass(frozen=True)
class Finding:
    level: str
    code: str
    path: str
    node_id: str
    detail: str = ''

    def text(self, lang=None):
        return f'[{self.level.upper()}] {self.path}: ' + tr('m1d_' + self.code, lang, detail=self.detail)


def probe(path: str, executable: str, timeout: float = 20) -> list:
    result = subprocess.run([executable, '-v', 'error', '-probesize', '10000000',
                             '-analyzeduration', '10000000', '-show_streams', '-of', 'json',
                             os.path.abspath(path)], capture_output=True, text=True, timeout=timeout,
                            **NO_CONSOLE)
    if result.returncode != 0:
        raise ValueError((result.stderr or 'ffprobe failed').strip()[:500])
    streams = json.loads(result.stdout)['streams']
    if not isinstance(streams, list) or any(not isinstance(s, dict) for s in streams):
        raise ValueError('Invalid ffprobe stream response')
    return streams


def _number(value):
    try:
        return int(value)
    except (ValueError, TypeError, OverflowError):
        return 0


def _rate(value):
    try:
        f = float(Fraction(str(value)))
        return f if 0 < f < 1000 else 0
    except (ValueError, ZeroDivisionError, OverflowError):
        return 0


def scan_project(project, *, probe_fn: Optional[Callable] = None, progress: Optional[Callable] = None):
    """Re-read every distinct media path once; never transcode, mutate the graph or write media.

    Definite input/authoring mismatches block export. Metadata-only compatibility concerns
    are warnings; MVC pairing stays with the existing upstream verifier.
    """
    findings = []
    executable = find_tool(FFPROBE) if probe_fn is None else None
    cache = {}
    refs = media_refs(project)
    # media_refs intentionally omits empty paths; explicitly reject empty track entries.
    for film in project.films:
        for track in film.audio_tracks + film.subtitle_tracks:
            if not track.path:
                findings.append(Finding('error', 'empty_track', film.name, film.id))
    for ref in refs:
        if progress:
            progress(ref.path)
        path = ref.path
        def add(level, code, detail=''):
            findings.append(Finding(level, code, path, ref.owner_id, detail))
        try:
            if not os.path.isfile(path):
                add('error', 'missing'); continue
            if os.path.getsize(path) == 0:
                add('error', 'empty'); continue
        except OSError as exc:
            add('error', 'probe_failed', str(exc)); continue
        # Keep existing MVC verifier; ffprobe does not reliably identify dependent views.
        if ref.kind == MEDIA_VIDEO_MVC:
            add('info', 'mvc_skipped'); continue
        if ref.kind in (MEDIA_BG_IMAGE, 'script_state', 'script_popup'):
            try:
                from PIL import Image
                with Image.open(path) as im:
                    if ref.kind != MEDIA_BG_IMAGE and (im.format != 'PNG' or not 0 < im.width <= 1920 or not 0 < im.height <= 1080):
                        raise ValueError('Script button states require PNG artwork within the 1920x1080 canvas')
                    im.verify()
            except Exception as exc:
                add('error', 'probe_failed', str(exc)[:500])
            continue
        ext = os.path.splitext(path)[1].lower()
        if ref.kind == MEDIA_SUBTITLE and ext == '.srt':
            try:
                from modules.subtitles.srt_to_sup import parse_srt_file
                if not parse_srt_file(path):
                    add('error', 'srt_empty')
                else:
                    add('info', 'srt_convert')
            except Exception as exc:
                add('error', 'probe_failed', str(exc)[:500])
            continue
        key = os.path.realpath(path)
        if key not in cache:
            try:
                if probe_fn is None and not executable:
                    raise ValueError('ffprobe not found')
                cache[key] = (probe_fn(path) if probe_fn else probe(path, executable), None)
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
                cache[key] = (None, str(exc)[:500])
        streams, failure = cache[key]
        if failure is not None:
            add('error', 'probe_failed', failure); continue
        kind = ('video' if ref.kind in (MEDIA_VIDEO, MEDIA_BG_VIDEO) else
                'audio' if ref.kind in (MEDIA_AUDIO, MEDIA_BG_AUDIO) else 'subtitle')
        candidates = [s for s in streams if s.get('codec_type') == kind and
                      not (kind == 'video' and s.get('disposition', {}).get('attached_pic'))]
        if not candidates:
            add('error', 'no_stream', kind); continue
        # A TrueHD file may contain an AC-3 core listed first by ffprobe.
        # Prefer a stream matching the mux declaration, but warn about ambiguity.
        expected = ({'h264'} if ref.kind == MEDIA_VIDEO else
                    AUDIO_CODECS.get(ext, set()) if ref.kind == MEDIA_AUDIO else
                    {'hdmv_pgs_subtitle'} if ref.kind == MEDIA_SUBTITLE else set())
        stream = next((s for s in candidates if s.get('codec_name') in expected), candidates[0])
        codec = str(stream.get('codec_name') or 'unknown').lower()
        add('info', 'stream', f'{kind}: {codec}')
        if ref.kind in (MEDIA_VIDEO, MEDIA_AUDIO, MEDIA_SUBTITLE) and len(candidates) > 1:
            add('warning', 'multiple', str(len(candidates)))
        if ref.kind == MEDIA_BG_VIDEO and (codec != 'h264' or ext not in {'.264', '.h264', '.avc'}):
            add('error', 'motion_avc', f'{ext}: {codec}'); continue
        if ref.kind == MEDIA_VIDEO:
            # MetaBuilder always declares V_MPEG4/ISO/AVC, even for M2TS.
            if codec != 'h264':
                add('error', 'video_codec', codec); continue
            w, h = _number(stream.get('width')), _number(stream.get('height'))
            rate = _rate(stream.get('r_frame_rate')) or _rate(stream.get('avg_frame_rate'))
            field = stream.get('field_order')
            pix = str(stream.get('pix_fmt') or '')
            level = _number(stream.get('level'))
            if (w, h) not in {(1920,1080),(1440,1080),(1280,720),(720,576),(720,480)}:
                add('warning', 'resolution', f'{w}x{h}')
            if pix and pix not in {'yuv420p', 'yuvj420p'}:
                add('warning', 'pixel', pix)
            if level > 41:
                add('warning', 'level', str(level / 10))
            if h == 1080 and field == 'progressive' and rate >= 24.8 and not 47 <= rate <= 48.5:
                add('warning', 'frame_rate', f'{rate:.3f} fps')
            if not w or not h or not rate:
                add('warning', 'metadata_unknown')
        elif ref.kind == MEDIA_AUDIO:
            allowed = AUDIO_CODECS.get(ext)
            if not allowed or codec not in allowed:
                add('error', 'audio_codec', f'{ext}: {codec}'); continue
            sample = _number(stream.get('sample_rate'))
            channels = _number(stream.get('channels'))
            if sample and sample not in {48000, 96000, 192000}:
                add('warning', 'sample_rate', f'{sample} Hz')
            if channels > 8:
                add('warning', 'channels', str(channels))
            if ext == '.wav' and codec not in {'pcm_s16le', 'pcm_s24le'}:
                add('warning', 'pcm', codec)
            if not sample or not channels:
                add('warning', 'metadata_unknown')
        elif ref.kind == MEDIA_SUBTITLE and (ext != '.sup' or codec != 'hdmv_pgs_subtitle'):
            add('error', 'subtitle_codec', f'{ext}: {codec}')
    return findings


def report_lines(findings, lang=None):
    yield from (f.text(lang) for f in findings)
    yield tr('m1d_summary', lang, errors=sum(f.level == 'error' for f in findings),
             warnings=sum(f.level == 'warning' for f in findings))


def export_gate(project, log, lang=None):
    """Return false before muxing if the current inputs cannot be authored."""
    log(tr('m1d_start', lang))
    findings = scan_project(project, progress=lambda path: log(tr('m1d_scanning', lang, detail=path)))
    for line in report_lines(findings, lang):
        log(line)
    return not any(f.level == 'error' for f in findings)
