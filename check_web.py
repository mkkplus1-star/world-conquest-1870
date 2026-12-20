#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""웹판(index.html) 기능 점검: GA4·PWA·광고 자리·응원 바·공유 카드·접힘 칩·지도 (로컬)."""
import os, json, threading, http.server, socketserver, functools, sys
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "index.html"
OUT = os.path.join(ROOT, "evidence", "web_check")
os.makedirs(OUT, exist_ok=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    h = functools.partial(Quiet, directory=ROOT)

    class R(socketserver.TCPServer):
        allow_reuse_address = True

    srv = R(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        for vpname, vp in (("desktop", (1440, 900)), ("mobile", (390, 844))):
            ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]}, accept_downloads=True)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            pg.goto(url, wait_until="load")
            pg.wait_for_timeout(600)
            boot = pg.evaluate("""() => {
                const q = s => document.querySelector(s);
                const rect = el => el ? (r => ({w: Math.round(r.width), h: Math.round(r.height)}))(el.getBoundingClientRect()) : null;
                return {
                    title: document.title,
                    canonical: (q('link[rel=canonical]')||{}).href,
                    ogImage: (q('meta[property="og:image"]')||{}).content,
                    robots: (q('meta[name=robots]')||{}).content,
                    jsonld: !!q('script[type="application/ld+json"]'),
                    jsonldType: (() => { try { return JSON.parse(q('script[type="application/ld+json"]').textContent)['@type']; } catch(e) { return null; } })(),
                    gtag: typeof gtag,
                    gaScript: !!q('script[src*="googletagmanager.com/gtag/js?id=G-NTSP6HP2P4"]'),
                    manifest: (q('link[rel=manifest]')||{}).href,
                    appleIcon: (q('link[rel=apple-touch-icon]')||{}).href,
                    favicon: (q('link[rel="icon"][sizes="32x32"]')||{}).href,
                    adTop: q('#ad-top') ? {h: Math.round(q('#ad-top').getBoundingClientRect().height), txt: q('#ad-top').innerText.trim()} : null,
                    adBottom: q('#ad-bottom') ? {h: Math.round(q('#ad-bottom').getBoundingClientRect().height), txt: q('#ad-bottom').innerText.trim()} : null,
                    fold: q('details.cross-promo-fold') ? {open: q('details.cross-promo-fold').open, h: Math.round(q('details.cross-promo-fold').getBoundingClientRect().height), links: q('details.cross-promo-fold').querySelectorAll('a').length, summary: q('details.cross-promo-fold summary').innerText} : null,
                    mapCtl: q('#map-controls') ? q('#map-controls').querySelectorAll('button').length : 0,
                    overflow: document.documentElement.scrollWidth - window.innerWidth
                };
            }""")
            results[vpname] = {"boot": boot, "errors": list(errs)}
            # start game
            pg.evaluate("""()=>{ [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.trim().startsWith('1870')).click(); }""")
            pg.wait_for_timeout(80)
            pg.evaluate("""()=>{ [...document.querySelectorAll('#nation-grid button')].find(x=>x.innerText.includes('독일')||x.innerText.includes('🇩🇪')).click(); }""")
            pg.wait_for_timeout(80)
            pg.evaluate("() => startGame()")
            pg.wait_for_timeout(700)
            for _ in range(8):
                st = pg.evaluate("""() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})""")
                if st["ev"]:
                    pg.evaluate("() => { const b=document.querySelector('#event-choices button'); if(b) b.click(); }")
                    pg.wait_for_timeout(120)
                    pg.evaluate("() => { const b=document.querySelector('#event-choices button'); if(b && b.dataset.armed) b.click(); }")
                    pg.wait_for_timeout(160)
                elif st["res"]:
                    pg.evaluate("() => document.getElementById('result-ok').click()")
                    pg.wait_for_timeout(120)
                else:
                    break
            pg.evaluate("() => setSpeed(0)")
            pg.wait_for_timeout(150)
            # support ad (승인 전 → 즉시 완료)
            support = pg.evaluate("""() => ({visible: !!(document.getElementById('support-bar') && document.getElementById('support-bar').offsetParent !== null), btn: document.getElementById('btn-support-ad').innerText})""")
            pg.evaluate("() => claimSupportAd()")
            pg.wait_for_timeout(300)
            support2 = pg.evaluate("""() => ({btn: document.getElementById('btn-support-ad').innerText, disabled: document.getElementById('btn-support-ad').disabled, meta: localStorage.getItem('iron_chronicle_support'), log: document.getElementById('log-box').innerText.slice(0, 160)})""")
            # map controls click
            pg.evaluate("() => mapFocus('europe')")
            pg.wait_for_timeout(120)
            vb = pg.evaluate("() => document.getElementById('world-map').getAttribute('viewBox')")
            pg.evaluate("() => mapResetView()")
            # ending modal share
            pg.evaluate("""() => { state.year = 2030; state.month = 12; triggerEnding(); }""")
            pg.wait_for_timeout(300)
            ending = pg.evaluate("""() => { const m = document.getElementById('ending-modal'); return {shown: !m.classList.contains('hidden'), title: document.getElementById('ending-title').innerText, shareBtn: !!document.getElementById('btn-share-ending'), cardBtn: !!document.getElementById('btn-share-card'), text: (typeof endingShareText === 'function') ? endingShareText() : null}; }""")
            # card download
            card_ok = False
            try:
                with pg.expect_download(timeout=8000) as dl:
                    pg.evaluate("() => shareEndingCard()")
                d = dl.value
                path = os.path.join(OUT, f"{vpname}_ending_card.png")
                d.save_as(path)
                card_ok = os.path.exists(path) and os.path.getsize(path) > 10000
                from PIL import Image
                im = Image.open(path)
                card_size = list(im.size)
            except Exception as e:
                card_ok = False
                card_size = str(e)
            results[vpname].update({"support": support, "support_after": support2, "viewBox_europe": vb, "ending": ending, "card_ok": card_ok, "card_size": card_size, "errors2": list(errs)})
            if vpname == "mobile":
                # fold chip height measured after opening
                pg.evaluate("() => document.getElementById('ending-modal').classList.add('hidden')")
                open_h = pg.evaluate("""() => { const d=document.querySelector('details.cross-promo-fold'); d.open=true; const h=Math.round(d.getBoundingClientRect().height); d.open=false; return h; }""")
                results[vpname]["fold_open_h"] = open_h
            pg.screenshot(path=os.path.join(OUT, f"{vpname}_ending.png"))
            ctx.close()
        b.close()
    # manifest + icons reachability
    srv.shutdown(); srv.server_close()
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
