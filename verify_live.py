#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""라이브 검증 — https://mkkplus1-star.github.io/world-conquest-1870/ (+ /onestore/) 와 허브.

데스크톱 1440×900 · 모바일 390×844에서 열어 콘솔 에러 0·레이아웃·PWA/아이콘/GA4/광고 슬롯/접힘 칩/
정밀 지도(전세계·유럽·동아시아 포커스 + 드래그)·전선 화살표·점령 빗금·국가 클릭·결과 카드 저장을 확인한다.
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
OUT = os.path.join(ROOT, "evidence", "live")
os.makedirs(OUT, exist_ok=True)
WEB = "https://mkkplus1-star.github.io/world-conquest-1870/"
ONESTORE = WEB + "onestore/"
HUB = "https://mkkplus1-star.github.io/games/"
ROOT_HUB = "https://mkkplus1-star.github.io/"

RESULTS = {}


def check_url(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            return {"status": r.status, "bytes": len(body)}
    except Exception as e:
        return {"error": str(e)}


def close_modals(pg, prefer=None):
    for _ in range(40):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), end: !document.getElementById('ending-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText})")
        if st["end"]:
            return "ending"
        if st["ev"]:
            for _ in range(20):
                en = pg.evaluate("() => [...document.querySelectorAll('#event-choices button')].some(b => !b.disabled)")
                if en:
                    break
                pg.wait_for_timeout(80)
            idx = 0
            if prefer:
                btns = pg.evaluate("() => [...document.querySelectorAll('#event-choices button')].map(b => ({d: b.disabled, t: b.innerText}))")
                for i, x in enumerate(btns):
                    if not x["d"] and any(k in x["t"] for k in prefer):
                        idx = i
                        break
            pg.locator("#event-choices button").nth(idx).click()
            pg.wait_for_timeout(70)
            if pg.evaluate("(i) => { const b = document.querySelectorAll('#event-choices button')[i]; return !!(b && b.dataset && b.dataset.armed); }", idx):
                pg.wait_for_timeout(90)
                pg.locator("#event-choices button").nth(idx).click()
            pg.wait_for_timeout(60)
            continue
        if st["res"]:
            for _ in range(20):
                if pg.locator("#result-ok").is_enabled():
                    break
                pg.wait_for_timeout(80)
            pg.locator("#result-ok").click()
            pg.wait_for_timeout(60)
            continue
        return None
    return "loop"


def start_game(pg):
    pg.evaluate("""() => { [...document.querySelectorAll('#scenario-grid button')].find(x => x.innerText.trim().startsWith('1870')).click(); }""")
    pg.wait_for_timeout(80)
    pg.evaluate("""() => { const b=[...document.querySelectorAll('#nation-grid button')].find(x => x.innerText.includes('독일') || x.innerText.includes('🇩🇪')); if (b) b.click(); }""")
    pg.wait_for_timeout(80)
    sel = pg.evaluate("() => ({nationId: state.nationId, scenarioYear: state.scenarioYear})")
    pg.locator('button[onclick="startGame()"]').click()
    pg.wait_for_timeout(800)
    close_modals(pg)
    pg.evaluate("() => setSpeed(0)")
    pg.wait_for_timeout(150)
    return sel


def web_check(b, vpname, vp):
    ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=2 if vpname == "mobile" else 1, accept_downloads=True)
    pg = ctx.new_page()
    errs, cons, reqs = [], [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: reqs.append(r.url))
    pg.goto(WEB, wait_until="load", timeout=60000)
    pg.wait_for_timeout(1800)
    boot = pg.evaluate("""() => {
        const q = s => document.querySelector(s);
        return {
            title: document.title, canonical: (q('link[rel=canonical]')||{}).href,
            ogImage: (q('meta[property="og:image"]')||{}).content, robots: (q('meta[name=robots]')||{}).content,
            jsonld: (() => { try { return JSON.parse(q('script[type="application/ld+json"]').textContent)['@type']; } catch(e) { return null; } })(),
            gtag: typeof gtag, gtagConfig: (window.dataLayer || []).some(a => a && a[0] === 'config' && a[1] === 'G-NTSP6HP2P4'),
            manifest: (q('link[rel=manifest]')||{}).href,
            adTop: q('#ad-top').innerText.trim(), adTopH: Math.round(q('#ad-top').getBoundingClientRect().height),
            adBottomH: Math.round(q('#ad-bottom').getBoundingClientRect().height),
            fold: {h: Math.round(q('details.cross-promo-fold').getBoundingClientRect().height), links: q('details.cross-promo-fold').querySelectorAll('a').length, summary: q('details.cross-promo-fold summary').innerText},
            mapCtl: q('#map-controls') ? q('#map-controls').querySelectorAll('button').length : 0,
            overflow: document.documentElement.scrollWidth - window.innerWidth
        };
    }""")
    pg.screenshot(path=os.path.join(OUT, f"web_{vpname}_start.png"))

    # ---- 국가 클릭(시작 화면) → 시작 ----
    clicked = pg.evaluate("""() => { const b=[...document.querySelectorAll('#nation-grid button')].find(x => x.innerText.includes('프랑스') || x.innerText.includes('🇫🇷')); if (b) { b.click(); return true; } return false; }""")
    pg.wait_for_timeout(120)
    after_click = pg.evaluate("() => state.nationId")
    sel = start_game(pg)
    game_start_event = pg.evaluate("""() => (window.dataLayer || []).some(a => a && a[0] === 'event' && a[1] === 'game_start')""")

    # ---- 지도: 전세계 스크린샷 → 유럽/동아시아 포커스 클릭 → 드래그 → 초기화 ----
    pg.evaluate("() => { const el = document.getElementById('map-box'); el.scrollIntoView({ block: 'center' }); }")
    pg.wait_for_timeout(200)
    pg.locator("#world-map").screenshot(path=os.path.join(OUT, f"web_{vpname}_map_world.png"))
    pg.get_by_role("button", name="유럽").click()
    pg.wait_for_timeout(250)
    vb_eu = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    pg.locator("#map-box").locator("xpath=..").screenshot(path=os.path.join(OUT, f"web_{vpname}_map_europe.png"))
    pg.get_by_role("button", name="동아시아").click()
    pg.wait_for_timeout(250)
    vb_ea = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    pg.locator("#map-box").locator("xpath=..").screenshot(path=os.path.join(OUT, f"web_{vpname}_map_eastasia.png"))
    # 드래그 팬
    pg.get_by_role("button", name="유럽").click()
    pg.wait_for_timeout(200)
    box = pg.locator("#world-map").bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    vb_before = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    pg.mouse.move(cx, cy)
    pg.mouse.down()
    pg.mouse.move(cx + 90, cy + 30, steps=6)
    pg.mouse.up()
    pg.wait_for_timeout(150)
    vb_after = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
    pg.get_by_role("button", name="초기화").click()
    pg.wait_for_timeout(150)
    vb_reset = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")

    # ---- 응원 광고(승인 전 → 즉시 완료) ----
    pg.evaluate("() => claimSupportAd()")
    pg.wait_for_timeout(350)
    support = pg.evaluate("() => ({btn: document.getElementById('btn-support-ad').innerText, disabled: document.getElementById('btn-support-ad').disabled})")

    # ---- 전선 화살표·점령 빗금 (상태 주입으로 확인) ----
    pg.evaluate("() => { state.treasury = 5000; state.pp = 400; state.warSupport = 70; state.stability = 70; state.tension = 60; state.relations.ottoman = -45; }")
    pg.evaluate("() => declareWar('ottoman')")
    pg.wait_for_timeout(400)
    for _ in range(4):
        close_modals(pg)
        pg.wait_for_timeout(120)
    pg.evaluate("() => { const w=(state.wars||[]).find(x=>x.target==='ottoman'); if (w) { w.capturedCities=['이스탄불']; w.months=2; } state.territories=(state.territories||[]).concat([{id:'saudi',mode:'occupied',share:1,resistance:40,absorbed:1}]); renderMap(); }")
    pg.wait_for_timeout(250)
    war = pg.evaluate("""() => ({wars: (state.wars||[]).map(w=>w.target), arrows: document.querySelectorAll('.war-arrow').length, supply: document.querySelectorAll('.supply-line').length, captured: document.querySelectorAll('.captured-marker').length, stripes: [...document.querySelectorAll('#world-map path')].filter(p => p.getAttribute('fill') === 'url(#occupiedStripes)').length})""")
    pg.evaluate("() => { const el = document.getElementById('map-box'); el.scrollIntoView({ block: 'center' }); }")
    pg.wait_for_timeout(150)
    pg.locator("#map-box").locator("xpath=..").screenshot(path=os.path.join(OUT, f"web_{vpname}_map_war.png"))
    pg.evaluate("() => mapFocus('europe')")
    pg.wait_for_timeout(200)
    pg.locator("#map-box").locator("xpath=..").screenshot(path=os.path.join(OUT, f"web_{vpname}_map_war_europe.png"))

    # ---- 엔딩 → 결과 공유 카드 저장(다운로드) ----
    pg.evaluate("() => { state.year = 2030; state.month = 12; triggerEnding(); }")
    pg.wait_for_timeout(300)
    ending = pg.evaluate("() => ({shown: !document.getElementById('ending-modal').classList.contains('hidden'), title: document.getElementById('ending-title').innerText, share: !!document.getElementById('btn-share-ending'), card: !!document.getElementById('btn-share-card'), text: endingShareText()})")
    card_size = None
    try:
        with pg.expect_download(timeout=9000) as dl:
            pg.evaluate("() => shareEndingCard()")
        d = dl.value
        path = os.path.join(OUT, f"web_{vpname}_ending_card.png")
        d.save_as(path)
        from PIL import Image
        card_size = list(Image.open(path).size)
    except Exception as e:
        card_size = "ERR:" + str(e)[:120]
    ending_event = pg.evaluate("""() => (window.dataLayer || []).some(a => a && a[0] === 'event' && a[1] === 'ending_reached')""")
    ending_overflow = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    pg.screenshot(path=os.path.join(OUT, f"web_{vpname}_ending.png"))

    ga_reqs = [u for u in reqs if "googletagmanager" in u or "google-analytics" in u]
    res = {
        "boot": boot, "clicked_nation": clicked, "after_click": after_click, "start": sel, "game_start_event": game_start_event,
        "vb_europe": vb_eu, "vb_eastasia": vb_ea, "pan": [vb_before, vb_after], "vb_reset": vb_reset,
        "support": support, "war": war, "ending": ending, "card_size": card_size, "ending_event": ending_event,
        "ending_overflow": ending_overflow, "ga_requests": len(ga_reqs), "console_errors": cons, "pageerrors": errs,
    }
    ctx.close()
    return res


