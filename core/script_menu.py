"""S: HTML/CSS offline raster compiler. GPL-3.0. No runtime browser on disc."""
import copy, io, json, math, os, re, shutil, tempfile
from pathlib import Path
from urllib.parse import urlsplit, unquote
from PIL import Image, ImageChops
from core.disc_model import MenuNode, MenuButton, Background

ROOT=Path(__file__).resolve().parents[1]
STATES=('normal','selected','activated')
ID=re.compile(r'^[A-Za-z0-9_-]{1,64}$')


def local(root,name):
    p=(root/name).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file(): raise ValueError('Missing/outside project asset: '+str(name))
    if p.stat().st_size>32*1024*1024: raise ValueError('Asset too large: '+str(name))
    return p


def manifest(root):
    import yaml, jsonschema
    p=local(root,'disc.yaml')
    if p.stat().st_size>128000: raise ValueError('Manifest too large')
    raw=p.read_text(encoding='utf-8')
    # Reject YAML aliases, tags and duplicate keys rather than expanding untrusted graphs.
    if any(isinstance(t,(yaml.tokens.AliasToken,yaml.tokens.AnchorToken,yaml.tokens.TagToken)) for t in yaml.scan(raw)):
        raise ValueError('YAML aliases/tags are not supported')
    class Unique(yaml.SafeLoader): pass
    def mapping(loader,node):
        result={}
        for k,v in node.value:
            key=loader.construct_object(k)
            if not isinstance(key,str) or key in result: raise ValueError('Duplicate/invalid YAML key')
            result[key]=loader.construct_object(v)
        return result
    Unique.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,mapping)
    data=yaml.load(raw,Loader=Unique)
    jsonschema.validate(data,json.loads((ROOT/'script_menu/schema.json').read_text()))
    if data['engine']=='bdj': raise ValueError('BD-J runtime is not implemented; no HDMV fallback')
    return data


def context(project):
    return [{'id':f.id,'name':f.name,'number':i+1,'chapters':[{'id':c.id,'name':c.name or c.time,'time':c.time} for c in f.chapters], 'audio':[{'id':t.id,'lang':t.lang} for t in f.audio_tracks], 'subtitles':[{'id':t.id,'lang':t.lang} for t in f.subtitle_tracks]} for i,f in enumerate(project.films)]


def expand(defs,songs,current=None):
    out=[]
    chapters = [dict(chapter, title_id=title['id'], title_name=title['name'])
                for title in songs for chapter in title['chapters']] if current is None else current['chapters']
    for d in defs:
        requires=d.get('requires')
        collection=d.get('each')
        if requires:
            if current is not None:
                if not current[requires]:continue
            elif (requires, collection) != ('chapters', 'chapters'):
                raise ValueError('Main pages support requires only with each: chapters')
            elif not chapters:
                continue
        if collection:
            if collection=='songs': items=songs
            elif collection=='chapters': items=chapters
            elif current is not None: items=current[collection]
            else:raise ValueError('Stream pagination requires a popup context')
            n=d.get('per_page',6); count=max(1,math.ceil(len(items)/n))
            for i in range(count):
                pid=d['id'] if i==0 else f"{d['id']}-{i+1}"
                chunk=items[i*n:(i+1)*n]
                out.append((dict(d,id=pid),{'songs':chunk if collection=='songs' else songs,'items':chunk,'offset':i*n,'page':i+1,'pages':count,'previous':None if i==0 else d['id'] if i==1 else f"{d['id']}-{i}",'next':f"{d['id']}-{i+2}" if i+1<count else None}))
        else: out.append((d,{'songs':songs,'items':[],'offset':0,'page':1,'pages':1,'previous':None,'next':None}))
    if len(out)>60 or len({d['id'] for d,_ in out})!=len(out) or any(not ID.fullmatch(d['id']) for d,_ in out): raise ValueError('Duplicate or excessive page IDs')
    return out


