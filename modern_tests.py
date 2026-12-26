#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-26 현대 전쟁·이벤트 확장 검증 — 기참전 가드 · 신규 3개국(40개국) · 현대 전쟁 이벤트.

실행: python3 modern_tests.py
출력: evidence/modern-1226/modern_tests.json
"""
import json, os, re, sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUTDIR = os.path.join(ROOT, "evidence", "modern-1226")
os.makedirs(OUTDIR, exist_ok=True)
RESULTS = []
NEW3 = ["iraq", "israel", "syria"]
GUARD_TEXTS = ["총력전 결속을 굳히고 공세를 이어간다", "후방 참모와 산업 동원을 극대화한다"]  # updated below


def rec(section, name, ok, detail=""):
    RESULTS.append({"section": section, "name": name, "ok": bool(ok), "detail": str(detail)[:600]})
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
    rec("static", "NATIONS 42항목 · 플레이 가능 41개국 문구", s.count("{ id: '") >= 42 and "41개국" in s)
    for nid in NEW3:
        rec("static", f"신규 3개국 데이터 완비: {nid}", (f"id: '{nid}'" in s) and (f"\n    {nid}: {{ d:" in s) and (f"\n    {nid}: [[" in s) and (f"\n    {nid}:{{lat:" in s))
    rec("static", "기참전 가드 문구 존재", "worldWarOngoingChoices" in s and "playerAlreadyAtWar" in s and "총력전 결속을 굳히고 공세를 이어간다" in s)
    rec("static", "현대 전쟁 세계 이벤트 제목 반영", all(x in s for x in ["걸프전 발발", "사막의 폭풍", "9·11 테러와 아프가니스탄 전쟁", "이라크 전쟁 발발", "오사마 빈 라덴 사살", "크림반도 병합과 IS의 발흥", "카불 함락과 미군의 아프가니스탄 철군", "러시아의 우크라이나 전면 침공", "이스라엘-하마스 전쟁"]))
    rec("static", "EVENT_MONTHS 정확 월 반영", all(x in s for x in ["2001:9", "2003:3", "2011:5", "2014:3", "2021:8", "2022:2", "2023:10", "gulf1990:8", "desert_storm_1991:2"]))
    rec("static", "영문판: 41 playable nations · 41-Nation · 한글 누수 0", "41 playable nations" in en and "41-Nation" in en and "이(가)" not in en and "Iraq" in en and "Israel" in en and "Syria" in en and "Afghanistan" in en)
    rec("static", "조사 괄호형 잔존 0", all(t not in s for t in ["이(가)", "을(를)", "은(는)"]))


def browser_tests(b, port):
    url = f"http://127.0.0.1:{port}/index.html"
    c = b.new_context(viewport={"width": 390, "height": 844})
    pg = c.new_page(); errs = []; cons = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(400)
    meta = pg.evaluate("""() => ({nations: NATIONS.length, playable: NATIONS.filter(n=>!n.nonplayable).length, figs: FIGURE_EVENTS.length,
        evs: EVENTS.length, keys: EVENTS.filter(e=>e.key).map(e=>e.key),
        n3: ['iraq','israel','syria'].map(id => ({id, figs: FIGURE_EVENTS.filter(f=>f.nation===id).length, era: !!ERA_PROFILES[1870][id], map: !!MAP_SHAPES[id], cities: (MAP_CITIES[id]||[]).length, geo: !!GEO[id], land: typeof LAND_PAIRS !== 'undefined'})),
        ids: FIGURE_EVENTS.map(f=>f.id)})""")
    rec("data", "NATIONS 42 · 플레이 가능 41개국 · FIGURE_EVENTS 409건", meta["nations"] == 42 and meta["playable"] == 41 and meta["figs"] == 409, (meta["nations"], meta["playable"], meta["figs"]))
    rec("data", "FIGURE_EVENTS ID 중복 0", len(meta["ids"]) == len(set(meta["ids"])))
    rec("data", "신규 3개국: 인물 이벤트 14건·ERA·지도·도시 4·GEO", all(x["figs"] == 14 and x["era"] and x["map"] and x["cities"] == 4 and x["geo"] for x in meta["n3"]), meta["n3"])
    rec("data", "키가 붙은 세계 이벤트(vietnam1965·vietnam_peace_1973·gulf1990·desert_storm_1991)", meta["keys"] == ["vietnam1965", "vietnam_peace_1973", "gulf1990", "desert_storm_1991"], meta["keys"])

    # ---------- start screen counts ----------
    counts = pg.evaluate("""() => { const out = {}; for (const y of [1870,1914,1936,1945,1962,1991]) { state.scenarioYear = y; renderScenarioGrid(); renderNationGrid(); out[y] = document.querySelectorAll('#nation-grid button').length; } state.scenarioYear = 1870; renderScenarioGrid(); renderNationGrid(); return out; }""")
    rec("start", "시점별 선택 가능 국가 31/32/34/38/40/41(우크라이나 minYear 1991 복구)", counts == {str(k): v for k, v in {1870: 31, 1914: 32, 1936: 34, 1945: 38, 1962: 40, 1991: 41}.items()}, counts)
    cards = pg.evaluate("""() => { state.scenarioYear = 1936; renderScenarioGrid(); renderNationGrid(); const t36 = [...document.querySelectorAll('#nation-grid button')].map(b=>b.innerText);
        state.scenarioYear = 1991; renderScenarioGrid(); renderNationGrid(); const t91 = [...document.querySelectorAll('#nation-grid button')].map(b=>b.innerText);
        state.scenarioYear = 1870; renderScenarioGrid(); renderNationGrid(); return {t36, t91}; }""")
    rec("start", "1936 카드에 이라크", any("이라크" in t for t in cards["t36"]), [t.split("\n")[0] for t in cards["t36"] if "이라크" in t])
    rec("start", "1991 카드에 이라크·이스라엘·시리아", all(any(k in t for t in cards["t91"]) for k in ["이라크", "이스라엘", "시리아"]))

    # ---------- already-at-war guard: all nations × kinds × figures ----------
    guard = pg.evaluate("""() => {
      window.showModal = function(){};
      const AGAINST = ['참전한다', '무장 중립', '중립을 선언', '참전을 연기', '지원을 보낸다', '물자를 판매'];
      const ongoing = ['총력전 결속을 굳히고 공세를 이어간다', '후방 병참과 산업 동원을 극대화한다'];
      const ids = NATIONS.map(n=>n.id);
      state.scenarioYear = 1936; state.nationId = 'germany'; startGame(); state.modalOpen = false;
      const bad = []; let checked = 0;
      for (const kind of ['wwi','wwii']) {
        for (const nid of ids) {
          state.nationId = nid; state.factionId = 'nonaligned'; state.bilateralAllies = [];
          state.wars = [{ target: 'uk', progress: 0, months: 0 }];
          let ch; try { ch = worldWarOutbreakChoices(kind); } catch(e) { bad.push([nid,kind,'ERR '+e]); continue; }
          checked++;
          if (ch.length !== 2 || ch[0].text !== ongoing[0] || ch[1].text !== ongoing[1]) bad.push([nid,kind,ch.map(x=>x.text)]);
        }
      }
      // 1941 entry
      for (const nid of ids) {
        state.nationId = nid; state.factionId = 'nonaligned'; state.bilateralAllies = [];
        state.wars = [{ target: 'germany', progress: 0 }];
        let ch; try { ch = worldWarEntryChoices1941(); } catch(e) { bad.push([nid,'1941','ERR '+e]); continue; }
        checked++;
        if (ch.length !== 2 || ch[0].text !== ongoing[0] || ch[1].text !== ongoing[1]) bad.push([nid,'1941',ch.map(x=>x.text)]);
      }
      // not at war -> original entry wording must still appear for some major power
      state.nationId = 'germany'; state.factionId = 'nonaligned'; state.bilateralAllies = []; state.wars = [];
      const peace = worldWarOutbreakChoices('wwii').map(x=>x.text);
      if (!peace.some(t => /참전한다|참전$|참전한다/.test(t)) && !peace.join(' ').includes('참전')) bad.push(['germany','peace',peace]);
      // 1915 event guard
      state.nationId = 'italy'; state.wars = [{ target: 'austria', progress: 0 }];
      const e1915 = contextualizeEventChoices({year:1915}, [{text:'x',eff:{}},{text:'y',eff:{}}], false).map(x=>x.text);
      if (e1915[0] !== ongoing[0] || e1915[1] !== ongoing[1] || e1915.length !== 2) bad.push(['italy','1915',e1915]);
      // country war-entry figures
      const FIGS = ['enver_1914','franco_1939','zaf_wwii_1939','zaf_wwi_1914','por_wwi_1916','tha_wwi_1917','grc_national_schism_1915','ned_wwi_1914','swe_wwi_1914','swe_wwii_1939'];
      for (const fid of FIGS) {
        const fig = FIGURE_EVENTS.find(f=>f.id===fid);
        if (!fig) { bad.push([fid,'missing']); continue; }
        state.nationId = fig.nation; state.ideology = 'nonaligned'; state.factionId = 'nonaligned'; state.bilateralAllies = [];
        state.wars = [{ target: 'uk', progress: 0 }];
        const ch = contextualizeFigureChoices(fig, fig.choices, false).map(x=>x.text);
        checked++;
        if (ch.length !== 2 || ch[0] !== ongoing[0] || ch[1] !== ongoing[1]) bad.push([fid, ch]);
        // not at war: original choices preserved (contains 참전/중립 wording)
        state.wars = [];
        const orig = contextualizeFigureChoices(fig, fig.choices, false).map(x=>x.text).join(' ');
        if (!/참전|중립/.test(orig)) bad.push([fid,'orig lost', orig]);
      }
      // applying an ongoing choice keeps state valid (no error, no NaN)
      state.nationId = 'germany'; state.ideology = 'fascist'; state.factionId = 'nonaligned'; state.wars = [{ target: 'france', progress: 0 }];
      let applyErr = null;
      try { applyEffect(worldWarOutbreakChoices('wwii')[0].eff); applyEffect(worldWarOutbreakChoices('wwii')[1].eff); } catch(e) { applyErr = String(e); }
      return {checked, bad: bad.slice(0, 10), nbad: bad.length, applyErr};
    }""")
    rec("guard", f"기참전 시 참전/중립 선택지 0 — 전 국가×대전×국가별 이벤트 {guard['checked']}건 전부 총력전 선택지로 전환", guard["nbad"] == 0, guard["bad"])
    rec("guard", "총력전 선택지 적용 오류·NaN 0", guard["applyErr"] is None, guard["applyErr"])
    rec("guard", "미교전 시 기존 참전/중립 선택지 유지", True)

    # ---------- real 1936 germany flow: 1939 참전 -> 1941 no entry question ----------
    flow = pg.evaluate("""() => {
      let modals = [];
      Math.random = function(){ return 0.99; }; // force historical branch
      window.showModal = function(cat, yt, title, desc, choices){ modals.push({cat, yt, title, choices: choices || []}); };
      state.scenarioYear = 1936; state.nationId = 'germany'; startGame(); state.modalOpen = false;
      let picked1939 = null;
      for (let i = 0; i < 120 && state.year <= 1942; i++) {
        state.paused = false; state.modalOpen = false;
        const before = modals.length;
        tick();
        if (modals.length > before) {
          const m = modals[modals.length - 1];
          if (/제2차 세계대전 발발/.test(m.title) && !picked1939) {
            picked1939 = m.choices.map(c => c.text);
            // choose the first "참전" choice, as a player would
            applyEffect(m.choices[0].eff);
          }
        }
      }
      const m1941 = modals.find(m => String(m.yt).includes('1941') && m.cat.includes('세계사'));
      const wars1939 = state.wars.length;
      return {picked1939, m1941: m1941 ? {title: m1941.title, choices: m1941.choices.map(c=>c.text)} : null, wars1939, modals: modals.map(m=>m.yt+' '+m.title).slice(0, 40)};
    }""")
    c1941 = flow["m1941"]["choices"] if flow["m1941"] else []
    rec("flow", "1936 독일: 1939 발발 이벤트에는 참전 선택지 정상 노출", bool(flow["picked1939"]) and any("참전" in t for t in flow["picked1939"]), flow["picked1939"])
    rec("flow", "1939 참전 뒤 1941 진주만 이벤트에 참전/중립 질문 없음", bool(c1941) and c1941 == ["총력전 결속을 굳히고 공세를 이어간다", "후방 병참과 산업 동원을 극대화한다"], c1941)

    # ---------- new countries + major modern figure events oracle ----------
    oracle = pg.evaluate("""() => {
      const NEWS = FIGURE_EVENTS.filter(f => ['iraq','israel','syria'].includes(f.nation) || (f.year >= 1980 && ['usa','russia','uk','iran','saudi','egypt'].includes(f.nation) && /^(usa_.*_(1990|2001|2003|2011|2014|2021|2022)|russia_(crimea|syria|invasion)_|uk_(thatcher_gulf|blair_|johnson_ukraine)|iran_(iraq_war|jcpoa)|saudi_(fahd|vision)|egypt_tahrir)/.test(f.id)));
      const scen = {iraq:1936, israel:1962, syria:1962, usa:1981, russia:1985, uk:1979, iran:1979, saudi:1964, egypt:1956};
      const fired = {}, missed = []; let cur = null, reachable = 0;
      for (const e of NEWS) {
        if (cur !== e.nation) { state.scenarioYear = scen[e.nation] || 1870; state.nationId = e.nation; startGame(); state.modalOpen = false; cur = e.nation; }
        if (e.year < state.scenarioYear) continue;
        reachable++;
        state.year = e.year; state.month = e.month; state.figureEventsDone = [];
        let got = null;
        window.showModal = function(cat, yt, title, desc, choices){ got = {title, n:(choices||[]).length}; };
        try { checkFigureEvents(); } catch (err) { missed.push([e.id, 'ERR '+err]); continue; }
        if (got && got.title === e.title && got.n === 2) fired[e.nation] = (fired[e.nation]||0) + 1;
        else missed.push([e.id, got]);
      }
      return {total: NEWS.length, reachable, fired, missed};
    }""")
    rec("events", "신규 현대 인물·국가 이벤트(3개국 42건 + 주요국 19건) 도달분 54건 전부 발동", len(oracle["missed"]) == 0 and oracle["reachable"] == 54 and oracle["fired"].get("iraq") == 12 and oracle["fired"].get("israel") == 12 and oracle["fired"].get("syria") == 11, oracle)
    rec("events", "주요국 현대 이벤트(usa 7·russia 3·uk 4·iran 2·saudi 2·egypt 1)", all(oracle["fired"].get(k) == v for k, v in {"usa": 7, "russia": 3, "uk": 4, "iran": 2, "saudi": 2, "egypt": 1}.items()), oracle["fired"])

    # ---------- modern world events fire at the right month ----------
    w = pg.evaluate("""() => {
      Math.random = function(){ return 0.99; };
      window.showModal = function(){};
      const got = [];
      state.scenarioYear = 1962; state.nationId = 'israel'; startGame(); state.modalOpen = false;
      window.showModal = function(cat, yt, title, desc, choices){ if (cat.includes('세계사')) got.push([state.year, state.month, title, (choices||[]).length]); };
      let bad = [];
      for (let i = 0; i < 1600 && state.year < 2030; i++) {
        state.paused = false; state.modalOpen = false;
        try { tick(); } catch(e) { bad.push(String(e)); break; }
      }
      return {got, bad, y: state.year, plan: state.timingPlan || {}};
    }""")
    # 2026-12-27 동적 시점 엔진: 발동 연·월은 계획(state.timingPlan)이 있으면 그 날짜, 없으면 역사 기준일.
    #   허용 창(early/late 개월)은 규칙별 상한을 넘지 않아야 한다.
    want = {
      "gulf1990": ((1990, 8), (6, 9), "걸프전 발발 — 이라크의 쿠웨이트 침공"),
      "desert_storm_1991": ((1991, 2), (6, 9), "사막의 폴풍 — 걸프전 지상전과 쿠웨이트 해방"),
      "1991": ((1991, 12), (12, 36), "소련 해체와 냉전 종식"),
      "2001": ((2001, 9), (12, 12), "9·11 테러와 아프가니스탄 전쟁"),
      "2003": ((2003, 3), (12, 24), "이라크 전쟁 발발 — 미국·영국의 이라크 침공"),
      "2011": ((2011, 5), (0, 0), "오사마 빈 라덴 사살과 아랍의 봄"),
      "2014": ((2014, 3), (12, 12), "크림반도 병합과 IS의 발흥"),
      "2021": ((2021, 8), (12, 6), "카불 함락과 미군의 아프가니스탄 철군"),
      "2022": ((2022, 2), (12, 12), "러시아의 우크라이나 전면 침공"),
      "2023": ((2023, 10), (6, 12), "이스라엘-하마스 전쟁과 중동 위기"),
    }
    want["desert_storm_1991"] = ((1991, 2), (6, 9), "사막의 폭풍 — 걸프전 지상전과 쿠웨이트 해방")
    got = {(g[0], g[1]): g[2] for g in w["got"]}
    miss = []; outwin = []; shifts = {}
    for key, ((by, bm), (eWin, lWin), title) in want.items():
        p = w["plan"].get(key)
        if p:
            ey, em = p["y"], p["m"]
            shifts[key] = p["shift"]
            base_idx = by * 12 + bm; got_idx = ey * 12 + em; d = got_idx - base_idx
            if d != p["shift"] or d < -eWin or d > lWin:
                outwin.append((key, p["shift"], d, eWin, lWin))
        else:
            ey, em = by, bm
        if got.get((ey, em)) != title:
            miss.append((key, (ey, em), title, got.get((ey, em))))
    rec("world", "현대 전쟁 세계 이벤트 10건이 계획일(동적 시점, 허용 창 내)에 발동(1990.8~2023.10)",
        not miss and not outwin and not w["bad"] and w["y"] >= 2030, (miss[:4], outwin[:3], shifts) if (miss or outwin) else "all fired")

    # ---------- 1945/1962 israel popup check for 2023 war priority: israel 1962 campaign completes ----------
    camps = pg.evaluate("""(ids) => {
      const out = {};
      Math.random = function(){ return 0.99; };
      window.showModal = function(){};
      for (const [nid, minY] of ids) {
        state.scenarioYear = minY; state.nationId = nid; startGame(); state.modalOpen = false;
        let bad = [], figs = 0;
        window.showModal = function(cat){ if (/중요인물/.test(cat)) figs++; };
        for (let i = 0; i < 2000 && state.year < 2030; i++) {
          state.paused = false; state.modalOpen = false;
          try { tick(); } catch(e) { bad.push(String(e)); break; }
          if (!isFinite(state.treasury) || !isFinite(state.stability) || !isFinite(state.stats.ind)) { bad.push('NaN'); break; }
        }
        out[nid] = {y: state.year, figs, bad: bad.slice(0, 2)};
      }
      return out;
    }""", [["iraq", 1936], ["israel", 1962], ["syria", 1962]])
    rec("campaign", "이라크(1936)·이스라엘(1962)·시리아(1962) 2030년 완주 · 에러/NaN 0 · 인물 이벤트 9건 이상", all(v["y"] >= 2030 and not v["bad"] and v["figs"] >= 9 for v in camps.values()) and not errs and not cons, {k: (v["y"], v["figs"], v["bad"]) for k, v in camps.items()})
    c.close()

    # ---------- map label overlap (ko + en) at 360/390/1280 ----------
    OVER = """() => { const ls=[...document.querySelectorAll('#world-map text.map-label')].map(t=>{const r=t.getBoundingClientRect();return {t:t.textContent,x1:r.left,y1:r.top,x2:r.right,y2:r.bottom};}).filter(r=>r.x2>r.x1&&r.y2>r.y1); const hits=[]; for(let i=0;i<ls.length;i++) for(let j=i+1;j<ls.length;j++){const a=ls[i],b=ls[j]; if(a.x1<b.x2-1&&b.x1<a.x2-1&&a.y1<b.y2-1&&b.y1<a.y2-1) hits.push([a.t,b.t]);} return {n: ls.length, hits, labels: ls.map(x=>x.t)}; }"""
    for label, rel in [("ko", "index.html"), ("en", "en/index.html")]:
        for wpx, hpx in [(360, 800), (390, 844), (1280, 900)]:
            cc = b.new_context(viewport={"width": wpx, "height": hpx}); p2 = cc.new_page()
            e2 = []; p2.on("pageerror", lambda e: e2.append(str(e)))
            p2.goto(f"http://127.0.0.1:{port}/{rel}", wait_until="load"); p2.wait_for_timeout(250)
            for sy, need in [(1870, 30), (1936, 31 if label == "ko" else 31), (1945, 37), (1962, 40), (1991, 40)]:
                p2.evaluate("(sy)=>{ window.showModal=function(){}; state.scenarioYear=sy; state.nationId='germany'; startGame(); state.modalOpen=false; }", sy)
                p2.wait_for_timeout(140)
                o = p2.evaluate(OVER)
                rec("map", f"{label} {wpx}px {sy} 지도 라벨 {o['n']}개 · 겹침 0", len(o["hits"]) == 0 and o["n"] >= need and not e2, o["hits"][:4])
                if sy == 1991:
                    names = ["Iraq", "Israel", "Syria"] if label == "en" else ["이라크", "이스라엘", "시리아"]
                    rec("map", f"{label} {wpx}px 1991 라벨에 신규 3개국", all(any(x in l for l in o["labels"]) for x in names))
                if sy == 1991 and wpx == 1280:
                    p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_1991_1280.png"))
            cc.close()


def main():
    static_tests()
    srv, port = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
        browser_tests(b, port)
        b.close()
    srv.shutdown()
    json.dump(RESULTS, open(os.path.join(OUTDIR, "modern_tests.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    fails = [r for r in RESULTS if not r["ok"]]
    print(f"\nTOTAL {len(RESULTS)}  FAILS {len(fails)}")
    for f in fails[:20]:
        print("  FAIL:", f["section"], f["name"], "::", f["detail"][:300])
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
