"""M4 command-line Audio CD mastering (no physical drive operations)."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules.audio_cd import load_project, plan, export, verify_master, inspect_wav, cdtime

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('inspect');s.add_argument('wav')
    s=sub.add_parser('validate');s.add_argument('project')
    s=sub.add_parser('export');s.add_argument('project');s.add_argument('output');s.add_argument('--format',choices=['bin','wav','both'],default='both');s.add_argument('--accept-warnings',action='store_true')
    s=sub.add_parser('verify');s.add_argument('master')
    a=p.parse_args()
    try:
        if a.cmd=='inspect':
            info=inspect_wav(a.wav);print(json.dumps({'path':str(info.path),'samples':info.samples,'sample_rate':44100,'bits':16,'channels':2,'sector_aligned':info.samples%588==0},indent=2))
        elif a.cmd=='verify':
            m=verify_master(a.master);print(f'PASS: {m["sectors"]} sectors; PCM SHA-256 {m["pcm_sha256"]}')
        else:
            project=load_project(a.project);rows,total,w=plan(project);print(f'{len(rows)} tracks; {cdtime(total)} MM:SS:FF');print('\n'.join(w))
            if a.cmd=='export':
                if w and not a.accept_warnings:raise ValueError('Review warnings, then use --accept-warnings to proceed')
                print(export(project,a.output,a.format))
        return 0
    except Exception as e:print(f'ERROR: {e}',file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
