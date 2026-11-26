import hashlib, shutil, subprocess, tempfile, unittest
from pathlib import Path
from tools.native_bridge import new_project, edit_project
from core.disc_model import load_disc_project
from modules.external_tools import find_tool, FFMPEG, FFPROBE

class NativeImportTests(unittest.TestCase):
    def setUp(self): self.temp=tempfile.TemporaryDirectory();self.d=Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()
    def sample(self, audio='ac3'):
        ffmpeg=find_tool(FFMPEG)
        if not ffmpeg or not find_tool(FFPROBE): self.skipTest('FFmpeg/FFprobe required')
        p=self.d/f'{audio} test.mp4'
        cmd=[ffmpeg,'-v','error','-f','lavfi','-i','color=s=1920x1080:r=24','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','1','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-level:v','4.1','-c:a',audio,str(p)]
        subprocess.run(cmd,check=True,capture_output=True,timeout=30);return p
    def test_empty(self):
        p=self.d/'empty.bdproj';new_project('new-disc',p,'Empty',[]);self.assertEqual(load_disc_project(p).films,[])
    def test_real_avc_ac3_import(self):
        f=self.sample();before=hashlib.sha256(f.read_bytes()).digest();p=self.d/'Disc.bdproj'
        new_project('new-disc',p,'Disc',[f],True);project=load_disc_project(p);v=project.films[0];self.assertEqual(len(v.audio_tracks),1);self.assertEqual(Path(v.video_base).suffix,'.264');self.assertEqual(v.fps,24);self.assertEqual(hashlib.sha256(f.read_bytes()).digest(),before)
        # Independently reproduce the elementary payloads from the original container.
        for stream,actual,extra in [('0:v:0',v.video_base,['-bsf:v','h264_mp4toannexb','-f','h264']),('0:a:0',v.audio_tracks[0].path,['-f','ac3'])]:
            expected=subprocess.check_output([find_tool(FFMPEG),'-v','error','-i',str(f),'-map',stream,'-c','copy',*extra,'-']);self.assertEqual(Path(actual).read_bytes(),expected)
    def test_aac_rejected_without_artifacts(self):
        f=self.sample('aac');p=self.d/'Disc.bdproj'
        with self.assertRaisesRegex(ValueError,'aac'): new_project('new-disc',p,'Disc',[f],True)
        self.assertFalse(p.exists());self.assertFalse(list(self.d.glob('Disc-Media-*')))
    def test_container_requires_consent(self):
        f=self.sample();p=self.d/'Disc.bdproj'
        with self.assertRaisesRegex(ValueError,'explicit'): new_project('new-disc',p,'Disc',[f])
        self.assertFalse(p.exists())
    def test_edit_copy(self):
        f=self.sample();p=self.d/'Disc.bdproj';new_project('new-disc',p,'Disc',[f],True);old=p.read_bytes();fid=load_disc_project(p).films[0].id
        q=self.d/'edit.bdproj';edit_project(str(p),q,'rename',fid,'New name');self.assertEqual(load_disc_project(q).films[0].name,'New name');self.assertEqual(p.read_bytes(),old)
        r=self.d/'chapter.bdproj';edit_project(str(q),r,'chapter',fid,'00:00:00.500');self.assertEqual(load_disc_project(r).films[0].chapters[0].time,'00:00:00.500')
        with self.assertRaises(ValueError):edit_project(str(p),q,'rename',fid,'Overwrite')
    def test_rollback_batch(self):
        f=self.sample();bad=self.d/'bad.264';bad.write_bytes(b'bad');p=self.d/'Disc.bdproj'
        with self.assertRaises(ValueError):new_project('new-disc',p,'Disc',[f,bad],True)
        self.assertFalse(p.exists());self.assertFalse(list(self.d.glob('Disc-Media-*')))
if __name__=='__main__':unittest.main()
