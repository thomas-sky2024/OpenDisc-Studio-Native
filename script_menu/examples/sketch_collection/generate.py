#!/usr/bin/env python3
"""Create OpenDisc HTML/CSS/YAML sources from script_menu inspect JSON. GPL-3.0."""
import argparse
import html
import json
from pathlib import Path
import shutil
import tempfile


def escape(value):
    return html.escape(str(value), quote=True)


def button(key, label, action, style='', current=False):
    return (f'<button id="{escape(key)}" class="{escape(style)}{" current" if current else ""}" '
            f'data-action="{escape(action)}">{label}</button>')


def chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)] or [[]]


def page_id(base, index):
    return base if index == 0 else f'{base}-{index + 1}'


def pagination(base, index, count):
    output = []
    if index:
        output.append(button('previous', '← Previous', 'menu:' + page_id(base, index - 1)))
    if index + 1 < count:
        output.append(button('next', 'Next →', 'menu:' + page_id(base, index + 1)))
    return '<div class="pagination">' + ''.join(output) + '</div>'


def document(title, rail_title, rail, note, heading, body, index=0, count=1):
    return (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<title>{escape(title)}</title><link rel="stylesheet" href="theme.css"></head>\n'
            '<body><aside class="rail"><p class="brand">The Collection</p>'
            f'<h1>{escape(rail_title)}</h1><nav>{rail}</nav><p class="rail-note">{escape(note)}</p></aside>'
            f'<main class="content"><header class="page-heading"><h2>{escape(heading)}</h2>'
            f'<span class="page-number">{index + 1:02} / {count:02}</span></header>{body}</main></body></html>\n')


def language(track):
    return {'vie': 'Tiếng Việt', 'eng': 'English', 'jpn': '日本語', 'fra': 'Français',
            'deu': 'Deutsch', 'und': 'Undetermined'}.get(track['lang'], track['lang'].upper())


def generate(titles, destination):
    if not titles:
        raise ValueError('The project needs at least one title')
    if destination.exists():
        raise ValueError('Choose a new output folder')
    pages = {}
    menu = lambda key, text, target, active=False: button(key, text, 'menu:' + target, current=active)
    play_all = button('play-all', 'Play All', 'title:' + titles[0]['id'])
    for section in ('main', 'settings-titles'):
        groups = chunks(list(enumerate(titles)), 6)
        for index, group in enumerate(groups):
            rail = (('<div class="nav-label current">Titles</div>' if section == 'main' and index == 0 else menu('titles', 'Titles', 'main')) +
                    menu('settings', 'Settings', 'settings') + play_all)
            cards = []
            for number, title in group:
                target = f'title-{number + 1}' if section == 'main' else ('settings' if number == 0 else f'tracks-{number + 1}')
                label = (f'<span class="still">{number + 1:02}</span><span class="caption">'
                         f'<span class="ordinal">{number + 1:02}</span>{escape(title["name"])}</span>')
                cards.append(menu(f'film-{number + 1}', label, target).replace('class=""', 'class="film"'))
            body = '<div class="films">' + ''.join(cards) + '</div>' + pagination(section, index, len(groups))
            pages[page_id(section, index)] = document('The Collection', 'Your films', rail,
                'Select a film to explore its chapters.' if section == 'main' else 'Select a film to choose its audio and subtitles.',
                'Titles' if section == 'main' else 'Choose Film', body, index, len(groups))

    for number, title in enumerate(titles, 1):
        base = f'title-{number}'
        groups = chunks(title['chapters'], 6)
        rail = (menu('titles', 'All Titles', 'main') +
                button('play-title', 'Play Film', 'title:' + title['id']) +
                menu('settings', 'Settings', 'settings' if number == 1 else f'tracks-{number}'))
        for index, group in enumerate(groups):
            rows = []
            for offset, chapter in enumerate(group, index * 6 + 1):
                label = (f'<span class="number">{offset:02}</span><span class="name">{escape(chapter["name"])}</span>'
                         f'<span class="time">{escape(chapter["time"].split(".")[0])}</span>')
                rows.append(button(f'chapter-{offset}', label, f'chapter:{title["id"]}:{chapter["id"]}', 'chapter'))
            listing = ''.join(rows) or '<p class="empty">No chapters in this title.</p>'
            preview = (f'<section><div class="preview-frame"><span>{number:02}</span></div>'
                       f'<h3 class="preview-title">{escape(title["name"])}</h3><p class="summary">'
                       f'{len(title["chapters"])} chapters · {len(title["audio"])} audio tracks · '
                       f'{len(title["subtitles"])} subtitle tracks</p></section>')
            pages[page_id(base, index)] = document(title['name'], title['name'], rail,
                'Choose a chapter to start playback.', 'Chapters',
                f'<div class="detail"><div class="chapter-list">{listing}</div>{preview}</div>' +
                pagination(base, index, len(groups)), index, len(groups))

        # One page shows up to five audio and five subtitle choices, including Off.
        audios = list(enumerate(title['audio'], 1))
        subtitles = [(0, None)] + list(enumerate(title['subtitles'], 1))
        count = max(len(chunks(audios, 5)), len(chunks(subtitles, 5)))
        base = 'settings' if number == 1 else f'tracks-{number}'
        for index in range(count):
            audio = ''.join(button(f'audio-{i}', f'{i:02} · {escape(language(track))}',
                          f'audio:{title["id"]}:{track["id"]}', 'track') for i, track in audios[index*5:(index+1)*5])
            subs = ''.join(button(f'subtitle-{i}', 'Off' if track is None else f'{i:02} · {escape(language(track))}',
                         f'subtitle:{title["id"]}:{"off" if track is None else track["id"]}', 'track')
                         for i, track in subtitles[index*5:(index+1)*5])
            body = ('<div class="settings-grid"><section><h3>Audio</h3><div class="track-list">' +
                    (audio or '<p class="empty">No further audio tracks</p>') + '</div></section>'
                    '<section><h3>Subtitles</h3><div class="track-list">' +
                    (subs or '<p class="empty">No further subtitle tracks</p>') + '</div></section></div>'
                    '<p class="settings-note">Choose a track to start this film with your selection.</p>')
            track_rail = (menu('titles', 'All Titles', 'main') + menu('choose-film', 'Choose Film', 'settings-titles') +
                          menu('chapters', 'Chapters', f'title-{number}') + button('play-title', 'Play Film', 'title:' + title['id']))
            pages[page_id(base, index)] = document(title['name'], title['name'], track_rail,
                'Audio and subtitles belong to this film.', 'Audio & Subtitles', body + pagination(base, index, count), index, count)
    if len(pages) > 60:
        raise ValueError('This layout exceeds the 60-page OpenDisc menu limit')
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.sketch-menu-', dir=destination.parent))
    try:
        shutil.copyfile(Path(__file__).with_name('theme.css'), stage / 'theme.css')
        manifest = dict(version=1, engine='hdmv', main='main', end_mode='chain',
                        order=[t['id'] for t in titles],
                        pages=[dict(id=key, file=key + '.html') for key in pages])
        (stage / 'disc.yaml').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        for key, value in pages.items():
            (stage / (key + '.html')).write_text(value, encoding='utf-8')
        stage.rename(destination)
    except BaseException:
        shutil.rmtree(stage)
        raise
    return len(pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inspect_json', type=Path, help='JSON from tools/script_menu.py inspect')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    titles = json.loads(args.inspect_json.read_text(encoding='utf-8'))
    print(f'Created {generate(titles, args.output)} pages in {args.output}')


if __name__ == '__main__':
    main()