class Renderer:
    def __init__(self,root): self.root=root.resolve()
    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self.pw=sync_playwright().start()
        try:
            exe=os.environ.get('OPENDISC_CHROMIUM') or shutil.which('chromium')
            self.browser=self.pw.chromium.launch(executable_path=exe or None, headless=True, args=['--disable-background-networking'])
        except Exception: self.pw.stop(); raise
        return self
    def __exit__(self,*_):
        try:self.browser.close()
        finally:self.pw.stop()
    def render(self,definition,variables,dest,popup=False):
        from jinja2.sandbox import SandboxedEnvironment
        from jinja2 import StrictUndefined
        env=SandboxedEnvironment(autoescape=True,undefined=StrictUndefined)
        # No callable helpers or template includes; bounded source/output. Trusted local templates only.
        env.globals.clear()
        template=local(self.root,definition['file']).read_text(encoding='utf-8')
        if len(template)>128000:raise ValueError('HTML too large')
        html=env.from_string(template).render(**variables)
        if len(html)>512000:raise ValueError('Rendered HTML too large')
        c=self.browser.new_context(viewport={'width':1920,'height':1080},device_scale_factor=1,service_workers='block',java_script_enabled=False)
        from bs4 import BeautifulSoup
        import base64, mimetypes
        soup=BeautifulSoup(html,'html.parser')
        def asset(name,base):
            if urlsplit(name).scheme or name.startswith(('/', '\\')) or '?' in name or '#' in name:raise ValueError('Only relative local assets allowed: '+name)
            path=local(self.root, str((base/unquote(name)).relative_to(self.root)))
            if path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.woff','.woff2','.ttf','.otf'):raise ValueError('Unsupported asset: '+name)
            return 'data:'+ (mimetypes.guess_type(path)[0] or 'application/octet-stream')+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
        def css(text,base):
            if re.search(r'@import|\\',text,re.I):raise ValueError('CSS imports/escapes are unsupported')
            def sub(m):return 'url("'+asset(m.group(1).strip().strip("\"'"),base)+'")'
            return re.sub(r'url\(([^)]+)\)',sub,text,flags=re.I)
        base=local(self.root,definition['file']).parent
        for tag in soup.find_all(True):
            if tag.name in ('script','iframe','object','embed','video','audio','canvas','form','base','svg') or tag.has_attr('srcset') or tag.has_attr('http-equiv') or any(a.startswith('on') for a in tag.attrs):raise ValueError('Unsupported HTML element/attribute')
            if tag.name=='link':
                if tag.get('rel')!=['stylesheet']:raise ValueError('Only stylesheet links allowed')
                href=tag.get('href',''); path=local(self.root,str((base/href).relative_to(self.root)))
                if path.suffix.lower()!='.css':raise ValueError('Expected local CSS file')
                style=soup.new_tag('style');style.string=css(path.read_text(encoding='utf-8'),path.parent);tag.replace_with(style);continue
            if tag.has_attr('src'):tag['src']=asset(tag['src'],base)
            if tag.has_attr('href'):raise ValueError('Use data-action instead of href')
            if tag.has_attr('style'):tag['style']=css(tag['style'],base)
            if tag.name=='style':tag.string=css(tag.get_text(),base)
        if len(str(soup))>64*1024*1024:raise ValueError('Embedded page too large')
        html="""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; script-src 'none'">"""+str(soup)
        blocked=[]
        def route(r):blocked.append(r.request.url);r.abort()
        c.route('**/*',route); page=c.new_page(); page.set_default_timeout(8000)
        try:
            page.set_content(html,wait_until='load',timeout=15000)
            # Evaluation is compiler-owned; document scripts remain disabled.
            info=page.evaluate('''async () => {await document.fonts.ready; const bad=[...document.querySelectorAll('script,iframe,object,embed,video,audio,canvas,form,base')]; if(bad.length)throw Error('Unsupported HTML element'); for(const e of document.querySelectorAll('*')) {const s=getComputedStyle(e); if([...e.attributes].some(a=>a.name.startsWith('on'))||s.animationName!=='none'||s.transitionDuration.split(',').some(x=>parseFloat(x)>0)||s.backdropFilter!=='none')throw Error('Scripts/animation/transitions/backdrop-filter not supported');} if(document.documentElement.scrollWidth>1920||document.documentElement.scrollHeight>1080)throw Error('Layout exceeds canvas'); return [...document.querySelectorAll('[data-action]')].map(e=>({id:e.id,action:e.dataset.action,text:e.textContent.trim(),rect:e.getBoundingClientRect().toJSON(),nav:Object.fromEntries(['up','down','left','right'].filter(k=>e.dataset[k]).map(k=>[k,e.dataset[k]]))})); }''')
            if blocked:raise ValueError('Blocked asset: '+blocked[0])
            if page.evaluate("[...document.images].some(i=>!i.complete||!i.naturalWidth)"):raise ValueError('Image could not load')
            if not 1<=len(info)<=24:raise ValueError('Expected 1–24 interactive buttons per page')
            seen=set(); rows=[]
            for row in info:
                bid=row['id']; r=row['rect']; vals=[r['x'],r['y'],r['width'],r['height']]
                if not ID.fullmatch(bid) or bid in seen or any(abs(v-round(v))>0.001 for v in vals):raise ValueError('Unique button IDs and integer pixel bounds required')
                seen.add(bid); x,y,w,h=map(round,vals)
                if min(x,y)<0 or min(w,h)<8 or x+w>1920 or y+h>1080:raise ValueError('Invalid button bounds '+bid)
                if any(x<a+c and a<x+w and y<b+d and b<y+h for a,b,c,d in (r['box'] for r in rows)):raise ValueError('Overlapping buttons')
                rows.append(dict(id=bid,action=row['action'],label=row['text'][:160],box=[x,y,w,h],nav=row['nav'],images={}))
            default=definition.get('default',rows[0]['id'])
            if default not in seen or any(t not in seen for r in rows for t in r['nav'].values()):raise ValueError('Unknown default/D-pad target')
            def snap():return Image.open(io.BytesIO(page.screenshot(omit_background=True,animations='disabled',timeout=10000))).convert('RGBA')
            page.mouse.move(1919,1079); page.evaluate('document.activeElement.blur()')
            normal=snap(); normal.save(dest/'preview.png')
            def style(content):
                return page.evaluate_handle('(css)=>{const s=document.createElement("style");s.textContent=css;document.head.appendChild(s);return s;}',content)
            hide=style('[data-action], [data-action] * {visibility:hidden !important;}')
            bg=snap(); hide.evaluate('(e)=>e.remove()')
            if popup and bg.getchannel('A').getbbox():raise ValueError('Popup must be transparent outside interactive button artwork')
            if not popup:
                if bg.getchannel('A').getextrema() != (255,255):raise ValueError('Main menu background must be opaque')
                bg.save(dest/'background.png')
            checks=[]
            for row in rows:
                x,y,w,h=row['box']; selector='[id="'+row['id']+'"]'; loc=page.locator('[id="'+row['id']+'"]')
                if loc.count()!=1:raise ValueError('Duplicate HTML id')
                for state in STATES:
                    page.evaluate('document.activeElement.blur()'); page.mouse.move(1919,1079)
                    if state!='normal':loc.focus()
                    if state=='activated': page.mouse.move(x+w/2,y+h/2);page.mouse.down()
                    r=loc.bounding_box()
                    if not r or any(abs(r[k]-v)>0.001 for k,v in zip(('x','y','width','height'),row['box'])):raise ValueError('State changes button geometry')
                    if state != 'normal':
                        whole=snap(); whole.save(dest/f'{row["id"]}-{state}-preview.png');checks.append((row,state))
                    # Keep layout but make everything except target invisible. Suppress root background.
                    iso=style('html,body{background:transparent !important} *{visibility:hidden !important} '+selector+', '+selector+' *{visibility:visible !important}')
                    image=snap();iso.evaluate('(e)=>e.remove()')
                    bbox=image.getchannel('A').getbbox()
                    if bbox and (bbox[0]<x or bbox[1]<y or bbox[2]>x+w or bbox[3]>y+h):raise ValueError('Button artwork extends outside its box: '+row['id'])
                    cropped=image.crop((x,y,x+w,y+h));name=f"{row['id']}-{state}.png";cropped.save(dest/name);row['images'][state]=str(dest/name)
                    if state=='activated':page.mouse.up()
            # Verify normal reconstruction. Reject layering/filters/compositing that cannot be represented.
            rebuilt=bg.copy()
            for row in rows:
                with Image.open(row['images']['normal']) as im:rebuilt.alpha_composite(im.convert('RGBA'),tuple(row['box'][:2]))
            diff=ImageChops.difference(normal.convert('RGB'),rebuilt.convert('RGB'))
            if max(v[1] for v in diff.getextrema())>3 or ImageChops.difference(normal.getchannel('A'),rebuilt.getchannel('A')).getextrema()[1]>3:
                raise ValueError('HTML cannot be reconstructed as background + isolated buttons (layering/alpha)')
            for selected,state in checks:
                rebuilt=bg.copy()
                for row in rows:
                    with Image.open(row['images'][state if row is selected else 'normal']) as im:rebuilt.alpha_composite(im.convert('RGBA'),tuple(row['box'][:2]))
                with Image.open(dest/f'{selected["id"]}-{state}-preview.png') as im:
                    delta=ImageChops.difference(im.convert('RGBA'),rebuilt)
                    if max(v[1] for v in delta.getextrema())>3:raise ValueError('State changes other artwork: '+selected['id'])
            if blocked:raise ValueError('Blocked asset: '+blocked[0])
            return {'id':definition['id'],'default':default,'buttons':rows,'source_file':definition['file']}
        finally:c.close()


