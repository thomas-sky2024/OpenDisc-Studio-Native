"""Editable visual menu source -> canonical HTML/CSS/YAML. GPL-3.0.

Not a second authoring engine. The existing script compiler remains authoritative.
"""
import copy
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import tempfile
from core.script_menu import ROOT, context, manifest
from modules.fonts import SUBTITLE_FONT_PATH, MENU_FONT_PATH

ID = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
COLOR = re.compile(r'^#[0-9a-fA-F]{6}$')
FONTS = {'Noto Sans': 'NotoSans-Regular.ttf', 'Liberation Sans': 'LiberationSans-Regular.ttf'}


THEMES = {
    'macos-light': dict(background='#F5F5F7', secondary='#DFEAF7', ink='#1D1D1F', fill='#FFFFFF', border='#D1D5DB', accent='#007AFF', focus_text='#FFFFFF', pressed='#0059C7', pressed_text='#FFFFFF', opacity=96, radius=18),
    'macos-dark': dict(background='#1C1C1E', secondary='#303A4B', ink='#F5F5F7', fill='#2C2C2E', border='#535357', accent='#0A84FF', focus_text='#FFFFFF', pressed='#66B2FF', pressed_text='#101419', opacity=100, radius=18),
    'soft-frost': dict(background='#263B59', secondary='#879AB4', ink='#F6FAFF', fill='#FFFFFF', border='#EAF2FC', accent='#007AFF', focus_text='#FFFFFF', pressed='#5BABFF', pressed_text='#10283F', opacity=80, radius=24),
    'warm': dict(background='#EDE8DF', secondary='#D7D3C7', ink='#242A2B', fill='#F9F7F1', border='#BFC4B9', accent='#475B4D', focus_text='#FFFFFF', pressed='#273D2F', pressed_text='#FFFFFF', opacity=100, radius=8),
    'cinema': dict(background='#111820', secondary='#35485C', ink='#F5F3EE', fill='#202A36', border='#202A36', accent='#E6C98A', focus_text='#18202A', pressed='#FFFFFF', pressed_text='#18202A', opacity=100, radius=8),
}


def apply_theme(data, theme):
    if theme not in THEMES:raise ValueError('Unknown visual style')
    palette=THEMES[theme];data['theme']=theme
    for page in data['pages']:
        page['color']=palette['background'];page['secondary']=palette['secondary']
        for item in page['elements']:
            ink='#142336' if theme=='soft-frost' and item['kind']=='button' else palette['ink']
            item['normal']=appearance(palette['fill'],ink,palette['border'])
            item['normal']['opacity']=palette['opacity']
            item['selected']=appearance(palette['accent'],palette['focus_text'],palette['accent'])
            item['activated']=appearance(palette['pressed'],palette['pressed_text'],palette['pressed'])
            item['radius']=palette['radius'] if item['kind']=='button' else 0
    return data


def appearance(fill, text, border):
    return dict(fill=fill, text=text, border=border, opacity=100)


def element(key, label, action, box):
    return dict(id=key, role=None, kind='button' if action else 'text', label=label, action=action or '', box=box,
                font_size=32 if action else 56, font_family='Noto Sans', font_weight=400, italic=False, radius=8 if action else 0,
                normal=appearance('#202A36', '#F5F3EE', '#202A36'),
                selected=appearance('#E6C98A', '#18202A', '#F2D9A5'),
                activated=appearance('#FFFFFF', '#18202A', '#FFFFFF'))


def new_page(key, name, note=''):
    return dict(id=key, name=name, film_id=None, color='#111820', secondary='#35485C', gradient=True,
                image='', image_opacity=65, elements=[
                    element('heading', name, '', [120,100,1680,120]),
                    dict(element('note',note,'',[120,240,1680,80]),font_size=26)])


def targets(project):
    result=[]
    for title in context(project):
        fid=title['id']; name=title['name']
        result.append(dict(id='title:'+fid,label='Play · '+name))
        for c in title['chapters']:
            result.append(dict(id=f'chapter:{fid}:{c["id"]}',label=f'{name} · Chapter · {c["name"]}'))
        for t in title['audio']:
            result.append(dict(id=f'audio:{fid}:{t["id"]}',label=f'{name} · Audio · {t["lang"]} · {t["id"]}'))
        if title['subtitles']:
            result.append(dict(id=f'subtitle:{fid}:off',label=name+' · Subtitles off'))
        for t in title['subtitles']:
            result.append(dict(id=f'subtitle:{fid}:{t["id"]}',label=f'{name} · Subtitle · {t["lang"]} · {t["id"]}'))
    return result


