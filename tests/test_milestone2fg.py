import unittest,tempfile
from pathlib import Path
from core.disc_edit import starter_project
from core.disc_model import FilmNode,DiscProject
from core.playlist_studio import create_playlist
from core.disc_adapter import build_export_plan
from modules.sim_disc import build_film_mpls,build_simulation_disc
from modules.popup_author import attach_popup,plain_playlist,popup_pages,install_popups
from modules.multi_playitem import build_sequence
from modules.bdsim.disc import read_playlist,load_disc
from modules.bdsim.player import Player,STATE_FILM,STATE_MENU

class Tests(unittest.TestCase):
 def setUp(self):
    self.p=starter_project(); self.p.films[0].video_base='original.264'; self.p.films[0].fps=24
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
 def film(self,n): return build_film_mpls(f'{n:05d}',12,24,[(0x81,'eng'),(0x80,'jpn')],['eng'],[0,5])
 def read(self,raw):
    f=self.root/'test.mpls';f.write_bytes(raw);return read_playlist(str(f),1)
 def tracks(self,n):
    self.p.films.extend(FilmNode(f'f{i}',name=f'Song {i}',video_base=f'{i}.264',fps=24) for i in range(1,n));return [f.id for f in self.p.films]
 def test_chain(self):
    ids=self.tracks(13);pages=create_playlist(self.p,self.p.main_menu.id,ids,'chain');self.assertEqual(len(pages),3)
    self.assertEqual([f.end_target for f in self.p.films],ids[1:]+[self.p.main_menu.id]);self.assertEqual(build_export_plan(self.p).project_state.title_ends[1],2)
 def test_single(self):
    ids=self.tracks(3);create_playlist(self.p,self.p.main_menu.id,ids,'single');self.assertTrue(all(f.end_target==self.p.main_menu.id for f in self.p.films))
 def test_order(self):
    ids=self.tracks(3)[::-1];create_playlist(self.p,self.p.main_menu.id,ids);self.assertEqual(self.p.film(ids[0]).end_target,ids[1])
 def test_duplicate_reject(self):
    ids=self.tracks(2);old=self.p.to_dict()
    with self.assertRaises(ValueError):create_playlist(self.p,self.p.main_menu.id,[ids[0]]*2)
    self.assertEqual(old,self.p.to_dict())
 def test_custom_end_reject(self):
    ids=self.tracks(2);self.p.films[0].end_target=ids[1];old=self.p.to_dict()
    with self.assertRaises(ValueError):create_playlist(self.p,self.p.main_menu.id,ids)
    self.assertEqual(old,self.p.to_dict())
 def test_patch_preserves(self):
    raw=self.film(1);before=self.read(raw);after=self.read(attach_popup(raw,'00022'));self.assertEqual(before.items[0].streams,after.items[0].streams[:-1]);self.assertEqual(before.marks,after.marks);self.assertEqual(after.ig_streams()[0].pid,0x1400);self.assertEqual(after.subpaths[0].clips,['00022']);self.assertEqual(before.duration_sec,after.duration_sec)
 def test_patch_1080i_2997_preserves_streams_marks_and_duration(self):
    raw=build_film_mpls('00001',12,29.97,[(0x80,'eng'),(0x80,'vie')],['vie'],[0,5])
    before=self.read(raw);after=self.read(attach_popup(raw,'00022'))
    self.assertEqual(before.items[0].streams,after.items[0].streams[:-1])
    self.assertEqual(before.marks,after.marks);self.assertEqual(before.duration_sec,after.duration_sec)
    self.assertEqual(after.subpaths[0].clips,['00022'])
 def test_1080i_popup_graphics_use_2997_rate(self):
    import struct
    from modules.bdsim.disc import demux_pes_payloads
    self.p.films[0].fps=29.97;self.p.settings.popup_pilot='bottom'
    root=self.root/'interlaced-popup';build_simulation_disc(self.p,str(root))
    disc=load_disc(str(root));self.assertFalse(disc.read_problems)
    playlist=disc.playlists[1]
    stream=root/'BDMV/STREAM'/(playlist.subpaths[0].clips[0]+'.m2ts')
    rates=[]
    for payload in demux_pes_payloads(str(stream),0x1400):
     pos=0
     while pos+3<=len(payload):
      kind=payload[pos];size=struct.unpack_from('>H',payload,pos+1)[0]
      if kind==0x18:rates.append(payload[pos+7]>>4)
      pos+=size+3
    self.assertTrue(rates);self.assertEqual(set(rates),{4})
    player=Player(disc);player.insert_disc();player.press('ok');player.press('popup')
    self.assertTrue(player.popup_visible);player.press('ok');self.assertFalse(player.popup_visible)
 def test_reject_existing_ig(self):
    with self.assertRaises(ValueError):attach_popup(attach_popup(self.film(1),'00022'),'00023')
 def test_reject_3d(self):
    with self.assertRaises(ValueError):attach_popup(build_film_mpls('00001',12,24,[],[],[0],True),'00022')
 def test_reject_fps(self):
    with self.assertRaises(ValueError):attach_popup(build_film_mpls('00001',12,25,[],[],[0]),'00022')
 def test_multi_item(self):
    p=self.read(build_sequence([self.film(1),self.film(2)]));self.assertEqual([i.clip for i in p.items],['00001','00002']);self.assertEqual([m.item_ref for m in p.marks],[0,0,1,1]);self.assertEqual(p.duration_sec,24)
 def test_multi_mismatch(self):
    with self.assertRaises(ValueError):build_sequence([self.film(1),build_film_mpls('00002',12,24,[],[],[0])])
 def test_pages(self):
    for style in ('bottom','side'):
     pages=popup_pages(self.read(self.film(1)),['Song 1','Song 2'],style);self.assertGreaterEqual(len(pages),5)
     for _,specs in pages:
      for b in specs:self.assertTrue(0<=b.x and b.x+b.width<=1920 and 0<=b.y and b.y+b.height<=1080)
 def test_setting_roundtrip(self):
    self.p.settings.popup_pilot='side';self.assertEqual(DiscProject.from_dict(self.p.to_dict()).settings.popup_pilot,'side')
 def test_sim_popup(self):
    self.p.settings.popup_pilot='bottom'; self.p.films[0].fps=24
    from core.disc_model import Chapter,Track
    self.p.films[0].chapters=[Chapter('c1','00:00:00.000'),Chapter('c2','00:00:05.000')]
    self.p.films[0].audio_tracks=[Track('a1','a.ac3','eng'),Track('a2','b.wav','jpn')]
    root=self.root/'disc';build_simulation_disc(self.p,str(root));d=load_disc(str(root));self.assertFalse(d.read_problems);self.assertEqual(d.compositions[1].ui_model,1)
    player=Player(d);player.insert_disc();self.assertEqual(player.state,STATE_MENU);player.press('ok');self.assertEqual(player.state,STATE_FILM)
    player.press('popup');self.assertTrue(player.popup_visible);player.press('ok');self.assertFalse(player.popup_visible);self.assertEqual(player.state,STATE_FILM)
    player.press('popup');player.activate_button(2);player.activate_button(2);self.assertEqual(player.start_mark,1);self.assertFalse(player.popup_visible)
    player.press('popup');player.activate_button(3);player.activate_button(2);self.assertEqual(player.regs.psr[1],2);self.assertTrue(player.popup_visible)
 def test_title_and_subtitles(self):
    from core.disc_model import Track
    ids=self.tracks(2);self.p.films[0].subtitle_tracks=[Track('s1','a.sup','eng')]
    self.p.settings.popup_pilot='side';create_playlist(self.p,self.p.main_menu.id,ids)
    root=self.root/'disc';build_simulation_disc(self.p,str(root));d=load_disc(str(root));self.assertFalse(d.read_problems)
    p=Player(d);p.insert_disc();p.press('ok');self.assertEqual(p.playlist_id,1)
    p.press('popup');p.activate_button(3);p.activate_button(2);self.assertTrue(p.regs.psr[2]&0x80000000)
    p.activate_button(1);self.assertFalse(p.regs.psr[2]&0x80000000)
    p.press('popup');p.press('popup');p.activate_button(2);p.activate_button(2);self.assertEqual(p.playlist_id,2);self.assertFalse(p.popup_visible)
 def test_iso_structure(self):
    from modules.iso_tools import create_udf_iso
    self.p.settings.popup_pilot='bottom';root=self.root/'disc';build_simulation_disc(self.p,str(root))
    # Placeholder film bytes for a filesystem-only smoke test, NOT playable footage.
    bdmv=root/'BDMV'; source=bdmv/'STREAM'/'00000.m2ts'; data=b'original-fixture'*100;source.write_bytes(data)
    iso=self.root/'test.iso';self.assertTrue(create_udf_iso(str(root),str(iso),log_callback=lambda s:None));self.assertGreater(iso.stat().st_size,0);self.assertEqual(source.read_bytes(),data)
    from modules.burn.iso_info import read_iso_info
    info=read_iso_info(str(iso));self.assertTrue(info.udf);self.assertTrue(info.has_bdmv)
if __name__=='__main__':unittest.main()
