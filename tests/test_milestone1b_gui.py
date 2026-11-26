# Modified 2026-11-25 for local Milestone 1B (GPL-3.0).
"""Qt integration tests: run on a Mac with PySide6 installed; no real burner."""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['OPENBDAUTH_FAKE_BURNER'] = '1'
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QInputDialog, QFileDialog, QMessageBox
from core.disc_edit import starter_project
from core.recovery import RecoverySession, read_record
from gui.studio.main_window import StudioWindow

app = QApplication.instance() or QApplication([])


class RecoveryGuiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.win = StudioWindow(persist_layout=False)
        self.win._persist_layout = True  # enable recovery without restoring real user settings
        self.win._recovery_dir = self.root / 'recovery'

    def tearDown(self):
        self.win._recovery_timer.stop()
        self.win._persist_layout = False
        with patch.object(self.win, '_confirm_discard', return_value=True):
            self.win.close()
        self.win.deleteLater()
        app.processEvents()
        self.tmp.cleanup()

    def edit(self):
        self.win.controller.execute('Test change', lambda p: setattr(p.settings, 'project_name', 'M1B test'))

    def test_dirty_autosave_then_manual_save_clears_snapshot(self):
        self.win.autosave_tick()
        self.assertIsNone(self.win._recovery_session)
        self.edit()
        self.win.autosave_tick()
        session = self.win._recovery_session
        self.assertEqual(read_record(session.path).project.settings.project_name, 'M1B test')
        self.assertFalse(self.win.controller.undo_stack.isClean())
        self.assertTrue(self.win._write(str(self.root / 'saved.bdproj')))
        self.assertFalse(session.path.exists())

    def test_undo_to_clean_clears_snapshot(self):
        self.edit()
        self.win.autosave_tick()
        path = self.win._recovery_session.path
        self.win.controller.undo_stack.undo()
        self.assertFalse(path.exists())

    def test_recover_marks_dirty_and_save_as_suggests_new_name(self):
        source = self.root / 'original.bdproj'
        project = starter_project('en')
        project.save_to_file(str(source))
        session = RecoverySession(self.win._recovery_dir)
        project.settings.project_name = 'Recovered project'
        session.save(project, source)
        session.release()
        with patch.object(QInputDialog, 'getItem', side_effect=lambda *args: (args[3][0], True)):
            self.win.offer_recovery()
        self.assertIsNone(self.win.current_file)
        self.assertFalse(self.win.controller.undo_stack.isClean())
        self.assertTrue(session.path.exists())
        with patch.object(QFileDialog, 'getSaveFileName', return_value=('', '')) as dlg:
            self.assertFalse(self.win.save_project())
            self.assertTrue(dlg.call_args.args[2].endswith('-recovered.bdproj'))
        self.assertTrue(session.path.exists())

    def test_failed_manual_save_keeps_snapshot(self):
        self.edit()
        self.win.autosave_tick()
        path = self.win._recovery_session.path
        with patch.object(QMessageBox, 'critical'), patch('core.atomic_json.os.replace', side_effect=OSError('failed')):
            self.assertFalse(self.win._write(str(self.root / 'saved.bdproj')))
        self.assertTrue(path.exists())
        self.assertFalse(self.win.controller.undo_stack.isClean())

    def test_interval_can_be_disabled(self):
        self.win.apply_autosave_interval(60)
        self.assertEqual(self.win._recovery_timer.interval(), 60000)
        self.assertTrue(self.win._recovery_timer.isActive())
        self.win.apply_autosave_interval(0)
        self.assertFalse(self.win._recovery_timer.isActive())


if __name__ == '__main__':
    unittest.main()
