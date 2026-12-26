#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-26 대체역사 동적 조건·가중치 엔진 검증 — 《세계대전 : 슈퍼파워 1870》.

2차(조건 문턱 상향) 반영: 기본 12%, 클램프 3%~85%.
 - 긴장도 20 이하/75 이상, 외교력 65 이상, 양국 우호 +55 이상, 전력 1.55배 이상, 안정도 80 이상, 산업·경제 90 이상.

검증 항목:
 A. static  : 엔진 함수·37종 ALT_EVENTS 조건 연결·강화 문턱 상수·기참전 가드·strongEnough 보존·영문판 동기화
 B. contrast: 대표 12개 시나리오의 3단계 대조 — 보통 중립(10~20%) / 일부만 충족(25~40%) / 전 조건 극단(65~85%)
              + 단독 조건만으로는 36% 이하
 C. coverage: 37종 전부 점수 [3,85] 범위 · 조건에 따라 기본 12%에서 벗어남 · 근거 라벨 존재 · 평균 기준 확률
 D. boundary: 확률 경계(Math.random < pct) · 3~85% 클램프 · 몬테카를로 발생률 검증 · 독일 통일 판정 3단계
 E. binding : 실제 이벤트 발동(1914·1950·1962)·팝업 근거 태그·연대기 1줄·altBasis 저장·역사대로 분기 시 태그 숨김
 F. compat  : 세이브 호환(altBasis 없는 구세이브)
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
BASE = 12
MIN_P, MAX_P = 3, 85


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


