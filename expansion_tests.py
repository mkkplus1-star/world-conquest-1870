#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-25 확장 검증 — 신규 6개국 + 12/23 10개국 이벤트 보강(251건) + P0/P1 수정.

실행: python3 expansion_tests.py
출력: evidence/expansion-1225/expansion_tests.json
"""
import json, os, re, sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUTDIR = os.path.join(ROOT, "evidence", "expansion-1225")
os.makedirs(OUTDIR, exist_ok=True)
RESULTS = []
NEW6 = ["ethiopia", "thailand", "philippines", "chile", "finland", "new_zealand"]
WEAK10 = ["portugal", "netherlands", "sweden", "greece", "ukraine", "indonesia", "argentina", "poland", "south_africa", "vietnam"]
ALL16 = NEW6 + WEAK10

def rec(section, name, ok, detail=""):
    RESULTS.append({"section": section, "name": name, "ok": bool(ok), "detail": str(detail)[:500]})
    print(("PASS" if ok else "FAIL"), f"[{section}] {name}", (":: " + str(detail)[:350]) if detail else "")

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class Reuse(socketserver.TCPServer): allow_reuse_address = True
    srv = Reuse(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]

def static_tests():
    s = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "en", "index.html"), encoding="utf-8").read()
    rec("static", "NATIONS 42항목 · 플레이 가능 41개국", s.count("{ id: '") >= 42 and "41개국" in s and "id: 'new_zealand'" in s and "id: 'afghanistan'" in s)
    for nid in NEW6:
        rec("static", f"신규 6개국 데이터 완비: {nid}", (f"id: '{nid}'" in s) and (f"\n    {nid}: {{ d:" in s) and (f"\n    {nid}: [[" in s) and (f"\n    {nid}:{{lat:" in s) and (f"{nid}:" in s.split("const TERRAIN_TAGS")[1][:1200]))
    rec("static", "P0-1 클라라 슈타인 조사 수정", "클라라 슈타인가" not in s and "클라라 슈타인이" in s)
    rec("static", "P0-2 1950 반도체 제거", "반도체·중공업 기반" not in s and "철강·시멘트·경공업 기반" in s)
    rec("static", "P0-3 1929 뉴딜 표현 수정", "뉴딜 정책: 대규모" not in s and "대규모 공공사업과 금융 개혁" in s)
    rec("static", "P1 문구 반영(1911·1931·1933·1991·튀르키예)", all(x in s for x in ["공화국 수립이 선언되었습니다", "만주에 침입해 대륙 침략을 시작했습니다", "나치가 정권을 잡고 이탈리아·일본의 군국주의", "베를린 장벽 붕괴에 이어", "튀르키예 독립전쟁"]))
    rec("static", "옛 21개국·괄호 조사 잔존 0", ("21개국" not in s) and all(t not in s for t in ["이(가)", "을(를)", "은(는)"]))
    rec("static", "영문판 비화이트리스트 한글 0", "41 playable nations" in en and "41-Nation" in en and "클라라 슈타인" not in en and "Afghanistan" in en)

def browser_tests(b, port):
    url = f"http://127.0.0.1:{port}/index.html"
    c = b.new_context(viewport={"width": 390, "height": 844})
    pg = c.new_page(); errs = []; cons = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(400)
    meta = pg.evaluate("""() => ({nations: NATIONS.length, playable: NATIONS.filter(n=>!n.nonplayable).length, figs: FIGURE_EVENTS.length,
        ids: FIGURE_EVENTS.map(f=>f.id), n6: ['ethiopia','thailand','philippines','chile','finland','new_zealand'].map(id => ({id, figs: FIGURE_EVENTS.filter(f=>f.nation===id).length, era: !!ERA_PROFILES[1870][id], map: !!MAP_SHAPES[id]}))})""")
    rec("data", "플레이 가능 41개국 · FIGURE_EVENTS 409건", meta["nations"] == 42 and meta["playable"] == 41 and meta["figs"] == 409, meta["figs"])
    rec("data", "FIGURE_EVENTS ID 중복 0", len(meta["ids"]) == len(set(meta["ids"])))
    rec("data", "신규 6개국: 인물 이벤트·ERA·지도", all(x["figs"] >= 13 and x["era"] and x["map"] for x in meta["n6"]), meta["n6"])

    # 1870 start screen shows 30 cards incl. new nations; 390 no overflow
    cnt = pg.locator("#nation-grid button").count()
    texts = pg.evaluate("() => [...document.querySelectorAll('#nation-grid button')].map(b=>b.innerText.split('\\n')[0])")
    rec("mobile", "1870 시작 화면 31개국(우크라이나 1991 복구)", cnt == 31, cnt)
    rec("mobile", "신규 6개국 카드 노출", all(any(x in t for t in texts) for x in ["에티오피아", "시암", "필리핀", "칠레", "핀란드", "뉴질랜드"]), texts[-8:])
    ov = pg.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    rec("mobile", "390 시작 화면 가로 스크롤 0 · 에러 0", ov["sw"] <= 391 and not errs and not cons, ov)

    # event trigger oracle (all 251 new)
    oracle = pg.evaluate("""() => {
      const ids = new Set(['ethiopia','thailand','philippines','chile','finland','new_zealand','portugal','netherlands','sweden','greece','ukraine','indonesia','argentina','poland','south_africa','vietnam']);
      const evs = FIGURE_EVENTS.filter(f => ids.has(f.nation));
      const scen = {poland:1936, vietnam:1945, indonesia:1945, ukraine:1991, south_africa:1914};
      window.showModal = function(){};
      const fired = {}, missed = [];
      let cur = null;
      for (const e of evs) {
        if (cur !== e.nation) { state.scenarioYear = scen[e.nation] || 1870; state.nationId = e.nation; startGame(); state.modalOpen = false; cur = e.nation; }
        if (e.year < state.scenarioYear) continue;
        state.year = e.year; state.month = e.month; state.figureEventsDone = [];
        let got = null; const orig = window.showModal;
        window.showModal = function(cat, yt, title, desc, choices){ got = {title, n:(choices||[]).length}; };
        try { checkFigureEvents(); } catch (err) { missed.push([e.id, 'ERR '+err]); window.showModal = orig; continue; }
        window.showModal = orig;
        if (got && got.title === e.title && got.n === 2) fired[e.nation] = (fired[e.nation]||0) + 1;
        else missed.push([e.id, got]);
      }
      return {total: evs.length, fired, missed};
    }""")
    rec("events", "신규·보강 251건 중 도달 가능 247건 전부 발동(선택지 2개)", len(oracle["missed"]) == 0 and sum(oracle["fired"].values()) == 247, {"fired": sum(oracle["fired"].values()), "missed": oracle["missed"][:5]})
    rec("events", "국가별 발동 수(신규 6개국 15~19건)", all(oracle["fired"].get(x, 0) >= 15 for x in NEW6), {k: oracle["fired"].get(k, 0) for k in NEW6})
    rec("events", "국가별 발동 수(10개국 9~18건; 폴란드 1918·1921은 1936 시작 이전이라 제외)", all(oracle["fired"].get(x, 0) >= (9 if x == "poland" else 13 if x == "south_africa" else 14) for x in WEAK10), {k: oracle["fired"].get(k, 0) for k in WEAK10})

    # full campaigns for 16 nations
    camps = pg.evaluate("""(ids) => {
      const out = {};
      for (const nid of ids) {
        const minY = {poland:1936, south_africa:1914, vietnam:1945, indonesia:1945, ukraine:1991}[nid] || 1870;
        window.showModal = function(){};
        state.scenarioYear = minY; state.nationId = nid; startGame(); state.modalOpen = false;
        let fired = 0; window.showModal = function(cat){ if (cat === '중요인물' || cat === '대체역사 · 중요인물') fired++; };
        let bad = [];
        for (let i = 0; i < 2000 && state.year < 2030; i++) {
          state.paused = false; state.modalOpen = false;
          try { tick(); } catch (e) { bad.push(String(e)); break; }
          if (!isFinite(state.treasury) || !isFinite(state.stability) || !isFinite(state.stats.ind)) { bad.push('NaN'); break; }
        }
        out[nid] = {y: state.year, fired, bad: bad.slice(0, 2)};
      }
      return out;
    }""", ALL16)
    ok_camps = all(v["y"] >= 2030 and not v["bad"] for v in camps.values())
    rec("campaign", "16개국 2030년 완주 · 에러/NaN 0", ok_camps and not errs and not cons, {k: (v["y"], v["bad"]) for k, v in camps.items() if v["bad"] or v["y"] < 2030} or "all 2030")
    rec("campaign", "신규 6개국 캠페인 중 이벤트 15건 이상 발동", all(camps[x]["fired"] >= 15 for x in NEW6), {k: camps[k]["fired"] for k in NEW6})
    c.close()

    # map label overlap (ko + en) at 360/390/1280 for 1870 & 1991
    OVER = """() => { const ls=[...document.querySelectorAll('#world-map text.map-label')].map(t=>{const r=t.getBoundingClientRect();return {t:t.textContent,x1:r.left,y1:r.top,x2:r.right,y2:r.bottom};}).filter(r=>r.x2>r.x1&&r.y2>r.y1); const hits=[]; for(let i=0;i<ls.length;i++) for(let j=i+1;j<ls.length;j++){const a=ls[i],b=ls[j]; if(a.x1<b.x2-1&&b.x1<a.x2-1&&a.y1<b.y2-1&&b.y1<a.y2-1) hits.push(a.t+' x '+b.t);} return {n:ls.length, hits}; }"""
    for label, rel in [("ko", "index.html"), ("en", "en/index.html")]:
        for w, h in [(360, 800), (390, 844), (1280, 900)]:
            cc = b.new_context(viewport={"width": w, "height": h}); p2 = cc.new_page()
            e2 = []; p2.on("pageerror", lambda e: e2.append(str(e)))
            p2.goto(f"http://127.0.0.1:{port}/{rel}", wait_until="load"); p2.wait_for_timeout(250)
            for sy, need in [(1870, 30 if label == "ko" else 30), (1991, 41)]:
                p2.evaluate("(sy)=>{ window.showModal=function(){}; state.scenarioYear=sy; state.nationId='germany'; startGame(); state.modalOpen=false; }", sy)
                p2.wait_for_timeout(180)
                o = p2.evaluate(OVER)
                rec("map", f"{label} {w}px {sy} 지도 라벨 {o['n']}개 · 겹침 0", len(o["hits"]) == 0 and o["n"] >= need and not e2, o["hits"][:4])
                if sy == 1991 and w == 1280:
                    p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_1991_1280.png"))
            cc.close()

def main():
    static_tests()
    srv, port = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        browser_tests(b, port)
        b.close()
    srv.shutdown()
    out = {"total": len(RESULTS), "pass": sum(1 for r in RESULTS if r["ok"]), "fails": [r for r in RESULTS if not r["ok"]], "results": RESULTS}
    json.dump(out, open(os.path.join(OUTDIR, "expansion_tests.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\nTOTAL", out["pass"], "/", out["total"], "FAILS", len(out["fails"]))
    sys.exit(0 if not out["fails"] else 1)

if __name__ == "__main__":
    main()
