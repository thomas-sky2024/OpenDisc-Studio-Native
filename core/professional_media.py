# Local Milestone 1D+ (GPL-3.0).
"""Read-only metadata screening and external mastering advice, not certification."""
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import subprocess
from core.media_preflight import probe, AUDIO_CODECS
from modules.external_tools import find_tool, FFPROBE

PROFILES = {
    'bd-hd': 'Blu-ray HD / AVC (BDMV)',
    'bd-3d': 'Blu-ray 3D / MVC (BDMV)',
    'uhd': 'Ultra HD Blu-ray / HEVC (inspection only)',
    'data': 'Data Disc (inspection only)',
    'cd-da': 'Audio CD (inspection only)',
}
AUTHORING_PROFILES = {'bd-hd', 'bd-3d'}
HD_VIDEO = {'h264', 'mpeg2video', 'vc1'}
BD_AUDIO = {'ac3', 'eac3', 'dts', 'truehd', 'pcm_s16le', 'pcm_s24le'}
VIDEO_NATIVE = {'.264', '.h264', '.avc', '.m2ts'}
AUDIO_NATIVE = set(AUDIO_CODECS)
FPS_24 = {Fraction(24), Fraction(24000,1001)}
FPS_50_60 = {Fraction(50), Fraction(60000,1001), Fraction(60)}
FPS_25_30 = {Fraction(25), Fraction(30000,1001), Fraction(30)}

@dataclass(frozen=True)
class Notice:
    status: str
    field: str
    actual: str
    advice: str

@dataclass(frozen=True)
class Report:
    profile: str
    path: str
    notices: tuple

    @property
    def blocked(self):
        return any(n.status in {'NON-COMPLIANT', 'NOT IMPLEMENTED', 'INPUT ERROR'} for n in self.notices)

    def text(self):
        lines = [f'Profile: {PROFILES.get(self.profile, self.profile)}', f'File: {self.path}']
        for n in self.notices:
            lines.append(f'[{n.status}] {n.field}: {n.actual}\nExternal recommendation: {n.advice}')
        lines.append('Original media is never transcoded by this check. Metadata screening only; not BDA certification.')
        return '\n\n'.join(lines)


def _int(v):
    try: return int(v)
    except (ValueError, TypeError, OverflowError): return 0


def _fps(v):
    try: return Fraction(str(v))
    except (ValueError, ZeroDivisionError, TypeError): return Fraction(0)


def video_advice(s, profile):
    fps = _fps(s.get('r_frame_rate')) or _fps(s.get('avg_frame_rate'))
    if profile == 'uhd':
        return ('External HEVC encoder (e.g. x265): 3840x2160, Main 10, 4:2:0 10-bit, '
                'High Tier Level 5.1, preserve a supported source frame rate (23.976/24/25/50/59.94/60p). '
                'For an HDR10 master only: BT.2020, PQ/ST 2084 and original mastering metadata. '
                'Set GOP, HRD/VBV and bitrate for the target disc; no forced HDR conversion.')
    if profile == 'bd-3d':
        return ('External MVC-capable encoder: paired 1920x1080 AVC base + MVC dependent view, '
                '23.976p or 24p, 8-bit 4:2:0, matching timing and frame counts. Do not convert 2D into fake MVC.')
    if fps in {Fraction(25), Fraction(50)}:
        mode = '1280x720p50 or 1920x1080i50 if the source workflow calls for interlacing'
    elif fps in {Fraction(30000,1001), Fraction(60000,1001), Fraction(30), Fraction(60)}:
        mode = '1280x720p59.94 or 1920x1080i59.94 if appropriate; handle integer 30/60 cadence explicitly'
    else:
        mode = '1920x1080p23.976 or p24 matching the source cadence'
    return (f'External x264 Blu-ray-compatible preset: {mode}; High Profile Level 4.1, '
            '8-bit 4:2:0, BT.709 for HD SDR, maximum AVC video bitrate 40 Mb/s, '
            'Blu-ray-compatible GOP and HRD/VBV. Preserve aspect ratio and avoid unnecessary frame-rate conversion. '
            'Export raw .264; if already compliant, demux instead of re-encoding.')


def audio_advice(s, profile):
    if profile == 'cd-da':
        return 'External lossless WAV: stereo PCM 16-bit/44.1 kHz; dither only when reducing bit depth.'
    return ('External WAV LPCM signed 16/24-bit, 48 kHz (96/192 kHz when source and channel limits permit); '
            'retain source channels and sample rate where legal. For broad compatibility use AC-3 48 kHz '
            'up to 640 kb/s. Preserve compliant TrueHD/DTS-HD streams with their required core/companion; '
            'do not convert lossless audio to AAC or upsample for its own sake.')