def onestore_live(b, vpname, vp):
    ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=2 if vpname == "mobile" else 1)
    pg = ctx.new_page()
    errs, cons, adreq = [], [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: adreq.append(r.url) if any(k in r.url for k in ("googlesyndication", "doubleclick", "adsbygoogle", "pagead2")) else None)
    pg.goto(ONESTORE, wait_until="load", timeout=60000)
    pg.wait_for_timeout(2500)
    boot = pg.evaluate("""() => { const q = s => document.querySelector(s); const vis = el => { if (!el) return null; const s = getComputedStyle(el); const r = el.getBoundingClientRect(); return !(s.display === 'none' || s.visibility === 'hidden') && r.width > 0 && r.height > 0; };
        return { title: document.title, robots: (q('meta[name=robots]')||{}).content, canonical: (q('link[rel=canonical]')||{}).href, build: !!window.__ONESTORE_BUILD__, bridge: !!window.__ONESTORE_ADS__, placements: window.__ONESTORE_ADS__ && window.__ONESTORE_ADS__.placements, adTop: vis(q('#ad-top')), adBottom: vis(q('#ad-bottom')), support: vis(q('#support-bar')), manifest: !!q('link[rel=manifest]'), overflow: document.documentElement.scrollWidth - window.innerWidth }; }""")
    sel = start_game(pg)
    pg.evaluate("() => { const el = document.getElementById('map-box'); el.scrollIntoView({ block: 'center' }); }")
    pg.wait_for_timeout(200)
    pg.get_by_role("button", name="동아시아").click()
    pg.wait_for_timeout(250)
    pg.screenshot(path=os.path.join(OUT, f"onestore_{vpname}_game.png"))
    res = {"boot": boot, "start": sel, "console_errors": cons, "pageerrors": errs, "ad_requests": len(adreq), "overflow": pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")}
    ctx.close()
    return res


def hub_check(b, vpname, vp):
    out = {}
    for name, url in (("games", HUB), ("root", ROOT_HUB)):
        ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
        pg.goto(url, wait_until="load", timeout=60000)
        pg.wait_for_timeout(1200)
        info = pg.evaluate("""(isGames) => { const q = s => document.querySelector(s);
            const links = [...document.querySelectorAll('a[href*="world-conquest-1870"], a[href="/world-conquest-1870/"]')].map(a => (a.getAttribute('href')||'')).filter(Boolean);
            return { title: document.title, links: links.length, h1: (q('h1')||{}).innerText || '', overflow: document.documentElement.scrollWidth - window.innerWidth,
                     hasCard: !!document.querySelector('a[href="/world-conquest-1870/"]'),
                     cardText: (document.querySelector('a[href="/world-conquest-1870/"]')||{}).innerText || '' }; }""", name == "games")
        if name == "games":
            pg.locator('a[href="/world-conquest-1870/"]').scroll_into_view_if_needed()
            pg.wait_for_timeout(150)
        pg.screenshot(path=os.path.join(OUT, f"hub_{name}_{vpname}.png"))
        out[name] = {"info": info, "errors": errs[:5]}
        ctx.close()
    return out


def main():
    urls = {
        "web": WEB, "onestore": ONESTORE, "manifest": WEB + "manifest.webmanifest", "sw": WEB + "sw.js",
        "og": WEB + "og-image.png", "icon1024": WEB + "icons/icon-1024.png", "icon512": WEB + "icons/icon-512.png",
        "icon192": WEB + "icons/icon-192.png", "favicon32": WEB + "icons/favicon-32.png",
        "privacy": WEB + "privacy.html", "games_hub": HUB, "root_hub": ROOT_HUB,
        "sitemap": "https://mkkplus1-star.github.io/sitemap.xml",
    }
    RESULTS["urls"] = {k: check_url(u) for k, u in urls.items()}
    try:
        RESULTS["sitemap_has_world"] = b"world-conquest-1870" in urllib.request.urlopen("https://mkkplus1-star.github.io/sitemap.xml", timeout=20).read()
        RESULTS["manifest_json"] = json.loads(urllib.request.urlopen(WEB + "manifest.webmanifest", timeout=20).read().decode("utf-8"))
    except Exception as e:
        RESULTS["fetch_error"] = str(e)

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        RESULTS["web"] = {}
        RESULTS["onestore"] = {}
        for vpname, vp in (("desktop", (1440, 900)), ("mobile", (390, 844))):
            RESULTS["web"][vpname] = web_check(b, vpname, vp)
            RESULTS["onestore"][vpname] = onestore_live(b, vpname, vp)
            RESULTS.setdefault("hub", {})[vpname] = hub_check(b, vpname, vp)
        b.close()

    json.dump(RESULTS, open(os.path.join(ROOT, "evidence", "live_verify.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # concise summary
    for vp in ("desktop", "mobile"):
        w = RESULTS["web"][vp]
        print(f"== WEB {vp} ==")
        print(" boot:", json.dumps(w["boot"], ensure_ascii=False))
        print(" click:", w["clicked_nation"], w["after_click"], "start:", w["start"], "game_start_event:", w["game_start_event"])
        print(" vb:", w["vb_europe"], "|", w["vb_eastasia"], "| pan:", w["pan"], "| reset:", w["vb_reset"])
        print(" support:", w["support"], "war:", w["war"])
        print(" ending:", {k: (v if k != 'text' else v[:60]) for k, v in w["ending"].items()}, "card:", w["card_size"], "ending_event:", w["ending_event"], "overflow:", w["ending_overflow"])
        print(" ga_reqs:", w["ga_requests"], "console:", w["console_errors"], "pageerrors:", w["pageerrors"])
        o = RESULTS["onestore"][vp]
        print(f"== ONESTORE {vp} == boot:", json.dumps(o["boot"], ensure_ascii=False), "start:", o["start"], "console:", o["console_errors"], "pageerrors:", o["pageerrors"], "adreq:", o["ad_requests"], "overflow:", o["overflow"])
        for hname in ("games", "root"):
            h = RESULTS["hub"][vp][hname]
            print(f"== HUB {hname} {vp} ==", json.dumps(h["info"], ensure_ascii=False)[:300], "errs:", h["errors"])
    print("urls:", json.dumps(RESULTS["urls"], ensure_ascii=False))
    print("sitemap_has_world:", RESULTS.get("sitemap_has_world"))


if __name__ == "__main__":
    main()
