#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Functional & layout tests for world-conquest-1870."""
import sys, os, json, random, threading, http.server, socketserver, functools, time
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "original.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "original"
PORT = 0
RESULTS = []
def rec(section, name, ok, detail=''):
    RESULTS.append({'section': section, 'name': name, 'ok': ok, 'detail': str(detail)[:400]})
    print(('PASS' if ok else 'FAIL'), f'[{section}] {name}', (':: ' + str(detail)[:300]) if detail else '')

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class Reuse(socketserver.TCPServer):
        allow_reuse_address = True
    global PORT
    srv = Reuse(("127.0.0.1", 0), h); PORT = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

def new_page(b, vp=(1440, 900)):
    ctx = b.new_context(viewport={"width": vp[0], "height": vp[1]})
    pg = ctx.new_page()
    errs, cons = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: cons.append(m.type + ': ' + m.text) if m.type in ("error",) else None)
    pg.add_init_script("window.setInterval = function(){ return 0; };")
    return ctx, pg, errs, cons

def click_modal_choice(pg, idx=0, double=False):
    btns = pg.locator('#event-choices button')
    for _ in range(40):
        if btns.count() == 0: return False
        try:
            if btns.nth(idx).is_enabled(): break
        except Exception:
            pass
        pg.wait_for_timeout(150)
    if btns.count() == 0 or not btns.nth(idx).is_enabled(): return False
    btns.nth(idx).click()
    pg.wait_for_timeout(60)
    armed = pg.evaluate("(i)=>{const b=document.querySelectorAll('#event-choices button')[i]; return b?!!(b.dataset&&b.dataset.armed):null;}", idx)
    if armed or double:
        pg.wait_for_timeout(100)
        if btns.nth(idx).is_enabled(): btns.nth(idx).click()
    pg.wait_for_timeout(60)
    return True

def close_any_popup(pg):
    ev_tries = 0
    for _ in range(40):
        st = pg.evaluate("""() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'),
                                  res: !document.getElementById('result-modal').classList.contains('hidden'),
                                  end: !document.getElementById('ending-modal').classList.contains('hidden')})""")
        if st['end']: return 'ending'
        if st['ev']:
            ev_tries += 1
            if ev_tries > 6: return 'stuck:' + pg.evaluate("() => document.getElementById('event-title').innerText")
            if not click_modal_choice(pg, 0): pg.wait_for_timeout(200)
            continue
        if st['res']:
            ok = pg.locator('#result-ok')
            for _ in range(20):
                if ok.is_enabled(): break
                pg.wait_for_timeout(150)
            if ok.is_enabled(): ok.click()
            pg.wait_for_timeout(60)
            continue
        return None
    return 'loop'

def overflow_check(pg):
    return pg.evaluate("""() => {
        const de = document.documentElement;
        const out = {scrollW: de.scrollWidth, innerW: window.innerWidth, offenders: []};
        if (de.scrollWidth > window.innerWidth + 1) {
            const els = [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.right > window.innerWidth + 2 && r.width > 4 && getComputedStyle(e).display !== 'none'; });
            out.offenders = els.slice(0, 8).map(e => (e.tagName + '#' + e.id + '.' + String(e.className).slice(0,50)) + ' right=' + Math.round(e.getBoundingClientRect().right));
        }
        return out;
    }""")

