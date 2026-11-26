import unittest, tempfile, wave, struct, hashlib, json, subprocess, sys, shutil
from pathlib import Path
from unittest.mock import patch
from modules.audio_cd import *

class AudioCDTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name).resolve();self.dest=self.root/'out'
        self.a=self.wav('a.wav',300*588,(-1234,2345)); self.b=self.wav('b.wav',450*588,(32767,-32768))
    def wav(self,name,n,values=(1,2),rate=44100,width=2,channels=2):
        p=self.root/name
        with wave.open(str(p),'wb') as f:
            f.setparams((channels,width,rate,n,'NONE','not compressed'))
            f.writeframes((struct.pack('<hh',*values) if width==2 and channels==2 else bytes(width*channels))*n)
        return p
    def p(self,*tracks,**kw):return CDProject(tracks=list(tracks) or [Track(str(self.a),'A'),Track(str(self.b),'B')],**kw)
    def test_pcm_metadata(self): self.assertEqual(inspect_wav(self.a).samples,176400)
    def test_wrong_rate(self):
        with self.assertRaisesRegex(AudioCDError,'48000 Hz.*Prepare externally'):inspect_wav(self.wav('bad.wav',588,rate=48000))
    def test_wrong_depth(self):
        with self.assertRaisesRegex(AudioCDError,'24-bit'):inspect_wav(self.wav('bad.wav',588,width=3))
    def test_mono(self):
        with self.assertRaisesRegex(AudioCDError,'1 channels'):inspect_wav(self.wav('bad.wav',588,channels=1))
    def test_truncated(self):
        self.a.write_bytes(self.a.read_bytes()[:-1]);self.assertRaises(AudioCDError,inspect_wav,self.a)
    def test_extensible_pcm(self):
        fmt=struct.pack('<HHIIHHHHI',0xfffe,2,44100,176400,4,16,22,16,3)+bytes.fromhex('0100000000001000800000aa00389b71');data=struct.pack('<hh',1,-2)*588
        body=b'WAVE'+b'fmt '+struct.pack('<I',len(fmt))+fmt+b'data'+struct.pack('<I',len(data))+data;p=self.root/'ext.wav';p.write_bytes(b'RIFF'+struct.pack('<I',len(body))+body)
        self.assertEqual(inspect_wav(p).samples,588)
    def test_gapless(self):
        rows,n,_=plan(self.p());self.assertEqual(n,750);self.assertEqual([r['index01'] for r in rows],[0,300]);self.assertIsNone(rows[1]['index00'])
    def test_silent_pregap(self):
        rows,n,_=plan(self.p(Track(str(self.a)),Track(str(self.b),silence_sectors=150)));self.assertEqual((rows[1]['index00'],rows[1]['index01'],n),(300,450,900))
    def test_recorded_index00(self):
        rows,n,_=plan(self.p(Track(str(self.a)),Track(str(self.b),index00_sectors=100)));self.assertEqual((rows[1]['index00'],rows[1]['index01'],n),(300,400,750))
    def test_first_pregap_blocked(self):self.assertRaises(AudioCDError,plan,self.p(Track(str(self.a),silence_sectors=150)))
    def test_double_pregap_blocked(self):self.assertRaises(AudioCDError,plan,self.p(Track(str(self.a)),Track(str(self.b),silence_sectors=1,index00_sectors=1)))
    def test_unaligned_needs_permission(self):
        with self.assertRaisesRegex(AudioCDError,'not CD-sector aligned'):plan(self.p(Track(str(self.b),end=450*588-1)))
    def test_padding_explicit(self):
        p=self.p(Track(str(self.b),end=450*588-1,pad=True));out=export(p,self.dest,'bin'); m=verify_master(out);self.assertEqual(m['tracks'][0]['pad_samples'],1);self.assertEqual((out/'Album.bin').read_bytes()[-4:],b'\0'*4)
    def test_source_trim(self):
        rows,n,_=plan(self.p(Track(str(self.b),start=150*588)));self.assertEqual(n,300);self.assertEqual(rows[0]['source_start'],88200)
    def test_minimum_duration(self):self.assertRaises(AudioCDError,plan,self.p(Track(str(self.a),end=299*588)))
    def test_limit(self):self.assertRaises(AudioCDError,plan,self.p(*([Track(str(self.a))]*100)))
    def test_capacity(self):self.assertRaises(AudioCDError,plan,self.p(Track(str(self.a)),Track(str(self.b),silence_sectors=360000)))
    def test_metadata(self):
        p=self.p(Track(str(self.a),'Title','Artist','USABC2600001'),title='Album',performer='Band',catalog='1234567890123');out=export(p,self.dest,'bin');c=(out/'Album-bin.cue').read_text();self.assertIn('CATALOG 1234567890123',c);self.assertIn('ISRC USABC2600001',c);self.assertIn('TITLE "Title"',c)
    def test_metadata_injection(self):self.assertRaises(AudioCDError,plan,self.p(Track(str(self.a),'x\nTRACK 02 AUDIO')))
    def test_invalid_isrc(self):self.assertRaises(AudioCDError,plan,self.p(Track(str(self.a),isrc='INVALID')))
    def test_unicode_warning(self):self.assertTrue(plan(self.p(title='Tiếng Việt'))[2])
    def test_waveform(self):self.assertEqual(waveform(self.b,bins=3),[[-0+32767,32767,-32768,-32768]]*3)
    def test_project_roundtrip(self):
        path=self.root/'a.cdproj';p=self.p(title='Tiếng Việt');save_project(p,path);self.assertEqual(load_project(path),p)
    def test_both_payload_exact(self):
        original=(self.a.read_bytes(),self.b.read_bytes());p=self.p(Track(str(self.a)),Track(str(self.b),silence_sectors=150));out=export(p,self.dest)
        expected=original[0][44:]+bytes(150*2352)+original[1][44:];self.assertEqual((out/'Album.bin').read_bytes(),expected)
        with wave.open(str(out/'Album.wav'),'rb') as w:self.assertEqual(w.readframes(w.getnframes()),expected)
        m=verify_master(out);self.assertEqual(m['pcm_sha256'],hashlib.sha256(expected).hexdigest());self.assertEqual((self.a.read_bytes(),self.b.read_bytes()),original)
    def test_continuous_album_ranges(self):
        album=self.wav('continuous.wav',750*SAMPLES,(-123,789));p=self.p(Track(str(album),end=300*SAMPLES),Track(str(album),start=300*SAMPLES));out=export(p,self.dest,'bin');self.assertEqual((out/'Album.bin').read_bytes(),album.read_bytes()[44:]);self.assertEqual(verify_master(out)['tracks'][1]['index01'],300)
    def test_full_scale_reporting(self):
        out=export(self.p(),self.dest,'bin');m=verify_master(out);self.assertEqual(m['tracks'][1]['full_scale_samples'],450*SAMPLES*2);self.assertEqual(m['tracks'][1]['sample_min'],-32768);self.assertTrue(any('possible clipping' in w for w in m['warnings']))
    def test_recorded_gap_bytes(self):
        out=export(self.p(Track(str(self.a)),Track(str(self.b),index00_sectors=100)),self.dest,'bin');self.assertEqual((out/'Album.bin').read_bytes(),self.a.read_bytes()[44:]+self.b.read_bytes()[44:]);self.assertIn('INDEX 00 00:04:00',(out/'Album-bin.cue').read_text())
    def test_relative_project_source(self):
        path=self.root/'relative.cdproj';d=project_dict(self.p(Track('a.wav')));path.write_text(json.dumps(d));self.assertEqual(load_project(path).tracks[0].source,str(self.a))
    def test_wav_only(self):
        out=export(self.p(),self.dest,'wav');self.assertEqual(verify_master(out)['obs_input'],'Album-wav.cue');self.assertFalse((out/'Album.bin').exists())
    def test_tamper_detected(self):
        out=export(self.p(),self.dest,'bin');p=out/'Album.bin'
        with p.open('r+b') as f:f.write(b'bad')
        self.assertRaises(AudioCDError,verify_master,out)
    def test_cue_tamper(self):
        out=export(self.p(),self.dest,'bin');p=out/'Album-bin.cue';p.write_text(p.read_text().replace('00:04:00','00:04:01'));self.assertRaises(AudioCDError,verify_master,out)
    def test_no_overwrite(self):
        a=export(self.p(),self.dest,'bin');b=export(self.p(),self.dest,'bin');self.assertNotEqual(a,b);verify_master(a);verify_master(b)
    def test_cleanup_on_failure(self):
        with patch('modules.audio_cd.verify_payload',side_effect=AudioCDError('fail')):self.assertRaises(AudioCDError,export,self.p(),self.dest,'bin')
        self.assertEqual(list(self.dest.iterdir()),[])
    def test_changed_source(self):
        info=inspect_wav(self.a);self.a.write_bytes(self.a.read_bytes()+b'X');self.assertRaises(AudioCDError,lambda:list(chunks(info,0,588)))
    def test_cli(self):
        p=self.root/'a.cdproj';save_project(self.p(),p);tool=Path(__file__).resolve().parents[1]/'tools/audio_cd_master.py';r=subprocess.run([sys.executable,str(tool),'export',str(p),str(self.dest),'--format','bin'],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr);out=next(self.dest.iterdir());r=subprocess.run([sys.executable,str(tool),'verify',str(out)],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr);self.assertIn('PASS',r.stdout)
    @unittest.skipUnless(shutil.which('ffmpeg'),'FFmpeg unavailable')
    def test_ffmpeg_independent_decode(self):
        out=export(self.p(),self.dest,'wav');pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(out/'Album.wav'),'-f','s16le','-c:a','pcm_s16le','-']);self.assertEqual(hashlib.sha256(pcm).hexdigest(),verify_master(out)['pcm_sha256'])
if __name__=='__main__':unittest.main()
