# Local Milestone 1D tests (GPL-3.0).
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.disc_edit import starter_project
from core.disc_model import Track
from core.media_preflight import scan_project, probe, export_gate, report_lines
from modules.external_tools import find_tool, FFMPEG, FFPROBE

VIDEO = dict(codec_type='video', codec_name='h264', width=1920, height=1080,
             r_frame_rate='24000/1001', field_order='progressive', pix_fmt='yuv420p', level=41)
AUDIO = dict(codec_type='audio', codec_name='ac3', sample_rate='48000', channels=6)
PGS = dict(codec_type='subtitle', codec_name='hdmv_pgs_subtitle')

class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = starter_project()
        self.film = self.project.films[0]
        self.film.video_base = self.file('film.264')
        self.data = {self.film.video_base: [VIDEO]}
        self.calls = []

    def file(self, name, content=b'fixture'):
        path = Path(self.tmp.name) / name
        path.write_bytes(content)
        return str(path)

    def stream(self, path):
        self.calls.append(path)
        return self.data[path]

    def scan(self):
        return scan_project(self.project, probe_fn=self.stream)

    def codes(self, level=None):
        return {x.code for x in self.scan() if level is None or x.level == level}

    def track(self, name, data, sub=False):
        path = self.file(name)
        tracks = self.film.subtitle_tracks if sub else self.film.audio_tracks
        tracks.append(Track(str(len(tracks)), path, 'eng'))
        self.data[path] = [data]
        return path

    def test_valid_video_audio_pgs(self):
        self.track('a.ac3', AUDIO)
        self.track('s.sup', PGS, True)
        self.assertEqual(self.codes('error'), set())
        self.assertEqual(self.codes('warning'), set())

    def test_hevc_rejected(self):
        self.data[self.film.video_base] = [dict(VIDEO, codec_name='hevc')]
        self.assertIn('video_codec', self.codes('error'))

    def test_wrong_stream_rejected(self):
        self.data[self.film.video_base] = [AUDIO]
        self.assertIn('no_stream', self.codes('error'))

    def test_missing_file(self):
        Path(self.film.video_base).unlink()
        self.assertIn('missing', self.codes('error'))

    def test_empty_file(self):
        Path(self.film.video_base).write_bytes(b'')
        self.assertIn('empty', self.codes('error'))

    def test_empty_track(self):
        self.film.audio_tracks.append(Track('a', '', 'eng'))
        self.assertIn('empty_track', self.codes('error'))

    def test_video_warnings_do_not_block(self):
        self.data[self.film.video_base] = [dict(VIDEO, width=3840, height=2160, pix_fmt='yuv420p10le', level=51)]
        self.assertTrue({'resolution','pixel','level'} <= self.codes('warning'))
        self.assertEqual(self.codes('error'), set())

    def test_1080p60_warns(self):
        self.data[self.film.video_base] = [dict(VIDEO, r_frame_rate='60000/1001')]
        self.assertIn('frame_rate', self.codes('warning'))

    def test_1080i50_not_progressive_warning(self):
        self.data[self.film.video_base] = [dict(VIDEO, r_frame_rate='50/1', field_order='tt')]
        self.assertNotIn('frame_rate', self.codes('warning'))

    def test_audio_codec_mismatch(self):
        self.track('bad.ac3', dict(AUDIO, codec_name='aac'))
        self.assertIn('audio_codec', self.codes('error'))

    def test_truehd_with_ac3_core_is_not_falsely_blocked(self):
        path = self.track('surround.thd', dict(AUDIO, codec_name='truehd'))
        self.data[path] = [AUDIO, dict(AUDIO, codec_name='truehd', channels=8)]
        self.assertIn('multiple', self.codes('warning'))
        self.assertNotIn('audio_codec', self.codes('error'))

    def test_audio_sample_rate_warning(self):
        self.track('bad.ac3', dict(AUDIO, sample_rate='44100'))
        self.assertIn('sample_rate', self.codes('warning'))

    def test_pcm_warning(self):
        self.track('float.wav', dict(AUDIO, codec_name='pcm_f32le'))
        self.assertIn('pcm', self.codes('warning'))

    def test_subtitle_codec_mismatch(self):
        self.track('bad.sup', dict(PGS, codec_name='subrip'), True)
        self.assertIn('subtitle_codec', self.codes('error'))

    def test_srt_uses_actual_converter_parser(self):
        path = self.file('Việt.srt', '1\n00:00:01,000 --> 00:00:02,000\nXin chào\n'.encode())
        self.film.subtitle_tracks.append(Track('s', path, 'vie'))
        self.assertIn('srt_convert', self.codes('info'))
        self.assertNotIn(path, self.calls)
        Path(path).write_text('invalid subtitle')
        self.assertIn('srt_empty', self.codes('error'))

    def test_mvc_not_probed(self):
        self.film.video_mvc = self.file('dependent.mvc')
        self.assertIn('mvc_skipped', self.codes('info'))
        self.assertNotIn(self.film.video_mvc, self.calls)

    def test_menu_background_audio_can_be_aac(self):
        path = self.file('menu.m4a')
        self.project.main_menu.background.audio = path
        self.data[path] = [dict(AUDIO, codec_name='aac')]
        self.assertEqual(self.codes('error'), set())

    def test_bad_background_image(self):
        self.project.main_menu.background.image = self.file('bad.png')
        self.assertIn('probe_failed', self.codes('error'))

    def test_same_path_probed_once_and_no_mutation(self):
        self.project.main_menu.background.video = self.film.video_base
        before = self.project.to_dict()
        self.scan()
        self.assertEqual(self.calls, [self.film.video_base])
        self.assertEqual(self.project.to_dict(), before)

    def test_probe_timeout_blocks(self):
        with patch('core.media_preflight.find_tool', return_value='/fake/ffprobe'), patch('core.media_preflight.probe', side_effect=subprocess.TimeoutExpired('ffprobe', 20)):
            self.assertTrue(any(f.code == 'probe_failed' and f.level == 'error' for f in scan_project(self.project)))

    def test_gate_blocks_and_reports(self):
        self.data[self.film.video_base] = [AUDIO]
        lines = []
        with patch('core.media_preflight.scan_project', return_value=self.scan()):
            self.assertFalse(export_gate(self.project, lines.append, 'en'))
        self.assertIn('1 errors, 0 warnings', lines[-1])

    def test_gate_allows_warnings(self):
        self.data[self.film.video_base] = [dict(VIDEO, level=51)]
        with patch('core.media_preflight.scan_project', return_value=self.scan()):
            self.assertTrue(export_gate(self.project, lambda _: None, 'en'))

    def test_probe_command_bounded_and_bad_json(self):
        with patch('core.media_preflight.subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'not json', '')) as run:
            with self.assertRaises(ValueError):
                probe(self.film.video_base, '/fake/ffprobe')
            self.assertEqual(run.call_args.kwargs['timeout'], 20)
            self.assertIn('-probesize', run.call_args.args[0])

    @unittest.skipUnless(find_tool(FFMPEG) and find_tool(FFPROBE), 'ffmpeg/ffprobe unavailable')
    def test_real_generated_avc_and_ac3(self):
        subprocess.run([find_tool(FFMPEG),'-v','error','-y','-f','lavfi','-i','color=c=black:s=1280x720:r=50','-t','0.2','-c:v','libx264','-pix_fmt','yuv420p','-level:v','4.1','-f','h264',self.film.video_base], check=True, timeout=30)
        path = self.file('real.ac3')
        subprocess.run([find_tool(FFMPEG),'-v','error','-y','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','0.2','-c:a','ac3',path], check=True, timeout=30)
        self.film.audio_tracks.append(Track('real', path, 'eng'))
        result = scan_project(self.project)
        self.assertFalse([f for f in result if f.level == 'error'], list(report_lines(result, 'en')))
        self.assertEqual(sum(f.code == 'stream' for f in result), 2)

if __name__ == '__main__':
    unittest.main()
