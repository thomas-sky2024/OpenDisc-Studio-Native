"""Test M3 and upstream M2 selected regression suite. No physical drive operations."""
import subprocess,sys,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
env=dict(os.environ,PYTHONPATH=str(root),OPENBDAUTH_FAKE_BURNER='1',QT_QPA_PLATFORM='offscreen')
for args in ([str(root/'tests/test_milestone3_mastering.py'),'-v'],[str(root/'tools/test_m2_release.py')]+(['--gui'] if '--gui' in sys.argv else [])):
    if subprocess.call([sys.executable,*args],env=env,cwd=root): sys.exit(1)
