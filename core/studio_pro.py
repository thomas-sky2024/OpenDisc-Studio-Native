"""Professional menu helpers; no changes to main media or HDMV command semantics."""
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from core import menu_layout, menu_design, menu_templates
from core.chapter_time import is_valid_chapter_time, format_chapter_time
from core.disc_model import Chapter, new_id, STYLE_TEXT, BUTTON_NAV
from core.disc_rules import button_label
from core.disc_adapter import effective_background
from core.menu_objects import objects_for
from modules.mpls.mpls_reader import parse_chapter_time

SAFE = (96, 54, 1824, 1026)
PRESETS = {
    'Cinema Gold': ('#FFFFFF', '#FFD700', '#FFFFFF', 'classic', 'liberation', 32, 'center'),
    'Minimal White': ('#FFFFFF', '#82D9FF', '#FFFFFF', 'text', 'noto', 38, 'left'),
    'Concert Amber': ('#F5E7CD', '#FFB34D', '#FFFFFF', 'underline', 'noto', 34, 'left'),
    'Cool Blue': ('#DCEFFF', '#70B9FF', '#FFFFFF', 'classic', 'noto', 30, 'center'),
}


def safe_positions(menu, ids, mode='fit'):
    """Move selection as a group, preserving size and relative positions."""
    ids = set(ids)
    boxes = {b.id: menu_layout.button_box(menu, b) for b in menu.buttons if b.id in ids}
    if not boxes:
        return {}
    l,t,r,b = SAFE
    x0=min(x for x,y,w,h in boxes.values()); y0=min(y for x,y,w,h in boxes.values())
    x1=max(x+w for x,y,w,h in boxes.values()); y1=max(y+h for x,y,w,h in boxes.values())
    if x1-x0 > r-l or y1-y0 > b-t:
        raise ValueError('Selection is larger than title safe area; resize or rearrange first.')
    if mode == 'center':
        dx=(l+r-x0-x1)//2; dy=(t+b-y0-y1)//2
    elif mode == 'fit':
        dx=max(l-x0, min(0, r-x1)); dy=max(t-y0, min(0, b-y1))
    else:
        raise ValueError('Unknown alignment mode')
    return {bid:(x+dx,y+dy) for bid,(x,y,w,h) in boxes.items()}


def grid_snap(value, step=24, tolerance=8):
    if step <= 0 or tolerance < 0:
        raise ValueError('Invalid grid')
    nearest=round(value/step)*step
    return nearest-value if abs(nearest-value)<=tolerance else None


