import unittest,tempfile,shutil,json,copy
from pathlib import Path
from PIL import Image,ImageChops
from core.script_menu import ROOT,manifest,context,expand,build,local,resolve_actions
from core.disc_edit import starter_project
from core.disc_model import Track,FilmNode,load_disc_project
from modules.sim_disc import build_simulation_disc
from modules.bdsim.disc import load_disc
from modules.bdsim.player import Player,STATE_FILM
from core.media_paths import media_refs

class ScriptTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name);self.src=self.path/'source';shutil.copytree(ROOT/'script_menu/templates/concert',self.src)
    self.p=starter_project('en');self.p.films[0].video_base=str(self.path/'film.264');self.p.films[0].fps=24
 def test_schema(self):self.assertEqual(manifest(self.src)['main'],'main')
 def test_bdj_blocked(self):
    p=self.src/'disc.yaml';p.write_text(p.read_text().replace('engine: hdmv','engine: bdj'));self.assertRaisesRegex(ValueError,'BD-J',manifest,self.src)
 def test_duplicate_yaml(self):
    p=self.src/'disc.yaml';p.write_text(p.read_text()+'\nversion: 1\n');self.assertRaisesRegex(ValueError,'Duplicate',manifest,self.src)
 def test_alias_yaml(self):
    p=self.src/'disc.yaml';p.write_text(p.read_text()+'\nfoo: &a hello\n');self.assertRaisesRegex(ValueError,'aliases',manifest,self.src)
 def test_asset_outside(self):
    f=self.path/'outside.png';f.write_bytes(b'x');self.assertRaises(ValueError,local,self.src,'../outside.png');(self.src/'link.png').symlink_to(f);self.assertRaises(ValueError,local,self.src,'link.png')
 def test_pagination(self):
    self.p.films.extend(FilmNode(f'f{i}',name=f'Song {i}') for i in range(12));result=expand([{'id':'songs','each':'songs','per_page':6,'file':'songs.html'}],context(self.p));self.assertEqual([d['id'] for d,v in result],['songs','songs-2','songs-3']);self.assertEqual(result[2][1]['previous'],'songs-2');self.assertEqual(len(result[2][1]['songs']),1)
 def test_named_actions(self):
    pages=[{'buttons':[{'action':'@play'}]}];resolve_actions(pages,{'play':'title:film'});self.assertEqual(pages[0]['buttons'][0]['action'],'title:film')
 def test_no_overwrite(self):self.assertRaises(ValueError,build,self.src,self.p,self.path)
 def test_html_and_popup_binary(self):
    f=self.p.films[0];f.audio_tracks=[Track('a1','a.wav','eng'),Track('a2','b.ac3','jpn')];yaml=self.src/'disc.yaml';yaml.write_text(yaml.read_text()+'\npopup:\n  - id: root\n    file: popup.html\n');old=self.p.to_dict();out=self.path/'build'
    report=build(self.src,self.p,out,True);self.assertTrue(report['simulation']['ok']);self.assertTrue((out/'menu-model.json').is_file());self.assertTrue((out/'menus/main/hdmv-preview.png').is_file());self.assertEqual(report['simulation']['titles_reached'],[1]);self.assertEqual(old,self.p.to_dict());project=load_disc_project(str(out/'compiled.bdproj'));self.assertEqual(project.settings.popup_pilot,'script');self.assertEqual(project.films[0].audio_tracks[1].id,'a2')
    b=project.main_menu.buttons[0];self.assertTrue(all(Path(v).is_file() for v in b.state_images.values()));self.assertIn('script_popup',{r.kind for r in media_refs(project)})
    with Image.open(b.state_images['normal']) as a,Image.open(b.state_images['selected']) as s,Image.open(b.state_images['activated']) as t:
        self.assertIsNotNone(ImageChops.difference(a.convert('RGB'),s.convert('RGB')).getbbox());self.assertIsNotNone(ImageChops.difference(s.convert('RGB'),t.convert('RGB')).getbbox())
    discpath=self.path/'disc';build_simulation_disc(project,str(discpath));disc=load_disc(str(discpath));self.assertFalse(disc.read_problems);pl=Player(disc);pl.insert_disc();pl.press('ok');self.assertEqual(pl.state,STATE_FILM);pl.press('popup');self.assertTrue(pl.popup_visible);pl.activate_button(3);self.assertEqual(pl.regs.psr[1],2);pl.activate_button(1);self.assertFalse(pl.popup_visible)
 def test_reject_script_and_no_publish(self):
    p=self.src/'main.html';p.write_text(p.read_text()+'<script>alert(1)</script>');out=self.path/'out';self.assertRaisesRegex(ValueError,'Unsupported HTML',build,self.src,self.p,out);self.assertFalse(out.exists());self.assertFalse(list(self.path.glob('.opendisc-s-*')))
 def test_reject_external_asset(self):
    p=self.src/'main.html';p.write_text(p.read_text()+'<img src="https://example.com/a.png">');self.assertRaisesRegex(ValueError,'relative local',build,self.src,self.p,self.path/'out')
 def test_reject_animation(self):
    p=self.src/'main.html';p.write_text(p.read_text()+'<style>button{transition: all 1s}</style>');self.assertRaisesRegex(Exception,'transitions',build,self.src,self.p,self.path/'out')
 def test_bad_action(self):
    p=self.src/'main.html';p.write_text(p.read_text().replace('title:{{ titles[0].id }}','title:missing'));self.assertRaisesRegex(ValueError,'Unknown|unknown',build,self.src,self.p,self.path/'out')
if __name__=='__main__':unittest.main()
