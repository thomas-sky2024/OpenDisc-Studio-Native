"""Run on a Qt-enabled Mac; offscreen, no disc operations."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ['OPENBDAUTH_FAKE_BURNER']='1'
import tempfile, unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PIL import Image
from core.disc_edit import starter_project
from gui.node_editor.controller import GraphController
from gui.studio.object_manager import ObjectManager
from gui.studio.pro_tools import import_art

app=QApplication.instance() or QApplication([])

class StudioGuiTests(unittest.TestCase):
    def test_fit_and_undo(self):
        controller=GraphController(starter_project()); menu=controller.project.main_menu
        mid=menu.id; bid=menu.buttons[0].id; menu.buttons[0].position=[0,0]
        panel=ObjectManager(controller); panel.load_menu(controller.project,menu)
        controller.select_buttons(mid,[bid]); panel.pro_tools.align('fit')
        self.assertEqual(controller.project.menu(mid).button(bid).position,[96,54])
        controller.undo_stack.undo(); self.assertEqual(controller.project.menu(mid).button(bid).position,[0,0]); panel.close()
    def test_svg_raster_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'art.svg'; dest=Path(d)/'bg.png'
            src.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 9"><rect width="16" height="9" fill="red"/></svg>')
            original=src.read_bytes(); import_art(src,dest)
            with Image.open(dest) as im: self.assertEqual(im.size,(1920,1080)); self.assertEqual(im.convert('RGB').getpixel((960,540)),(255,0,0))
            with self.assertRaises(ValueError): import_art(src,dest)
            self.assertEqual(src.read_bytes(),original)
    def test_psd_composite(self):
        import struct
        # Minimal uncompressed RGB PSD composite (2x1); no editable layers.
        psd=b'8BPS'+struct.pack('>H',1)+b'\0'*6+struct.pack('>HIIHH',3,1,2,8,3)+b'\0'*12+b'\0\0'+bytes([255,255,0,0,0,0])
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'art.psd'; dest=Path(d)/'bg.png'; src.write_bytes(psd)
            import_art(src,dest)
            with Image.open(dest) as im: self.assertEqual(im.size,(1920,1080))
            self.assertEqual(src.read_bytes(),psd)
    def test_motion_dialog_constructs(self):
        from gui.studio.motion_preview import MotionPreview
        dialog=MotionPreview('unused.264',30); self.assertEqual(dialog.slider.maximum(),29999); dialog.reject()

if __name__=='__main__': unittest.main()
