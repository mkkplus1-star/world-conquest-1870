#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PWA 매니페스트용 스크린샷 3종 (1920×1080) — 로컬 index.html."""
import os, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUT = os.path.join(ROOT, "screenshots")
os.makedirs(OUT, exist_ok=True)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
def serve():
    h = functools.partial(Q, directory=ROOT)
    class R(socketserver.TCPServer): allow_reuse_address = True
    srv = R(("127.0.0.1", 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv, srv.server_address[1]
srv, port = serve()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load"); pg.wait_for_timeout(600)
    pg.screenshot(path=os.path.join(OUT, "screenshot-01-start-1920x1080.png"))
    pg.evaluate("""()=>{ [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.trim().startsWith('1870')).click(); }"""); pg.wait_for_timeout(80)
    pg.evaluate("""()=>{ [...document.querySelectorAll('#nation-grid button')].find(x=>x.innerText.includes('독일')||x.innerText.includes('🇩🇪')).click(); }"""); pg.wait_for_timeout(80)
    pg.evaluate("() => startGame()"); pg.wait_for_timeout(700)
    for _ in range(8):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})")
        if st['ev']:
            pg.evaluate("() => { const b=document.querySelector('#event-choices button'); if(b) b.click(); }"); pg.wait_for_timeout(130)
            pg.evaluate("() => { const b=document.querySelector('#event-choices button'); if(b && b.dataset.armed) b.click(); }"); pg.wait_for_timeout(150)
        elif st['res']:
            pg.evaluate("() => document.getElementById('result-ok').click()"); pg.wait_for_timeout(120)
        else: break
    pg.evaluate("() => setSpeed(0)"); pg.wait_for_timeout(150)
    pg.evaluate("() => { const el = document.getElementById('map-box'); el.scrollIntoView({block:'center'}); }"); pg.wait_for_timeout(200)
    pg.screenshot(path=os.path.join(OUT, "screenshot-02-world-1920x1080.png"))
    pg.evaluate("() => mapFocus('europe')"); pg.wait_for_timeout(200)
    pg.evaluate("() => mapResetView()"); pg.wait_for_timeout(100)
    pg.evaluate("() => mapFocus('europe')"); pg.wait_for_timeout(200)
    pg.screenshot(path=os.path.join(OUT, "screenshot-03-map-europe-1920x1080.png"))
    ctx.close(); b.close()
srv.shutdown(); srv.server_close()
print("screenshots done", os.listdir(OUT))
