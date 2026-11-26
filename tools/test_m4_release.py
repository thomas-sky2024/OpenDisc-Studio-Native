"""Selected release tests. Pass --gui to include Qt checks; no optical hardware."""
import os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
env=dict(os.environ,PYTHONPATH=str(root),OPENBDAUTH_FAKE_BURNER='1',QT_QPA_PLATFORM='offscreen')
commands=[[str(root/'tests/test_milestone4_audio_cd.py'),'-v']]
if '--gui' in sys.argv: commands.append([str(root/'tests/test_milestone4_gui.py'),'-v'])
commands.append([str(root/'tools/test_m3_release.py')]+(['--gui'] if '--gui' in sys.argv else []))
for args in commands:
    if subprocess.call([sys.executable,*args],cwd=root,env=env):sys.exit(1)
