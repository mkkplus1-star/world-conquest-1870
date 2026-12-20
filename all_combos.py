#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exhaustively start game for every (scenario, available nation) combo and tick 24 months each."""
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

def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    fails = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=['--no-sandbox','--disable-gpu'])
        ctx = b.new_context(viewport={'width':1280,'height':800}); pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append('console:'+m.text) if m.type=='error' else None)
        pg.add_init_script("window.setInterval=function(){return 0;};")
        pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
        combos = pg.evaluate("""()=>{ const out=[]; SCENARIOS.forEach(s=>NATIONS.forEach(n=>{ if (nationAvailableAt(n.id, s.year)) out.push([s.year, n.id]); })); return out; }""")
        print('combos:', len(combos))
        for y, nid in combos:
            errs.clear()
            r = pg.evaluate("""([y,nid])=>{
                clearModalQueue();
                state.scenarioYear = y; state.nationId = nid; state.randomPick = {scenario:false, nation:false};
                startGame();
                const pro = {vis: !document.getElementById('event-modal').classList.contains('hidden'), cat: document.getElementById('event-category').innerText, title: document.getElementById('event-title').innerText};
                // click through prologue by simulation: clearModalQueue
                clearModalQueue();
                let bad = [];
                const chk=(k,v)=>{ if (typeof v==='number' && !Number.isFinite(v)) bad.push(k+'='+v); };
                ['pp','treasury','stability','warSupport','tension'].forEach(k=>chk(k,state[k]));
                ['army','navy','ind','dip'].forEach(k=>chk('stats.'+k, state.stats[k]));
                // tick 24 months with modal queue cleared each tick
                for (let i=0;i<24;i++){ clearModalQueue(); state.paused=false; state.modalOpen=false; tick(); }
                clearModalQueue();
                return {pro, bad, y: state.year, m: state.month, name: state.nation && state.nation.name, prov: isProvisionalGov(), col: isColonialPlayer(),
                        war: (state.wars||[]).length, panels: ['focus','industry','diplomacy','intel'].map(k=>document.getElementById('panel-'+k).innerHTML.length)};
            }""", [y, nid])
            if errs or r['bad'] or not r['name'] or min(r['panels']) < 50:
                fails.append({'combo': f'{y} {nid}', 'errs': errs[:3], 'r': r})
        b.close()
    srv.shutdown(); srv.server_close()
    out = {'target': TARGET, 'combos': len(combos), 'fails': fails}
    json.dump(out, open(f'{ROOT}/evidence/all_combos_{LABEL}.json','w'), ensure_ascii=False, indent=1)
    print('FAILS', len(fails))
    for f in fails[:20]: print(' -', f)
main()
