"""Subtitle styles, source preservation, export wiring and independent PGS decode. GPL-3.0."""
import base64
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from PIL import Image
from core.disc_model import DiscProject, FilmNode, Track, load_disc_project
from core.disc_adapter import _film_to_title
from core.meta_builder import MetaBuilder
from core.project_state import ProjectState
from tools.native_bridge import edit_project
from modules.subtitles.style import normalize_style, styled_cues
from modules.subtitles.srt_to_sup import build_sup_cue_bytes, convert_srt_to_sup, make_sup_segment
from modules.subtitles.pgs_preview import preview_subtitle, decode_sample, source_digest


class SubtitleStyleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.srt = self.root/'Tiếng Việt.srt'
        self.srt.write_text('1\n00:00:01,000 --> 00:00:03,000\nSự thật và lòng can đảm\n\n2\n00:00:04,000 --> 00:00:06,000\nDòng thứ hai\nHai dòng phụ đề\n', encoding='utf-8')
        self.project = DiscProject(films=[FilmNode('film', 'Test', fps=29.97,
                           subtitle_tracks=[Track('sub', str(self.srt), 'vie', {'preserved': 42})])])

    def test_palette_video_range(self):
        from modules.subtitles.srt_to_sup import rgba_to_ycbcr_bt709
        self.assertEqual(rgba_to_ycbcr_bt709(255,255,255,255), (235,128,128,255))
        self.assertEqual(rgba_to_ycbcr_bt709(0,0,0,255), (16,128,128,255))

    def test_validation(self):
        for bad in [dict(font='unknown'), dict(font_size=101), dict(outline_size=-1), dict(color='red'),
                    dict(shadow_size=True), dict(offset_ms=1.5), dict(alignment='right'), dict(extra=1)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError): normalize_style(bad)
        self.assertEqual(normalize_style(dict(color='#aaff00'))['color'], '#AAFF00')

    def test_roundtrip_and_no_original_changes(self):
        original = self.srt.read_bytes()
        source = self.root/'source.bdproj'; self.project.save_to_file(source)
        source_bytes = source.read_bytes()
        style = normalize_style(dict(shadow_size=2, offset_ms=250, font='liberation'))
        request = dict(id='sub', style=style, digest=source_digest(self.srt))
        target = self.root/'edited.bdproj'
        edit_project(source, target, 'subtitle-style', 'film', json.dumps(request))
        result = load_disc_project(target).films[0]
        self.assertEqual(result.subtitle_tracks[0].extra, dict(preserved=42, subtitle_style=style))
        self.assertEqual(_film_to_title(result).subtitle_tracks[0]['subtitle_style'], style)
        self.assertEqual(source.read_bytes(), source_bytes)
        self.assertEqual(self.srt.read_bytes(), original)
        self.srt.write_text(self.srt.read_text()+'\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            edit_project(source, self.root/'stale.bdproj', 'subtitle-style', 'film', json.dumps(request))
        self.assertFalse((self.root/'stale.bdproj').exists())

    def test_preview_matches_export_bitmap_and_pts(self):
        style = normalize_style(dict(font_size=54, color='#FFFF00', shadow_size=3, bottom_margin=100,
                                     alignment='left', offset_ms=500))
        result = preview_subtitle(self.project, 'film', dict(id='sub', style=style, cue=0))
        self.assertEqual(result['cues'][0]['start'], 1.5)
        expected = Image.open(io.BytesIO(base64.b64decode(result['image']))).convert('RGBA')
        self.project.films[0].subtitle_tracks[0].extra['subtitle_style'] = style
        title = _film_to_title(self.project.films[0])
        content = MetaBuilder(ProjectState()).generate_title_meta_content(title, str(self.root))
        self.assertIn('S_HDMV/PGS', content)
        path = Path(content.split('S_HDMV/PGS, "')[1].split('"')[0])
        raw = path.read_bytes()
        self.assertEqual(struct.unpack_from('>I', raw, 2)[0], 135000)
        self.assertEqual(raw[13+4], 0x40)  # title FPS, not default project FPS
        self.assertEqual(expected.tobytes(), decode_sample(raw).tobytes())
        self.assertGreater(expected.getbbox()[0], 90)
        self.assertLess(expected.getbbox()[2], 1825)

    def test_style_and_content_distinguish_sup_paths(self):
        builder = MetaBuilder(ProjectState())
        first = builder._ensure_sup_path(str(self.srt), sup_dir=str(self.root), style=normalize_style())
        second = builder._ensure_sup_path(str(self.srt), sup_dir=str(self.root), style=normalize_style(dict(shadow_size=2)))
        self.assertNotEqual(first, second)
        before = Path(first).read_bytes()
        self.srt.write_text(self.srt.read_text().replace('can đảm','dũng khí'))
        third = builder._ensure_sup_path(str(self.srt), sup_dir=str(self.root))
        self.assertNotEqual(first, third)
        self.assertEqual(Path(first).read_bytes(), before)

    def test_contrast_and_position(self):
        plain = decode_sample(build_sup_cue_bytes('Tiếng Việt',1,2))
        shadow = decode_sample(build_sup_cue_bytes('Tiếng Việt',1,2,style=normalize_style(dict(shadow_size=5))))
        self.assertNotEqual(plain.tobytes(), shadow.tobytes())
        pixels = list(shadow.getdata())
        self.assertTrue(any(a == 255 and r>230 for r,g,b,a in pixels))
        self.assertTrue(any(a == 255 and r<20 for r,g,b,a in pixels))
        self.assertTrue(any(0<a<255 for r,g,b,a in pixels))

    def test_long_single_line_srt_auto_wraps_inside_safe_area(self):
        long_sentence = (
            'Đây là một câu phụ đề tiếng Việt rất dài không có dấu xuống dòng thủ công '
            'nhưng cần tự động ngắt dòng cân đối để không bao giờ vượt ra khỏi vùng an toàn.'
        )
        raw = build_sup_cue_bytes(long_sentence, 1, 4, style=normalize_style(dict(font_size=56)))
        decoded = decode_sample(raw)
        bbox = decoded.getbbox()
        self.assertIsNotNone(bbox)
        self.assertGreaterEqual(bbox[0], 96)
        self.assertGreaterEqual(bbox[1], 54)
        self.assertLessEqual(bbox[2], 1824)
        self.assertLessEqual(bbox[3], 1026)

        # Very long unspaced CJK / token also wraps inside safe width
        cjk_long = '日本語の長い字幕テスト文が改行なしで続く場合でも安全領域内に収まることを確認します。' * 2
        cjk_raw = build_sup_cue_bytes(cjk_long, 1, 3, style=normalize_style(dict(font_size=48)))
        cjk_bbox = decode_sample(cjk_raw).getbbox()
        self.assertGreaterEqual(cjk_bbox[0], 96)
        self.assertLessEqual(cjk_bbox[2], 1824)

    def test_preview_reports_wrapped_count_and_vertical_overflow_cues(self):
        long_line = 'Một câu phụ đề dài hơn bình thường để hệ thống tự động xuống dòng trong vùng an toàn.'
        too_tall = '\n'.join(['Dòng quá cao'] * 18)
        self.srt.write_text(
            f'1\n00:00:01,000 --> 00:00:03,000\n{long_line}\n\n'
            f'2\n00:00:04,000 --> 00:00:06,000\n{too_tall}\n',
            encoding='utf-8'
        )
        result = preview_subtitle(self.project, 'film', dict(id='sub', style=normalize_style(dict(font_size=56)), cue=0))
        self.assertEqual(result['wrapped_count'], 1)
        self.assertEqual(result['overflow_cues'], [1])

    def test_safe_area_and_overlap_rejection(self):
        with self.assertRaisesRegex(ValueError,'safe area'):
            build_sup_cue_bytes('Long subtitle '*100, 1,2)
        with self.assertRaisesRegex(ValueError,'time range'):
            styled_cues(self.srt, normalize_style(dict(offset_ms=-2000)))
        self.srt.write_text('1\n00:00:01,000 --> 00:00:05,000\nA\n\n2\n00:00:02,000 --> 00:00:04,000\nB\n')
        with self.assertRaisesRegex(ValueError, 'overlap'):
            convert_srt_to_sup(str(self.srt), str(self.root/'reject.sup'))

    def test_fragmentation_and_decoder_limits(self):
        # An intentionally large multiline cue exercises multiple ODS segments.
        raw = build_sup_cue_bytes(('Một dòng phụ đề kiểm tra dài\n'*7).strip(), 1,2,
                                  style=normalize_style(dict(font_size=80)))
        position=0; ods=0
        while position<len(raw):
            kind=raw[position+10]; length=int.from_bytes(raw[position+11:position+13],'big')
            ods += kind==0x15; position += 13+length
        self.assertGreater(ods,1)
        self.assertEqual(decode_sample(raw).size,(1920,1080))
        with self.assertRaises(ValueError):decode_sample(raw[:30])

    def test_independent_known_palette_and_rle(self):
        # Literal one-red-pixel PGS, not produced by our text renderer/RLE encoder.
        pcs=struct.pack('>HHBHBBBBHBBHH',1920,1080,0x20,0,0x80,0,0,1,0,0,0,100,200)
        data=b''.join(make_sup_segment(90000,90000,k,p) for k,p in [
            (0x16,pcs),(0x14,bytes([0,0,0,0,128,128,0,1,63,240,102,255])),
            (0x15,bytes([0,0,0,0xc0,0,0,7,0,1,0,1,1,0,0])),(0x80,b'')])
        image=decode_sample(data)
        self.assertEqual(image.getpixel((100,200))[3],255)
        self.assertGreater(image.getpixel((100,200))[0],245)
        self.assertEqual(image.getpixel((101,200)),(0,0,0,0))

    def test_ffmpeg_decodes_generated_pgs(self):
        ffmpeg=Path(__file__).resolve().parents[1]/'tools/macos/ffmpeg'
        if not ffmpeg.exists():self.skipTest('Bundled FFmpeg unavailable')
        sup=self.root/'sample.sup'; sup.write_bytes(build_sup_cue_bytes('Phụ đề có viền đen',0,2,style=normalize_style(dict(shadow_size=2))))
        png=self.root/'independent.png'
        result=subprocess.run([str(ffmpeg),'-v','error','-f','lavfi','-i','color=white:s=1920x1080:r=24:d=1',
                               '-i',str(sup),'-filter_complex','[0:v][1:s]overlay','-ss','0.5','-frames:v','1',str(png)],capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        image=Image.open(png).convert('RGB')
        self.assertLess(min(image.crop((96,800,1824,1026)).convert('L').getdata()),50)

if __name__=='__main__':unittest.main()
