import unittest,tempfile,json,os,shutil,subprocess
from pathlib import Path
from unittest.mock import patch
from modules.mastering import *
from modules.master_readback import readback_udf

class MasterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name).resolve()
        self.src=self.root/'data';self.src.mkdir();(self.src/'hello.txt').write_text('Hello');(self.src/'nested').mkdir();(self.src/'nested'/'music.flac').write_bytes(bytes(range(256))*20);(self.src/'empty').mkdir();self.out=self.root/'out'
    def make(self,mode='package',**kw): return master(self.out,'A / Album',mode,data_source=self.src,**kw)
    def manifest(self,p): return json.loads((p/'Reports'/'manifest.json').read_text())
    def test_data_package(self):
        p=self.make();m=self.manifest(p);self.assertEqual(m['obs_input'],'A__Album.iso');self.assertEqual(m['checks']['image']['filesystem'],'UDF 2.50 (LVD domain revision)');self.assertEqual(inventory(p/'Disc-Structure'),inventory(self.src));self.assertTrue((p/'Disc-Structure'/'empty').is_dir());self.assertEqual(verify_package(p),3)
    def test_data_iso(self):
        p=self.make('iso');self.assertFalse((p/'Disc-Structure').exists());self.assertEqual(verify_package(p),1);self.assertTrue((p/'Reports'/'disc-files.json').exists())
    def test_data_folder(self):
        p=self.make('folder',capacity=10000);self.assertEqual(self.manifest(p)['obs_input'],'Disc-Structure/');self.assertEqual(verify_package(p),2)
    def test_independent_readback(self):
        p=self.make();m=self.manifest(p);r=readback_udf(p/m['obs_input'],inventory(self.src));self.assertIn(r['status'],('PASS','NOT_RUN'))
        if r['status']=='NOT_RUN': self.skipTest('libudfread unavailable')
        bad=inventory(self.src);bad['hello.txt']['sha256']='0'*64
        with self.assertRaises(RuntimeError):readback_udf(p/m['obs_input'],bad)
    def test_capacity_payload(self):
        with self.assertRaises(MasterError):self.make('folder',capacity=1)
        self.assertEqual(list(self.out.iterdir()),[])
    def test_capacity_iso_overhead(self):
        with self.assertRaises(MasterError):self.make('iso',capacity=10000,data_filesystem='iso9660') # unavailable tool or image too large
        self.assertEqual(list(self.out.iterdir()),[])
    def test_capacity_bound(self):
        validate_capacity(2048,2048)
        with self.assertRaises(MasterError):validate_capacity(2049,2048)
    def test_no_overwrite(self):
        a=self.make('folder');b=self.make('folder');self.assertNotEqual(a,b);self.assertEqual(verify_package(a),2)
    def test_tamper(self):
        p=self.make('folder');(p/'Disc-Structure'/'hello.txt').write_text('different')
        with self.assertRaises(MasterError):verify_package(p)
    def test_extra_file(self):
        p=self.make('folder');(p/'unexpected').write_bytes(b'x')
        with self.assertRaises(MasterError):verify_package(p)
    def test_no_output_inside_source(self):
        with self.assertRaises(MasterError):master(self.src/'bad','X','folder',data_source=self.src)
    def test_symlink(self):
        (self.src/'link').symlink_to(self.src/'hello.txt')
        with self.assertRaises(MasterError):self.make('folder')
        self.assertEqual(list(self.out.iterdir()),[])
    def test_no_free_space(self):
        with patch('modules.mastering.shutil.disk_usage',return_value=shutil._ntuple_diskusage(1,1,0)):
            with self.assertRaises(MasterError):self.make()
        self.assertEqual(list(self.out.iterdir()),[])
    def test_writer_failure(self):
        with patch('modules.mastering.data_iso',side_effect=OSError('disk error')):
            with self.assertRaises(OSError):self.make()
        self.assertEqual(list(self.out.iterdir()),[])
    def test_bad_udf_descriptor(self):
        p=self.make('iso');iso=p/self.manifest(p)['obs_input']
        with iso.open('r+b') as f:f.seek(256*2048+4);f.write(b'\xff')
        with self.assertRaises(MasterError):inspect_udf(iso)
    def test_data_cd_requires_correct_fs(self):
        with self.assertRaises(MasterError):self.make('iso',capacity=CAPACITIES['CD-700'])
    def test_invalid_bd(self):
        with self.assertRaises(MasterError):master(self.out,'X','folder',bdmv_source=self.src)
    def test_iso9660_descriptor(self):
        iso=self.root/'test.iso';raw=bytearray(30*2048)
        for i,t in enumerate((1,2,255),16):
            k=i*2048;raw[k:k+7]=bytes([t])+b'CD001\x01'
            if t==1:raw[k+80:k+88]=(30).to_bytes(4,'little')+(30).to_bytes(4,'big')
            if t==2:raw[k+88:k+91]=b'%/E'
        iso.write_bytes(raw);self.assertIn('Joliet',inspect_iso9660(iso)['filesystem'])
        raw[16*2048+80]=0;iso.write_bytes(raw)
        with self.assertRaises(MasterError):inspect_iso9660(iso)
    def _bd_fixture(self):
        # Synthetic navigation + packet-level stream fixture; not a playable BDMV test.
        from core.disc_edit import starter_project
        from modules.sim_disc import build_simulation_disc
        from modules.bdsim.disc import load_disc
        from modules.mpls.clpi_generator import write_video_clpi_file
        p=starter_project();p.films[0].video_base='fixture.264';p.films[0].fps=24
        root=self.root/'disc';build_simulation_disc(p,str(root));b=root/'BDMV'
        disc=load_disc(str(root));clips={it.clip for pl in disc.playlists.values() for it in pl.items}
        for clip in clips:
            stream=b/'STREAM'/f'{clip}.m2ts';clpi=b/'CLIPINF'/f'{clip}.clpi'
            if not stream.exists() or stream.read_bytes()[4:5]!=b'\x47':stream.write_bytes((b'\0'*4+b'\x47'+b'\0'*187)*32)
            if not clpi.exists():write_video_clpi_file(str(clpi),32,12,24)
        return root
    def test_bd_folder_structure(self):
        root=self._bd_fixture();b=root/'BDMV'
        result=master(self.out,'BD','package',bdmv_source=root,allow_warnings=True)
        m=self.manifest(result);self.assertTrue(m['checks']['image']['bdmv_detected']);self.assertTrue(m['checks']['structure']['playlists']);self.assertEqual(verify_package(result),len(m['files']))
        next((b/'STREAM').glob('*.m2ts')).unlink()
        with self.assertRaises(MasterError):check_bdmv(root)
    def test_project_bridge(self):
        from core.disc_edit import starter_project
        fixture=self._bd_fixture();p=starter_project();src=self.src/'hello.txt';p.films[0].video_base=str(src);p.films[0].fps=24
        original=p.to_dict();before=sha256(src)
        def fake_export(state,log,progress,specs):
            self.assertEqual(state.export_format,'folder');self.assertFalse(state.clean_iso_temp)
            shutil.copytree(fixture,Path(state.output_path),dirs_exist_ok=True);return True,'ok'
        with patch('core.preflight.run_preflight',return_value=[]),patch('core.professional_media.project_reports',return_value=[]),patch('core.media_preflight.export_gate',return_value=True),patch('modules.disc_export.export_disc',side_effect=fake_export):
            result=master(self.out,'BD','package',project=p,allow_warnings=True)
        self.assertEqual(original,p.to_dict());self.assertEqual(before,sha256(src));self.assertEqual(json.loads((result/'Reports'/'project.bdproj').read_text()),original)
    def test_project_error_preserves_existing(self):
        from core.disc_edit import starter_project
        first=self.make('folder');p=starter_project();p.films[0].video_base=str(self.src/'hello.txt')
        with patch('core.preflight.run_preflight',return_value=[]),patch('core.professional_media.project_reports',return_value=[]),patch('core.media_preflight.export_gate',return_value=True),patch('modules.disc_export.export_disc',return_value=(False,'mux failed')):
            with self.assertRaises(MasterError):master(self.out,'BD','iso',project=p)
        self.assertEqual(list(self.out.iterdir()),[first]);self.assertEqual(verify_package(first),2)
    def test_profile_not_implemented(self):
        from core.disc_edit import starter_project
        p=starter_project();p.authoring_profile='uhd'
        with self.assertRaises(MasterError):master(self.out,'X','iso',project=p)
        self.assertEqual(list(self.out.iterdir()),[])

if __name__=='__main__':unittest.main()
