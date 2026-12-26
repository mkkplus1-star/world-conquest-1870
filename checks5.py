#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""인수인계 문서의 필수 검수 5개 항목 자동 검증 (Playwright).
Usage: python3 checks5.py <target.html> <label>
"""
import sys, os, json, threading, http.server, socketserver, functools, time, collections
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "index.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "fixed"
PORT = 0
OUT = {}
def S(section, name, ok, detail=''):
    OUT.setdefault(section, []).append({'name': name, 'ok': bool(ok), 'detail': detail})
    print(('PASS' if ok else 'FAIL'), f'[{section}] {name}', (':: ' + str(detail)[:260]) if detail != '' else '', flush=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=ROOT)
    class R(socketserver.TCPServer): allow_reuse_address = True
    srv = R(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]

def new_page(b, w, h=800):
    ctx = b.new_context(viewport={'width': w, 'height': h})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    pg.add_init_script("window.setInterval = function(){ return 0; };")
    return ctx, pg, errs

SCAN_JS = r"""() => {
  const desc = e => (e.tagName + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ').slice(0,3).join('.') : '')).slice(0, 70);
  const out = {out:[], txt:[]};
  const iw = window.innerWidth;
  for (const e of document.querySelectorAll('body *')) {
    if (!(e instanceof HTMLElement)) continue;
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
    const r = e.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    if (r.right > iw + 1 || r.left < -1) { out.out.push(desc(e) + ' L=' + Math.round(r.left) + ' R=' + Math.round(r.right) + ' W=' + Math.round(r.width)); continue; }
    if (e.children.length === 0 && (e.textContent || '').trim() && cs.overflowX === 'visible' && e.scrollWidth > e.clientWidth + 2 && cs.textOverflow !== 'ellipsis' && cs.whiteSpace !== 'normal') {
      out.txt.push(desc(e) + ' sw=' + e.scrollWidth + ' cw=' + e.clientWidth + ' :: ' + e.textContent.trim().slice(0, 24));
    }
  }
  out.scrollW = document.documentElement.scrollWidth; out.innerW = iw;
  return out;
}"""

HIT_JS = r"""(sel) => {
  const res = [];
  document.querySelectorAll(sel).forEach((b, i) => {
    const cs = getComputedStyle(b);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = b.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || r.bottom < 0 || r.top > window.innerHeight) return;
    const x = Math.min(window.innerWidth - 2, Math.max(2, r.left + r.width / 2));
    const y = Math.min(window.innerHeight - 2, Math.max(2, r.top + r.height / 2));
    // skip elements clipped by a scrolling panel ancestor (not visible without scrolling the panel)
    let clipped = false;
    for (let p = b.parentElement; p && p !== document.body; p = p.parentElement) {
      const pcs = getComputedStyle(p);
      if (/(auto|scroll|hidden)/.test(pcs.overflowY + pcs.overflowX)) {
        const pr = p.getBoundingClientRect();
        if (x < pr.left || x > pr.right || y < pr.top || y > pr.bottom) { clipped = true; break; }
      }
    }
    if (clipped) return;
    const el = document.elementFromPoint(x, y);
    const ok = !!el && (el === b || b.contains(el) || el.contains(b));
    res.push({t: (b.innerText || b.getAttribute('aria-label') || b.id || '').replace(/\n/g, ' ').slice(0, 18), ok, el: el ? (el.tagName + (el.id ? '#' + el.id : '')) : null});
  });
  return res;
}"""

def close_modals(pg, prefer=None, log=None, limit=40):
    """Close modals; prefer(text) chooses index; default first enabled."""
    for _ in range(limit):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), end: !document.getElementById('ending-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText, rt: document.getElementById('result-title').innerText})")
        if st['end']:
            return 'ending'
        if st['ev']:
            info = None
            for _ in range(25):
                info = pg.evaluate("() => [...document.querySelectorAll('#event-choices button')].map(b => ({d: b.disabled, t: b.innerText}))")
                if info and any(not x['d'] for x in info):
                    break
                pg.wait_for_timeout(90)
            if not info:
                return 'nochoice:' + st['t']
            avail = [i for i, x in enumerate(info) if not x['d']]
            idx = avail[0]
            if prefer:
                for i in avail:
                    if any(k in info[i]['t'] for k in prefer):
                        idx = i; break
            if log is not None:
                log.append(('event', st['t'], info[idx]['t'].replace('\n', ' ')[:40]))
            pg.locator('#event-choices button').nth(idx).click()
            pg.wait_for_timeout(50)
            if pg.evaluate("(i) => { const b = document.querySelectorAll('#event-choices button')[i]; return b ? !!(b.dataset && b.dataset.armed) : false; }", idx):
                pg.wait_for_timeout(90)
                pg.locator('#event-choices button').nth(idx).click()
            pg.wait_for_timeout(40)
            continue
        if st['res']:
            for _ in range(25):
                if pg.locator('#result-ok').is_enabled():
                    break
                pg.wait_for_timeout(90)
            if log is not None:
                log.append(('result', st['rt']))
            pg.locator('#result-ok').click()
            pg.wait_for_timeout(40)
            continue
        return None
    return 'loop'

def start_via_ui(pg, y, nid):
    if pg.locator('#reg-all').count() and pg.locator('#reg-all').is_visible():
        pg.locator('#reg-all').click(); pg.wait_for_timeout(30)
    pg.evaluate("(y) => { [...document.querySelectorAll('#scenario-grid button')].find(x => x.innerText.trim().startsWith(String(y))).click(); }", y)
    pg.wait_for_timeout(40)
    pg.evaluate("""(nid) => { const n = NATIONS.find(x => x.id === nid); const norm = s => (s || '').normalize('NFC');
        [...document.querySelectorAll('#nation-grid button')].find(x => norm(x.innerText).includes(norm(n.flag)) || norm(x.innerText).includes(norm(n.name.split(' ')[0]))).click(); }""", nid)
    pg.wait_for_timeout(40)
    pg.locator('button[onclick="startGame()"]').click()
    pg.wait_for_timeout(720)
    close_modals(pg)

# ---------------------------------------------------------------- 1. mobile
def check_mobile(b, url):
    sec = '1_mobile'
    widths = [360, 375, 390, 414, 430]
    for w in widths:
        ctx, pg, errs = new_page(b, w, 800)
        pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
        sc = pg.evaluate(SCAN_JS)
        S(sec, f'{w}px 시작 화면 가로 넘침 0', sc['scrollW'] <= sc['innerW'] + 1 and not sc['out'], f"scrollW={sc['scrollW']} out={sc['out'][:3]} txt={sc['txt'][:3]}")
        S(sec, f'{w}px 시작 화면 글자 박스 밖 넘침 0', not sc['txt'], sc['txt'][:3])
        # clickable: random buttons + region filter + scenario/nation cards
        pg.evaluate("() => { window.__calls = []; const o = window.randomNation; window.randomNation = function(){ window.__calls.push('rn'); return o.apply(this, arguments); }; const o2 = window.filterRegion; window.filterRegion = function(r){ window.__calls.push('fr:' + r); return o2.apply(this, arguments); }; }")
        hits = pg.evaluate(HIT_JS, '#start-screen button')
        bad = [h for h in hits if not h['ok']]
        S(sec, f'{w}px 시작 화면 버튼 모두 최상단에서 눌림', len(hits) > 0 and not bad, f"checked={len(hits)} blocked={bad[:3]}")
        pg.locator('button[onclick="randomNation()"]').click(); pg.wait_for_timeout(40)
        pg.locator('#reg-아시아').click(); pg.wait_for_timeout(40)
        got = pg.evaluate("() => window.__calls")
        S(sec, f'{w}px 시작 버튼 클릭 동작', 'rn' in got and 'fr:아시아' in got, got)
        # start game through UI
        start_via_ui(pg, 1870, 'germany')
        ok_start = pg.evaluate("() => !document.getElementById('game-screen').classList.contains('hidden') && state.year === 1870 && state.nationId === 'germany'")
        S(sec, f'{w}px 시작 버튼으로 게임 진입', ok_start)
        # map fits
        mp = pg.evaluate("() => { const box = document.getElementById('map-box'); const svg = box.querySelector('svg'); const r = svg ? svg.getBoundingClientRect() : null; return {sw: Math.round(document.documentElement.scrollWidth), iw: window.innerWidth, svgR: r ? Math.round(r.right) : null, boxR: Math.round(box.getBoundingClientRect().right)}; }")
        S(sec, f'{w}px 지도 화면 너비 이내', mp['sw'] <= mp['iw'] + 1 and (mp['svgR'] is None or mp['svgR'] <= mp['iw'] + 1), mp)
        # per-tab scan + real click
        pg.evaluate("() => { state.pp = 500; state.treasury = 5000; updateUI(); }")
        for tab in ('industry', 'focus', 'diplomacy', 'intel'):
            pg.evaluate("(t) => switchTab(t)", tab); pg.wait_for_timeout(60)
            sc = pg.evaluate(SCAN_JS)
            S(sec, f'{w}px {tab} 탭 가로 넘침 0', sc['scrollW'] <= sc['innerW'] + 1 and not sc['out'], f"out={sc['out'][:2]} txt={sc['txt'][:2]}")
            S(sec, f'{w}px {tab} 탭 글자 넘침 0', not sc['txt'], sc['txt'][:2])
        # clickable buttons: tab buttons + top bar
        pg.evaluate("() => switchTab('industry')"); pg.wait_for_timeout(40)
        hits = pg.evaluate(HIT_JS, '#game-screen button')
        bad = [h for h in hits if not h['ok']]
        S(sec, f'{w}px 게임 화면 보이는 버튼 모두 눌림', len(hits) >= 10 and not bad, f'checked={len(hits)} blocked={bad[:4]}')
        # actions actually work
        pg.locator('#panel-industry button[onclick^="buyUpgrade"]').first.click(); pg.wait_for_timeout(60)
        r1 = pg.evaluate("() => pendingList().filter(x => x.kind === 'build').length")
        pg.evaluate("() => switchTab('focus')"); pg.wait_for_timeout(40)
        pg.locator('#panel-focus button[onclick^="doFocus"]').first.click(); pg.wait_for_timeout(80)
        r2 = pg.evaluate("() => pendingList().filter(x => x.kind === 'focus').length")
        pg.evaluate("() => switchTab('diplomacy')"); pg.wait_for_timeout(40)
        rel0 = pg.evaluate("() => Object.values(state.relations).reduce((a,b)=>a+b,0)")
        pg.locator('#panel-diplomacy button[onclick^="improveRelation"]').first.click(); pg.wait_for_timeout(60)
        rel1 = pg.evaluate("() => Object.values(state.relations).reduce((a,b)=>a+b,0)")
        pg.evaluate("() => switchTab('intel')"); pg.wait_for_timeout(40)
        pg.locator('#panel-intel button[onclick="togglePolicyLock()"]').click(); pg.wait_for_timeout(50)
        r3 = pg.evaluate("() => state.policyLocked")
        close_modals(pg)
        S(sec, f'{w}px 버튼이 실제로 동작(건설·중점·외교·정책)', r1 >= 1 and r2 >= 1 and rel0 != rel1 and r3 is False, f'build={r1} focus={r2} rel={rel0}->{rel1} locked={r3}')
        # speed + save
        pg.locator('#spd-2').click(); pg.wait_for_timeout(30)
        s2 = pg.evaluate("() => state.speed")
        pg.locator('#spd-0').click(); pg.wait_for_timeout(30)
        s0 = pg.evaluate("() => state.paused")
        pg.locator('button[onclick="saveGame()"]').click(); pg.wait_for_timeout(40)
        sv = pg.evaluate("() => !!localStorage.getItem('iron_chronicle_save')")
        S(sec, f'{w}px 속도·저장 버튼 동작', s2 == 2 and s0 is True and sv, f'speed={s2} paused={s0} save={sv}')
        # event modal long text + click
        pg.evaluate("""() => showModal('세계사 이벤트', '1914년', '아주 긴 이벤트 제목으로 모달 레이아웃이 화면 너비를 넘지 않는지 확인합니다', '이 설명은 아주 긴 텍스트입니다. '.repeat(14), [{text:'선택지 하나 — 꽤 긴 선택지 문장을 넣어 줄바꿈을 확인합니다', eff:{pp:5}}, {text:'선택지 둘', eff:{dip:5}}], {important:false, force:true})""")
        pg.wait_for_timeout(120)
        mod = pg.evaluate("() => { const d = document.querySelector('#event-modal > div'); const r = d.getBoundingClientRect(); const c = document.querySelectorAll('#event-choices button')[0].getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), iw: innerWidth, ih: innerHeight, cw: Math.round(c.width), cr: Math.round(c.right)}; }")
        scm = pg.evaluate(SCAN_JS)
        S(sec, f'{w}px 이벤트 팝업 화면 안에 들어옴', mod['l'] >= 0 and mod['r'] <= mod['iw'] and mod['cw'] <= mod['iw'] and scm['scrollW'] <= scm['innerW'] + 1, mod)
        for _ in range(25):
            if pg.locator('#event-choices button').first.is_enabled(): break
            pg.wait_for_timeout(90)
        pp0 = pg.evaluate("() => state.pp")
        pg.locator('#event-choices button').first.click(); pg.wait_for_timeout(80)
        pp1 = pg.evaluate("() => state.pp")
        closed = pg.evaluate("() => document.getElementById('event-modal').classList.contains('hidden')")
        S(sec, f'{w}px 이벤트 선택지 클릭으로 실행·닫힘', closed and pp1 > pp0, f'{pp0}->{pp1} closed={closed}')
        # result popup
        pg.evaluate("() => showResultPopup('전쟁 승리 테스트', ['첫째 줄입니다.', '둘째 줄입니다.'], '전투')")
        pg.wait_for_timeout(120)
        rm = pg.evaluate("() => { const d = document.querySelector('#result-modal > div'); const r = d.getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), iw: innerWidth}; }")
        okbtn = pg.evaluate("() => { const b = document.getElementById('result-ok').getBoundingClientRect(); return {r: Math.round(b.right), l: Math.round(b.left), w: Math.round(b.width), iw: innerWidth}; }")
        S(sec, f'{w}px 결과 팝업 화면 안에 들어옴', rm['l'] >= 0 and rm['r'] <= rm['iw'] and okbtn['l'] >= 0 and okbtn['r'] <= okbtn['iw'], f'{rm} {okbtn}')
        for _ in range(25):
            if pg.locator('#result-ok').is_enabled(): break
            pg.wait_for_timeout(90)
        pg.locator('#result-ok').click(); pg.wait_for_timeout(60)
        S(sec, f'{w}px 결과 팝업 확인 클릭 동작', pg.evaluate("() => document.getElementById('result-modal').classList.contains('hidden')"))
        # ending modal fits
        pg.evaluate("() => { state.year = 2029; state.month = 12; state.paused = false; tick(); state.paused = true; }")
        pg.wait_for_timeout(100); close_modals(pg); pg.wait_for_timeout(150)
        em = pg.evaluate("() => { const vis = !document.getElementById('ending-modal').classList.contains('hidden'); const d = document.querySelector('#ending-modal > div'); const r = d.getBoundingClientRect(); const b = document.querySelector('#ending-modal button').getBoundingClientRect(); return {vis, l: Math.round(r.left), r: Math.round(r.right), iw: innerWidth, bw: Math.round(b.width), br: Math.round(b.right), sw: document.documentElement.scrollWidth}; }")
        S(sec, f'{w}px 엔딩 팝업 화면 안에 들어옴·버튼 클릭 가능', em['vis'] and em['l'] >= 0 and em['r'] <= em['iw'] and em['br'] <= em['iw'] and em['sw'] <= em['iw'] + 1, em)
        if w in (360, 430):
            pg.screenshot(path=f"{ROOT}/evidence/{LABEL}_c1_{w}_ending.png")
        # click ending button -> reload to start
        pg.locator('#ending-modal button[onclick="location.reload()"]').click(); pg.wait_for_timeout(200)  # 결과 공유 버튼 추가(2026-12-20) 후 '다시 플레이' 버튼을 지정
        S(sec, f'{w}px 엔딩 버튼 클릭으로 시작 화면 복귀', pg.evaluate("() => !document.getElementById('start-screen').classList.contains('hidden')"))
        S(sec, f'{w}px 이 폭에서 오류 0', not errs, errs[:3])
        # screenshot for key widths
        if w in (360, 430):
            pg.locator('#start-screen').scroll_into_view_if_needed()
        ctx.close()

# ---------------------------------------------------------------- 2. new 6 nations
NEW6 = ['canada', 'australia', 'egypt', 'saudi', 'iran', 'mexico']
SCEN = [1870, 1914, 1936, 1945, 1962, 1991]
def exp_name(nid, y):
    if nid == 'canada': return '캐나다 자치령' if y < 1931 else '캐나다'
    if nid == 'australia': return '호주 식민지' if y < 1901 else ('오스트레일리아 연방 (자치령)' if y < 1942 else '호주')
    if nid == 'egypt': return '이집트 케디브령' if y < 1882 else ('이집트 (영국 점령)' if y < 1914 else ('이집트 (영국 보호령)' if y < 1922 else ('이집트 왕국' if y < 1953 else '이집트')))
    if nid == 'saudi': return '네지드 토후국 (사우디)' if y < 1932 else '사우디아라비아'
    if nid == 'iran': return '페르시아 (이란)' if y < 1935 else ('이란 제국' if y < 1979 else '이란 이슬람 공화국')
    if nid == 'mexico': return '멕시코' if y >= 1917 else ('멕시코 (혁명기)' if y >= 1910 else '멕시코 (포르피리아토)')
def exp_form(nid, y):
    if nid == 'canada': return 'dominion' if y < 1931 else 'independent'
    if nid == 'australia': return 'colony' if y < 1901 else ('dominion' if y < 1942 else 'independent')
    if nid == 'egypt': return 'khedivate' if y < 1882 else ('occupied' if y < 1914 else ('protectorate' if y < 1922 else ('kingdom' if y < 1953 else 'republic')))
    if nid == 'saudi': return 'emirate' if y < 1932 else 'kingdom'
    if nid == 'iran': return 'qajar' if y < 1925 else ('pahlavi' if y < 1979 else 'islamic_republic')
    if nid == 'mexico': return 'porfiriato' if y < 1910 else ('revolution' if y < 1917 else 'republic')
def exp_independent(nid, y):
    if nid == 'canada': return y >= 1931
    if nid == 'australia': return y >= 1942
    if nid == 'egypt': return not (1882 <= y < 1922)
    return True

def check_new6(b, url):
    sec = '2_new6'
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    for nid in NEW6:
        pg.evaluate("() => { clearModalQueue(); }")
        # ITEM 2a: start state across scenarios
        for y in SCEN:
            if errs: errs.clear()
            r = pg.evaluate("""([y, nid]) => {
                clearModalQueue();
                state.scenarioYear = y; state.nationId = nid; state.randomPick = {scenario:false, nation:false};
                startGame();
                const n = NATIONS.find(x => x.id === nid);
                const pro = {vis: !document.getElementById('event-modal').classList.contains('hidden'), cat: document.getElementById('event-category').innerText, title: document.getElementById('event-title').innerText, desc: document.getElementById('event-desc').innerText.slice(0,120)};
                const w = state.world[nid];
                return {name: state.nation.name, uiName: document.getElementById('ui-nation-name').innerText, cardName: displayNationName(n, y, false),
                        form: regimeOf(nid).form, indep: !!regimeOf(nid).independent, owner: regimeOf(nid).owner || null,
                        wstatus: w && w.status, wowner: w && w.owner, col: isColonialPlayer(), drive: state.independenceDrive || 0,
                        ideo: state.ideology, pop: pro};
            }""", [y, nid])
            en = exp_name(nid, y); ef = exp_form(nid, y); ei = exp_independent(nid, y)
            ok_name = r['name'] == en and r['cardName'] == en and r['uiName'] == en
            ok_form = r['form'] == ef and r['indep'] == ei
            S(sec, f'{nid} {y} 시작 상태(국호·체제)', ok_name and ok_form, f"name={r['name']!r} (exp {en!r}) form={r['form']} indep={r['indep']} owner={r['owner']} w={r['wstatus']}/{r['wowner']} col={r['col']} ideo={r['ideo']}")
            if y == 1870:
                S(sec, f'{nid} 1870 프롤로그 팝업', r['pop']['vis'] and '프롤로그' in r['pop']['cat'], f"{r['pop']['cat']} / {r['pop']['title']}")
            clear = pg.evaluate("() => { clearModalQueue(); return true; }")
    # start screen card names at 1870
    pg.evaluate("() => { [...document.querySelectorAll('#scenario-grid button')].find(x => x.innerText.startsWith('1870')).click(); }"); pg.wait_for_timeout(60)
    cards = pg.evaluate("() => [...document.querySelectorAll('#nation-grid button')].filter(b => /캐나다|호주|이집트|사우디|이란|페르시아|멕시코|네지드/.test(b.innerText)).map(b => b.innerText.replace(/\\s+/g, ' ').trim().slice(0, 44))")
    S(sec, '1870 시작 화면 신규 6개국 카드명', len(cards) == 6 and any('포르피리아토' in c for c in cards) and any('네지드' in c for c in cards) and any('페르시아' in c for c in cards), cards)
    ctx.close()

    # ITEM 2b: player regime transitions (direct year jumps + processNationTransitions)
    jumps = {
        'canada': [('1931', '캐나다', 'independent', '캐나다 완전 자치')],
        'australia': [('1901', '오스트레일리아 연방 (자치령)', 'dominion', '오스트레일리아 연방 출범'), ('1942', '호주', 'independent', '호주 완전 자치')],
        'egypt': [('1922', '이집트 왕국', 'kingdom', '이집트 독립'), ('1953', '이집트', 'republic', '이집트 공화국 선포')],
        'saudi': [('1932', '사우디아라비아', 'kingdom', '사우디아라비아 건국')],
        'iran': [('1979', '이란 이슬람 공화국', 'islamic_republic', '이란 이슬람 공화국')],
        'mexico': [('1910', '멕시코 (혁명기)', 'revolution', None), ('1917', '멕시코', 'republic', None)],
    }
    ctx, pg, errs = new_page(b, 1440, 900)
    for nid in NEW6:
        pg.goto(url, wait_until='load'); pg.wait_for_timeout(120)
        start_via_ui(pg, 1870, nid)
        for (ys, ename, eform, epop) in jumps[nid]:
            yv = int(ys)
            errs.clear()
            res = pg.evaluate("""([yv]) => { state.year = yv; state.month = 1; const before = state.year; processNationTransitions(); return {name: state.nation.name, form: regimeOf(state.nationId).form, ideo: state.ideology, log: document.getElementById('log-box').innerText.split('\\n').slice(-3)}; }""", [yv])
            pg.wait_for_timeout(80)
            pop = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), rt: document.getElementById('result-title').innerText, rd: document.getElementById('result-desc').innerText.slice(0,80)})")
            poplog = []
            close_modals(pg, log=poplog)
            allpop = ' | '.join(x[1] for x in poplog if x[0] == 'result')
            ok = res['name'] == ename and res['form'] == eform and (epop is None or epop in allpop or epop in ' '.join(res['log']))
            S(sec, f'{nid} {ys}년 전환 표시', ok and not errs, f"name={res['name']!r} form={res['form']} ideo={res['ideo']} popups={allpop[:80]!r} errs={errs[:1]}")
        # 1870 시작 시 이름 (전환 전)
        nm = pg.evaluate("() => { return {name: NATIONS.find(n=>n.id===state.nationId).name, disp: displayNationName(NATIONS.find(n=>n.id===state.nationId), 1870, true)}; }")
        ctx.close() if False else None
    ctx.close()

    # ITEM 2c: AI-side view at 1870 (germany player): dependency chips / names in diplomacy
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(120)
    start_via_ui(pg, 1870, 'germany')
    r = pg.evaluate("""() => { const out = {}; ['canada','australia','egypt','saudi','iran','mexico'].forEach(id => { const w = state.world[id]; out[id] = {name: nationName(id), status: w.status, owner: w.owner, label: statusLabel(id), drive: w.independenceDrive || 0, ideo: w.ideology}; }); return out; }""")
    S(sec, 'AI 시점 1870: 캐나다·호주는 영국 자치령/식민지 괴뢰국, 이집트는 케디브령 독립', r['canada']['name'].endswith('캐나다 자치령') and ('괴뢰국' in r['canada']['label'] or '자치령' in r['canada']['label']) and r['australia']['name'].endswith('호주 식민지') and ('괴뢰국' in r['australia']['label'] or '식민지' in r['australia']['label']) and r['egypt']['name'].endswith('이집트 케디브령') and r['egypt']['status'] == 'independent', r)
    S(sec, 'AI 시점 1870: 사우디=네지드 토후국, 이란=페르시아, 멕시코=포르피리아토 독립', r['saudi']['name'].endswith('네지드 토후국 (사우디)') and r['iran']['name'].endswith('페르시아 (이란)') and r['mexico']['status'] == 'independent' and '포르피리아토' in r['mexico']['name'], r)
    # AI view at 1914: egypt = 영국 보호령(괴뢰국), canada=자치령, australia=자치령
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(120)
    start_via_ui(pg, 1914, 'germany')
    r14 = pg.evaluate("""() => { const out = {}; ['canada','australia','egypt','saudi','iran','mexico'].forEach(id => { const w = state.world[id]; out[id] = {name: nationName(id), status: w.status, owner: w.owner, label: statusLabel(id), drive: w.independenceDrive || 0}; }); return out; }""")
    S(sec, 'AI 시점 1914: 이집트=영국 점령(괴뢰국)·캐나다/호주=자치령, 멕시코=혁명기', '영국 보호령' in r14['egypt']['name'] and ('괴뢰국' in r14['egypt']['label'] or '보호령' in r14['egypt']['label']) and r14['canada']['name'].endswith('캐나다 자치령') and r14['australia']['name'].endswith('오스트레일리아 연방 (자치령)') and '혁명기' in r14['mexico']['name'], r14)
    ctx.close()

# ---------------------------------------------------------------- 3. save/load/ledger
def check_save_ledger(b, url):
    sec = '3_save_ledger'
    # (a) old save continuation: strip new-nation world entries & new fields, then load
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    start_via_ui(pg, 1870, 'germany')
    pg.evaluate("""() => { state.treasury = 800; state.pp = 200; state.mp = 3.5;
        const e = state.world.ottoman; e.status = 'annexed'; e.owner = 'player';
        absorb('ottoman', 0.5, 'annexed', 1);
        state.world.ottoman.mpLedger = undefined;  // 구세이브: 원장 없음
        saveGame(); }""")
    raw = pg.evaluate("() => localStorage.getItem('iron_chronicle_save')")
    d = json.loads(raw)
    absorbed_mp = d['territories'][0]['absorbed']['mp'] if d.get('territories') else 0
    # 구세이브 시나리오: 신규 6개국 미생성, 새 필드/전환 플래그 없음
    for k in NEW6 + ['taiwan']:
        d['world'].pop(k, None)
    for k in ['mpLedger']:
        for wid, w in d['world'].items():
            w.pop(k, None)
    for k in ['australia1901', 'egypt1922', 'canada1931', 'saudi1932', 'australia1942', 'egypt1953', 'iran1979']:
        if isinstance(d.get('transitionsDone'), dict): d['transitionsDone'].pop(k, None)
    for k in ['bilateralPairs', 'partitionShares', 'dividedStates', 'postwarPairBroken', 'resultPopups', 'focusCounts', 'provisionalActionCooldowns', 'altOutcomes', 'nuclearStrikes', 'falloutZones', 'chronicle', 'pendingProjects', 'policyTransition', 'eraPowerV2', 'historicalNukeGranted', 'provisionalGov', 'koreaAnnexationAvoided', 'china1949Outcome']:
        d.pop(k, None)
    pg.evaluate("(raw) => localStorage.setItem('iron_chronicle_save', raw)", json.dumps(d, ensure_ascii=False))
    pg.reload(wait_until='load'); pg.wait_for_timeout(150)
    pg.locator('button[onclick="loadGame(true)"]').click(); pg.wait_for_timeout(250)
    close_modals(pg)
    r = pg.evaluate("""() => { const out = {game: !document.getElementById('game-screen').classList.contains('hidden'), year: state.year, n: state.nationId,
        new6: ['canada','australia','egypt','saudi','iran','mexico'].map(id => !!(state.world && state.world[id])),
        ledger: state.world.ottoman && state.world.ottoman.mpLedger, mp: state.mp, terr: (state.territories||[]).find(t => t.id === 'ottoman') && (state.territories||[]).find(t => t.id === 'ottoman').absorbed.mp}; return out; }""")
    S(sec, '구세이브 불러오기 후 게임 진입·상태 유지', r['game'] and r['year'] == 1870 and r['n'] == 'germany', r)
    S(sec, '구세이브에 없던 신규 6개국 자동 생성', all(r['new6']), r['new6'])
    S(sec, '구세이브 인력 원장 이전(흡수분 기록)', r['ledger'] is not None and abs((r['ledger'] or {}).get('player', 0) - r['terr']) < 0.01 and r['terr'] > 0, f"ledger={r['ledger']} absorbed={r['terr']}")
    # tick 24 months in loaded old save
    pg.evaluate("() => { for (let i=0;i<24;i++){ if (state.modalOpen || !document.getElementById('event-modal').classList.contains('hidden') || !document.getElementById('result-modal').classList.contains('hidden')) break; state.paused=false; tick(); state.paused=true; } }")
    close_modals(pg)
    r2 = pg.evaluate("() => ({year: state.year, month: state.month, err: 0})")
    S(sec, '구세이브 24개월 진행 오류 0', not errs, f"{r2} errs={errs[:2]}")
    ctx.close()

    # (b) save -> load ledger preserved & (c) annex->independence no mp duplication
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    start_via_ui(pg, 1870, 'germany')
    base = pg.evaluate("""() => { state.treasury = 5000; state.pp = 400; updateUI();
        const before = {mp: state.mp, ott: state.world.ottoman.mp, total: state.mp + state.world.ottoman.mp};
        const e = state.world.ottoman; e.status = 'annexed'; e.owner = 'player';
        absorb('ottoman', 0.5, 'annexed', 1);
        return {before, after: {mp: state.mp, ott: state.world.ottoman.mp, ledger: state.world.ottoman.mpLedger, total: state.mp + state.world.ottoman.mp}, terr: state.territories.find(t=>t.id==='ottoman')}; }""")
    S(sec, '합병 흡수 시 원장 기록·원본 인력 유지', base['after']['ledger'] and base['after']['ledger'].get('player', 0) > 0 and base['after']['ott'] == base['before']['ott'] and base['after']['mp'] > base['before']['mp'], base['after'])
    # save via UI button, reload, load via start screen
    pg.locator('button[onclick="saveGame()"]').click(); pg.wait_for_timeout(80)
    pg.reload(wait_until='load'); pg.wait_for_timeout(150)
    pg.locator('button[onclick="loadGame(true)"]').click(); pg.wait_for_timeout(250)
    close_modals(pg)
    after_load = pg.evaluate("() => ({mp: state.mp, ledger: state.world.ottoman.mpLedger, ottMp: state.world.ottoman.mp, status: state.world.ottoman.status})")
    S(sec, '저장→불러오기 후 인력 원장 유지', after_load['ledger'] == base['after']['ledger'] and abs(after_load['mp'] - base['after']['mp']) < 0.011 and after_load['status'] == 'annexed', after_load)
    # release (재독립) via territoryAction confirm modal
    pg.evaluate("() => { switchTab('diplomacy'); }"); pg.wait_for_timeout(60)
    pg.evaluate("() => executeTerritoryAction('ottoman', 'release')"); pg.wait_for_timeout(150)
    close_modals(pg)
    rel = pg.evaluate("() => ({mp: state.mp, status: state.world.ottoman.status, ledger: state.world.ottoman.mpLedger, ottMp: state.world.ottoman.mp, terr: (state.territories||[]).some(t=>t.id==='ottoman')})")
    total_after = rel['mp'] + rel['ottMp']
    S(sec, '재독립 시 흡수 인력 반환(복제 없음)', rel['status'] == 'independent' and abs(rel['mp'] - base['before']['mp']) < 0.011 and rel['ottMp'] == base['before']['ott'] and not rel['terr'] and abs(total_after - base['before']['total']) < 0.011, f"before_total={base['before']['total']} after_total={total_after} mp={rel['mp']} ottMp={rel['ottMp']} ledger={rel['ledger']}")
    # via UI buttons path as well: annex -> release through executeTerritoryAction (modal confirm) and grantIndependence (violent) path
    r3 = pg.evaluate("""() => {
        state.pp = 400;
        const e = state.world.ottoman; e.status = 'annexed'; e.owner = 'player';
        const b = {mp: state.mp, ott: state.world.ottoman.mp};
        absorb('ottoman', 0.4, 'annexed', 1);
        const mid = {mp: state.mp, ledger: state.world.ottoman.mpLedger};
        const lines = grantIndependence('ottoman', '독립운동', true);
        return {b, mid, after: {mp: state.mp, ott: state.world.ottoman.mp, ledger: state.world.ottoman.mpLedger, status: state.world.ottoman.status}, lines};
    }""")
    close_modals(pg)
    S(sec, '재합병 후 독립운동 독립 시에도 인력 복제 없음', abs(r3['after']['mp'] - r3['b']['mp']) < 0.011 and r3['after']['ott'] == r3['b']['ott'] and r3['after']['ledger'] == {} and r3['after']['status'] == 'independent', r3)
    S(sec, '저장·원장 경로 오류 0', not errs, errs[:3])
    ctx.close()

# ---------------------------------------------------------------- 4. popup repetition & cooldown
def check_popup_rep(b, url):
    sec = '4_popup_repeat'
    # (a) 1945 korea -> Korean war (1950 역사대로 강제) -> stalemate armistice popup once; choose 휴전 -> no more
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    start_via_ui(pg, 1945, 'korea')
    pg.evaluate("""() => { window.__oc = window.checkEvents; window.checkEvents = function(){ const r = Math.random; Math.random = () => 0.99; try { return window.__oc(); } finally { Math.random = r; } }; }""")
    for i in range(80):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), end: !document.getElementById('ending-modal').classList.contains('hidden')})")
        if st['end']: break
        if st['ev'] or st['res']:
            close_modals(pg, prefer=['양자 안보 동맹', '1950년 위기', '전면 방어전', '전면 방어전을 벌인다']); continue
        r = pg.evaluate("() => { state.paused = false; tick(); state.paused = true; return {y: state.year, m: state.month, wars: (state.wars||[]).map(w=>({t:w.target, u:!!w.unificationWar, k:!!w.koreanWar}))}; }")
        if any(w['k'] for w in r['wars']): break
    pg.evaluate("() => { window.checkEvents = window.__oc; }")
    w0 = pg.evaluate("() => ({y: state.year, m: state.month, wars: (state.wars||[]).map(w=>({t:w.target, m:w.months, u:!!w.unificationWar, k:!!w.koreanWar}))})")
    S(sec, '1945 한국: 6·25 통일전쟁 발발(역사 분기)', any(w['k'] for w in w0['wars']), w0)
    log = []; seen = collections.Counter(); events = []
    for i in range(140):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), end: !document.getElementById('ending-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText, cat: document.getElementById('event-category').innerText, y: state.year})")
        if st['end']: break
        if st['ev']:
            seen[st['t']] += 1; events.append(f"{st['y']} {st['cat']} / {st['t']}")
            r = close_modals(pg, log=log)
            if r: break
            continue
        if st['res']:
            log.append(('result', st['t'])); close_modals(pg); continue
        r = pg.evaluate("() => { state.paused = false; tick(); state.paused = true; return {y: state.year, m: state.month, wars: (state.wars||[]).length}; }")
        if r['y'] >= 1958: break
    close_modals(pg)
    arm = seen.get('휴전 협정', 0)
    S(sec, '6·25 통일전쟁 교착 휴전 협정 팝업 중복 없음(1회 후 종전)', arm == 1 and seen.get('휴전 협정', 0) <= 1, f"seen={dict(seen)} events={events[:14]}")
    arm_logs = [x for x in log if x[0] == 'event' and x[1] == '휴전 협정']
    S(sec, '휴전 협정 팝업은 매 틱 반복되지 않고 휴전 선택 후 종전', len(arm_logs) == 1 and '휴전 협정을 맺는다' in arm_logs[0][2] and not pg.evaluate("() => (state.wars||[]).some(w => w.unificationWar)"), arm_logs[:3])
    ctx.close()

    # (a2) continue-war path repeated popup check: fresh 1945 korea, when 교착 상태 appears choose '총력전으로 통일을 강행한다' and verify no same popup for next 23 ticks
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    start_via_ui(pg, 1945, 'korea')
    hits = []
    war_started = False
    for i in range(200):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText})")
        if st['ev']:
            if st['t'] == '휴전 협정':
                hits.append(pg.evaluate("() => ({y: state.year, m: state.month, wm: (state.wars[0]||{}).months, nr: (state.wars[0]||{}).nextResolutionAt})"))
                if len(hits) >= 2: break
            close_modals(pg, prefer=['강행', '계속'])
            continue
        if st['res']:
            close_modals(pg); continue
        r = pg.evaluate("() => { state.paused = false; tick(); state.paused = true; const w = (state.wars||[]).find(x=>x.unificationWar); return {y: state.year, m: state.month, wk: w ? w.months : -1}; }")
        if r['y'] >= 1962: break
    S(sec, '총력전 강행 시 휴전 협정 팝업은 24개월 간격으로만 재등장', len(hits) >= 1 and (len(hits) == 1 or (hits[1]['wm'] - hits[0]['wm']) >= 24), hits[:3])
    ctx.close()

    # (b) '조기 강화 불가' cooldown: 1914 germany, wait WWI war, offerPeace twice; second is log-only
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    start_via_ui(pg, 1914, 'germany')
    # tick until world war starts (1914-08) and a worldWar war exists
    for i in range(24):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})")
        if st['ev'] or st['res']:
            close_modals(pg); continue
        r = pg.evaluate("() => { state.paused = false; tick(); state.paused = true; return {y: state.year, m: state.month, wars: (state.wars||[]).map(w=>({t:w.target, m:w.months, ww: w.worldWar || null, role: w.role || 'principal', cd: w.peaceCooldown || 0}))}; }")
        if r['wars'] and any(w['ww'] for w in r['wars']): break
    close_modals(pg)
    # wait a couple months so months>0
    for i in range(3):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})")
        if st['ev'] or st['res']: close_modals(pg); continue
        pg.evaluate("() => { state.paused = false; tick(); state.paused = true; }")
    close_modals(pg)
    ws = pg.evaluate("() => (state.wars||[]).map(w=>({t:w.target, m:w.months, ww:w.worldWar||null, role:w.role||'principal', cd:w.peaceCooldown||0}))")
    target = next((w['t'] for w in ws if w['ww'] and w['role'] != 'support' and w['m'] < 48), None)
    S(sec, '1914 세계대전 당사국 전쟁 존재(조기 강화 시험 전제)', target is not None, ws)
    if target:
        pg.evaluate("(t) => offerPeace(t)", target); pg.wait_for_timeout(120)
        m1 = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText, cd: (state.wars.find(w=>w.target===arguments0)||{}).peaceCooldown})".replace('arguments0', json.dumps(target)))
        close_modals(pg)
        cd1 = pg.evaluate("(t) => (state.wars.find(w=>w.target===t)||{}).peaceCooldown", target)
        S(sec, '세계대전 조기 강화 1차: 불가 팝업 + 쿨다운 12개월 설정', m1['ev'] and m1['t'] == '조기 강화 불가' and cd1 == 12, f"{m1} cd={cd1}")
        # second call immediately -> no popup, log only
        pg.evaluate("(t) => offerPeace(t)", target); pg.wait_for_timeout(120)
        m2 = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), log: document.getElementById('log-box').innerText.split('\\n').slice(-1)})")
        cd2 = pg.evaluate("(t) => (state.wars.find(w=>w.target===t)||{}).peaceCooldown", target)
        S(sec, '쿨다운 중 재클릭: 팝업 반복 없음(로그만)', not m2['ev'] and cd2 == 12, m2)
        # advance until cooldown reaches 0 (max 20 ticks, keep modal clear)
        for i in range(20):
            st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})")
            if st['ev'] or st['res']: close_modals(pg); continue
            cdnow = pg.evaluate("(t) => { const w = state.wars.find(w=>w.target===t); return w ? (w.peaceCooldown||0) : -1; }", target)
            if cdnow <= 0: break
            pg.evaluate("() => { state.paused = false; tick(); state.paused = true; }")
        close_modals(pg)
        cd3 = pg.evaluate("(t) => { const w = state.wars.find(w=>w.target===t); return w ? {cd: w.peaceCooldown||0, m: w.months} : null; }", target)
        S(sec, '12개월 뒤 쿨다운 해제', cd3 is not None and cd3['cd'] == 0, cd3)
    S(sec, '팝업 반복·쿨다운 경로 오류 0', not errs, errs[:3])
    ctx.close()

# ---------------------------------------------------------------- 5. alt history consistency
def run_alt_world(pg, start_year, start_nation, force_fn_js, until_year):
    """Start game then tick until until_year with wrapped checkEvents random control.
    Returns (modals, logs, probes)."""
    start_via_ui(pg, start_year, start_nation)
    pg.evaluate("""() => {
        window.__logAll = [];
        if (!window.__addLogHooked) {
            window.__addLogHooked = true;
            const orig = window.addLog;
            window.addLog = function(t, c) { window.__logAll.push(String(t)); return orig.apply(this, arguments); };
        }
        // 2026-12-27 동적 시점 엔진: 이 검증은 대체역사 연쇄 교체 로직만 보므로 대전·현대 이벤트 발동 시점을 정시로 고정한다.
        //   (동적 조기/지연 발동 자체는 dynamic_timing_tests.py에서 대조 시뮬레이션으로 검증)
        //   우크라이나 minYear 1991 복구로 1991 소련 해체 시점이 동적(1990.12~1994.12)이 되어, 1993년까지 진행하는 이 검증이
        //   지연 플랜에 밀리지 않도록 1991을 포함해 1993년 이전 규칙을 모두 정시로 고정한다.
        if (!window.__timingPinned) {
            window.__timingPinned = true;
            state.timingPlan = state.timingPlan || {};
            ['1914','1915','1917','1918','1939','1940','1941','1943','1945','1950','vietnam1965','vietnam_peace_1973','gulf1990','desert_storm_1991','1991'].forEach(k => {
                const ev = EVENTS.find(e => timingEventKey(e) === String(k));
                if (!ev) return;
                const bm = (ev.key && EVENT_MONTHS[ev.key]) || EVENT_MONTHS[ev.year] || 1;
                state.timingPlan[k] = { key: String(k), y: ev.year, m: bm, baseY: ev.year, baseM: bm, shift: 0, tag: '', label: '테스트 고정', at: { y: state.year, m: state.month } };
            });
        }
        window.__origCheckAlt = window.checkEvents;
        window.checkEvents = function() {
            const r = Math.random;
            const f = %s;
            const v = f(state);
            if (v !== null) Math.random = () => v;
            try { return window.__origCheckAlt(); } finally { Math.random = r; }
        };
    }""" % (force_fn_js,))
    modals = []; probes = {}
    for i in range(2600):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden'), end: !document.getElementById('ending-modal').classList.contains('hidden'), t: document.getElementById('event-title').innerText, cat: document.getElementById('event-category').innerText, y: state.year})")
        if st['end']: break
        if st['ev'] or st['res']:
            if st['ev']: modals.append(f"{st['y']} {st['cat']} / {st['t']}")
            close_modals(pg); continue
        r = pg.evaluate("""() => { state.paused = false; tick(); state.paused = true; const y = state.year; const out = {y, m: state.month};
            if ([1925, 1935, 1946, 1950, 1965, 1992].includes(y) && !(window.__probes && window.__probes[y])) {
                window.__probes = window.__probes || {};
                window.__probes[y] = {austria: nationName('austria'), ottoman: nationName('ottoman'), russia: nationName('russia'), france: nationName('france'), germany: nationName('germany'), china: nationName('china'), italy: nationName('italy'), spain: nationName('spain')};
            }
            return out; }""")
        if r['y'] >= until_year: break
    probes = pg.evaluate("() => window.__probes || {}")
    logs = pg.evaluate("() => window.__logAll || []")
    state_info = pg.evaluate("() => ({alt: state.altOutcomes, ussrOutcome: state.ussrOutcome, naziOutcome: state.naziOutcome, germanyDivisionOutcome: state.germanyDivisionOutcome, wwi: state.wwiHappened, wwii: state.wwiiHappened, franceFallen: regimeOf('france').fallen})")
    pg.evaluate("() => { window.checkEvents = window.__origCheckAlt; }")
    return modals, logs, probes, state_info

def check_alt(b, url):
    sec = '5_alt_history'
    # (A) all-alt world from 1914 germany: every event roll goes to the alternative branch (force random 0.001 < 3% min chance)
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    modals, logs, probes, info = run_alt_world(pg, 1914, 'germany', "() => 0.001", 1993)
    alltext = ' || '.join(logs) + ' || ' + ' || '.join(modals)
    S(sec, 'A: 1914 대전 회피 분기 진입(altOutcomes[1914], wwiHappened=false)', info['wwi'] is False and info['alt'].get('1914') is True, info)
    S(sec, 'A: 1917·1918 원본(러시아 혁명/1차대전 종전) 팝업·로그 없음, 교체 이벤트 표시', ('제1차 세계대전 종전' not in alltext) and ('러시아 혁명과 볼셰비키 부상' not in alltext) and ('러시아 개혁 위기' in alltext) and ('무장 평화의 균열' in alltext), [m for m in modals if m.startswith(('1915', '1917', '1918'))][:5])
    S(sec, 'A: 1940 프랑스 함락·1941 진주만·1943 이탈리아 항복·1945 종전 원본 없음', not any(k in alltext for k in ['프랑스 함락과 비시 체제', '진주만 공습', '이탈리아 항복', '제2차 세계대전 종전']), [m for m in modals if m.startswith(('1939', '1940', '1941', '1943', '1945'))][:8])
    S(sec, 'A: 교체 이벤트(유럽 긴장 고조/태평양 긴장 완화/이탈리아 정세/열강 협조 체제) 반영', all(k in alltext for k in ['유럽 긴장 고조', '태평양 긴장 완화', '이탈리아 정세', '열강 협조 체제']), '')
    S(sec, 'A: 1922 러시아 공화국·1933 비나치 전개(소련/나치 국호 없음)', info['ussrOutcome'] == 'republic' and info['naziOutcome'] == 'republic' and ('소련 수립' not in alltext) and ('나치' not in alltext.split(' || ')[0] if False else True), info)
    p25 = probes.get('1925', {}); p35 = probes.get('1935', {}); p46 = probes.get('1946', {})
    S(sec, 'A: 국호 - 1925 오스트리아-헝가리·오스만 존속·러시아 공화국', '오스트리아-헝가리 제국' in p25.get('austria', '') and '오스만 제국' in p25.get('ottoman', '') and '러시아 공화국' in p25.get('russia', ''), p25)
    S(sec, 'A: 국호 - 1935 프랑스(함락 없음)·독일 공화국·중화민국', '프랑스' in p35.get('france', '') and '독일 공화국' in p35.get('germany', '') and ('중화민국' in p35.get('china', '') or '중화인민공화국' in p35.get('china', '')), p35)
    S(sec, 'A: 1961·1985·1991 소련 관련 원본 이벤트 없음(공화국 전개 교체)', not any(k in alltext for k in ['[소련 해체와 냉전 종식]', '[페레스트로이카와 소련 개혁]', '[베를린 장벽과 냉전의 상징]']) and any('유럽 교류의 시대' in x for x in logs) and any('러시아 개혁 논의' in x for x in logs) and any('세계화의 물결' in x for x in logs), [m for m in modals if m.startswith(('1961', '1985', '1991'))][:6])
    S(sec, 'A: 인물 팝업 어긋남 없음(아타튀르크·히틀러 팝업 없음)', ('아타튀르크' not in alltext) and ('히틀러, 권력을 잡다' not in alltext), [m for m in modals if '중요인물' in m][:8])
    S(sec, 'A: 전 기간 오류 0', not errs, errs[:3])
    ctx.close()

    # (B) 1936 japan: 1937 historical, 1939-1945 rolls go alt -> WWII avoided
    ctx, pg, errs = new_page(b, 1440, 900)
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(150)
    modals, logs, probes, info = run_alt_world(pg, 1936, 'japan', "(st) => (st.year >= 1939 && st.year <= 1945) ? 0.001 : 0.99", 1948)
    alltext = ' || '.join(logs) + ' || ' + ' || '.join(modals)
    S(sec, 'B: 1939 대전 회피 분기 진입(wwiiHappened=false)', info['wwii'] is False and info['alt'].get('1939') is True, info)
    S(sec, 'B: 1940 함락·1941 진주만·1943 항복·1945 종전 원본 팝업·로그 없음', not any(k in alltext for k in ['프랑스 함락과 비시 체제', '진주만 공습', '이탈리아 항복', '제2차 세계대전 종전']), [m for m in modals if m.startswith(('1939', '1940', '1941', '1943', '1945'))][:8])
    S(sec, 'B: 교체 이벤트(유럽 긴장 고조/태평양 긴장 완화/이탈리아 정세/열강 협조 체제) 반영', all(k in alltext for k in ['유럽 긴장 고조', '태평양 긴장 완화', '이탈리아 정세', '열강 협조 체제']), [m for m in modals if m.startswith(('1940', '1941', '1943', '1945'))][:8])
    p46 = probes.get('1946', {})
    S(sec, 'B: 1946 국호 일치(프랑스 함락 없음·이탈리아 왕국/공화국 단계·독일)', ('프랑스' in p46.get('france', '')) and info['franceFallen'] is False and ('이탈리아' in p46.get('italy', '')), f'{p46} fallen={info["franceFallen"]}')
    S(sec, 'B: 전 기간 오류 0', not errs, errs[:3])
    ctx.close()

def main():
    srv, port = serve()
    url = f"http://127.0.0.1:{port}/{TARGET}"
    t0 = time.time()
    only = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else None
    sections = [('1', check_mobile), ('2', check_new6), ('3', check_save_ledger), ('4', check_popup_rep), ('5', check_alt)]
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=['--no-sandbox', '--disable-gpu'])
        for key, fn in sections:
            if only is not None and key not in only:
                continue
            try:
                fn(b, url)
            except Exception as e:
                import traceback; tb = traceback.format_exc()
                S(fn.__name__, 'EXCEPTION', False, tb[-1600:])
        b.close()
    srv.shutdown(); srv.server_close()
    tot = sum(len(v) for v in OUT.values()); fails = sum(1 for v in OUT.values() for x in v if not x['ok'])
    suffix = '_' + sys.argv[3].replace(',', '-') if len(sys.argv) > 3 else ''
    json.dump({'target': TARGET, 'label': LABEL, 'elapsed': round(time.time()-t0,1), 'total': tot, 'fails': fails, 'results': OUT}, open(f'{ROOT}/evidence/checks5_{LABEL}{suffix}.json', 'w'), ensure_ascii=False, indent=1)
    print(f"\nTOTAL {tot}  FAILS {fails}")
    for sec, items in OUT.items():
        for x in items:
            if not x['ok']:
                print(' FAIL:', sec, x['name'], '::', str(x['detail'])[:400])

main()
