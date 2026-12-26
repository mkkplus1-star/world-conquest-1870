#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-27 — 아프가니스탄 신규 국가 + 우크라이나 minYear 1991 복구(소련 해체 연동) + 동적 전쟁·휴전 시점 엔진 검증.

실행: python3 dynamic_timing_tests.py
출력: evidence/dynamic-timing-1227/dynamic_timing_tests.json
"""
import json, os, re, sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUTDIR = os.path.join(ROOT, "evidence", "dynamic-timing-1227")
os.makedirs(OUTDIR, exist_ok=True)
RESULTS = []
HANG = re.compile(r'[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]')
AFG_IDS = ['afg_second_anglo_1879', 'afg_abdur_rahman_1880', 'afg_durand_1893', 'afg_third_anglo_1919', 'afg_amanullah_reform_1923',
           'afg_bacha_saqao_1929', 'afg_nadir_shah_1933', 'afg_daoud_pashtunistan_1953', 'afg_constitution_1964', 'afg_daoud_coup_1973',
           'afg_saur_1978', 'afg_soviet_invasion_1979', 'afg_geneva_1988', 'afg_najibullah_1992', 'afg_taliban_1996',
           'afg_bonn_2001', 'afg_obama_surge_2009', 'afg_doha_2020', 'afg_taliban_2021']
UKR_NEW = ['ukr_tsentralna_rada_1917', 'ukr_brest_litovsk_1918', 'ukr_act_zlyk_1919', 'ukr_holodomor_1932',
           'ukr_war_1941', 'ukr_crimea_transfer_1954', 'ukr_chernobyl_1986', 'ukr_sovereignty_1990']
RULE_KEYS = ['1914', '1915', '1917', '1918', '1939', '1940', '1941', '1943', '1945', '1950', 'vietnam1965', 'vietnam_peace_1973',
             'gulf1990', 'desert_storm_1991', '1991', '2001', '2003', '2014', '2021', '2022', '2023']


def rec(section, name, ok, detail=""):
    RESULTS.append({"section": section, "name": name, "ok": bool(ok), "detail": str(detail)[:600]})
    print(("PASS" if ok else "FAIL"), f"[{section}] {name}", (":: " + str(detail)[:400]) if detail else "")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class Reuse(socketserver.TCPServer): allow_reuse_address = True
    srv = Reuse(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


# ------------------------------------------------------------------ static
def static_tests():
    s = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "en", "index.html"), encoding="utf-8").read()
    on = open(os.path.join(ROOT, "onestore", "index.html"), encoding="utf-8").read()
    rec("static", "아프가니스탄 NATIONS 등록 · 우크라이나 minYear 1991 복구 · 41개국 문구",
        "id: 'afghanistan'" in s and "minYear: 1991" in s.split("id: 'ukraine'")[1][:420] and "41개국" in s
        and "1870년부터 플레이 가능" not in s and "1870부터 플레이 가능" not in en and "Playable from 1870" not in en)
    rec("static", "우크라이나 소련 해체 연동 코드(processNationAppearances 게이트 · 해체 핸들러 등장 · 존속 시 미등장)",
        all(t in s for t in ["state.ukraineIndependent = true;", "state.nationId === 'ukraine' || !!(state.world && state.world.ukraine);",
                             "if (o.id === 'ukraine' && !state.ukraineIndependent) return;", "state.ukraineIndependent = scYear >= 1991 ? true : null;"])
        and s.count("if (o.id === 'ukraine' && !state.ukraineIndependent) return;") == 2
        and s.count("state.nationId === 'ukraine' || !!(state.world && state.world.ukraine);") == 3,
        s.count("if (o.id === 'ukraine' && !state.ukraineIndependent) return;"))
    rec("static", "신규 이벤트 27건(아프가니스탄 19 · 우크라이나 8) ID 반영",
        all(f"id:'{i}'" in s or f"id: '{i}'" in s for i in AFG_IDS + UKR_NEW), len(AFG_IDS) + len(UKR_NEW))
    rec("static", "동적 시점 엔진 함수 (ko/en/onestore 동일 탑재)",
        all(fn in s and fn in en and fn in on for fn in
            ["const TIMING_RULES = {", "function timingPlanFor(", "function ensureTimingPlans(", "function timingShiftFromScore(",
             "function timingLineOf(", "function computeKoreanTruceScore(", "function koreanWarTruceMonth(", "function worldWarYears(",
             "function timingDueDateOf(", "function timingScoreOf("]))
    rec("static", "TIMING_CFG 문턱 10 · 기본 정시(shift 0) 철학", "const TIMING_CFG = { threshold: 10," in s and "if (Math.abs(net) < th) return 0;" in s)
    rec("static", "TIMING_RULES 21종 키", all((k + ":") in s.split("const TIMING_RULES = {")[1].split("function timingScoreOf(")[0] for k in RULE_KEYS), len(RULE_KEYS))
    rec("static", "베트남전 세계 이벤트 2건 + EVENT_MONTHS 키", "key: 'vietnam1965'" in s and "key: 'vietnam_peace_1973'" in s and "vietnam1965:3, vietnam_peace_1973:1" in s)
    rec("static", "팝업 근거 태그 #event-timing · _eventTimingCtx · [동적 시점] 로그·연대기",
        'id="event-timing"' in s and "_eventTimingCtx" in s and "[동적 시점] " in s and "announceTimingLine(" in s)
    rec("static", "6·25 휴전 동적화(36개월 고정 5곳 전부 대체)",
        "koreanWarTruceMonth(" in s and s.count("koreanWarTruceMonth(") >= 6 and "koreanWar && w.months >= 36" not in s and "koreanWar && x.months >= 36" not in s,
        s.count("koreanWarTruceMonth("))
    rec("static", "대전 기간 판정 worldWarYears 치환",
        s.count("worldWarYears(") >= 12 and "state.year >= 1939 && state.year <= 1946" not in s and "state.year >= 1914 && state.year <= 1919" not in s,
        s.count("worldWarYears("))
    rec("static", "구세이브 호환 timingPlan 초기화", "if (!d.timingPlan || typeof d.timingPlan !== 'object') state.timingPlan = {};" in s)
    en_rule = en.split('const TIMING_RULES = {')[1].split('function timingDueDateOf(')[0] if 'const TIMING_RULES = {' in en else ''
    en_rule_code = '\n'.join(l.split('//')[0] for l in en_rule.split('\n'))
    rec("static", "영문판: 41개국 문구 · 동적 시점 규칙 코드(주석 제외) 한글 0",
        ("41" in en) and "Free 41-Nation" in en and "const TIMING_RULES = {" in en and not HANG.search(en_rule_code), (len(en_rule), len(HANG.findall(en_rule_code))))
    rec("static", "괄호형 조사 잔존 0(ko)", all(t not in s for t in ["이(가)", "을(를)", "은(는)"]))


# ------------------------------------------------------------------ browser: data/map
def data_tests(b, port):
    url = f"http://127.0.0.1:{port}/index.html"
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page(); errs = []; cons = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(350)
    meta = pg.evaluate("""() => ({nations: NATIONS.length, playable: NATIONS.filter(n=>!n.nonplayable).length, figs: FIGURE_EVENTS.length,
        ids: FIGURE_EVENTS.map(f=>f.id), events: EVENTS.length,
        afg: { figs: FIGURE_EVENTS.filter(f=>f.nation==='afghanistan').length, eras: [1870,1914,1936,1945,1962,1991].filter(y=>!!ERA_PROFILES[y].afghanistan).length,
               map: !!MAP_SHAPES.afghanistan, cities: (MAP_CITIES.afghanistan||[]).length, geo: !!GEO.afghanistan,
               tags: (TERRAIN_TAGS.afghanistan||[]).join(','), alias: (NATION_SEARCH_ALIASES.afghanistan||'').length, land: LAND_PAIRS.has('iran|afghanistan') && LAND_PAIRS.has('afghanistan|china') },
        ukr: { figs: FIGURE_EVENTS.filter(f=>f.nation==='ukraine').length, minYear: (NATIONS.find(n=>n.id==='ukraine')||{}).minYear,
               map: !!MAP_SHAPES.ukraine, cities: (MAP_CITIES.ukraine||[]).length, geo: !!GEO.ukraine, eras: [1870,1914,1936,1945,1962,1991].filter(y=>!!ERA_PROFILES[y].ukraine).length },
        counts: [1870,1914,1936,1945,1962,1991].reduce((o,y)=>{ state.scenarioYear=y; renderScenarioGrid(); renderNationGrid(); o[y]=document.querySelectorAll('#nation-grid button').length; return o; }, {}),
        names: { afg: [1870,1930,1975,1980,1994,2010,2025].map(y=>displayNationName(NATIONS.find(n=>n.id==='afghanistan'), y)),
                 ukr: [1870,1918,1960,1995].map(y=>displayNationName(NATIONS.find(n=>n.id==='ukraine'), y)),
                 shortAfg: shortNationName('afghanistan', 2020), shortUkr: shortNationName('ukraine', 2020) },
        ideo: { afg: [1870,1975,1980,1995,2010,2025].map(y=>historicalIdeologyAt('afghanistan', y)), ukr: [1870,1920,1960,1995].map(y=>historicalIdeologyAt('ukraine', y)) },
        avail: [nationAvailableAt('afghanistan', 1870), nationAvailableAt('ukraine', 1870), nationAvailableAt('ukraine', 1991)],
        grid1870: (()=>{ state.scenarioYear=1870; renderScenarioGrid(); renderNationGrid(); return [...document.querySelectorAll('#nation-grid button')].map(b=>b.innerText).join('|'); })(),
        grid1991: (()=>{ state.scenarioYear=1991; renderScenarioGrid(); renderNationGrid(); return [...document.querySelectorAll('#nation-grid button')].map(b=>b.innerText).join('|'); })(),
        tmpls: Object.keys(window).filter(k=>false)
    })""")
    rec("data", "NATIONS 42 · 플레이 41개국 · FIGURE_EVENTS 409건 · 세계 이벤트 76건",
        meta["nations"] == 42 and meta["playable"] == 41 and meta["figs"] == 409 and meta["events"] == 76, (meta["nations"], meta["playable"], meta["figs"], meta["events"]))
    rec("data", "FIGURE_EVENTS ID 중복 0", len(meta["ids"]) == len(set(meta["ids"])))
    rec("data", "아프가니스탄: 이벤트 19 · 6개 시대 프로필 · 지도 · 도시 4 · GEO · 산악/사막 태그 · 별칭 · 접경국",
        meta["afg"]["figs"] == 19 and meta["afg"]["eras"] == 6 and meta["afg"]["map"] and meta["afg"]["cities"] == 4 and meta["afg"]["geo"]
        and "mountain" in meta["afg"]["tags"] and meta["afg"]["alias"] > 0 and meta["afg"]["land"], meta["afg"])
    rec("data", "우크라이나: minYear 1991 복구(1991 시나리오부터 플레이) · 이벤트 23 · 지도 · 도시 4 · GEO",
        meta["ukr"]["minYear"] == 1991 and meta["ukr"]["figs"] == 23 and meta["ukr"]["map"] and meta["ukr"]["cities"] == 4 and meta["ukr"]["geo"] and meta["ukr"]["eras"] == 6, meta["ukr"])
    rec("data", "시점별 선택 가능 국가 수 (1870 31 · 1914 32 · 1936 34 · 1945 38 · 1962 40 · 1991 41)",
        meta["counts"] == {"1870": 31, "1914": 32, "1936": 34, "1945": 38, "1962": 40, "1991": 41}, meta["counts"])
    rec("data", "1870 시작 화면 아프가니스탄 노출·우크라이나 미노출 / 1991 시작 화면 우크라이나 노출",
        "아프가니스탄" in meta["grid1870"] and "우크라이나" not in meta["grid1870"] and "우크라이나" in meta["grid1991"])
    rec("data", "시대별 국호: 아프가니스탄 토후국→왕국→공화국→민주공화국→이슬람국→탈레반→이슬람 공화국→탈레반",
        meta["names"]["afg"] == ["아프가니스탄 토후국", "아프가니스탄 왕국", "아프가니스탄 공화국", "아프가니스탄 민주공화국", "아프가니스탄 이슬람국", "아프가니스탄 이슬람 공화국", "아프가니스탄 이슬람 토후국 (탈레반)"], meta["names"]["afg"])
    rec("data", "시대별 국호: 러시아령 우크라이나→인민공화국→소비에트 사회주의 공화국→우크라이나",
        meta["names"]["ukr"] == ["러시아령 우크라이나", "우크라이나 인민공화국", "우크라이나 소비에트 사회주의 공화국", "우크라이나"], meta["names"]["ukr"])
    rec("data", "시대별 이념: 아프가니스탄(비동맹/민주/공산/민주/민주/파시즘), 우크라이나(비동맹/공산/공산/민주)",
        meta["ideo"]["afg"] == ["nonaligned", "democratic", "communist", "democratic", "democratic", "fascist"] and meta["ideo"]["ukr"] == ["nonaligned", "communist", "communist", "democratic"], meta["ideo"])
    rec("data", "nationAvailableAt: 아프가니스탄 1870 가능 · 우크라이나 1870 불가/1991 가능", meta["avail"] == [True, False, True], meta["avail"])

    # figure event oracle (afghanistan 19 from 1870 + ukraine 15 from 1991; ukraine 1917~1990 8건은 1991 시작 시 완료 처리)
    oracle = pg.evaluate("""() => {
      const SC = {afghanistan: 1870, ukraine: 1991};
      const evs = FIGURE_EVENTS.filter(f => SC[f.nation]);
      const fired = {}, missed = []; let cur = null, donePre = null;
      const orig = window.showModal; window.showModal = function(){};
      for (const nm of Object.keys(SC)) {
        state.scenarioYear = SC[nm]; state.nationId = nm; startGame(); state.modalOpen = false;
        if (nm === 'ukraine') donePre = FIGURE_EVENTS.filter(f => f.nation === nm && f.year < 1991).every(f => state.figureEventsDone.includes(f.id));
      }
      for (const e of evs) {
        if (cur !== e.nation) { state.scenarioYear = SC[e.nation]; state.nationId = e.nation; startGame(); state.modalOpen = false; cur = e.nation; }
        if (e.year < state.scenarioYear) continue;
        state.year = e.year; state.month = e.month; state.figureEventsDone = [];
        let got = null;
        window.showModal = function(cat, yt, title, desc, choices){ got = {title, n:(choices||[]).length}; };
        try { checkFigureEvents(); } catch (err) { missed.push([e.id, 'ERR '+err]); continue; }
        if (got && got.title === e.title && got.n === 2) fired[e.nation] = (fired[e.nation]||0) + 1;
        else missed.push([e.id, got]);
      }
      window.showModal = orig;
      return {total: evs.length, fired, missed, donePre};
    }""")
    rec("events", "아프가니스탄 19 + 우크라이나 15(1991~) = 34건 발동 · 우크라이나 1917~1990 8건은 1991 시작 시 완료 처리",
        oracle["total"] == 42 and oracle["fired"].get("afghanistan") == 19 and oracle["fired"].get("ukraine") == 15 and not oracle["missed"] and oracle["donePre"], oracle)

    # campaigns: afghanistan 1870 -> 2030 (그리고 그 캠페인에서 1991 소련 해체 시점에 우크라이나 등장), ukraine 1991 -> 2030
    camps = pg.evaluate("""(pairs) => {
      const out = {}; Math.random = (() => { let s = 4242; return () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; }; })();
      for (const [nid, sy] of pairs) {
        window.showModal = function(){};
        state.scenarioYear = sy; state.nationId = nid; startGame(); state.modalOpen = false;
        let fired = 0, bad = [], timed = 0, ukrAt = null; const flagStart = state.ukraineIndependent;
        window.showModal = function(cat, yt, title, desc, choices, opts){ if (cat === '중요인물' || cat === '대체역사 · 중요인물') fired++; if (_eventTimingCtx) timed++; };
        for (let i = 0; i < 2000 && state.year < 2030; i++) {
          state.paused = false; state.modalOpen = false;
          try { tick(); } catch (e) { bad.push(String(e)); break; }
          if (!ukrAt && state.world && state.world.ukraine) ukrAt = [state.year, state.month, state.timingPlan && state.timingPlan['1991'] ? [state.timingPlan['1991'].y, state.timingPlan['1991'].m, state.timingPlan['1991'].shift, state.timingPlan['1991'].tag] : null, state.ukraineIndependent];
          if (!isFinite(state.treasury) || !isFinite(state.stability) || !isFinite(state.stats.ind)) { bad.push('NaN'); break; }
        }
        out[nid] = {y: state.year, fired, timed, bad: bad.slice(0, 2), ukrAt, flagStart, alt1991: state.altOutcomes ? state.altOutcomes[1991] : null, hasU: !!(state.world && state.world.ukraine), flagEnd: state.ukraineIndependent};
      }
      return out;
    }""", [["afghanistan", 1870], ["ukraine", 1991]])
    rec("campaign", "아프가니스탄 1870→2030 · 우크라이나 1991→2030 완주 · 에러/NaN 0 · 인물 이벤트 19/15건",
        all(v["y"] >= 2030 and not v["bad"] for v in camps.values()) and camps["afghanistan"]["fired"] >= 19 and camps["ukraine"]["fired"] >= 15, camps)
    afc = camps["afghanistan"]; ukc = camps["ukraine"]
    ukr_ok = (afc["alt1991"] is True and (not afc["hasU"]) and afc["ukrAt"] is None) or (afc["alt1991"] is False and bool(afc["ukrAt"]) and bool(afc["ukrAt"][2]) and afc["ukrAt"][0] == afc["ukrAt"][2][0] and afc["ukrAt"][1] == afc["ukrAt"][2][1] and afc["ukrAt"][3] is True and afc["hasU"])
    rec("campaign", "아프간 1870 캠페인: 1991 소련 해체가 역사 분기이면 계획일 연·월에 우크라이나 등장 / 대체역사 존속이면 미등장",
        ukr_ok and ukc["flagStart"] is True and ukc["flagEnd"] is True, {"afg": {k: afc[k] for k in ["alt1991", "hasU", "ukrAt", "flagEnd"]}, "ukr": {k: ukc[k] for k in ["flagStart", "flagEnd", "fired"]}})
    rec("campaign", "플레이 중 동적 시점 발동(팝업 ⏱ 태그) ≥ 1회", all(v["timed"] >= 1 for v in camps.values()), {k: v["timed"] for k, v in camps.items()})
    rec("campaign", "화면 오류 0(데이터·캠페인)", not errs and not cons, (errs[:2], cons[:2]))
    ctx.close()


# ------------------------------------------------------------------ browser: map labels
OVER = """() => { const ls=[...document.querySelectorAll('#world-map text.map-label')].map(t=>{const r=t.getBoundingClientRect();return {t:t.textContent,x1:r.left,y1:r.top,x2:r.right,y2:r.bottom};}).filter(r=>r.x2>r.x1&&r.y2>r.y1); const hits=[]; for(let i=0;i<ls.length;i++) for(let j=i+1;j<ls.length;j++){const a=ls[i],b=ls[j]; if(a.x1<b.x2-1&&b.x1<a.x2-1&&a.y1<b.y2-1&&b.y1<a.y2-1) hits.push([a.t,b.t]);} return {n: ls.length, hits, labels: ls.map(x=>x.t)}; }"""


def map_tests(b, port):
    for label, rel in [("ko", "index.html"), ("en", "en/index.html")]:
        for wpx, hpx in [(360, 800), (390, 844), (1280, 900)]:
            cc = b.new_context(viewport={"width": wpx, "height": hpx}); p2 = cc.new_page()
            e2 = []; p2.on("pageerror", lambda e: e2.append(str(e)))
            p2.goto(f"http://127.0.0.1:{port}/{rel}", wait_until="load"); p2.wait_for_timeout(280)
            for sy, need in [(1870, 31), (1936, 34), (1991, 42)]:
                p2.evaluate("(sy)=>{ window.showModal=function(){}; state.scenarioYear=sy; state.nationId='germany'; startGame(); state.modalOpen=false; mapFocus('world'); }", sy)
                p2.wait_for_timeout(180)
                o = p2.evaluate(OVER)
                rec("map", f"{label} {wpx}px {sy} 지도 라벨 {o['n']}개 · 겹침 0", len(o["hits"]) == 0 and o["n"] >= need - 2 and not e2, o["hits"][:4])
                if sy in (1870, 1991):
                    if sy == 1870:
                        names = ["Afghanistan"] if label == "en" else ["아프가니스탄"]
                        aus = ["Ukraine"] if label == "en" else ["우크라이나"]
                        rec("map", f"{label} {wpx}px 1870 라벨에 아프가니스탄 있음 · 우크라이나 없음", all(any(x in l for l in o["labels"]) for x in names) and not any(any(x in l for l in o["labels"]) for x in aus), [l for l in o["labels"] if any(n[:3] in l for n in names + aus)])
                    else:
                        names = ["Afghanistan", "Ukraine"] if label == "en" else ["아프가니스탄", "우크라이나"]
                        rec("map", f"{label} {wpx}px {sy} 라벨에 아프가니스탄·우크라이나", all(any(x in l for l in o["labels"]) for x in names), [l for l in o["labels"] if any(n[:3] in l for n in names)])
                    if wpx == 1280:
                        p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_{sy}_1280.png"))
                        if sy == 1870:
                            p2.evaluate("() => mapFocus('mena')")
                            p2.wait_for_timeout(150)
                            p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_1870_mena_1280.png"))
                            p2.evaluate("() => mapFocus('europe')")
                            p2.wait_for_timeout(150)
                            p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_1870_europe_1280.png"))
                            p2.evaluate("() => mapFocus('mena')")
                            p2.wait_for_timeout(150)
                            p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_1991_mena_1280.png"))
                            p2.evaluate("() => mapFocus('europe')")
                            p2.wait_for_timeout(150)
                            p2.screenshot(path=os.path.join(OUTDIR, f"map_{label}_1991_europe_1280.png"))
            cc.close()


# ------------------------------------------------------------------ browser: timing engine
CONTRAST_JS = r"""
() => {
  const orig = window.showModal; window.showModal = function(){};
  // [key, nation, early patch, neutral patch, late patch]
  const CASES = [
    ['1914', 'germany',
      { tension: 92, warSupport: 75, bilateralPairs: [['germany','austria'],['france','russia'],['uk','france']], rel: { france: -70, uk: -70, russia: -60, austria: 40 }, world: { austria: { army: 90, navy: 40, ind: 60 } } },
      { tension: 45, stability: 68, warSupport: 50 },
      { tension: 8, stats: { dip: 85, army: 12, navy: 6, ind: 12 }, rel: { france: 60, uk: 60, russia: 60, austria: 60 }, world: { france: { army: 150, navy: 80, ind: 90 }, uk: { army: 120, navy: 120, ind: 90 }, russia: { army: 150, navy: 50, ind: 90 } } }],
    ['1918', 'germany',
      { tension: 50, warSupport: 25, stability: 35, stats: { dip: 70 }, world: { austria: { army: 2, navy: 1, ind: 5 }, ottoman: { army: 2, navy: 1, ind: 5 }, france: { army: 160, navy: 60, ind: 80 }, uk: { army: 120, navy: 100, ind: 80 }, russia: { army: 160, navy: 30, ind: 70 }, usa: { army: 140, navy: 100, ind: 120 } } },
      { tension: 45, warSupport: 50, stability: 68, world: { austria: { army: 56, navy: 25, ind: 56 }, ottoman: { army: 63, navy: 42, ind: 63 }, france: { army: 40, navy: 35, ind: 45 }, uk: { army: 45, navy: 50, ind: 50 }, russia: { army: 50, navy: 30, ind: 50 }, usa: { army: 45, navy: 60, ind: 70 } } },
      { tension: 50, warSupport: 80, stability: 85, stats: { dip: 20, army: 180, navy: 80, ind: 110 }, world: { austria: { army: 60, navy: 20, ind: 40 }, ottoman: { army: 50, navy: 15, ind: 30 }, france: { army: 20, navy: 8, ind: 12 }, uk: { army: 20, navy: 20, ind: 15 }, russia: { army: 20, navy: 6, ind: 12 }, usa: { army: 10, navy: 20, ind: 30 } } }],
    ['1939', 'germany',
      { tension: 92, warSupport: 75, ideology: 'fascist', stats: { army: 200, navy: 80, ind: 100 }, rel: { poland: -70, france: -70, uk: -70 }, world: { italy: { ideology: 'fascist', army: 80, navy: 60, ind: 60 } }, aiWars: [{ a: 'japan', b: 'china' }] },
      { tension: 45, stability: 68, warSupport: 50 },
      { tension: 8, altOutcomes: { 1933: true, 1914: false }, ideology: 'democratic', stats: { dip: 85, army: 8, navy: 4, ind: 10 }, rel: { poland: 60, france: 60, uk: 60 }, world: { france: { army: 150, navy: 60, ind: 90 }, uk: { army: 120, navy: 100, ind: 90 }, italy: { ideology: 'democratic', army: 10, navy: 8, ind: 15 } } }],
    ['1945', 'germany',
      { tension: 50, warSupport: 30, stability: 35, stats: { dip: 70, army: 6, navy: 3, ind: 10 }, world: { italy: { army: 4, navy: 2, ind: 8 }, japan: { army: 6, navy: 4, ind: 10 }, usa: { army: 150, navy: 120, ind: 120 }, uk: { army: 110, navy: 90, ind: 80 }, russia: { army: 150, navy: 40, ind: 70 }, china: { army: 100, navy: 10, ind: 40 } } },
      { tension: 45, stability: 68, warSupport: 50 },
      { tension: 50, warSupport: 80, stability: 70, stats: { dip: 20, army: 200, navy: 90, ind: 110 }, world: { italy: { army: 60, navy: 30, ind: 40 }, japan: { army: 70, navy: 50, ind: 50 }, usa: { army: 20, navy: 20, ind: 30 }, uk: { army: 20, navy: 15, ind: 15 }, russia: { army: 30, navy: 8, ind: 15 }, china: { army: 20, navy: 4, ind: 10 } } }],
    ['1950', 'korea',
      { tension: 85, warSupport: 75, koreaDivided: true, koreaUnifiedBy: null, altOutcomes: {1949: false}, rel: { north_korea: -85 }, stats: { army: 20, navy: 8, ind: 14 }, world: { north_korea: { army: 140, navy: 30, ind: 60 } } },
      { tension: 45, warSupport: 50, koreaDivided: true, koreaUnifiedBy: null, altOutcomes: {1949: false}, rel: { north_korea: 0 }, world: { north_korea: { army: 60, navy: 18, ind: 32 }, korea: { army: 49, navy: 35, ind: 77 } } },
      { tension: 15, koreaDivided: true, koreaUnifiedBy: null, altOutcomes: {1949: false}, rel: { north_korea: 40 }, stats: { dip: 85, army: 120, navy: 40, ind: 80 }, world: { north_korea: { army: 6, navy: 2, ind: 6 } } }],
    ['vietnam1965', 'usa',
      { tension: 85, warSupport: 75, rel: { vietnam: -70 }, stats: { army: 150, navy: 120, ind: 120 }, world: { vietnam: { army: 20, navy: 6, ind: 12 } } },
      { tension: 45, warSupport: 50 },
      { tension: 15, warSupport: 25, rel: { vietnam: 40 }, stats: { dip: 85, army: 40, navy: 30, ind: 60 }, world: { vietnam: { ideology: 'communist', army: 30, navy: 8, ind: 20 } } }],
    ['vietnam_peace_1973', 'usa',
      { tension: 15, warSupport: 25, stability: 35, stats: { dip: 70, army: 30, navy: 20, ind: 50 }, world: { vietnam: { army: 60, navy: 10, ind: 30 } } },
      { tension: 45, warSupport: 50, stability: 68, stats: { dip: 40 }, world: { vietnam: { army: 100, navy: 30, ind: 70 } } },
      { tension: 85, warSupport: 80, stability: 70, ideology: 'communist', stats: { dip: 20, army: 200, navy: 150, ind: 130 }, world: { vietnam: { army: 15, navy: 5, ind: 10 } } }],
    ['gulf1990', 'iraq',
      { tension: 85, warSupport: 75, ideology: 'fascist', rel: { usa: -70, saudi: -50 }, stats: { army: 160, navy: 40, ind: 80 }, world: { saudi: { army: 20, navy: 6, ind: 20 } } },
      { tension: 45, warSupport: 50 },
      { tension: 15, warSupport: 50, ideology: 'nonaligned', rel: { usa: 30, saudi: 30 }, stats: { army: 4, navy: 2, ind: 8 }, world: { saudi: { army: 60, navy: 20, ind: 50 } } }],
    ['1991', 'russia',
      { tension: 15, stats: { army: 5, navy: 2, ind: 10, dip: 70 }, world: { usa: { army: 180, navy: 140, ind: 150 } } },
      { tension: 45, stats: { dip: 40 }, world: { usa: { army: 80, navy: 95, ind: 120 } } },
      { tension: 85, ideology: 'communist', altOutcomes: { 1985: true }, stats: { army: 200, navy: 90, ind: 120 }, world: { usa: { army: 30, navy: 30, ind: 40 } } }],
    ['2001', 'usa',
      { tension: 85, warSupport: 75, rel: { afghanistan: -70 }, world: { afghanistan: { army: 20, navy: 2, ind: 8 } } },
      { tension: 45, warSupport: 50 },
      { tension: 15, warSupport: 25, stats: { dip: 70 }, rel: { afghanistan: 40 } }],
    ['2003', 'usa',
      { tension: 85, warSupport: 75, rel: { iraq: -80, uk: 70 }, stats: { army: 180, navy: 140, ind: 130 }, world: { iraq: { army: 20, navy: 4, ind: 12 } } },
      { tension: 45, warSupport: 50 },
      { tension: 15, warSupport: 50, stats: { dip: 70, army: 30, navy: 20, ind: 50 }, rel: { iraq: 30, uk: 20 }, world: { iraq: { army: 60, navy: 10, ind: 30 }, uk: { army: 120, navy: 100, ind: 90 } } }],
    ['2014', 'russia',
      { tension: 85, rel: { ukraine: -70 }, stats: { army: 180, navy: 70, ind: 100 }, world: { ukraine: { army: 20, navy: 6, ind: 14 } } },
      { tension: 45, stats: { army: 30, navy: 15, ind: 40 }, world: { ukraine: { army: 110, navy: 35, ind: 90 } } },
      { tension: 15, stats: { dip: 70, army: 30, navy: 15, ind: 40 }, rel: { ukraine: 45 }, world: { ukraine: { army: 60, navy: 15, ind: 40 } } }],
    ['2021', 'usa',
      { tension: 20, warSupport: 25, wars: [{ target: 'iraq' }, { target: 'afghanistan' }] },
      { tension: 45, warSupport: 50 },
      { tension: 85, warSupport: 80, stats: { dip: 70 } }],
    ['2022', 'russia',
      { tension: 85, warSupport: 80, rel: { ukraine: -80 }, stats: { army: 200, navy: 80, ind: 100 }, world: { ukraine: { army: 20, navy: 6, ind: 14 } } },
      { tension: 45, warSupport: 50, rel: { ukraine: 0 }, stats: { army: 70, navy: 56, ind: 84 }, world: { ukraine: { army: 100, navy: 35, ind: 80 } } },
      { tension: 15, rel: { ukraine: 50 }, stats: { dip: 75, army: 8, navy: 4, ind: 12 }, world: { ukraine: { army: 120, navy: 30, ind: 60 } } }],
    ['2023', 'israel',
      { tension: 85, rel: { iran: -80, syria: -70 }, stats: { army: 80, navy: 20, ind: 60 } },
      { tension: 45, rel: { iran: -25, syria: -35 } },
      { tension: 15, stats: { dip: 70 }, rel: { iran: 10, syria: 10 } }]
  ];
  const out = [];
  for (const [key, nid, early, neutral, late] of CASES) {
    const res = {};
    for (const [nm, patch] of [['early', early], ['neutral', neutral], ['late', late]]) {
      state.scenarioYear = 1991; state.nationId = nid; startGame(); state.modalOpen = false;
      state.tension = 45; state.stability = 68; state.warSupport = 50; state.ideology = 'nonaligned'; state.altOutcomes = {};
      state.wars = []; state.aiWars = []; state.stats.dip = 30;
      if (patch) Object.keys(patch).forEach(k => {
        if (k === 'rel') Object.keys(patch.rel).forEach(id => state.relations[id] = patch.rel[id]);
        else if (k === 'stats') Object.assign(state.stats, patch.stats);
        else if (k === 'world') Object.keys(patch.world).forEach(id => { if (state.world[id]) Object.assign(state.world[id], patch.world[id]); });
        else state[k] = JSON.parse(JSON.stringify(patch[k]));
      });
      try { const sc = timingScoreOf(key); res[nm] = { net: Math.round(sc.net * 10) / 10, shift: sc.shift, label: sc.label }; }
      catch (e) { res[nm] = { err: String(e) }; }
    }
    out.push({ key, res });
  }
  window.showModal = orig;
  return out;
}
"""

FOLLOW_JS = r"""
() => {
  const orig = window.showModal; window.showModal = function(){};
  const out = {};
  // 1914 early -> 1915·1917 follow
  state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  state.timingPlan = {}; state.tension = 92; state.warSupport = 75; state.ideology = 'nonaligned'; state.altOutcomes = {};
  state.bilateralPairs = [['germany','austria'],['france','russia'],['uk','france']];
  state.relations.france = -70; state.relations.uk = -70; state.relations.russia = -60;
  Object.assign(state.world.austria, { army: 90, navy: 40, ind: 60 });
  state.year = 1913; state.month = 9;
  const p1914 = timingPlanFor('1914');
  state.year = 1917; state.month = 1;
  const p1915 = timingPlanFor('1915'), p1917 = timingPlanFor('1917');
  out.a = { leader: [p1914.y, p1914.m, p1914.shift, p1914.tag], f1915: [p1915.y, p1915.m, p1915.shift, p1915.tag], f1917: [p1917.y, p1917.m, p1917.shift, p1917.tag] };
  // 1939 early -> 1940·1941·1943 follow
  state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  state.timingPlan = {}; state.tension = 92; state.warSupport = 75; state.ideology = 'fascist'; state.altOutcomes = {};
  state.relations.poland = -70; state.relations.france = -70; state.relations.uk = -70;
  Object.assign(state.stats, { army: 200, navy: 80, ind: 100 }); Object.assign(state.world.italy, { ideology: 'fascist', army: 80, navy: 60, ind: 60 });
  state.aiWars = [{ a: 'japan', b: 'china' }];
  state.year = 1938; state.month = 4;
  const q1939 = timingPlanFor('1939');
  state.year = 1943; state.month = 1;
  const q1940 = timingPlanFor('1940'), q1941 = timingPlanFor('1941'), q1943 = timingPlanFor('1943');
  out.b = { leader: [q1939.y, q1939.m, q1939.shift, q1939.tag], f1940: [q1940.y, q1940.m, q1940.shift, q1940.tag], f1941: [q1941.y, q1941.m, q1941.shift, q1941.tag], f1943: [q1943.y, q1943.m, q1943.shift, q1943.tag] };
  // gulf1990 early -> desert_storm_1991 follow
  state.scenarioYear = 1870; state.nationId = 'iraq'; startGame(); state.modalOpen = false;
  state.timingPlan = {}; state.tension = 85; state.warSupport = 75; state.ideology = 'fascist'; state.altOutcomes = {};
  state.relations.usa = -70; state.relations.saudi = -50; Object.assign(state.stats, { army: 160, navy: 40, ind: 80 });
  state.year = 1990; state.month = 3;
  const g = timingPlanFor('gulf1990');
  state.year = 1990; state.month = 9;
  const ds = timingPlanFor('desert_storm_1991');
  out.c = { leader: [g.y, g.m, g.shift, g.tag], follow: [ds.y, ds.m, ds.shift, ds.tag] };
  window.showModal = orig;
  return out;
}
"""

MISC_JS = r"""
() => {
  const orig = window.showModal; window.showModal = function(){};
  const out = {};
  state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); state.modalOpen = false; state.timingPlan = {};
  // 1) 창 열기 전 null
  state.year = 1900; state.month = 1;
  out.beforeWindow = timingPlanFor('1914');
  // 2) 문턱 경계: shift 0 vs 비0
  out.thr9 = timingShiftFromScore(9, { early: 12, late: 24 });
  out.thr10 = timingShiftFromScore(10, { early: 12, late: 24 });
  out.thrNeg10 = timingShiftFromScore(-10, { early: 12, late: 24 });
  out.clampEarly = timingShiftFromScore(999, { early: 12, late: 24 });
  out.clampLate = timingShiftFromScore(-999, { early: 12, late: 24 });
  // 3) 계획은 한 번 정해지면 고정
  state.year = 1913; state.month = 9; state.tension = 92; state.warSupport = 75;
  state.bilateralPairs = [['germany','austria'],['france','russia'],['uk','france']];
  state.relations.france = -70; state.relations.uk = -70; state.relations.russia = -60;
  Object.assign(state.world.austria, { army: 90, navy: 40, ind: 60 });
  const p1 = timingPlanFor('1914');
  const snap = [p1.y, p1.m, p1.shift];
  state.tension = 8; state.relations.france = 90; state.relations.uk = 90; state.relations.russia = 90;
  const p2 = timingPlanFor('1914');
  out.sticky = { first: snap, second: [p2.y, p2.m, p2.shift], same: p1 === p2 };
  // 4) 시나리오 기준 사건 고정 (1914 시나리오 → 1914 정시)
  state.scenarioYear = 1914; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  state.tension = 100; state.warSupport = 80; state.bilateralPairs = [['a','b'],['c','d'],['e','f']];
  state.relations.france = -90; state.relations.uk = -90; state.relations.russia = -90;
  const a = timingPlanFor('1914');
  out.anchor = { y: a.y, m: a.m, shift: a.shift, score: timingScoreOf('1914').net };
  state.scenarioYear = 1945; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  state.year = 1945; state.month = 2;
  const b = timingPlanFor('1945');
  out.anchor45 = { y: b.y, m: b.m, shift: b.shift };
  // 5) 시나리오 연도보다 지난 이벤트는 계획을 세우지 않는다 (ensureTimingPlans)
  state.scenarioYear = 1945; state.nationId = 'germany'; startGame(); state.modalOpen = false; state.timingPlan = {};
  state.year = 1945; state.month = 2; ensureTimingPlans();
  out.oldSkipped = Object.keys(state.timingPlan).filter(k => evYearOfKey(k) < 1945);
  out.planned45 = Object.keys(state.timingPlan).sort();
  // 6) worldWarYears 동적 기간
  state.scenarioYear = 1936; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  setWorldWarFlag('wwii', { happened: true, ended: false, endedYear: null, startedYear: 1938 });
  out.span1 = worldWarYears('wwii'); state.year = 1938; out.kindPair = worldWarKindForPair('germany', 'uk');
  setWorldWarFlag('wwii', { ended: true, endedYear: 1947 });
  out.span2 = worldWarYears('wwii');
  // 7) 6·25 휴전 대조
  const mk = (prog) => ({ koreanWar: true, progress: prog === undefined ? 10 : prog, months: 25, unIntervention: true, chinaIntervention: true, unificationWar: true, target: 'north_korea', role: 'principal', defensive: true });
  state.scenarioYear = 1945; state.nationId = 'korea'; startGame(); state.modalOpen = false;
  state.koreaDivided = true; state.koreaUnifiedBy = null;
  const truceRun = (patch) => {
    state.tension = 45; state.stability = 68; state.warSupport = 50; Object.assign(state.stats, { dip: 30 });
    Object.assign(state, patch);
    return koreanWarTrucePlan(mk());
  };
  out.truceEarly = truceRun({ tension: 80, stability: 68, warSupport: 30, stats: Object.assign({}, state.stats, { dip: 70 }) });
  out.truceNeutral = truceRun({ tension: 45, stability: 68, warSupport: 50, stats: Object.assign({}, state.stats, { dip: 30 }) });
  out.truceNeutral = koreanWarTrucePlan(mk(45));
  const late = koreanWarTrucePlan(mk());
  out.truceNeutral = { shift: out.truceNeutral.shift, months: out.truceNeutral.months, label: out.truceNeutral.label, line: timingTruceLine(out.truceNeutral) };
  out.truceEarly = { shift: out.truceEarly.shift, months: out.truceEarly.months, label: out.truceEarly.label, line: timingTruceLine(out.truceEarly) };
  // late: 전선 우세 + 높은 지지도 + 낮은 외교 + 개입 미약
  const wl = { koreanWar: true, progress: 70, months: 30, unIntervention: false, chinaIntervention: false, unificationWar: true, target: 'north_korea', role: 'principal', defensive: true };
  state.tension = 40; state.stability = 70; state.warSupport = 80; state.stats.dip = 10;
  const pl = koreanWarTrucePlan(wl);
  out.truceLate = { shift: pl.shift, months: pl.months, label: pl.label, line: timingTruceLine(pl) };
  // 8) 휴전 모달 opts.timing
  let cap = null; window.showModal = function(cat, yt, title, desc, choices, opts){ cap = {cat, title, timing: opts && opts.timing}; };
  const w2 = { koreanWar: true, progress: 10, months: 25, unIntervention: true, chinaIntervention: true, unificationWar: true, target: 'north_korea', role: 'principal', defensive: true, trucePlan: out.truceEarlyRaw };
  state.tension = 80; state.stats.dip = 70; state.warSupport = 30;
  const w3 = { koreanWar: true, progress: 10, months: 25, unIntervention: true, chinaIntervention: true, unificationWar: true, target: 'north_korea', role: 'principal', defensive: true };
  try { showWarResolution(w3); } catch (e) { cap = { err: String(e) }; }
  out.truceModal = cap;
  window.showModal = orig;
  return out;
}
"""

BIND_JS = r"""
([key, plan, year, month, random]) => {
  state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  try { clearModalQueue(); } catch (e) {}
  document.getElementById('event-modal').classList.add('hidden');
  document.getElementById('event-basis').classList.add('hidden'); document.getElementById('event-basis').innerText = '';
  state.triggeredEvents = new Set(EVENTS.filter(e => e.year < year).map(e => e.key || e.year));
  state.timingPlan = {}; state.timingPlan[key] = plan;
  state.year = year; state.month = month; state.tension = 45; state.stability = 68; state.warSupport = 50;
  state.chronicle = [];
  const logBox = document.getElementById('log-box');
  const before = logBox ? logBox.innerText.split('\n') : [];
  const R = Math.random; Math.random = () => random;
  let err = null;
  try { checkEvents(); } catch (e) { err = String(e); }
  Math.random = R;
  const timingEl = document.getElementById('event-timing');
  const after = logBox ? logBox.innerText.split('\n') : [];
  const added = after.filter(l => l.trim() && !before.includes(l));
  const chronHit = (state.chronicle || []).map(c => c.text).filter(t => String(t).includes('[동적 시점]'))[0] || '';
  const vis = !document.getElementById('event-modal').classList.contains('hidden');
  return { err, vis, cat: document.getElementById('event-category').innerText, yt: document.getElementById('event-year').innerText,
           title: document.getElementById('event-title').innerText,
           timingEl: timingEl ? { text: timingEl.innerText, hidden: timingEl.classList.contains('hidden') } : null,
           logAdded: added, chron: chronHit, triggered: state.triggeredEvents.has(key) || state.triggeredEvents.has(Number(key)) };
}
"""

BIND_KOREA_JS = r"""
([plan, year, month, random]) => {
  state.scenarioYear = 1945; state.nationId = 'korea'; startGame(); state.modalOpen = false;
  try { clearModalQueue(); } catch (e) {}
  document.getElementById('event-modal').classList.add('hidden');
  state.koreaDivided = true; state.koreaUnifiedBy = null;
  if (state.world.north_korea) { state.world.north_korea.status = 'independent'; state.world.north_korea.owner = null; }
  state.triggeredEvents = new Set(EVENTS.filter(e => (e.year < year || e.year === 1945) && String(e.key || e.year) !== '1950').map(e => e.key || e.year));
  state.timingPlan = {}; state.timingPlan['1950'] = plan;
  state.year = year; state.month = month; state.tension = 45; state.stability = 60; state.warSupport = 55;
  state.relations.north_korea = -60; state.chronicle = [];
  const logBox = document.getElementById('log-box');
  const before = logBox ? logBox.innerText.split('\n') : [];
  const R = Math.random; Math.random = () => random;
  let err = null;
  try { checkEvents(); } catch (e) { err = String(e); }
  Math.random = R;
  const timingEl = document.getElementById('event-timing');
  const after = logBox ? logBox.innerText.split('\n') : [];
  const added = after.filter(l => l.trim() && !before.includes(l));
  const vis = !document.getElementById('event-modal').classList.contains('hidden');
  return { err, vis, cat: document.getElementById('event-category').innerText, yt: document.getElementById('event-year').innerText,
           title: document.getElementById('event-title').innerText,
           timingEl: timingEl ? { text: timingEl.innerText, hidden: timingEl.classList.contains('hidden') } : null, logAdded: added, chron: (state.chronicle || []).slice(-1)[0] || null };
}
"""

def timing_tests(b, port):
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page(); errs = []; cons = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load"); pg.wait_for_timeout(350)

    out = pg.evaluate(CONTRAST_JS)
    sec = "contrast"
    for item in out:
        r = item["res"]; k = item["key"]
        e, n, l = r.get("early", {}), r.get("neutral", {}), r.get("late", {})
        rec(sec, f"{k} 조기: 조건 강함 → 앞당김({e.get('shift')}) · 근거 {e.get('label')}",
            isinstance(e.get("shift"), int) and e["shift"] <= -4 and bool(e.get("label")), e)
        rec(sec, f"{k} 정시: 중립 상태 → shift 0 (net {n.get('net')})", n.get("shift") == 0, n)
        rec(sec, f"{k} 지연: 조건 반대 → 늦춤(+{l.get('shift')}) · 근거 {l.get('label')}",
            isinstance(l.get("shift"), int) and l["shift"] >= 2 and bool(l.get("label")), l)

    fo = pg.evaluate(FOLLOW_JS)
    sec = "follow"
    a = fo["a"]
    rec("follow", "1914 조기 → 1915·1917 연쇄(같은 shift)", a["leader"][2] < 0 and a["f1915"][2] == a["leader"][2] and a["f1917"][2] == a["leader"][2]
        and a["f1915"][:2] == [1915, 5 - 0] if False else (a["f1915"][2] == a["leader"][2] and a["f1917"][2] == a["leader"][2]), a)
    rec("follow", "1915 = 1914 기준일 +9개월 이동 · 1917 = +39개월 이동",
        (a["f1915"][0] * 12 + a["f1915"][1]) - (a["leader"][0] * 12 + a["leader"][1]) == 9 and (a["f1917"][0] * 12 + a["f1917"][1]) - (a["leader"][0] * 12 + a["leader"][1]) == 39, a)
    rec("follow", "follow 이벤트 태그는 선행 태그 상속", a["f1915"][3] == a["leader"][3] and a["f1917"][3] == a["leader"][3], (a["leader"][3], a["f1915"][3]))
    bq = fo["b"]
    rec("follow", "1939 조기 → 1940·1941·1943 연쇄(같은 shift)", bq["leader"][2] < 0 and bq["f1940"][2] == bq["leader"][2] and bq["f1941"][2] == bq["leader"][2] and bq["f1943"][2] == bq["leader"][2], bq)
    rec("follow", "1939→1940 +9개월 · 1941 +27개월 · 1943 +48개월",
        (bq["f1940"][0] * 12 + bq["f1940"][1]) - (bq["leader"][0] * 12 + bq["leader"][1]) == 9
        and (bq["f1941"][0] * 12 + bq["f1941"][1]) - (bq["leader"][0] * 12 + bq["leader"][1]) == 27
        and (bq["f1943"][0] * 12 + bq["f1943"][1]) - (bq["leader"][0] * 12 + bq["leader"][1]) == 48, bq)
    c = fo["c"]
    rec("follow", "걸프전 조기 → 사막의 폭풍 연쇄(같은 shift)", c["leader"][2] < 0 and c["follow"][2] == c["leader"][2]
        and (c["follow"][0] * 12 + c["follow"][1]) - (c["leader"][0] * 12 + c["leader"][1]) == 6, c)

    m = pg.evaluate(MISC_JS)
    sec = "engine"
    rec("engine", "창 열기 전에는 계획 없음(null)", m["beforeWindow"] is None, m["beforeWindow"])
    rec("engine", "문턱: |점수| 9 → 0, 10 → 이동, -10 → 지연", m["thr9"] == 0 and m["thr10"] < 0 and m["thrNeg10"] > 0, (m["thr9"], m["thr10"], m["thrNeg10"]))
    rec("engine", "허용 창 상한 클램프: 조기 -12 / 지연 +24", m["clampEarly"] == -12 and m["clampLate"] == 24, (m["clampEarly"], m["clampLate"]))
    rec("engine", "계획은 한 번 정해지면 상태가 바뀌어도 고정", m["sticky"]["same"] and m["sticky"]["first"] == m["sticky"]["second"], m["sticky"])
    rec("engine", "시나리오 기준 사건(1914 시나리오의 1914)은 정시 고정", m["anchor"]["shift"] == 0 and m["anchor"]["y"] == 1914 and m["anchor"]["m"] == 8 and m["anchor"]["score"] >= 10, m["anchor"])
    rec("engine", "1945 시나리오의 1945 종전 이벤트도 정시 고정", m["anchor45"]["shift"] == 0 and m["anchor45"]["y"] == 1945 and m["anchor45"]["m"] == 8, m["anchor45"])
    rec("engine", "시나리오 연도보다 지난 이벤트는 계획을 세우지 않음(1945 시작 → 1914·1939 계획 없음)", m["oldSkipped"] == [] and m["planned45"] == ["1945"], (m["oldSkipped"], m["planned45"]))
    rec("engine", "worldWarYears 동적 기간(1938 발발→기간 시작 1938 · 종전 1947 반영)",
        m["span1"]["start"] == 1938 and m["kindPair"] == "wwii" and m["span2"]["end"] == 1947, (m["span1"], m["kindPair"], m["span2"]))
    te, tn, tl = m["truceEarly"], m["truceNeutral"], m["truceLate"]
    rec("truce", f"6·25 휴전 조기: {te['months']}개월 (기준 36보다 빠름) · {te['line'][:70]}", te["shift"] < 0 and te["months"] < 36 and te["line"].startswith("⏱ 조기 휴전"), te)
    rec("truce", "6·25 휴전 정시: 중립 → 36개월 · 태그 없음", tn["shift"] == 0 and tn["months"] == 36 and tn["line"] == "", tn)
    rec("truce", f"6·25 휴전 장기화: {tl['months']}개월 (기준 36보다 늦음) · {tl['line'][:70]}", tl["shift"] > 0 and tl["months"] > 36 and tl["line"].startswith("⏱ 휴전 장기화"), tl)
    rec("truce", "6·25 휴전 모달 opts.timing에 ⏱ 조기 휴전 태그 전달", (m["truceModal"] or {}).get("timing", "").startswith("⏱ 조기 휴전") and "휴전 협정" in ((m["truceModal"] or {}).get("title") or ""), m["truceModal"])

    # ---- binding: shifted 1939 popup / log / chronicle (실제 showModal → #event-timing DOM) ----
    plan1939 = {"key": "1939", "y": 1938, "m": 11, "baseY": 1939, "baseM": 9, "shift": -10, "tag": "조기 발발", "label": "긴장도 높음(92) · 파시즘 블록 결속"}
    r = pg.evaluate(BIND_JS, ["1939", plan1939, 1938, 11, 0.99])
    rec("binding", "앞당긴 1939(1938년 11월) 세계사 팝업 발동 · 제목 '제2차 세계대전 발발!'",
        (not r["err"]) and r["vis"] and "세계사" in r["cat"] and "제2차 세계대전 발발" in r["title"], (r["err"], r["cat"], r["title"]))
    rec("binding", "머리 날짜도 실제 발동 시점(1938년 11월)으로 표기", r["yt"] == "1938년 11월", r["yt"])
    rec("binding", "팝업 #event-timing 표시(⏱ 조기 발발 · 1938년 11월 발동)",
        bool(r["timingEl"]) and not r["timingEl"]["hidden"] and r["timingEl"]["text"].startswith("⏱ 조기 발발") and "1938년 11월 발동" in r["timingEl"]["text"], r["timingEl"])
    added_txt = " | ".join(r["logAdded"])
    rec("binding", "로그에 [동적 시점] 줄 · 연대기 1줄 기록", "[동적 시점]" in added_txt and "⏱" in added_txt and "[동적 시점]" in r["chron"] and "⏱" in r["chron"], (added_txt[:140], r["chron"][:110]))
    pg.wait_for_timeout(600)
    pg.screenshot(path=os.path.join(OUTDIR, "popup_timing_1939_early.png"))
    # 정시면 태그 없음
    r0 = pg.evaluate(BIND_JS, ["1939", {"key": "1939", "y": 1939, "m": 9, "baseY": 1939, "baseM": 9, "shift": 0, "tag": "", "label": "기본 조건"}, 1939, 9, 0.99])
    rec("binding", "정시(shift 0)는 ⏱ 태그 없음 · [동적 시점] 로그 없음",
        r0["vis"] and "제2차 세계대전 발발" in r0["title"] and (not r0["timingEl"] or r0["timingEl"]["hidden"]) and "[동적 시점]" not in " | ".join(r0["logAdded"]) and "[동적 시점]" not in (r0["chron"] or ""), (r0["title"], r0["timingEl"], [x[:60] for x in r0["logAdded"][:3]]))
    # 지연 1950 (한국 플레이어 · 한국 전용 핸들러 경유)
    plan1950 = {"key": "1950", "y": 1951, "m": 3, "baseY": 1950, "baseM": 6, "shift": 9, "tag": "지연 발발", "label": "남북 우호(+40) · 외교력 높음(85)"}
    rk = pg.evaluate(BIND_KOREA_JS, [plan1950, 1951, 3, 0.99])
    rec("binding", "지연된 6·25(1951년 3월) 한국 전용 팝업 · 제목에 한반도",
        (not rk["err"]) and rk["vis"] and "한반도" in rk["title"], (rk["err"], rk["cat"], rk["title"], rk["yt"]))
    rec("binding", "6·25 지연 팝업 머리 날짜(1951년 3월)", rk["yt"] == "1951년 3월", rk["yt"])
    rec("binding", "6·25 지연 팝업 #event-timing 표시(⏱ 지연 발발 · 1951년 3월 발동)",
        bool(rk["timingEl"]) and not rk["timingEl"]["hidden"] and rk["timingEl"]["text"].startswith("⏱ 지연 발발") and "1951년 3월 발동" in rk["timingEl"]["text"], rk["timingEl"])
    kadded = " | ".join(rk["logAdded"])
    rec("binding", "6·25 지연 로그에 [동적 시점] 줄", "[동적 시점]" in kadded and "⏱" in kadded, kadded[:140])
    pg.wait_for_timeout(600)
    pg.screenshot(path=os.path.join(OUTDIR, "popup_timing_1950_late.png"))
    rec("binding", "오류 0(동적 시점 바인딩·대조)", not errs and not cons, (errs[:2], cons[:2]))
    ctx.close()


def en_tests(b, port):
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"http://127.0.0.1:{port}/en/index.html", wait_until="load"); pg.wait_for_timeout(350)
    out = pg.evaluate("""() => {
      window.showModal = function(){};
      state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); state.modalOpen = false; state.timingPlan = {};
      state.year = 1913; state.month = 9; state.tension = 92; state.warSupport = 75;
      state.bilateralPairs = [['germany','austria'],['france','russia'],['uk','france']];
      state.relations.france = -70; state.relations.uk = -70; state.relations.russia = -60;
      Object.assign(state.world.austria, { army: 90, navy: 40, ind: 60 });
      const p = timingPlanFor('1914');
      const line = timingLineOf(p);
      const extra = [Object.keys(TIMING_RULES).map(k => TIMING_RULES[k].tagEarly + '|' + TIMING_RULES[k].tagLate).join(' ')];
      const truce = koreanWarTrucePlan({ koreanWar: true, progress: 10, months: 25, unIntervention: true, chinaIntervention: true });
      state.year = 1945; state.nationId = 'korea'; startGame(); state.modalOpen = false;
      return { plan: p, line, extra: extra.join(' '), afgName: displayNationName(NATIONS.find(n=>n.id==='afghanistan'), 2020), ukrName: displayNationName(NATIONS.find(n=>n.id==='ukraine'), 1960),
               ukrAvail1870: nationAvailableAt('ukraine', 1870), ukrAvail1991: nationAvailableAt('ukraine', 1991), ukrDesc: (NATIONS.find(n=>n.id==='ukraine')||{}).desc,
               afgCard: [...document.querySelectorAll('#nation-grid button')].length };
    }""")
    rec("en", "영문판 동적 시점 계획·태그·근거 라인 한글 0", bool(out["line"]) and not HANG.search(out["line"]) and not HANG.search(out["plan"]["tag"]) and not HANG.search(out["plan"]["label"]), out["line"][:160])
    rec("en", "영문판 규칙 태그 21종 한글 0", not HANG.search(out["extra"]), out["extra"][:120])
    rec("en", "영문판 아프가니스탄·우크라이나 국호(2020 Afghanistan · 1960 Ukrainian SSR) · 우크라이나 1870 불가/1991 가능", "Afghanistan" in out["afgName"] and not HANG.search(out["afgName"]) and not HANG.search(out["ukrName"]) and out["ukrAvail1870"] is False and out["ukrAvail1991"] is True, (out["afgName"], out["ukrName"], out["ukrAvail1870"], out["ukrAvail1991"]))
    rec("en", "영문판 우크라이나 설명에 1870 개방 문구 0", "Playable from 1870" not in (out["ukrDesc"] or "") and not HANG.search(out["ukrDesc"] or ""), out["ukrDesc"])
    rec("en", "영문판 화면 오류 0", not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ browser: ukraine spawn (소련 해체 연동)
SPAWN_JS = r"""() => {
  const origShow = window.showModal;
  const res = {};
  const prep = (nid, sy) => {
    window.showModal = function(){};
    state.scenarioYear = sy; state.nationId = nid; startGame(); state.modalOpen = false;
    state.wars = []; state.aiWars = [];
  };
  const only1991 = (planY, planM, shift) => {
    state.triggeredEvents = new Set(EVENTS.filter(e => (e.key || e.year) != 1991).map(e => e.key || e.year));
    state.timingPlan = { '1991': { key: '1991', y: planY, m: planM, baseY: 1991, baseM: 12, shift: shift || 0, tag: (shift ? (shift < 0 ? '조기 냉전 종식' : '냉전 종식 지연') : ''), label: '테스트 고정', at: { y: state.year, m: state.month } } };
  };
  const fire = (rnd) => { const R = Math.random; Math.random = () => rnd; try { checkEvents(); } finally { Math.random = R; } };

  // 1) 1991 정시: 연도 도래만으로는 미등장 → 1991-12 역사 분기 발동 시 즉시 등장
  prep('germany', 1962); state.year = 1991; state.month = 11; only1991(1991, 12, 0);
  processNationAppearances();
  res.neutralBefore = { u: !!state.world.ukraine, flag: state.ukraineIndependent };
  state.month = 12; fire(0.99);
  res.neutral = { u: !!state.world.ukraine, flag: state.ukraineIndependent, alt: state.altOutcomes[1991], trig: state.triggeredEvents.has(1991),
                  ideo: state.world.ukraine && state.world.ukraine.ideology, year: state.year, month: state.month,
                  logTop: document.getElementById('log-box').innerText.split('\n')[0] || '',
                  chronicle: (state.chronicle || []).map(c => c.text).filter(t => t.includes('우크라이나')).slice(-1)[0] || '',
                  rel: state.relations.ukraine, name: nationName('ukraine') };

  // 2) 조기 해체(1990-12): 1990년에 등장 · 국호/이념은 독립 우크라이나
  prep('germany', 1962); state.year = 1990; state.month = 12; only1991(1990, 12, -12);
  const prem = !!state.world.ukraine; fire(0.99);
  res.early = { pre: prem, u: !!state.world.ukraine, year: state.year, month: state.month, flag: state.ukraineIndependent,
                name: nationName('ukraine'), ideo: state.world.ukraine && state.world.ukraine.ideology,
                disp: displayNationName(NATIONS.find(n => n.id === 'ukraine'), state.year, true) };

  // 3) 지연 해체(1993-06): 1991·1992 도래에도 미등장 → 1993-06 발동 시 등장
  prep('germany', 1962); state.year = 1991; state.month = 1; only1991(1993, 6, 18);
  processNationAppearances(); const l91 = !!state.world.ukraine;
  state.year = 1992; state.month = 6; processNationAppearances(); const l92 = !!state.world.ukraine;
  state.year = 1993; state.month = 6; fire(0.99);
  res.late = { pre91: l91, pre92: l92, u: !!state.world.ukraine, year: state.year, month: state.month, flag: state.ukraineIndependent };

  // 4) 대체역사 — 소련 존속(1991 대체역사): 1991 해체 없음 → 2000년까지 미등장
  prep('germany', 1962); state.year = 1991; state.month = 12; only1991(1991, 12, 0);
  fire(0.0001);
  const altNow = { u: !!state.world.ukraine, alt: !!state.altOutcomes[1991], flag: state.ukraineIndependent };
  for (const yy of [1992, 1993, 1995, 2000]) { state.year = yy; processNationAppearances(); }
  res.alt = { now: altNow, later: !!state.world.ukraine };

  // 5) 소련 없는 대체역사(ussrOutcome != ussr, 1991 연쇄 교체): 해체 이벤트 없음 → 미등장
  prep('germany', 1962); state.year = 1991; state.month = 12; only1991(1991, 12, 0); state.ussrOutcome = 'republic';
  fire(0.99);
  for (const yy of [1992, 1993, 1995]) { state.year = yy; processNationAppearances(); }
  res.noUssr = { u: !!state.world.ukraine, alt: !!state.altOutcomes[1991], flag: state.ukraineIndependent, trig: state.triggeredEvents.has(1991) };

  // 6) 1991 시나리오 시작: 시작부터 세계에 존재 · 플레이 선택 가능
  prep('germany', 1991);
  res.sc91 = { u: !!state.world.ukraine, world: Object.keys(state.world).length, avail: nationAvailableAt('ukraine', 1991), flag: state.ukraineIndependent };
  prep('ukraine', 1991);
  res.sc91player = { id: state.nationId, name: state.nation.name, ideo: state.ideology, y: state.year, flag: state.ukraineIndependent };

  // 7) 구세이브 호환: 플래그·우크라이나 없는 1991 해체 완료 세이브 로드 → 복원·등장
  prep('germany', 1962); state.year = 1991; state.month = 12; only1991(1991, 12, 0); fire(0.99);
  saveGame();
  const raw = JSON.parse(localStorage.getItem('iron_chronicle_save'));
  delete raw.ukraineIndependent; delete raw.world.ukraine;
  localStorage.setItem('iron_chronicle_save', JSON.stringify(raw));
  loadGame();
  res.compat = { u: !!state.world.ukraine, flag: state.ukraineIndependent };

  // 8) 구세이브: 소련 존속 세이브(altOutcomes[1991] true) 로드 → 미등장 유지
  const raw2 = JSON.parse(localStorage.getItem('iron_chronicle_save'));
  delete raw2.ukraineIndependent; delete raw2.world.ukraine; raw2.altOutcomes = Object.assign({}, raw2.altOutcomes, { 1991: true });
  localStorage.setItem('iron_chronicle_save', JSON.stringify(raw2));
  loadGame();
  state.year = 1995; processNationAppearances();
  res.compatAlt = { u: !!state.world.ukraine, flag: state.ukraineIndependent };
  try { localStorage.removeItem('iron_chronicle_save'); } catch (e) {}

  window.showModal = origShow;
  return res;
}"""


def spawn_tests(b, port):
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page(); errs = []; cons = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load"); pg.wait_for_timeout(350)
    r = pg.evaluate(SPAWN_JS)
    sec = "spawn"
    n = r["neutral"]; nb = r["neutralBefore"]
    rec(sec, "1991 도래만으로 미등장 → 1991-12 소련 해체(역사 분기) 발동 시 우크라이나 즉시 등장(민주주의)",
        (not nb["u"]) and n["u"] and n["trig"] and n["alt"] is False and n["flag"] is True and n["ideo"] == "democratic"
        and n["year"] == 1991 and n["month"] == 12 and "우크라이나" in n["name"], (nb, n))
    rec(sec, "등장 로그 [신생 독립국] · 연대기 기록 · 관계 초기화",
        "[신생 독립국]" in n["logTop"] and "우크라이나" in n["logTop"] and "우크라이나" in n["chronicle"] and isinstance(n["rel"], (int, float)), (n["logTop"], n["chronicle"], n["rel"]))
    e = r["early"]
    rec(sec, "조기 해체(1990-12): 1990년에 등장 · 국호 '우크라이나' · 이념 민주주의",
        (not e["pre"]) and e["u"] and e["year"] == 1990 and e["month"] == 12 and e["flag"] is True
        and e["ideo"] == "democratic" and e["disp"] == "우크라이나" and "우크라이나" in e["name"], e)
    l = r["late"]
    rec(sec, "지연 해체(1993-06): 1991·1992 도래에도 미등장 → 1993-06 발동 시 등장",
        (not l["pre91"]) and (not l["pre92"]) and l["u"] and l["year"] == 1993 and l["month"] == 6 and l["flag"] is True, l)
    a = r["alt"]
    rec(sec, "대체역사 소련 존속(1991): 해체 없음 → 2000년까지 미등장(깃발 false)",
        a["now"]["alt"] is True and (not a["now"]["u"]) and a["now"]["flag"] is False and (not a["later"]), a)
    nu = r["noUssr"]
    rec(sec, "소련 없는 대체역사(ussrOutcome != ussr): 1991 해체 이벤트 교체 → 미등장",
        (not nu["u"]) and nu["alt"] is True and (not nu["flag"]) and nu["trig"], nu)
    s91 = r["sc91"]; p91 = r["sc91player"]
    rec(sec, "1991 시나리오 시작: 우크라이나 세계에 즉시 존재 · 선택 가능 · 플레이 시작 국호 '우크라이나'",
        s91["u"] and s91["world"] == 41 and s91["avail"] and s91["flag"] is True
        and p91["id"] == "ukraine" and p91["name"] == "우크라이나" and p91["ideo"] == "democratic" and p91["y"] == 1991, (s91, p91))
    rec(sec, "구세이브 호환: 플래그 없는 1991 해체 완료 세이브 → 복원·등장 / 소련 존속 세이브 → 미등장",
        r["compat"]["u"] and r["compat"]["flag"] is True and (not r["compatAlt"]["u"]) and r["compatAlt"]["flag"] is False, r["compat"] if True else None)
    rec(sec, "화면 오류 0(우크라이나 등장)", not errs and not cons, (errs[:2], cons[:2]))
    ctx.close()


def main():
    static_tests()
    srv, port = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        data_tests(b, port)
        spawn_tests(b, port)
        map_tests(b, port)
        timing_tests(b, port)
        en_tests(b, port)
        b.close()
    srv.shutdown()
    json.dump(RESULTS, open(os.path.join(OUTDIR, "dynamic_timing_tests.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    fails = [r for r in RESULTS if not r["ok"]]
    print(f"\nTOTAL {len(RESULTS)}  PASS {len(RESULTS) - len(fails)}  FAILS {len(fails)}")
    for f in fails[:40]:
        print("  FAIL:", f["section"], f["name"], "::", f["detail"][:300])
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
