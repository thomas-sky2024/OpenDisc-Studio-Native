"""Native editing operations using S model semantics. No media rewriting. GPL-3.0."""
import json
import re
from pathlib import Path

from core.disc_model import Chapter, Track, new_id


def language(value):
    if not re.fullmatch('[a-z]{3}', value):
        raise ValueError('Use a three-letter ISO language code')
    return value


def chapter_time(value):
    if not re.fullmatch(r'\d{2}:[0-5]\d:[0-5]\d\.\d{3}', value):
        raise ValueError('Chapter time must be HH:MM:SS.mmm')
    h, m, s = value.split(':')
    return int(h) * 3600 + int(m) * 60 + float(s)


def uncompiled(project):
    if project.settings.script_popups or any(b.state_images for m in project.menus for b in m.buttons):
        raise ValueError('Edit the original project and rebuild its script menu after structural changes')


def marker_preview(project, film_id, data):
    from core.marker_edl import preview_markers
    uncompiled(project)
    film = project.film(film_id)
    if not film:
        raise ValueError('Select a valid title')
    return preview_markers(film, data['path'], data['fps'], data['start'], data['mode'])


def apply_operation(project, operation, film_id, value, lang='und'):
    from core.native_import import checked, make_film
    from core.disc_edit import remove_nodes, move_track
    if operation == 'copy':
        return
    if operation == 'add-title':
        uncompiled(project)
        f = make_film(Path(value).resolve(strict=True), Path(value).parent, copy_containers=False)
        if not project.films:
            f.is_main = True
            project.start_target = f.id
        project.films.append(f)
        return
    f = project.film(film_id)
    if not f:
        raise ValueError('Select a valid title')
    if operation == 'rename':
        if not value.strip() or len(value) > 160:
            raise ValueError('Title must contain 1–160 characters')
        f.name = value.strip()
    elif operation == 'move-title':
        uncompiled(project)
        index = int(value)
        if not 0 <= index < len(project.films):
            raise ValueError('Invalid title position')
        project.films.insert(index, project.films.pop(project.films.index(f)))
    elif operation == 'delete-title':
        uncompiled(project)
        was_main = f.is_main
        remove_nodes(project, {f.id})
        if was_main and project.films:
            project.films[0].is_main = True
    elif operation == 'start':
        if value and project.node(value) is None:
            raise ValueError('Unknown start target')
        project.start_target = value or None
    elif operation == 'end':
        if value and project.node(value) is None:
            raise ValueError('Unknown end target')
        f.end_target = value or None
    elif operation in ('audio', 'subtitle'):
        uncompiled(project)
        path = Path(value).resolve(strict=True)
        checked(path, operation)
        items = f.audio_tracks if operation == 'audio' else f.subtitle_tracks
        if any(Path(t.path).resolve() == path for t in items):
            raise ValueError('Track already attached')
        items.append(Track(new_id('track'), str(path), language(lang)))
    elif operation == 'subtitle-style':
        uncompiled(project)
        from modules.subtitles.pgs_preview import subtitle_track, source_digest
        from modules.subtitles.style import normalize_style, styled_cues
        data = json.loads(value)
        _, track = subtitle_track(project, film_id, data['id'])
        if source_digest(track.path) != data['digest']:
            raise ValueError('The SRT changed. Preview again before saving its style.')
        style = normalize_style(data['style'])
        styled_cues(track.path, style)
        track.extra['subtitle_style'] = style
    elif operation == 'import-markers':
        data = json.loads(value)
        preview = marker_preview(project, film_id, data)
        if preview['digest'] != data['digest']:
            raise ValueError('The EDL changed. Preview it again before importing.')
        selected = set(data['selected'])
        eligible = {row['id']: row for row in preview['rows'] if row['eligible']}
        if not selected or not selected.issubset(eligible):
            raise ValueError('Select valid markers from a current preview')
        existing = {c.time: c for c in f.chapters}
        rows = [row for key, row in eligible.items() if key in selected]
        if len(f.chapters) + sum(row['time'] not in existing for row in rows) > 999:
            raise ValueError('A title can contain up to 999 chapters')
        for row in rows:
            time, name = row['time'], row['name'] or None
            if time in existing:
                existing[time].name = name
            else:
                f.chapters.append(Chapter(new_id('chapter'), time, name))
        f.chapters.sort(key=lambda c: c.time)
    elif operation in ('chapter', 'edit-chapter'):
        uncompiled(project)
        data = json.loads(value) if operation == 'edit-chapter' else dict(time=value, name=None)
        seconds = chapter_time(data['time'])
        # ffprobe duration is optional for raw AVC; full authoring preflight remains required.
        duration = (f.video_details or {}).get('duration')
        if duration is not None and seconds >= float(duration):
            raise ValueError('Chapter must start before the title ends')
        old = next((c for c in f.chapters if c.id == data.get('id')), None)
        if operation == 'edit-chapter' and old is None:
            raise ValueError('Unknown chapter ID')
        if any(c is not old and c.time == data['time'] for c in f.chapters):
            raise ValueError('Duplicate chapter time')
        name = data.get('name') or None
        if name is not None and (not isinstance(name, str) or len(name) > 160):
            raise ValueError('Chapter label must contain at most 160 characters')
        if old:
            old.time = data['time']; old.name = name
        else:
            f.chapters.append(Chapter(new_id('chapter'), data['time'], name))
        f.chapters.sort(key=lambda c: c.time)
    elif operation in ('delete-item', 'move-item', 'item-language'):
        uncompiled(project)
        data = json.loads(value)
        kind = data['kind']
        if kind not in ('audio', 'subtitle', 'chapter'):
            raise ValueError('Unknown item kind')
        items = {'audio': f.audio_tracks, 'subtitle': f.subtitle_tracks, 'chapter': f.chapters}[kind]
        item = next((t for t in items if t.id == data['id']), None)
        if item is None:
            raise ValueError('Unknown item ID')
        if operation == 'delete-item':
            items.remove(item)
            for menu in project.menus:
                for button in menu.buttons:
                    if button.film_id == f.id and button.content_ref == item.id and button.kind == kind:
                        button.content_ref = None
        elif operation == 'move-item':
            if kind == 'chapter':
                raise ValueError('Chapters are ordered by time')
            if data['delta'] not in (-1, 1):
                raise ValueError('Move by one position')
            move_track(f, kind, item.id, data['delta'])
        else:
            if kind == 'chapter':
                raise ValueError('Chapters have no language field')
            item.lang = language(lang)
    else:
        raise ValueError('Unknown edit operation')
