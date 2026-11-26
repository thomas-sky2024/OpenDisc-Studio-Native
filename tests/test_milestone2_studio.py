"""M2B–I partial release tests; no physical media or Qt needed."""
import unittest, tempfile, hashlib
from pathlib import Path
from copy import deepcopy
from core import studio_pro as pro, menu_layout, menu_design
from core.disc_edit import starter_project, add_nav_button, add_menu
from core.disc_model import DiscProject, Chapter, Background
from core.disc_adapter import preview_menu_specs
from modules.menu_author import button_state_image, render_background_video, generate_menu_subclip
from core.media_preflight import scan_project

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.p=starter_project(); self.m=self.p.main_menu; self.f=self.p.films[0]
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
    def file(self,name,data):
        path=Path(self.tmp.name)/name; path.write_bytes(data); return path
    def test_fit_keeps_geometry(self):
        a=self.m.buttons[0]; a.position=[-20,-10]; a.size=[300,70]
        b=add_nav_button(self.p,self.m.id,'B',self.f.id); b.position=[20,90]; b.size=[300,70]
        positions=pro.safe_positions(self.m,[a.id,b.id]); self.assertEqual(positions[a.id],(96,54)); self.assertEqual(positions[b.id],(136,154)); self.assertEqual(a.position,[-20,-10])
    def test_fit_right_bottom(self):
        a=self.m.buttons[0]; a.position=[1800,1000]; a.size=[100,100]
        self.assertEqual(pro.safe_positions(self.m,[a.id])[a.id],(1724,926))
    def test_center(self):
        a=self.m.buttons[0]; a.size=[400,80]
        self.assertEqual(pro.safe_positions(self.m,[a.id],'center')[a.id],(760,500))
    def test_oversize(self):
        a=self.m.buttons[0]; a.size=[1800,80]
        with self.assertRaises(ValueError): pro.safe_positions(self.m,[a.id])
    def test_grid(self):
        self.assertEqual(pro.grid_snap(25),-1); self.assertIsNone(pro.grid_snap(12)); self.assertEqual(pro.grid_snap(41),7)
    def test_grid_layout_inside_safe(self):
        for i in range(20): add_nav_button(self.p,self.m.id,str(i),self.f.id)
        targets=[b.target for b in self.m.buttons]; pro.apply_preset(self.p,self.m.id,'Concert Amber','grid')
        self.assertEqual(targets,[b.target for b in self.m.buttons])
        boxes=[menu_layout.button_box(self.m,b) for b in self.m.buttons]
        for x,y,w,h in boxes: self.assertTrue(96<=x and 54<=y and x+w<=1824 and y+h<=1026)
        for i,(x,y,w,h) in enumerate(boxes):
            for xx,yy,ww,hh in boxes[i+1:]: self.assertFalse(x<xx+ww and xx<x+w and y<yy+hh and yy<y+h)
    def test_reject_too_many_before_change(self):
        for i in range(11): add_nav_button(self.p,self.m.id,str(i),self.f.id)
        before=self.p.to_dict()
        with self.assertRaises(ValueError): pro.apply_preset(self.p,self.m.id,'Cinema Gold','column')
        self.assertEqual(before,self.p.to_dict())
    def test_preset_roundtrip_and_preview(self):
        pro.apply_preset(self.p,self.m.id,'Minimal White','column')
        p=DiscProject.from_dict(self.p.to_dict()); spec=preview_menu_specs(p,p.main_menu)[0]
        self.assertEqual(spec.text_colors.text_font,'noto'); self.assertEqual(spec.text_colors.text_size,38)
        self.assertEqual(spec.text_colors.text_align,'left')
        normal=button_state_image(spec,spec.width,spec.height,'normal')
        selected=button_state_image(spec,spec.width,spec.height,'selected')
        self.assertNotEqual(normal.tobytes(),selected.tobytes()); self.assertIsNotNone(normal.getbbox())
    def test_default_style_fields_omitted(self):
        self.assertNotIn('text_font',self.p.to_dict()['menus'][0]['button_style'])
    def test_song_parse(self):
        self.assertEqual(pro.parse_song_list('00:00:00.000\tMở đầu\n00:02:01.500\tB'),[(0,'Mở đầu'),(121.5,'B')])
    def test_song_invalid(self):
        for data in ('', '00:00:00 A','00:61:00\tA','00:00:00\tA\n00:00:00\tB','00:03:00\tA\n00:02:00\tB'):
            with self.subTest(data=data), self.assertRaises(ValueError): pro.parse_song_list(data)
    def test_song_menu_pages(self):
        self.f.chapters=[]
        data='\n'.join(f'00:00:{i:02d}.000\tSong {i}' for i in range(13)); pages=pro.create_song_menus(self.p,self.m.id,self.f.id,data)
        self.assertEqual(len(pages),3); self.assertEqual(len(self.f.chapters),13)
        self.assertEqual(sum(b.kind=='chapter' for mid in pages for b in self.p.menu(mid).buttons),13)
        self.assertEqual([b.target for b in self.m.buttons if b.label=='Song Selection'],pages[:1])
        self.assertTrue(all(len(menu_design.reachable_buttons(self.p,self.p.menu(mid)))==len(self.p.menu(mid).buttons) for mid in pages))
    def test_existing_chapter_id_preserved(self):
        self.f.chapters=[Chapter('original','00:00:00.000')]
        pro.create_song_menus(self.p,self.m.id,self.f.id,'00:00:00.000\tSong'); self.assertEqual(self.f.chapters[0].id,'original')
    def test_existing_chapter_times_not_overwritten(self):
        self.f.chapters=[Chapter('original','00:01:00.000')]; before=deepcopy(self.p.to_dict())
        with self.assertRaises(ValueError): pro.create_song_menus(self.p,self.m.id,self.f.id,'00:00:00.000\tSong')
        self.assertEqual(self.p.to_dict(),before)
    def test_navigation_report(self):
        b=add_nav_button(self.p,self.m.id,'Lost'); b.position=[0,0]; self.m.buttons[0].position=[0,0]
        before=self.p.to_dict(); text=pro.navigation_report(self.p,self.m)
        self.assertIn('MISSING TARGET',text); self.assertIn('OUTSIDE TITLE SAFE',text); self.assertIn('OVERLAP',text); self.assertEqual(before,self.p.to_dict())
    def test_motion_report(self):
        self.m.background=Background(video='x.mp4'); self.assertIn('unsupported container',pro.motion_report(self.p,self.m))
        self.m.background.video='x.264'; self.assertIn('raw AVC',pro.motion_report(self.p,self.m))
    def test_motion_gate_rejects_mp4(self):
        path=self.file('menu.mp4',b'fixture'); self.m.background.video=str(path)
        findings=scan_project(self.p,probe_fn=lambda _: [dict(codec_type='video',codec_name='h264')])
        self.assertIn('motion_avc',[f.code for f in findings if f.level=='error'])
        with self.assertRaises(ValueError): render_background_video(None,'unused','unused',bg_video_path=str(path))
    def test_svg_allow_static(self):
        data=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080"><rect width="1920" height="1080" fill="#111111"/></svg>'
        path=self.file('design.svg',data); self.assertEqual(pro.safe_svg_bytes(path),data)
    def test_svg_reject_active_external(self):
        for text in ('<!DOCTYPE svg><svg/>','<svg><script/></svg>','<svg><image href="file:///etc/passwd"/></svg>','<svg><rect fill="url(https://example.com/a)"/></svg>','<svg onload="x"/>','<svg><use href="#x"/></svg>'):
            with self.subTest(text=text), self.assertRaises(ValueError): pro.safe_svg_bytes(self.file('bad.svg',text.encode()))
    def test_igs_export_preset(self):
        pro.apply_preset(self.p,self.m.id,'Concert Amber','column'); specs=preview_menu_specs(self.p,self.m)
        m2ts=Path(self.tmp.name)/'menu.m2ts'; clpi=Path(self.tmp.name)/'menu.clpi'
        self.assertTrue(generate_menu_subclip(output_m2ts_path=str(m2ts),output_clpi_path=str(clpi),button_specs=specs))
        self.assertEqual(m2ts.stat().st_size%192,0); self.assertTrue(m2ts.stat().st_size>0); self.assertTrue(clpi.read_bytes().startswith(b'HDMV'))

if __name__=='__main__': unittest.main()
