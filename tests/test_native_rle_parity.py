"""Swift HDMV/PGS RLE port versus original S encoder and independent S decoder."""
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest
from modules.igs.rle import encode_rle, decode_rle

ROOT = Path(__file__).resolve().parents[1]
CLI = Path(os.environ.get('OPENDISC_NATIVE_CLI', ROOT / 'Native/.build/debug/StudioNativeCLI'))

@unittest.skipUnless(CLI.is_file(), 'Build StudioNativeCLI first')
class NativeRLEParityTests(unittest.TestCase):
    def test_boundaries_and_random_bitmaps(self):
        rng = random.Random(271126)
        fixtures = [(bytes([color])*n, n, 1) for color in (0, 1, 255) for n in (1, 2, 63, 64, 255, 256, 16383, 16384, 32768)]
        fixtures += [(bytes(rng.randrange(256) for _ in range(640*10)), 640, 10), (bytes([0, 0, 5, 5, 255, 255, 0, 0])*240, 1920, 1)]
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'pixels', Path(folder) / 'encoded'
            for pixels, width, height in fixtures:
                with self.subTest(width=width, height=height, first=pixels[0]):
                    source[0].write_bytes(pixels)
                    encoded = subprocess.check_output([str(CLI), 'rle-encode', str(source[0]), str(width), str(height)])
                    expected = encode_rle(pixels, width, height)
                    self.assertEqual(encoded, expected)
                    self.assertEqual(bytes(decode_rle(encoded, width, height)), pixels)
                    source[1].write_bytes(expected)
                    decoded = subprocess.check_output([str(CLI), 'rle-decode', str(source[1]), str(width), str(height)])
                    self.assertEqual(decoded, pixels)

    def test_strict_malformed_input_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'bad'
            for data in (b'', b'\0', b'\0\x40', b'\0\x80\xff\0\0', b'\0\x02\0\0', b'\x01\0\0\xff'):
                path.write_bytes(data)
                result = subprocess.run([str(CLI), 'rle-decode', str(path), '1', '1'], capture_output=True)
                self.assertNotEqual(result.returncode, 0)

if __name__ == '__main__': unittest.main()
