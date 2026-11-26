"""CLI for M3 mastering and package integrity checks; never accesses a physical drive."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse
from modules.mastering import master,verify_package,CAPACITIES,inventory,MasterError
import json

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    m=s.add_parser('export');g=m.add_mutually_exclusive_group(required=True);g.add_argument('--project');g.add_argument('--bdmv');g.add_argument('--data');m.add_argument('--out',required=True);m.add_argument('--label',default='DISC');m.add_argument('--format',choices=('iso','folder','package'),default='iso');m.add_argument('--capacity',choices=CAPACITIES,default='BD-50');m.add_argument('--capacity-bytes',type=int);m.add_argument('--data-filesystem',choices=('udf250','iso9660'),default='udf250');m.add_argument('--allow-warnings',action='store_true')
    v=s.add_parser('verify');v.add_argument('master')
    r=s.add_parser('verify-mounted');r.add_argument('master');r.add_argument('mounted_root')
    a=p.parse_args()
    try:
        if a.command=='verify':print(f'PASS: {verify_package(a.master)} payload files');return 0
        if a.command=='verify-mounted':
            expected=json.loads((Path(a.master)/'Reports'/'disc-files.json').read_text(encoding='utf-8'))
            if inventory(a.mounted_root)!=expected:raise MasterError('Mounted image contents differ from manifest')
            print(f'PASS: {len(expected)} files compared');return 0
        project=None
        if a.project:
            from core.disc_model import load_disc_project
            project=load_disc_project(a.project)
        print(master(a.out,a.label,a.format,a.capacity_bytes if a.capacity_bytes is not None else CAPACITIES[a.capacity],project=project,bdmv_source=a.bdmv,data_source=a.data,log=print,allow_warnings=a.allow_warnings,data_filesystem=a.data_filesystem))
        return 0
    except Exception as e:print('ERROR:',e,file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
