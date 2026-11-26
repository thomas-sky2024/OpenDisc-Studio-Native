"""Native project editing parity/safety against the S model. GPL-3.0."""
import json
from pathlib import Path
import tempfile
import unittest

from core.disc_model import DiscProject, FilmNode, Track, Chapter, MenuNode, MenuButton, load_disc_project
from core.native_edit import apply_operation
from tools.native_bridge import edit_project, summary


class NativeEditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.p = DiscProject(films=[FilmNode('a', 'A', is_main=True), FilmNode('b', 'B')], start_target='a')
        self.p.films[0].audio_tracks = [Track('x', '/source/ac3', 'eng', {'preserved': True}), Track('y', '/source/dts', 'und')]
        self.p.films[0].chapters = [Chapter('c1', '00:00:00.000'), Chapter('c2', '00:00:05.000', 'Old')]
        self.p.menus = [MenuNode('m', buttons=[MenuButton('b1', kind='audio', film_id='a', content_ref='x'), MenuButton('b2', target='a')])]
        self.src = self.root / 'source.bdproj'; self.p.save_to_file(self.src)

    def edit(self, operation, value='', film='a', lang='und'):
        dest = self.root / (str(len(list(self.root.iterdir()))) + '.bdproj')
        before = self.src.read_bytes()
        edit_project(self.src, dest, operation, film, value, lang)
        self.assertEqual(self.src.read_bytes(), before)
        return load_disc_project(dest)

    def test_reorder_preserves_identity_and_graph(self):
        p = self.edit('move-title', '1')
        self.assertEqual([f.id for f in p.films], ['b', 'a'])
        self.assertEqual(p.start_target, 'a'); self.assertEqual(p.menus[0].buttons[1].target, 'a')
        self.assertEqual(p.film('a').audio_tracks[0].extra, {'preserved': True})

    def test_delete_clears_references(self):
        p = self.edit('delete-title')
        self.assertIsNone(p.start_target); self.assertIsNone(p.menus[0].buttons[1].target)
        self.assertIsNone(p.menus[0].buttons[0].film_id); self.assertTrue(p.films[0].is_main)

    def test_remove_track_clears_menu_reference(self):
        p = self.edit('delete-item', json.dumps(dict(kind='audio', id='x')))
        self.assertEqual([t.id for t in p.films[0].audio_tracks], ['y'])
        self.assertIsNone(p.menus[0].buttons[0].content_ref)

    def test_reorder_track_keeps_stable_id(self):
        p = self.edit('move-item', json.dumps(dict(kind='audio', id='x', delta=1)))
        self.assertEqual([t.id for t in p.films[0].audio_tracks], ['y', 'x'])
        self.assertEqual(p.menus[0].buttons[0].content_ref, 'x')

    def test_language_edit(self):
        p = self.edit('item-language', json.dumps(dict(kind='audio', id='x')), lang='vie')
        self.assertEqual(p.films[0].audio_tracks[0].lang, 'vie')
        with self.assertRaises(ValueError): self.edit('item-language', json.dumps(dict(kind='audio', id='x')), lang='vi')

    def test_chapter_edit_sorts_and_preserves_id(self):
        p = self.edit('edit-chapter', json.dumps(dict(id='c2', time='00:00:01.000', name='New')))
        self.assertEqual([(c.id, c.time, c.name) for c in p.films[0].chapters], [('c1', '00:00:00.000', None), ('c2', '00:00:01.000', 'New')])
        with self.assertRaises(ValueError): self.edit('chapter', '00:00:05.000')

    def test_duration_and_time_gate(self):
        self.p.films[0].video_details = {'duration': 10}
        self.p.save_to_file(self.src)
        for value in ('00:00:10.000', '00:60:00.000', 'bad'):
            with self.assertRaises(ValueError): self.edit('chapter', value)

    def test_navigation(self):
        p = self.edit('end', 'b'); self.assertEqual(p.film('a').end_target, 'b')
        p = self.edit('start', 'm'); self.assertEqual(p.start_target, 'm')
        with self.assertRaises(ValueError): self.edit('end', 'missing')

    def test_save_copy_relocates_media(self):
        media = self.root / 'source.264'; media.write_bytes(b'no rewriting')
        self.p.films[0].video_base = str(media); self.p.save_to_file(self.src)
        folder = self.root / 'another'; folder.mkdir(); target = folder / 'copy.bdproj'
        edit_project(self.src, target, 'copy', '', '')
        self.assertEqual(Path(load_disc_project(target).films[0].video_base), media)
        self.assertEqual(media.read_bytes(), b'no rewriting')
        with self.assertRaises(ValueError): edit_project(self.src, target, 'rename', 'a', 'Overwrite')

    def test_compiled_menu_structure_gate(self):
        self.p.menus[0].buttons[0].state_images = {'normal': '/compiled.png'}
        self.p.save_to_file(self.src)
        with self.assertRaisesRegex(ValueError, 'rebuild'): self.edit('delete-title')
        self.assertEqual(self.edit('rename', 'Allowed').film('a').name, 'Allowed')

    def test_invalid_edit_never_publishes_output(self):
        before = set(self.root.iterdir())
        for op, value in [('delete-title', ''), ('move-title', '999'), ('unknown', '')]:
            with self.assertRaises(ValueError): self.edit(op, value, film='missing' if op == 'delete-title' else 'a')
        self.assertEqual(set(self.root.iterdir()), before)

    def test_inspector_details(self):
        s = summary(self.p)
        self.assertEqual(s['films'][0]['audioItems'][0]['extra'], {'preserved': True})
        self.assertEqual(s['films'][0]['chapterItems'][1]['id'], 'c2')
        self.assertEqual(s['start'], 'a')


if __name__ == '__main__': unittest.main()
