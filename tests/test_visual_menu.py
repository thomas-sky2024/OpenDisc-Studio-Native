import unittest,tempfile,zipfile,copy
from pathlib import Path
from core.disc_edit import starter_project
from core.disc_model import FilmNode,Chapter,Track,DiscProject
from core.visual_menu import *
from core.pptx_menu import read_layout,import_layout
from modules.sim_disc import build_simulation_disc
from modules.bdsim.disc import load_disc
from modules.bdsim.player import Player,STATE_FILM,STATE_MENU

class Tests(unittest.TestCase):
 def setUp(self):
    self.p=starter_project('en');self.p.films[0].video_base='test.264';self.p.films[0].fps=24
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
 def test_roundtrip(self):
    old=self.p.to_dict();f=self.root/'menu.json';save_document(self.p,f);apply_document(self.p,read_document(f));self.assertEqual(old,self.p.to_dict())
 def test_no_bdj_fallback(self):
    d=document(self.p);d['engine']='bdj';old=self.p.to_dict()
    with self.assertRaisesRegex(ValueError,'BD-J'):apply_document(self.p,d)
    self.assertEqual(old,self.p.to_dict())
 def test_no_animation_fallback(self):
    d=document(self.p);d['timeline']=[{}]
    with self.assertRaisesRegex(ValueError,'preview-only'):apply_document(self.p,d)
 def test_bad_target(self):
    d=document(self.p);d['pages'][0]['buttons'][0]['target']='missing';old=self.p.to_dict()
    with self.assertRaises(ValueError):apply_document(self.p,d)
    self.assertEqual(old,self.p.to_dict())
 def test_invalid_geometry(self):
    d=document(self.p);d['pages'][0]['buttons'][0]['position']=[1920,0]
    with self.assertRaises(ValueError):apply_document(self.p,d)
 def test_invalid_state(self):
    d=document(self.p);d['pages'][0]['button_style']['opacity_selected']=101
    with self.assertRaises(ValueError):apply_document(self.p,d)
 def test_unknown_fields(self):
    d=document(self.p);d['pages'][0]['effects']=['fade']
    with self.assertRaises(ValueError):apply_document(self.p,d)
 def test_dpad(self):
    p=self.p;mid=p.main_menu.id;p.films.extend(FilmNode(f'f{i}',name=f'Song {i}',video_base='x.264',fps=24) for i in range(1,13));ids=[f.id for f in p.films]
    pages=smart_menu(p,mid,ids);self.assertEqual(len(pages),3);self.assertEqual([f.end_target for f in p.films],ids[1:]+[mid]);self.assertEqual(len(menu_design.reachable_buttons(p,p.menu(pages[0]))),len(p.menu(pages[0]).buttons))
 def test_wizard_transaction(self):
    self.p.films[0].end_target='missing';old=self.p.to_dict()
    with self.assertRaises(ValueError):smart_menu(self.p,self.p.main_menu.id,[self.p.films[0].id])
    self.assertEqual(old,self.p.to_dict())
 def test_chapters_languages(self):
    f=self.p.films[0];f.chapters=[Chapter('c1','00:00:00.000'),Chapter('c2','00:00:05.000')];f.audio_tracks=[Track('a1','a.wav','eng'),Track('a2','b.ac3','jpn')];f.subtitle_tracks=[Track('s1','s.sup','eng')]
    pages=smart_menu(self.p,self.p.main_menu.id,[f.id]);self.assertGreaterEqual(len(pages),3)
    self.assertIn('chapter',[b.kind for m in self.p.menus for b in m.buttons]);self.assertIn('audio',[b.kind for m in self.p.menus for b in m.buttons])
 def test_popup_roundtrip(self):
    self.p.settings.popup_pilot='floating';self.p.settings.popup_sections=['Audio'];p=DiscProject.from_dict(self.p.to_dict());self.assertEqual(p.settings.popup_sections,['Audio']);self.assertEqual(p.settings.popup_pilot,'floating')
 def test_popup_binary(self):
    f=self.p.films[0];f.audio_tracks=[Track('a1','a.wav','eng'),Track('a2','b.ac3','jpn')];f.subtitle_tracks=[Track('s1','s.sup','eng')];self.p.settings.popup_pilot='floating';self.p.settings.popup_sections=['Audio']
    root=self.root/'disc';build_simulation_disc(self.p,str(root));d=load_disc(str(root));self.assertFalse(d.read_problems);self.assertEqual(d.compositions[1].ui_model,1)
    p=Player(d);p.insert_disc();p.press('ok');self.assertEqual(p.state,STATE_FILM);p.press('popup');self.assertTrue(p.popup_visible);self.assertEqual(len(p.valid_buttons()),2);p.activate_button(2);p.activate_button(2);self.assertEqual(p.regs.psr[1],2)
 def test_popup_preview(self):
    images=popup_preview(self.p,self.p.films[0].id,'floating',[]);self.assertEqual(len(images),1);self.assertEqual(images[0].size,(480,270));self.assertGreater(len(images[0].getcolors(129600)),1)
 def test_timeline(self):
    self.assertEqual(interpolate([[0,0,0,0],[2,100,50,1]],1),(50,25,.5))
    with self.assertRaises(ValueError):interpolate([[0,0,0,0],[0,100,50,1]],1)
 def make_pptx(self,action='title:1',second=False):
    # Minimal XML fixture; independent of Office/python-pptx runtime.
    from core.pptx_menu import P,A,R,REL
    p=self.root/'slides.pptx'
    with zipfile.ZipFile(p,'w') as z:
        z.writestr('ppt/presentation.xml',f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldIdLst><p:sldId r:id="r1"/></p:sldIdLst><p:sldSz cx="1920" cy="1080"/></p:presentation>')
        z.writestr('ppt/_rels/presentation.xml.rels',f'<Relationships xmlns="{REL}"><Relationship Id="r1" Type="{R}/slide" Target="slides/slide1.xml"/></Relationships>')
        z.writestr('ppt/slides/slide1.xml',f'<p:sld xmlns:p="{P}" xmlns:a="{A}"><p:cSld><p:spTree><p:sp><p:nvSpPr><p:cNvPr name="BTN:{action}"/></p:nvSpPr><p:spPr><a:xfrm><a:off x="100" y="300"/><a:ext cx="500" cy="70"/></a:xfrm></p:spPr><p:txBody><a:p><a:r><a:t>Play film</a:t></a:r></a:p></p:txBody></p:sp><p:pic/></p:spTree></p:cSld></p:sld>')
    return p
 def test_pptx(self):
    p=self.make_pptx();r=read_layout(p);self.assertEqual(r[0]['buttons'][0][2],[100,300]);ids,skipped=import_layout(self.p,self.p.main_menu.id,p);self.assertEqual(skipped,1);self.assertEqual(self.p.menu(ids[0]).buttons[0].target,self.p.films[0].id)
 def test_pptx_bad_target(self):
    p=self.make_pptx('title:9');old=self.p.to_dict()
    with self.assertRaises(ValueError):import_layout(self.p,self.p.main_menu.id,p)
    self.assertEqual(old,self.p.to_dict())
 def test_pptx_unsupported(self):
    with self.assertRaises(ValueError):read_layout(self.make_pptx('javascript:1'))
 def test_report(self):
    self.assertIn('BD-J: NOT IMPLEMENTED',engine_report(self.p))
if __name__=='__main__':unittest.main()
