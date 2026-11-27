"""Validated per-track SRT presentation. Original media is never changed. GPL-3.0."""
import re
from pathlib import Path
from modules.fonts import SUBTITLE_FONT_PATH, MENU_FONT_PATH

DEFAULT_STYLE = dict(font='noto', font_size=48, color='#FFFFFF', outline_size=3,
                     shadow_size=0, bottom_margin=70, alignment='center', offset_ms=0)


def normalize_style(value=None):
    if value is not None and not isinstance(value, dict):
        raise ValueError('Subtitle style must be an object')
    if set(value or {}) - set(DEFAULT_STYLE):
        raise ValueError('Unknown subtitle style setting')
    style = dict(DEFAULT_STYLE, **(value or {}))
    if style['font'] not in ('noto', 'liberation'):
        raise ValueError('Choose a bundled subtitle font')
    if style['alignment'] not in ('center', 'left'):
        raise ValueError('Choose center or left alignment')
    for key, low, high in [('font_size', 20, 100), ('outline_size', 0, 8),
                           ('shadow_size', 0, 8), ('bottom_margin', 54, 400),
                           ('offset_ms', -3600000, 3600000)]:
        if type(style[key]) is not int or not low <= style[key] <= high:
            raise ValueError(f'{key} must be an integer from {low} to {high}')
    if not isinstance(style['color'], str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', style['color']):
        raise ValueError('Subtitle color must be #RRGGBB')
    style['color'] = style['color'].upper()
    return style


def styled_cues(path, style):
    from modules.subtitles.srt_to_sup import parse_srt_file
    cues = parse_srt_file(str(path))
    if not cues:
        raise ValueError('No readable subtitle cues. Use an SRT with valid timestamps and text.')
    offset = style['offset_ms'] / 1000
    result = []
    for start, end, text in cues:
        start += offset; end += offset
        if start < 0 or end >= (2**32 - 1) / 90000:
            raise ValueError('Subtitle offset places a cue outside the PGS time range')
        if result and start < result[-1][1]:
            raise ValueError('Subtitle cues overlap or are out of order. Correct the SRT before export.')
        result.append((start, end, text))
    return result


def font_path(style):
    return SUBTITLE_FONT_PATH if style['font'] == 'noto' else MENU_FONT_PATH
