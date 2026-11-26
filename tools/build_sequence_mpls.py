"""Research utility. Writes a standalone MPLS, never edits a BDMV/index."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules.multi_playitem import build_sequence

def main():
    p=argparse.ArgumentParser(description='Research only: build a non-seamless multi-PlayItem MPLS with matching stream tables; not an authored disc.')
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('playlists',nargs='+',type=Path)
    args=p.parse_args()
    if args.output.suffix.lower()!='.mpls': p.error('Output must be .mpls')
    if args.output.resolve().parent.name.upper()=='PLAYLIST': p.error('Output must be outside a BDMV PLAYLIST folder')
    if len({x.resolve().parent for x in args.playlists})!=1: p.error('Use playlists referring to clips in the same BDMV folder')
    try:
        if any(x.stat().st_size>4*1024*1024 for x in args.playlists): raise ValueError('Playlist exceeds size limit')
        raw=build_sequence([x.read_bytes() for x in args.playlists])
        with args.output.open('xb') as f: f.write(raw)
    except (OSError,ValueError) as e: p.exit(1,f'{e}\n')
    print('Research MPLS created. Not linked to index/MovieObject; seamless playback is not verified.')
if __name__=='__main__':main()
