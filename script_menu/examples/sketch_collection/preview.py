#!/usr/bin/env python3
"""Create a navigable browser preview with CSS-only track selections. GPL-3.0."""
import argparse
from pathlib import Path
import shutil
from bs4 import BeautifulSoup


def preview(source, destination):
    if destination.exists():
        raise ValueError('Choose a new preview folder')
    destination.mkdir(parents=True)
    shutil.copyfile(source / 'theme.css', destination / 'theme.css')
    if (source / 'assets').is_dir():
        shutil.copytree(source / 'assets', destination / 'assets')
    with (destination / 'theme.css').open('a') as css:
        css.write('''
.rail .preview-link,.pagination .preview-link,.source-back.preview-link { display:flex; align-items:center; }
.preview-option { display:flex; align-items:center; gap:18px; width:608px; height:76px;
    padding:0 24px; border:2px solid transparent; background:var(--panel); font-size:26px; cursor:pointer; }
.preview-option input { width:22px; height:22px; margin:0; accent-color:var(--gold); flex-shrink:0; }
.preview-option:has(input:checked) { border-color:var(--gold); color:var(--gold); background:#284755; }
.preview-option:focus-within { outline:2px solid var(--gold); outline-offset:3px; }
''')
    for path in source.glob('*.html'):
        soup = BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
        groups = set()
        for tag in soup.select('[data-action]'):
            action = tag['data-action']
            del tag['data-action']
            parts = action.split(':')
            if parts[0] == 'menu':
                tag.name = 'a'
                tag['href'] = parts[1] + '.html'
                tag['class'] = tag.get('class', []) + ['preview-link']
            elif parts[0] in ('audio', 'subtitle'):
                text = tag.get_text()
                group = parts[0] + '-' + parts[1]
                tag.name = 'label'
                tag['class'] = ['preview-option']
                tag.clear()
                radio = soup.new_tag('input', attrs=dict(type='radio', name=group, value=parts[2], **{'aria-label': text}))
                if group not in groups:
                    radio['checked'] = ''
                    groups.add(group)
                tag.append(radio)
                span = soup.new_tag('span')
                span.string = text
                tag.append(span)
            else:
                tag['title'] = 'Playback action in the authored disc menu'
        note = soup.select_one('.settings-note')
        if note:
            note.string = 'Browser preview · select audio and subtitles here. Selections are for this preview page.'
        (destination / path.name).write_text(str(soup), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    preview(args.source, args.destination)


if __name__ == '__main__':
    main()
