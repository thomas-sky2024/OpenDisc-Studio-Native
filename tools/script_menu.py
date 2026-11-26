#!/usr/bin/env python3
"""Offline script menu CLI. Does not burn or encode film media."""
import argparse,json,sys,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.script_menu import ROOT,build,context,manifest,init_template
from core.disc_model import load_disc_project

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('init');a.add_argument('directory');a.add_argument('--template',default='concert',choices=['concert','cinema','minimal']);a.add_argument('--popup',action='store_true')
    a=sub.add_parser('inspect');a.add_argument('project')
    a=sub.add_parser('validate');a.add_argument('directory')
    a=sub.add_parser('build');a.add_argument('directory');a.add_argument('project');a.add_argument('output');a.add_argument('--simulate',action='store_true')
    a=sub.add_parser('test');a.add_argument('project')
    a=sub.add_parser('verify');a.add_argument('directory')
    args=p.parse_args()
    try:
        if args.cmd=='init':init_template(args.directory,args.template,args.popup);print(args.directory)
        elif args.cmd=='inspect':print(json.dumps(context(load_disc_project(args.project)),ensure_ascii=False,indent=2))
        elif args.cmd=='validate':manifest(Path(args.directory));print('Manifest schema OK (not a full build)')
        elif args.cmd=='verify':
            from hashlib import sha256
            from core.script_menu import local
            root=Path(args.directory).resolve();sums=json.loads((root/'asset-checksums.json').read_text())
            for name,digest in sums.items():
                if sha256(local(root,name).read_bytes()).hexdigest()!=digest:raise ValueError('Changed build asset '+name)
            print(f'PASS: {len(sums)} assets')
        elif args.cmd=='test':
            import subprocess
            return subprocess.call([sys.executable,str(ROOT/'tools/visual_menu_check.py'),args.project,'--simulate'])
        else:print(json.dumps(build(args.directory,load_disc_project(args.project),args.output,args.simulate),ensure_ascii=False,indent=2))
        return 0
    except Exception as e:print(str(e),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
