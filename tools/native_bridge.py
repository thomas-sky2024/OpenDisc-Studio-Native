#!/usr/bin/env python3
"""Native GUI bridge: narrow, offline operations, never writes physical discs."""
import argparse, json, sys, shutil, re, uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.disc_model import DiscProject, FilmNode, Chapter, Track as DiscTrack, new_id, load_disc_project
from modules.audio_cd import CDProject, Track, inspect_wav, save_project

def summary(p):
    return dict(name=p.settings.project_name,profile=p.authoring_profile,films=[dict(id=f.id,name=f.name,video=f.video_base,audio=len(f.audio_tracks),subtitles=len(f.subtitle_tracks),chapters=len(f.chapters)) for f in p.films],menus=[dict(id=m.id,name=m.name,buttons=len(m.buttons)) for m in p.menus])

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
    from core.native_import import checked
    p=load_disc_project(src); d=Path(dest).absolute()
    if d.suffix!='.bdproj': raise ValueError('Expected .bdproj')
    if d.exists() or d.is_symlink(): raise ValueError('Choose a new project file')
    if operation=='add-title':
        from core.native_import import make_film
        f=make_film(Path(value).resolve(strict=True),d.parent,copy_containers=False)
        if not p.films: f.is_main=True;p.start_target=f.id
        p.films.append(f)
    else:
        f=p.film(film_id)
        if not f: raise ValueError('Select a valid title')
        if operation=='rename':
            if not value.strip(): raise ValueError('Title cannot be empty')
            f.name=value.strip()
        elif operation in ('audio','subtitle'):
            path=Path(value).resolve(strict=True);checked(path,operation)
            if any(t.path==str(path) for t in (f.audio_tracks if operation=='audio' else f.subtitle_tracks)): raise ValueError('Track already attached')
            if not re.fullmatch('[a-z]{3}',lang): raise ValueError('Use a three-letter ISO language code')
            (f.audio_tracks if operation=='audio' else f.subtitle_tracks).append(DiscTrack(new_id('track'),str(path),lang))
        elif operation=='chapter':
            if not re.fullmatch(r'\d{2}:[0-5]\d:[0-5]\d\.\d{3}',value): raise ValueError('Chapter time must be HH:MM:SS.mmm')
            if any(c.time==value for c in f.chapters): raise ValueError('Duplicate chapter time')
            f.chapters.append(Chapter(new_id('chapter'),value));f.chapters.sort(key=lambda c:c.time)
        else: raise ValueError('Unknown edit operation')
    save_new(p,d);return str(d)

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('inspect');i.add_argument('project')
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
        elif a.cmd=='edit': print(edit_project(a.source,a.destination,a.operation,a.film,a.value,a.lang))
        else: print(new_project('new-disc' if a.cmd=='import-disc' else a.cmd,a.project,a.name,a.files,a.cmd=='import-disc'))
        return 0
    except Exception as e: print(str(e),file=sys.stderr);return 1
if __name__=='__main__': sys.exit(main())
