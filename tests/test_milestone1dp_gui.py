# Local Milestone 1D+ (GPL-3.0). Qt tests for macOS; no optical media operations.
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ['OPENBDAUTH_FAKE_BURNER']='1'
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from core.disc_edit import starter_project
from core.professional_media import inspect_streams
from gui.node_editor.controller import GraphController
from gui.studio.importer import FilmImporter
app=QApplication.instance() or QApplication([])

class ImportTests(unittest.TestCase):
    def setUp(self):
        self.ctrl=GraphController(starter_project('en'))
        self.imp=FilmImporter(self.ctrl,lambda:'eng')
        self.film=self.ctrl.project.films[0].id
        self.reports=[]
        self.imp.media_report.connect(self.reports.append)
    def test_aac_blocked_without_mutation(self):
        self.imp.inspect_media=lambda path,profile,kind,**kw: inspect_streams(path,[dict(codec_type='audio',codec_name='aac',sample_rate='44100',channels=2)],profile,kind)
        before=self.ctrl.project.to_dict()
        self.imp.add_audio(self.film,'bad.aac')
        self.assertEqual(self.ctrl.project.to_dict(),before)
        self.assertTrue(self.reports[0].blocked)
    def test_valid_wav_original_path(self):
        self.imp.inspect_media=lambda path,profile,kind,**kw: inspect_streams(path,[dict(codec_type='audio',codec_name='pcm_s24le',sample_rate='96000',channels=2)],profile,kind)
        with patch('core.media_import.prepare_audio_file') as convert:
            self.imp.add_audio(self.film,'master.wav')
            convert.assert_not_called()
        self.assertEqual(self.ctrl.project.film(self.film).audio_tracks[-1].path,'master.wav')
    def test_invalid_drop_no_empty_film(self):
        self.imp.inspect_media=lambda path,profile,kind,**kw: inspect_streams(path,[dict(codec_type='video',codec_name='hevc')],profile,kind)
        before=self.ctrl.project.to_dict()
        self.assertIsNone(self.imp.import_files(None,['bad.hevc']))
        self.assertEqual(self.ctrl.project.to_dict(),before)
    def test_profile_selection_undo(self):
        self.ctrl.execute('Change authoring profile',lambda p:setattr(p,'authoring_profile','uhd'))
        self.assertEqual(self.ctrl.project.authoring_profile,'uhd')
        self.ctrl.undo_stack.undo()
        self.assertEqual(self.ctrl.project.authoring_profile,'bd-hd')
if __name__=='__main__': unittest.main()
