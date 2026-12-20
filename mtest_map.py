#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지도 업그레이드 시각 확인용 스크린샷 (로컬 index.html)."""
import sys, threading, http.server, socketserver, functools, os, json
from playwright.sync_api import sync_playwright
CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "index.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "map"
OUT = os.path.join(ROOT, "evidence", LABEL)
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


def setup(pg, url, sc=1870):
    pg.goto(url, wait_until="load")
    pg.wait_for_timeout(250)
    pg.evaluate("""([y])=>{ [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.trim().startsWith(String(y))).click(); }""", [sc])
    pg.wait_for_timeout(80)
    pg.evaluate("""()=>{ const b=[...document.querySelectorAll('#nation-grid button')].find(x=>x.innerText.includes('독일')||x.innerText.includes('🇩🇪')); b && b.click(); }""")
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
    pg.wait_for_timeout(100)


def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        for vpname, vp, dpr in (("desktop", (1440, 900), 1), ("mobile", (390, 844), 2)):
            ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=dpr)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
            setup(pg, url)
            print(vpname, "errors:", errs)
            card = pg.locator("#map-box").locator("xpath=..")
            card.scroll_into_view_if_needed()
            pg.wait_for_timeout(150)
            # full page map card (with controls) in world view
            card.screenshot(path=os.path.join(OUT, f"{vpname}_map_world.png"))
            for key in ("europe", "eastasia", "americas", "mena"):
                pg.evaluate("(k) => mapFocus(k)", key)
                pg.wait_for_timeout(120)
                pg.locator("#map-box").screenshot(path=os.path.join(OUT, f"{vpname}_map_{key}.png"))
            pg.evaluate("() => mapResetView()")
            pg.wait_for_timeout(80)
            info = pg.evaluate("""() => {
                const svg = document.getElementById('world-map');
                const r = svg.getBoundingClientRect();
                return { vb: svg.getAttribute('viewBox'), w: Math.round(r.width), h: Math.round(r.height),
                         sw: document.documentElement.scrollWidth, iw: window.innerWidth,
                         labels: document.querySelectorAll('.map-label').length,
                         nations: document.querySelectorAll('.map-nation').length,
                         land: document.querySelectorAll('.map-land').length };
            }""")
            print(vpname, json.dumps(info, ensure_ascii=False))
            ctx.close()
        b.close()
    srv.shutdown()
    srv.server_close()
    print("done", OUT)


if __name__ == "__main__":
    main()
