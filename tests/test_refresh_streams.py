import math
import sys
import tempfile
import unittest
import wave
import struct
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import refresh_streams as refresh


class RefreshTests(unittest.TestCase):
    def test_media_header_alone_not_enough(self):
        self.assertFalse(refresh.is_audio(b'<!doctype html>not a stream', 'audio/mpeg'))
        self.assertFalse(refresh.is_audio(b'#EXTM3U\nhttps://untrusted.example/path', 'audio/mpeg'))
        self.assertFalse(refresh.is_audio(b'ID3', 'text/html'))

    def test_audio_sample_decoded(self):
        with tempfile.TemporaryFile() as out:
            with wave.open(out, 'wb') as w:
                w.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
                w.writeframes(b''.join(struct.pack('<h', int(1000 * math.sin(i * .34))) for i in range(8000)))
            out.seek(0)
            self.assertTrue(refresh.is_audio(out.read(), 'audio/wav'))

    def test_last_good_survives_and_good_url_is_stable(self):
        candidates = {'example': (('https://provider.example/first', 'https://official.example/'),
                                  ('https://provider.example/second', 'https://official.example/'))}
        with patch.object(refresh, 'SOURCES', candidates):
            initial = {'version': 1, 'stations': {}}
            first = refresh.update(initial, lambda url: url.endswith('first'), '2026-12-11T00:00:00Z')
            self.assertNotEqual(initial, first)
            self.assertEqual(refresh.update(first, lambda _: False), first)
            self.assertEqual(refresh.update(first, lambda _: True), first)
            second = refresh.update(first, lambda url: url.endswith('second'), '2026-12-11T00:01:00Z')
            self.assertEqual(second['stations']['example']['url'], candidates['example'][1][0])
            self.assertEqual(second['stations']['example']['verifiedAt'], '2026-12-11T00:01:00Z')

    def test_probe_rejects_redirect(self):
        with patch('refresh_streams.subprocess.run') as run:
            run.return_value.stdout = '302 audio/mpeg'
            run.return_value.returncode = 0
            self.assertFalse(refresh.probe('https://provider.example/audio'))
            self.assertNotIn('--location', run.call_args.args[0])
            self.assertIn('=https', run.call_args.args[0])


if __name__ == '__main__':
    unittest.main()
