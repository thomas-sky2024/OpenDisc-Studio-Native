"""Versioned, Qt-free interchange and guided HDMV authoring. GPL-3.0.
The supported subset is explicit; unimplemented layers/animation/BD-J never silently export.
"""
from copy import deepcopy
from dataclasses import asdict, fields
from pathlib import Path
import json
import math
from core.disc_model import MenuNode, MenuButton, Background, ButtonStyle, new_id
from core import menu_design, menu_layout, menu_templates, studio_pro
from core.disc_rules import has_target

FORMAT = 'opendisc-visual-menu'
DIRECTIONS = ('up','down','left','right')
ACTIONS = ('nav','chapter','audio','subtitle')


def document(project):
    if project.settings.popup_pilot == "script":raise ValueError("Script popup is not represented by V JSON; keep the compiled project and script source.")
    return {'format':FORMAT,'version':1,'canvas':[1920,1080], 'engine':'auto',
            'pages':[asdict(m) for m in project.menus], 'timeline':[],
            'popup':{'layout':project.settings.popup_pilot,
                     'sections':list(project.settings.popup_sections)},
            'titles':[{'id':f.id,'name':f.name} for f in project.films]}


def read_document(path):
    path=Path(path)
    if path.stat().st_size>8*1024*1024: raise ValueError('Menu document too large')
    return json.loads(path.read_text(encoding='utf-8'))


def save_document(project,path):
    from core.atomic_json import write_json_atomic
    write_json_atomic(path,document(project))


def _construct(cls, data):
    if not isinstance(data,dict) or set(data)-{f.name for f in fields(cls)}:
        raise ValueError(f'Unsupported {cls.__name__} fields')
    return cls(**data)


def _validate(doc):
    if not isinstance(doc,dict) or set(doc)-{'format','version','canvas','engine','pages','timeline','popup','titles'}:
        raise ValueError('Unknown menu document fields')
    if doc.get('format')!=FORMAT or doc.get('version')!=1 or doc.get('canvas')!=[1920,1080]:
        raise ValueError('Unsupported menu format/version/canvas')
    if doc.get('engine') not in ('auto','hdmv','bdj'): raise ValueError('Unknown engine')
    if not isinstance(doc.get('pages'),list) or not 1<=len(doc['pages'])<=120: raise ValueError('Expected 1–120 pages')
    if not isinstance(doc.get('timeline'),list): raise ValueError('Invalid timeline')
    popup=doc.get('popup')
    if not isinstance(popup,dict) or set(popup)!={'layout','sections'} or popup['layout'] not in ('off','bottom','side','floating'):
        raise ValueError('Invalid popup configuration')
    validate_sections(popup['sections'])


def validate_sections(sections):
    if not isinstance(sections,list) or any(s not in ('Songs','Chapters','Audio','Subtitles') for s in sections) or len(set(sections))!=len(sections):
        raise ValueError('Invalid popup sections')


