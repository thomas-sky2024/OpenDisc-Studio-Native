"""Visual source generation and canonical HDMV compiler integration. GPL-3.0."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from core.disc_model import DiscProject, FilmNode, Track, Chapter
from core.script_menu import build
from core.visual_designer import seed, validate, save_design, load_design, targets, THEMES, restyle


class VisualMenuTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.project=DiscProject(films=[FilmNode('film-a','Phim Một',is_main=True,video_base=str(self.root/'original.264'),fps=24,
            chapters=[Chapter('chapter-a','00:00:01.000','Chương một')],
            audio_tracks=[Track('audio-a','original.ac3','vie')],subtitle_tracks=[Track('subtitle-a','original.srt','vie')]),
            FilmNode('film-b','Film Two',fps=24,chapters=[],audio_tracks=[Track('audio-b','second.ac3','eng')])])
        self.project.settings.project_name='Bộ phim của tôi'

    def test_fonts_node_positions_roundtrip_and_invalid_metadata(self):
        design=seed(self.project,'sidebar')
        heading=design['pages'][0]['elements'][0]
        heading.update(font_family='Liberation Sans',font_weight=700,italic=True)
        design['node_positions']={'menu:main':[128,256],'title:film-a':[880,100]}
        source=self.root/'fonts-source';save_design(design,self.project,source)
        reopened=load_design(self.project,source)
        self.assertEqual(reopened['node_positions'],design['node_positions'])
        self.assertEqual(reopened['pages'][0]['elements'][0],heading)
        self.assertIn('font-family:MenuLiberation,sans-serif;font-weight:700;font-style:italic',(source/'main.html').read_text())
        self.assertTrue((source/'assets/LiberationSans-Regular.ttf').is_file())
        self.assertTrue((source/'assets/LICENSE-LiberationSans.txt').is_file())
        self.assertEqual(restyle(design,self.project,'warm')['pages'][0]['elements'][0]['font_family'],'Liberation Sans')
        for key,value in [('font_family','Bad;url(x)'),('font_weight',500),('italic','yes')]:
            invalid=copy.deepcopy(design);invalid['pages'][0]['elements'][0][key]=value
            with self.assertRaises(ValueError):validate(invalid,self.project)
        for positions in [{'menu:missing':[1,2]},{'menu:main':[True,2]},{'menu:main':[-1,20]}]:
            invalid=copy.deepcopy(design);invalid['node_positions']=positions
            with self.assertRaises(ValueError):validate(invalid,self.project)
        legacy=copy.deepcopy(design)
        for page in legacy['pages']:
            for item in page['elements']:
                for key in ('font_family','font_weight','italic'):item.pop(key,None)
        validate(legacy,self.project)

    def test_presets_and_asset_scoped_structure(self):
        for preset in ('cinema','cards','minimal','sidebar','gallery'):
            with self.subTest(preset=preset):
                design=seed(self.project,preset)
                self.assertEqual(design['main'],'main');self.assertEqual(design['order'],['film-a','film-b'])
                validate(design,self.project)
                pages={p['id']:p for p in design['pages']}
                self.assertIn('chapters-1-1',pages);self.assertNotIn('chapters-2-1',pages)
                self.assertEqual(pages['tracks-1-1']['film_id'],'film-a')
                actions=[e['action'] for e in pages['tracks-1-1']['elements']]
                self.assertIn('audio:film-a:audio-a',actions)
                self.assertIn('subtitle:film-a:off',actions)
                self.assertNotIn('audio:film-b:audio-b',actions)
                self.assertTrue(any(t['id']=='chapter:film-a:chapter-a' for t in targets(self.project)))

    def test_all_layout_style_combinations_validate(self):
        for layout in ('cinema','cards','minimal','sidebar','gallery'):
            for theme in THEMES:
                with self.subTest(layout=layout,theme=theme):
                    design=seed(self.project,layout,theme)
                    self.assertEqual(design['theme'],theme)
                    validate(design,self.project)
                    button=next(e for e in design['pages'][0]['elements'] if e['kind']=='button')
                    self.assertEqual(button['radius'],THEMES[theme]['radius'])
                    self.assertEqual(design['pages'][0]['color'],THEMES[theme]['background'])

    def test_restyle_preserves_layout_text_and_links(self):
        original=seed(self.project,'sidebar','macos-dark')
        button=original['pages'][0]['elements'][2]
        button['label']='Custom label';button['box'][1]+=8
        result=restyle(original,self.project,'macos-light')
        self.assertEqual(result['pages'][0]['elements'][2]['box'],button['box'])
        self.assertEqual(result['pages'][0]['elements'][2]['label'],'Custom label')
        self.assertEqual(result['pages'][0]['elements'][2]['action'],button['action'])
        self.assertEqual(original['theme'],'macos-dark')
        self.assertEqual(result['theme'],'macos-light')
        # A temporarily overlapping draft may be recolored; export remains strict.
        original['pages'][0]['elements'][3]['box']=button['box'][:]
        draft=restyle(original,self.project,'warm')
        with self.assertRaisesRegex(ValueError,'overlap'):
            save_design(draft,self.project,self.root/'rejected')
        self.assertFalse((self.root/'rejected').exists())

    def test_bridge_restyle_accepts_private_payload_file(self):
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import io,sys
        from tools.native_bridge import main
        project=self.root/'project.bdproj';self.project.save_to_file(project)
        payload=self.root/'payload.json';payload.write_text(json.dumps(seed(self.project)))
        output=io.StringIO()
        with patch.object(sys,'argv',['native_bridge.py','visual-restyle',str(project),'warm','@'+str(payload)]),redirect_stdout(output):
            self.assertEqual(main(),0)
        self.assertEqual(json.loads(output.getvalue())['document']['theme'],'warm')

    def test_paginate_and_invalid_references(self):
        self.project.films[0].chapters=[Chapter('c'+str(i),f'00:00:{i:02}.000',str(i)) for i in range(15)]
        design=seed(self.project)
        self.assertIn('chapters-1-3',[p['id'] for p in design['pages']])
        design['pages'][0]['elements'][2]['action']='title:missing'
        with self.assertRaisesRegex(ValueError,'Unknown'):validate(design,self.project)

    def test_recovery_catalog_does_not_seed_or_mutate_saved_source(self):
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import io,sys
        from tools.native_bridge import main
        project=self.root/'project.bdproj';self.project.save_to_file(project)
        source=self.root/'source';save_design(seed(self.project),self.project,source)
        before={p.relative_to(self.root):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        output=io.StringIO()
        with patch.object(sys,'argv',['native_bridge.py','visual-targets',str(project)]),redirect_stdout(output):
            self.assertEqual(main(),0)
        self.assertEqual(json.loads(output.getvalue()),targets(self.project))
        self.assertTrue(any(t['id']=='subtitle:film-a:off' for t in json.loads(output.getvalue())))
        self.assertEqual({p.relative_to(self.root):p.read_bytes() for p in self.root.rglob('*') if p.is_file()},before)

    def test_open_existing_menu_after_adding_film_preserves_authored_source(self):
        design=seed(self.project,'sidebar','warm')
        design['order'].reverse()
        design['pages'][0]['elements'][0]['label']='Tiêu đề đã chỉnh'
        design['node_positions']={'menu:main':[240,128]}
        source=self.root/'existing-menu';save_design(design,self.project,source)
        design=json.loads((source/'visual-design.json').read_text())
        before={p.relative_to(source):p.read_bytes() for p in source.rglob('*') if p.is_file()}
        self.project.films.append(FilmNode('film-c','New title',fps=24))
        # Opening exposes the authored document to the editor; export still
        # requires the editor's reconciled, complete playback order.
        reopened=load_design(self.project,source)
        self.assertEqual(reopened,design)
        with self.assertRaisesRegex(ValueError,'Film list changed'):
            save_design(reopened,self.project,self.root/'not-synchronized')
        reopened['order'].append('film-c')
        save_design(reopened,self.project,self.root/'updated-menu')
        self.assertEqual(load_design(self.project,self.root/'updated-menu'),reopened)
        self.assertEqual({p.relative_to(source):p.read_bytes() for p in source.rglob('*') if p.is_file()},before)

    def test_visual_load_bridge_exposes_new_title_targets(self):
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import io,sys
        from tools.native_bridge import main
        source=self.root/'existing-menu';save_design(seed(self.project),self.project,source)
        self.project.films.append(FilmNode('film-c','New title',fps=24))
        project=self.root/'with-added-title.bdproj';self.project.save_to_file(project)
        output=io.StringIO()
        with patch.object(sys,'argv',['native_bridge.py','visual-load',str(project),str(source)]),redirect_stdout(output):
            self.assertEqual(main(),0)
        session=json.loads(output.getvalue())
        self.assertEqual(session['document']['order'],['film-a','film-b'])
        self.assertIn('title:film-c',[t['id'] for t in session['targets']])

    def test_opening_does_not_silently_drop_deleted_films(self):
        source=self.root/'existing-menu';save_design(seed(self.project),self.project,source)
        self.project.films.pop()
        with self.assertRaisesRegex(ValueError,'Film list changed'):
            load_design(self.project,source)

    def test_wrong_film_scope_rejected(self):
        design=seed(self.project)
        page=next(p for p in design['pages'] if p['id']=='tracks-1-1')
        next(e for e in page['elements'] if e['kind']=='button')['action']='audio:film-b:audio-b'
        with self.assertRaisesRegex(ValueError,'film context'):validate(design,self.project)

    def test_geometry_routes_and_engine_rejection(self):
        for change,message in [
            (lambda d:d.update(engine='bdj'),'BD-J'),
            (lambda d:d['pages'][0]['elements'][2].update(box=[0,0,300,80]),'safe'),
            (lambda d:d['pages'][0]['elements'][3].update(box=d['pages'][0]['elements'][2]['box'][:]),'overlap'),
            (lambda d:d['pages'].append(dict(copy.deepcopy(d['pages'][-1]),id='unreachable')),'cannot be reached'),
            (lambda d:d['pages'][0].update(color='red;display:none'),'RRGGBB')]:
            design=seed(self.project)
            change(design)
            with self.subTest(message=message),self.assertRaisesRegex(ValueError,message):validate(design,self.project)

    def test_new_folder_atomic_and_code_edits_protected(self):
        design=seed(self.project)
        before=copy.deepcopy(design);project_before=self.project.to_dict()
        source=self.root/'source';save_design(design,self.project,source)
        self.assertEqual(before,design);self.assertEqual(project_before,self.project.to_dict())
        self.assertEqual(load_design(self.project,source),design)
        with self.assertRaises(ValueError):save_design(design,self.project,source)
        (source/'main.html').write_text((source/'main.html').read_text()+'\n<!-- AI code change -->')
        with self.assertRaisesRegex(ValueError,'Code mode'):load_design(self.project,source)

    def test_local_image_copy_and_reopen(self):
        image=self.root/'background.png';Image.new('RGB',(1280,720),'navy').save(image)
        before=hashlib.sha256(image.read_bytes()).digest()
        design=seed(self.project);design['pages'][0].update(image=str(image),image_opacity=40)
        source=self.root/'source';save_design(design,self.project,source)
        saved=json.loads((source/'visual-design.json').read_text())
        self.assertEqual(saved['pages'][0]['image'],'assets/main.png')
        loaded=load_design(self.project,source)
        self.assertEqual(loaded['pages'][0]['image'],str((source/'assets/main.png').resolve()))
        save_design(loaded,self.project,self.root/'reopened')
        self.assertEqual(hashlib.sha256(image.read_bytes()).digest(),before)
        self.assertEqual((self.root/'reopened/assets/main.png').read_bytes(),image.read_bytes())

    def test_playback_label_follows_global_policy_and_order(self):
        design=seed(self.project);design['end_mode']='single';design['order'].reverse()
        source=self.root/'source';save_design(design,self.project,source)
        html=(source/'main.html').read_text()
        self.assertIn('Play First Film',html)
        self.assertIn('data-action="title:film-b"',html)
        self.assertNotIn('>Play All<',html)

    def test_generic_button_named_play_all_is_not_rewritten(self):
        design=seed(self.project)
        item=next(e for e in design['pages'][0]['elements'] if e['id']=='play-all')
        item['role']=None;item['label']='My custom page';item['action']='menu:information'
        source=self.root/'source';save_design(design,self.project,source)
        html=(source/'main.html').read_text()
        self.assertIn('data-action="menu:information">My custom page',html)

    def test_sequence_button_label_can_be_localized(self):
        design=seed(self.project)
        item=next(e for e in design['pages'][0]['elements'] if e.get('role')=='sequence')
        item['label']='Phát tất cả';design['order'].reverse()
        source=self.root/'localized';save_design(design,self.project,source)
        html=(source/'main.html').read_text()
        self.assertIn('data-action="title:film-b">Phát tất cả',html)

    def test_generated_font_and_agent_contract_are_included(self):
        design=seed(self.project)
        source=self.root/'source';save_design(design,self.project,source)
        self.assertIn('SIL', (source/'assets/LICENSE-NotoSans.txt').read_text())
        self.assertTrue((source/'AI_AUTHORING.md').is_file())
        catalog=json.loads((source/'target-catalog.json').read_text())
        self.assertTrue(any(row['id']=='audio:film-a:audio-a' for row in catalog))

    def test_translucent_style_preserves_focus_color_in_hdmv(self):
        self.project.films=self.project.films[:1]
        self.project.films[0].chapters=[];self.project.films[0].audio_tracks=[];self.project.films[0].subtitle_tracks=[]
        design=seed(self.project,'cards','soft-frost')
        source=self.root/'frost-source';save_design(design,self.project,source)
        build(source,self.project,self.root/'frost-build',simulate=True)
        image=Image.open(self.root/'frost-build/menus/main/hdmv-preview.png').convert('RGBA')
        # Center of the default button, away from label and rounded edges.
        pixel=image.getpixel((520,420))
        expected=tuple(int(THEMES['soft-frost']['accent'][i:i+2],16) for i in (1,3,5))
        self.assertTrue(all(abs(a-b)<=4 for a,b in zip(pixel[:3],expected)),(pixel,expected))
        self.assertEqual(pixel[3],255)

    def test_canonical_compile_and_simulation(self):
        # Real renderer/compiler/simulator, not just generated-source assertions.
        self.project.films=self.project.films[:1]
        self.project.films[0].chapters=[];self.project.films[0].audio_tracks=[];self.project.films[0].subtitle_tracks=[]
        design=seed(self.project,'cards')
        design['pages'][0]['elements'][0].update(font_family='Liberation Sans',font_weight=700,italic=True)
        design['node_positions']={'menu:main':[128,256]}
        image=self.root/'background.png';Image.new('RGB',(1920,1080),'#21384A').save(image)
        design['pages'][0].update(image=str(image),image_opacity=45)
        source=self.root/'source';save_design(design,self.project,source)
        original=self.project.to_dict()
        result=build(source,self.project,self.root/'compiled',simulate=True)
        self.assertTrue(result['simulation']['ok'])
        self.assertEqual(result['simulation']['titles_reached'],[1])
        self.assertEqual(len(result['pages']),5)
        self.assertTrue((self.root/'compiled/menus/main/hdmv-preview.png').is_file())
        self.assertEqual(original,self.project.to_dict())
        model=json.loads((self.root/'compiled/menu-model.json').read_text())
        button=next(b for b in model['pages'][0]['buttons'] if b['id']=='choose-films')
        self.assertEqual(button['action'],'menu:films-1')
        self.assertEqual(button['box'],[120,360,800,120])
        # Per-element border settings must override the generic button rule.
        decoded=Image.open(self.root/'compiled/menus/main/hdmv-preview.png').convert('RGB')
        border=decoded.getpixel((961,420))
        expected_border=tuple(int(THEMES['macos-dark']['border'][i:i+2],16) for i in (1,3,5))
        self.assertTrue(all(abs(a-b)<=4 for a,b in zip(border,expected_border)),(border,expected_border))
        normal=Image.open(self.root/'compiled'/button['images']['normal']).convert('RGBA')
        selected=Image.open(self.root/'compiled'/button['images']['selected']).convert('RGBA')
        self.assertNotEqual(normal.tobytes(),selected.tobytes())
        activated=Image.open(self.root/'compiled'/button['images']['activated']).convert('RGBA')
        self.assertNotEqual(selected.tobytes(),activated.tobytes())

    def test_opening_succeeds_after_replacing_audio_track_while_save_stays_strict(self):
        design=seed(self.project)
        design['node_positions']={'menu:main':[120,240],'audio:film-a:audio-a':[500,300]}
        source=self.root/'source';save_design(design,self.project,source)
        self.project.films[0].audio_tracks[0].id='audio-new'
        self.project.films[0].audio_tracks[0].lang='vie'
        reopened=load_design(self.project,source)
        current_targets=targets(self.project)
        self.assertTrue(any(row['id']=='audio:film-a:audio-new' for row in current_targets))
        self.assertFalse(any(row['id']=='audio:film-a:audio-a' for row in current_targets))
        with self.assertRaises(ValueError):
            save_design(reopened,self.project,self.root/'broken-out')
        reopened['node_positions']={'menu:main':[120,240]}
        for page in reopened['pages']:
            for item in page['elements']:
                if item.get('action')=='audio:film-a:audio-a':
                    item['action']='audio:film-a:audio-new'
        save_design(reopened,self.project,self.root/'fixed-out')
        self.assertTrue((self.root/'fixed-out/visual-design.json').is_file())

if __name__=='__main__':unittest.main()