def resolve_actions(pages,actions):
    for page in pages:
        for row in page['buttons']:
            a=row['action']
            if a.startswith('@'):
                if a[1:] not in actions:raise ValueError('Unknown named action '+a)
                row['action']=actions[a[1:]]


def main_button(project,row,menu_ids,pid):
    a=row['action'].split(':'); b=MenuButton(id=f's_{len(pid)}_{pid}_{row["id"]}',label=row['label'],position=row['box'][:2],size=row['box'][2:],state_images=row['images'],dpad={k:f's_{len(pid)}_{pid}_{v}' for k,v in row['nav'].items()})
    if len(a)==2 and a[0]=='menu' and a[1] in menu_ids:b.target=menu_ids[a[1]]
    elif len(a)==2 and a[0]=='title' and project.film(a[1]):b.target=a[1]
    elif len(a)==3 and a[0] in ('chapter','audio','subtitle') and project.film(a[1]):
        f=project.film(a[1]); kind=a[0]; choices={'chapter':f.chapters,'audio':f.audio_tracks,'subtitle':f.subtitle_tracks}[kind]
        if not (kind=='subtitle' and a[2]=='off') and a[2] not in {t.id for t in choices}:raise ValueError('Unknown stream/chapter '+row['action'])
        b.kind=kind;b.film_id=f.id;b.content_ref=a[2]
    else:raise ValueError('Unsupported/unknown menu action: '+row['action'])
    return b


