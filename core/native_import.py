"""Native import: explicit stream-copy, immutable originals, strict profile gate."""
from pathlib import Path
import math, subprocess, re
from core.media_preflight import probe
from core.professional_media import inspect_file, inspect_streams
from core.disc_model import FilmNode, Track, new_id
from modules.external_tools import find_tool, FFMPEG, FFPROBE
from modules.video_tools import VideoTools

RAW={'.264','.h264','.avc'}
CONTAINERS={'.mp4','.mov','.mkv','.m2ts','.ts','.m4v'}
AUDIO={'ac3':'.ac3','eac3':'.eac3','dts':'.dts','pcm_s16le':'.wav','pcm_s24le':'.wav'}
SUB={'hdmv_pgs_subtitle':'.sup','subrip':'.srt'}

def checked(path,kind):
    r=inspect_file(str(path),'bd-hd',kind)
    if r.blocked: raise ValueError(r.text())

def make_film(source, assets, *, copy_containers=False):
    src=Path(source); ext=src.suffix.lower()
    film=FilmNode(new_id('film'),name=src.stem)
    duration = None
    if ext in RAW:
        checked(src,'video'); film.video_base=str(src)
    elif ext in CONTAINERS:
        if not copy_containers: raise ValueError(f'{src.name}: container requires explicit lossless stream-copy import. Choose Import Containers or demux externally. No transcoding.')
        ffprobe=find_tool(FFPROBE); ffmpeg=find_tool(FFMPEG)
        if not ffprobe or not ffmpeg: raise ValueError('FFmpeg and FFprobe are required for stream-copy import')
        streams=probe(str(src),ffprobe)
        videos=[s for s in streams if s.get('codec_type')=='video' and not (s.get('disposition') or {}).get('attached_pic')]
        if len(videos)!=1: raise ValueError(f'{src.name}: select a container with exactly one video stream; demux multi-video or MVC externally.')
        v=videos[0]; extlist=[(v,'.264','video')]
        try:
            duration = float(v.get('duration') or 0)
        except (TypeError, ValueError):
            pass
        for s in streams:
            kind=s.get('codec_type'); codec=s.get('codec_name')
            if kind not in ('audio','subtitle'): continue
            suffix=(AUDIO if kind=='audio' else SUB).get(codec)
            if not suffix: raise ValueError(f'{src.name}: stream {s.get("index")} ({codec}) not supported by lossless Blu-ray import. Prepare compliant audio/subtitle externally; AAC is not Blu-ray HD audio. Use an externally prepared 48 kHz LPCM or AC-3 master where appropriate. No track silently dropped.')
            extlist.append((s,suffix,kind))
        for s,suffix,kind in extlist:
            r=inspect_streams(str(src.with_suffix(suffix)),[s],'bd-hd',kind)
            if r.blocked: raise ValueError(r.text())
        # Elementary extraction loses independent container timeline offsets. Refuse
        # obvious offsets/VFR; do not claim exact sync for arbitrary containers.
        from fractions import Fraction
        def rate(s,k):
            try: return Fraction(s.get(k,'0'))
            except (ValueError,ZeroDivisionError,TypeError): return Fraction(0)
        if rate(v,'avg_frame_rate') and rate(v,'r_frame_rate') and rate(v,'avg_frame_rate')!=rate(v,'r_frame_rate'):
            raise ValueError(f'{src.name}: inconsistent frame rates; prepare a constant-frame-rate master externally.')
        starts=[float(s.get('start_time') or 0) for s,_,k in extlist if k in ('video','audio') and s.get('start_time') not in (None,'N/A')]
        if starts and max(starts)-min(starts)>0.001: raise ValueError(f'{src.name}: stream start offsets differ; prepare aligned elementary streams externally.')
        if any(k=='subtitle' for _,_,k in extlist) and starts and abs(starts[0])>0.001: raise ValueError('Container has nonzero media start and subtitles; prepare aligned streams externally.')
        folder=assets/film.id; folder.mkdir(parents=True,exist_ok=False)
        sig=src.stat()
        for s,suffix,kind in extlist:
            dest=folder/f'{kind}-{s["index"]}{suffix}'
            cmd=[ffmpeg,'-nostdin','-v','error','-n','-i',str(src),'-map',f'0:{s["index"]}','-c','copy']
            if kind=='video': cmd+=['-bsf:v','h264_mp4toannexb','-f','h264']
            try: subprocess.run(cmd+[str(dest)],check=True,capture_output=True,timeout=3600)
            except subprocess.CalledProcessError as e: raise ValueError(f"Stream copy failed for {src.name}, index {s['index']}: {e.stderr.decode(errors='replace')[-1500:]}") from e
            checked(dest,kind)
            lang=(s.get('tags') or {}).get('language','und').lower()
            if not re.fullmatch('[a-z]{3}',lang): lang='und'
            if kind=='video': film.video_base=str(dest)
            else: (film.audio_tracks if kind=='audio' else film.subtitle_tracks).append(Track(new_id('track'),str(dest),lang))
        end=src.stat()
        if (sig.st_size,sig.st_mtime_ns,sig.st_ino)!=(end.st_size,end.st_mtime_ns,end.st_ino): raise ValueError('Source changed during extraction')
    else: raise ValueError(f'{src.name}: unsupported input. Use AVC .264/.h264/.avc or explicitly import compatible MP4/MOV/MKV/M2TS/TS/M4V; HEVC/UHD is not implemented.')
    details=VideoTools().probe_video_details(film.video_base)
    if not details.get('width') or not details.get('height') or not details.get('fps_raw'): raise ValueError('Video timing could not be determined')
    if duration is not None and math.isfinite(duration) and duration > 0:
        details['duration'] = duration
    film.fps=details['fps'];film.video_details=details;film.compliance_warnings=details.get('warnings',[])
    return film
