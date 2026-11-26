# Modified 2026-11-25 for local Milestone 1 (GPL-3.0).
"""Local milestone 1 regression tests; no Qt or physical media needed."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.atomic_json import write_json_atomic
from core.disc_model import DiscProject, load_disc_project
from core.project_state import ProjectState
from modules.burn.checks import check_burn, has_errors
from modules.burn.fake import used_bd_re
from modules.burn.iso_info import IsoInfo, BD25_BYTES, BD50_BYTES
from modules.burn.macos import parse_media_status
from modules.burn.model import Drive, SECTOR


class AtomicProjectSave(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / 'project.bdproj'

    def test_disc_roundtrip_unicode(self):
        project = DiscProject()
        project.settings.project_name = 'Nhạc Việt – đĩa thử'
        project.save_to_file(str(self.path))
        self.assertEqual(load_disc_project(str(self.path)), project)
        self.assertIn('Nhạc Việt', self.path.read_text(encoding='utf-8'))
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_legacy_roundtrip(self):
        project = ProjectState()
        project.project_name = 'Hòa nhạc'
        project.save_to_file(str(self.path))
        loaded = ProjectState()
        loaded.load_from_file(str(self.path))
        self.assertEqual(loaded.project_name, project.project_name)

    def test_serialization_error_preserves_existing(self):
        write_json_atomic(self.path, {'old': True})
        original = self.path.read_bytes()
        with self.assertRaises(TypeError):
            write_json_atomic(self.path, {'partial': 1, 'bad': object()})
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_failed_flush_preserves_existing(self):
        write_json_atomic(self.path, {'old': True})
        with patch('core.atomic_json.os.fsync', side_effect=OSError('disk error')):
            with self.assertRaises(OSError):
                write_json_atomic(self.path, {'new': True})
        self.assertEqual(json.loads(self.path.read_bytes()), {'old': True})
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_failed_replace_preserves_existing(self):
        write_json_atomic(self.path, {'old': True})
        with patch('core.atomic_json.os.replace', side_effect=OSError('disk error')):
            with self.assertRaises(OSError):
                write_json_atomic(self.path, {'new': True})
        self.assertEqual(json.loads(self.path.read_bytes()), {'old': True})
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_failed_first_save_does_not_create_partial_project(self):
        with self.assertRaises(TypeError):
            write_json_atomic(self.path, {'bad': object()})
        self.assertEqual(list(self.root.iterdir()), [])

    @unittest.skipIf(os.name == 'nt', 'POSIX permissions')
    def test_preserves_mode_on_success(self):
        write_json_atomic(self.path, {'old': True})
        self.path.chmod(0o640)
        write_json_atomic(self.path, {'new': True})
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o640)
        self.assertEqual(json.loads(self.path.read_bytes()), {'new': True})

    @unittest.skipIf(os.name == 'nt', 'symlinks may require privileges')
    def test_symlink_still_points_to_target(self):
        link = self.root / 'alias.bdproj'
        write_json_atomic(self.path, {'old': True})
        link.symlink_to(self.path)
        write_json_atomic(link, {'new': True})
        self.assertTrue(link.is_symlink())
        self.assertEqual(json.loads(self.path.read_bytes()), {'new': True})


class DualLayerPreflight(unittest.TestCase):
    def setUp(self):
        self.drive = Drive('1', 'Simulated BD writer', can_write_bd=True)

    def issues(self, size, media):
        return check_burn(IsoInfo('example.iso', size, has_bdmv=True), self.drive, media)

    def test_50gb_rewritable_exact_capacity(self):
        issues = self.issues(BD50_BYTES, used_bd_re(50))
        self.assertFalse(has_errors(issues))
        self.assertIn('burn_warn_erase', [i.key for i in issues])

    def test_50gb_rewritable_one_sector_too_large(self):
        self.assertTrue(has_errors(self.issues(BD50_BYTES + SECTOR, used_bd_re(50))))

    def test_50gb_iso_rejected_on_25gb(self):
        self.assertTrue(has_errors(self.issues(BD50_BYTES, used_bd_re())))

    def test_25gb_boundary(self):
        self.assertFalse(has_errors(self.issues(BD25_BYTES, used_bd_re())))
        self.assertTrue(has_errors(self.issues(BD25_BYTES + SECTOR, used_bd_re())))

    def test_macos_synthetic_dual_layer_status(self):
        # Constructed fixture, NOT an actual CU-BD5 capture.
        xml = '''<statusdoc><deviceStatus><mediaIsPresent/><mediaInfo>
        <mediaClass value="BD"/><mediaType value="BD-RE"/>
        <usedSpace blockCount="24438784"/><freeSpace blockCount="0"/>
        <overwritableSpace blockCount="24438784"/><erasable/><overwritable/>
        <burnSpeedList><burnSpeed value="8992" dvdXFactor="2x"/></burnSpeedList>
        </mediaInfo></deviceStatus></statusdoc>'''
        media = parse_media_status(xml)
        self.assertEqual(media.capacity_bytes, BD50_BYTES)
        self.assertEqual(media.speeds, ['2x'])
        self.assertTrue(media.needs_erase)
        self.assertFalse(has_errors(self.issues(BD50_BYTES, media)))


if __name__ == '__main__':
    unittest.main()
