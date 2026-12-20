#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deep action tests: provisional gov actions, ideology transition, territory actions, nuclear use."""
import sys, threading, http.server, socketserver, functools, json
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "original.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "original"
PORT = 0
OUT = []
def rec(name, ok, detail=''):
    OUT.append({'name': name, 'ok': ok, 'detail': str(detail)[:400]})
    print(('PASS' if ok else 'FAIL'), name, '::', str(detail)[:300], flush=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
def serve():
    h=functools.partial(Quiet, directory=ROOT)
    class R(socketserver.TCPServer): allow_reuse_address=True
    srv=R(('127.0.0.1',0),h)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return srv, srv.server_address[1]

def close_popups(pg, limit=30):
    tries=0
    for _ in range(limit):
        st = pg.evaluate("() => ({ev:!document.getElementById('event-modal').classList.contains('hidden'), res:!document.getElementById('result-modal').classList.contains('hidden'), end:!document.getElementById('ending-modal').classList.contains('hidden'), title: document.getElementById('event-title').innerText})")
        if st['end']: return 'ending'
        if st['ev']:
            tries += 1
            if tries > 10: return 'stuck:' + st['title']
            for _ in range(25):
                if pg.evaluate("()=>{const b=document.querySelectorAll('#event-choices button'); return b.length>0 && !b[0].disabled;}"): break
                pg.wait_for_timeout(100)
            pg.locator('#event-choices button').first.click(); pg.wait_for_timeout(60)
            if pg.evaluate("()=>!!(document.querySelector('#event-choices button')||{dataset:{}}).dataset.armed"):
                pg.wait_for_timeout(100); pg.locator('#event-choices button').first.click()
            pg.wait_for_timeout(50); continue
        if st['res']:
            for _ in range(25):
                if pg.locator('#result-ok').is_enabled(): break
                pg.wait_for_timeout(100)
            pg.locator('#result-ok').click(); pg.wait_for_timeout(50); continue
        return None
    return 'loop'

def start(pg, url, sc, nat):
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    pg.evaluate("([y])=>{ [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.trim().startsWith(String(y))).click(); }", [sc])
    pg.wait_for_timeout(50)
    pg.evaluate("""(nid)=>{ const n=NATIONS.find(x=>x.id===nid); const norm=s=>(s||'').normalize('NFC'); [...document.querySelectorAll('#nation-grid button')].find(x=>norm(x.innerText).includes(norm(n.flag))||norm(x.innerText).includes(norm(n.name.split(' ')[0]))).click(); }""", nat)
    pg.wait_for_timeout(50)
    pg.evaluate("()=>startGame()"); pg.wait_for_timeout(750)
    r = close_popups(pg)
    return r

def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=['--no-sandbox','--disable-gpu'])
        # ---- 1. provisional gov 1914 korea actions ----
        ctx = b.new_context(viewport={'width':390,'height':844}); pg = ctx.new_page()
        errs, cons = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: cons.append(m.text) if m.type=='error' else None)
        pg.add_init_script("window.setInterval=function(){return 0;};")
        r = start(pg, url, 1914, 'korea')
        rec('prov start prologue closed', r is None, r)
        rec('prov isProvisionalGov', pg.evaluate("()=>isProvisionalGov()"))
        pg.evaluate("()=>{ state.pp=500; state.treasury=5000; switchTab('diplomacy'); }"); pg.wait_for_timeout(80)
        acts = pg.evaluate("()=>[...document.querySelectorAll('#panel-diplomacy button')].filter(b=>/provisionalAction/.test(b.getAttribute('onclick')||'')).map(b=>b.getAttribute('onclick'))")
        rec('prov 5 action buttons rendered', len(acts)==5, acts)
        for a in acts:
            pg.evaluate("()=>{ state.pp=500; state.treasury=5000; }")
            pg.evaluate("(code)=>eval(code)", a); pg.wait_for_timeout(100)
            r = close_popups(pg)
            if r: rec('prov action '+a, False, r)
        after = pg.evaluate("()=>({drive: state.independenceDrive, cd: state.provisionalActionCooldowns, boost: (state.provisionalSupportBoosts||[]).length, errs:0})")
        rec('prov actions changed state', after['drive'] > 30 and len(after['cd']) >= 3, after)
        # attempt declaring war on japan before drive 65
        res = pg.evaluate("()=>{ const before=state.wars.length; declareWar('japan'); return {before, modal: !document.getElementById('event-modal').classList.contains('hidden'), title: document.getElementById('event-title').innerText}; }")
        pg.wait_for_timeout(100)
        r = close_popups(pg)
        rec('prov war blocked below 65 drive', res['before']==0 and (r is None or 'stuck' not in str(r)), res)
        rec('prov no errors', not errs and not cons, f'{errs[:2]} {cons[:2]}')
        ctx.close()

        # ---- 2. ideology campaign & transition (1870 germany) ----
        ctx = b.new_context(viewport={'width':1440,'height':900}); pg = ctx.new_page()
        errs, cons = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: cons.append(m.text) if m.type=='error' else None)
        pg.add_init_script("window.setInterval=function(){return 0;};")
        r = start(pg, url, 1870, 'germany'); rec('ger start', r is None, r)
        pg.evaluate("()=>{ state.pp=500; state.treasury=5000; switchTab('diplomacy'); const d=[...document.querySelectorAll('#panel-diplomacy details')].find(x=>x.innerText.includes('국내 이념')); if(d) d.open=true; }"); pg.wait_for_timeout(80)
        before = pg.evaluate("()=>state.popularity")
        pg.evaluate("()=>campaignIdeology('fascist')"); pg.wait_for_timeout(100); close_popups(pg)
        after = pg.evaluate("()=>state.popularity")
        rec('campaignIdeology shifts popularity', after['fascist'] > before['fascist'], f"{before['fascist']} -> {after['fascist']}")
        pg.evaluate("()=>{ state.popularity.fascist = 60; }")
        pg.evaluate("()=>attemptTransition('fascist')"); pg.wait_for_timeout(750)
        st = pg.evaluate("()=>({vis:!document.getElementById('event-modal').classList.contains('hidden'), t:document.getElementById('event-title').innerText, ch:[...document.querySelectorAll('#event-choices button')].map(b=>b.innerText.slice(0,30))})")
        rec('attemptTransition opens confirm', st['vis'] and '체제로 전환' in st['t'], st)
        if st['vis']:
            pg.locator('#event-choices button').first.click(); pg.wait_for_timeout(100)
            r = close_popups(pg)
            ideo = pg.evaluate("()=>state.ideology")
            rec('transition changes ideology', ideo == 'fascist', ideo)
        rec('ideology no errors', not errs and not cons, f'{errs[:2]} {cons[:2]}')
        ctx.close()

        # ---- 3. territory actions & nuke (1870 germany forced state) ----
        ctx = b.new_context(viewport={'width':1440,'height':900}); pg = ctx.new_page()
        errs, cons = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: cons.append(m.text) if m.type=='error' else None)
        pg.add_init_script("window.setInterval=function(){return 0;};")
        r = start(pg, url, 1870, 'germany'); rec('ger2 start', r is None, r)
        # force occupied egypt owned by player and a war with nukes
        res = pg.evaluate("""()=>({ ok: (function(){
            state.pp = 999; state.treasury = 50000; state.nukes = 5; state.tension = 80; state.warSupport = 80; state.stability = 80;
            const w = state.world.egypt; w.status = 'occupied'; w.owner = 'player'; w.occupationProgress = 100; w.independenceDrive = 20;
            state.territories = [{ id:'egypt', mode:'occupied', resistance: 30, absorbed:{civ:0,mil:0,ind:0,army:0,navy:0,mp:0} }];
            state.relations.egypt = -30;
            switchTab('diplomacy'); renderDiplomacy();
            const btns = [...document.querySelectorAll('#panel-diplomacy button')].filter(b=>/territoryAction/.test(b.getAttribute('onclick')||'')).map(b=>b.getAttribute('onclick'));
            return btns; })() })""")
        rec('occupied territory action buttons rendered', len(res['ok']) >= 2, res['ok'])
        for code in res['ok']:
            if 'puppet' in code:
                pg.evaluate("(c)=>eval(c)", code); pg.wait_for_timeout(100)
                r = close_popups(pg)
                st = pg.evaluate("()=>state.world.egypt.status")
                rec('territoryAction puppet works', st == 'puppet', f'{st} r={r}')
        # war + nuke
        pg.evaluate("()=>{ state.relations.ottoman=-60; state.tension=80; state.warSupport=85; state.stability=80; state.pp=999; }")
        pg.evaluate("()=>declareWar('ottoman')"); pg.wait_for_timeout(750); close_popups(pg)
        war = pg.evaluate("()=>state.wars.map(w=>w.target)")
        rec('war on ottoman started', 'ottoman' in war, war)
        pg.evaluate("()=>{ switchTab('diplomacy'); }"); pg.wait_for_timeout(80)
        has_nuke_btn = pg.evaluate("()=>[...document.querySelectorAll('#panel-diplomacy button')].some(b=>/confirmNuke/.test(b.getAttribute('onclick')||''))")
        rec('nuke button visible in war', has_nuke_btn)
        if has_nuke_btn:
            pg.evaluate("()=>confirmNuke('ottoman')"); pg.wait_for_timeout(750)
            st = pg.evaluate("()=>({vis:!document.getElementById('event-modal').classList.contains('hidden'), t:document.getElementById('event-title').innerText, ch:[...document.querySelectorAll('#event-choices button')].map(b=>b.innerText.slice(0,40))})")
            rec('confirmNuke modal', st['vis'], st)
            r = close_popups(pg)
            nk = pg.evaluate("()=>({nukes: state.nukes, strikes: state.nuclearStrikes, zones: (state.falloutZones||[]).length})")
            rec('nuke reduces arsenal & records strike', nk['nukes'] < 5, nk)
        rec('territory/nuke no errors', not errs and not cons, f'{errs[:2]} {cons[:2]}')
        ctx.close()
        b.close()
    srv.shutdown(); srv.server_close()
    json.dump({'target': TARGET, 'results': OUT}, open(f'{ROOT}/evidence/deep_actions_{LABEL}.json','w'), ensure_ascii=False, indent=1)
    print('TOTAL', len(OUT), 'FAILS', sum(1 for x in OUT if not x['ok']))
main()
