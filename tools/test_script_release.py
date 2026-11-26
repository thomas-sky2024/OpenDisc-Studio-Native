"""Selected S + V/M1-M5 regression tests, no optical hardware."""
import os,sys,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1];env=dict(os.environ,PYTHONPATH=str(root),OPENBDAUTH_FAKE_BURNER='1',QT_QPA_PLATFORM='offscreen')
for args in [['tests/test_script_menu.py','-v'],['tools/test_visual_release.py']+(['--gui'] if '--gui' in sys.argv else [])]:
    if subprocess.call([sys.executable,*args],cwd=root,env=env):sys.exit(1)