def main():
    srv = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])
        # ---------- A. start screen ----------
        ctx, pg, errs, cons = new_page(b)
        pg.goto(f"http://127.0.0.1:{PORT}/{TARGET}", wait_until="load"); pg.wait_for_timeout(150)
        rec('start', 'no load errors', not errs and not cons, f'{errs[:2]} {cons[:2]}')
        rec('start', 'scenario buttons = 6', pg.locator('#scenario-grid button').count() == 6, pg.locator('#scenario-grid button').count())
        rec('start', '1870 nation count = 31', pg.locator('#nation-grid button').count() == 31, pg.locator('#nation-grid button').count())  # 2026-12-27 41개국 확장(1870 등장 31개국: 아프가니스탄 추가, 우크라이나 minYear 1991 복구)
        # region filter
        pg.locator('#reg-유럽').click(); pg.wait_for_timeout(50)
        exp_eu = pg.evaluate("() => NATIONS.filter(n => nationAvailableAt(n.id, state.scenarioYear) && n.region === '유럽').length")
        eu = pg.locator('#nation-grid button').count()
        rec('start', 'filter 유럽 shows only europe', eu == exp_eu and eu > 0 and pg.evaluate("() => [...document.querySelectorAll('#nation-grid button')].every(b=>b.innerText.includes('유럽'))"), f'{eu} vs {exp_eu}')
        pg.locator('#reg-아프리카').click(); pg.wait_for_timeout(50)
        af = pg.locator('#nation-grid button').count()
        exp_af = pg.evaluate("() => NATIONS.filter(n => nationAvailableAt(n.id, state.scenarioYear) && n.region === '아프리카').length")
        rec('start', 'filter 아프리카 shows 2 at 1870 (egypt, ethiopia)', af == 2 and af == exp_af, af)
        # random nation while 아프리카 filter active -> resets filter to all: check highlight
        pg.locator('button[onclick="randomNation()"]').click(); pg.wait_for_timeout(50)
        hl = pg.evaluate("""() => ['all','유럽','아메리카','아시아','아프리카','오세아니아'].map(k => [k, (document.getElementById('reg-'+k).className.includes('bg-amber-600'))])""")
        cnt = pg.locator('#nation-grid button').count()
        rec('start', 'randomNation resets region filter highlight & list', cnt == 31 and hl[0][1] and not any(x[1] for x in hl[1:]), f'count={cnt} highlight={hl}')
        pg.locator('button[onclick="randomBoth()"]').click(); pg.wait_for_timeout(50)
        rr = pg.locator('#random-result').inner_text()
        rec('start', 'randomBoth updates result text', '랜덤 결과' in rr, rr)
        # scenario 1945 -> 21 nations (north korea appears)
        pg.evaluate("() => { [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.startsWith('1945')).click(); }"); pg.wait_for_timeout(50)
        n45 = pg.locator('#nation-grid button').count()
        rec('start', '1945 scenario 38 nations', n45 == 38, n45)  # 2026-12-27 41개국 확장(1945 등장 38개국·우크라이나 1991)
        # load without save
        pg.locator('button[onclick="loadGame(true)"]').click(); pg.wait_for_timeout(120)
        em = pg.evaluate("() => ({vis: !document.getElementById('event-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText})")
        rec('start', 'loadGame(true) w/o save shows modal', em['vis'] and '저장 기록 없음' in em['t'], em)
        st_close = close_any_popup(pg)
        rec('start', 'loadGame no-save modal closes on 확인', st_close is None, st_close)
        if st_close:
            errs.clear(); cons.clear()
            pg.reload(wait_until='load'); pg.wait_for_timeout(150)
        # back to 1870 Germany and start
        pg.evaluate("() => { [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.startsWith('1870')).click(); }"); pg.wait_for_timeout(50)
        pg.evaluate("() => { const b=[...document.querySelectorAll('#nation-grid button')].find(x=>x.innerText.includes('독일')||x.innerText.includes('북독일')); b.click(); }"); pg.wait_for_timeout(50)
        pg.evaluate("() => startGame()"); pg.wait_for_timeout(100)
        st = pg.evaluate("() => ({pro: !document.getElementById('event-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText, cat: document.getElementById('event-category').innerText, y: state.year})")
        rec('start', 'prologue modal shown on start', st['pro'] and '프롤로그' in st['cat'], st)
        close_any_popup(pg)
        rec('start', 'game screen visible after prologue', pg.evaluate("() => !document.getElementById('game-screen').classList.contains('hidden')"))
        rec('start', 'no errors after start flow', not errs and not cons, f'{errs[:2]} {cons[:2]}')

        # ---------- B. layout checks (desktop + mobile) ----------
        for vpname, vp in (('desktop', (1440, 900)), ('mobile', (390, 844))):
            c2, p2, e2, co2 = new_page(b, vp)
            p2.goto(f"http://127.0.0.1:{PORT}/{TARGET}", wait_until="load"); p2.wait_for_timeout(120)
            ov0 = overflow_check(p2)
            rec('layout-' + vpname, 'start screen no horizontal overflow', ov0['scrollW'] <= ov0['innerW'] + 1, ov0)
            p2.evaluate("() => startGame()"); p2.wait_for_timeout(100); close_any_popup(p2)
            for tab in ('industry', 'focus', 'diplomacy', 'intel'):
                p2.evaluate("(t) => switchTab(t)", tab); p2.wait_for_timeout(60)
                ov = overflow_check(p2)
                rec('layout-' + vpname, f'tab {tab} no horizontal overflow', ov['scrollW'] <= ov['innerW'] + 1, ov)
            # check panel/diplomacy actions visible
            p2.screenshot(path=f"{ROOT}/evidence/{LABEL}_{vpname}_game_industry.png")
            p2.evaluate("() => switchTab('focus')"); p2.wait_for_timeout(80)
            p2.screenshot(path=f"{ROOT}/evidence/{LABEL}_{vpname}_game_focus.png")
            p2.evaluate("() => switchTab('diplomacy')"); p2.wait_for_timeout(80)
            p2.screenshot(path=f"{ROOT}/evidence/{LABEL}_{vpname}_game_diplomacy.png")
            p2.evaluate("() => switchTab('intel')"); p2.wait_for_timeout(80)
            p2.screenshot(path=f"{ROOT}/evidence/{LABEL}_{vpname}_game_intel.png")
            # result modal z-index / overlay check: trigger result popup and check element at header center point
            p2.evaluate("() => showResultPopup('전쟁 승리 테스트', ['첫째 줄', '둘째 줄'], '전투')")
            p2.wait_for_timeout(120)
            top_at_header = p2.evaluate("""() => { const h = document.querySelector('#game-screen > div.sticky'); const r = h.getBoundingClientRect(); const el = document.elementFromPoint(r.x + r.width/2, r.y + r.height/2); const rm = document.getElementById('result-modal'); return {headerTop: (h.contains(el) || el===h), overlay: (el && rm.contains(el)), el: el ? (el.tagName + '#' + el.id + '.' + String(el.className).slice(0,40)) : null, rmZ: getComputedStyle(rm).zIndex}; }""")
            rec('layout-' + vpname, 'result popup paints above sticky header', top_at_header['overlay'], top_at_header)
            p2.screenshot(path=f"{ROOT}/evidence/{LABEL}_{vpname}_result_popup.png")
            close_any_popup(p2)
            # mobile: header wrap/size and region filter buttons on start screen
            rec('layout-' + vpname, 'no errors during layout pass', not e2 and not co2, f'{e2[:2]} {co2[:2]}')
            c2.close()

        # ---------- C. gameplay actions ----------
        ctx, pg, errs, cons = new_page(b)
        pg.goto(f"http://127.0.0.1:{PORT}/{TARGET}", wait_until="load"); pg.wait_for_timeout(120)
        pg.evaluate("() => startGame()"); pg.wait_for_timeout(100); close_any_popup(pg)
        # give resources for testing
        pg.evaluate("() => { state.treasury = 5000; state.pp = 400; state.stability = 70; state.warSupport = 60; updateUI(); }")
        # Focus
        pg.evaluate("() => switchTab('focus')"); pg.wait_for_timeout(80)
        fb = pg.locator('#panel-focus button[onclick^="doFocus"]')
        rec('actions', 'focus buttons rendered', fb.count() > 0, fb.count())
        if fb.count():
            first_onclick = fb.first.get_attribute('onclick')
            fb.first.click(); pg.wait_for_timeout(120)
            close_any_popup(pg)
            pstat = pg.evaluate("() => ({pend: pendingList().length, pp: state.pp, tr: state.treasury})")
            rec('actions', 'doFocus starts pending project', pstat['pend'] >= 1, f'{first_onclick} {pstat}')
            # advance to completion
            pg.evaluate("""() => { for (let i=0;i<20 && pendingList().length;i++){ state.paused=false; state.modalOpen=false; tick(); state.paused=true; } }""")
            close_any_popup(pg)
            done = pg.evaluate("() => ({pend: pendingList().length, done: state.completedFocuses.size})")
            rec('actions', 'pending focus completes after months', done['done'] >= 1 or done['pend'] == 0, done)
        # Industry
        pg.evaluate("() => switchTab('industry')"); pg.wait_for_timeout(80)
        ib = pg.locator('#panel-industry button[onclick^="buyUpgrade"]')
        rec('actions', 'industry build buttons rendered', ib.count() >= 4, ib.count())
        ib.first.click(); pg.wait_for_timeout(120); close_any_popup(pg)
        istat = pg.evaluate("() => ({pend: pendingList().filter(x=>x.kind==='build').length, tr: state.treasury})")
        rec('actions', 'buyUpgrade queues build', istat['pend'] >= 1, istat)
        # Policy
        pg.evaluate("() => switchTab('intel')"); pg.wait_for_timeout(80)
        has_lock = pg.locator('#panel-intel button[onclick="togglePolicyLock()"]').count()
        rec('actions', 'intel policy lock button present', has_lock == 1, has_lock)
        pg.locator('#panel-intel button[onclick="togglePolicyLock()"]').click(); pg.wait_for_timeout(80)
        unlock = pg.evaluate("() => ({locked: state.policyLocked, draft: !!state.draftPolicy})")
        rec('actions', 'unlock policy creates draft', unlock['locked'] is False and unlock['draft'] is True, unlock)
        pg.evaluate("() => setPolicy('military', 40)"); pg.wait_for_timeout(80)
        dr = pg.evaluate("() => ({draft: state.draftPolicy, sum: Object.values(state.draftPolicy).reduce((a,b)=>a+b,0)})")
        rec('actions', 'setPolicy updates draft and keeps sum<=100', abs(dr['draft']['military'] - 40) <= 2 and dr['sum'] <= 100.5, dr)
        pg.evaluate("() => applyPolicy()"); pg.wait_for_timeout(150)
        ap = pg.evaluate("() => ({trans: state.policyTransition && {total: state.policyTransition.total, elapsed: state.policyTransition.elapsed}, locked: state.policyLocked})")
        close_any_popup(pg)
        rec('actions', 'applyPolicy starts transition & relocks', bool(ap['trans']) and ap['locked'] is True, ap)
        # optimizePolicy
        pg.evaluate("() => optimizePolicy('economy')"); pg.wait_for_timeout(150); close_any_popup(pg)
        opt = pg.evaluate("() => ({trans: !!state.policyTransition, pol: state.policy})")
        rec('actions', 'optimizePolicy applies draft', opt['trans'], opt)
        # Diplomacy actions
        pg.evaluate("() => switchTab('diplomacy')"); pg.wait_for_timeout(80)
        cnt_dip = pg.locator('#dip-nation-list .card-head').count() if pg.locator('#dip-nation-list .card-head').count() else pg.locator('#dip-nation-list > div').count()
        rec('actions', 'diplomacy nation cards rendered', cnt_dip > 10, cnt_dip)
        # search filter
        pg.evaluate("() => setDipSearch('프랑스')"); pg.wait_for_timeout(60)
        sc = pg.evaluate("() => (document.getElementById('dip-nation-list').innerText.match(/프랑스/g)||[]).length")
        pg.evaluate("() => setDipSearch('')"); pg.wait_for_timeout(60)
        rec('actions', 'dip search filters', sc >= 1, sc)
        # trade (same-bloc partner so alignment check passes)
        pg.evaluate("() => { state.relations.austria = 30; state.treasury = 5000; signTrade('austria'); }"); pg.wait_for_timeout(100); close_any_popup(pg)
        tr = pg.evaluate("() => (state.tradePartners||[]).includes('austria')")
        rec('actions', 'signTrade adds partner', tr, tr)
        # improve relation
        before = pg.evaluate("() => state.relations.italy")
        pg.evaluate("() => improveRelation('italy')"); pg.wait_for_timeout(100); close_any_popup(pg)
        after = pg.evaluate("() => state.relations.italy")
        rec('actions', 'improveRelation raises relation', after > before, f'{before} -> {after}')
        # espionage
        pg.evaluate("() => { state.treasury = 5000; runEspionage('ottoman'); }"); pg.wait_for_timeout(100); close_any_popup(pg)
        esp = pg.evaluate("() => ({cd: state.espionageCooldown, pts: state.researchPts})")
        rec('actions', 'runEspionage sets cooldown/research', esp['cd'] > 0, esp)
        # declare war flow: pick weak target with relation low
        war_setup = pg.evaluate("""() => { const t = 'ottoman'; state.relations[t] = -40; state.tension = 60; state.warSupport = 70; state.stability = 70; state.pp = 200; state.treasury = 5000; renderDiplomacy(); return {rel: state.relations[t], ok: true}; }""")
        pg.wait_for_timeout(80)
        pg.evaluate("() => declareWar('ottoman')"); pg.wait_for_timeout(150)
        dw = pg.evaluate("() => ({vis: !document.getElementById('event-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText, choices: [...document.querySelectorAll('#event-choices button')].map(b=>b.innerText.slice(0,40))})")
        rec('actions', 'declareWar opens confirm modal', dw['vis'], dw)
        if dw['vis']:
            # choose the confirm (last/first containing 선전포고)
            idx = 0
            for i, c in enumerate(dw['choices']):
                if '선전포고' in c or '개전' in c or '확정' in c: idx = i; break
            click_modal_choice(pg, idx); pg.wait_for_timeout(150)
            # maybe armed important -> click again
            for _ in range(6):
                st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden')})")
                if not st['ev']: break
                click_modal_choice(pg, 0); pg.wait_for_timeout(100)
            close_any_popup(pg)
        wstat = pg.evaluate("() => ({wars: state.wars.map(w=>({t:w.target, p:Math.round(w.progress)})), inWar: state.inWar})")
        rec('actions', 'war declared and in state.wars', len(wstat['wars']) >= 1, wstat)
        rec('actions', 'no errors during actions', not errs and not cons, f'{errs[:3]} {cons[:3]}')
        # tick some war months
        pg.evaluate("() => { for (let i=0;i<30;i++){ if (state.modalOpen || !document.getElementById('event-modal').classList.contains('hidden') || !document.getElementById('result-modal').classList.contains('hidden')) break; state.paused=false; tick(); state.paused=true; } }")
        close_any_popup(pg)
        ws = pg.evaluate("() => ({wars: state.wars.map(w=>({t:w.target, p:Math.round(w.progress)})), peaceCd: state.wars[0]&&state.wars[0].peaceCooldown})")
        rec('actions', 'war advances turns without error', not errs, f'{ws} {errs[:2]}')

        # Save / load test
        state_before = pg.evaluate("() => ({y: state.year, m: state.month, n: state.nationId, tr: Math.round(state.treasury), pp: Math.round(state.pp), stats: state.stats})")
        pg.evaluate("() => saveGame()"); pg.wait_for_timeout(80)
        has_save = pg.evaluate("() => !!localStorage.getItem('iron_chronicle_save')")
        rec('save', 'saveGame writes iron_chronicle_save', has_save)
        pg.reload(wait_until="load"); pg.wait_for_timeout(150)
        # after reload, start screen visible
        rec('save', 'reload returns to start screen', pg.evaluate("() => !document.getElementById('start-screen').classList.contains('hidden')"))
        pg.locator('button[onclick="loadGame(true)"]').click(); pg.wait_for_timeout(200)
        state_after = pg.evaluate("() => ({y: state.year, m: state.month, n: state.nationId, tr: Math.round(state.treasury), pp: Math.round(state.pp), stats: state.stats, saved: null})")
        # close any modal triggered by load
        close_any_popup(pg)
        state_after2 = pg.evaluate("() => ({y: state.year, m: state.month, n: state.nationId, tr: Math.round(state.treasury), pp: Math.round(state.pp), stats: state.stats})")
        same = all(state_before[k] == state_after2[k] for k in ('y', 'm', 'n', 'pp')) and state_before['stats'] == state_after2['stats']
        rec('save', 'load restores year/nation/stats', same, f'{state_before} vs {state_after2}')
        rec('save', 'no errors after reload+load', not errs and not cons, f'{errs[:3]} {cons[:3]}')

        # Ending test: jump to 2029-12
        pg.evaluate("""() => { state.year = 2029; state.month = 12; state.paused = false; tick(); state.paused = true; }""")
        pg.wait_for_timeout(200)
        close_any_popup(pg)  # _pendingEnding: 팝업을 닫으면 엔딩이 뜬다
        pg.wait_for_timeout(200)
        end = pg.evaluate("() => ({vis: !document.getElementById('ending-modal').classList.contains('hidden'), t: document.getElementById('ending-title').innerText, d: document.getElementById('ending-desc').innerText.slice(0,80), ch: document.getElementById('ending-chronicle').innerText.length, stats: document.getElementById('ending-stats').innerText.replace(/\\n/g,' | ')})")
        rec('ending', 'ending modal triggers at 2030', end['vis'], end)
        if end['vis']:
            pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_desktop_ending.png")
            # chronicle details etc
            rec('ending', 'ending has chronicle content', end['ch'] > 10, end['ch'])
        # click "다른 국가로 다시 플레이" -> reload
        if end['vis']:
            pg.locator('#ending-modal button').last.click(); pg.wait_for_timeout(200)
            rec('ending', 'play again reloads to start screen', pg.evaluate("() => !document.getElementById('start-screen').classList.contains('hidden')"))
            rec('ending', 'no errors after ending flow', not errs and not cons, f'{errs[:3]} {cons[:3]}')
        ctx.close()

        # ---------- D. mobile-specific: modal sizes, header ----------
        c3, p3, e3, co3 = new_page(b, (390, 844))
        p3.goto(f"http://127.0.0.1:{PORT}/{TARGET}", wait_until="load"); p3.wait_for_timeout(120)
        # region filter layout: check each button height (wrapped into 2 lines?)
        bh = p3.evaluate("""() => ['all','유럽','아메리카','아시아','아프리카','오세아니아'].map(k => { const r = document.getElementById('reg-'+k).getBoundingClientRect(); return [k, Math.round(r.width), Math.round(r.height)]; })""")
        maxh = max(x[2] for x in bh)
        rec('layout-mobile', 'region filter buttons single-line (height<=52)', maxh <= 52, bh)
        p3.evaluate("() => startGame()"); p3.wait_for_timeout(100); close_any_popup(p3)
        # sticky header height & stats layout
        hdr = p3.evaluate("""() => { const h = document.querySelector('#game-screen > div.sticky'); const r = h.getBoundingClientRect(); return {h: Math.round(r.height), top: Math.round(r.top), w: Math.round(r.width)}; }""")
        rec('layout-mobile', 'sticky header reasonable height (<200)', hdr['h'] < 200, hdr)
        p3.screenshot(path=f"{ROOT}/evidence/{LABEL}_mobile_header.png")
        # event modal with long text doesn't overflow horizontally
        p3.evaluate("""() => showModal('세계사 이벤트', '1914년', '테스트 이벤트 제목이 아주 길어질 때의 모달 레이아웃 확인', '이 설명은 아주 긴 텍스트입니다. '.repeat(12), [{text:'선택지 하나', eff:{pp:5}}, {text:'선택지 둘 — 아주 긴 선택지 텍스트를 넣어 줄바꿈을 확인합니다', eff:{dip:5}}], {important:false, force:true})""")
        p3.wait_for_timeout(150)
        ovm = overflow_check(p3)
        md = p3.evaluate("""() => { const d = document.querySelector('#event-modal > div'); const r = d.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height), vh: window.innerHeight, overflowY: getComputedStyle(d).overflowY}; }""")
        rec('layout-mobile', 'event modal fits & scrolls, no h-overflow', ovm['scrollW'] <= ovm['innerW'] + 1 and md['h'] <= md['vh'], f'{md} {ovm["offenders"][:2]}')
        p3.screenshot(path=f"{ROOT}/evidence/{LABEL}_mobile_event_modal.png")
        # important double-confirm flow works with real click (no arming shortcut)
        close_any_popup(p3)
        p3.evaluate("""() => showModal('전쟁 선포 확인', '1914년', '중요 선택 테스트', '설명', [{text:'확정', eff:{pp:-10}}, {text:'취소', eff:{}}], {important:true, force:true})""")
        p3.wait_for_timeout(700)
        p3.locator('#event-choices button').first.click(); p3.wait_for_timeout(100)
        armed = p3.evaluate("() => !!document.querySelector('#event-choices button').dataset.armed")
        p3.locator('#event-choices button').first.click(); p3.wait_for_timeout(150)
        closed = p3.evaluate("() => document.getElementById('event-modal').classList.contains('hidden')")
        rec('layout-mobile', 'important choice needs 2nd tap and closes', armed and closed, f'armed={armed} closed={closed}')
        rec('layout-mobile', 'no errors in mobile pass', not e3 and not co3, f'{e3[:3]} {co3[:3]}')
        c3.close()
        b.close()
    srv.shutdown(); srv.server_close()
    out = {'target': TARGET, 'label': LABEL, 'results': RESULTS, 'fails': [r for r in RESULTS if not r['ok']]}
    with open(f"{ROOT}/evidence/ui_tests_{LABEL}.json", 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\nTOTAL {len(RESULTS)}  FAILS {len(out['fails'])}")
    for r in out['fails']:
        print(' FAIL:', r['section'], r['name'], '::', r['detail'])

main()
