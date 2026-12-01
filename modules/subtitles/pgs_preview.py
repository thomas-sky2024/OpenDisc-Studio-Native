"""Read back our serialized PGS sample; no text renderer is used for preview. GPL-3.0.

Intentionally limited to the single-object, uncropped display sets emitted by
srt_to_sup. This is not a general SUP player or a Blu-ray certification tool.
"""
import base64
import hashlib
import io
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from modules.igs.rle import decode_rle
from modules.subtitles.style import normalize_style, styled_cues, font_path
from modules.subtitles.srt_to_sup import build_sup_cue_bytes, has_cjk, measure_subtitle_layout


def decode_sample(data):
    palette, obj, placement, canvas = {}, bytearray(), None, None
    expected = None
    offset = 0
    for_display = False
    while offset < len(data):
        if data[offset:offset+2] != b'PG' or offset + 13 > len(data):
            raise ValueError('Invalid PGS segment header')
        pts, dts, kind, length = struct.unpack_from('>IIBH', data, offset+2)
        offset += 13
        payload = data[offset:offset+length]; offset += length
        if len(payload) != length:
            raise ValueError('Truncated PGS segment')
        if kind == 0x16:
            if len(payload) != 19 or payload[10] != 1 or payload[14] != 0:
                raise ValueError('Preview expects one uncropped PGS object')
            canvas = struct.unpack_from('>HH', payload)
            placement = struct.unpack_from('>HH', payload, 15)
            for_display = True
        elif kind == 0x14:
            for pos in range(2, len(payload), 5):
                index, y, cr, cb, alpha = payload[pos:pos+5]
                clamp = lambda x: max(0, min(255, round(x)))
                palette[index] = (clamp(1.164384*(y-16) + 1.792741*(cr-128)),
                                  clamp(1.164384*(y-16) - .213249*(cb-128) - .532909*(cr-128)),
                                  clamp(1.164384*(y-16) + 2.112402*(cb-128)), alpha)
        elif kind == 0x15:
            flags = payload[3]
            if flags & 0x80:
                expected = int.from_bytes(payload[4:7], 'big'); obj = bytearray(payload[7:])
            else:
                obj.extend(payload[4:])
        elif kind == 0x80 and for_display:
            break
    if not placement or not canvas or expected is None or len(obj) != expected:
        raise ValueError('Incomplete PGS display set')
    width, height = struct.unpack_from('>HH', obj)
    x, y = placement
    if width * height > 1920*1080 or canvas != (1920,1080) or x+width > 1920 or y+height > 1080:
        raise ValueError('Invalid PGS object bounds')
    pixels = decode_rle(bytes(obj[4:]), width, height)
    image = Image.new('RGBA', (width, height))
    image.putdata([palette[p] for p in pixels])
    result = Image.new('RGBA', canvas)
    result.alpha_composite(image, (x,y))
    return result


def subtitle_track(project, film_id, track_id):
    film = project.film(film_id)
    track = next((t for t in film.subtitle_tracks if t.id == track_id), None) if film else None
    if track is None or Path(track.path).suffix.lower() != '.srt':
        raise ValueError('Select an attached SRT subtitle track')
    return film, track


def source_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def preview_subtitle(project, film_id, data):
    film, track = subtitle_track(project, film_id, data['id'])
    style = normalize_style(data.get('style', track.extra.get('subtitle_style')))
    digest = source_digest(track.path)
    cues = styled_cues(track.path, style)
    index = data.get('cue', 0)
    if type(index) is not int or not 0 <= index < len(cues):
        raise ValueError('Choose an existing subtitle cue')
    start, end, text = cues[index]
    sup = build_sup_cue_bytes(text, start, end, fps=film.fps, style=style)
    png = io.BytesIO(); decode_sample(sup).save(png, format='PNG')
    if source_digest(track.path) != digest:
        raise ValueError('The SRT changed. Preview again.')
    draw = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    base_font = None if style['font'] == 'noto' else ImageFont.truetype(font_path(style), style['font_size'])
    noto_font = ImageFont.truetype(font_path(style), style['font_size']) if style['font'] == 'noto' else None
    wrapped_count = 0
    overflow_cues = []
    for i, (_, _, cue_text) in enumerate(cues):
        cue_font = base_font if base_font is not None else (None if has_cjk(cue_text) else noto_font)
        _, _, _, _, _, _, _, _, wrapped, fits = measure_subtitle_layout(cue_text, style, font=cue_font, draw=draw)
        if wrapped:
            wrapped_count += 1
        if not fits:
            overflow_cues.append(i)
    return dict(style=style, digest=digest, cue=index, image=base64.b64encode(png.getvalue()).decode(),
                cues=[dict(id=i, start=a, end=b, text=t) for i,(a,b,t) in enumerate(cues)],
                wrapped_count=wrapped_count,
                overflow_cues=overflow_cues,
                warnings=['PGS bitmap readback only; physical player playback is unverified.'])