def inspect_streams(path, streams, profile, kind=None, *, mvc_hint=False):
    notes = []
    ext = Path(path).suffix.lower()
    def add(status, field, actual, advice):
        notes.append(Notice(status, field, str(actual), advice))
    if profile not in PROFILES:
        add('INPUT ERROR','Profile',profile,'Select a known disc profile.')
        return Report(profile,path,tuple(notes))
    if profile == 'data':
        add('NOT IMPLEMENTED','Data authoring', ext or 'any extension','Keep original file. Data disc playback depends on the player; data authoring is not implemented here.')
        return Report(profile,path,tuple(notes))
    if profile not in AUTHORING_PROFILES:
        add('NOT IMPLEMENTED','Authoring engine',PROFILES[profile],'Inspect only; use a compatible external authoring tool. Do not encode merely to work around missing application support.')
    if kind == 'mvc':
        add('UNVERIFIED','MVC dependent view',ext,'Use the existing MVC pair validator; metadata alone cannot establish frame pairing.')
        return Report(profile,path,tuple(notes))
    if kind == 'subtitle' and ext == '.srt':
        add('UNVERIFIED','Subtitle','SRT','SRT is rendered to PGS by the subtitle engine; confirm timing and text.')
        return Report(profile,path,tuple(notes))
    media = [s for s in streams if s.get('codec_type') in {'video','audio','subtitle'} and not (s.get('codec_type')=='video' and (s.get('disposition') or {}).get('attached_pic'))]
    chosen = [s for s in media if kind is None or s.get('codec_type') == kind]
    if not chosen:
        add('INPUT ERROR','Stream',kind or 'media','Select a readable file containing the required stream.')
    if kind and len(chosen)>1 and not (kind=='audio' and {s.get('codec_name') for s in chosen} <= {'ac3','truehd'} and ext in {'.thd','.truehd'}):
        add('NOT IMPLEMENTED','Stream selection',len(chosen),'Demux the intended track externally without transcoding; this authoring path cannot choose a track index.')
    if kind is None and profile in AUTHORING_PROFILES:
        add('NOT IMPLEMENTED','Container import',ext,'Demux the intended tracks externally with stream copy; import separate video, audio and subtitle files.')
    for s in chosen:
        t, c = s.get('codec_type'), s.get('codec_name') or 'unknown'
        if t == 'video':
            advice = video_advice(s,profile)
            if profile == 'cd-da':
                add('NON-COMPLIANT','Video',c,'Audio CD contains no video. Use stereo PCM audio.'); continue
            valid = {'hevc'} if profile=='uhd' else ({'h264'} if profile=='bd-3d' else HD_VIDEO)
            if c not in valid:
                add('NON-COMPLIANT','Video codec',c,advice); continue
            if profile in AUTHORING_PROFILES and (c!='h264' or ext not in VIDEO_NATIVE):
                add('NOT IMPLEMENTED','Video authoring input',f'{c} / {ext}', 'Codec may be legal in the standard; current mux path accepts AVC raw/.m2ts only. Demux AVC with stream copy; do not re-encode another legal codec solely for inspection.')
            w,h = _int(s.get('width')), _int(s.get('height'))
            r = _fps(s.get('r_frame_rate')) or _fps(s.get('avg_frame_rate'))
            pix, field, level = s.get('pix_fmt'), s.get('field_order'), _int(s.get('level'))
            if profile == 'uhd':
                if (w,h)!=(3840,2160): add('UNVERIFIED','UHD reference raster',f'{w}x{h}',advice)
                if pix and pix!='yuv420p10le' and pix!='yuv420p10be': add('NON-COMPLIANT','Pixel format',pix,advice)
                if r and r not in FPS_24|FPS_50_60|{Fraction(25)}: add('UNVERIFIED','Frame rate',r,advice)
                if field and field not in {'progressive','unknown'}: add('NON-COMPLIANT','Scan',field,advice)
                if s.get('profile') and s['profile'] != 'Main 10': add('UNVERIFIED','HEVC profile',s['profile'],advice)
                if level > 153: add('NON-COMPLIANT','HEVC level',level,advice)
                if s.get('color_transfer')=='smpte2084' and s.get('color_primaries')!='bt2020': add('UNVERIFIED','HDR signalling',s.get('color_primaries'),advice)
            elif c=='h264':
                if w and h and (w,h) not in {(1920,1080),(1440,1080),(1280,720),(720,576),(720,480)}: add('NON-COMPLIANT','Raster',f'{w}x{h}',advice)
                if pix and pix not in {'yuv420p','yuvj420p'}: add('NON-COMPLIANT','Pixel format',pix,advice)
                if level>41: add('NON-COMPLIANT','AVC level',level/10,advice)
                if h==1080 and field=='progressive' and r and r not in FPS_24:
                    # Existing upstream raw AVC/MVC probe corrects doubled rates and MVC 25fps placeholders.
                    ambiguous = ext in {'.264','.avc','.h264'} and (r in {Fraction(48),Fraction(48000,1001)} or (mvc_hint and r==25))
                    add('UNVERIFIED' if ambiguous else 'NON-COMPLIANT','1080 progressive rate',r,advice)
                if h==720 and r and r not in FPS_24|{Fraction(50),Fraction(60000,1001)}: add('UNVERIFIED','720p rate',r,advice)
                if profile=='bd-3d' and (w,h)!=(1920,1080): add('NON-COMPLIANT' if w and h else 'UNVERIFIED','MVC base raster',f'{w}x{h}',advice)
            if not w or not h or not r or not pix: add('UNVERIFIED','Missing metadata','raster/rate/pixel format',advice)
            add('UNVERIFIED','Bitstream',f'{c}; {w}x{h}; {r} fps; {pix}; level={level}', 'Check full GOP, HRD/VBV, timing, peak/combined bitrate and color metadata externally; metadata is not conformance.')
        elif t=='audio':
            advice = audio_advice(s,profile)
            rate,ch = _int(s.get('sample_rate')), _int(s.get('channels'))
            if profile=='cd-da':
                if c!='pcm_s16le' or (rate and rate!=44100) or (ch and ch!=2): add('NON-COMPLIANT','CD-DA audio',f'{c}, {rate} Hz, {ch} ch',advice)
            else:
                if c not in BD_AUDIO:
                    add('NON-COMPLIANT','Audio codec',c,advice); continue
                if rate and rate not in ({48000} if c in {'ac3','eac3'} else {48000,96000,192000}): add('NON-COMPLIANT','Sample rate',rate,advice)
                max_ch = 6 if c=='ac3' or (c.startswith('pcm_') and rate==192000) else 8
                if ch>max_ch: add('NON-COMPLIANT','Channel count',ch,advice)
                if c=='ac3' and _int(s.get('bit_rate'))>640000: add('NON-COMPLIANT','AC-3 bitrate',s.get('bit_rate'),advice)
                if profile in AUTHORING_PROFILES and (ext not in AUDIO_NATIVE or (c not in AUDIO_CODECS.get(ext,set()) and not (c=='ac3' and ext in {'.thd','.truehd'} and any(t.get('codec_name')=='truehd' for t in chosen)))): add('NOT IMPLEMENTED','Audio authoring input',f'{c} / {ext}', 'Extract a compatible elementary track externally with stream copy, or export a compliant WAV without resampling when PCM is already valid.')
            add('UNVERIFIED','Audio stream',f'{c}; {rate} Hz; {ch} ch; {s.get("profile", "unknown profile")}', 'Check channel layout, exact bit depth and required HD audio core/extension externally. '+advice)
        elif t=='subtitle' and (c!='hdmv_pgs_subtitle' or ext!='.sup'):
            add('NOT IMPLEMENTED','Subtitle input',f'{c} / {ext}','Use PGS .sup or text .srt for rendering to PGS; check timing.')
    if not notes: add('UNVERIFIED','Metadata','No definite mismatch detected','Full bitstream validation is still required.')
    return Report(profile,path,tuple(notes))


