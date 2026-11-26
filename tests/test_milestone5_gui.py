"""Qt smoke checks; use temporary QSettings, no physical burner."""
import os,tempfile,unittest
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ.setdefault('OPENBDAUTH_FAKE_BURNER','1')
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from gui.studio import preferences
from gui.theme import apply_studio_theme

class GUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.ini=QSettings(self.tmp.name+'/settings.ini',QSettings.Format.IniFormat)
        p=patch.object(preferences,'settings',return_value=self.ini);p.start();self.addCleanup(p.stop)
    def test_preferences(self):
        d=preferences.PreferencesDialog();d.dest.setText(self.tmp.name);d.theme.setCurrentIndex(d.theme.findData('classic'));d.cache.setChecked(False);d.accept();self.assertEqual(preferences.appearance(),'classic');self.assertEqual(preferences.output_parent(),self.tmp.name);self.assertFalse(preferences.cache_enabled());d.deleteLater()
    def test_dark_theme(self):
        apply_studio_theme(self.app,'graphite');self.assertIn('#8ABEFF',self.app.styleSheet());self.assertIn('checkmark-m5.svg',self.app.styleSheet());apply_studio_theme(self.app,'classic');self.assertIn('#FBBF24',self.app.styleSheet())
    def test_inspect_thread(self):
        from gui.studio.inspect_worker import InspectDialog
        d=InspectDialog(self.tmp.name+'/missing.264','bd-hd','video');report=d.inspect();self.assertIsNotNone(report);self.assertTrue(report.blocked);self.assertTrue(d.worker.isFinished());d.deleteLater()
    def test_mastering_output(self):
        from gui.studio.audio_cd_dialog import AudioCDDialog
        self.ini.setValue('m5/output_parent',self.tmp.name);d=AudioCDDialog();self.assertEqual(d.dest.text(),self.tmp.name);d.deleteLater()
if __name__=='__main__':unittest.main()
