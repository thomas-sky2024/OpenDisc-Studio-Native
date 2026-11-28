#!/usr/bin/env python3
"""Native GUI bridge: narrow, offline operations, never writes physical discs."""
import argparse, json, sys, shutil, re, uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.disc_model import DiscProject, FilmNode, Chapter, Track as DiscTrack, new_id, load_disc_project
from modules.audio_cd import CDProject, Track, inspect_wav, save_project

def summary(p):
    from dataclasses import asdict
    return dict(name=p.settings.project_name,profile=p.authoring_profile,start=p.start_target,
                films=[dict(id=f.id,name=f.name,video=f.video_base,end=f.end_target,
                            frameRate=(f.video_details or {}).get('fps_raw'),
                            audio=len(f.audio_tracks),subtitles=len(f.subtitle_tracks),chapters=len(f.chapters),
                            audioItems=[asdict(t) for t in f.audio_tracks],subtitleItems=[asdict(t) for t in f.subtitle_tracks],
                            chapterItems=[asdict(c) for c in f.chapters]) for f in p.films],
                menus=[dict(id=m.id,name=m.name,buttons=len(m.buttons)) for m in p.menus])

def save_new(p,dest):
    with dest.open('x'): pass
    try: p.save_to_file(str(dest))
    except BaseException: dest.unlink(missing_ok=True); raise

def new_project(kind,path,name,files,copy_containers=False):
    dest=Path(path).expanduser().absolute()
    if dest.exists() or dest.is_symlink(): raise ValueError('Choose a new project file; existing project will not be overwritten')
    if dest.suffix != ('.cdproj' if kind=='new-cd' else '.bdproj'): raise ValueError('Incorrect project extension')
    sources=[Path(f).expanduser().resolve(strict=True) for f in files]
    if any(not f.is_file() for f in sources) or len(set(sources))!=len(sources): raise ValueError('Choose distinct regular media files')
    if kind=='new-disc':
        from core.native_import import make_film
        p=DiscProject(); p.settings.project_name=name; p.settings.app_lang='en'
        assets=dest.parent/(dest.stem+'-Media-'+uuid.uuid4().hex[:10]); assets.mkdir()
        try:
            for i,f in enumerate(sources):
                film=make_film(f,assets,copy_containers=copy_containers);film.is_main=i==0;p.films.append(film)
            if p.films: p.start_target=p.films[0].id
            save_new(p,dest)
        except BaseException:
            shutil.rmtree(assets);raise
        if not any(assets.iterdir()): assets.rmdir()
    else:
        if not sources or len(sources)>99: raise ValueError('Choose 1 to 99 tracks')
        for f in sources: inspect_wav(f)
        p=CDProject(title=name,tracks=[Track(str(f),title=f.stem) for f in sources])
        with dest.open('x'): pass
        try: save_project(p,str(dest))
        except BaseException: dest.unlink(missing_ok=True); raise
    return str(dest)

def edit_project(src,dest,operation,film_id,value,lang='und'):
    from core.native_edit import apply_operation
    p=load_disc_project(src); d=Path(dest).absolute()
    if d.suffix!='.bdproj': raise ValueError('Expected .bdproj')
    if d.exists() or d.is_symlink(): raise ValueError('Choose a new project file')
    apply_operation(p,operation,film_id,value,lang)
    save_new(p,d);return str(d)

def visual_request(raw):
    if raw.startswith('@'):
        request=Path(raw[1:])
        if request.stat().st_size>512000: raise ValueError('Visual design is too large')
        raw=request.read_text(encoding='utf-8')
    return json.loads(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('inspect');i.add_argument('project')
    v=sub.add_parser('visual-seed');v.add_argument('project');v.add_argument('preset');v.add_argument('--theme',default='macos-dark')
    v=sub.add_parser('visual-restyle');v.add_argument('project');v.add_argument('theme');v.add_argument('design')
    v=sub.add_parser('visual-load');v.add_argument('project');v.add_argument('source')
    v=sub.add_parser('visual-targets');v.add_argument('project')
    v=sub.add_parser('visual-save');v.add_argument('project');v.add_argument('destination');v.add_argument('design')
    u=sub.add_parser('preview-subtitle');u.add_argument('project');u.add_argument('film');u.add_argument('settings')
    m=sub.add_parser('preview-markers');m.add_argument('project');m.add_argument('film');m.add_argument('settings')
    for kind in ('new-disc','new-cd','import-disc'):
        a=sub.add_parser(kind);a.add_argument('project');a.add_argument('--name',required=True);a.add_argument('files',nargs='*')
    a=sub.add_parser('edit');a.add_argument('source');a.add_argument('destination');a.add_argument('operation');a.add_argument('film');a.add_argument('value');a.add_argument('--lang',default='und')
    argv=sys.argv[1:]
    try:
        if argv and argv[0] in ('new-disc','new-cd','import-disc') and '--' in argv:
            j=argv.index('--')
            if j!=4 or argv[2]!='--name': raise ValueError('Invalid create arguments')
            print(new_project('new-disc' if argv[0]=='import-disc' else argv[0],argv[1],argv[3],argv[j+1:],argv[0]=='import-disc'));return 0
        a=p.parse_args(argv)
        if a.cmd=='inspect': print(json.dumps(summary(load_disc_project(a.project)),ensure_ascii=False))
        elif a.cmd=='visual-targets':
            from core.visual_designer import targets
            print(json.dumps(targets(load_disc_project(a.project)),ensure_ascii=False))
        elif a.cmd in ('visual-seed','visual-load','visual-save','visual-restyle'):
            from core.visual_designer import seed, targets, save_design, load_design, restyle
            project=load_disc_project(a.project)
            if a.cmd=='visual-save': print(save_design(visual_request(a.design),project,a.destination))
            else:
                if a.cmd=='visual-seed': document=seed(project,a.preset,a.theme)
                elif a.cmd=='visual-restyle': document=restyle(visual_request(a.design),project,a.theme)
                else: document=load_design(project,a.source)
                print(json.dumps(dict(document=document,targets=targets(project)),ensure_ascii=False))
        elif a.cmd=='preview-subtitle':
            from modules.subtitles.pgs_preview import preview_subtitle
            print(json.dumps(preview_subtitle(load_disc_project(a.project), a.film, json.loads(a.settings)), ensure_ascii=False))
        elif a.cmd=='preview-markers':
            from core.native_edit import marker_preview
            print(json.dumps(marker_preview(load_disc_project(a.project), a.film, json.loads(a.settings)), ensure_ascii=False))
        elif a.cmd=='edit': print(edit_project(a.source,a.destination,a.operation,a.film,a.value,a.lang))
        else: print(new_project('new-disc' if a.cmd=='import-disc' else a.cmd,a.project,a.name,a.files,a.cmd=='import-disc'))
        return 0
    except Exception as e: print(str(e),file=sys.stderr);return 1
if __name__=='__main__': sys.exit(main())
