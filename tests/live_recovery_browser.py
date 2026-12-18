"""A transient interruption retries once; a second interruption uses fallback."""
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

with ThreadingHTTPServer(('127.0.0.1', 0), partial(
    SimpleHTTPRequestHandler, directory=Path(__file__).resolve().parents[1]
)) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=os.environ['CHROMIUM_BIN'], args=['--no-sandbox'])
    for width in (320, 390):
        page = browser.new_page(viewport={'width': width, 'height': 740}, is_mobile=True, has_touch=True)
        page.route('https://**', lambda route: route.abort())
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
            window.playedURLs = [];
            let paused = true;
            Object.defineProperties(HTMLMediaElement.prototype, {
              paused: {get: () => paused},
              ended: {get: () => Boolean(window.endedTest)},
              error: {get: () => window.mediaErrorTest ? {code: 2} : null}
            });
            HTMLMediaElement.prototype.pause = function () { paused = true; };
            HTMLMediaElement.prototype.load = function () { window.mediaErrorTest = false; window.endedTest = false; };
            HTMLMediaElement.prototype.play = function () {
              paused = false;
              window.playedURLs.push(this.src);
              return Promise.resolve();
            };
        """)
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.locator('.play[data-station="radio-hala"]').click()
        page.wait_for_function("playedURLs.length === 1 && document.querySelector('#nowMeta').textContent.includes('بث مباشر')")
        page.locator('#sleepMinutes').select_option('15')
        page.evaluate("""window.mediaErrorTest = true;
            document.getElementById('player').dispatchEvent(new Event('error'));""")
        page.wait_for_function("playedURLs.length === 2 && document.querySelector('#nowMeta').textContent.includes('بث مباشر')", timeout=3000)
        assert page.evaluate('playedURLs[0] === playedURLs[1]')
        assert page.locator('#sleepMinutes').input_value() == '15'
        page.evaluate("""window.endedTest = true;
            document.getElementById('player').dispatchEvent(new Event('ended'));""")
        page.wait_for_function("document.querySelector('#nowMeta').textContent.includes('البث غير متاح')")
        assert page.evaluate('playedURLs.length') == 2
        assert not errors, errors
        page.close()
    browser.close()
print('Radio 320/390: current URL retried once, timer retained, fallback bounded, no uncaught errors')
