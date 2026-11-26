import unittest, tempfile, struct, wave, threading
from pathlib import Path
from unittest.mock import patch
from core.studio_runtime import PreviewCache, file_identity, binary_architectures, preview_waveform, PREVIEWS, runtime_report
from gui.theme import studio_colors

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.p=Path(self.tmp.name)/'source'; self.p.write_bytes(b'a')
    def test_cache_reuses(self):
        cache=PreviewCache(); calls=[]
        def read(): calls.append(1); return [1,2]
        self.assertEqual(cache.get_or_compute(self.p,(1,),read),[1,2]); self.assertEqual(cache.get_or_compute(self.p,(1,),read),[1,2]);self.assertEqual(len(calls),1)
    def test_cache_changed_file(self):
        cache=PreviewCache(); cache.get_or_compute(self.p,(),self.p.read_bytes);self.p.write_bytes(b'new'); self.assertEqual(cache.get_or_compute(self.p,(),self.p.read_bytes),b'new')
    def test_change_during_compute(self):
        cache=PreviewCache()
        def read():self.p.write_bytes(b'changed');return b'a'
        with self.assertRaisesRegex(ValueError,'changed'):cache.get_or_compute(self.p,(),read)
    def test_cache_parameter_isolation(self):
        cache=PreviewCache();self.assertEqual(cache.get_or_compute(self.p,(1,),lambda:1),1);self.assertEqual(cache.get_or_compute(self.p,(2,),lambda:2),2)
    def test_clear(self):
        cache=PreviewCache();cache.get_or_compute(self.p,(),lambda:1);cache.clear();self.assertEqual(cache.get_or_compute(self.p,(),lambda:2),2)
    def test_lru(self):
        cache=PreviewCache(1);cache.get_or_compute(self.p,(1,),lambda:1);cache.get_or_compute(self.p,(2,),lambda:2);self.assertEqual(cache.get_or_compute(self.p,(1,),lambda:3),3)
    def test_no_mutation(self):
        cache=PreviewCache();v=cache.get_or_compute(self.p,(),lambda:[1]);v.append(2);self.assertEqual(cache.get_or_compute(self.p,(),lambda:None),[1])
    def test_disabled_cache(self):
        cache=PreviewCache(0);cache.get_or_compute(self.p,(),lambda:1);self.assertEqual(cache.get_or_compute(self.p,(),lambda:2),2)
    def test_clear_inflight(self):
        cache=PreviewCache(); entered=threading.Event();go=threading.Event()
        def compute():entered.set();go.wait(3);return 1
        t=threading.Thread(target=lambda:cache.get_or_compute(self.p,(),compute));t.start();self.assertTrue(entered.wait(3));cache.clear();go.set();t.join(3);self.assertFalse(t.is_alive());self.assertEqual(cache.get_or_compute(self.p,(),lambda:2),2)
    def test_missing(self):
        self.p.unlink()
        with self.assertRaises(FileNotFoundError):file_identity(self.p)
    def test_arm64_header(self):
        self.p.write_bytes(b'\xcf\xfa\xed\xfe'+struct.pack('<I',0x0100000c));self.assertEqual(binary_architectures(self.p),['arm64'])
    def test_universal_header(self):
        self.p.write_bytes(b'\xca\xfe\xba\xbe'+struct.pack('>I',2)+struct.pack('>IIIII',0x0100000c,0,0,0,0)+struct.pack('>IIIII',0x01000007,0,0,0,0));self.assertEqual(binary_architectures(self.p),['arm64','x86_64'])
    def test_unknown_header(self):
        self.p.write_bytes(b'not macho'); self.assertEqual(binary_architectures(self.p),[])
    def test_truncated_header(self):
        self.p.write_bytes(b'\xca\xfe\xba\xbe'+struct.pack('>I',3));self.assertEqual(binary_architectures(self.p),[])
    def test_real_waveform(self):
        PREVIEWS.clear();self.addCleanup(PREVIEWS.clear); p=self.p.with_suffix('.wav')
        with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,588*10,'NONE','not compressed'));w.writeframes(struct.pack('<hh',-100,200)*588*10)
        before=p.read_bytes(); a=preview_waveform(p,0,None,100);b=preview_waveform(p,0,None,100);c=preview_waveform(p,0,None,100,enabled=False); self.assertEqual(a,b);self.assertEqual(b,c);self.assertEqual(p.read_bytes(),before)
    def test_theme_mapping(self):
        self.assertEqual(studio_colors('#FBBF24 #fbbf24 #F87171','graphite'),'#8ABEFF #8ABEFF #F87171');self.assertEqual(studio_colors('#FBBF24','classic'),'#FBBF24')
    def test_finder_homebrew_fallback(self):
        from modules import external_tools as et
        with patch.object(et.sys,'platform','darwin'), patch.object(et.shutil,'which',return_value=None), patch('platform.machine',return_value='arm64'), patch.object(et.os.path,'isfile',side_effect=lambda p:p=='/opt/homebrew/bin/ffmpeg'), patch.object(et.os,'access',return_value=True):
            self.assertEqual(et.find_tool('ffmpeg',[]),'/opt/homebrew/bin/ffmpeg')
            self.assertIsNone(et.find_tool('ffmpeg',[],use_path=False))
    def test_report_missing_tools(self):
        with patch('modules.external_tools.find_tool',return_value=None):r=runtime_report()
        self.assertIn('ffprobe: MISSING',r);self.assertIn('Process architecture',r)
if __name__=='__main__':unittest.main()