def apply_document(project, doc):
    """Replace menu pages only. Preserve film data. Commit after all validation."""
    _validate(doc)
    if doc['engine']=='bdj': raise ValueError('BD-J compiler not installed; no HDMV fallback')
    if doc['timeline']: raise ValueError('Keyframe animations are preview-only; cannot export as HDMV')
    trial=deepcopy(project); pages=[]; ids=set(); button_ids=set()
    for raw in doc['pages']:
        m=dict(raw); m['background']=_construct(Background,m['background']); m['button_style']=_construct(ButtonStyle,m['button_style'])
        m['buttons']=[_construct(MenuButton,b) for b in m['buttons']]
        page=_construct(MenuNode,m)
        if not isinstance(page.id,str) or not page.id or page.id in ids or trial.film(page.id) or page.id=='start': raise ValueError('Duplicate/invalid page ID')
        ids.add(page.id)
        if not 1<=len(page.buttons)<=24: raise ValueError('Expected 1–24 buttons per page in visual import')
        local={b.id for b in page.buttons}
        if page.default_button_id is not None and page.default_button_id not in local: raise ValueError('Unknown default button')
        if page.button_style.kind not in ('text','shape'): raise ValueError('Unknown style')
        import re
        for state in ('normal','selected','activated'):
            if not re.fullmatch(r'#[0-9A-Fa-f]{6}',getattr(page.button_style,'color_'+state)) or not 0<=getattr(page.button_style,'opacity_'+state)<=100:
                raise ValueError('Invalid button state color/opacity')
        if page.button_style.text_font not in ('liberation','noto') or page.button_style.text_treatment not in ('classic','text','underline') or page.button_style.text_align not in ('left','center','right') or not 0<=page.button_style.text_size<=96:
            raise ValueError('Unsupported typography')
        for b in page.buttons:
            if not isinstance(b.id,str) or not b.id or b.id in button_ids or b.kind not in ACTIONS: raise ValueError('Duplicate/invalid button')
            button_ids.add(b.id)
            if any(d not in DIRECTIONS or t not in local for d,t in b.dpad.items()): raise ValueError('Invalid D-pad target')
            for geom in (b.position,b.size):
                if geom is not None and (not isinstance(geom,list) or len(geom)!=2 or any(type(v)!=int for v in geom)):
                    raise ValueError('Expected integer pixel geometry')
            x,y,w,h=menu_layout.button_box(page,b)
            if min(x,y)<0 or min(w,h)<=0 or x+w>1920 or y+h>1080: raise ValueError('Button outside canvas')
        pages.append(page)
    trial.menus=pages
    trial.settings.popup_pilot=doc['popup']['layout']; trial.settings.popup_sections=list(doc['popup']['sections'])
    if not trial.node(trial.start_target) or any(f.end_target and not trial.node(f.end_target) for f in trial.films): raise ValueError('Import would break start/end links')
    for page in pages:
        if page.default_film_id and not trial.film(page.default_film_id): raise ValueError('Unknown default title')
        for b in page.buttons:
            if not (trial.node(b.target) if b.kind=='nav' else has_target(trial,page,b)): raise ValueError(f'Missing target: {page.name} / {b.label or b.id}')
        if len(menu_design.reachable_buttons(trial,page))!=len(page.buttons): raise ValueError('Unreachable button: '+page.name)
    from core.disc_adapter import build_export_plan
    plan=build_export_plan(trial)
    if plan.unreachable_menus: raise ValueError('Unreachable menu pages')
    trial.view.node_positions={k:v for k,v in trial.view.node_positions.items() if k=='start' or trial.node(k)}
    for i,page in enumerate(pages): trial.view.node_positions.setdefault(page.id,[320,220*i])
    project.menus=trial.menus; project.settings=trial.settings; project.view=trial.view


def auto_navigation(project,menu_id,repair=False):
    menu=project.menu(menu_id)
    if not menu: raise ValueError('Unknown menu')
    for b in menu.buttons: b.dpad={}
    if repair and len(menu_design.reachable_buttons(project,menu))!=len(menu.buttons):
        # Keep spatial navigation unless it fails reachability. Then provide a cyclic up/down path.
        ordered=sorted(menu.buttons,key=lambda b:(menu_layout.button_box(menu,b)[1],menu_layout.button_box(menu,b)[0]))
        for i,b in enumerate(ordered): b.dpad={'up':ordered[i-1].id,'down':ordered[(i+1)%len(ordered)].id}
    return menu_design.dpad_targets(project,menu)


