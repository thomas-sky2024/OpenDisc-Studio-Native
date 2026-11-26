"""M5 and selected previous release tests; never access optical hardware."""
import os,sys,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
env=dict(os.environ,PYTHONPATH=str(root),OPENBDAUTH_FAKE_BURNER='1',QT_QPA_PLATFORM='offscreen')
commands=[['tests/test_milestone5_runtime.py','-v']]
if '--gui' in sys.argv: commands.append(['tests/test_milestone5_gui.py','-v'])
commands.append(['tools/test_m4_release.py']+(['--gui'] if '--gui' in sys.argv else []))
for args in commands:
    if subprocess.call([sys.executable,*args],cwd=root,env=env):sys.exit(1)
