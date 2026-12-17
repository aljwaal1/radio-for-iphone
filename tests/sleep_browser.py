"""Mobile button, countdown, sleep stop, and online recovery integration."""
import os, threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright

with ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=Path(__file__).resolve().parents[1])) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM_BIN'],args=['--no-sandbox'])
        for width in (320,390):
            page=browser.new_page(viewport={'width':width,'height':740},is_mobile=True,has_touch=True)
            page.route('https://**',lambda route:route.abort())
            page.add_init_script("""window.onlineTest=true; window.plays=0; let paused=true;
            Object.defineProperty(navigator,'onLine',{get:()=>window.onlineTest});
            Object.defineProperty(HTMLMediaElement.prototype,'paused',{get(){return paused}});
            HTMLMediaElement.prototype.load=function(){};
            HTMLMediaElement.prototype.pause=function(){paused=true};
            HTMLMediaElement.prototype.play=function(){paused=false;plays++;return Promise.resolve()};
            Date.actualNow=Date.now;Date.now=()=>Date.actualNow()+(window.offset||0);
            """)
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.locator('.play').first.click()
            page.wait_for_function("plays===1 && document.querySelector('#bar').classList.contains('show')")
            page.locator('#sleepMinutes').select_option('15')
            assert '15:' in page.locator('#sleepRemaining').inner_text()
            page.evaluate("onlineTest=false;dispatchEvent(new Event('offline'))")
            page.evaluate("onlineTest=true;dispatchEvent(new Event('online'))")
            page.wait_for_function('plays===2')
            page.evaluate("offset=16*60000;dispatchEvent(new Event('pageshow'))")
            page.wait_for_function("!document.querySelector('#bar').classList.contains('show')")
            page.evaluate("dispatchEvent(new Event('online'))")
            assert page.evaluate('plays')==2
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.close()
        browser.close()
print('Radio 320/390: sleep expiry, offline/online reconnect, no restart after expiry, no horizontal overflow')
