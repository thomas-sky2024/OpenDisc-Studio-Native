"""Create a small deterministic synthetic M4 test album, never overwrite files."""
import argparse, math, struct, sys, wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modules.audio_cd import CDProject,Track,save_project,RATE
p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory');a=p.parse_args();root=Path(a.directory).expanduser().resolve();root.mkdir(parents=True,exist_ok=False)
tracks=[]
for i,f in enumerate((440,660),1):
    path=root/f'Track{i:02}.wav';n=RATE*5
    with wave.open(str(path),'wb') as w:
        w.setparams((2,2,RATE,n,'NONE','not compressed'))
        data=bytearray()
        for j in range(n):
            envelope=min(1,j/2205,(n-1-j)/2205);v=round(3000*envelope*math.sin(2*math.pi*f*j/RATE));data.extend(struct.pack('<hh',v,v))
        w.writeframes(data)
    tracks.append(Track(str(path),f'Test tone {i}',silence_sectors=0))
save_project(CDProject(title='M4 test album',performer='Synthetic test tones',tracks=tracks),root/'Demo.cdproj');print(root/'Demo.cdproj')
