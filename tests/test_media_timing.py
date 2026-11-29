"""CFR import timing and fractional AVC tick-rate regression coverage. GPL-3.0."""
from fractions import Fraction
from types import SimpleNamespace
from unittest.mock import patch
import subprocess
import unittest
from core.media_timing import check_container_cadence
from core.meta_builder import MetaBuilder
from modules.video_tools import VideoTools


class ContainerTimingTests(unittest.TestCase):
    def check(self,pts,**overrides):
        stream=dict(index=0,r_frame_rate='24000/1001',avg_frame_rate='386665200/16127161',time_base='1/90000')
        stream.update(overrides)
        result=SimpleNamespace(stdout='\n'.join('pts='+str(value) for value in pts))
        with patch('core.media_timing.subprocess.run',return_value=result) as run:
            count=check_container_cadence('/tmp/movie.mp4',stream,'ffprobe')
            self.assertEqual(run.call_args.args[0][-1],'/tmp/movie.mp4')
            return count

    def test_fractional_tick_rounding_and_b_frame_reordering(self):
        grid=[3690+round(i*Fraction(15015,4)) for i in range(25)]
        reordered=[grid[0],*grid[2:4],grid[1],*grid[4:]]
        self.assertEqual(self.check(reordered),25)

    def test_equal_rate_summaries_do_not_hide_variable_pts(self):
        with self.assertRaisesRegex(ValueError,'irregular.*presentation timestamps'):
            self.check([0,3750,11250,15000],r_frame_rate='24/1',avg_frame_rate='24/1')

    def test_duplicate_presentation_times_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate.*frame 2'):
            self.check([3690,3690,7444,11198])

    def test_small_per_frame_drift_cannot_accumulate(self):
        with self.assertRaisesRegex(ValueError,'irregular'):
            self.check([3753*i for i in range(100)])

    def test_missing_or_insufficient_pts_rejected(self):
        for values in (['N/A'],[],[0]):
            with self.subTest(values=values),self.assertRaises(ValueError):self.check(values)

    def test_invalid_timing_never_imported(self):
        for override in ({'time_base':'0/0'},{'r_frame_rate':'N/A'},{'time_base':'1/10'}):
            with self.subTest(override=override),self.assertRaisesRegex(ValueError,'cannot be verified'):
                self.check([0,3754],**override)

    def test_timestamp_probe_failure_is_not_cfr(self):
        stream=dict(index=0,r_frame_rate='24/1',time_base='1/90000')
        with patch('core.media_timing.subprocess.run',side_effect=subprocess.TimeoutExpired('ffprobe',180)):
            with self.assertRaisesRegex(ValueError,'inspection failed'):
                check_container_cadence('/tmp/movie.mp4',stream,'ffprobe')


class FractionalAVCRateTests(unittest.TestCase):
    def test_probe_distinguishes_fractional_and_integer_doubled_rates(self):
        tools=VideoTools()
        for raw,expected in [('48000/1001',23.976),('48/1',24.0),('24000/1001',23.976),('24/1',24.0)]:
            with self.subTest(raw=raw):self.assertAlmostEqual(tools._compute_effective_fps(raw,1080),expected)

    def test_muxer_uses_same_fractional_rate_without_speeding_up_video(self):
        for rate,expected in [(48000/1001,'23.976'),(48.0,'24'),(23.976,'23.976'),(24.0,'24')]:
            title=SimpleNamespace(fps=rate,video_details={'height':1080,'is_interlaced':False})
            with self.subTest(rate=rate):self.assertEqual(MetaBuilder(title)._get_tsmuxer_fps_str(title),expected)


if __name__=='__main__':unittest.main()