def apply_preset(project, menu_id, name, layout=None):
    menu=project.menu(menu_id)
    if menu is None or name not in PRESETS:
        raise ValueError('Unknown menu or preset')
    if layout not in (None, 'column', 'grid'):
        raise ValueError('Unknown layout')
    count=len(menu.buttons)
    if layout == 'column' and count>10 or layout == 'grid' and count>24:
        raise ValueError('Too many buttons for this layout; use multiple pages.')
    normal, selected, activated, treatment, font, size, align=PRESETS[name]
    menu_design.set_style(project, menu_id, kind=STYLE_TEXT,
        color_normal=normal, color_selected=selected, color_activated=activated,
        opacity_normal=100, opacity_selected=100, opacity_activated=100,
        text_treatment=treatment, text_font=font, text_size=size, text_align=align)
    if layout and count:
        cols=1 if layout=='column' else min(3,count)
        rows=(count+cols-1)//cols
        w=620 if cols==1 else 500
        h=min(76, (SAFE[3]-SAFE[1]-24*(rows-1))//rows)
        if h<40:
            raise ValueError('Too many buttons for safe layout')
        x0=SAFE[0] if cols==1 else (1920-(cols*w+(cols-1)*32))//2
        y0=(1080-(rows*h+(rows-1)*24))//2
        for i, button in enumerate(menu.buttons):
            button.size=[w,h]
            button.position=[x0+(i%cols)*(w+32),y0+(i//cols)*(h+24)]


def parse_song_list(text):
    """One HH:MM:SS.mmm<TAB>Title per line, strictly ordered; no silent sorting."""
    rows=[]
    for n,line in enumerate(text.splitlines(),1):
        if not line.strip(): continue
        parts=line.split('\t',1)
        if len(parts)!=2 or not parts[1].strip() or not is_valid_chapter_time(parts[0]):
            raise ValueError(f'Line {n}: expected HH:MM:SS.mmm<TAB>Song title')
        seconds=parse_chapter_time(parts[0].strip())
        if seconds is None or (rows and seconds<=rows[-1][0]):
            raise ValueError(f'Line {n}: timestamps must strictly increase')
        rows.append((seconds,parts[1].strip()))
    if not rows or len(rows)>999:
        raise ValueError('Provide 1–999 chapter entries.')
    return rows


def create_song_menus(project, menu_id, film_id, text):
    menu=project.menu(menu_id); film=project.film(film_id)
    if not menu or not film: raise ValueError('Select a menu and film.')
    rows=parse_song_list(text)
    if menu_templates.chapter_menus(project,film_id):
        raise ValueError('Chapter menus already exist; avoid duplicate navigation.')
    if film.chapters:
        old=[parse_chapter_time(c.time) for c in film.chapters]
        if old != [s for s,_ in rows]:
            raise ValueError('Existing chapter times differ. Edit them explicitly first; references will not be replaced.')
    else:
        film.chapters=[Chapter(new_id('ch'),format_chapter_time(s)) for s,_ in rows]
    for ch,(_,name) in zip(film.chapters,rows): ch.name=name
    pages=menu_templates.create_chapter_menus(project,film_id,6,parent_id=menu_id)
    for i,page in enumerate(pages,1):
        page.name=f'Song Selection {i}'
        apply_preset(project,page.id,'Concert Amber','grid')
    for b in menu.buttons:
        if b.kind==BUTTON_NAV and b.target==pages[0].id: b.label='Song Selection'
    return [p.id for p in pages]


def navigation_report(project, menu):
    rows=objects_for(project,menu)
    start=menu_design.start_button_id(project,menu)
    targets=menu_design.dpad_targets(project,menu)
    reachable=menu_design.reachable_buttons(project,menu)
    by_id={r.id:r.label or r.id for r in rows}
    lines=[f'Menu: {menu.name}', f'Default focus: {by_id.get(start,"None")}',
           f'Reachable: {len(reachable)}/{len(rows)}', '']
    for row in rows:
        flags=[]
        if row.missing_target: flags.append('MISSING TARGET')
        if row.id not in reachable: flags.append('UNREACHABLE')
        x,y,w,h=row.geometry; l,t,r,b=SAFE
        if x<l or y<t or x+w>r or y+h>b: flags.append('OUTSIDE TITLE SAFE')
        lines.append(row.label+' — '+row.target+(' ['+', '.join(flags)+']' if flags else ''))
        lines.append('  '+ ' | '.join(f'{d}: {by_id.get(targets.get(row.id,{}).get(d),"—")}' for d in ('up','down','left','right')))
    for i,a in enumerate(rows):
        ax,ay,aw,ah=a.geometry
        for b in rows[i+1:]:
            bx,by,bw,bh=b.geometry
            if ax<bx+bw and bx<ax+aw and ay<by+bh and by<ay+ah:
                lines.append(f'OVERLAP: {a.label} / {b.label}')
    return '\n'.join(lines)


def motion_report(project,menu):
    bg=effective_background(project,menu)
    supported=bool(bg.video and Path(bg.video).suffix.lower() in ('.264','.h264','.avc'))
    return '\n'.join([f'Menu: {menu.name}',f'Image: {bg.image or "—"}',
        f'Video: {bg.video or "—"}',f'Audio: {bg.audio or "—"}',f'Configured duration: {bg.duration:g} s',
        'Video: '+('raw AVC passthrough path' if supported else 'unsupported container for motion export; prepare raw AVC externally' if bg.video else 'still-image rendering'),
        'Actual export duration may follow source video/audio duration. No trim or animation timeline implemented.'])


def safe_svg_bytes(path):
    """Allow static, self-contained SVG only. No external refs, CSS URLs or scripts."""
    with open(path,'rb') as f: data=f.read(4*1024*1024+1)
    if len(data)>4*1024*1024: raise ValueError('SVG exceeds 4 MiB')
    # Decode strictly before checking declarations (also rejects UTF-16 tricks).
    text=data.decode('utf-8-sig')
    if re.search(r'<!\s*(DOCTYPE|ENTITY)|<\?xml-stylesheet',text,re.I): raise ValueError('External XML declarations are not supported')
    root=ET.fromstring(text)
    if root.tag not in ('svg','{http://www.w3.org/2000/svg}svg'): raise ValueError('Not an SVG document')
    allowed={'svg','g','defs','path','rect','circle','ellipse','line','polyline','polygon','text','tspan','linearGradient','radialGradient','stop','clipPath','mask','title','desc'}
    nodes=list(root.iter())
    if len(nodes)>10000: raise ValueError('SVG is too complex')
    for node in nodes:
        if node.tag.split('}')[-1] not in allowed: raise ValueError('Unsupported SVG element: '+node.tag)
        for k,v in node.attrib.items():
            k=k.split('}')[-1].lower()
            if k.startswith('on') or k in ('href','style','base') or '\\' in v:
                raise ValueError('External SVG references or scripts are unsupported')
            if re.search(r'url\s*\(',v,re.I) and not re.fullmatch(r'url\(#[\w.:-]+\)',v.strip()):
                raise ValueError('Only local SVG references are supported')
    return text.encode('utf-8')
