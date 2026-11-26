"""Compare Swift menu editing/navigation to the retained Python/Chromium engine."""
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from core.disc_model import DiscProject, FilmNode
from core.script_menu import build, init_template
from modules.igs.layout import MenuButtonSpec, MenuLayoutEngine

ROOT = Path(__file__).resolve().parents[1]
CLI = Path(os.environ.get('OPENDISC_NATIVE_CLI', ROOT / 'Native/.build/debug/StudioNativeCLI'))


@unittest.skipUnless(CLI.is_file(), 'Build StudioNativeCLI with the Apple SDK first')
class NativeMenuParityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_random_navigation_exactly_matches_s(self):
        rng = random.Random(271126); pages = []; expected = []
        for i in range(100):
            rows = [dict(id=f'b{j}', label=f'B {j}', action='close', box=[rng.randrange(0, 1700), rng.randrange(0, 900), rng.randrange(8, 220), rng.randrange(8, 180)], nav={}) for j in range(rng.randrange(1, 25))]
            if len(rows) > 1: rows[0]['nav'] = {'up': rows[-1]['id']}
            specs = [MenuButtonSpec(j, r['label'], x=r['box'][0], y=r['box'][1], width=r['box'][2], height=r['box'][3]) for j, r in enumerate(rows, 1)]
            MenuLayoutEngine.link_spatial(specs)
            links = {r['id']: {d: rows[getattr(s, field)-1]['id'] for d, field in [('up','upper_id'),('down','lower_id'),('left','left_id'),('right','right_id')]} for r, s in zip(rows, specs)}
            for r in rows: links[r['id']].update(r['nav'])
            expected.append(links); pages.append(dict(id=f'p{i}', buttons=rows))
        model = self.root / 'menu.json'; model.write_text(json.dumps(dict(pages=pages, popups={})))
        result = subprocess.run([str(CLI), 'menu-nav', str(model)], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(result.stdout), expected)

    def test_canvas_patch_rebuilds_canonical_menu(self):
        source = self.root / 'source'; init_template(source, 'minimal')
        main = source / 'main.html'
        # HTML IDs may begin with a digit; a raw #1play CSS selector is invalid.
        original = main.read_text().replace('id="play"', 'id="1play"'); main.write_text(original)
        manifest = source / 'disc.yaml'; manifest.write_text(manifest.read_text().replace('default: play', 'default: 1play'))
        box = [104, 600, 520, 100]
        result = subprocess.run([str(CLI), 'menu-patch', str(main), '1play', json.dumps(box)], check=True, capture_output=True, text=True)
        self.assertIn(original, result.stdout); main.write_text(result.stdout)
        # Simulator needs a title reference; it creates placeholder playlists.
        media = self.root / 'simulation-placeholder.264'; media.write_bytes(b'placeholder')
        project = DiscProject(films=[FilmNode('one', 'One', video_base=str(media))], start_target='one')
        output = self.root / 'compiled'; build(source, project, output, True)
        model = json.loads((output / 'menu-model.json').read_text())
        page = next(p for p in model['pages'] if p['id'] == 'main')
        self.assertEqual(next(b['box'] for b in page['buttons'] if b['id'] == '1play'), box)
        self.assertEqual(page['source_file'], 'main.html')
        self.assertTrue(json.loads((output / 'report.json').read_text())['simulation']['ok'])


if __name__ == '__main__': unittest.main()