def popup_specs(pages,playlist,num_titles):
    from modules.igs.layout import MenuButtonSpec,MenuLayoutEngine
    from modules.popup_author import close_command,mark_command
    from modules.igs.segments import build_set_stream_cmd,build_set_button_page_cmd
    from modules.bdmv.movie_object_generator import cmd_jump_title
    if not pages or len(pages)>24:raise ValueError('Invalid script popup pages')
    page_ids={p['id']:i for i,p in enumerate(pages)}; result=[]; graph={p['id']:set() for p in pages}; closes=set()
    audio=[s for s in playlist.items[0].streams if s.kind=='audio'];subs=[s for s in playlist.items[0].streams if s.kind=='pg']
    for i,p in enumerate(pages):
        specs=[]; ids={r['id']:j+1 for j,r in enumerate(p['buttons'])}
        for j,r in enumerate(p['buttons'],1):
            a=r['action'].split(':'); command=None
            if a==['close']:command=[close_command()];closes.add(p['id'])
            elif len(a)==2 and a[0]=='page' and a[1] in page_ids:command=[build_set_button_page_cmd(page_ids[a[1]])];graph[p['id']].add(a[1])
            elif len(a)==2 and a[0]=='title' and a[1].isdigit() and 1<=int(a[1])<=num_titles:command=[cmd_jump_title(int(a[1]))]
            elif len(a)==2 and a[0]=='chapter' and a[1].isdigit() and 1<=int(a[1])<=len(playlist.chapter_marks):command=[close_command(),mark_command(playlist.chapter_marks[int(a[1])-1])]
            elif len(a)==2 and a[0]=='audio' and a[1].isdigit() and 1<=int(a[1])<=len(audio):command=[build_set_stream_cmd(audio_id=int(a[1]))]
            elif a==['subtitle','off'] and subs:command=[build_set_stream_cmd(subtitle_id=1,subtitle_on=False)]
            elif len(a)==2 and a[0]=='subtitle' and a[1].isdigit() and 1<=int(a[1])<=len(subs):command=[build_set_stream_cmd(subtitle_id=int(a[1]),subtitle_on=True)]
            if command is None:raise ValueError('Invalid popup action '+r['action'])
            x,y,w,h=r['box'];specs.append(MenuButtonSpec(j,r['label'],action_type='custom',nav_commands=command,x=x,y=y,width=w,height=h,is_default=r['id']==p['default'],state_images=r['images']))
        MenuLayoutEngine.link_spatial(specs)
        for s,r in zip(specs,p['buttons']):
            for k,v in r['nav'].items():setattr(s,{'up':'upper_id','down':'lower_id','left':'left_id','right':'right_id'}[k],ids[v])
        reached={ids[p['default']]}; todo=list(reached)
        while todo:
            s=specs[todo.pop()-1]
            for n in (s.upper_id,s.lower_id,s.left_id,s.right_id):
                if n not in reached:reached.add(n);todo.append(n)
        if len(reached)!=len(specs):raise ValueError('Unreachable popup button')
        result.append((i,specs))
    def reachable(start):
        done={start};todo=[start]
        while todo:
            for v in graph[todo.pop()]-done:done.add(v);todo.append(v)
        return done
    if reachable(pages[0]['id'])!=set(graph) or any(not reachable(p)&closes for p in graph):raise ValueError('Popup page unreachable or lacks path to Close')
    return result


