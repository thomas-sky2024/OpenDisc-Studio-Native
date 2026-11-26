"""Generated script states are raster artwork, never subtitle elementary streams."""
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from core.disc_model import DiscProject, FilmNode, MenuNode, MenuButton
from core.media_preflight import scan_project


class ScriptMediaPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.video = self.root / 'source.264'; self.video.write_bytes(b'fixture')
        self.art = self.root / 'button.png'; Image.new('RGBA', (200, 80), 'white').save(self.art)
        self.project = DiscProject(films=[FilmNode('film', video_base=str(self.video))],
            menus=[MenuNode('menu', buttons=[MenuButton('play', state_images={'normal': str(self.art)})])])
        self.project.settings.popup_pilot = 'script'
        self.project.settings.script_popups = {'film': [{'id': 'root', 'buttons': [{'images': {'selected': str(self.art)}}]}]}
        self.calls = []

    def probe(self, path):
        self.calls.append(path)
        return [dict(codec_type='video', codec_name='h264', width=1920, height=1080,
                     r_frame_rate='24/1', field_order='progressive', pix_fmt='yuv420p', level=41)]

    def test_states_and_popup_png_do_not_reach_subtitle_probe(self):
        original = self.project.to_dict()
        findings = scan_project(self.project, probe_fn=self.probe)
        self.assertFalse([f for f in findings if f.level == 'error'])
        self.assertEqual(self.calls, [str(self.video)])
        self.assertEqual(self.project.to_dict(), original)

    def test_corrupt_script_artwork_blocks_export(self):
        self.art.write_bytes(b'not a PNG')
        findings = scan_project(self.project, probe_fn=self.probe)
        self.assertEqual(len([f for f in findings if f.level == 'error']), 2)

    def test_script_artwork_geometry_blocks_export(self):
        Image.new('RGBA', (2000, 80), 'white').save(self.art)
        findings = scan_project(self.project, probe_fn=self.probe)
        self.assertTrue(any(f.level == 'error' and '1920x1080' in f.detail for f in findings))


if __name__ == '__main__': unittest.main()
