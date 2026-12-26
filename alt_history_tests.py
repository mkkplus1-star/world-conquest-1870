#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-26 대체역사 동적 조건·가중치 엔진 검증 — 《세계대전 : 슈퍼파워 1870》.

검증 항목:
 A. static  : 엔진 함수·37종 ALT_EVENTS 조건 연결·고정 0.3 확률 제거·기참전 가드 보존·영문판 동기화
 B. contrast: 대표 12개 시나리오의 극단 조건 대조(긴장 15+우호 vs 90+적대, 호황 vs 침체 등)
 C. coverage: 37종 전부 점수 [5,95] 범위 · 조건에 따라 30%에서 벗어남 · 근거 라벨 존재
 D. boundary: 확률 경계(Math.random < pct) · 5~95% 클램프 · 몬테카를로 발생률 검증
 E. binding : 실제 이벤트 발동(1914·1950·1962)·팝업 근거 태그·연대기 1줄·altBasis 저장·역사대로 분기 시 태그 숨김
 F. compat  : 세이브 호환(altBasis 없는 구세이브) · 독일 분단 판정 조건 점수
 G. en      : 영문판 근거 태그(Basis)·한글 0

실행: python3 alt_history_tests.py
출력: evidence/alt-history-1226/alt_history_tests.json
"""
import json, os, re, sys, time, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUTDIR = os.path.join(ROOT, "evidence", "alt-history-1226")
os.makedirs(OUTDIR, exist_ok=True)
RESULTS = []
HANG = re.compile(r'[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]')

ALT_YEARS = [1889, 1894, 1898, 1905, 1910, 1914, 1915, 1917, 1918, 1919, 1922, 1923, 1929, 1931,
             1933, 1936, 1937, 1939, 1940, 1941, 1945, 1947, 1948, 1949, 1950, 1956, 1958, 1961,
             1964, 1969, 1978, 1985, 1987, 1990, 1991, 1997, 2016]  # ALT_EVENTS 37종
SPECIAL_YEARS = [1962, 2000, 2018]  # 쿠바 위기·남북 정상회담(전용 핸들러)


def rec(section, name, ok, detail=""):
    RESULTS.append({"section": section, "name": name, "ok": bool(ok), "detail": str(detail)[:600]})
    print(("PASS" if ok else "FAIL"), f"[{section}] {name}", (":: " + str(detail)[:420]) if detail else "")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class Reuse(socketserver.TCPServer): allow_reuse_address = True
    srv = Reuse(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def new_page(b, w=1280, h=900):
    ctx = b.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    errs, cons = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    return ctx, pg, errs, cons


START_JS = """([y, nid]) => {
  if (document.getElementById('reg-all')) document.getElementById('reg-all').click();
  [...document.querySelectorAll('#scenario-grid button')].find(x => x.innerText.trim().startsWith(String(y))).click();
  const n = NATIONS.find(x => x.id === nid);
  [...document.querySelectorAll('#nation-grid button')].find(x => x.innerText.includes(n.flag)).click();
  document.querySelector('button[onclick="startGame()"]').click();
}"""

CLOSE_JS = """() => {
  const ev = document.getElementById('event-modal'), res = document.getElementById('result-modal');
  if (!ev.classList.contains('hidden')) {
    const b = ev.querySelector('#event-choices button');
    if (b) b.click();
    return 'ev';
  }
  if (!res.classList.contains('hidden')) { const ok = document.getElementById('result-ok'); if (ok) ok.click(); return 'res'; }
  return '';
}"""


def kill_modals(pg):
    pg.wait_for_timeout(680)
    for _ in range(6):
        r = pg.evaluate(CLOSE_JS)
        if not r:
            break
        pg.wait_for_timeout(120)
        pg.evaluate(CLOSE_JS)
        pg.wait_for_timeout(120)


def start(pg, y, nid):
    pg.evaluate(START_JS, [y, nid])
    pg.wait_for_timeout(750)
    kill_modals(pg)


PATCH_JS = r"""
([year, patch, patch2]) => {
  const keys = ['tension','stability','stats','civ','mil','treasury','warSupport','ideology','popularity','relations','tradePartners','altOutcomes','wwiHappened','wwiiHappened','world','nukes','wars','aiWars','mp','regimes'];
  const snap = {}; keys.forEach(k => snap[k] = JSON.stringify(state[k] === undefined ? null : state[k]));
  const restore = () => keys.forEach(k => { if (snap[k] !== undefined) state[k] = JSON.parse(snap[k]); });
  const apply = (p) => {
    Object.keys(p || {}).forEach(k => {
      if (k === 'rel') { Object.keys(p.rel).forEach(id => { state.relations[id] = p.rel[id]; }); }
      else if (k === 'worldPatch') { Object.keys(p.worldPatch).forEach(id => { if (state.world[id]) Object.assign(state.world[id], p.worldPatch[id]); }); }
      else if (k === 'altOutcomes') { state.altOutcomes = Object.assign({}, p.altOutcomes); }
      else state[k] = JSON.parse(JSON.stringify(p[k]));
    });
  };
  const run = (p) => { restore(); apply(p); const s = computeAltHistoryScore(typeof year === 'object' ? year : {year}); return {pct: s.pct, label: s.label, delta: s.delta, reasons: s.reasons}; };
  const a = run(patch); const b = run(patch2); restore();
  return {a, b};
}
"""

STATS_DIP = lambda dip, army=22, navy=12, ind=20: {"army": army, "navy": navy, "ind": ind, "dip": dip}


# ------------------------------------------------------------------ A. static
def static_tests():
    s = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    en = open(os.path.join(ROOT, "en", "index.html"), encoding="utf-8").read()
    on = open(os.path.join(ROOT, "onestore", "index.html"), encoding="utf-8").read()
    for fn in ["function computeAltHistoryScore(", "function computeGermanyDivisionScore(", "function altRollHistory(",
               "function announceAltBasis(", "function altBasisLine(", "function germanyDivisionLine("]:
        rec("static", f"엔진 함수 존재 {fn[:34]}", fn in s)
    rec("static", "영문판·원스토어 빌드에도 엔진 동일 탑재", all(fn in en and fn in on for fn in
        ["function computeAltHistoryScore(", "function computeGermanyDivisionScore(", "function altRollHistory("]))
    fixed03 = [ln.strip() for ln in s.splitlines() if re.search(r"Math\.random\(\)\s*<\s*0\.3(?![0-9])", ln)]
    rec("static", "고정 30% 대체역사 굴림 제거(남은 0.3 굴림은 전투 손실 2곳뿐)", len(fixed03) == 2 and all(("e.ind" in x or "e.army" in x) for x in fixed03), [x[-70:] for x in fixed03])
    alt_br = [m.start() for m in re.finditer(r"eventStats\.alt\+\+", s)]
    unbound = [i for i in alt_br if ("altRollHistory(" not in s[max(0, i - 2200):i] and "strongEnough" not in s[max(0, i - 200):i + 80])]
    rec("static", "모든 대체역사 분기(eventStats.alt++)가 조건 엔진 경유", len(alt_br) >= 13 and not unbound, f"branches={len(alt_br)} unbound={len(unbound)}")
    rec("static", "엔진 경유 굴림 호출 14곳 이상", s.count("altRollHistory(") >= 14 and s.count("altRollHistory(") == en.count("altRollHistory("), s.count("altRollHistory("))
    # ALT_EVENTS 37종 모두 엔진 분기에 등장
    i0 = s.index("function computeAltHistoryScore(")
    i1 = s.index("function altRollHistory(", i0)
    body = s[i0:i1]
    missing = [y for y in ALT_YEARS if ("year === %d" % y) not in body]
    rec("static", "ALT_EVENTS 37종 모두 조건 분기 연결", not missing, missing)
    rec("static", "1962·2000·2018 전용 분기 연결", all(("year === %d" % y) in body for y in SPECIAL_YEARS))
    rec("static", "확률 범위 5%~95% 상수", "const ALT_SCORE = { base: 30, min: 5, max: 95 };" in s)
    rec("static", "기참전 가드 보존(playerAlreadyAtWar·worldWarOngoingChoices)", "function playerAlreadyAtWar()" in s and "function worldWarOngoingChoices(" in s and "if (!(opts && opts.outbreak) && playerAlreadyAtWar()) return worldWarOngoingChoices(kind);" in s)
    rec("static", "1910 국력 억지(strongEnough) 확정 분기 보존", "const strongEnough = !jp || playerPower() >= jp * 0.85;" in s)
    rec("static", "팝업 근거 태그 요소(#event-basis) · 연대기 필터", 'id="event-basis"' in s and "|대체역사 발동)" in s and "recordChronicle('[대체역사] ' + title" in s)
    rec("static", "구세이브 호환 초기화(altBasis·germanyDivisionBasis)", "if (!d.altBasis || typeof d.altBasis !== 'object') state.altBasis = {};" in s and "if (d.germanyDivisionBasis === undefined) state.germanyDivisionBasis = null;" in s)
    # 영문판: 새 한글 단위 0 + Basis 문구
    rec("static", "영문판 근거 태그 번역(Basis: …)·발동 로그 번역", "return 'Basis: ' + (sc.label || 'default conditions') + ' → ' + sc.pct + '%';" in en and "[Alt-history triggered] " in en and "[Alt-history] " in en)


# ------------------------------------------------------------------ B. contrast
def contrast_tests(b, url):
    sec = "contrast"
    # ---- page 1: 1914 germany (many European events use player's own relations)
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")

    def pair(year, pa, pb):
        return pg.evaluate(PATCH_JS, [year, pa, pb])

    # 1) 1914 사라예보 위기 · 대전 회피
    r = pair(1914, {"tension": 12, "stability": 85, "stats": STATS_DIP(55), "rel": {"france": 60, "uk": 60, "russia": 60, "austria": 60, "italy": 50}},
             {"tension": 92, "stability": 25, "stats": STATS_DIP(5), "rel": {"france": -85, "uk": -85, "russia": -85, "austria": -85, "italy": -80}})
    rec(sec, "① 1914 대전 회피: 긴장 12·열강 우호·외교 55 vs 긴장 92·적대·외교 5",
        r["a"]["pct"] >= 75 and r["b"]["pct"] <= 15 and (r["a"]["pct"] - r["b"]["pct"]) >= 50
        and "긴장도 낮음" in r["a"]["label"] and "긴장도 높음" in r["b"]["label"],
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")

    # 2) 1939 대전 연기
    r = pair(1939, {"tension": 12, "stats": STATS_DIP(55), "altOutcomes": {"1914": True, "1933": True, "1918": False}, "rel": {"poland": 60, "france": 50, "uk": 50}},
             {"tension": 92, "stats": STATS_DIP(5), "altOutcomes": {}, "rel": {"poland": -70, "france": -70, "uk": -70}})
    rec(sec, "② 1939 대전 연기: 저긴장+독일 공화정(1933)+독일-폴란드 우호 vs 고긴장+적대",
        r["a"]["pct"] >= 75 and r["b"]["pct"] <= 15 and (r["a"]["pct"] - r["b"]["pct"]) >= 50
        and ("1933" in r["a"]["label"] or "긴장도 낮음" in r["a"]["label"]),
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")

    # 3) 1929 대공황 조기 수습
    r = pair(1929, {"tension": 15, "stats": STATS_DIP(55, ind=85), "civ": 20, "treasury": 450},
             {"tension": 85, "stats": STATS_DIP(5, ind=20), "civ": 3, "treasury": -150})
    rec(sec, "③ 1929 대공황 조기 수습: 호황(산업 85·국고 450·외교 55) vs 침체(산업 20·국고 -150·외교 5)",
        r["a"]["pct"] >= 65 and r["b"]["pct"] <= 25 and (r["a"]["pct"] - r["b"]["pct"]) >= 40,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")

    # 4) 1933 독일 공화정 존속
    r = pair(1933, {"tension": 15, "stability": 85, "altOutcomes": {"1929": True, "1923": True}, "worldPatch": {"germany": {"ind": 60}, "france": {"ind": 40}}},
             {"tension": 90, "stability": 25, "ideology": "fascist", "altOutcomes": {}, "worldPatch": {"germany": {"ind": 18}, "france": {"ind": 45}}})
    rec(sec, "④ 1933 독일 공화정 존속: 대공황 수습+바이마르 안정+안정 85 vs 고긴장+파시즘+안정 25",
        r["a"]["pct"] >= 70 and r["b"]["pct"] <= 25 and (r["a"]["pct"] - r["b"]["pct"]) >= 50,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")

    # 5) 1918 베르사유의 가혹한 평화
    r = pair(1918, {"tension": 20, "stats": STATS_DIP(55), "rel": {"france": 45, "uk": 45}, "wars": []},
             {"tension": 85, "stats": STATS_DIP(5), "rel": {"france": -70, "uk": -70}, "wars": [{"target": "russia"}]})
    rec(sec, "⑤ 1918 베르사유: 저긴장+화해+외교 55 vs 고긴장(전후)+독일 반감+전쟁 중",
        r["a"]["pct"] >= 55 and r["b"]["pct"] <= 30 and (r["a"]["pct"] - r["b"]["pct"]) >= 30,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")

    # 6) 1940 프랑스 전선 사수 (프랑스-독일 전력비)
    r = pair(1940, {"tension": 25, "worldPatch": {"france": {"army": 95, "navy": 40, "ind": 60, "mp": 45}}},
             {"tension": 55, "worldPatch": {"france": {"army": 12, "navy": 6, "ind": 16, "mp": 8}}})
    rec(sec, "⑥ 1940 프랑스 전선 사수: 프랑스 전력 대등 vs 독일 전격전 압도",
        r["a"]["pct"] >= r["b"]["pct"] + 25 and "프랑스-독일 전력 대등" in r["a"]["label"] and "독일 전격전 우세" in r["b"]["label"],
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    rec(sec, "1914 독일 페이지 오류 0", not errs, errs[:2])
    ctx.close()

    # ---- page 2: 1936 japan (1941 미일 관계)
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1936, "japan")
    r = pg.evaluate(PATCH_JS, [1941,
        {"tension": 15, "stats": STATS_DIP(45, army=40, navy=30, ind=30), "rel": {"usa": 65}, "wars": []},
        {"tension": 90, "stats": STATS_DIP(5, army=40, navy=30, ind=30), "rel": {"usa": -85}, "wars": []}])
    rec(sec, "⑦ 1941 태평양 회피: 미일 우호(+65)·긴장 15 vs 미일 적대(-85)·긴장 90",
        r["a"]["pct"] >= 60 and r["b"]["pct"] <= 25 and (r["a"]["pct"] - r["b"]["pct"]) >= 35,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    rec(sec, "1936 일본 페이지 오류 0", not errs, errs[:2])
    ctx.close()

    # ---- page 3: 1945 korea (1948·1950)
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1945, "korea")
    r = pg.evaluate(PATCH_JS, [1950,
        {"tension": 15, "stats": STATS_DIP(55, army=30, navy=15, ind=25), "rel": {"north_korea": 35, "usa": 60, "russia": 55}, "worldPatch": {"north_korea": {"army": 12, "navy": 4, "ind": 8, "mp": 10}}},
        {"tension": 90, "stats": STATS_DIP(5, army=30, navy=15, ind=25), "rel": {"north_korea": -85, "usa": -60, "russia": -60}, "worldPatch": {"north_korea": {"army": 220, "navy": 90, "ind": 70, "mp": 45}}}])
    rec(sec, "⑧ 1950 전쟁 회피: 남북 우호(+35)·저긴장·남한 우세 vs 남북 적대(-85)·고긴장·북한 우세",
        r["a"]["pct"] >= 60 and r["b"]["pct"] <= 25 and (r["a"]["pct"] - r["b"]["pct"]) >= 40,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    r = pg.evaluate(PATCH_JS, [1948,
        {"tension": 15, "stats": STATS_DIP(55), "rel": {"north_korea": 35}, "stability": 80},
        {"tension": 90, "stats": STATS_DIP(5), "rel": {"north_korea": -85}, "stability": 30}])
    rec(sec, "⑨ 1948 통일 정부 수립: 남북 우호(+35)·저긴장 vs 남북 적대(-85)·고긴장",
        r["a"]["pct"] >= 55 and r["b"]["pct"] <= 30 and (r["a"]["pct"] - r["b"]["pct"]) >= 30
        and "남북 우호" in r["a"]["label"] and "남북 적대" in r["b"]["label"],
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    rec(sec, "1945 한국 페이지 오류 0", not errs, errs[:2])
    ctx.close()

    # ---- page 4: 1962 usa (쿠바 위기 — 긴장 높을수록 위기 격화 확률↑)
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1962, "usa")
    r = pg.evaluate(PATCH_JS, [1962,
        {"tension": 92, "rel": {"russia": -85}, "warSupport": 80},
        {"tension": 15, "rel": {"russia": 65}, "warSupport": 35}])
    rec(sec, "⑩ 1962 쿠바 위기: 긴장 92·미소 적대·전쟁 지지 80 vs 긴장 15·미소 우호·지지 35",
        r["a"]["pct"] >= 65 and r["b"]["pct"] <= 35 and (r["a"]["pct"] - r["b"]["pct"]) >= 35
        and "긴장도 높음" in r["a"]["label"],
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    rec(sec, "1962 미국 페이지 오류 0", not errs, errs[:2])
    ctx.close()

    # ---- page 5: 1991 russia (소련 존속)
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1991, "russia")
    r = pg.evaluate(PATCH_JS, [1991,
        {"tension": 25, "stability": 85, "ideology": "communist", "altOutcomes": {"1985": True}, "stats": STATS_DIP(40, army=120, navy=60, ind=70), "mp": 40, "wars": []},
        {"tension": 85, "stability": 25, "ideology": "democratic", "altOutcomes": {}, "stats": STATS_DIP(10, army=15, navy=6, ind=20), "mp": 5,
         "worldPatch": {"usa": {"army": 300, "navy": 120, "ind": 90, "mp": 60, "nukes": 4}}, "wars": []}])
    rec(sec, "⑪ 1991 소련 존속: 소련 전력 우위·강경 노선(1985)·안정 85 vs 소련 붕괴·고긴장·안정 25",
        r["a"]["pct"] >= 70 and r["b"]["pct"] <= 30 and (r["a"]["pct"] - r["b"]["pct"]) >= 50,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    rec(sec, "1991 러시아 페이지 오류 0", not errs, errs[:2])
    ctx.close()

    # ---- page 6: 1914 russia (1917 러시아 혁명 좌절)
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "russia")
    r = pg.evaluate(PATCH_JS, [1917,
        {"tension": 20, "stability": 85, "wwiHappened": False, "wars": [], "stats": STATS_DIP(35, army=60, navy=25, ind=45)},
        {"tension": 85, "stability": 25, "wwiHappened": True, "wars": [{"target": "germany", "worldWar": "wwi"}],
         "stats": STATS_DIP(10, army=12, navy=4, ind=20), "worldPatch": {"germany": {"army": 160, "navy": 70, "ind": 70, "mp": 50}}}])
    rec(sec, "⑫ 1917 러시아 혁명 좌절: 1차대전 회피·안정 85·러시아 우세 vs 대전 진행·전쟁 피로·전력 열세",
        r["a"]["pct"] >= 70 and r["b"]["pct"] <= 25 and (r["a"]["pct"] - r["b"]["pct"]) >= 50,
        f"A={r['a']['pct']}% [{r['a']['label']}] / B={r['b']['pct']}% [{r['b']['label']}]")
    rec(sec, "1914 러시아 페이지 오류 0", not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ C. coverage
EXTREME_JS = r"""
() => {
  const YEARS = %s.concat(%s);
  const backup = JSON.parse(JSON.stringify({tension: state.tension, stability: state.stability, stats: state.stats, civ: state.civ, mil: state.mil, treasury: state.treasury, warSupport: state.warSupport, ideology: state.ideology, popularity: state.popularity, relations: state.relations, tradePartners: state.tradePartners, altOutcomes: state.altOutcomes, wwiHappened: state.wwiHappened, wwiiHappened: state.wwiiHappened}));
  const applyHi = () => {
    state.tension = 8; state.stability = 88; state.stats.dip = 60; state.civ = 16; state.mil = 10; state.treasury = 600; state.warSupport = 45;
    state.ideology = 'democratic'; state.popularity = {democratic: 60, fascist: 5, communist: 5, nonaligned: 30};
    Object.keys(state.relations || {}).forEach(k => state.relations[k] = 70);
    state.tradePartners = ['usa','uk','france','germany','japan','china'];
    state.altOutcomes = {}; [1914,1915,1917,1918,1919,1922,1923,1929,1931,1933,1936,1937,1940,1941,1945,1947,1948,1950,1956,1958,1964,1978,1985,1990,1997].forEach(y => state.altOutcomes[y] = true);
    state.wwiHappened = false; state.wwiiHappened = false;
  };
  const applyLo = () => {
    state.tension = 95; state.stability = 25; state.stats.dip = 5; state.civ = 2; state.mil = 1; state.treasury = -50; state.warSupport = 80;
    state.ideology = 'fascist'; state.popularity = {democratic: 5, fascist: 50, communist: 35, nonaligned: 10};
    Object.keys(state.relations || {}).forEach(k => state.relations[k] = -80);
    state.tradePartners = [];
    state.altOutcomes = {};
    state.wwiHappened = true; state.wwiiHappened = true;
  };
  const base = {}, hi = {}, lo = {}, labels = {};
  YEARS.forEach(y => { const s = computeAltHistoryScore({year: y}); base[y] = s.pct; labels[y] = s.label; });
  applyHi(); YEARS.forEach(y => hi[y] = computeAltHistoryScore({year: y}).pct);
  applyLo(); YEARS.forEach(y => lo[y] = computeAltHistoryScore({year: y}).pct);
  for (const k of Object.keys(backup)) state[k] = backup[k];
  return {years: YEARS, base, hi, lo, labels};
}
""" % (json.dumps(ALT_YEARS), json.dumps(SPECIAL_YEARS))


def coverage_tests(b, url):
    sec = "coverage"
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    alt_keys = pg.evaluate("() => Object.keys(ALT_EVENTS).map(Number).sort((a,b)=>a-b)")
    rec(sec, "ALT_EVENTS 키 = 기대 37종", alt_keys == ALT_YEARS, len(alt_keys))
    r = pg.evaluate(EXTREME_JS)
    all_y = r["years"]
    vals = [r["base"][str(y)] for y in all_y] + [r["hi"][str(y)] for y in all_y] + [r["lo"][str(y)] for y in all_y]
    rec(sec, "전 연도·전 조건 확률이 5~95 정수 범위", all(isinstance(v, int) and 5 <= v <= 95 for v in vals),
        f"min={min(vals)} max={max(vals)}")
    moved = [y for y in all_y if (r["hi"][str(y)] != 30 or r["lo"][str(y)] != 30)]
    rec(sec, "37종+3 모두 조건에 따라 30% 고정에서 벗어남", len(moved) == len(all_y), f"{len(moved)}/{len(all_y)} missing={[y for y in all_y if y not in moved]}")
    span = {y: abs(r["hi"][str(y)] - r["lo"][str(y)]) for y in all_y}
    big = [y for y in all_y if span[y] >= 20]
    rec(sec, "전역 극단 조건만으로 대조 폭 20%p 이상인 연도 30종 이상(나머지는 전력비·고유 조건형)", len(big) >= 30, f"{len(big)}/{len(all_y)} span>=20: " + str(sorted(big)) + " small=" + str(sorted(set(all_y) - set(big))))
    rec(sec, "모든 연도 근거 라벨 비어 있지 않음", all(r["labels"][str(y)].strip() for y in all_y))
    rec(sec, "조건 화면 오류 0", not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ D. boundary
BOUNDARY_JS = r"""
() => {
  const out = {};
  const sc = computeAltHistoryScore(1914);
  out.pct = sc.pct;
  const R = Math.random;
  Math.random = () => (sc.pct / 100) - 0.02; out.lowOk = altRollHistory(1914).ok;
  Math.random = () => (sc.pct / 100) + 0.02; out.highOk = altRollHistory(1914).ok;
  Math.random = R;
  // 몬테카를로: 시드 LCG 2000회
  let s = 20261226;
  const lcg = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
  Math.random = lcg;
  let hit = 0; const N = 2000;
  for (let i = 0; i < N; i++) { if (altRollHistory(1914).ok) hit++; }
  Math.random = R;
  out.rate = hit / N;
  // 클램프: 극단 확률 상수 확인
  out.clampLow = altClampPct(-500); out.clampHigh = altClampPct(500);
  return out;
}
"""

GERMANY_DIV_JS = r"""
() => {
  const snap = JSON.stringify({t: state.tension, d: state.stats.dip, w: state.wwiiHappened, a: state.altOutcomes, r: state.relations});
  state.wwiiHappened = false; state.tension = 15; state.stats.dip = 55; state.altOutcomes = {1933: true, 1939: true, 1945: true};
  Object.keys(state.relations).forEach(k => state.relations[k] = 50);
  const a = computeGermanyDivisionScore();
  const back = JSON.parse(snap);
  const snap2 = JSON.stringify({t: state.tension, d: state.stats.dip, w: state.wwiiHappened, a: state.altOutcomes, r: state.relations});
  state.wwiiHappened = true; state.tension = 85; state.stats.dip = 5; state.altOutcomes = {1933: false, 1939: false, 1945: false};
  Object.keys(state.relations).forEach(k => state.relations[k] = -70);
  const b = computeGermanyDivisionScore();
  state.tension = back.t; state.stats.dip = back.d; state.wwiiHappened = back.w; state.altOutcomes = back.a; state.relations = back.r;
  // rollGermanyDivision 저장 확인
  state.germanyDivisionOutcome = null; state.germanyDivisionBasis = null;
  const R = Math.random; Math.random = () => 0.01;
  const outcomeHi = rollGermanyDivision(); const basisHi = state.germanyDivisionBasis; const lineHi = germanyDivisionLine();
  Math.random = R;
  state.germanyDivisionOutcome = null; state.germanyDivisionBasis = null;
  return {a: a.pct, aLabel: a.label, b: b.pct, bLabel: b.label, outcomeHi, basisHi, line: lineHi};
}
"""


def boundary_tests(b, url):
    sec = "boundary"
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    r = pg.evaluate(BOUNDARY_JS)
    rec(sec, "확률 경계: 임의값 pct-2%p는 발동, pct+2%p는 미발동", r["lowOk"] and not r["highOk"], r)
    rec(sec, "몬테카를로 2000회 발생률이 계산 확률과 ±4%p 이내",
        abs(r["rate"] - r["pct"] / 100) <= 0.04, f"pct={r['pct']}% rate={r['rate']*100:.1f}%")
    rec(sec, "클램프 5/95", r["clampLow"] == 5 and r["clampHigh"] == 95, r)
    g = pg.evaluate(GERMANY_DIV_JS)
    rec(sec, "1949 독일 통일(대체역사) 점수: 대전 회피·공화정 존속·미소 우호 vs 대립", g["a"] >= 60 and g["b"] <= 25 and g["a"] >= g["b"] + 40,
        f"A={g['a']}% [{g['aLabel']}] / B={g['b']}% [{g['bLabel']}]")
    rec(sec, "rollGermanyDivision이 근거 저장·로그 줄 생성", g["outcomeHi"] in ("unified", "divided") and g["basisHi"] and g["basisHi"].startswith("발동 근거: ") and "발동 근거: " in g["line"],
        f"outcome={g['outcomeHi']} basis={g['basisHi']} line={g['line'][:80]}")
    rec(sec, "경계·독일 분단 점검 오류 0", not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ E. binding (UI)
FORCE_MONTH_JS = """([month, force, patch]) => {
  if (patch) {
    Object.keys(patch).forEach(k => {
      if (k === 'rel') Object.keys(patch.rel).forEach(id => state.relations[id] = patch.rel[id]);
      else if (k === 'altOutcomes') state.altOutcomes = Object.assign({}, patch.altOutcomes);
      else state[k] = patch[k];
    });
  }
  state.month = month;
  const R = Math.random; Math.random = () => force;
  try { checkEvents(); } finally { Math.random = R; }
  return {ev: !document.getElementById('event-modal').classList.contains('hidden')};
}"""


def binding_tests(b, url):
    sec = "binding"
    # (a) 1914 대체역사: 근거 태그·연대기·altBasis
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    pg.evaluate(FORCE_MONTH_JS, [8, 0.001, {"tension": 12, "stats": STATS_DIP(55), "rel": {"france": 60, "uk": 60, "russia": 60, "austria": 60}}])
    pg.wait_for_timeout(180)
    st = pg.evaluate("""() => ({
      cat: document.getElementById('event-category').innerText,
      title: document.getElementById('event-title').innerText,
      basis: document.getElementById('event-basis').innerText,
      hidden: document.getElementById('event-basis').classList.contains('hidden'),
      altBasis: state.altBasis[1914] || null,
      chronicle: (state.chronicle || []).slice(-1)[0] || null,
      logTop: document.getElementById('log-box').innerText.split('\\n')[0] || ''
    })""")
    rec(sec, "1914 대체역사 팝업에 '발동 근거' 태그 표시", st["cat"] == "대체역사 이벤트" and st["title"] == "사라예보 위기, 대전 회피"
        and not st["hidden"] and "발동 근거:" in st["basis"] and "긴장도 낮음(12)" in st["basis"] and "→" in st["basis"] and "%" in st["basis"], st["basis"])
    rec(sec, "state.altBasis[1914] 저장(확률·근거)", bool(st["altBasis"]) and st["altBasis"]["pct"] >= 75 and "긴장도 낮음" in st["altBasis"]["label"], st["altBasis"])
    rec(sec, "연대기 1줄에 근거 태그 포함", bool(st["chronicle"]) and "[대체역사]" in st["chronicle"]["text"] and "발동 근거:" in st["chronicle"]["text"], st["chronicle"])
    rec(sec, "로그에 [대체역사 발동] 근거 줄", "[대체역사 발동]" in st["logTop"] and "발동 근거:" in st["logTop"], st["logTop"][:120])
    pg.screenshot(path=os.path.join(OUTDIR, "popup_alt_basis_1914.png"))
    rec(sec, "1914 대체역사 화면 오류 0", not errs, errs[:2])
    ctx.close()

    # (b) 역사대로 분기: 근거 태그 숨김
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    pg.evaluate(FORCE_MONTH_JS, [8, 0.99, None])
    pg.wait_for_timeout(180)
    st = pg.evaluate("""() => ({
      cat: document.getElementById('event-category').innerText,
      title: document.getElementById('event-title').innerText,
      basis: document.getElementById('event-basis').innerText,
      hidden: document.getElementById('event-basis').classList.contains('hidden'),
      altBasis: state.altBasis[1914] || null
    })""")
    rec(sec, "역사대로 분기(1914 발발)에는 근거 태그 숨김·altBasis 없음", st["cat"] == "세계사 이벤트" and st["hidden"] and st["basis"] == "" and st["altBasis"] is None, st)
    rec(sec, "1914 역사대로 화면 오류 0", not errs, errs[:2])
    ctx.close()

    # (c) 1950 한국 전용 핸들러: 근거 태그
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1945, "korea")
    pg.evaluate("""() => { state.year = 1950; state.koreaDivided = true; state.koreaUnifiedBy = null;
      if (state.world.north_korea) { state.world.north_korea.status = 'independent'; state.world.north_korea.owner = null; } }""")
    pg.evaluate(FORCE_MONTH_JS, [6, 0.001, {"tension": 15, "stats": STATS_DIP(55, army=30, navy=15, ind=25), "rel": {"north_korea": 35}}])
    pg.wait_for_timeout(180)
    st = pg.evaluate("""() => ({
      cat: document.getElementById('event-category').innerText,
      title: document.getElementById('event-title').innerText,
      basis: document.getElementById('event-basis').innerText,
      hidden: document.getElementById('event-basis').classList.contains('hidden'),
      altBasis: state.altBasis[1950] || null
    })""")
    rec(sec, "1950 한국 전용 분기에도 근거 태그·altBasis[1950]",
        st["cat"] == "대체역사 이벤트" and not st["hidden"] and "발동 근거:" in st["basis"] and bool(st["altBasis"])
        and ("회피" in st["title"]), f"{st['title']} / {st['basis']}")
    rec(sec, "1950 화면 오류 0", not errs, errs[:2])
    ctx.close()

    # (d) 1962 쿠바 위기: 근거 태그
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1962, "usa")
    pg.evaluate(FORCE_MONTH_JS, [10, 0.001, {"tension": 92, "rel": {"russia": -85}, "warSupport": 80}])
    pg.wait_for_timeout(180)
    st = pg.evaluate("""() => ({
      cat: document.getElementById('event-category').innerText,
      title: document.getElementById('event-title').innerText,
      basis: document.getElementById('event-basis').innerText,
      hidden: document.getElementById('event-basis').classList.contains('hidden'),
      altBasis: state.altBasis[1962] || null
    })""")
    rec(sec, "1962 쿠바 위기 대체역사에도 근거 태그·altBasis[1962]",
        st["cat"] == "대체역사 이벤트" and "쿠바" in st["title"] and not st["hidden"] and "발동 근거:" in st["basis"] and "긴장도 높음(92)" in st["basis"] and bool(st["altBasis"]),
        f"{st['title']} / {st['basis']}")
    rec(sec, "1962 화면 오류 0", not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ F. compat
def compat_tests(b, url):
    sec = "compat"
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    pg.evaluate("""() => {
      state.altBasis = {1914: {pct: 80, label: 'x'}}; state.germanyDivisionBasis = '발동 근거: x → 50%';
      saveGame();
      const d = JSON.parse(localStorage.getItem('iron_chronicle_save'));
      delete d.altBasis; delete d.germanyDivisionBasis;
      localStorage.setItem('iron_chronicle_save', JSON.stringify(d));
    }""")
    pg.evaluate("() => loadGame()")
    pg.wait_for_timeout(300)
    st = pg.evaluate("() => ({ab: state.altBasis, gd: state.germanyDivisionBasis, ok: state.nation && state.nation.id === 'germany' || !!state.nationId, y: state.year})")
    rec(sec, "altBasis 없는 구세이브 불러오기 호환(오류 없이 기본값 복원)", isinstance(st["ab"], dict) and st["gd"] is None and not errs, f"{st} errs={errs[:2]}")
    # 노화·손상된 altBasis도 방어
    pg.evaluate("""() => { saveGame(); const d = JSON.parse(localStorage.getItem('iron_chronicle_save')); d.altBasis = 'broken'; localStorage.setItem('iron_chronicle_save', JSON.stringify(d)); loadGame(); }""")
    pg.wait_for_timeout(200)
    rec(sec, "손상된 altBasis 값도 객체로 복원", pg.evaluate("() => typeof state.altBasis === 'object' && state.altBasis !== null") and not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ G. en
def en_tests(b, url_en):
    sec = "en"
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url_en, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    labels = pg.evaluate("""() => { const ys = %s.concat(%s); const out = {}; ys.forEach(y => { const sc = computeAltHistoryScore({year: y}); out[y] = {label: sc.label, basis: altBasisLine(sc)}; }); return out; }""" % (json.dumps(ALT_YEARS), json.dumps(SPECIAL_YEARS)))
    bad = [y for y, v in labels.items() if HANG.search(v["label"]) or HANG.search(v["basis"])]
    rec(sec, "영문판 전 연도 근거 라벨 한글 0", not bad, bad[:6])
    pg.evaluate(FORCE_MONTH_JS, [8, 0.001, {"tension": 12, "stats": STATS_DIP(55), "rel": {"france": 60, "uk": 60, "russia": 60, "austria": 60}}])
    pg.wait_for_timeout(180)
    st = pg.evaluate("""() => ({basis: document.getElementById('event-basis').innerText, hidden: document.getElementById('event-basis').classList.contains('hidden'), title: document.getElementById('event-title').innerText, cat: document.getElementById('event-category').innerText})""")
    rec(sec, "영문판 팝업 근거 태그(Basis: … → %)·한글 0", not st["hidden"] and "Basis:" in st["basis"] and "→" in st["basis"] and "%" in st["basis"] and not HANG.search(st["basis"]) and not HANG.search(st["title"]),
        f"{st['cat']} / {st['title']} / {st['basis']}")
    rec(sec, "영문판 화면 오류 0", not errs, errs[:2])
    ctx.close()


def main():
    t0 = time.time()
    static_tests()
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/index.html"
    url_en = f"http://127.0.0.1:{port}/en/index.html"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        for fn, args in [(contrast_tests, (b, url)), (coverage_tests, (b, url)), (boundary_tests, (b, url)),
                         (binding_tests, (b, url)), (compat_tests, (b, url)), (en_tests, (b, url_en))]:
            try:
                fn(*args)
            except Exception:
                import traceback
                rec(fn.__name__, "EXCEPTION", False, traceback.format_exc()[-1400:])
        b.close()
    srv.shutdown(); srv.server_close()
    tot = len(RESULTS); fails = [r for r in RESULTS if not r["ok"]]
    out = {"total": tot, "pass": tot - len(fails), "fails": fails, "elapsed": round(time.time() - t0, 1), "results": RESULTS}
    json.dump(out, open(os.path.join(OUTDIR, "alt_history_tests.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nTOTAL {out['pass']}/{tot}  FAILS {len(fails)}  ({out['elapsed']}s)")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
