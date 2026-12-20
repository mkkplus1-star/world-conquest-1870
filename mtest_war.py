#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전쟁 화살표·점령 빗금·확대/드래그·지역 포커스 클릭 확인."""
import os, json, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUT = os.path.join(ROOT, "evidence", "maptest_war")
os.makedirs(OUT, exist_ok=True)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class R(socketserver.TCPServer): allow_reuse_address = True
    srv = R(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]
def close_popups(pg):
    for _ in range(30):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})")
        if st['ev']:
            pg.evaluate("() => { const b=document.querySelector('#event-choices button'); if(b) b.click(); }"); pg.wait_for_timeout(120)
            pg.evaluate("() => { const b=document.querySelector('#event-choices button'); if(b && b.dataset.armed) b.click(); }"); pg.wait_for_timeout(160)
        elif st['res']:
            pg.evaluate("() => document.getElementById('result-ok').click()"); pg.wait_for_timeout(120)
        else: return
srv, port = serve(); url = f"http://127.0.0.1:{port}/index.html"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console:"+m.text) if m.type=="error" else None)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    # 국가 클릭 확인(시작 화면): 시점 1870 → 국가(독일) 클릭 → 시작
    pg.evaluate("""()=>{ [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.trim().startsWith('1870')).click(); }"""); pg.wait_for_timeout(80)
    pg.evaluate("""()=>{ [...document.querySelectorAll('#nation-grid button')].find(x=>x.innerText.includes('독일')||x.innerText.includes('🇩🇪')).click(); }"""); pg.wait_for_timeout(80)
    sel = pg.evaluate("() => ({nationId: state.nationId, scenarioYear: state.scenarioYear})")
    pg.evaluate("() => startGame()"); pg.wait_for_timeout(700); close_popups(pg)
    pg.evaluate("() => setSpeed(0)")
    # 전쟁 상태 구성: 오스만 상대로 선전포고 + 점령 도시/영토 추가
    pg.evaluate("""()=>{ state.treasury=5000; state.pp=300; state.warSupport=70; state.stability=70; state.tension=60; state.relations.ottoman=-45; }""")
    pg.evaluate("() => declareWar('ottoman')"); pg.wait_for_timeout(600); close_popups(pg)
    pg.evaluate("() => { for(let i=0;i<18;i++){ state.paused=false; state.modalOpen=false; tick(); state.paused=true; } }"); pg.wait_for_timeout(200); close_popups(pg)
    pg.evaluate("""()=>{ const w=(state.wars||[]).find(x=>x.target==='ottoman'); if(w){ w.capturedCities=['이스탄불']; } state.territories=(state.territories||[]).concat([{id:'saudi',mode:'occupied',share:1,resistance:40,absorbed:1}]); renderMap(); updateUI(); }""")
    pg.wait_for_timeout(200)
    info = pg.evaluate("""() => ({warArrows: document.querySelectorAll('.war-arrow').length, supply: document.querySelectorAll('.supply-line').length, captured: document.querySelectorAll('.captured-marker').length, stripes: [...document.querySelectorAll('#world-map path')].filter(p=>p.getAttribute('fill')==='url(#occupiedStripes)').length})""")
    print('war info', json.dumps(info), 'sel', sel, 'errs', errs)
    card = pg.locator("#map-box").locator("xpath=.."); card.scroll_into_view_if_needed(); pg.wait_for_timeout(150)
    card.screenshot(path=os.path.join(OUT, "desktop_war_world.png"))
    pg.locator("#map-box").screenshot(path=os.path.join(OUT, "desktop_war_world_box.png"))
    # 포커스 버튼 실제 클릭
    pg.evaluate("() => mapFocus('world')"); pg.wait_for_timeout(100)
    pg.get_by_role("button", name="유럽").click(); pg.wait_for_timeout(200)
    vb1 = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    pg.locator("#map-focus-europe").screenshot(path=os.path.join(OUT, "btn_europe.png")) if False else None
    card.screenshot(path=os.path.join(OUT, "desktop_war_europe.png"))
    # zoom + / - 버튼
    pg.get_by_role("button", name="지도 확대").click(); pg.wait_for_timeout(120)
    vb2 = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    pg.get_by_role("button", name="초기화").click(); pg.wait_for_timeout(120)
    vb3 = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    # 드래그 팬(유럽 포커스 후 좌표 이동)
    pg.get_by_role("button", name="유럽").click(); pg.wait_for_timeout(120)
    vbefore = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    box = pg.locator("#world-map").bounding_box()
    cx, cy = box["x"]+box["width"]/2, box["y"]+box["height"]/2
    pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx+120, cy+40, steps=8); pg.mouse.up(); pg.wait_for_timeout(150)
    vafter = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    print('focus/zoom/pan:', vb1, '|', vb2, '|', vb3, '| pan', vbefore, '->', vafter)
    print('errors:', errs)
    ctx.close(); b.close()
srv.shutdown(); srv.server_close()
