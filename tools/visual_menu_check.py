#!/usr/bin/env python3
"""Read-only design report and optional HDMV binary simulation (no film mux/burn)."""
import argparse,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.disc_model import load_disc_project
from core.visual_menu import engine_report,save_document
from core.disc_adapter import build_export_plan
from modules.sim_disc import build_simulation_disc
from modules.bdsim.disc import load_disc
from modules.bdsim.explore import explore,format_report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('project');parser.add_argument('--json',help='write neutral menu JSON to this path');parser.add_argument('--simulate',action='store_true');args=parser.parse_args(argv)
    try:
        p=load_disc_project(args.project); print(engine_report(p));plan=build_export_plan(p)
        if args.json:
            if Path(args.json).resolve()==Path(args.project).resolve() or Path(args.json).exists():raise ValueError('Choose a new JSON file')
            save_document(p,args.json)
        if args.simulate:
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)/'disc';build_simulation_disc(p,str(root));disc=load_disc(str(root));r=explore(disc,max_states=10000);print(format_report(disc,[r]));print('SIMULATION ONLY: no film media or physical player; BD-J not implemented. Pop-up interaction exploration is included; actual player testing remains required.')
                if not r.ok or r.truncated:return 1
        return int(bool(plan.unreachable_menus))
    except Exception as exc:print(str(exc),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
