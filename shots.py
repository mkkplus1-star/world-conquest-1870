#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Visual evidence shots for a target html: panels, provisional gov, war, ending, mobile."""
import sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "original.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "original"
PORT = 0
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
def serve():
    h=functools.partial(Quiet, directory=ROOT)
    class R(socketserver.TCPServer): allow_reuse_address=True
    srv=R(('127.0.0.1',0),h)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return srv, srv.server_address[1]

def setup(pg, url, sc, nat):
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    pg.evaluate("""([y,n])=>{ [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.trim().startsWith(String(y))).click(); }""", [sc, nat])
    pg.wait_for_timeout(50)
    pg.evaluate("""(nid)=>{ const n=NATIONS.find(x=>x.id===nid); const norm=s=>(s||'').normalize('NFC'); [...document.querySelectorAll('#nation-grid button')].find(x=>norm(x.innerText).includes(norm(n.flag))||norm(x.innerText).includes(norm(n.name.split(' ')[0]))).click(); }""", nat)
    pg.wait_for_timeout(50)
    pg.evaluate("() => startGame()"); pg.wait_for_timeout(750)
    pg.locator('#event-choices button').first.click(); pg.wait_for_timeout(150)

def close_popups(pg):
    for _ in range(20):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), end: !document.getElementById('ending-modal').classList.contains('hidden')})")
        if st['end']: return
        if st['ev']:
            pg.wait_for_timeout(650)
            b = pg.locator('#event-choices button').first
            b.click(); pg.wait_for_timeout(80)
            armed = pg.evaluate("() => !!(document.querySelector('#event-choices button')||{dataset:{}}).dataset.armed")
            if armed: pg.wait_for_timeout(80); b.click()
            pg.wait_for_timeout(60); continue
        if st['res']:
            pg.wait_for_timeout(650); pg.locator('#result-ok').click(); pg.wait_for_timeout(60); continue
        return

def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=['--no-sandbox','--disable-gpu'])
        # 1) desktop germany 1870 panels
        for vpname, vp in (('desktop',(1440,900)), ('mobile',(390,844))):
            ctx = b.new_context(viewport={'width':vp[0],'height':vp[1]})
            pg = ctx.new_page()
            pg.add_init_script("window.setInterval=function(){return 0;};")
            setup(pg, url, 1870, 'germany')
            for tab in ('industry','focus','diplomacy','intel'):
                pg.evaluate("(t)=>switchTab(t)", tab); pg.wait_for_timeout(80)
                el = pg.locator('#panel-'+tab)
                el.scroll_into_view_if_needed(); pg.wait_for_timeout(60)
                pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_{vpname}_panel_{tab}.png")
            ctx.close()
        # 2) provisional gov 1914 korea
        ctx = b.new_context(viewport={'width':390,'height':844}); pg = ctx.new_page()
        pg.add_init_script("window.setInterval=function(){return 0;};")
        setup(pg, url, 1914, 'korea')
        pg.evaluate("()=>switchTab('diplomacy')"); pg.wait_for_timeout(100)
        pg.locator('#panel-diplomacy').scroll_into_view_if_needed(); pg.wait_for_timeout(60)
        pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_mobile_provisional_diplomacy.png")
        pg.evaluate("()=>switchTab('intel')"); pg.wait_for_timeout(100)
        pg.locator('#panel-intel').scroll_into_view_if_needed(); pg.wait_for_timeout(60)
        pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_mobile_provisional_intel.png")
        pg.evaluate("()=>switchTab('industry')"); pg.wait_for_timeout(100)
        pg.locator('#panel-industry').scroll_into_view_if_needed(); pg.wait_for_timeout(60)
        pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_mobile_provisional_industry.png")
        ctx.close()
        # 3) war state desktop: germany vs ottoman
        ctx = b.new_context(viewport={'width':1440,'height':900}); pg = ctx.new_page()
        pg.add_init_script("window.setInterval=function(){return 0;};")
        setup(pg, url, 1870, 'germany')
        pg.evaluate("()=>{ state.treasury=5000; state.pp=300; state.warSupport=70; state.stability=70; state.tension=60; state.relations.ottoman=-45; }")
        pg.evaluate("()=>declareWar('ottoman')"); pg.wait_for_timeout(750)
        close_popups(pg)
        pg.evaluate("()=>{ for(let i=0;i<24;i++){ state.paused=false; state.modalOpen=false; tick(); state.paused=true; } }")
        close_popups(pg)
        pg.evaluate("()=>{ switchTab('diplomacy'); }"); pg.wait_for_timeout(100)
        pg.locator('#panel-diplomacy').scroll_into_view_if_needed(); pg.wait_for_timeout(60)
        pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_desktop_war_diplomacy.png")
        ctx.close()
        b.close()
    srv.shutdown(); srv.server_close()
    print('shots done')
main()
