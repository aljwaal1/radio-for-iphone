"""Static regression: the initial station list must not depend on the directory."""
import json
from pathlib import Path
import unittest
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
def stations():
    js = (ROOT / 'stations.js').read_text(encoding='utf-8')
    return {entry['id']: entry for entry in json.loads(js[js.index('['):js.rindex(']')+1])}

class VerifiedStationTests(unittest.TestCase):
    def test_primary_sources_are_present_before_looking_up_anything(self):
        rows = stations()
        trusted = {
            'radio-hala': 'hala-alrayamedia.radioca.st',
            'radio-fann': 'fann.fm',
            'rotana-jordan': 'radiorotana.com',
            'husna-fm': 's10.voscast.com',
            'hayat-fm': 'dc1.serverse.com',
            'mazaj-fm': 'mazajfm.ice.infomaniak.ch',
            'mood-fm': 'securestreams2.autopo.st',
            'play-fm': 'play995.radioca.st',
            'ain-radio': 'radio.ainfm.site',
        }
        for key, host in trusted.items():
            with self.subTest(station=key):
                self.assertTrue(rows[key]['streams'])
                url = urlparse(rows[key]['streams'][0])
                self.assertEqual((url.scheme, url.hostname), ('https', host))

    def test_failed_endpoints_are_not_automatically_retried(self):
        for row in stations().values():
            with self.subTest(station=row['id']):
                self.assertFalse(any('stream.zeno.fm/' in u for u in row['streams']))
        self.assertEqual(stations()['sawt-el-ghad']['streams'], [])