# 여러 패치를 차례로 적용해 computeAltHistoryScore 결과를 돌려준다(각 패치 사이에 원상 복구).
MULTI_JS = r"""
([year, patches, scoreFn]) => {
  const keys = ['tension','stability','stats','civ','mil','treasury','warSupport','ideology','popularity','relations','tradePartners','altOutcomes','wwiHappened','wwiiHappened','world','nukes','wars','aiWars','mp','regimes','colonized','independenceDrive'];
  const snap = {}; keys.forEach(k => snap[k] = JSON.stringify(state[k] === undefined ? null : state[k]));
  const restore = () => keys.forEach(k => { if (snap[k] !== undefined) state[k] = JSON.parse(snap[k]); });
  const apply = (p) => {
    Object.keys(p || {}).forEach(k => {
      if (k === 'rel') { Object.keys(p.rel).forEach(id => { state.relations[id] = p.rel[id]; }); }
      else if (k === 'worldPatch') { Object.keys(p.worldPatch).forEach(id => { if (state.world[id]) Object.assign(state.world[id], p.worldPatch[id]); }); }
      else if (k === 'statsPatch') { Object.assign(state.stats, p.statsPatch); }
      else if (k === 'altOutcomes') { state.altOutcomes = Object.assign({}, p.altOutcomes); }
      else state[k] = JSON.parse(JSON.stringify(p[k]));
    });
  };
  const fn = (scoreFn === 'division') ? (() => computeGermanyDivisionScore()) : (() => computeAltHistoryScore({year}));
  const out = [];
  for (const p of patches) { restore(); apply(p); const s = fn(); out.push({pct: s.pct, delta: s.delta, label: s.label, reasons: s.reasons}); }
  restore();
  return out;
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
    rec("static", "엔진 경유 굴림 호출 14곳 이상 · 영문판 동일", s.count("altRollHistory(") >= 14 and s.count("altRollHistory(") == en.count("altRollHistory("), s.count("altRollHistory("))
    # ALT_EVENTS 37종 모두 엔진 분기에 등장
    i0 = s.index("function computeAltHistoryScore(")
    i1 = s.index("function altRollHistory(", i0)
    body = s[i0:i1]
    missing = [y for y in ALT_YEARS if ("year === %d" % y) not in body]
    rec("static", "ALT_EVENTS 37종 모두 조건 분기 연결", not missing, missing)
    rec("static", "1962·2000·2018 전용 분기 연결", all(("year === %d" % y) in body for y in SPECIAL_YEARS))
    rec("static", "확률 범위 3%~85%·기본 12% 상수", "const ALT_SCORE = { base: 12, min: 3, max: 85 };" in s)
    # 강화된 조건 문턱이 코드에 실제로 들어갔는지
    rec("static", "긴장도 낮음 문턱 20 이하", "if (T <= 20) add(pts * (0.55 + 0.45 * (20 - T) / 20), '긴장도 낮음(' + T + ')');" in body)
    rec("static", "외교력 문턱 65 이상", "if (d >= 65) add(Math.min(1.2, (d - 35) / 45) * pts, '외교력 높음(' + d + ')');" in body)
    rec("static", "우호도 문턱 +55 이상", "const hiT = Math.max(hi, 55);" in body)
    rec("static", "전력비 문턱 1.55배 이상", "const hiT = hi >= 1 ? Math.max(hi, 1.55) : hi + 0.05;" in body)
    rec("static", "안정도 문턱 80 이상", "if (S >= 80) add(Math.min(1.2, (S - 60) / 30) * pts + 2, '본국 안정도 높음(' + S + ')');" in body)
    rec("static", "경제 호황 문턱 90 이상", "if (e >= 90) add(Math.min(1.2, (e - 60) / 40) * pts, '경제 호황(' + e + ')');" in body)
    rec("static", "기참전 가드 보존(playerAlreadyAtWar·worldWarOngoingChoices)", "function playerAlreadyAtWar()" in s and "function worldWarOngoingChoices(" in s and "if (!(opts && opts.outbreak) && playerAlreadyAtWar()) return worldWarOngoingChoices(kind);" in s)
    rec("static", "1910 국력 억지(strongEnough) 확정 분기 보존", "const strongEnough = !jp || playerPower() >= jp * 0.85;" in s)
    rec("static", "팝업 근거 태그 요소(#event-basis) · 연대기 필터", 'id="event-basis"' in s and "|대체역사 발동)" in s and "recordChronicle('[대체역사] ' + title" in s)
    rec("static", "구세이브 호환 초기화(altBasis·germanyDivisionBasis)", "if (!d.altBasis || typeof d.altBasis !== 'object') state.altBasis = {};" in s and "if (d.germanyDivisionBasis === undefined) state.germanyDivisionBasis = null;" in s)
    rec("static", "영문판 근거 태그 번역(Basis: …)·발동 로그 번역", "return 'Basis: ' + (sc.label || 'default conditions') + ' → ' + sc.pct + '%';" in en and "[Alt-history triggered] " in en and "[Alt-history] " in en)


# ------------------------------------------------------------------ B. contrast (3단계)
# 시나리오별 [시작연도, 국가, 이벤트연도, {중립, 일부, 극단}] — 각 단계는 그 단계에서 충족시킬 조건만 바꾼다.
CONTRAST = [
 ("① 1914 대전 회피", 1914, "germany", 1914,
  {"tension":30,"stability":65,"statsPatch":{"dip":40},"rel":{"france":0,"uk":0,"russia":0,"austria":0},"wars":[],"_what":"긴장 30·외교 40·열강 0"},
  {"tension":20,"stability":65,"statsPatch":{"dip":65},"rel":{"france":0,"uk":0,"russia":0,"austria":0},"wars":[],"_what":"긴장 20 + 외교 65"},
  {"tension":8,"stability":88,"statsPatch":{"dip":85},"rel":{"france":90,"uk":90,"russia":90,"austria":90},"wars":[],"_what":"긴장 8·외교 85·열강 +90"}),
 ("② 1939 대전 연기", 1914, "germany", 1939,
  {"tension":30,"stability":65,"statsPatch":{"dip":40},"rel":{"poland":0,"france":0,"uk":0},"altOutcomes":{},"wars":[],"_what":"긴장 30·외교 40·분기 없음"},
  {"tension":20,"stability":65,"statsPatch":{"dip":40},"rel":{"poland":45,"france":0,"uk":0},"altOutcomes":{},"wars":[],"_what":"긴장 20 + 독일-폴란드 +45"},
  {"tension":8,"stability":88,"statsPatch":{"dip":85},"rel":{"poland":70,"france":0,"uk":0},"altOutcomes":{"1933":True,"1914":True},"wars":[],"_what":"긴장 8·외교 85·+70·1933·1914"}),
 ("③ 1929 대공황 조기 수습", 1914, "germany", 1929,
  {"tension":30,"statsPatch":{"dip":40,"ind":40},"civ":10,"treasury":200,"wars":[],"_what":"긴장 30·산업 40·국고 200"},
  {"tension":15,"statsPatch":{"dip":40,"ind":60},"civ":15,"treasury":300,"wars":[],"_what":"긴장 15 + 산업 105·국고 300"},
  {"tension":8,"statsPatch":{"dip":85,"ind":90},"civ":22,"treasury":600,"wars":[],"_what":"긴장 8·외교 85·산업 156·국고 600"}),
 ("④ 1933 독일 공화정 존속", 1914, "germany", 1933,
  {"tension":30,"stability":55,"altOutcomes":{},"wwiHappened":True,"worldPatch":{"germany":{"army":25,"navy":15,"ind":25},"france":{"army":50,"navy":25,"ind":45,"mp":35}},"_what":"긴장 30·안정 55·분기 없음"},
  {"tension":20,"stability":55,"altOutcomes":{"1929":True},"wwiHappened":True,"worldPatch":{"germany":{"army":25,"navy":15,"ind":25},"france":{"army":50,"navy":25,"ind":45,"mp":35}},"_what":"긴장 20 + 1929 수습"},
  {"tension":8,"stability":88,"altOutcomes":{"1929":True,"1923":True},"wwiHappened":False,"worldPatch":{"germany":{"army":50,"navy":30,"ind":60,"mp":40},"france":{"army":30,"navy":15,"ind":34,"mp":20}},"_what":"긴장 8·안정 88·1929·1923·대전 회피·독일 우세"}),
 ("⑤ 1918 베르사유", 1914, "germany", 1918,
  {"tension":30,"statsPatch":{"dip":40},"rel":{"france":0,"uk":0},"wars":[],"_what":"긴장 30·외교 40·화해 0"},
  {"tension":15,"statsPatch":{"dip":70},"rel":{"france":0,"uk":0},"wars":[],"_what":"긴장 15 + 외교 70"},
  {"tension":8,"statsPatch":{"dip":85},"rel":{"france":70,"uk":70},"wars":[],"_what":"긴장 8·외교 85·화해 +70"}),
 ("⑥ 1940 프랑스 전선 사수", 1914, "france", 1940,
  {"tension":30,"stability":55,"statsPatch":{"dip":40},"rel":{"uk":0,"germany":0},"worldPatch":{"germany":{"army":56,"navy":30,"ind":46,"mp":32}},"wars":[],"_what":"긴장 30·전력비 0.7·영불 0"},
  {"tension":15,"stability":55,"statsPatch":{"dip":40},"rel":{"uk":60,"germany":0},"worldPatch":{"germany":{"army":56,"navy":30,"ind":46,"mp":32}},"wars":[],"_what":"긴장 15 + 영불 +60"},
  {"tension":8,"stability":88,"statsPatch":{"dip":85,"army":95,"navy":40,"ind":60},"rel":{"uk":70,"germany":-40},"wars":[],"_what":"긴장 8·안정 88·전력비 2.4배·영불 +70"}),
 ("⑦ 1941 태평양 회피", 1936, "japan", 1941,
  {"tension":30,"stability":55,"statsPatch":{"dip":40},"rel":{"usa":10},"altOutcomes":{},"wars":[],"_what":"긴장 30·미일 +10"},
  {"tension":15,"stability":55,"statsPatch":{"dip":40},"rel":{"usa":45},"altOutcomes":{},"wars":[],"_what":"긴장 15 + 미일 +45"},
  {"tension":8,"stability":88,"statsPatch":{"dip":85},"rel":{"usa":70},"altOutcomes":{"1937":True},"wars":[],"_what":"긴장 8·안정 88·외교 85·미일 +70·1937"}),
 ("⑧ 1950 전쟁 회피", 1945, "korea", 1950,
  {"tension":30,"stability":55,"statsPatch":{"dip":40},"rel":{"north_korea":0},"altOutcomes":{},"_what":"긴장 30·외교 40·남북 0 (미소 적대는 구조적)"},
  {"tension":15,"stability":55,"statsPatch":{"dip":85},"rel":{"north_korea":45},"altOutcomes":{},"_what":"긴장 15·외교 85·남북 +45"},
  {"tension":8,"stability":88,"statsPatch":{"dip":85,"army":60,"navy":25,"ind":40},"rel":{"north_korea":70},"altOutcomes":{"1949":True},"_what":"긴장 8·안정 88·외교 85·남북 +70·남한 우세·1949"}),
 ("⑨ 1948 통일 정부", 1945, "korea", 1948,
  {"tension":30,"stability":55,"statsPatch":{"dip":40},"rel":{"north_korea":0},"altOutcomes":{},"_what":"긴장 30·외교 40·남북 0 (미소 적대는 구조적)"},
  {"tension":15,"stability":55,"statsPatch":{"dip":85},"rel":{"north_korea":45},"altOutcomes":{},"_what":"긴장 15·외교 85·남북 +45"},
  {"tension":8,"stability":88,"statsPatch":{"dip":85},"rel":{"north_korea":70},"altOutcomes":{"1945":True},"_what":"긴장 8·안정 88·외교 85·남북 +70·1945"}),
 ("⑩ 1962 쿠바 위기", 1962, "usa", 1962,
  {"tension":50,"rel":{"russia":0},"warSupport":50,"_what":"긴장 50·미소 0·지지 50 (핵 6기는 기본)"},
  {"tension":80,"rel":{"russia":-40},"warSupport":50,"_what":"긴장 80 + 미소 -40"},
  {"tension":92,"rel":{"russia":-85},"warSupport":80,"_what":"긴장 92·미소 -85·지지 80"}),
 ("⑪ 1991 소련 존속", 1991, "russia", 1991,
  {"tension":40,"stability":55,"ideology":"nonaligned","altOutcomes":{},"worldPatch":{"usa":{"army":300,"navy":120,"ind":90,"mp":60,"nukes":4}},"wars":[],"_what":"긴장 40·안정 55·비동맹·분기 없음·소련 열세"},
  {"tension":15,"stability":55,"ideology":"nonaligned","altOutcomes":{"1985":True},"worldPatch":{"usa":{"army":300,"navy":120,"ind":90,"mp":60,"nukes":4}},"wars":[],"_what":"긴장 15 + 1985 강경 노선"},
  {"tension":15,"stability":88,"ideology":"communist","altOutcomes":{"1985":True},"statsPatch":{"dip":85,"army":180,"navy":90,"ind":85},"mp":60,"wars":[],"_what":"긴장 15·안정 88·공산·1985·소련 우위 174%"}),
 ("⑫ 1917 러시아 혁명 좌절", 1914, "russia", 1917,
  {"tension":30,"stability":55,"statsPatch":{"dip":40,"army":45,"navy":28,"ind":45},"worldPatch":{"germany":{"army":70,"navy":40,"ind":50,"mp":40}},"wwiHappened":True,"wars":[],"_what":"대전 진행·안정 55·전력비 0.7·산업 0.9"},
  {"tension":30,"stability":55,"statsPatch":{"dip":40,"army":45,"navy":28,"ind":45},"worldPatch":{"germany":{"army":70,"navy":40,"ind":50,"mp":40}},"wwiHappened":False,"wars":[],"_what":"1차대전 회피 하나만"},
  {"tension":30,"stability":88,"statsPatch":{"dip":85,"army":100,"navy":40,"ind":85},"worldPatch":{"germany":{"army":70,"navy":40,"ind":50,"mp":40}},"wwiHappened":False,"wars":[],"_what":"대전 회피·안정 88·외교 85·러시아 압도·산업 1.7배"}),
]


def contrast_tests(b, url):
    sec = "contrast"
    # 시나리오별 페이지를 열어 3단계를 측정(같은 시작 상태 위에서 패치만 다르게)
    for title, sy, nid, ey, pN, pP, pE in CONTRAST:
        ctx, pg, errs, _ = new_page(b)
        pg.goto(url, wait_until="load"); pg.wait_for_timeout(250)
        start(pg, sy, nid)
        patches = [{k: v for k, v in pt.items() if k != "_what"} for pt in (pN, pP, pE)]
        r = pg.evaluate(MULTI_JS, [ey, patches, "alt"])
        n, p, e = r
        # 중립: 10~20% (1945 한국 시작 1948·1950은 미소 적대가 구조적 -70이라 바닥 3%)
        if sy == 1945 and nid == "korea":
            ok_n = MIN_P <= n["pct"] <= 12
            band_n = f"구조적 미소 적대 탓에 {MIN_P}~12%(바닥)"
        else:
            ok_n = 10 <= n["pct"] <= 20
            band_n = "10~20%"
        ok_p = 25 <= p["pct"] <= 40
        ok_e = 65 <= e["pct"] <= 85
        ok_mono = n["pct"] < p["pct"] < e["pct"] and (e["pct"] - n["pct"]) >= 40
        rec(sec, f"{title} — 3단계 [{pN['_what']} → {pP['_what']} → {pE['_what']}]",
            ok_n and ok_p and ok_e and ok_mono and not errs,
            f"중립 {n['pct']}% [{n['label']}] ({band_n}) / 일부 {p['pct']}% [{p['label']}] (25~40%) / 극단 {e['pct']}% [{e['label']}] (65~85%)" + (f" errs={errs[:1]}" if errs else ""))
        ctx.close()

    # 단독 조건 상한: 조건 하나만 극단으로 맞춰도 36% 이하
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(250)
    start(pg, 1914, "germany")
    single = [
        ("1914 긴장 0만", 1914, {"tension":0,"statsPatch":{"dip":40},"rel":{"france":0,"uk":0,"russia":0,"austria":0},"wars":[]}),
        ("1914 외교 100만", 1914, {"tension":45,"statsPatch":{"dip":100},"rel":{"france":0,"uk":0,"russia":0,"austria":0},"wars":[]}),
        ("1939 긴장 0만", 1939, {"tension":0,"statsPatch":{"dip":40},"rel":{"poland":0,"france":0,"uk":0},"altOutcomes":{},"wars":[]}),
        ("1962 긴장 100만", 1962, {"tension":100,"rel":{"russia":0},"warSupport":50}),
    ]
    outs = {}
    for nm, yv, pt in single:
        outs[nm] = pg.evaluate(MULTI_JS, [yv, [pt], "alt"])[0]
    rec(sec, "단독 조건만 극단으로 맞춰도 36% 이하(1~2개 조건 25~35% 수준)",
        all(v["pct"] <= 36 for v in outs.values()),
        " / ".join(f"{k} {v['pct']}% [{v['label']}]" for k, v in outs.items()))
    rec(sec, "1914 독일 페이지 오류 0", not errs, errs[:2])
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
    state.tradePartners = ['usa','uk','france','germany','japan','china','russia','austria'];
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
    rec(sec, "전 연도·전 조건 확률이 3~85 정수 범위", all(isinstance(v, int) and MIN_P <= v <= MAX_P for v in vals),
        f"min={min(vals)} max={max(vals)}")
    moved = [y for y in all_y if (r["hi"][str(y)] != BASE or r["lo"][str(y)] != BASE)]
    rec(sec, "37종+3 모두 조건에 따라 기본 12% 고정에서 벗어남", len(moved) == len(all_y), f"{len(moved)}/{len(all_y)} missing={[y for y in all_y if y not in moved]}")
    span = {y: abs(r["hi"][str(y)] - r["lo"][str(y)]) for y in all_y}
    big = [y for y in all_y if span[y] >= 20]
    rec(sec, "전역 극단 조건만으로 대조 폭 20%p 이상인 연도 30종 이상", len(big) >= 30, f"{len(big)}/{len(all_y)} small=" + str(sorted(set(all_y) - set(big))))
    avg_base = sum(r["base"][str(y)] for y in all_y) / len(all_y)
    rec(sec, "1914 독일 기본 상태 평균 발동 확률 12~22%(조건 없이 뿌려 주지 않음)", 12 <= avg_base <= 22, f"avg_base={avg_base:.1f}% base={[r['base'][str(y)] for y in all_y]}")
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


def boundary_tests(b, url):
    sec = "boundary"
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    r = pg.evaluate(BOUNDARY_JS)
    rec(sec, "확률 경계: 임의값 pct-2%p는 발동, pct+2%p는 미발동", r["lowOk"] and not r["highOk"], r)
    rec(sec, "몬테카를로 2000회 발생률이 계산 확률과 ±4%p 이내",
        abs(r["rate"] - r["pct"] / 100) <= 0.04, f"pct={r['pct']}% rate={r['rate']*100:.1f}%")
    rec(sec, "클램프 3/85", r["clampLow"] == MIN_P and r["clampHigh"] == MAX_P, r)
    # 1949 독일 통일 판정 3단계
    div_patches = [
        {"tension":40,"statsPatch":{"dip":40},"altOutcomes":{},"wwiiHappened":True,"rel":{"usa":0,"russia":0}},
        {"tension":30,"statsPatch":{"dip":40},"altOutcomes":{},"wwiiHappened":False,"rel":{"usa":0,"russia":0}},
        {"tension":8,"statsPatch":{"dip":40},"altOutcomes":{"1933":True,"1945":True},"wwiiHappened":False,"rel":{"usa":70,"russia":70}},
    ]
    g = pg.evaluate(MULTI_JS, [0, div_patches, "division"])
    gn, gp, ge = g
    rec(sec, "1949 독일 통일 3단계: 중립 10~20% / 일부(대전 회피) 25~40% / 전 조건 65~85%",
        10 <= gn["pct"] <= 20 and 25 <= gp["pct"] <= 40 and 65 <= ge["pct"] <= 85 and gn["pct"] < gp["pct"] < ge["pct"],
        f"중립 {gn['pct']}% [{gn['label']}] / 일부 {gp['pct']}% [{gp['label']}] / 극단 {ge['pct']}% [{ge['label']}]")
    # rollGermanyDivision 저장 확인
    st = pg.evaluate("""() => {
      state.germanyDivisionOutcome = null; state.germanyDivisionBasis = null;
      const R = Math.random; Math.random = () => 0.01;
      const outcomeHi = rollGermanyDivision(); const basisHi = state.germanyDivisionBasis; const lineHi = germanyDivisionLine();
      Math.random = R; state.germanyDivisionOutcome = null; state.germanyDivisionBasis = null;
      return {outcomeHi, basisHi, line: lineHi};
    }""")
    rec(sec, "rollGermanyDivision이 근거 저장·로그 줄 생성", st["outcomeHi"] in ("unified", "divided") and st["basisHi"] and st["basisHi"].startswith("발동 근거: ") and "발동 근거: " in st["line"],
        f"outcome={st['outcomeHi']} basis={st['basisHi']} line={st['line'][:80]}")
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
    # (a) 1914 대체역사: 극단 조건에서 근거 태그·연대기·altBasis
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    start(pg, 1914, "germany")
    pg.evaluate(FORCE_MONTH_JS, [8, 0.001, {"tension":8, "stability":88, "stats": STATS_DIP(85, army=41, navy=27, ind=36), "rel": {"france":90, "uk":90, "russia":90, "austria":90}}])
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
    rec(sec, "1914 대체역사 팝업에 '발동 근거' 태그 표시(극단 조건)",
        st["cat"] == "대체역사 이벤트" and st["title"] == "사라예보 위기, 대전 회피"
        and not st["hidden"] and "발동 근거:" in st["basis"] and "긴장도 낮음(8)" in st["basis"] and "→" in st["basis"] and "%" in st["basis"], st["basis"])
    rec(sec, "state.altBasis[1914] 저장(확률·근거)", bool(st["altBasis"]) and 65 <= st["altBasis"]["pct"] <= 85 and "긴장도 낮음" in st["altBasis"]["label"], st["altBasis"])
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
      // 2026-12-27 동적 시점 엔진: 이 검증은 대체역사 근거 태그만 보므로 1950 발동 시점을 정시로 고정한다
      state.timingPlan = { '1950': { key: '1950', y: 1950, m: 6, baseY: 1950, baseM: 6, shift: 0, tag: '', label: '테스트 고정', at: { y: 1950, m: 6 } } };
      EVENTS.forEach(e => { if (e.year < 1950) state.triggeredEvents.add(e.key || e.year); });
      if (state.world.north_korea) { state.world.north_korea.status = 'independent'; state.world.north_korea.owner = null; } }""")
    pg.evaluate(FORCE_MONTH_JS, [6, 0.001, {"tension":15, "stats": STATS_DIP(55, army=30, navy=15, ind=25), "rel": {"north_korea": 35}}])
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
    labels = pg.evaluate("""() => { const ys = %s.concat(%s); const out = {}; ys.forEach(y => { const sc = computeAltHistoryScore({year: y}); out[y] = {pct: sc.pct, label: sc.label, basis: altBasisLine(sc)}; }); return out; }""" % (json.dumps(ALT_YEARS), json.dumps(SPECIAL_YEARS)))
    bad = [y for y, v in labels.items() if HANG.search(v["label"]) or HANG.search(v["basis"])]
    rec(sec, "영문판 전 연도 근거 라벨 한글 0", not bad, bad[:6])
    pg.evaluate(FORCE_MONTH_JS, [8, 0.001, {"tension": 12, "stats": STATS_DIP(55), "rel": {"france": 90, "uk": 90, "russia": 90, "austria": 90}}])
    pg.wait_for_timeout(180)
    st = pg.evaluate("""() => ({basis: document.getElementById('event-basis').innerText, hidden: document.getElementById('event-basis').classList.contains('hidden'), title: document.getElementById('event-title').innerText, cat: document.getElementById('event-category').innerText})""")
    rec(sec, "영문판 팝업 근거 태그(Basis: … → %)·한글 0", not st["hidden"] and "Basis:" in st["basis"] and "→" in st["basis"] and "%" in st["basis"] and not HANG.search(st["basis"]) and not HANG.search(st["title"]),
        f"{st['cat']} / {st['title']} / {st['basis']}")
    rec(sec, "영문판 화면 오류 0", not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ H. 우크라이나 × 소련 해체 연동
UKR_JS = r"""() => {
  const origShow = window.showModal;
  const out = {};
  let lastModal = null;
  const prep = () => {
    lastModal = null;
    window.showModal = function(cat, yt, title, desc, choices, opts){ lastModal = { cat, title }; };
    state.scenarioYear = 1962; state.nationId = 'germany'; startGame(); state.modalOpen = false;
    state.wars = []; state.aiWars = [];
    state.year = 1991; state.month = 12;
    state.triggeredEvents = new Set(EVENTS.filter(e => (e.key || e.year) != 1991).map(e => e.key || e.year));
  };
  const only1991 = (y, m, shift) => {
    state.timingPlan = { '1991': { key: '1991', y, m, baseY: 1991, baseM: 12, shift: shift || 0, tag: '', label: '테스트 고정', at: { y: state.year, m: state.month } } };
  };
  const fire = (rnd) => { const R = Math.random; Math.random = () => rnd; try { checkEvents(); } finally { Math.random = R; } };

  // A. 역사대로 소련 해체 → 우크라이나 등장
  prep(); only1991(1991, 12, 0); fire(0.99);
  out.hist = { u: !!state.world.ukraine, alt: !!state.altOutcomes[1991], flag: state.ukraineIndependent,
               ideo: state.world.ukraine && state.world.ukraine.ideology, title: (lastModal || {}).title || '', cat: (lastModal || {}).cat || '' };

  // B. 대체역사 소련 존속 → 미등장 · 이후 연도에도 미등장 · 2014/2022 세계 이벤트는 교체
  prep(); only1991(1991, 12, 0); fire(0.0001);
  const b0 = { u: !!state.world.ukraine, alt: !!state.altOutcomes[1991], flag: state.ukraineIndependent, title: (lastModal || {}).title || '', cat: (lastModal || {}).cat || '' };
  for (const yy of [1992, 1995, 2000, 2010, 2023]) { state.year = yy; processNationAppearances(); }
  const b1 = { u: !!state.world.ukraine };
  const ev2014 = EVENTS.find(e => e.year === 2014), ev2022 = EVENTS.find(e => e.year === 2022);
  let rep2014 = null, rep2022 = null;
  try { rep2014 = eventReplaced(ev2014); rep2022 = eventReplaced(ev2022); } catch (e) { rep2014 = 'ERR ' + e; }
  out.alt = { b0, b1, rep2014, rep2022 };

  // C. 조기 해체(1990-12) → 1990년에 등장
  prep(); state.year = 1990; state.month = 12; only1991(1990, 12, -12); fire(0.99);
  out.early = { u: !!state.world.ukraine, y: state.year, name: nationName('ukraine') };

  // D. 지연 해체(1993-06) → 1991·1992 미등장 → 1993-06 등장
  prep(); state.year = 1991; state.month = 12; only1991(1993, 6, 18);
  processNationAppearances(); const d91 = !!state.world.ukraine;
  state.year = 1992; state.month = 12; processNationAppearances(); const d92 = !!state.world.ukraine;
  state.year = 1993; state.month = 6; fire(0.99);
  out.late = { d91, d92, u: !!state.world.ukraine, y: state.year };

  // E. 1991 시나리오 시작 → 시작부터 존재
  window.showModal = function(){};
  state.scenarioYear = 1991; state.nationId = 'germany'; startGame(); state.modalOpen = false;
  out.sc91 = { u: !!state.world.ukraine, avail: nationAvailableAt('ukraine', 1991) };

  window.showModal = origShow;
  return out;
}"""


def ukraine_tests(b, url):
    sec = "ukraine"
    ctx, pg, errs, _ = new_page(b)
    pg.goto(url, wait_until="load"); pg.wait_for_timeout(300)
    h = pg.evaluate(UKR_JS)
    rec(sec, "소련 해체 역사 분기(1991-12) → 우크라이나 즉시 등장(민주주의) · 세계사 이벤트",
        h["hist"]["u"] and h["hist"]["alt"] is False and h["hist"]["flag"] is True and h["hist"]["ideo"] == "democratic"
        and "소련 해체" in h["hist"]["title"] and "세계사" in h["hist"]["cat"], h["hist"])
    a = h["alt"]
    rec(sec, "대체역사 소련 존속(1991) → 우크라이나 미등장 · 친깃발 false · 2014/2022 세계 이벤트 교체",
        a["b0"]["alt"] is True and "소련 존속" in a["b0"]["title"] and (not a["b0"]["u"]) and a["b0"]["flag"] is False and (not a["b1"]["u"])
        and a["rep2014"] is True and a["rep2022"] is True, a)
    rec(sec, "조기 해체(1990-12) → 1990년 우크라이나 등장",
        h["early"]["u"] and h["early"]["y"] == 1990 and "우크라이나" in h["early"]["name"], h["early"])
    l = h["late"]
    rec(sec, "지연 해체(1993-06) → 1991·1992 미등장 · 1993년 등장",
        (not l["d91"]) and (not l["d92"]) and l["u"] and l["y"] == 1993, l)
    rec(sec, "1991 시나리오 시작 → 우크라이나 시작부터 존재·선택 가능", h["sc91"]["u"] and h["sc91"]["avail"], h["sc91"])
    rec(sec, "우크라이나 연동 화면 오류 0", not errs, errs[:2])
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
                         (binding_tests, (b, url)), (compat_tests, (b, url)), (en_tests, (b, url_en)), (ukraine_tests, (b, url))]:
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
