"""Resolve Timeline Markers to EDL, separate from the legacy cut-list importer."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re


TIME_CODE = r'[0-9]{2}:[0-5][0-9]:[0-5][0-9][:;][0-9]{2}'
EVENT = re.compile(rf'[0-9]+\s+\S+\s+V\s+C\s+({TIME_CODE})\s+({TIME_CODE})\s+({TIME_CODE})\s+({TIME_CODE})')
RATE_ALIASES = {'23.976': '24000/1001', '29.97': '30000/1001', '59.94': '60000/1001'}


def frame_number(code, rate, drop):
    if not re.fullmatch(TIME_CODE, code):
        raise ValueError(f'Invalid timecode {code!r}; use HH:MM:SS:FF')
    h, m, s, f = map(int, re.split('[:;]', code))
    nominal = round(rate)
    if f >= nominal or (';' in code and not drop):
        raise ValueError(f'Timecode {code} does not match the selected frame rate or counting mode')
    minutes = h * 60 + m
    frames = (minutes * 60 + s) * nominal + f
    if drop:
        skipped = nominal // 15
        if m % 10 and s == 0 and f < skipped:
            raise ValueError(f'Timecode {code} uses a skipped drop-frame number')
        frames -= skipped * (minutes - minutes // 10)
    return frames


def marker_rows(text, rate, drop):
    event = None
    found = []

    def finish():
        if event is None:
            return
        line, (source, source_end, record, record_end), comments = event
        fields = re.findall(r'\|([CMD]):(.*?)(?=\|[CMD]:|$)', ' '.join(comments))
        metadata = dict(fields)
        if 'M' in metadata:
            name = metadata['M'].strip()
        elif fields or source != record or source_end != record_end:
            return
        else:
            # Older Resolve exports use a one-frame event followed by a plain note.
            if frame_number(record_end, rate, drop) - frame_number(record, rate, drop) != 1:
                return
            name = ' '.join(note for note in comments if not note.startswith(('*', 'FCM:', 'TITLE:')))
        found.append((line, record, name))

    for line, raw in enumerate(text.splitlines(), 1):
        raw = raw.strip()
        match = EVENT.fullmatch(raw)
        if match or re.match(r'^[0-9]+\s+\S+\s+\S+\s+[A-Z]+\s', raw):
            finish()
            event = (line, match.groups(), []) if match else None
        elif event and raw:
            event[2].append(raw)
    finish()
    if not found:
        raise ValueError('No timeline markers found. In Resolve, export Timeline Markers to EDL.')
    if len(found) > 999:
        raise ValueError('An EDL can contain up to 999 markers per import')
    return found


def preview_markers(film, path, fps, start, mode):
    try:
        rate = Fraction(RATE_ALIASES.get(fps, fps))
    except (ValueError, ZeroDivisionError):
        raise ValueError('Enter the Resolve timeline frame rate') from None
    if rate not in (Fraction(24000, 1001), 24, 25, Fraction(30000, 1001), 30, 50, Fraction(60000, 1001), 60):
        raise ValueError('Unsupported Resolve timeline frame rate')
    source = Path(path)
    if source.suffix.lower() != '.edl' or not source.is_file():
        raise ValueError('Choose a Resolve timeline marker .edl file')
    with source.open('rb') as stream:
        data = stream.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError('EDL file exceeds 1 MB')
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('cp1252', errors='replace')
    header = re.search(r'^\s*FCM:\s*(NON[ -]DROP FRAME|DROP FRAME)\s*$', text, re.I | re.M)
    if mode not in ('auto', 'df', 'ndf'):
        raise ValueError('Invalid timecode counting mode')
    semicolon = ';' in start or any(';' in match[3] for line in text.splitlines()
                                     if (match := EVENT.fullmatch(line.strip())))
    drop = (header[1].upper() == 'DROP FRAME' if header else semicolon) if mode == 'auto' else mode == 'df'
    if header and drop != (header[1].upper() == 'DROP FRAME'):
        raise ValueError('Counting mode conflicts with the EDL FCM header')
    if drop and rate not in (Fraction(30000, 1001), Fraction(60000, 1001)):
        raise ValueError('Drop-frame requires 29.97 or 59.94 fps')
    origin = frame_number(start.strip(), rate, drop)
    duration = (film.video_details or {}).get('duration')
    existing = {c.time: c for c in film.chapters}
    rows = []
    seen = set()
    for line, code, name in marker_rows(text, rate, drop):
        seconds = (frame_number(code, rate, drop) - origin) / rate
        offset = round(seconds * 1000)
        minute, ms = divmod(max(0, offset), 60000)
        time = f'{minute // 60:02d}:{minute % 60:02d}:{ms // 1000:02d}.{ms % 1000:03d}'
        old = existing.get(time)
        if seconds < 0:
            status = 'Before start'
        elif minute >= 6000 or (duration is not None and max(seconds, Fraction(offset, 1000)) >= Fraction(str(duration))):
            status = 'Outside title'
        elif len(name) > 160:
            status = 'Name exceeds 160 characters'
        elif time in seen:
            status = 'Duplicate marker time'
        elif old is None:
            status = 'Add chapter'
        elif not name or old.name:
            status = 'Chapter already exists'
        else:
            status = 'Name existing chapter'
        eligible = status in ('Add chapter', 'Name existing chapter')
        if eligible:
            seen.add(time)
        rows.append(dict(id=line, source=code, time=time if seconds >= 0 else None,
                         name=name, status=status, eligible=eligible))
    return dict(digest=sha256(data).hexdigest(), counting='Drop-frame' if drop else 'Non-drop-frame',
                durationKnown=duration is not None, rows=rows)
