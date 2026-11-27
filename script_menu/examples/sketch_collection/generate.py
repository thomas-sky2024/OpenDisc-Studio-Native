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


def generate(titles, destination, provider_image=None, end_mode='chain'):
    if not titles:
        raise ValueError('The project needs at least one title')
    if destination.exists():
        raise ValueError('Choose a new output folder')
    if end_mode not in ('chain', 'single', 'repeat'):
        raise ValueError('Choose chain, single or repeat playback')
    pages = {}
    menu = lambda key, text, target, active=False: button(key, text, 'menu:' + target, current=active)
    provider_link = menu('information', 'Thông tin thêm', 'information')
    play_label = {'chain': 'Play All', 'single': 'Phát phim đầu tiên', 'repeat': 'Lặp toàn bộ'}[end_mode]
    play_all = button('play-all', play_label, 'title:' + titles[0]['id'])
    groups = chunks(list(enumerate(titles)), 6)
    for index, group in enumerate(groups):
        rail = menu('home', 'Main', 'main') + play_all + provider_link
        cards = []
        for number, title in group:
            label = (f'<span class="still">{number + 1:02}</span><span class="caption">'
                     f'<span class="ordinal">{number + 1:02}</span>{escape(title["name"])}</span>')
            cards.append(button(f'film-{number + 1}', label, f'menu:title-{number + 1}', 'film'))
        body = '<div class="films">' + ''.join(cards) + '</div>' + pagination('titles', index, len(groups))
        pages[page_id('titles', index)] = document('Chọn phim', 'Chọn phim', rail,
            'Mỗi phim có chapters và cài đặt riêng.', 'Chọn phim', body, index, len(groups))

    for number, title in enumerate(titles, 1):
        base = f'title-{number}'
        groups = chunks(title['chapters'], 6)
        rail = (menu('home', 'Main', 'main') + menu('titles', 'Chọn phim', 'titles') +
                button('play-title', 'Play Film', 'title:' + title['id']) +
                menu('settings', 'Cài đặt phim', f'tracks-{number}'))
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
        subtitles = ([(0, None)] if title['subtitles'] else []) + list(enumerate(title['subtitles'], 1))
        count = max(len(chunks(audios, 5)), len(chunks(subtitles, 5)))
        base = f'tracks-{number}'
        for index in range(count):
            audio = ''.join(button(f'audio-{i}', f'{i:02} · {escape(language(track))}',
                          f'audio:{title["id"]}:{track["id"]}', 'track') for i, track in audios[index*5:(index+1)*5])
            subs = ''.join(button(f'subtitle-{i}', 'Off' if track is None else f'{i:02} · {escape(language(track))}',
                         f'subtitle:{title["id"]}:{"off" if track is None else track["id"]}', 'track')
                         for i, track in subtitles[index*5:(index+1)*5])
            body = ('<div class="settings-grid"><section><h3>Audio</h3><div class="track-list">' +
                    (audio or '<p class="empty">Phim này không có thêm track âm thanh</p>') + '</div></section>'
                    '<section><h3>Subtitles</h3><div class="track-list">' +
                    (subs or '<p class="empty">Phim này không có thêm track phụ đề</p>') + '</div></section></div>'
                    '<p class="settings-note">Choose a track to start this film with your selection.</p>')
            track_rail = (menu('home', 'Main', 'main') + menu('titles', 'Chọn phim', 'titles') +
                          menu('chapters', 'Chapters', f'title-{number}') + button('play-title', 'Play Film', 'title:' + title['id']))
            pages[page_id(base, index)] = document(title['name'], title['name'], track_rail,
                'Audio và phụ đề riêng của phim này.', 'Cài đặt phim', body + pagination(base, index, count), index, count)
    # Global playback policy is fixed at authoring time by the current engine.
    modes = {'chain': 'Phát liên tục', 'single': 'Phát từng phim', 'repeat': 'Lặp toàn bộ'}
    home_buttons = (
        menu('choose-films', '<span class="home-label">Chọn phim</span><span class="home-detail">' + str(len(titles)) + ' phim</span>', 'titles') +
        button('play-all', '<span class="home-label">' + play_label + '</span><span class="home-detail">' + modes[end_mode] + '</span>', 'title:' + titles[0]['id']) +
        menu('global-settings', '<span class="home-label">Settings chung</span><span class="home-detail">Chế độ phát · Thứ tự phim</span>', 'global-settings') +
        menu('information', '<span class="home-label">Thông tin thêm</span><span class="home-detail">Nguồn cung cấp video</span>', 'information'))
    pages['main'] = ('<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Main</title>'
                     '<link rel="stylesheet" href="theme.css"></head><body><main class="home">'
                     '<p class="brand">The Collection</p><h1>Bộ sưu tập phim</h1><div class="home-grid">' +
                     home_buttons + '</div></main></body></html>')
    global_rail = menu('home', 'Main', 'main') + menu('titles', 'Chọn phim', 'titles')
    # Keep long title lists on their own pages within the safe 1080 canvas.
    for index, group in enumerate(chunks(titles, 8)):
        order = ''.join('<li>' + escape(title['name']) + '</li>' for title in group)
        body = ('<section class="global-policy"><h3>Chế độ phát</h3><p class="policy-value">' + modes[end_mode] +
                '</p><h3>Thứ tự phim</h3><ol start="' + str(index * 8 + 1) + '">' + order +
                '</ol><p class="policy-note">Cấu hình được áp dụng cho toàn bộ phim khi build menu.</p></section>' +
                pagination('global-settings', index, len(chunks(titles, 8))))
        pages[page_id('global-settings', index)] = document('Settings chung', 'Toàn bộ phim', global_rail,
            'Chế độ và thứ tự phát được đặt trong disc.yaml.', 'Settings chung', body, index, len(chunks(titles, 8)))
    info = ('<section class="information"><h3>Nguồn cung cấp video</h3><h2>Faluninfo TV</h2>'
            '<p>https://tv.faluninfo.net/</p></section>')
    if provider_image:
        info += button('provider', 'Xem trang nguồn →', 'menu:video-source', 'info-open')
    pages['information'] = document('Thông tin thêm', 'Thông tin thêm', global_rail,
        'Thông tin nguồn áp dụng cho bộ sưu tập phim.', 'Nguồn video', info)
    if provider_image:
        provider_image = Path(provider_image)
        if provider_image.suffix.lower() != '.png' or not provider_image.is_file():
            raise ValueError('Choose a PNG screenshot for the provider page')
        pages['video-source'] = Path(__file__).with_name('video-source.html').read_text(encoding='utf-8')
    if len(pages) > 60:
        raise ValueError('This layout exceeds the 60-page OpenDisc menu limit')
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.sketch-menu-', dir=destination.parent))
    try:
        shutil.copyfile(Path(__file__).with_name('theme.css'), stage / 'theme.css')
        if provider_image:
            (stage / 'assets').mkdir()
            shutil.copyfile(provider_image, stage / 'assets/provider-webpage.png')
        manifest = dict(version=1, engine='hdmv', main='main', end_mode=end_mode,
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
    parser.add_argument('--order', nargs='+', help='Every title ID once, in playback order')
    parser.add_argument('--end-mode', choices=['chain', 'single', 'repeat'], default='chain')
    parser.add_argument('--provider-image', type=Path, help='PNG webpage screenshot for the Faluninfo TV source page')
    args = parser.parse_args()
    titles = json.loads(args.inspect_json.read_text(encoding='utf-8'))
    if args.order:
        by_id = {title['id']: title for title in titles}
        if len(args.order) != len(titles) or set(args.order) != set(by_id):
            parser.error('--order must include every title ID exactly once')
        titles = [by_id[key] for key in args.order]
    print(f'Created {generate(titles, args.output, args.provider_image, args.end_mode)} pages in {args.output}')


if __name__ == '__main__':
    main()
