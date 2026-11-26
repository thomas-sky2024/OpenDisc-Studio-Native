"""Qt integration; run on the Mac; no physical drive."""
import os,unittest
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ['OPENBDAUTH_FAKE_BURNER']='1'
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from core.disc_edit import starter_project
from core.disc_model import FilmNode
from gui.node_editor.controller import GraphController
from gui.studio.object_manager import ObjectManager
app=QApplication.instance() or QApplication([])
class Tests(unittest.TestCase):
 def setUp(self):
    p=starter_project();p.films.append(FilmNode('second',name='Second'))
    self.c=GraphController(p);self.panel=ObjectManager(self.c);self.panel.load_menu(p,p.main_menu);self.addCleanup(self.panel.close)
 def test_playlist_undo(self):
    with patch('gui.studio.pro_tools.QInputDialog.getText',return_value=('2,1',True)),patch('gui.studio.pro_tools.QInputDialog.getItem',return_value=('Play All / from selected',True)):
        self.panel.pro_tools.playlist()
    self.assertEqual(self.c.project.film('second').end_target,self.c.project.films[0].id)
    self.c.undo_stack.undo();self.assertIsNone(self.c.project.film('second').end_target)
 def test_popup_undo(self):
    with patch('gui.studio.pro_tools.QInputDialog.getItem',return_value=('side',True)):
        self.panel.pro_tools.popup_settings()
    self.assertEqual(self.c.project.settings.popup_pilot,'side');self.c.undo_stack.undo();self.assertEqual(self.c.project.settings.popup_pilot,'off')
if __name__=='__main__':unittest.main()