def map_popup_actions(pages,project,film):
    for p in pages:
        for r in p['buttons']:
            a=r['action'].split(':')
            if len(a)!=2:continue
            kind,ref=a
            if kind=='title':choices=project.films
            elif kind=='chapter':choices=film.chapters
            elif kind=='audio':choices=film.audio_tracks
            elif kind=='subtitle' and ref!='off':choices=film.subtitle_tracks
            else:continue
            index=next((i for i,t in enumerate(choices,1) if t.id==ref),None)
            if index is None:raise ValueError('Unknown popup target '+r['action'])
            r['action']=f'{kind}:{index}'


def init_template(path,template='concert',popup=False):
    if template not in ('concert','cinema','minimal'):raise ValueError('Unknown template')
    path=Path(path);shutil.copytree(ROOT/'script_menu/templates'/template,path)
    if popup:
        file=path/'disc.yaml';file.write_text('\n'.join(l[2:] if l.startswith('# ') and not l.startswith('# To enable') else l for l in file.read_text().splitlines())+'\n',encoding='utf-8')
    return path


def decoded_preview(disc,playlist_id,page_id,path,bg=None):
    """Use the independent IGS reader to display the actual quantized graphics."""
    from modules.bdsim.graphics import ButtonImages
    comp=disc.compositions[playlist_id];page=comp.page(page_id)
    if page is None:raise ValueError('Missing compiled page')
    if bg:
        with Image.open(bg) as source:canvas=source.convert('RGBA')
    else:canvas=Image.new('RGBA',(1920,1080),(0,0,0,0))
    images=ButtonImages(comp)
    for b in page.buttons():
        states=[images.rgba(getattr(b,state)[0],page.palette_id) for state in STATES]
        if any(x is None for x in states):raise ValueError('Invalid compiled button graphics')
        w,h,raw=states[1 if b.button_id==page.default_selected_button else 0]
        canvas.alpha_composite(Image.frombytes('RGBA',(w,h),raw),(b.x,b.y))
    canvas.save(path)


