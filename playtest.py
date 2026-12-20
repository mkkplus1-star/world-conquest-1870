#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automated playtest for world-conquest-1870.
Usage: python3 playtest.py <target.html> <label> [full|short]
"""
import sys, os, json, random, threading, http.server, socketserver, functools, time
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "original.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "original"
MODE = sys.argv[3] if len(sys.argv) > 3 else "short"
PORT = 0

# (scenarioYear, nationId, shortTicks, fullCampaign, seed)
CASES = [
    (1870, "germany", 160, True, 11),
    (1870, "korea",   220, True, 12),
    (1914, "korea",   240, False, 13),   # provisional gov
    (1936, "japan",   240, True, 14),
    (1945, "korea",   260, True, 15),
    (1945, "india",   120, False, 16),   # colonial
    (1962, "usa",     200, True, 17),
    (1991, "russia",  160, True, 18),
    (1870, "uk",      120, False, 19),
    (1945, "north_korea", 200, False, 20),
]

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class Reuse(socketserver.TCPServer):
        allow_reuse_address = True
    global PORT
    srv = Reuse(("127.0.0.1", 0), h)
    PORT = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

JS_SNAP = """() => {
  const vis = id => { const e = document.getElementById(id); return !!e && !e.classList.contains('hidden'); };
  return {
    year: state.year, month: state.month, nationId: state.nationId,
    pp: Math.round(state.pp), treasury: Math.round(state.treasury), stability: Math.round(state.stability),
    warSupport: Math.round(state.warSupport), tension: Math.round(state.tension),
    stats: state.stats, wars: (state.wars||[]).length, aiWars: (state.aiWars||[]).length,
    eventVis: vis('event-modal'), resultVis: vis('result-modal'), endingVis: vis('ending-modal'),
    eventTitle: vis('event-modal') ? document.getElementById('event-title').innerText : null,
    eventCat: vis('event-modal') ? document.getElementById('event-category').innerText : null,
    resultTitle: vis('result-modal') ? document.getElementById('result-title').innerText : null,
    endingTitle: vis('ending-modal') ? document.getElementById('ending-title').innerText : null,
    endingScore: vis('ending-modal') ? document.getElementById('ending-stats').innerText.replace(/\\n/g,' | ') : null,
    modalOpen: state.modalOpen,
  };
}"""

JS_BATCH = """(limit) => {
  const vis = id => { const e = document.getElementById(id); return !!e && !e.classList.contains('hidden'); };
  const bad = () => { const out=[]; const chk=(k,v)=>{ if (typeof v==='number' && !Number.isFinite(v)) out.push(k+'='+v); };
     ['pp','treasury','stability','warSupport','tension','civ','mil','mp','researchPts','independenceDrive','sanctions','isolation'].forEach(k=>chk(k,state[k]));
     ['army','navy','ind','dip'].forEach(k=>chk('stats.'+k,state.stats&&state.stats[k]));
     (state.wars||[]).forEach((w,i)=>{ chk('war'+i+'.progress',w.progress); });
     return out; };
  let n = 0; const badList = [];
  for (; n < limit; n++) {
    if (vis('event-modal') || vis('result-modal') || vis('ending-modal') || state.modalOpen) break;
    state.paused = false; tick(); state.paused = true;
    if (n % 12 === 0) { const b = bad(); if (b.length) badList.push((state.year+'-'+state.month)+': '+b.join(',')); }
    if (vis('event-modal') || vis('result-modal') || vis('ending-modal') || state.modalOpen) break;
  }
  const txt = document.body.innerText || '';
  const re = /NaN|undefined|Infinity|\\[object Object\\]/g; let m; const leaks = [];
  while ((m = re.exec(txt)) && leaks.length < 6) leaks.push(txt.slice(Math.max(0, m.index-30), m.index+30).replace(/\\n/g,' '));
  return {n, y: state.year, m: state.month, badList, leaks};
}"""

def resolve_modals(pg, rng, log):
    resolved = 0
    for _ in range(200):
        snap = pg.evaluate(JS_SNAP)
        if snap['endingVis']:
            return resolved
        if snap['eventVis']:
            pg.wait_for_timeout(640)
            info = pg.evaluate("""() => [...document.querySelectorAll('#event-choices button')].map(b => ({disabled: b.disabled, armed: !!(b.dataset&&b.dataset.armed), text: b.innerText.slice(0,70)}))""")
            avail = [i for i, b in enumerate(info) if not b['disabled']]
            if not avail:
                pg.wait_for_timeout(300)
                continue
            idx = rng.choice(avail)
            btns = pg.locator('#event-choices button')
            try:
                btns.nth(idx).click(timeout=3000)
            except Exception as e:
                log.append('WARN click choice failed: %s (%s)' % (e, snap['eventTitle']))
                pg.wait_for_timeout(200); continue
            pg.wait_for_timeout(70)
            armed = pg.evaluate("(i) => { const b = document.querySelectorAll('#event-choices button')[i]; return b ? !!(b.dataset&&b.dataset.armed) : null; }", idx)
            if armed:
                pg.wait_for_timeout(120)
                try: btns.nth(idx).click(timeout=3000)
                except Exception as e: log.append('WARN armed click failed: %s' % e)
            resolved += 1
            pg.wait_for_timeout(50)
            continue
        if snap['resultVis']:
            pg.wait_for_timeout(640)
            try: pg.locator('#result-ok').click(timeout=3000)
            except Exception as e:
                log.append('WARN result-ok click failed: %s' % e)
                pg.wait_for_timeout(200); continue
            resolved += 1
            pg.wait_for_timeout(50)
            continue
        return resolved
    return resolved

def run_case(b, case, log, summary):
    scYear, nation, shortTicks, fullOk, seed = case
    maxTicks = 3000 if (MODE == "full") else shortTicks
    rng = random.Random(seed)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs, cons = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.type + ': ' + m.text) if m.type in ("error",) else None)
    pg.add_init_script("window.setInterval = function(){ return 0; };")
    pg.goto(f"http://127.0.0.1:{PORT}/{TARGET}", wait_until="load")
    pg.wait_for_timeout(150)
    ok = pg.evaluate("""(y) => {
        const b = [...document.querySelectorAll('#scenario-grid button')].find(x => x.innerText.trim().startsWith(String(y)));
        if (!b) return false; b.click(); return true; }""", scYear)
    if not ok:
        log.append(f'FAIL [{scYear} {nation}] scenario button not found'); ctx.close(); return
    ok = pg.evaluate("""(nid) => {
        const n = NATIONS.find(x => x.id === nid);
        const btns = [...document.querySelectorAll('#nation-grid button')];
        const norm = s => (s||'').normalize('NFC');
        const b = btns.find(x => norm(x.innerText).includes(norm(n.flag)) || norm(x.innerText).includes(norm(n.name.split(' ')[0])));
        if (!b) return false; b.click(); return true; }""", nation)
    if not ok:
        log.append(f'FAIL [{scYear} {nation}] nation button not found'); ctx.close(); return
    pg.evaluate("() => startGame()")
    pg.wait_for_timeout(100)
    resolve_modals(pg, rng, log)
    snap = pg.evaluate(JS_SNAP)
    if snap['year'] != scYear or snap['nationId'] != nation:
        log.append(f'FAIL [{scYear} {nation}] start mismatch: {snap["year"]} {snap["nationId"]}'); ctx.close(); return
    ticks = 0; modal_events = []; leak_all = []; bad_all = []
    stuck = 0
    while ticks < maxTicks:
        snap = pg.evaluate(JS_SNAP)
        if snap['endingVis'] or snap['year'] >= 2030: break
        if snap['eventVis'] or snap['resultVis']:
            if snap['eventVis']:
                modal_events.append(f"{snap['year']} {snap['eventCat']} / {snap['eventTitle']}")
            resolve_modals(pg, rng, log); continue
        if snap['modalOpen']:
            log.append(f'STUCK [{scYear} {nation}] modalOpen=true but no modal visible at {snap["year"]}-{snap["month"]}')
            break
        r = pg.evaluate(JS_BATCH, 40)
        ticks += r['n']
        for b_ in r['badList']:
            if b_ not in bad_all: bad_all.append(b_)
        for l_ in r['leaks']:
            if l_ not in leak_all: leak_all.append(l_)
        if r['n'] == 0 and not r['badList']:
            stuck += 1
            if stuck > 5:
                log.append(f'STUCK [{scYear} {nation}] tick advanced 0 at {r["y"]}-{r["m"]}'); break
        else: stuck = 0
    final = pg.evaluate(JS_SNAP)
    if leak_all: log.append(f'LEAK [{scYear} {nation}] text: {leak_all[:4]}')
    if bad_all: log.append(f'STATE-NaN [{scYear} {nation}]: {bad_all[:4]}')
    end_info = None
    if final['endingVis']:
        end_info = {'title': final['endingTitle'], 'stats': final['endingScore']}
        pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_ending_{scYear}_{nation}.png")
    summary.append({'case': f'{scYear} {nation}', 'ticks': ticks, 'year': final['year'], 'month': final['month'],
        'stats': final['stats'], 'treasury': final['treasury'], 'stability': final['stability'],
        'ending': end_info, 'modals': len(modal_events), 'modalTitles': modal_events[:20],
        'errors': errs[:5], 'console': cons[:5]})
    if errs: log.append(f'PAGEERROR [{scYear} {nation}] x{len(errs)}: ' + ' || '.join(errs[:4])[:800])
    if cons: log.append(f'CONSOLE [{scYear} {nation}] x{len(cons)}: ' + ' || '.join(cons[:4])[:500])
    ctx.close()

def main():
    srv = serve()
    log, summary = [], []
    t0 = time.time()
    only = set(int(x) for x in sys.argv[4].split(',')) if len(sys.argv) > 4 else None
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        for i, c in enumerate(CASES):
            if only is not None and i not in only: continue
            if MODE == "full" and not c[3]:
                continue
            run_case(b, c, log, summary)
        b.close()
    srv.shutdown(); srv.server_close()
    out = {'target': TARGET, 'label': LABEL, 'mode': MODE, 'elapsed': round(time.time()-t0,1), 'log': log, 'summary': summary}
    suffix = '_' + sys.argv[4].replace(',', '-') if len(sys.argv) > 4 else ''
    with open(f'{ROOT}/evidence/playtest_{LABEL}_{MODE}{suffix}.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('=== LOG (%d) ===' % len(log))
    for l in log: print(l)
    print('\n=== SUMMARY ===')
    for s in summary:
        print(s['case'], '| ticks', s['ticks'], '| end', s['year'], s['month'], '| ending', (s['ending'] or {}).get('title'), '| modals', s['modals'], '| err', len(s['errors']), len(s['console']))
    print('elapsed', out['elapsed'])

main()