def smart_menu(project,parent_id,film_ids,preset='Concert Amber',mode='chain',chapters=True,languages=True,popup='off'):
    from core.playlist_studio import create_playlist
    from core.disc_adapter import build_export_plan
    trial=deepcopy(project); parent=trial.menu(parent_id); ids=list(film_ids)
    if not parent or not ids or len(set(ids))!=len(ids) or any(not trial.film(i) for i in ids): raise ValueError('Select valid titles and parent')
    if preset not in studio_pro.PRESETS or popup not in ('off','bottom','side','floating'): raise ValueError('Unknown preset/layout')
    if any(m.name.startswith('Playlist Selection ') for m in trial.menus): raise ValueError('Generated playlist already exists')
    pages=create_playlist(trial,parent_id,ids,mode)
    # The wizard keeps pre-existing buttons and explicitly warns via UI before rearranging parent.
    if len(ids)==1:
        f=trial.film(ids[0])
        if chapters and f.chapters and not menu_templates.chapter_menus(trial,f.id):
            pages += [m.id for m in menu_templates.create_chapter_menus(trial,f.id,6,parent_id=parent_id)]
        if languages and (f.audio_tracks or f.subtitle_tracks) and not menu_templates.film_language_menu(trial,f.id):
            modes=menu_templates.language_modes(f)
            if modes: pages += [m.id for m in menu_templates.create_language_menus(trial,f.id,modes[0],parent_id=parent_id)]
    for mid in [parent_id]+pages:
        studio_pro.apply_preset(trial,mid,preset,'grid'); auto_navigation(trial,mid,True)
    trial.settings.popup_pilot=popup
    build_export_plan(trial)
    for name in ('menus','films','settings','view'): setattr(project,name,getattr(trial,name))
    return pages


def engine_report(project):
    from core.disc_adapter import build_export_plan
    lines=['HDMV: existing M5 compiler; BD-J: NOT IMPLEMENTED; no automatic fallback.']
    try:
        plan=build_export_plan(project)
        lines.append(f'HDMV plan built: {len(plan.title_ids)} titles, {len(plan.page_ids)} reachable pages')
        if plan.unreachable_menus: lines.append('Unreachable pages: '+', '.join(plan.unreachable_menus))
    except Exception as e: lines.append('HDMV plan error: '+str(e))
    for menu in project.menus: lines.append(studio_pro.navigation_report(project,menu))
    if project.settings.popup_pilot!='off': lines.append('Pop-up remains experimental: 2D AVC 1080p23.976/24, single PlayItem; hardware unverified.')
    return '\n\n'.join(lines)


def interpolate(keyframes, time):
    """Preview-only linear keyframes: [seconds,x,y,opacity]. No export claim."""
    if not keyframes or len(keyframes)>1000 or not math.isfinite(time): raise ValueError('Invalid timeline')
    previous=-1
    for k in keyframes:
        if len(k)!=4 or any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in k) or not 0<=k[0]<=3600 or k[0]<=previous or not 0<=k[3]<=1:
            raise ValueError('Invalid keyframe')
        previous=k[0]
    if time<=keyframes[0][0]: return tuple(keyframes[0][1:])
    for a,b in zip(keyframes,keyframes[1:]):
        if time<=b[0]:
            t=(time-a[0])/(b[0]-a[0]); return tuple(x+(y-x)*t for x,y in zip(a[1:],b[1:]))
    return tuple(keyframes[-1][1:])


def popup_preview(project,film_id,style,sections):
    """Render actual generated button graphics from a synthetic playlist, not the film."""
    import tempfile
    from modules.sim_disc import build_film_mpls
    from modules.bdsim.disc import read_playlist
    from modules.popup_author import popup_pages
    from modules.menu_author import button_state_image
    from PIL import Image
    validate_sections(sections)
    f=project.film(film_id)
    if not f: raise ValueError('Select a title')
    from modules.mpls.mpls_reader import parse_chapter_time
    marks=[parse_chapter_time(c.time) for c in f.chapters] or [0]
    if any(t is None or t<0 for t in marks): raise ValueError('Invalid chapter timestamp')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'preview.mpls';p.write_bytes(build_film_mpls('00001',max(marks)+60,24,[(0x81,t.lang) for t in f.audio_tracks],[t.lang for t in f.subtitle_tracks],marks))
        pl=read_playlist(str(p),1)
    pages=popup_pages(pl,[f.name for f in project.films],style,sections)
    rendered=[]
    for _,specs in pages:
        image=Image.new('RGBA',(1920,1080),(28,39,54,255))
        for b in specs:
            image.alpha_composite(button_state_image(b,b.width,b.height,'selected' if b.is_default else 'normal'),(b.x,b.y))
        rendered.append(image.resize((480,270),Image.Resampling.LANCZOS))
    return rendered
