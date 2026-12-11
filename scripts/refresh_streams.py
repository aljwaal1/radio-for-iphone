"""Probe reviewed streams. Commit only links that returned browser-compatible audio."""
import concurrent.futures
import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from stream_sources import SOURCES

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / 'streams.v1.json'
SAMPLE_MAX = 96 * 1024
# A short bounded sample closes the audio connection; no media is served or retained.
AUDIO_FORMATS = {'mp3', 'aac', 'ogg', 'wav', 'flac'}
AUDIO_CODECS = {'mp3', 'aac', 'flac', 'opus', 'vorbis', 'pcm_s16le'}


def is_audio(sample, mime):
    if not mime.startswith(('audio/', 'application/ogg', 'application/octet-stream')):
        return False
    try:
        info = subprocess.run(
            ['ffprobe', '-v', 'error', '-protocol_whitelist', 'pipe', '-probesize', str(SAMPLE_MAX),
             '-analyzeduration', '1500000', '-show_entries', 'format=format_name:stream=codec_type,codec_name',
             '-of', 'json', '-i', 'pipe:0'],
            input=sample, capture_output=True, timeout=6, check=True,
        )
        media = json.loads(info.stdout)
        formats = set(media.get('format', {}).get('format_name', '').split(','))
        return bool(formats & AUDIO_FORMATS) and any(
            stream.get('codec_type') == 'audio' and stream.get('codec_name') in AUDIO_CODECS
            for stream in media.get('streams', [])
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def probe(url):
    # Never follow redirects. Neither a response nor a user/catalogue can choose the request target.
    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp) / 'sample'
        try:
            response = subprocess.run(
                ['curl', '--silent', '--show-error', '--proto', '=https', '--connect-timeout', '5',
                 '--max-time', '9', '--max-filesize', str(SAMPLE_MAX), '--range', f'0-{SAMPLE_MAX - 1}',
                 '--output', str(sample), '--write-out', '%{http_code} %{content_type}', '--', url],
                capture_output=True, text=True, timeout=12, check=False,
            )
            status, mime = (response.stdout.strip().split(maxsplit=1) + [''])[:2]
            # A real endless stream may be cut off by the byte limit or deadline; decode what arrived.
            return response.returncode in (0, 28, 63) and status in ('200', '206') and sample.exists() and is_audio(
                sample.read_bytes()[:SAMPLE_MAX], mime.split(';')[0].lower()
            )
        except (OSError, subprocess.SubprocessError, ValueError):
            return False


def update(previous, probe_fn=probe, now=None):
    if previous.get('version') != 1 or not isinstance(previous.get('stations'), dict):
        raise ValueError('Unknown feed format')
    rows = previous['stations'].copy()
    timestamp = now or dt.datetime.now(dt.UTC).isoformat(timespec='seconds')
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as worker:
        results = {url: worker.submit(probe_fn, url) for entries in SOURCES.values() for url, _ in entries}
        for station, entries in SOURCES.items():
            existing = rows.get(station, {}).get('url')
            healthy = [url for url, _ in entries if results[url].result()]
            print(f'{station}: {len(healthy)}/{len(entries)} audio endpoints passed')
            if healthy and existing not in healthy:
                rows[station] = {'url': healthy[0], 'verifiedAt': timestamp}
    return {'version': 1, 'stations': rows}


if __name__ == '__main__':
    previous = json.loads(FEED.read_text())
    result = update(previous)
    if result != previous and '--dry-run' not in sys.argv:
        FEED.write_text(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + '\n')
