"""Resolve marker import, project revisions and downstream chapter navigation."""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.disc_model import Chapter, DiscProject, FilmNode, Track, load_disc_project
from core.native_edit import marker_preview
from core.script_menu import ROOT, build, init_template
from tools.native_bridge import edit_project


class NativeMarkerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.edl = self.root / 'markers.edl'
        self.source = self.root / 'source.bdproj'
        self.output = self.root / 'edited.bdproj'
        self.project = DiscProject(films=[
            FilmNode('film-a', 'Film A', video_base=str(self.root / 'a.264'),
                     chapters=[Chapter('existing', '00:00:00.000')],
                     audio_tracks=[Track('voice', '/voice.ac3', 'vie')],
                     subtitle_tracks=[Track('subs', '/subs.sup', 'vie')],
                     fps=29.97, video_details={'duration': 700}),
            FilmNode('film-b', 'Film B', video_base=str(self.root / 'b.264'),
                     chapters=[Chapter('b-intro', '00:00:00.000', 'Mở đầu')]),
        ])
        self.project.save_to_file(self.source)
        self.settings = dict(path=str(self.edl), fps='29.97', start='01:00:00;00', mode='auto')

    def event(self, n, start, end, label):
        return f'{n:03} 001 V C {start} {end} {start} {end}\n{label}\n'

    def export_sample(self):
        self.edl.write_text(
            'TITLE: Test\nFCM: DROP FRAME\n' +
            self.event(1, '00:59:59;29', '01:00:00;00', '|C:ResolveColorBlue |M:Before |D:1') +
            self.event(2, '01:00:00;00', '01:00:00;01', '|C:ResolveColorBlue |M:Mở đầu |D:18') +
            self.event(3, '01:01:00;02', '01:01:00;03', '|C:ResolveColorBlue |M:Chương hai |D:1') +
            self.event(4, '01:01:00;02', '01:01:00;03', '|C:ResolveColorRed |M:Duplicate |D:1') +
            self.event(5, '01:10:00;00', '01:10:00;01', 'End of reel') +
            self.event(6, '01:20:00;00', '01:20:00;01', '|C:ResolveColorBlue |M:Outside |D:1'),
            encoding='utf-8-sig')

    def import_sample(self):
        self.export_sample()
        run = subprocess.run([sys.executable, str(ROOT / 'tools/native_bridge.py'), 'preview-markers',
                              str(self.source), 'film-a', json.dumps(self.settings)],
                             text=True, capture_output=True, check=True)
        preview = json.loads(run.stdout)
        before = self.source.read_bytes()
        edit_project(self.source, self.output, 'import-markers', 'film-a',
                     json.dumps(dict(self.settings, digest=preview['digest'],
                                     selected=[row['id'] for row in preview['rows'] if row['eligible']])))
        self.assertEqual(self.source.read_bytes(), before)
        return preview, load_disc_project(self.output)

    def test_drop_frame_translation_and_project_edit(self):
        preview, edited = self.import_sample()
        self.assertEqual(preview['counting'], 'Drop-frame')
        self.assertEqual([r['status'] for r in preview['rows']],
                         ['Before start', 'Name existing chapter', 'Add chapter', 'Duplicate marker time',
                          'Add chapter', 'Outside title'])
        a = edited.film('film-a')
        self.assertEqual([(c.time, c.name) for c in a.chapters],
                         [('00:00:00.000', 'Mở đầu'), ('00:01:00.060', 'Chương hai'),
                          ('00:09:59.999', 'End of reel')])
        self.assertEqual(a.chapters[0].id, 'existing')
        self.assertEqual([t.id for t in a.audio_tracks + a.subtitle_tracks], ['voice', 'subs'])
        self.assertEqual([c.id for c in edited.film('film-b').chapters], ['b-intro'])
        again = marker_preview(edited, 'film-a', self.settings)
        self.assertFalse(any(r['eligible'] for r in again['rows']))

    def test_non_drop_uses_exact_fractional_rate_and_rejects_cut_list(self):
        self.settings.update(start='01:00:00:00')
        self.edl.write_text('FCM: NON-DROP FRAME\n' + self.event(1, '01:10:00:00', '01:10:00:01', 'Marker'))
        self.assertEqual(marker_preview(self.project, 'film-a', self.settings)['rows'][0]['time'], '00:10:00.600')
        self.edl.write_text('001 AX V C 00:00:00:00 00:00:02:00 01:00:00:00 01:00:02:00\n* FROM CLIP NAME: Test\n')
        with self.assertRaisesRegex(ValueError, 'No timeline markers'):
            marker_preview(self.project, 'film-a', self.settings)

    def test_changed_edl_cannot_publish_revision(self):
        self.export_sample()
        preview = marker_preview(self.project, 'film-a', self.settings)
        with self.edl.open('a') as stream:
            stream.write('\n')
        with self.assertRaisesRegex(ValueError, 'EDL changed'):
            edit_project(self.source, self.output, 'import-markers', 'film-a',
                         json.dumps(dict(self.settings, digest=preview['digest'], selected=[3])))
        self.assertFalse(self.output.exists())

    def test_menu_paginates_imported_chapters_with_title_identity(self):
        _, edited = self.import_sample()
        source = init_template(self.root / 'menu', 'minimal')
        manifest = source / 'disc.yaml'
        manifest.write_text(manifest.read_text().replace('requires: chapters\n    per_page: 6',
                                                        'requires: chapters\n    per_page: 2', 1))
        output = self.root / 'build'
        report = build(source, edited, output, simulate=True)
        self.assertTrue(report['simulation']['ok'])
        compiled = load_disc_project(output / 'compiled.bdproj')
        actions = [b for menu in compiled.menus for b in menu.buttons if b.kind == 'chapter']
        self.assertEqual([(b.film_id, b.content_ref) for b in actions],
                         [(f.id, c.id) for f in edited.films for c in f.chapters])
        self.assertTrue((output / 'menus/chapters-2/hdmv-preview.png').is_file())


if __name__ == '__main__':
    unittest.main()
