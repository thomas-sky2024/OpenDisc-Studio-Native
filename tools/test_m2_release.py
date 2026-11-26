"""Run the selected release regression tests on an installed copy. No physical drive."""
import os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
GROUPS=['test_milestone1_safety','test_milestone1b_recovery','test_milestone1d_media',
        'test_milestone1dp_media','test_milestone1e_burn','test_video_compliance','test_milestone2a_objects',
        'test_menu_layout','test_menu_guides','test_igs_compiler','test_igs_palette','test_project_io',
        'test_menu_author','test_milestone2_studio','test_milestone2fg','test_bdsim','test_bdsim_scratch','test_hdmv_opcodes','test_sim_disc']
GUI=['test_milestone2a_gui','test_milestone2_studio_gui','test_milestone2fg_gui']
if __name__=='__main__':
    env=dict(os.environ,PYTHONPATH=str(ROOT),OPENBDAUTH_FAKE_BURNER='1',QT_QPA_PLATFORM='offscreen')
    failed=[]
    for name in GROUPS+(GUI if '--gui' in sys.argv else []):
        print('=== '+name+' ===',flush=True)
        if subprocess.call([sys.executable,str(ROOT/'tests'/f'{name}.py'),'-v'],cwd=ROOT,env=env): failed.append(name)
    if failed: print('FAILED: '+', '.join(failed)); sys.exit(1)
    print('Selected release test groups completed successfully.')