def inspect_file(path, profile, kind=None, *, probe_fn=None, mvc_hint=False):
    path = str(path)
    try:
        if not Path(path).is_file() or Path(path).stat().st_size==0:
            raise ValueError('Missing or empty input file')
        if profile!='data' and kind=='subtitle' and Path(path).suffix.lower()=='.srt':
            from modules.subtitles.srt_to_sup import parse_srt_file
            if not parse_srt_file(path): raise ValueError('SRT contains no usable cues')
        if profile=='data' or kind=='mvc' or (kind=='subtitle' and Path(path).suffix.lower()=='.srt'):
            return inspect_streams(path,[],profile,kind,mvc_hint=mvc_hint)
        if probe_fn is None:
            exe=find_tool(FFPROBE)
            if not exe: raise ValueError('ffprobe unavailable')
            streams=probe(path,exe)
        else: streams=probe_fn(path)
        return inspect_streams(path,streams,profile,kind,mvc_hint=mvc_hint)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        return Report(profile,path,(Notice('INPUT ERROR','Read/probe',str(e)[:500],'Check file and FFprobe installation; no encoding has been performed.'),))


def project_reports(project, *, probe_fn=None):
    profile=project.authoring_profile
    if profile not in AUTHORING_PROFILES:
        yield Report(profile,'Project',(Notice('NOT IMPLEMENTED','Export profile',profile,'This profile is inspection only; export is disabled.'),))
    if profile=='bd-3d' and not any(f.video_mvc for f in project.films):
        yield Report(profile,'Project',(Notice('NON-COMPLIANT','MVC dependent view','Missing','Import a correctly paired AVC/MVC master.'),))
    for film in project.films:
        for path,kind in [(film.video_base,'video'),(film.video_mvc,'mvc')]+[(t.path,'audio') for t in film.audio_tracks]+[(t.path,'subtitle') for t in film.subtitle_tracks]:
            if path: yield inspect_file(path,profile,kind,probe_fn=probe_fn,mvc_hint=bool(film.video_mvc))
