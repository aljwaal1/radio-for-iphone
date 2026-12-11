"""End-to-end playback regression: python tests/radio_playback.py (Playwright + Chromium)."""
import io
import math
import os
from pathlib import Path
import struct
import wave

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'http://127.0.0.1:18744'

def test():
    tone = io.BytesIO()
    with wave.open(tone, 'wb') as wav:
        wav.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
        wav.writeframes(b''.join(struct.pack('<h', int(500 * math.sin(i * .22))) for i in range(80000)))
    short = io.BytesIO()
    with wave.open(short, 'wb') as wav:
        wav.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
        wav.writeframes(b''.join(struct.pack('<h', int(500 * math.sin(i * .22))) for i in range(16000)))
    with sync_playwright() as p:
        executable = os.environ.get('CHROMIUM_EXECUTABLE')
        engine = os.environ.get('RADIO_ENGINE', 'chromium')
        browser = p.webkit.launch() if engine == 'webkit' else p.chromium.launch(executable_path=executable, args=['--no-sandbox'])
        width = int(os.environ.get('RADIO_WIDTH', '320'))
        page = browser.new_page(viewport={'width': width, 'height': 640},
                                is_mobile=True, has_touch=True, service_workers='block')
        page.add_init_script("""window.mediaActions = {};
          window.media = {setActionHandler: (name, cb) => mediaActions[name] = cb};
          Object.defineProperty(navigator, 'mediaSession', {value: window.media});
          window.MediaMetadata = class { constructor(data) { Object.assign(this,data); } };
          window.pendingDirectory = [];
          const networkFetch=window.fetch;
          window.fetch = (url, options) => String(url).startsWith('https://de1.api.radio-browser')
            ?new Promise(resolve => { pendingDirectory.push(resolve); }):networkFetch(url, options);
          window.feedFailure=false;
          window.feedV2=false;
        """)
        def route(req):
            url = req.request.url
            if url == ORIGIN + '/':
                req.fulfill(path=ROOT/'index.html', content_type='text/html')
            elif url == ORIGIN + '/catalog.js':
                req.fulfill(path=ROOT/'catalog.js', content_type='text/javascript')
            elif url == ORIGIN + '/streams.v1.json':
                feed = '{"version":1,"stations":{"local":{"url":"/other.wav","verifiedAt":"2026-12-11T08:00:00Z"}}}'
                if page.evaluate('window.feedV2'):
                    feed = '{"version":1,"stations":{"local":{"url":"/new.wav","verifiedAt":"2026-12-11T09:00:00Z"}}}'
                req.fulfill(status=503 if page.evaluate('window.feedFailure') else 200,
                            body=feed,content_type='application/json')
            elif url == ORIGIN + '/stations.js':
                req.fulfill(content_type='text/javascript', body="""window.RADIO_STATIONS = [
                  {id:'lookup', name:'المحطة الأولى', queries:['first'],color:'#0f766e',streams:[]},
                  {id:'local', name:'المحطة الثانية', freq:'102.1 FM', color:'#334155', streams:['/tone.wav']},
                  {id:'fallback', name:'المحطة الثالثة', queries:['third'], color:'#334155',
                   streams:['/invalid.wav','/tone.wav']}
                ];""")
            elif url in (ORIGIN + '/tone.wav', ORIGIN + '/other.wav', ORIGIN + '/new.wav'):
                req.fulfill(body=(short if url.endswith('/other.wav') else tone).getvalue(), content_type='audio/wav')
            elif url == ORIGIN + '/invalid.wav':
                req.fulfill(body='not audio', content_type='audio/wav')
            else:
                req.abort()
        page.route('**/*', route)
        page.goto(ORIGIN + '/')
        page.locator('.card').nth(0).locator('.play').click()
        page.wait_for_function('pendingDirectory.length === 1')
        # Legacy code will wrongly restore this canceled directory request.
        page.locator('.card').nth(0).locator('.play').click()
        page.evaluate("pendingDirectory.shift()({json: async () => [{url:'/tone.wav'}]})")
        page.wait_for_timeout(400)
        assert not page.locator('#bar').is_visible(), 'Canceled station became visible after slow API reply'
        assert page.locator('#player').evaluate("(p) => p.paused && !p.getAttribute('src')"), 'Canceled stream resumed'
        page.get_by_role('button', name='تشغيل المحطة الأولى').click()
        page.wait_for_function('pendingDirectory.length === 1')
        page.get_by_role('button', name='تشغيل المحطة الثانية').click()
        page.wait_for_function("media.metadata?.title === 'المحطة الثانية' && !player.paused")
        page.evaluate("pendingDirectory.shift()({json: async () => [{url:'/tone.wav'}]})")
        page.wait_for_function("media.metadata?.title === 'المحطة الثانية' && !player.paused")
        page.get_by_role('button', name='إيقاف', exact=True).click()
        assert page.get_by_role('button', name='تشغيل المحطة الثانية').evaluate(
            '(button) => document.activeElement === button')

        page.get_by_role('button', name='تشغيل المحطة الثانية').click()
        page.wait_for_function("media.metadata?.title === 'المحطة الثانية' && !player.paused")
        page.wait_for_function('player.currentTime > 0.05')
        assert page.locator('html').get_attribute('dir') == 'rtl'
        assert page.evaluate(f'document.documentElement.scrollWidth === {width}')
        assert page.locator('#nowMeta').inner_text().startswith('102.1')
        assert 'رابط محدّث' in page.locator('#nowSource').inner_text()
        now_fav = page.get_by_role('button', name='مفضلة المشغّل')
        assert now_fav.get_attribute('aria-pressed') == 'false'
        now_fav.click()
        assert now_fav.get_attribute('aria-pressed') == 'true'
        assert page.get_by_role('button', name='المفضلة: المحطة الثانية').get_attribute('aria-pressed') == 'true'
        assert page.locator('#player').evaluate("(p) => !p.paused && p.currentSrc.endsWith('/other.wav')")
        now_fav.click()
        page.evaluate("player.dispatchEvent(new Event('waiting'))")
        assert 'جارٍ استعادة الصوت' in page.locator('#nowMeta').inner_text()
        page.evaluate("player.dispatchEvent(new Event('playing'))")
        assert 'بث مباشر' in page.locator('#nowMeta').inner_text()
        page.evaluate('mediaActions.pause()')
        page.wait_for_function("media.playbackState === 'paused' && player.paused")
        assert page.get_by_role('button', name='استئناف', exact=True).is_visible()
        page.get_by_role('button', name='استئناف', exact=True).click()
        page.wait_for_function("media.playbackState === 'playing' && !player.paused")
        page.evaluate('mediaActions.stop()')
        page.wait_for_function("media.metadata === null && media.playbackState === 'none'")
        assert page.locator('#player').evaluate("(p) => p.paused && !p.getAttribute('src')")
        page.evaluate('''(() => {
          const play = player.play.bind(player);
          player.play = () => {
            player.play = play;
            return Promise.reject(new DOMException('Tap required', 'NotAllowedError'));
          };
        })()''')
        page.get_by_role('button', name='تشغيل المحطة الثانية').click()
        page.wait_for_function("media.playbackState === 'paused' && player.paused")
        assert 'اضغط استئناف' in page.get_by_role('status').inner_text()
        page.get_by_role('button', name='استئناف', exact=True).click()
        page.wait_for_function("media.playbackState === 'playing' && !player.paused")
        page.evaluate('mediaActions.stop()')
        page.get_by_role('button', name='تشغيل المحطة الثالثة').click()
        page.wait_for_function("media.metadata?.title === 'المحطة الثالثة' && !player.paused")
        assert page.locator('#player').evaluate("(player) => player.currentSrc.endsWith('/tone.wav')")
        for control in page.locator('#bar button').all():
            bounds = control.bounding_box()
            assert bounds and bounds['height'] >= 44
            assert bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= width

        page.get_by_role('button', name='تحديث الروابط').click()
        page.wait_for_function("!document.querySelector('#refreshLinks').disabled")
        assert page.locator('#player').evaluate("(player) => player.currentSrc.endsWith('/tone.wav') && !player.paused")
        page.evaluate('mediaActions.stop()')
        page.get_by_role('button', name='تشغيل المحطة الثانية').click()
        page.wait_for_function("player.currentSrc.endsWith('/other.wav') && !player.paused")
        page.evaluate('window.feedV2=true')
        page.get_by_role('button', name='تحديث الروابط').click()
        page.wait_for_function("!document.querySelector('#refreshLinks').disabled")
        assert page.locator('#player').evaluate("(player) => player.currentSrc.endsWith('/other.wav') && !player.paused")
        # A newly verified endpoint is used only after the current genuine media source ends.
        page.wait_for_function("player.currentSrc.endsWith('/new.wav') && !player.paused", timeout=7000)
        page.evaluate('window.feedFailure=true; mediaActions.stop()')
        page.get_by_role('button', name='تحديث الروابط').click()
        page.wait_for_function("!document.querySelector('#refreshLinks').disabled")
        assert 'تعذّر التحديث' in page.get_by_role('status').inner_text()
        search = page.get_by_role('searchbox')
        search.fill('١٠٢.١')
        assert page.locator('.card').count()==1
        page.get_by_role('button', name='المفضلة: المحطة الثانية').click()
        search.fill('')
        page.get_by_role('button', name='المفضلة', exact=True).click()
        assert page.locator('.card').count()==1
        assert page.evaluate("JSON.parse(localStorage.getItem('favRadio'))[0]==='local'")
        assert page.evaluate('pendingDirectory.length === 0'), 'Known fallback should precede API'
        page.get_by_role('button', name='تشغيل المحطة الثانية').click()
        page.wait_for_function("player.currentSrc.endsWith('/new.wav') && !player.paused")
        page.wait_for_function("playback.phase === 'playing'")
        # Real audio player with explicit network-stall signals. Accelerate the foreground
        # watchdog only; ordinary startup/playback timers remain real.
        page.evaluate('''(() => {
          const original = window.setTimeout;
          window.setTimeout = (cb, t, ...args) => original(cb, t === 9000 ? 80 : t, ...args);
          Object.defineProperty(player, 'readyState', {configurable:true, value:2});
          Object.defineProperty(player, 'currentTime', {configurable:true, value:0});
          player.dispatchEvent(new Event('waiting'));
          window.setTimeout = original;
        })()''')
        page.wait_for_function("player.currentSrc.endsWith('/tone.wav') && !player.paused", timeout=3000)
        page.evaluate("delete player.readyState; delete player.currentTime")
        assert 'رابط المحطة' in page.locator('#nowSource').inner_text()
        print(f'PASS: {engine} RTL {width}px; stream switching and buffering recovery; source and favorite controls')
        if os.environ.get('RADIO_SCREENSHOT'):
            page.screenshot(path=os.environ['RADIO_SCREENSHOT'])
        browser.close()

if __name__ == '__main__':
    test()
