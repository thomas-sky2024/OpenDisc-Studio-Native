"""Independent S M4 readback and byte comparisons for the Swift CD module."""
import copy
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest
import wave

from modules.audio_cd import CDProject, Track, export, plan, save_project, verify_master, load_project

ROOT = Path(__file__).resolve().parents[1]
CLI = Path(os.environ.get('OPENDISC_NATIVE_CLI', ROOT / 'Native/.build/debug/StudioNativeCLI'))


@unittest.skipUnless(CLI.is_file() and os.uname().sysname == 'Darwin', 'Build native macOS CLI first')
class NativeCDParityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        rng = random.Random(271126)
        self.pcm = b''.join(struct.pack('<hh', rng.randrange(-32768, 32768), rng.randrange(-32768, 32768)) for _ in range(900*588))
        self.wav = self.root / 'source.wav'
        with wave.open(str(self.wav), 'wb') as out:
            out.setparams((2, 2, 44100, 900*588, 'NONE', 'not compressed')); out.writeframes(self.pcm)

    def project(self, *tracks):
        return CDProject(title='Album', performer='Artist', catalog='1234567890123', tracks=list(tracks) or [Track(str(self.wav), title='One', performer='Artist', isrc='USABC2600001', end=300*588), Track(str(self.wav), title='Two', start=300*588)])

    def run_native(self, project, command='cd-plan', mode='both'):
        path = self.root / 'project.cdproj'; save_project(project, path)
        args = [str(CLI), command, str(path)]
        if command == 'cd-export': args.extend([str(self.root / 'swift'), mode])
        return subprocess.run(args, capture_output=True, text=True, timeout=30)

    def compare(self, project, mode='both'):
        original = self.wav.read_bytes()
        result = self.run_native(project, 'cd-export', mode); self.assertEqual(result.returncode, 0, result.stderr)
        native = Path(result.stdout.strip()); reference = export(project, self.root / 'python', mode)
        m = verify_master(native)  # independent retained M4 parser, CUE and PCM readback
        self.assertEqual(m['pcm_sha256'], verify_master(reference)['pcm_sha256'])
        for kind in (['bin', 'wav'] if mode == 'both' else [mode]):
            self.assertEqual((native / ('Album.'+kind)).read_bytes(), (reference / ('Album.'+kind)).read_bytes())
            self.assertEqual((native / ('Album-'+kind+'.cue')).read_bytes(), (reference / ('Album-'+kind+'.cue')).read_bytes())
        self.assertEqual(self.wav.read_bytes(), original)
        return m

    def test_gapless_both(self): self.compare(self.project())
    def test_silent_pregap_bin(self):
        p = self.project(); p.tracks[1].silence_sectors = 150; self.compare(p, 'bin')
    def test_recorded_index00_wav(self):
        p = self.project(); p.tracks[1].index00_sectors = 100; self.compare(p, 'wav')
    def test_explicit_padding(self):
        p = self.project(Track(str(self.wav), start=2, end=301*588+1, pad=True)); m = self.compare(p)
        self.assertEqual(m['tracks'][0]['pad_samples'], 1)
    def test_plan_geometry_matches_s(self):
        p = self.project(); p.tracks[1].silence_sectors = 75
        result = self.run_native(p); self.assertEqual(result.returncode, 0, result.stderr)
        native = json.loads(result.stdout); rows, total, _ = plan(p)
        self.assertEqual(native, dict(sectors=total, tracks=[{k: r[k] for k in native['tracks'][0]} for r in rows]))
    def test_invalid_projects_match_rejection_without_output(self):
        cases = []
        p = self.project(); p.tracks[0].silence_sectors = 1; cases.append(p)
        p = self.project(); p.tracks[0].end -= 1; cases.append(p)
        p = self.project(); p.tracks[0].title = 'bad\nTRACK 02 AUDIO'; cases.append(p)
        p = self.project(); p.tracks[0].isrc = 'invalid'; cases.append(p)
        p = self.project(); p.tracks[0].end = 299*588; cases.append(p)
        p = self.project(); p.tracks[1].silence_sectors = 1; p.tracks[1].index00_sectors = 1; cases.append(p)
        p = self.project(); p.tracks[1].silence_sectors = 360000; cases.append(p)
        for project in cases:
            with self.subTest(project=project):
                with self.assertRaises(ValueError): plan(project)
                result = self.run_native(project, 'cd-export'); self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / 'swift').exists())
    def test_wrong_pcm_format_rejected(self):
        with wave.open(str(self.wav), 'wb') as out:
            out.setparams((2, 2, 48000, 900*588, 'NONE', 'not compressed')); out.writeframes(self.pcm)
        with self.assertRaises(ValueError): plan(self.project())
        self.assertNotEqual(self.run_native(self.project(), 'cd-export').returncode, 0)
    def test_readback_detects_tamper(self):
        result = self.run_native(self.project(), 'cd-export', 'bin'); self.assertEqual(result.returncode, 0, result.stderr)
        path = Path(result.stdout.strip()); payload = path / 'Album.bin'
        with payload.open('r+b') as out: out.write(b'bad')
        with self.assertRaises(ValueError): verify_master(path)
    def test_project_defaults_and_unknown_fields(self):
        path = self.root / 'minimal.cdproj'
        data = dict(schema='opendisc-cdda-1', tracks=[dict(source=str(self.wav))])
        path.write_text(json.dumps(data)); self.assertEqual(plan(load_project(path))[1], 900)
        result = subprocess.run([str(CLI), 'cd-plan', str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr); self.assertEqual(json.loads(result.stdout)['sectors'], 900)
        for extra in ('unknown', 'null'):
            altered = copy.deepcopy(data)
            if extra == 'unknown': altered['tracks'][0]['future_field'] = True
            else: altered['tracks'][0]['pad'] = None
            path.write_text(json.dumps(altered))
            with self.assertRaises((ValueError, TypeError)): plan(load_project(path))
            result = subprocess.run([str(CLI), 'cd-plan', str(path)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__': unittest.main()
