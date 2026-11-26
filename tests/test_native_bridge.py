import json, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from core.disc_model import DiscProject, FilmNode
ROOT=Path(__file__).resolve().parents[1]
class BridgeTest(unittest.TestCase):
    def setUp(self): self.temp=tempfile.TemporaryDirectory();self.dir=Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()
    def run_bridge(self,*args): return subprocess.run([sys.executable,str(ROOT/'tools/native_bridge.py'),*map(str,args)],capture_output=True,text=True)
    def wav(self):
        p=self.dir/'track ; 01.wav'
        with wave.open(str(p),'wb') as w: w.setparams((2,2,44100,0,'NONE','not compressed'));w.writeframes(bytes(2352*300))
        return p
    def test_inspect(self):
        p=DiscProject(films=[FilmNode('film1',name='Song')]);f=self.dir/'original.bdproj';p.save_to_file(str(f));old=f.read_bytes();r=self.run_bridge('inspect',f);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['films'][0]['id'],'film1');self.assertEqual(f.read_bytes(),old)
    def test_create_cd(self):
        from modules.audio_cd import load_project,plan
        dest=self.dir/'album.cdproj';r=self.run_bridge('new-cd',dest,'--name','Album','--',self.wav());self.assertEqual(r.returncode,0,r.stderr);p=load_project(dest);self.assertEqual(p.title,'Album');self.assertEqual(plan(p)[1],300)
    def test_no_overwrite(self):
        dest=self.dir/'album.cdproj';dest.write_text('original');r=self.run_bridge('new-cd',dest,'--name','Album','--',self.wav());self.assertNotEqual(r.returncode,0);self.assertEqual(dest.read_text(),'original')
    def test_bad_wav(self):
        f=self.dir/'wrong.wav';f.write_text('bad');d=self.dir/'new.cdproj';r=self.run_bridge('new-cd',d,'--name','Album','--',f);self.assertNotEqual(r.returncode,0);self.assertFalse(d.exists())
    def test_bad_video(self):
        f=self.dir/'bad.264';f.write_bytes(b'bad');d=self.dir/'new.bdproj';r=self.run_bridge('new-disc',d,'--name','Disc','--',f);self.assertNotEqual(r.returncode,0);self.assertFalse(d.exists())
if __name__=='__main__':unittest.main()
