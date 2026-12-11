"""Local radio history only includes real successful playback and never auto-starts."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from os import environ
from pathlib import Path
from threading import Thread
from wave import open as wave_open
from playwright.sync_api import sync_playwright

tone=BytesIO()
with wave_open(tone,'wb') as wav:
    wav.setparams((1,2,8000,0,'NONE','not compressed'))
    wav.writeframes(b'\x00\x05\x00\xfb'*40000)

with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parents[1])) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser = (p.webkit.launch(executable_path=environ['WEBKIT_BIN']) if 'WEBKIT_BIN' in environ
                   else p.chromium.launch(executable_path=environ.get('CHROMIUM_BIN','/usr/bin/chromium'), args=['--no-sandbox']))
        width=int(environ.get('WIDTH','320'))
        page=browser.new_page(viewport={'width':width,'height':740},is_mobile=True,has_touch=True,service_workers='block')
        page.route('**/stations.js',lambda route:route.fulfill(content_type='application/javascript',body="""window.RADIO_STATIONS=[
            {id:'one',name:'الأولى',streams:['/tone.wav']},{id:'two',name:'الثانية',streams:['/tone.wav']},
            {id:'failed',name:'المتوقفة',streams:[]}
        ];"""))
        page.route('**/tone.wav',lambda route:route.fulfill(content_type='audio/wav',body=tone.getvalue()))
        page.route('https://de1.api.radio-browser.info/**',lambda route:route.fulfill(content_type='application/json',body='[]'))
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        assert page.locator('[data-filter=recent]').count()==1
        page.locator('[data-filter=recent]').click()
        assert page.locator('.card').count()==0
        page.locator('[data-filter=all]').click()
        for station in ['failed','one','two','one']:
            page.locator(f'.play[data-station={station}]').click()
            page.wait_for_function('document.querySelector(".playing .chip")?.textContent === '+ ('"البث غير متاح"' if station=='failed' else '"على الهواء"'))
        page.locator('[data-filter=recent]').click()
        assert page.locator('.play').evaluate_all('(buttons)=>buttons.map(b=>b.dataset.station)')==['one','two']
        page.reload()
        page.locator('[data-filter=recent]').click()
        assert page.locator('.play').evaluate_all('(buttons)=>buttons.map(b=>b.dataset.station)')==['one','two']
        assert page.locator('#player').evaluate('(p)=>p.paused && !p.getAttribute("src")')
        page.locator('.play[data-station=two]').click()
        page.wait_for_function('!player.paused && player.currentTime>0.05')
        page.locator('#clearRecent').click()
        assert page.locator('.card').count()==0
        assert page.locator('#player').evaluate('(p)=>!p.paused')
        page.reload()
        page.locator('[data-filter=recent]').click()
        assert page.locator('.card').count()==0
        assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
        print('Radio: failed attempt excluded, successful history ordered/deduplicated and restored, no autoplay, clear preserves playback, no overflow')