def seed(project, preset='cinema', theme='macos-dark'):
    films=context(project)
    if not films: raise ValueError('Import at least one film before using the visual wizard')
    if preset not in ('cinema','cards','minimal','sidebar','gallery'): raise ValueError('Unknown layout preset')
    pages=[]
    def add(key,name,note=''):
        page=new_page(key,name,note)
        if preset=='sidebar':
            page['elements'][0]['box']=[800,120,980,160]
            page['elements'][1]['box']=[800,320,980,260]
        pages.append(page);return page
    def button(page,key,label,action,index):
        if preset=='sidebar':
            box=[120,140+index*130,560,104]
        elif preset=='gallery':
            box=[120+(index%3)*580,360+(index//3)*210,520,180]
        elif preset=='cards':
            box=[120+(index%2)*840,360+(index//2)*150,800,120]
        else:
            box=[120,340+index*100,900 if preset=='minimal' else 720,84]
        page['elements'].append(element(key,label,action,box))
    def back(page,action='menu:main'):
        page['elements'].append(element('back','Back',action,[120,930,300,72]))
    def groups(items,size=6):return [items[i:i+size] for i in range(0,len(items),size)] or [[]]
    def navigation(page,base,index,count,back_action='menu:main'):
        back(page,back_action)
        if index:page['elements'].append(element('previous','Previous','menu:'+base+str(index),[520,930,300,72]))
        if index+1<count:page['elements'].append(element('next','Next','menu:'+base+str(index+2),[1440,930,300,72]))
    main=add('main', project.settings.project_name or 'Film Collection','Choose a film, then chapters, audio and subtitles.')
    button(main,'choose-films','Choose Film','menu:films-1',0)
    button(main,'play-all','Play All','title:'+films[0]['id'],1)
    main['elements'][-1]['role']='sequence'
    button(main,'settings','Disc Settings','menu:settings',2)
    button(main,'information','Information','menu:information',3)
    film_groups=groups(list(enumerate(films,1)))
    for i,group in enumerate(film_groups):
        page=add(f'films-{i+1}','Choose Film','Each film has its own chapters and stream settings.')
        for j,(number,title) in enumerate(group):button(page,f'film-{number}',title['name'],f'menu:film-{number}',j)
        navigation(page,'films-',i,len(film_groups))
    for number,title in enumerate(films,1):
        page=add(f'film-{number}',title['name'],f'{len(title["chapters"])} chapters · {len(title["audio"])} audio · {len(title["subtitles"])} subtitles')
        page['film_id']=title['id']
        button(page,'play','Play Film','title:'+title['id'],0)
        index=1
        if title['chapters']:
            button(page,'chapters','Chapters',f'menu:chapters-{number}-1',index);index+=1
            chapter_groups=groups(title['chapters'])
            for i,group in enumerate(chapter_groups):
                cp=add(f'chapters-{number}-{i+1}',title['name']+' · Chapters')
                cp['film_id']=title['id']
                for j,chapter in enumerate(group):button(cp,f'chapter-{j+1}',chapter['name'],f'chapter:{title["id"]}:{chapter["id"]}',j)
                navigation(cp,f'chapters-{number}-',i,len(chapter_groups),f'menu:film-{number}')
        choices=[]
        for track in title['audio']:choices.append((f'audio:{title["id"]}:{track["id"]}','Audio · '+track['lang'].upper()))
        if title['subtitles']:choices.append((f'subtitle:{title["id"]}:off','Subtitles off'))
        for track in title['subtitles']:choices.append((f'subtitle:{title["id"]}:{track["id"]}','Subtitle · '+track['lang'].upper()))
        if choices:
            button(page,'tracks','Audio & Subtitles',f'menu:tracks-{number}-1',index)
            track_groups=groups(choices)
            for i,group in enumerate(track_groups):
                tp=add(f'tracks-{number}-{i+1}',title['name']+' · Settings','Selections apply when this film starts; choose Play Film afterwards.')
                tp['film_id']=title['id']
                for j,(action,label) in enumerate(group):button(tp,f'track-{j+1}',label,action,j)
                navigation(tp,f'tracks-{number}-',i,len(track_groups),f'menu:film-{number}')
        back(page,'menu:films-1')
    settings=add('settings','Disc Settings','Playback mode and film order are set in the Designer before building this disc. Audio/subtitles belong to each film.')
    back(settings)
    info=add('information','Information','Add film credits, provider name or source information here.')
    back(info)
    result=dict(format='opendisc-script-design',version=1,engine='hdmv',preset=preset,main='main',end_mode='chain',order=[f['id'] for f in films],pages=pages)
    apply_theme(result,theme)
    validate(result,project)
    return result


def validate(data,project,draft=False,allow_added_films=False,allow_stale_targets=False):
    if not isinstance(data,dict) or len(json.dumps(data))>512000:raise ValueError('Visual design is invalid or too large')
    if data.get('format')!='opendisc-script-design':raise ValueError('Unsupported visual source format')
    if data.get('version')!=1:raise ValueError('Unsupported visual design version')
    if data.get('preset') not in ('cinema','cards','minimal','sidebar','gallery'):raise ValueError('Unknown layout preset')
    if data.get('theme') is not None and data['theme'] not in THEMES:raise ValueError('Unknown visual style')
    if data.get('engine')!='hdmv':raise ValueError('BD-J runtime is not implemented; visual export currently requires HDMV')
    if data.get('end_mode') not in ('chain','single','repeat'):raise ValueError('Choose a playback policy')
    order=data.get('order',[])
    project_ids={f.id for f in project.films}
    if (not isinstance(order,list) or not all(isinstance(fid,str) for fid in order)
            or len(order)!=len(set(order)) or not order or not set(order)<=project_ids
            or (not allow_added_films and set(order)!=project_ids)):
        raise ValueError('Film list changed. Create a new design or update its title order.')
    pages=data.get('pages',[])
    if not 1<=len(pages)<=60:raise ValueError('HDMV visual design supports 1–60 pages; reduce the number of pages')
    page_ids=[p.get('id') for p in pages]
    if any(not isinstance(i,str) or not ID.fullmatch(i) for i in page_ids) or len(page_ids)!=len(set(page_ids)):raise ValueError('Page IDs must be unique ASCII identifiers')
    if data.get('main') not in page_ids:raise ValueError('Choose a valid main page')
    allowed={x['id'] for x in targets(project)} | {'menu:'+i for i in page_ids}
    positions=data.get('node_positions',{})
    if not isinstance(positions,dict) or len(positions)>1000:raise ValueError('Invalid node positions')
    for key,point in positions.items():
        is_stale_stream = allow_stale_targets and isinstance(key,str) and key.split(':',1)[0] in ('chapter','audio','subtitle')
        if (key not in allowed and not is_stale_stream) or not isinstance(point,list) or len(point)!=2 or any(type(v) is not int or not 0<=v<=50000 for v in point):raise ValueError('Invalid node position or target')
    graph={p:set() for p in page_ids}
    def color(value):
        if not isinstance(value,str) or not COLOR.fullmatch(value):raise ValueError('Use #RRGGBB colors')
    def integer(value,low,high):
        if type(value) is not int or not low<=value<=high:raise ValueError(f'Expected integer from {low} to {high}')
    for page in pages:
        if not isinstance(page.get('name'),str) or (not draft and not page['name'].strip()) or len(page['name'])>160:raise ValueError('Page name must contain at most 160 characters')
        if page.get('film_id') is not None and page['film_id'] not in order:raise ValueError('Unknown film context')
        color(page.get('color'));color(page.get('secondary'))
        if type(page.get('gradient')) is not bool:raise ValueError('Invalid gradient option')
        integer(page.get('image_opacity'),0,100)
        if not isinstance(page.get('image'),str):raise ValueError('Invalid image path')
        elements=page.get('elements',[])
        if not (0 if draft else 1)<=len(elements)<=60:raise ValueError('A page supports up to 60 text/button elements')
        ids=[];buttons=[]
        for item in elements:
            if not isinstance(item.get('id'),str) or not ID.fullmatch(item['id']) or item['id'] in ids:raise ValueError('Element IDs must be unique per page')
            ids.append(item['id'])
            if item.get('role') not in (None,'sequence'):raise ValueError('Unknown managed element role')
            if item.get('role')=='sequence' and item.get('kind')!='button':raise ValueError('Playback sequence role requires a button')
            if item.get('kind') not in ('button','text'):raise ValueError('Only button and text elements are supported')
            if not isinstance(item.get('label'),str) or len(item['label'])>500:raise ValueError('Text must contain at most 500 characters')
            box=item.get('box',[])
            if len(box)!=4:raise ValueError('Element requires X, Y, width and height')
            for value in box:integer(value,-100000 if draft else 0,100000 if draft else 1920)
            x,y,w,h=box
            if not draft and (w<8 or h<8 or x<96 or y<54 or x+w>1824 or y+h>1026):raise ValueError('Keep elements inside the title-safe area (96,54)–(1824,1026)')
            integer(item.get('font_size'),16,100);integer(item.get('radius'),0,32)
            if item.get('font_family','Noto Sans') not in FONTS:raise ValueError('Choose a bundled menu font')
            if type(item.get('font_weight',400)) is not int or item.get('font_weight',400) not in (400,700):raise ValueError('Choose regular or bold text')
            if type(item.get('italic',False)) is not bool:raise ValueError('Invalid italic option')
            for state in ('normal','selected','activated'):
                style=item.get(state,{})
                for key in ('fill','text','border'):color(style.get(key))
                integer(style.get('opacity'),0,100)
            if item['kind']=='button':
                action_kind = str(item.get('action','')).split(':',1)[0]
                if not draft and item.get('action') not in allowed and not (allow_stale_targets and action_kind in ('chapter','audio','subtitle')):raise ValueError('Unknown page/title/chapter/stream target: '+str(item.get('action')))
                if not draft and item['action'].split(':')[0] in ('audio','subtitle') and page.get('film_id')!=item['action'].split(':')[1]:raise ValueError('Audio/subtitle choices must belong to this page’s film context')
                if item['action'].startswith('menu:') and item['action'][5:] in graph:graph[page['id']].add(item['action'][5:])
                if not draft and any(x<a+c and a<x+w and y<b+d and b<y+h for a,b,c,d in buttons):raise ValueError('Buttons overlap on '+page['name'])
                buttons.append(box)
        if not (0 if draft else 1)<=len(buttons)<=24:raise ValueError('Each page needs 1–24 interactive buttons')
    if draft:return data
    seen=set();pending=[data['main']]
    while pending:
        item=pending.pop()
        if item not in seen:seen.add(item);pending.extend(graph[item]-seen)
    if seen!=set(page_ids):raise ValueError('Some pages cannot be reached from Main. Connect them with a button.')
    # Every page needs a navigation route back to Main (unless already Main).
    for start in page_ids:
        seen=set();pending=[start]
        while pending:
            item=pending.pop()
            if item not in seen:seen.add(item);pending.extend(graph[item]-seen)
        if data['main'] not in seen:raise ValueError('Add a route back to Main on '+start)
    return data


def restyle(data,project,theme):
    result=copy.deepcopy(data)
    apply_theme(result,theme)
    validate(result,project,draft=True)
    return result


def save_design(data,project,destination,source=None):
    """Write a new, complete source directory. Never replace existing source."""
    import yaml
    data=copy.deepcopy(data);validate(data,project)
    dest=Path(destination).absolute()
    if dest.exists() or dest.is_symlink():raise ValueError('Choose a new source folder; existing folders are never overwritten')
    dest.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.visual-menu-',dir=dest.parent))
    try:
        (staging/'assets').mkdir()
        shutil.copy2(SUBTITLE_FONT_PATH,staging/'assets/NotoSans-Regular.ttf')
        shutil.copy2(Path(SUBTITLE_FONT_PATH).parent/'LICENSE-NotoSans.txt',staging/'assets/LICENSE-NotoSans.txt')
        shutil.copy2(MENU_FONT_PATH,staging/'assets/LiberationSans-Regular.ttf')
        shutil.copy2(Path(MENU_FONT_PATH).parent/'LICENSE-LiberationSans.txt',staging/'assets/LICENSE-LiberationSans.txt')
        (staging/'AI_AUTHORING.md').write_text(
            '# Visual menu source and Code mode\n\n'
            'HTML/CSS/YAML are editable code. visual-design.json is the visual source snapshot. '
            'Editing code disables visual reopen to prevent overwriting code changes. '
            'Use target-catalog.json for stable actions. Build to a new output folder and inspect '
            'report.json, HDMV readback and simulation. BD-J runtime is not implemented.\n\n'
            +(ROOT/'script_menu/AGENTS.md').read_text(encoding='utf-8'),encoding='utf-8')
        catalog=targets(project)+[dict(id='menu:'+p['id'],label='Page · '+p['name']) for p in data['pages']]
        (staging/'target-catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf-8')
        css=["@font-face{font-family:MenuSans;src:url('assets/NotoSans-Regular.ttf')} @font-face{font-family:MenuLiberation;src:url('assets/LiberationSans-Regular.ttf')} *{box-sizing:border-box} html,body{margin:0;width:1920px;height:1080px;overflow:hidden;font-family:MenuSans,sans-serif} .backdrop{position:absolute;inset:0;background-size:cover;background-position:center} .element{position:absolute;margin:0;overflow:hidden;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.2} button.element{appearance:none;outline:none;border:3px solid;display:flex;align-items:center;text-align:left;padding:12px 24px;font-family:inherit} div.element{border:0;background:transparent}"]
        definitions=[]
        for page in data['pages']:
            image=page['image']
            backdrop=''
            if image:
                image_path=Path(image)
                if not image_path.is_absolute():
                    if not source:raise ValueError('Reopen the design source folder before copying its background image')
                    image_path=(Path(source)/image_path).resolve()
                    if not image_path.is_relative_to(Path(source).resolve()):raise ValueError('Background image leaves the source folder')
                if image_path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or not image_path.is_file() or image_path.stat().st_size>32*1024*1024:raise ValueError('Choose a local PNG/JPEG/WebP background under 32 MB')
                from PIL import Image
                with Image.open(image_path) as im:
                    if im.width*im.height>40_000_000:raise ValueError('Background image is too large')
                    im.verify()
                relative='assets/'+page['id']+image_path.suffix.lower()
                shutil.copy2(image_path,staging/relative);page['image']=relative
                backdrop=f'<div class="backdrop" style="background-image:url(\'{relative}\');opacity:{page["image_opacity"]/100}"></div>'
            background=f'linear-gradient(120deg,{page["color"]},{page["secondary"]})' if page['gradient'] else page['color']
            body=[];rules=[f'body{{background:{background};color:#FFFFFF}}']
            for item in page['elements']:
                selector='[id="'+item['id']+'"].element';x,y,w,h=item['box']
                rules.append(f'{selector}{{left:{x}px;top:{y}px;width:{w}px;height:{h}px;font-size:{item["font_size"]}px;border-radius:{item["radius"]}px}}')
                family='MenuLiberation' if item.get('font_family')=='Liberation Sans' else 'MenuSans'
                rules.append(f'{selector}{{font-family:{family},sans-serif;font-weight:{item.get("font_weight",400)};font-style:{"italic" if item.get("italic",False) else "normal"}}}')
                for state,pseudo in [('normal',''),('selected',':focus'),('activated',':active')]:
                    style=item[state];fill=style['fill'];rgb=','.join(str(int(fill[i:i+2],16)) for i in (1,3,5))
                    rules.append(f'{selector}{pseudo}{{color:{style["text"]};'+(f'background:rgba({rgb},{style["opacity"]/100});border-color:{style["border"]};' if item['kind']=='button' else '')+'}')
                action=item['action'];label=item['label']
                if item.get('role')=='sequence':
                    action='title:'+data['order'][0]
                    names={'chain':'Play All','single':'Play First Film','repeat':'Repeat All'}
                    if label in names.values() or not label.strip():label=names[data['end_mode']]
                    item['action']=action;item['label']=label
                if item['kind']=='button':body.append(f'<button class="element" id="{item["id"]}" data-action="{html.escape(action,quote=True)}">{html.escape(label)}</button>')
                else:body.append(f'<div class="element" id="{item["id"]}">{html.escape(label)}</div>')
            # Per-page styles prevent IDs on different pages influencing each other.
            document='<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="theme.css"><style>'+''.join(rules)+'</style></head><body>'+backdrop+''.join(body)+'</body></html>'
            (staging/(page['id']+'.html')).write_text(document,encoding='utf-8')
            definitions.append(dict(id=page['id'],name=page['name'][:100],file=page['id']+'.html'))
        (staging/'theme.css').write_text('\n'.join(css),encoding='utf-8')
        (staging/'disc.yaml').write_text(yaml.safe_dump(dict(version=1,engine='hdmv',main=data['main'],end_mode=data['end_mode'],order=data['order'],pages=definitions),allow_unicode=True,sort_keys=False),encoding='utf-8')
        (staging/'visual-design.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        manifest(staging)
        inventory={str(p.relative_to(staging)):hashlib.sha256(p.read_bytes()).hexdigest() for p in staging.rglob('*') if p.is_file()}
        (staging/'visual-source-checksums.json').write_text(json.dumps(inventory,indent=2))
        if dest.exists():raise ValueError('Source folder already exists')
        staging.rename(dest)
        return str(dest)
    except BaseException:
        shutil.rmtree(staging,ignore_errors=True);raise


def load_design(project,source):
    root=Path(source).resolve()
    inventory=json.loads((root/'visual-source-checksums.json').read_text())
    for name,digest in inventory.items():
        path=(root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Source changed in Code mode. Keep editing the HTML/CSS or create a new visual source; automatic HTML import is not supported.')
    # The editor needs to open the saved layout before it can append newly
    # imported films or reconcile modified audio/subtitle/chapter tracks.
    # Saving/exporting still enforces the complete, valid target set.
    data=json.loads((root/'visual-design.json').read_text());validate(data,project,allow_added_films=True,allow_stale_targets=True)
    for page in data['pages']:
        if page['image']:page['image']=str((root/page['image']).resolve())
    return data
