# Local Milestone 1D+ (GPL-3.0).
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.professional_media import inspect_streams, inspect_file, project_reports
from core.disc_edit import starter_project
from core.disc_model import DiscProject, load_disc_project, Track
from modules.external_tools import find_tool, FFPROBE, FFMPEG

V=dict(codec_type='video',codec_name='h264',width=1920,height=1080,r_frame_rate='24000/1001',field_order='progressive',pix_fmt='yuv420p',level=41)
A=dict(codec_type='audio',codec_name='pcm_s24le',sample_rate='96000',channels=2)
U=dict(V,codec_name='hevc',width=3840,height=2160,pix_fmt='yuv420p10le',profile='Main 10',level=153)
class ProfileTests(unittest.TestCase):
    def report(self, s=V, profile='bd-hd', path='film.264', kind='video'):
        return inspect_streams(path,[s],profile,kind)
    def codes(self,r):
        return {n.status for n in r.notices}
    def test_valid_avc_metadata_not_certified(self):
        r=self.report(); self.assertFalse(r.blocked); self.assertIn('UNVERIFIED',self.codes(r)); self.assertIn('not BDA certification',r.text())
    def test_hevc_hd_rejects_with_avc_advice(self):
        r=self.report(U,path='film.hevc');self.assertTrue(r.blocked);self.assertIn('NON-COMPLIANT',self.codes(r));self.assertIn('x264',r.text())
    def test_uhd_is_inspection_only_not_false_invalid_codec(self):
        r=self.report(U,'uhd','film.hevc');self.assertTrue(r.blocked);self.assertIn('NOT IMPLEMENTED',self.codes(r));self.assertNotIn('NON-COMPLIANT',self.codes(r))
    def test_uhd_bad_pixel_advises_main10(self):
        r=self.report(dict(U,pix_fmt='yuv420p'),'uhd','film.hevc');self.assertIn('NON-COMPLIANT',self.codes(r));self.assertIn('Main 10',r.text())
    def test_mpeg2_and_vc1_legal_but_not_implemented(self):
        for c in ('mpeg2video','vc1'):
            r=self.report(dict(V,codec_name=c));self.assertIn('NOT IMPLEMENTED',self.codes(r));self.assertNotIn('NON-COMPLIANT',self.codes(r))
    def test_bad_raster_pixel_level(self):
        r=self.report(dict(V,width=3840,height=2160,pix_fmt='yuv420p10le',level=51));self.assertTrue(r.blocked);self.assertTrue({'Raster','Pixel format','AVC level'}<={n.field for n in r.notices})
    def test_1080p50_preserves_source_cadence_in_advice(self):
        r=self.report(dict(V,r_frame_rate='50/1'));self.assertTrue(r.blocked);self.assertIn('720p50',r.text());self.assertIn('1080i50',r.text())
    def test_1080i50_allowed(self):
        self.assertFalse(self.report(dict(V,r_frame_rate='50/1',field_order='tt')).blocked)
    def test_mvc_ambiguous_raw_rate_not_blocked(self):
        r=inspect_streams('film.264',[dict(V,r_frame_rate='25/1')],'bd-3d','video',mvc_hint=True);self.assertFalse(r.blocked)
    def test_raw_doubled_rate_not_blocked(self):
        self.assertFalse(self.report(dict(V,r_frame_rate='48000/1001')).blocked)
    def test_preserve_lpcm_96k(self):
        r=self.report(A,path='master.wav',kind='audio');self.assertFalse(r.blocked);self.assertIn('96000 Hz',r.text())
    def test_aac_not_bd_audio(self):
        r=self.report(dict(A,codec_name='aac'),path='master.aac',kind='audio');self.assertIn('NON-COMPLIANT',self.codes(r));self.assertIn('LPCM',r.text())
    def test_ac3_bad_rate_and_bitrate(self):
        r=self.report(dict(A,codec_name='ac3',sample_rate='44100',bit_rate='768000'),path='a.ac3',kind='audio');self.assertTrue(r.blocked);self.assertTrue({'Sample rate','AC-3 bitrate'}<={n.field for n in r.notices})
    def test_truehd_with_core(self):
        r=inspect_streams('a.thd',[dict(A,codec_name='ac3',sample_rate='48000'),dict(A,codec_name='truehd')],'bd-hd','audio');self.assertFalse(r.blocked,r.text());self.assertNotIn('Stream selection',{n.field for n in r.notices})
    def test_dts_hd_profile_is_reported(self):
        r=self.report(dict(A,codec_name='dts',profile='DTS-HD MA'),path='a.dtshd',kind='audio');self.assertFalse(r.blocked);self.assertIn('DTS-HD MA',r.text())
    def test_multiple_video_tracks_block(self):
        r=inspect_streams('film.m2ts',[V,V],'bd-hd','video');self.assertTrue(r.blocked);self.assertIn('Demux',r.text())
    def test_container_advice_demux(self):
        r=self.report(V,path='film.mkv',kind=None);self.assertTrue(r.blocked);self.assertIn('stream copy',r.text())
    def test_cd_profile_valid_but_not_implemented(self):
        r=self.report(dict(A,codec_name='pcm_s16le',sample_rate='44100'),'cd-da','a.wav','audio');self.assertIn('NOT IMPLEMENTED',self.codes(r));self.assertNotIn('NON-COMPLIANT',self.codes(r))
    def test_cd_profile_bad_rate(self):
        r=self.report(A,'cd-da','a.wav','audio');self.assertIn('NON-COMPLIANT',self.codes(r));self.assertIn('44.1 kHz',r.text())
    def test_data_profile_never_claims_export(self):
        r=self.report(U,'data','a.mkv',None);self.assertTrue(r.blocked);self.assertNotIn('NON-COMPLIANT',self.codes(r))
    def test_profile_roundtrip_and_legacy_default(self):
        p=starter_project();p.authoring_profile='uhd';d=p.to_dict();self.assertEqual(DiscProject.from_dict(d).authoring_profile,'uhd');d.pop('authoring_profile');self.assertEqual(DiscProject.from_dict(d).authoring_profile,'bd-hd')
    def test_unknown_profile_blocks_project(self):
        p=starter_project();p.authoring_profile='bad';self.assertTrue(any(r.blocked for r in project_reports(p)))
    def test_3d_without_dependent_view_blocks(self):
        p=starter_project();p.authoring_profile='bd-3d';self.assertTrue(any(r.blocked for r in project_reports(p)))
    def test_probe_error(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.264';p.write_bytes(b'x');r=inspect_file(p,'bd-hd','video',probe_fn=lambda _: (_ for _ in ()).throw(ValueError('bad')));self.assertTrue(r.blocked);self.assertIn('INPUT ERROR',self.codes(r))
    def test_no_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.wav';p.write_bytes(b'master');before=p.read_bytes();r=inspect_file(p,'bd-hd','audio',probe_fn=lambda _:[A]);self.assertFalse(r.blocked);self.assertEqual(p.read_bytes(),before);self.assertEqual(list(Path(d).iterdir()),[p])
    @unittest.skipUnless(find_tool(FFMPEG) and find_tool(FFPROBE),'ffmpeg required')
    def test_real_96k_pcm(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.wav';subprocess.run([find_tool(FFMPEG),'-v','error','-f','lavfi','-i','anullsrc=r=96000:cl=stereo','-t','0.1','-c:a','pcm_s24le',str(p)],check=True,timeout=30);before=hashlib.sha256(p.read_bytes()).hexdigest();r=inspect_file(p,'bd-hd','audio');self.assertFalse(r.blocked,r.text());self.assertIn('96000 Hz',r.text());self.assertEqual(before,hashlib.sha256(p.read_bytes()).hexdigest())

if __name__=='__main__': unittest.main()
