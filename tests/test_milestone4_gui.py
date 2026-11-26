"""Run on the Mac with PySide6 installed; no physical burning."""
import os, tempfile, wave, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from gui.studio.audio_cd_dialog import AudioCDDialog
from modules.audio_cd import CDProject, Track, SAMPLES

class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.wav=Path(self.temp.name)/'t.wav'
        with wave.open(str(self.wav),'wb') as w:w.setparams((2,2,44100,300*SAMPLES,'NONE','not compressed'));w.writeframes(bytes(300*SAMPLES*4))
        self.dialog=AudioCDDialog();self.addCleanup(self.dialog.deleteLater)
    def test_populate_validate(self):
        self.dialog.populate(CDProject(title='Album',tracks=[Track(str(self.wav),'Track 1')]))
        self.assertTrue(self.dialog.validate());self.assertIn('00:04:00',self.dialog.status.text());self.assertFalse(self.dialog.dirty)
    def test_order(self):
        self.dialog.populate(CDProject(tracks=[Track(str(self.wav),'A'),Track(str(self.wav),'B')]))
        self.dialog.table.selectRow(1);self.dialog.move(-1);self.assertEqual([t.title for t in self.dialog.project().tracks],['B','A']);self.assertTrue(self.dialog.dirty)
    def test_invalid_range(self):
        self.dialog.populate(CDProject(tracks=[Track(str(self.wav),'A',start=5)]));self.assertFalse(self.dialog.validate());self.assertIn('not CD-sector aligned',self.dialog.log.toPlainText())
    def test_waveform_display(self):
        self.dialog.wave.set_data([[-1,1,-2,2]]);self.assertEqual(len(self.dialog.wave.data),1)
if __name__=='__main__':unittest.main()
