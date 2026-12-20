#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Baseline load + start screen inspection for original.html / index.html"""
import sys, os, json, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "original.html"
PORT = 8791

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=ROOT)
    srv = socketserver.TCPServer(("127.0.0.1", PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

def main():
    srv = serve()
    url = f"http://127.0.0.1:{PORT}/{TARGET}"
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        for name, vp in (("desktop", {"width": 1440, "height": 900}), ("mobile", {"width": 390, "height": 844})):
            ctx = b.new_context(viewport=vp, device_scale_factor=1)
            pg = ctx.new_page()
            errs, cons, reqfail = [], [], []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: cons.append(m.type + ": " + m.text) if m.type in ("error", "warning") else None)
            pg.on("requestfailed", lambda r: reqfail.append(r.url + " :: " + str(r.failure)))
            pg.goto(url, wait_until="load")
            pg.wait_for_timeout(500)
            info = pg.evaluate("""() => {
                const q = s => document.querySelector(s);
                const rect = el => el ? (r => ({x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}))(el.getBoundingClientRect()) : null;
                return {
                    title: document.title,
                    h1: (q('#start-screen h1')||{}).textContent,
                    og: (q('meta[property="og:title"]')||{}).content,
                    desc: (q('meta[name="description"]')||{}).content,
                    bodyScrollW: document.documentElement.scrollWidth,
                    innerW: window.innerWidth,
                    scenarioBtns: [...document.querySelectorAll('#scenario-grid button')].map(b=>b.innerText.replace(/\\n/g,' / ')),
                    nationCount: document.querySelectorAll('#nation-grid button').length,
                    nationSample: [...document.querySelectorAll('#nation-grid button')].slice(0,3).map(b=>b.innerText.replace(/\\n/g,' / ')),
                    state: typeof state !== 'undefined' ? {nationId: state.nationId, scenarioYear: state.scenarioYear} : null,
                    hasSave: !!localStorage.getItem('iron_chronicle_save'),
                    startRect: rect(q('#start-screen')),
                };
            }""")
            print(f"--- {name} ---")
            print(json.dumps(info, ensure_ascii=False, indent=1))
            print("pageerrors:", errs)
            print("console:", cons[:20])
            print("reqfail:", reqfail[:5])
            pg.screenshot(path=f"{ROOT}/evidence/baseline_{name}_start.png")
            ctx.close()
        b.close()
    srv.shutdown()

main()
