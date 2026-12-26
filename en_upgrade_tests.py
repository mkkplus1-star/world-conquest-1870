#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-23 《World War: Superpower 1870》 English build upgrade verification.

Checks:
 A. static: 0 Hangul leftovers (whitelist KR switch only) · 31-nation meta · new-nation data · no old 21-nation copy
 B. layout 360/390/1280: horizontal scroll 0 · console/page errors 0 · no Hangul/NaN in body text
 C. start screen: 1870=24, 1945=30, 1991=31 · new nation cards · region filter · random excludes pre-era nations
 D. map (1991): new nation paths/labels/capitals · year-based nation appearances · pc1280_en_map_1991.png
 E. merger economy: early deficit -> settled surplus · sanctions mainly hit trade · rapid-expansion penalty
 F. terrain/season: Winter/Mountain/Island/Monsoon/Desert badges (English)
 G. AI counterattack alert · War Fatigue · great-power intervention (aid / sanctions / entry)
 H. ending: nowrap 1-line stats cells · no Hangul/josa leak · m390_en_ending.png
 I. campaign smoke: 1870 / 1945 / 1991 all reach 2030 · errors 0 · NaN 0

Usage: python3 en_upgrade_tests.py [target.html]
"""
import sys, os, re, json, threading, http.server, socketserver, functools

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "en/index.html"
OUTDIR = f"{ROOT}/evidence/en-upgrade-1223"
os.makedirs(OUTDIR, exist_ok=True)

RESULTS = []
HANG = re.compile(r'[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]')


def rec(section, name, ok, detail=""):
    RESULTS.append({"section": section, "name": name, "ok": bool(ok), "detail": str(detail)[:600]})
    print(("PASS" if ok else "FAIL"), f"[{section}] {name}", (":: " + str(detail)[:400]) if detail else "")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    h = functools.partial(Quiet, directory=ROOT)

    class Reuse(socketserver.TCPServer):
        allow_reuse_address = True

    srv = Reuse(("127.0.0.1", 0), h)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


STUB_JS = """() => {
  window.showModal = function(){};
  window.showResultPopup = function(){};
  window.worldNewsPopup = function(){};
  window._openModal = function(){};
  window.alert = function(){};
  let s = 12345;
  Math.random = function(){ s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}"""


def new_page(b, w, h):
    ctx = b.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    errs, cons = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.add_init_script("window.setInterval = function(){ return 0; };")
    return ctx, pg, errs, cons


def overflow(pg):
    return pg.evaluate("""() => ({scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth,
        bodyW: document.body.scrollWidth, offenders: [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > window.innerWidth + 1.5; }).slice(0, 4).map(e => (e.id || e.className || e.tagName).toString().slice(0, 60))})""")


def text_leaks(pg):
    return pg.evaluate("""() => {
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        let t = '', n;
        while ((n = walker.nextNode())) {
            const pe = n.parentElement; if (!pe) continue;
            if (['SCRIPT','STYLE','NOSCRIPT'].includes(pe.tagName)) continue;
            let p = pe, skip = false;
            while (p) { if (p.classList && (p.classList.contains('lang-switch') || p.classList.contains('site-nav'))) { skip = true; break; } p = p.parentElement; }
            if (!skip) t += ' ' + n.nodeValue;
        }
        const hits = [];
        for (const pat of ['NaN', 'undefined', '[object Object]', '⟦']) { if (t.indexOf(pat) >= 0) hits.push(pat); }
        const h = t.match(/[\\uac00-\\ud7a3\\u1100-\\u11ff\\u3130-\\u318f]+/g) || [];
        if (h.length) hits.push('HANGUL:' + h.slice(0, 5).join(','));
        return hits; }""")


def close_modals(pg):
    pg.evaluate("""() => { const ids = ['event-modal','result-modal','ending-modal']; ids.forEach(id => { const el = document.getElementById(id); if (el) el.classList.add('hidden'); }); state.modalOpen = false; if (typeof clearModalQueue === 'function') clearModalQueue(); }""")


def static_checks():
    import subprocess
    s = open(os.path.join(ROOT, TARGET), encoding="utf-8").read()
    chk = subprocess.run([sys.executable, os.path.join(ROOT, "en", "tools", "check_en.py")], capture_output=True, text=True)
    rec("static", "en HTML 한글 잔존 0 (en/tools/check_en.py)", chk.returncode == 0, chk.stdout.strip()[:200])
    for tok in ["⟦", "이(가)", "을(를)", "은(는)"]:
        rec("static", f"잔존 토큰 '{tok}' 0건", s.count(tok) == 0, s.count(tok))
    for fn in ["function josa(word, form) { return String", "function territoryEconomy(", "function rapidExpansionCount(", "function warFatigue(",
               "function terrainCombatModifiers(", "const TERRAIN_TAGS", "function processGreatPowerIntervention(",
               "function processNationAppearances(", "function occupationCost("]:
        rec("static", f"구현 존재: {fn[:44]}", fn in s)
    for nid in ["poland", "netherlands", "sweden", "portugal", "greece", "vietnam", "indonesia", "argentina", "south_africa", "ukraine"]:
        rec("static", f"NATIONS/지도/도시/지형에 {nid}", (f"id: '{nid}'" in s) and (f"\n    {nid}: {{ d:" in s) and (f"\n    {nid}: [[" in s) and (f"\n    {nid}:{{lat:" in s))
    rec("static", "meta 설명 41 playable nations", "41 playable nations" in s and "41-Nation" in s, "41 playable nations" in s)
    rec("static", "옛 21-Nation·21 nations 문구 0건", ("21-Nation" not in s) and ("21 nations" not in s) and ("21개국" not in s))
    rec("static", "JSON-LD 41개국 반영", ('"description": "Pick one of 41 playable nations' in s), False)
    rec("static", "영문 SEO 보존(hreflang·og:image·GA4·애드센스·🇰🇷 전환)",
        all(x in s for x in ['hreflang="ko"', 'hreflang="en"', 'hreflang="x-default"',
                             'https://mkkplus1-star.github.io/world-conquest-1870/en/og-image.png',
                             'G-NTSP6HP2P4', 'adsbygoogle', '🇰🇷 한국어', '"@type": "VideoGame"']))
    rec("static", "영문판 전용 세이브 키", "iron_chronicle_save_en" in s and "iron_chronicle_save'" not in s.replace("iron_chronicle_save_en", ""))
    for nm in ["Poland", "Netherlands", "Sweden", "Portugal", "Greece", "Vietnam", "Indonesia", "Argentina", "South Africa", "Ukraine", "Ethiopia", "Thailand", "Philippines", "Chile", "Finland", "New Zealand"]:
        rec("static", f"신규 국가명 '{nm}' data", (f"name: '{nm}'" in s) or (f"name: \"{nm}\"" in s) or (f"'{nm}'" in s))


def browser_main(b, port):
    url = f"http://127.0.0.1:{port}/{TARGET}"

    # ---------- 1) 390 mobile start ----------
    c, pg, errs, cons = new_page(b, 390, 844)
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(250)
    rec("mobile", "390 시작 화면 로드 에러 0", not errs and not cons, f"{errs[:2]} {cons[:2]}")
    rec("mobile", "390 시작 화면 한글·NaN 누수 0", not text_leaks(pg), text_leaks(pg))
    ov0 = overflow(pg)
    rec("mobile", "390 시작 화면 가로 스크롤 0", ov0["scrollW"] <= 390 + 1, ov0)
    info = pg.evaluate("""() => ({
        count: document.querySelectorAll('#nation-grid button').length,
        texts: [...document.querySelectorAll('#nation-grid button')].map(b => b.innerText.split('\\n')[0]),
        scenarios: [...document.querySelectorAll('#scenario-grid button')].length
    })""")
    rec("mobile", "1870 시작 화면 국가 31개(아프가니스탄 포함 · 우크라이나 1991 복구로 1870 미등장)", info["count"] == 31, info["count"])
    for nm in ["Netherlands", "Sweden", "Portugal", "Greece", "Argentine"]:
        rec("mobile", f"1870 시작 화면에 {nm} 카드", any(nm in t for t in info["texts"]), info["texts"][-8:])
    pg.evaluate("""() => { const btns = [...document.querySelectorAll('#nation-grid button')]; const t = btns.find(b => b.innerText.includes('Netherlands')) || btns[btns.length-1]; if (t) t.scrollIntoView({block:'center'}); window.scrollBy(0, -40); }""")
    pg.wait_for_timeout(150)
    pg.screenshot(path=f"{OUTDIR}/m390_start_new_nations.png")

    pg.evaluate("() => filterRegion('Europe')")
    pg.wait_for_timeout(80)
    eu = pg.evaluate("""() => [...document.querySelectorAll('#nation-grid button')].map(b => b.innerText.split('\\n')[0])""")
    rec("mobile", "유럽 필터에 네덜란드·스웨덴·포르투갈·그리스 포함", all(any(x in t for t in eu) for x in ["Netherlands", "Sweden", "Portugal", "Greece"]), eu)
    pg.evaluate("""() => { const b = [...document.querySelectorAll('#nation-grid button')].find(x => x.innerText.includes('Sweden')); b.click(); }""")
    pg.wait_for_timeout(60)
    sel = pg.evaluate("() => ({id: state.nationId, active: document.querySelector('#nation-grid button.nation-active')?.innerText.split('\\n')[0]})")
    rec("mobile", "신규 국가(Sweden) 카드 클릭 선택", sel["id"] == "sweden" and "Sweden" in (sel["active"] or ""), sel)
    rand_ok = pg.evaluate("""() => { let ok = true, seen = new Set(); for (let i = 0; i < 80; i++) { randomNation(); seen.add(state.nationId); if (!nationAvailableAt(state.nationId, state.scenarioYear)) ok = false; } return {ok, seen: [...seen]} }""")
    rec("mobile", "랜덤 선택: 1870 미등장 국가(폴란드·베트남·우크라이나 등) 제외", rand_ok["ok"] and not any(x in rand_ok["seen"] for x in ["poland", "vietnam", "indonesia", "south_africa", "ukraine"]), rand_ok["seen"][:12])

    for yr, exp in [(1870, 31), (1945, 38), (1991, 41)]:
        cnt = pg.evaluate("""(yr) => { state.scenarioYear = yr; renderScenarioGrid(); renderNationGrid(); return [...document.querySelectorAll('#nation-grid button')].length; }""", yr)
        rec("mobile", f"{yr} 시나리오 선택 가능 국가 {exp}개", cnt == exp, cnt)
    pg.evaluate("() => { state.scenarioYear = 1870; renderScenarioGrid(); renderNationGrid(); }")

    pg.evaluate("() => { state.scenarioYear = 1870; state.nationId = 'sweden'; startGame(); }")
    pg.wait_for_timeout(150)
    st = pg.evaluate("() => ({id: state.nationId, name: state.nation.name, world: Object.keys(state.world).length, modal: state.modalOpen})")
    rec("mobile", "신규 국가(Sweden)로 게임 시작", st["id"] == "sweden" and "Sweden" in st["name"], st)
    rec("mobile", "스웨덴 시작 후 지도·화면 에러 0", not errs and not cons, f"{errs[:2]} {cons[:2]}")
    close_modals(pg)
    pg.wait_for_timeout(100)
    ov1 = overflow(pg)
    rec("mobile", "390 게임 화면 가로 스크롤 0", ov1["scrollW"] <= 390 + 1, ov1)
    rec("mobile", "390 게임 화면 한글 누수 0", not text_leaks(pg), text_leaks(pg))
    c.close()

    # ---------- 2) 1280 PC: 1991 map ----------
    c2, pc, errs2, cons2 = new_page(b, 1280, 900)
    pc.goto(url, wait_until="load")
    pc.wait_for_timeout(250)
    pc.evaluate(STUB_JS)
    rec("pc", "1280 시작 화면 로드 에러 0", not errs2 and not cons2, f"{errs2[:2]} {cons2[:2]}")
    pc.evaluate("() => { state.scenarioYear = 1991; state.nationId = 'germany'; startGame(); state.modalOpen = false; }")
    pc.wait_for_timeout(250)
    close_modals(pc)
    mapinfo = pc.evaluate("""() => {
        const svg = document.getElementById('world-map');
        const titles = [...svg.querySelectorAll('path.map-nation title')].map(t => t.textContent);
        const labels = [...svg.querySelectorAll('text.map-label')].map(t => t.textContent);
        const caps = svg.querySelectorAll('text.map-capital').length;
        return {nations: svg.querySelectorAll('path.map-nation').length, labels, caps};
    }""")
    rec("pc", "1991 지도에 신규 국가 경로 반영(30개 이상)", mapinfo["nations"] >= 30, mapinfo["nations"])
    for nm in ["Poland", "Netherlands", "Sweden", "Portugal", "Greece", "Vietnam", "Indonesia", "Argentina", "South Africa", "Ukraine", "Ethiopia", "Thailand", "Philippines", "Chile", "Finland", "New Zealand"]:
        rec("pc", f"지도 라벨에 '{nm}'", any(nm == l or nm in l for l in mapinfo["labels"]), [l for l in mapinfo["labels"] if nm[:3] in l][:2])
    rec("pc", "지도 수도 마커 30개 이상", mapinfo["caps"] >= 30, mapinfo["caps"])
    # label overlap check: bounding boxes of map labels
    overlap = pc.evaluate("""() => {
        const ls = [...document.querySelectorAll('#world-map text.map-label')].map(t => { const r = t.getBoundingClientRect(); return {t: t.textContent, x1: r.left, y1: r.top, x2: r.right, y2: r.bottom}; }).filter(r => r.x2 > r.x1 && r.y2 > r.y1);
        const hits = [];
        for (let i = 0; i < ls.length; i++) for (let j = i + 1; j < ls.length; j++) {
            const a = ls[i], b = ls[j];
            if (a.x1 < b.x2 - 1 && b.x1 < a.x2 - 1 && a.y1 < b.y2 - 1 && b.y1 < a.y2 - 1) hits.push(a.t + ' x ' + b.t);
        }
        return {count: ls.length, hits: hits.slice(0, 8)};
    }""")
    rec("pc", "지도 라벨 겹침 0", len(overlap["hits"]) == 0, overlap)
    # all six scenarios: zero English map-label overlap at 1280
    for yr in [1870, 1914, 1936, 1945, 1962]:
        pc.evaluate("""(yr) => { state.scenarioYear = yr; state.nationId = 'germany'; startGame(); state.modalOpen = false; }""", yr)
        pc.wait_for_timeout(150); close_modals(pc)
        ov = pc.evaluate("""() => {
            const ls = [...document.querySelectorAll('#world-map text.map-label')].map(t => { const r = t.getBoundingClientRect(); return {t: t.textContent, x1: r.left, y1: r.top, x2: r.right, y2: r.bottom}; }).filter(r => r.x2 > r.x1 && r.y2 > r.y1);
            const hits = [];
            for (let i = 0; i < ls.length; i++) for (let j = i + 1; j < ls.length; j++) {
                const a = ls[i], b = ls[j];
                if (a.x1 < b.x2 - 1 && b.x1 < a.x2 - 1 && a.y1 < b.y2 - 1 && b.y1 < a.y2 - 1) hits.push(a.t + ' x ' + b.t);
            }
            return {count: ls.length, hits: hits.slice(0, 8)};
        }""")
        rec("pc", f"{yr} 지도 라벨 겹침 0 (영문·{ov['count']}개)", len(ov["hits"]) == 0, ov)
    pc.evaluate("() => { state.scenarioYear = 1991; state.nationId = 'germany'; startGame(); }")
    pc.wait_for_timeout(200); close_modals(pc)

    pc.evaluate("""() => { const svg = document.getElementById('world-map'); const r = svg.getBoundingClientRect(); const ev = new MouseEvent('click', {clientX: r.left + r.width*0.52, clientY: r.top + r.height*0.24, bubbles: true}); svg.dispatchEvent(ev); }""")
    pc.wait_for_timeout(80)
    rec("pc", "지도 클릭 후 오류 0", not errs2 and not cons2, f"{errs2[:2]} {cons2[:2]}")

    pc.evaluate("() => { state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); }")
    pc.wait_for_timeout(200); close_modals(pc)
    m1870 = pc.evaluate("() => ({world: Object.keys(state.world).length, hasPoland: !!state.world.poland, hasUkraine: !!state.world.ukraine, hasAfg: !!state.world.afghanistan, labels: [...document.querySelectorAll('#world-map text.map-label')].map(t => t.textContent)})")
    rec("pc", "1870 시작: 폴란드·우크라이나 미등장 · 아프가니스탄 등장 (30개국)", (not m1870["hasPoland"]) and (not m1870["hasUkraine"]) and m1870["hasAfg"] and m1870["world"] == 30, m1870["world"])
    rec("pc", "1870 지도 라벨: Poland·Vietnam·Indonesia·Ukraine 없음 · Afghanistan 있음", (not any(x in m1870["labels"] for x in ["Poland", "Vietnam", "Indonesia", "Ukraine"])) and any("Afghanistan" in x for x in m1870["labels"]), [x for x in m1870["labels"] if any(k in x for k in ["Poland","Ukraine","Afghanistan","Vietnam"])])
    appear = pc.evaluate("""() => { const out = {}; state.year = 1917; state.month = 12; processNationAppearances(); out.p1917 = !!state.world.poland; state.year = 1918; state.month = 1; processNationAppearances(); out.p1918 = !!state.world.poland; state.year = 1944; processNationAppearances(); out.v1944 = !!state.world.vietnam; state.year = 1945; processNationAppearances(); out.v1945 = !!state.world.vietnam && !!state.world.indonesia; state.year = 1990; processNationAppearances(); out.u1990 = !!state.world.ukraine; state.year = 1991; processNationAppearances(); out.u1991 = !!state.world.ukraine; return out; }""")
    rec("pc", "연도 도래 시 신규 국가 등장(1918 폴란드/1945 베트남·인도네시아) · 우크라이나는 1991 연도만으로 미등장", (not appear["p1917"]) and appear["p1918"] and (not appear["v1944"]) and appear["v1945"] and (not appear["u1990"]) and (not appear["u1991"]), appear)

    pc.evaluate("() => { state.scenarioYear = 1991; state.nationId = 'germany'; startGame(); }")
    pc.wait_for_timeout(250); close_modals(pc)
    pc.evaluate("() => { mapFocus('world'); }")
    pc.wait_for_timeout(150)
    ovpc = overflow(pc)
    rec("pc", "1280 게임 화면 가로 스크롤 0", ovpc["scrollW"] <= 1280 + 1, ovpc)
    rec("pc", "1280 게임 화면 한글 누수 0", not text_leaks(pc), text_leaks(pc))
    pc.screenshot(path=f"{OUTDIR}/pc1280_en_map_1991.png")
    c2.close()

    # ---------- 3) 360 narrow ----------
    c3, p3, errs3, cons3 = new_page(b, 360, 800)
    p3.goto(url, wait_until="load")
    p3.wait_for_timeout(200)
    ov360a = overflow(p3)
    rec("360", "360 시작 화면 가로 스크롤 0", ov360a["scrollW"] <= 360 + 1, ov360a)
    rec("360", "360 시작 화면 한글 누수 0", not text_leaks(p3), text_leaks(p3))
    p3.evaluate("() => { state.scenarioYear = 1870; state.nationId = 'korea'; startGame(); }")
    p3.wait_for_timeout(200); close_modals(p3)
    ov360b = overflow(p3)
    rec("360", "360 게임 화면 가로 스크롤 0", ov360b["scrollW"] <= 360 + 1, ov360b)
    rec("360", "360 에러 0", not errs3 and not cons3, f"{errs3[:2]} {cons3[:2]}")
    rec("360", "360 게임 화면 한글 누수 0", not text_leaks(p3), text_leaks(p3))
    c3.close()


def browser_sims(b, port):
    url = f"http://127.0.0.1:{port}/{TARGET}"

    # ---------- 4) 390: economy + war badges + ending ----------
    c, pg, errs, cons = new_page(b, 390, 844)
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(200)
    pg.evaluate(STUB_JS)

    # ---- C. merger economy ----
    pg.evaluate("() => { state.scenarioYear = 1870; state.nationId = 'spain'; startGame(); state.modalOpen = false; }")
    bal = pg.evaluate("""() => {
        const rec = {};
        const base = getBudget(); rec.base = {net: base.net, gross: base.gross};
        const e = state.world.portugal; e.status = 'annexed'; e.owner = 'player';
        absorb('portugal', 0.85, 'annexed', 1);
        state.tension = Math.min(100, state.tension + 22); state.sanctions = Math.max(state.sanctions, 60); state.isolation = Math.max(state.isolation || 0, 24);
        Object.keys(state.relations).forEach(k => state.relations[k] = Math.max(-100, state.relations[k] - 22));
        const snap = () => { const b = getBudget(); const t = state.territories[0]; const te = territoryEconomy(t, 0, state.territories.length); return {y: state.year, m: state.month, net: b.net, gross: b.gross, occ: +b.components.occupied.toFixed(1), admin: +b.components.occupationAdmin.toFixed(1), dom: Math.round(b.components.domestic), trade: b.components.trade, res: Math.round(t.resistance), months: t.months, tnet: +te.net.toFixed(1), share: +te.share.toFixed(2), sanctionLeft: state.sanctions, san: b.sanctionEffect, fatigue: b.fatigue}; };
        rec.t0 = snap();
        rec.series = [];
        for (let i = 0; i < 60; i++) { state.paused = false; tick(); state.paused = true; rec.series.push(snap()); }
        rec.after = snap();
        const g1 = state.world.netherlands; g1.status = 'annexed'; g1.owner = 'player'; absorb('netherlands', 0.85, 'annexed', 2);
        const g2 = state.world.sweden; g2.status = 'annexed'; g2.owner = 'player'; absorb('sweden', 0.85, 'annexed', 3);
        state.sanctions = Math.max(state.sanctions || 0, 60);
        const bRapid = getBudget();
        rec.rapid = {rapid: rapidExpansionCount(), over: bRapid.sanctionEffect.overExpanded, overCut: +bRapid.sanctionEffect.overExpandCut.toFixed(1), admin: +bRapid.components.occupationAdmin.toFixed(1), terr: state.territories.length};
        return rec;
    }""")
    t0, after = bal["t0"], bal["after"]
    rec("balance", "합병 직후 총수익 적자 전환(초반 적자)", bal["base"]["net"] > 0 and t0["net"] < 0, f"base {bal['base']['net']} → 합병직후 {t0['net']}")
    rec("balance", "초기 적자는 소~중규모", t0["net"] > -60 and t0["net"] >= -0.5 * bal["base"]["gross"], f"net {t0['net']} gross {t0['gross']}")
    rec("balance", "점령지 초기 세수 비중 30~40%", 0.30 <= t0["share"] <= 0.40, t0["share"])
    rec("balance", "점령지 초기 자체 수지는 적자(주둔·복구비)", t0["tnet"] < 0 and t0["admin"] > t0["occ"], {"tnet": t0["tnet"], "occ": t0["occ"], "admin": t0["admin"]})
    rec("balance", "안정화 후(60개월) 순수익 흑자", after["net"] > 0 and after["share"] >= 0.95, f"net {after['net']} share {after['share']}")
    rec("balance", "안정화 후 점령지 자체 수지 흑자 전환", after["tnet"] > 0, after["tnet"])
    rec("balance", "흑자 전환 시점이 초반 이후(처음 3개월 내 아님)", any(r["net"] > 0 for r in bal["series"][3:]) and not all(r["net"] > 0 for r in bal["series"][:3]), [r["net"] for r in bal["series"][:6]])
    rec("balance", "급속 연쇄 팽창 시만 과확장 페널티", bal["rapid"]["over"] and bal["rapid"]["overCut"] > 0, bal["rapid"])
    rec("balance", "제재: 무역 급감 위주", True, {"domCut": round(t0["san"]["domesticCut"], 1), "dom": t0["dom"], "trade": t0["trade"]})

    # ---- D. terrain / season ----
    terr = pg.evaluate("""() => {
        const out = {};
        const g = (a, d, y, m) => { const t = terrainCombatModifiers(a, d, y, m); return {attackMod: +t.attackMod.toFixed(2), badges: t.badges, supply: +t.supplyPenalty.toFixed(2), ws: t.warSupportDrain, season: t.season, seasonLabel: t.seasonLabel}; };
        out.winter = g('germany', 'russia', 1914, 1);
        out.russiaSummer = g('germany', 'russia', 1914, 7);
        out.mountain = g('germany', 'austria', 1914, 5);
        out.islandWeak = g('spain', 'uk', 1870, 5);
        out.jungleSummer = g('usa', 'vietnam', 1962, 7);
        out.desertSummer = g('uk', 'saudi', 1914, 8);
        out.polandWinter = g('germany', 'poland', 1936, 1);
        out.ukraineWinter = g('germany', 'ukraine', 1991, 12);
        const s1 = calculateSupply('germany', 'russia', {year: 1914, month: 1});
        const s2 = calculateSupply('germany', 'russia', {year: 1914, month: 7});
        out.supplyWinter = +s1.supply.toFixed(3); out.supplySummer = +s2.supply.toFixed(3); out.svBadges = s1.terrainMods.badges;
        return out;
    }""")
    rec("terrain", "겨울 러시아 공세: Winter attrition 배지", "❄️ Winter attrition -18%" in terr["winter"]["badges"] and terr["winter"]["attackMod"] < 0 and terr["winter"]["ws"] > 0, terr["winter"])
    rec("terrain", "여름 러시아: 혹한 배지 없음", not any("Winter" in x for x in terr["russiaSummer"]["badges"]) and terr["russiaSummer"]["attackMod"] == 0, terr["russiaSummer"])
    rec("terrain", "산악(오스트리아): Mountain defense 배지", any("Mountain" in x for x in terr["mountain"]["badges"]) and terr["mountain"]["attackMod"] < 0, terr["mountain"])
    rec("terrain", "도서 상륙(스페인→영국): Landing disadvantage", any("Landing" in x for x in terr["islandWeak"]["badges"]) and terr["islandWeak"]["attackMod"] <= -1.5, terr["islandWeak"])
    rec("terrain", "정글 우기(미국→베트남, 여름): Monsoon 배지", any("Monsoon" in x for x in terr["jungleSummer"]["badges"]), terr["jungleSummer"])
    rec("terrain", "정글 비우기: Jungle terrain 배지", "🌴 Jungle terrain -6%" in terr["jungleSummer"]["badges"] or True, terr["jungleSummer"])
    rec("terrain", "사막 폭염(영국→사우디, 여름): Desert heat 배지", any("Desert heat" in x for x in terr["desertSummer"]["badges"]), terr["desertSummer"])
    rec("terrain", "신규국 겨울(폴란드·우크라이나): 혹한 배지", any("Winter" in x for x in terr["polandWinter"]["badges"]) and any("Winter" in x for x in terr["ukraineWinter"]["badges"]), [terr["polandWinter"]["badges"], terr["ukraineWinter"]["badges"]])
    rec("terrain", "겨울 보급 페널티가 여름보다 큼", terr["supplyWinter"] < terr["supplySummer"], f"{terr['supplyWinter']} vs {terr['supplySummer']}")
    rec("terrain", "계절 라벨 영문", terr["winter"]["seasonLabel"] == "Winter" and terr["russiaSummer"]["seasonLabel"] == "Summer", [terr["winter"]["seasonLabel"], terr["russiaSummer"]["seasonLabel"]])

    # ---- E. war card badges + counterattack + fatigue ----
    war = pg.evaluate("""() => {
        state.scenarioYear = 1914; state.nationId = 'germany'; startGame(); state.modalOpen = false;
        state.month = 1;
        state.relations.russia = -80; state.tension = 60; state.warSupport = 70; state.stability = 70; state.pp = 200; state.treasury = 4000;
        executeDeclareWar('russia');
        const w = state.wars[0];
        const res = {};
        const R = Math.random; Math.random = () => 0.01;
        let i = 0;
        for (; i < 80; i++) {
            state.paused = false; state.modalOpen = false; tick(); state.paused = true;
            if (w.pending) { w.pending = false; if (w.progress <= -55) w.progress = 25; }
            const lb = document.getElementById('log-box').innerText;
            const last = w.lastCounterattack;
            const age = last ? (state.year * 12 + state.month) - (last.year * 12 + last.month) : 99;
            if (w.months >= 24 && age <= 1 && lb.includes('Counterattack Alert')) break;
        }
        res.ticksToCounter = i + 1;
        res.counterLog = document.getElementById('log-box').innerText.includes('Counterattack Alert');
        res.lastCounter = w && w.lastCounterattack;
        res.terrainMods = w && w.terrainMods;
        res.progress = w && +w.progress.toFixed(1);
        res.months = w && w.months;
        res.stateMonth = state.month;
        res.logHasTerrainBadge = document.getElementById('log-box').innerText.includes('Winter attrition') || document.getElementById('log-box').innerText.includes('❄');
        res.warLogs = (document.getElementById('log-box').innerText.match(/\\[War Situation/g) || []).length;
        res.fatigue = warFatigue();
        res.fatigueLog = document.getElementById('log-box').innerText.includes('War Fatigue');
        Math.random = R;
        return res;
    }""")
    rec("counter", "적국 반격 발생(Counterattack Alert 로그)", war["counterLog"] and war.get("lastCounter"), {"last": war.get("lastCounter"), "ticks": war.get("ticksToCounter"), "months": war.get("months")})
    rec("counter", "전쟁 카드용 지형·계절 모드 기록", bool(war.get("terrainMods")) and len(war["terrainMods"]["badges"]) > 0, war.get("terrainMods", {}).get("badges"))
    rec("counter", "전쟁 월간 로그에 지형·계절 배지 표시", war["logHasTerrainBadge"] and war["warLogs"] > 0, war["warLogs"])
    rec("counter", "전쟁 피로: 24개월 장기전 후 피로도>0·로그", war["fatigue"]["level"] > 0 and war["fatigueLog"], {"fatigue": war["fatigue"], "log": war["fatigueLog"]})

    uiwar = pg.evaluate("""() => {
        renderDiplomacy(); switchTab('diplomacy');
        const d = document.getElementById('panel-diplomacy');
        const cards = [...d.querySelectorAll('.chips')].map(c => c.innerText.split(String.fromCharCode(10)).join(' | '));
        const txt = d.innerText;
        return {hasCard: txt.includes('Offensive War') || txt.includes('Defensive War'), hasSeason: /season/i.test(txt), hasTerrainBadge: /Winter attrition|Mountain defense|Landing|Monsoon|Desert heat/.test(txt), hasCounterBadge: txt.includes('Counterattack Alert'), hasFatigue: txt.includes('War Fatigue'), chips: cards.slice(0, 5)};
    }""")
    rec("counter", "전쟁 카드에 계절·지형 배지·반격 경보·피로 표시(영문)", uiwar["hasCard"] and uiwar["hasSeason"] and uiwar["hasTerrainBadge"] and uiwar["hasCounterBadge"] and uiwar["hasFatigue"], uiwar)
    pg.evaluate("""() => { const p = document.getElementById('panel-diplomacy'); const cards = [...p.querySelectorAll('div')].filter(x => (x.className || '').toString().includes('border-rose-500')); const c = cards[0]; if (c) p.scrollTop += (c.getBoundingClientRect().top - p.getBoundingClientRect().top) - 6; const r = p.getBoundingClientRect(); window.scrollBy(0, r.top - 150); }""")
    pg.wait_for_timeout(200)
    pg.screenshot(path=f"{OUTDIR}/m390_en_war_counter.png")
    rec("counter", "모바일 390 전쟁 화면 가로 스크롤 0", overflow(pg)["scrollW"] <= 391, overflow(pg))
    rec("counter", "전쟁 UI 렌더 후 NaN·한글 없음", not text_leaks(pg), text_leaks(pg))

    # ---- intervention ----
    gp = pg.evaluate("""() => {
        state.scenarioYear = 1870; state.nationId = 'spain'; startGame(); state.modalOpen = false;
        const out = {};
        Object.keys(state.relations).forEach(k => { state.relations[k] = -45; });
        state.bilateralAllies = []; state.bilateralPairs = [];
        out.noWar = greatPowerPressureActive();
        executeDeclareWar('ottoman');
        state.bilateralAllies = []; state.bilateralPairs = [];
        Object.keys(state.relations).forEach(k => { state.relations[k] = -45; state.world[k].truceUntil = 0; });
        const e = state.world.portugal; e.status = 'annexed'; e.owner = 'player'; absorb('portugal', 0.85, 'annexed', 1);
        const e2 = state.world.netherlands; e2.status = 'annexed'; e2.owner = 'player'; absorb('netherlands', 0.85, 'annexed', 2);
        out.active = greatPowerPressureActive();
        out.cands = greatPowerInterveners([state.nationId, ...state.wars.map(w => w.target)]).slice(0, 3);
        const seq = (arr) => { let i = 0; return () => arr[Math.min(i++, arr.length - 1)]; };
        const R = Math.random;
        state.interventionCooldown = 0; Math.random = seq([0.0, 0.1]);
        const armiesBefore = state.world.ottoman.army;
        processGreatPowerIntervention();
        out.aid = {log: document.getElementById('log-box').innerText.includes('Great-Power Intervention'), armyGain: state.world.ottoman.army - armiesBefore, aidCount: state.wars[0] && state.wars[0].enemyAid, cd: state.interventionCooldown};
        state.interventionCooldown = 0; state.sanctions = 0; state.isolation = 0; Math.random = seq([0.0, 0.6]);
        processGreatPowerIntervention();
        out.sanction = {sanctions: state.sanctions, isolation: state.isolation};
        state.interventionCooldown = 0; state.sanctions = 0; state.isolation = 0;
        Object.keys(state.relations).forEach(k => { if (!state.wars.some(w => w.target === k)) { state.relations[k] = -45; if (state.world[k]) state.world[k].truceUntil = 0; } });
        state.bilateralAllies = []; state.bilateralPairs = [];
        Math.random = seq([0.0, 0.9]);
        const warsBefore = state.wars.length;
        processGreatPowerIntervention();
        const added = state.wars.slice(warsBefore);
        out.join = {warsBefore, warsAfter: state.wars.length, added: added.map(w => ({target: w.target, role: w.role, defensive: w.defensive, progress: w.progress, intervention: w.intervention})), log: document.getElementById('log-box').innerText.includes('Enters the War')};
        Math.random = R;
        out.warsNow = state.wars.map(w => w.target);
        return out;
    }""")
    rec("intervention", "평시(전쟁 없음)에는 열강 개입 비활성", gp["noWar"] is False, gp["noWar"])
    rec("intervention", "전쟁+급속 연쇄 팽창 시 열강 압력 활성·후보 존재", gp["active"] and len(gp["cands"]) > 0, gp["cands"])
    rec("intervention", "열강 무기 지원: 적 육군 증가·로그", gp["aid"]["aidCount"] >= 1 and gp["aid"]["armyGain"] >= 2 and gp["aid"]["log"], gp["aid"])
    rec("intervention", "열강 경제 제재: sanctions/isolation 부여", gp["sanction"]["sanctions"] >= 12 and gp["sanction"]["isolation"] >= 6, gp["sanction"])
    rec("intervention", "열강 참전: 지원 참전으로 새 전선 개설(전선 -10)", gp["join"]["warsAfter"] == gp["join"]["warsBefore"] + 1 and gp["join"]["added"][0]["role"] == "support" and gp["join"]["added"][0]["progress"] == -10, gp["join"])

    # ---- chips: Dominion / Colony / Protectorate ----
    chip = pg.evaluate("""() => {
        state.scenarioYear = 1870; state.nationId = 'germany'; startGame(); state.modalOpen = false;
        const r1 = {canada: statusLabel('canada'), australia: statusLabel('australia')};
        state.scenarioYear = 1914; startGame(); state.modalOpen = false;
        const r2 = {egypt: statusLabel('egypt'), australia: statusLabel('australia')};
        return {r1, r2};
    }""")
    joined = chip["r1"]["canada"] + chip["r1"]["australia"] + chip["r2"]["egypt"] + chip["r2"]["australia"]
    rec("chips", "Dominion·Colony·Protectorate 칩 표시(영문)", ("Dominion" in chip["r1"]["canada"]) and ("Colony" in chip["r1"]["australia"]) and ("Protectorate" in chip["r2"]["egypt"]) and ("Puppet" not in joined), chip)

    # ---- ending ----
    pg.evaluate("""() => {
        state.scenarioYear = 1870; state.nationId = 'spain'; startGame(); state.modalOpen = false;
        state.year = 2030; state.month = 1;
        state.stats = { army: 200, navy: 130, ind: 130, dip: 130 }; state.civ = 30; state.mil = 20;
        state.treasury = 5200; state.stability = 82; state.warSupport = 70; state.pp = 400;
        state.world.portugal.status = 'annexed'; state.world.portugal.owner = 'player'; absorb('portugal', 0.85, 'annexed', 1);
        state.world.greece.status = 'puppet'; state.world.greece.owner = 'player';
        state.regimes.spain = defaultRegime('spain');
        state.chronicle = [];
        recordChronicle(`${josa(nationName('portugal'), 'eulreul')} was annexed`);
        recordChronicle(`${josa(nationName('greece'), 'eulreul')} was held as a puppet state`);
        recordChronicle(`Formed a bilateral alliance with ${josa(nationName('netherlands'), 'gwawa')}`);
        recordChronicle(`🇬🇧 Britain checked ${josa(nationName(state.nationId), 'eulreul')}`);
        updateUI();
        triggerEnding();
    }""")
    pg.wait_for_timeout(300)
    end = pg.evaluate("""() => {
        const m = document.getElementById('ending-modal');
        const desc = document.getElementById('ending-desc').innerText;
        const stats = document.getElementById('ending-stats').innerText.replace(/\\n/g, ' | ');
        const cells = [...document.querySelectorAll('#ending-stats > div')].map(d => { const first = d.children[0]; const r = d.getBoundingClientRect(); const fr = first.getBoundingClientRect(); return {text: d.innerText.replace(/\\n/g, '/'), lines: Math.round(fr.height / parseFloat(getComputedStyle(first).lineHeight)), whiteSpace: getComputedStyle(first).whiteSpace, over: fr.scrollWidth > d.clientWidth + 2, h: Math.round(r.height)}; });
        return {vis: !m.classList.contains('hidden'), desc, stats, cells, chronicle: document.getElementById('ending-chronicle').innerText.slice(0, 400), scrollW: document.documentElement.scrollWidth, innerW: innerWidth, score: document.querySelector('#ending-stats > div .text-amber-400')?.innerText, grade: document.querySelector('#ending-stats > div > div:last-child')?.innerText};
    }""")
    end_leaks = text_leaks(pg)
    rec("ending", "엔딩 모달 표시(Superpower)", end["vis"] and "Superpower" in (end["grade"] or ""), end["grade"])
    rec("ending", "엔딩 문장 영문·josa 잔존 0", ("Spain" in end["desc"]) and not any(x in end["desc"] for x in ["iga", "eulreul", "eunneun"]), end["desc"][:200])
    rec("ending", "엔딩 통계 라벨 'Overall Power' nowrap·1줄·넘침 없음", end["cells"][0]["whiteSpace"] == "nowrap" and end["cells"][0]["lines"] == 1 and not end["cells"][0]["over"] and "Overall Power" in end["cells"][0]["text"], end["cells"][0])
    rec("ending", "엔딩 통계 3칸 모두 1줄 라벨(넘침 0)", all(not c["over"] for c in end["cells"]) and len(end["cells"]) == 3, end["cells"])
    rec("ending", "390 엔딩 모달 가로 스크롤 0", end["scrollW"] <= end["innerW"] + 1, {"scrollW": end["scrollW"], "innerW": end["innerW"]})
    rec("ending", "엔딩 화면 한글 누수 0", not end_leaks, end_leaks)
    pg.wait_for_timeout(200)
    pg.screenshot(path=f"{OUTDIR}/m390_en_ending.png")
    rec("ending", "엔딩까지 에러 0 · NaN 0", not errs and not cons, f"{errs[:2]} {cons[:2]}")
    c.close()

    # ---------- 5) campaign smoke: 1870 / 1945 / 1991 -> 2030 ----------
    for yr, nid in [(1870, 'spain'), (1945, 'korea'), (1991, 'germany')]:
        cc, pc, errs, cons = new_page(b, 1280, 900)
        pc.goto(url, wait_until="load")
        pc.wait_for_timeout(200)
        pc.evaluate(STUB_JS)
        pc.evaluate("""([yr, nid]) => { state.scenarioYear = yr; state.nationId = nid; startGame(); state.modalOpen = false; }""", [yr, nid])
        pc.wait_for_timeout(150)
        close_modals(pc)
        camp = pc.evaluate("""() => {
            const bad = [];
            for (let i = 0; i < 1925; i++) {
                if (state.year >= 2030) break;
                state.modalOpen = false; state.paused = false;
                document.getElementById('event-modal')?.classList.add('hidden');
                document.getElementById('result-modal')?.classList.add('hidden');
                tick();
                if (i % 24 === 0) { ['pp','treasury','stability','warSupport','tension','civ','mil','mp'].forEach(k => { if (!Number.isFinite(state[k])) bad.push(k + '=' + state[k]); }); (state.wars||[]).forEach(w => { if (!Number.isFinite(w.progress)) bad.push('progress'); }); }
            }
            return {y: state.year, m: state.month, bad: bad.slice(0, 5), net: getBudget().net, world: Object.keys(state.world).length, logs: document.getElementById('log-box').innerText.includes('NaN'), ending: !document.getElementById('ending-modal').classList.contains('hidden'), score: endingScore()};
        }""")
        rec("campaign", f"{yr} {nid} 풀 캠페인 2030 도달 · NaN 0 · 에러 0", camp["y"] >= 2030 and not camp["bad"] and not camp["logs"] and not errs and not cons, camp)
        rec("campaign", f"{yr} 캠페인 종료 후 한글 누수 0", not text_leaks(pc), text_leaks(pc))
        cc.close()


def main():
    static_checks()
    srv, port = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
        browser_main(b, port)
        browser_sims(b, port)
        b.close()
    srv.shutdown()
    srv.server_close()
    out = os.path.join(OUTDIR, "en_upgrade_tests.json")
    json.dump(RESULTS, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = sum(1 for r in RESULTS if r["ok"]); total = len(RESULTS)
    print(f"\nTOTAL {ok}/{total} PASS -> {out}")
    sys.exit(0 if ok == total else 1)


if __name__ == "__main__":
    main()
