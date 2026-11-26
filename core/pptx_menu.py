"""Strict PPTX button-layout interchange. No Office execution or remote resources.
Only explicitly named BTN boxes are imported; all other artwork needs separate PNG export.
"""
import re, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from copy import deepcopy
from core.disc_model import MenuNode, MenuButton, new_id
from core.menu_layout import place_new
from core.visual_menu import auto_navigation
from core.studio_pro import apply_preset

P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL='http://schemas.openxmlformats.org/package/2006/relationships'
NS={'p':P,'a':A,'r':R}

def _xml(z,name):
    info=z.getinfo(name)
    if info.file_size>2_000_000: raise ValueError('Oversized XML')
    data=z.read(info)
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper(): raise ValueError('DTD not allowed')
    return ET.fromstring(data)

def read_layout(path):
    if Path(path).stat().st_size>100_000_000: raise ValueError('PPTX too large')
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())>10000 or len(z.namelist())!=len(set(z.namelist())): raise ValueError('Invalid ZIP members')
        doc=_xml(z,'ppt/presentation.xml'); sz=doc.find('p:sldSz',NS)
        if sz is None: raise ValueError('Missing slide size')
        w,h=int(sz.get('cx')),int(sz.get('cy'))
        if min(w,h)<=0 or abs(w/h-16/9)>0.01: raise ValueError('Use 16:9 slides')
        rels=_xml(z,'ppt/_rels/presentation.xml.rels')
        links={r.get('Id'):r.get('Target') for r in rels if r.get('Type','').endswith('/slide') and r.get('TargetMode')!='External'}
        ids=doc.findall('p:sldIdLst/p:sldId',NS)
        if not 1<=len(ids)<=120: raise ValueError('Expected 1–120 slides')
        result=[]
        for i,ref in enumerate(ids,1):
            target=links.get(ref.get('{'+R+'}id'),'')
            if target.startswith('/ppt/'): target=target[5:]
            if not re.fullmatch(r'slides/slide\d+\.xml',target): raise ValueError('Unsupported slide relationship')
            slide=_xml(z,'ppt/'+target); rows=[]; skipped=0
            tree=slide.find('p:cSld/p:spTree',NS)
            if tree is None: raise ValueError('Missing shape tree')
            for sp in tree:
                kind=sp.tag.split('}')[-1]
                if kind in ('nvGrpSpPr','grpSpPr'): continue
                if kind!='sp':
                    # Never silently drop interactive boxes inside groups or unsupported shapes.
                    if any(x.get('name','').startswith('BTN:') for x in sp.iter('{'+P+'}cNvPr')): raise ValueError('Ungroup BTN shapes first')
                    skipped+=1; continue
                nv=sp.find('p:nvSpPr/p:cNvPr',NS); name=nv.get('name','') if nv is not None else ''
                if not name.startswith('BTN:'): skipped+=1; continue
                action=name[4:]; match=re.fullmatch(r'(title|slide):([1-9][0-9]*)|back',action)
                if not match: raise ValueError('Use BTN:title:1, BTN:slide:2 or BTN:back')
                xf=sp.find('p:spPr/a:xfrm',NS)
                if xf is None or any(xf.get(a,'0') not in ('0','false') for a in ('rot','flipH','flipV')): raise ValueError('BTN needs unrotated explicit geometry')
                off,ext=xf.find('a:off',NS),xf.find('a:ext',NS)
                if off is None or ext is None: raise ValueError('BTN missing bounds')
                x,y,bw,bh=(round(int(v)*scale) for v,scale in [(off.get('x'),1920/w),(off.get('y'),1080/h),(ext.get('cx'),1920/w),(ext.get('cy'),1080/h)])
                if min(x,y)<0 or bw<40 or bh<20 or x+bw>1920 or y+bh>1080: raise ValueError('BTN outside canvas or too small')
                label=' '.join(t.text or '' for t in sp.findall('.//a:t',NS)).strip()
                if not label or len(label)>120: raise ValueError('BTN must have 1–120 text characters')
                rows.append((action,label,[x,y],[bw,bh]))
            if not 1<=len(rows)<=24: raise ValueError(f'Slide {i}: expected 1–24 marked buttons')
            result.append({'buttons':rows,'skipped':skipped})
        return result


def import_layout(project,parent_id,path,preset='Cinema Gold'):
    from core.disc_adapter import build_export_plan
    rows=read_layout(path); trial=deepcopy(project); parent=trial.menu(parent_id)
    if not parent: raise ValueError('Select a parent menu')
    pages=[MenuNode(new_id('menu'),name=f'PPTX Page {i+1}') for i in range(len(rows))]
    for page,row in zip(pages,rows):
        for action,label,pos,size in row['buttons']:
            if action=='back': target=parent.id
            else:
                kind,n=action.split(':'); n=int(n); choices=trial.films if kind=='title' else pages
                if not 1<=n<=len(choices): raise ValueError('BTN target out of range')
                target=choices[n-1].id
            page.buttons.append(MenuButton(new_id('btn'),label=label,target=target,position=pos,size=size))
        trial.menus.append(page); apply_preset(trial,page.id,preset,None); auto_navigation(trial,page.id,True)
        trial.view.node_positions[page.id]=[740,220*len(trial.menus)]
    link=MenuButton(new_id('btn'),label='Imported menu',target=pages[0].id); place_new(parent,link);parent.buttons.append(link)
    plan=build_export_plan(trial)
    if any(p.id in plan.unreachable_menus for p in pages): raise ValueError('Some imported slides cannot be reached; add BTN:slide:N links')
    project.menus=trial.menus;project.view=trial.view
    return [p.id for p in pages],sum(r['skipped'] for r in rows)