def build(root,project,output,simulate=False):
    from core.disc_adapter import build_export_plan
    from core.menu_design import reachable_buttons
    from modules.sim_disc import build_simulation_disc
    from modules.bdsim.disc import load_disc
    from modules.bdsim.explore import explore,format_report
    root=Path(root).resolve();output=Path(output).resolve(); data=manifest(root)
    if output.exists() or output.is_relative_to(root):raise ValueError('Choose a new output directory outside template root')
    if not project.films:raise ValueError('Import films before building menu')
    trial=copy.deepcopy(project); songs=context(trial)
    order=data.get('order',[f.id for f in trial.films]); by_id={s['id']:s for s in songs}
    if set(order)!=set(by_id):raise ValueError('Order must include every title exactly once')
    songs=[dict(by_id[k],number=i+1) for i,k in enumerate(order)]; expanded=expand(data['pages'],songs)
    if data['main'] not in {d['id'] for d,_ in expanded}:raise ValueError('Unknown main menu')
    # Preserve the main menu stable ID if available. New menu IDs are explicit.
    main_id=trial.main_menu.id if trial.main_menu else 'script_main'
    menu_ids={d['id']:main_id if d['id']==data['main'] else 'script_'+d['id'] for d,_ in expanded}
    if len(set(menu_ids.values()))!=len(menu_ids) or set(menu_ids.values())&set(by_id):raise ValueError('Menu ID collision')
    mode=data.get('end_mode','keep')
    if mode=='keep' and any(f.end_target and not trial.film(f.end_target) and f.end_target not in menu_ids.values() for f in trial.films):raise ValueError('Existing film end target would be lost; choose explicit end_mode')
    if mode!='keep':
        for i,fid in enumerate(order):trial.film(fid).end_target=main_id if mode=='single' else order[i+1] if i+1<len(order) else order[0] if mode=='repeat' else main_id
    if trial.start_target != main_id and project.main_menu is not None and project.film(trial.start_target):
        raise ValueError('Existing first-play trailer chain: use a separate project or change start explicitly before script build')
    trial.start_target=main_id;trial.menus=[];trial.settings.script_popups={};trial.settings.popup_pilot='off'
    output.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.opendisc-s-',dir=output.parent))
    neutral={'format':'opendisc-script-model','version':1,'canvas':[1920,1080],'main':data['main'],'order':order,'end_mode':mode,'pages':[],'popups':{}}
    report={'engine':'hdmv','status':'compiled, hardware unverified','pages':[],'popup_titles':[],'warnings':['PNG states are palette-quantized by HDMV; browser preview is pre-quantization.','Main menu backgrounds are static; no runtime CSS animation.','Script source is authoritative; rebuild after media/order/design changes.']}
    try:
        with Renderer(root) as render:
            for d,vars in expanded:
                dest=staging/'menus'/d['id'];dest.mkdir(parents=True)
                p=render.render(d,dict(vars,titles=songs,end_mode=mode),dest)
                resolve_actions([p],data.get('actions',{}))
                m=MenuNode(menu_ids[d['id']],name=d.get('name',d['id']),background=Background(image=str(dest/'background.png')),buttons=[main_button(trial,r,menu_ids,d['id']) for r in p['buttons']],default_button_id=f's_{len(d["id"])}_{d["id"]}_{p["default"]}')
                neutral['pages'].append(dict(copy.deepcopy(p),background=f'menus/{d["id"]}/background.png',type='menu'));trial.menus.append(m);report['pages'].append({'id':d['id'],'buttons':len(m.buttons),'preview':f'menus/{d["id"]}/preview.png'})
            if data.get('popup'):
                trial.settings.popup_pilot='script'
                for f in trial.films:
                    if f.is_3d or f.fps not in (23.976,24,29.97):raise ValueError('Popup pilot requires 2D AVC at 1080p23.976/24 or 1080i29.97')
                    if not ID.fullmatch(f.id):raise ValueError('Invalid film ID')
                    pages=[]
                    for d,vars in expand(data['popup'],songs,by_id[f.id]):
                        dest=staging/'popups'/f.id/d['id'];dest.mkdir(parents=True)
                        pages.append(render.render(d,dict(vars,titles=songs,current=by_id[f.id],end_mode=mode),dest,True))
                    if not pages or len(pages)>24:raise ValueError('Expected 1–24 compiled popup pages per title')
                    resolve_actions(pages,data.get('actions',{}))
                    # Store stable target IDs; map and validate again at export using current film ordering.
                    neutral['popups'][f.id]=copy.deepcopy(pages);trial.settings.script_popups[f.id]=pages;report['popup_titles'].append(f.id)
        for m in trial.menus:
            if len(reachable_buttons(trial,m))!=len(m.buttons):raise ValueError('Unreachable remote button: '+m.name)
        plan=build_export_plan(trial)
        if plan.unreachable_menus:raise ValueError('Unreachable menu pages: '+str(plan.unreachable_menus))
        if simulate or trial.settings.script_popups:
            with tempfile.TemporaryDirectory() as temp:
                discpath=Path(temp)/'disc';build_simulation_disc(trial,str(discpath));disc=load_disc(str(discpath));r=explore(disc)
                (staging/'simulation.txt').write_text(format_report(disc,[r]),encoding='utf-8')
                report['simulation']={'ok':r.ok,'states':r.states,'titles_reached':sorted(r.titles_reached),'pages_reached':sorted(r.pages_reached),'truncated':r.truncated,'max_states':r.max_states,'read_problems':list(map(str,disc.read_problems))}
                if disc.read_problems or not r.ok:raise ValueError('HDMV simulation failed: '+format_report(disc,[r])[:2500])
                if r.truncated:raise ValueError(f'HDMV verification incomplete: reached the {r.max_states:,}-state limit; not all paths were checked. This result is not accepted as a successful test. '+format_report(disc,[r])[:2500])
                from modules.bdmv.movie_object_generator import menu_group_playlist
                for p in report['pages']:
                    mid=menu_ids[p['id']]; dest=staging/'menus'/p['id']
                    decoded_preview(disc,menu_group_playlist(len(trial.films),plan.group_of[mid]),plan.page_ids[mid],dest/'hdmv-preview.png',dest/'background.png')
                for i,f in enumerate(trial.films,1):
                    for j,p in enumerate(trial.settings.script_popups.get(f.id,[])):
                        dest=staging/'popups'/f.id/p['id'];decoded_preview(disc,i,j,dest/'hdmv-preview.png')
        trial.view.node_positions={k:v for k,v in trial.view.node_positions.items() if k=='start' or trial.node(k)}
        for i,m in enumerate(trial.menus):trial.view.node_positions.setdefault(m.id,[320,220*i])
        # All relative project assets are stored relative to staging, which is renamed as a whole.
        trial.save_to_file(str(staging/'compiled.bdproj'))
        for page in neutral['pages']+[p for pages in neutral['popups'].values() for p in pages]:
            for row in page['buttons']:
                row['images']={k:str(Path(v).relative_to(staging)) for k,v in row['images'].items()}
        (staging/'menu-model.json').write_text(json.dumps(neutral,ensure_ascii=False,indent=2),encoding='utf-8')
        (staging/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        from hashlib import sha256
        sums={str(p.relative_to(staging)):sha256(p.read_bytes()).hexdigest() for p in sorted(staging.rglob('*')) if p.is_file()}
        (staging/'asset-checksums.json').write_text(json.dumps(sums,indent=2),encoding='utf-8')
        if output.exists():raise ValueError('Output already exists')
        staging.rename(output)
        return report
    except BaseException:
        shutil.rmtree(staging,ignore_errors=True);raise
