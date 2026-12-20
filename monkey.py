#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Monkey-click every button in each panel over a short mid-game state; catch runtime errors/stuck modals."""
import sys, threading, http.server, socketserver, functools, json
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

def resolve(pg, log):
    ev_tries = 0
    for _ in range(200):
        st = pg.evaluate("() => ({ev:!document.getElementById('event-modal').classList.contains('hidden'), res:!document.getElementById('result-modal').classList.contains('hidden'), end:!document.getElementById('ending-modal').classList.contains('hidden')})")
        if st['end']: return 'ending'
        if st['ev']:
            ev_tries += 1
            if ev_tries > 12: return 'stuck'
            # wait enabled
            for _ in range(30):
                info = pg.evaluate("""() => [...document.querySelectorAll('#event-choices button')].map(b=>({dis:b.disabled, armed:!!(b.dataset&&b.dataset.armed), t:b.innerText.slice(0,40)}))""")
                if info and any(not b['dis'] for b in info): break
                pg.wait_for_timeout(100)
            if not info: return 'nochoice'
            idx = next((i for i,b in enumerate(info) if not b['dis']), 0)
            pg.locator('#event-choices button').nth(idx).click()
            pg.wait_for_timeout(60)
            if pg.evaluate("(i)=>{const b=document.querySelectorAll('#event-choices button')[i]; return b?!!(b.dataset&&b.dataset.armed):null;}", idx):
                pg.wait_for_timeout(90); pg.locator('#event-choices button').nth(idx).click()
            pg.wait_for_timeout(50); continue
        if st['res']:
            for _ in range(30):
                if pg.locator('#result-ok').is_enabled(): break
                pg.wait_for_timeout(100)
            pg.locator('#result-ok').click(); pg.wait_for_timeout(50); continue
        return None
    return 'loop'

def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    log = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=['--no-sandbox','--disable-gpu'])
        ctx = b.new_context(viewport={'width':390,'height':844})
        pg = ctx.new_page()
        errs, cons = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: cons.append(m.text) if m.type=='error' else None)
        pg.add_init_script("window.setInterval=function(){return 0;};")
        pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
        pg.evaluate("()=>startGame()"); pg.wait_for_timeout(750); resolve(pg, log)
        # advance 40 months
        for _ in range(3):
            pg.evaluate("()=>{ for(let i=0;i<40;i++){ if(state.modalOpen||!document.getElementById('event-modal').classList.contains('hidden')||!document.getElementById('result-modal').classList.contains('hidden')||!document.getElementById('ending-modal').classList.contains('hidden')) break; state.paused=false; tick(); state.paused=true; } }")
            r = resolve(pg, log)
            if r: break
        pg.evaluate("()=>{ state.treasury=20000; state.pp=900; state.stability=70; state.warSupport=70; state.tension=60; state.relations.ottoman=-40; state.relations.france=30; updateUI(); }")
        clicked = {}
        for round_i in range(3):
            for tab in ('industry','focus','diplomacy','intel'):
                pg.evaluate("(t)=>{ switchTab(t); }", tab); pg.wait_for_timeout(50)
                total = pg.evaluate("(t)=>document.querySelectorAll('#panel-'+t+' button').length", tab)
                for i in range(total):
                    # re-render panel may change; use nth i each time, skip if gone
                    pg.evaluate("(t)=>{ switchTab(t); }", tab); pg.wait_for_timeout(30)
                    n = pg.evaluate("(t)=>document.querySelectorAll('#panel-'+t+' button').length", tab)
                    if i >= n: continue
                    label = pg.evaluate("([t,i])=>{ const b=document.querySelectorAll('#panel-'+t+' button')[i]; return {txt:(b.innerText||'').replace(/\\n/g,' ').slice(0,40), dis:b.disabled, vis:b.offsetParent!==null}; }", [tab, i])
                    if label['dis'] or not label['vis']: continue
                    key = (tab, label['txt'])
                    clicked[key] = clicked.get(key, 0) + 1
                    try:
                        pg.evaluate("([t,i])=>{ const b=document.querySelectorAll('#panel-'+t+' button')[i]; if (b) b.scrollIntoView({block:'center'}); }", [tab, i])
                        pg.wait_for_timeout(20)
                        pg.locator(f'#panel-{tab} button').nth(i).click(timeout=2000)
                    except Exception as e:
                        log.append(f'CLICK-FAIL {tab} #{i} {label["txt"]}: ' + str(e).replace('\n',' ')[:300]); continue
                    pg.wait_for_timeout(80)
                    r = resolve(pg, log)
                    if r == 'stuck':
                        log.append(f'STUCK MODAL after clicking [{tab}] {label["txt"]}: ' + pg.evaluate("()=>document.getElementById('event-title').innerText"))
                        pg.reload(wait_until='load'); pg.wait_for_timeout(150)
                        break
                    if r == 'ending':
                        log.append(f'ENDING triggered by clicking [{tab}] {label["txt"]}')
                        break
                    # keep resources topped up for next clicks
                    pg.evaluate("()=>{ state.treasury=Math.max(state.treasury, 20000); state.pp=Math.max(state.pp, 900); state.stability=Math.max(state.stability, 60); state.warSupport=Math.max(state.warSupport, 60); }")
                    if errs:
                        log.append(f'PAGEERROR after [{tab}] {label["txt"]}: ' + ' | '.join(errs[:3])[:500]); errs.clear()
                    if cons:
                        log.append(f'CONSOLE after [{tab}] {label["txt"]}: ' + ' | '.join(cons[:2])[:300]); cons.clear()
        out = {'target': TARGET, 'label': LABEL, 'log': log, 'clicked': {f'{k[0]}::{k[1]}': v for k, v in clicked.items()}, 'errors': errs, 'console': cons}
        json.dump(out, open(f'{ROOT}/evidence/monkey_{LABEL}.json','w'), ensure_ascii=False, indent=1)
        print('clicked types:', len(clicked), 'total clicks:', sum(clicked.values()))
        print('LOG', len(log))
        for l in log: print(' ', l)
        b.close()
    srv.shutdown(); srv.server_close()
main()
