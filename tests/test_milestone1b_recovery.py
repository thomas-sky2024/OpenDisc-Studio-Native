# Modified 2026-11-25 for local Milestone 1B (GPL-3.0).
"""Run directly with PYTHONPATH=. python tests/test_milestone1b_recovery.py -v."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.disc_edit import starter_project
from core.disc_model import load_disc_project
from core.recovery import RecoverySession, read_record, scan_recoveries


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dir = self.root / 'recovery'
        self.project = starter_project('en')
        self.project.settings.project_name = 'Hòa nhạc – tiếng Việt'

    def session(self, path=None):
        session = RecoverySession(self.dir, path)
        self.addCleanup(session.release)
        return session

    def test_unnamed_unicode_roundtrip(self):
        s = self.session()
        s.save(self.project)
        result = read_record(s.path)
        self.assertIsNone(result.source)
        self.assertEqual(result.project, self.project)

    def test_original_is_untouched(self):
        original = self.root / 'original.bdproj'
        self.project.save_to_file(str(original))
        before = original.read_bytes()
        self.project.settings.project_name = 'Edited'
        s = self.session()
        s.save(self.project, str(original))
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(read_record(s.path).source, str(original))
        self.assertEqual(read_record(s.path).project.settings.project_name, 'Edited')

    def test_media_paths_keep_original_location(self):
        original = self.root / 'projects' / 'original.bdproj'
        self.project.films[0].video_base = '../media/movie.m2ts'
        self.project.settings.output_path = '../output'
        s = self.session()
        s.save(self.project, str(original))
        restored = read_record(s.path).project
        self.assertEqual(Path(restored.films[0].video_base), self.root / 'media/movie.m2ts')
        self.assertEqual(Path(restored.settings.output_path), self.root / 'output')

    def test_absolute_media_path_unchanged(self):
        self.project.films[0].video_base = str(self.root / 'media' / 'movie.m2ts')
        s = self.session()
        s.save(self.project)
        self.assertEqual(Path(read_record(s.path).project.films[0].video_base), Path(self.project.films[0].video_base))

    def test_latest_snapshot_replaces_prior(self):
        s = self.session()
        s.save(self.project)
        self.project.settings.project_name = 'Latest'
        s.save(self.project)
        self.assertEqual(len(list(self.dir.glob('*.json'))), 1)
        self.assertEqual(read_record(s.path).project.settings.project_name, 'Latest')

    def test_failed_write_keeps_previous_snapshot(self):
        s = self.session()
        s.save(self.project)
        before = s.path.read_bytes()
        self.project.settings.project_name = 'New edit'
        with patch('core.atomic_json.os.replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                s.save(self.project)
        self.assertEqual(s.path.read_bytes(), before)

    def test_failed_first_write_leaves_no_snapshot(self):
        s = self.session()
        with patch('core.atomic_json.os.fsync', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                s.save(self.project)
        self.assertFalse(s.path.exists())

    def test_active_sessions_not_offered(self):
        s = self.session()
        s.save(self.project)
        self.assertEqual(scan_recoveries(self.dir), ([], []))
        s.release()
        self.assertEqual([r.path for r in scan_recoveries(self.dir)[0]], [s.path])

    def test_only_one_process_can_claim(self):
        s = self.session()
        s.save(self.project)
        rival = self.session(s.path)
        self.assertFalse(rival.acquire())
        s.release()
        self.assertTrue(rival.acquire())
        self.assertFalse(s.acquire())

    def test_clean_close_removes_only_owned_snapshot(self):
        a, b = self.session(), self.session()
        a.save(self.project)
        b.save(self.project)
        a.finish()
        self.assertFalse(a.path.exists())
        self.assertTrue(b.path.exists())

    def test_corrupt_snapshot_is_not_deleted(self):
        s = self.session()
        s.save(self.project)
        s.release()
        s.path.write_text('{invalid', encoding='utf-8')
        self.assertEqual(scan_recoveries(self.dir), ([], [s.path]))
        self.assertTrue(s.path.exists())

    def test_unsupported_schema_is_not_deleted(self):
        s = self.session()
        s.save(self.project)
        s.release()
        data = json.loads(s.path.read_text(encoding='utf-8'))
        data['recovery_schema'] = 99
        s.path.write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual(scan_recoveries(self.dir), ([], [s.path]))
        self.assertTrue(s.path.exists())

    def test_multiple_sessions_sorted_newest_first(self):
        a, b = self.session(), self.session()
        for session, date in ((a, '2026-11-24T00:00:00+00:00'), (b, '2026-11-25T00:00:00+00:00')):
            session.save(self.project)
            session.release()
            data = json.loads(session.path.read_text(encoding='utf-8'))
            data['saved_at'] = date
            session.path.write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual([r.path for r in scan_recoveries(self.dir)[0]], [b.path, a.path])

    def test_recovered_project_can_save_separately(self):
        original = self.root / 'original.bdproj'
        self.project.save_to_file(str(original))
        self.project.settings.project_name = 'Recovered'
        s = self.session()
        s.save(self.project, original)
        recovered = self.root / 'recovered.bdproj'
        read_record(s.path).project.save_to_file(str(recovered))
        s.finish()
        self.assertEqual(load_disc_project(str(recovered)).settings.project_name, 'Recovered')
        self.assertNotEqual(load_disc_project(str(original)).settings.project_name, 'Recovered')

    def test_abrupt_process_exit_releases_lock_and_keeps_snapshot(self):
        code = ('import os, sys; from core.recovery import RecoverySession; '
                'from core.disc_edit import starter_project; '
                's=RecoverySession(sys.argv[1]); s.save(starter_project()); os._exit(17)')
        result = subprocess.run([sys.executable, '-c', code, str(self.dir)], timeout=15)
        self.assertEqual(result.returncode, 17)
        records, invalid = scan_recoveries(self.dir)
        self.assertEqual(len(records), 1)
        self.assertEqual(invalid, [])

    def test_failed_cleanup_releases_lock(self):
        s = self.session()
        s.save(self.project)
        with patch('core.recovery.Path.unlink', side_effect=OSError('permission denied')):
            with self.assertRaises(OSError):
                s.finish()
        self.assertTrue(s.path.exists())
        self.assertEqual(len(scan_recoveries(self.dir)[0]), 1)


if __name__ == '__main__':
    unittest.main()
