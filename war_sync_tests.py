#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""외교 탭 종전 즉시 반영 회귀 테스트 — 종전(조약·합병·이벤트)·자동 종전 직후 월 틱 없이 전쟁 상태/외교 탭이 갱신되는지 확인."""
import sys, os, json, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

CHROME = "/workspace/.chromelibs/chrome-wrap.sh"
ROOT = "/workspace/work/world-conquest-1870"
TARGET = sys.argv[1] if len(sys.argv) > 1 else "index.html"
LABEL = sys.argv[2] if len(sys.argv) > 2 else "war_sync"
RESULTS = []


def rec(section, name, ok, detail=''):
    RESULTS.append({'section': section, 'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})
    print(('PASS' if ok else 'FAIL'), f'[{section}] {name}', (':: ' + str(detail)[:300]) if detail else '', flush=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    h = functools.partial(Quiet, directory=ROOT)

    class Reuse(socketserver.TCPServer):
        allow_reuse_address = True
    srv = Reuse(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def new_page(b, w=1280, h=900):
    ctx = b.new_context(viewport={'width': w, 'height': h})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
    pg.add_init_script("window.setInterval = function(){ return 0; };")
    return ctx, pg, errs


def boot(b, port):
    """1870 북독일연방으로 시작 → 프롤로그/결과 팝업 닫기 → 외교 탭 열기."""
    ctx, pg, errs = new_page(b)
    pg.goto(f"http://127.0.0.1:{port}/{TARGET}", wait_until="load")
    pg.wait_for_timeout(200)
    pg.evaluate("() => { [...document.querySelectorAll('#scenario-grid button')].find(x=>x.innerText.startsWith('1870')).click(); }")
    pg.wait_for_timeout(50)
    pg.evaluate("() => { [...document.querySelectorAll('#nation-grid button')].find(x=>x.innerText.includes('독일')).click(); }")
    pg.wait_for_timeout(50)
    pg.evaluate("() => startGame()")
    pg.wait_for_timeout(150)
    close_popups(pg)
    pg.evaluate("() => switchTab('diplomacy')")
    pg.wait_for_timeout(60)
    return ctx, pg, errs


def close_result(pg):
    for _ in range(12):
        vis = pg.evaluate("() => !document.getElementById('result-modal').classList.contains('hidden')")
        if not vis:
            return
        try:
            pg.wait_for_timeout(680)
            pg.locator('#result-ok').click()
            pg.wait_for_timeout(120)
        except Exception:
            return


def click_modal(pg, idx=0):
    """이벤트 모달 선택지 클릭(중요 선택지는 두 번 눌러 확정)."""
    btn = pg.locator('#event-choices button').nth(idx)
    for _ in range(30):
        if btn.count() and btn.is_enabled():
            break
        pg.wait_for_timeout(120)
    pg.wait_for_timeout(650)  # 오클릭 방지 가드
    btn.click()
    pg.wait_for_timeout(80)
    armed = pg.evaluate("(i) => { const b=document.querySelectorAll('#event-choices button')[i]; return b ? !!b.dataset.armed : false; }", idx)
    if armed or not pg.evaluate("() => document.getElementById('event-modal').classList.contains('hidden')"):
        pg.wait_for_timeout(80)
        btn.click()
    pg.wait_for_timeout(80)


def close_popups(pg):
    for _ in range(30):
        st = pg.evaluate("() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})")
        if st['ev']:
            try:
                click_modal(pg, 0)
            except Exception:
                return
        elif st['res']:
            close_result(pg)
        else:
            return


DECLARE = """() => {
  state.pp = 300; state.treasury = 8000; state.warSupport = 85; state.stability = 85;
  state.relations.france = -60; state.relations.uk = -60; state.relations.russia = -60;
  ['france', 'uk', 'russia'].forEach(id => { if (state.world[id]) state.world[id].truceUntil = 0; });
  Math.random = () => 0.001;
  executeDeclareWar('france');
}"""


def state_snapshot(pg):
    return pg.evaluate("""() => ({
        wars: (state.wars || []).map(w => w.target + ':' + (w.role || 'principal')),
        aiWars: (state.aiWars || []).length,
        inWar: state.inWar,
        eventWar: !!state.eventWar,
        banner: !!document.querySelector('#panel-diplomacy .war-banner'),
        peace: (document.querySelector('#panel-diplomacy .peace-banner') || {}).innerText || '',
        badge: document.getElementById('ui-war-status').innerText,
        arrows: document.querySelectorAll('#world-map .war-arrow').length
    })""")


def main():
    srv, port = serve()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu"])

        # ---------- 정적 확인 ----------
        html = open(os.path.join(ROOT, TARGET), encoding='utf-8').read()
        rec('static', 'syncWarFlags / warDisplaySignature 정의', 'function syncWarFlags()' in html and 'function warDisplaySignature()' in html)
        rec('static', 'endWar → syncWarFlags 호출', 'syncWarFlags();\n    state.warSupport = Math.min(100, state.warSupport + 6);' in html)
        rec('static', 'renderDiplomacy 첫 줄 syncWarFlags', 'function renderDiplomacy() {\n    syncWarFlags();' in html)
        rec('static', 'updateUI → syncWarFlags + 전쟁 편성 변경 시 renderDiplomacy', 'function updateUI() {\n    if (state.nation) syncWarFlags();' in html and 'renderDiplomacy();\n}\n\nrenderScenarioGrid();' in html)
        rec('static', 'switchTab → 연 탭 재렌더', "if (t === 'diplomacy') renderDiplomacy();" in html)

        # ---------- A. 조약(집단 정전) 직후 즉시 ----------
        ctx, pg, errs = boot(b, port)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        pg.wait_for_timeout(80)
        s0 = state_snapshot(pg)
        rec('A-peace', '선전포고 직후 전쟁 편성(본국 1 + 지원 참전 2)·전쟁 배너', len(s0['wars']) >= 1 and 'france:principal' in s0['wars'] and s0['inWar'] is True and s0['banner'] is True, s0)
        # 같은 JS 실행 안에서 평화 조약(집단 정전) 적용 → 0ms 뒤 DOM 확인
        out = pg.evaluate("""() => {
            const w = state.wars.find(x => x.target === 'france');
            Math.random = () => 0.001;
            const t0 = performance.now();
            applyCollectivePeace(w, { label: '집단 정전', reparations: 0, returnCities: false, truceYears: 10, collective: true });
            const dt = performance.now() - t0;
            return { dt, wars: state.wars.length, inWar: state.inWar, banner: !!document.querySelector('#panel-diplomacy .war-banner'),
                     peace: (document.querySelector('#panel-diplomacy .peace-banner') || {}).innerText || '',
                     badge: document.getElementById('ui-war-status').innerText,
                     arrows: document.querySelectorAll('#world-map .war-arrow').length,
                     text: document.getElementById('panel-diplomacy').innerText.slice(0, 60) };
        }""")
        rec('A-peace', '집단 정전 즉시(같은 프레임·틱 없이) wars 0 · inWar false', out['wars'] == 0 and out['inWar'] is False, out)
        rec('A-peace', '외교 탭 전쟁 배너 사라지고 평화 배너', out['banner'] is False and '현재 전쟁 중인 국가가 없습니다' in out['peace'], out.get('peace'))
        rec('A-peace', '상단 배지 평시 상태 · 지도 전쟁 화살표 0', out['badge'] == '평시 상태' and out['arrows'] == 0, f"{out['badge']} arrows={out['arrows']}")
        rec('A-peace', '갱신 소요 0ms대(같은 프레임)', out['dt'] < 500, f"dt={out['dt']:.1f}ms")
        # 실제 모달 클릭 흐름(평화협정 제안 → 집단 정전 수락)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        pg.evaluate("() => { Math.random = () => 0.001; offerPeace('france'); }")
        pg.wait_for_timeout(800)
        titles = pg.evaluate("() => [...document.querySelectorAll('#event-choices button')].map(x => x.innerText.split(String.fromCharCode(10))[0])")
        has_collective = any('집단 정전' in t for t in titles)
        rec('A-peace', '평화협정 제안 모달에 집단 정전 선택지', has_collective, titles[:4])
        if has_collective:
            cidx = next(i for i, t in enumerate(titles) if '집단 정전' in t)
            click_modal(pg, cidx)
            pg.wait_for_timeout(100)
            s1 = state_snapshot(pg)
            rec('A-peace', '평화 버튼 클릭 직후(월 틱 없이) 외교 탭 전쟁 표시 소멸', s1['wars'] == [] and s1['inWar'] is False and s1['banner'] is False and '전쟁 중인 국가가 없습니다' in s1['peace'], s1)
        rec('A-peace', '오류 0', not errs, errs[:3])
        ctx.close()

        # ---------- B. 합병(항복 처리) 직후 즉시 ----------
        ctx, pg, errs = boot(b, port)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        pg.evaluate("() => { const w = state.wars.find(x => x.target === 'france'); w.progress = 100; w.pending = true; showWarResolution(w); }")
        pg.wait_for_timeout(900)
        mtitle = pg.evaluate("() => document.getElementById('event-title').innerText")
        rec('B-annex', '전쟁 승리(항복) 모달 열림', '항복' in mtitle, mtitle)
        click_modal(pg, 0)  # 완전 합병한다
        pg.wait_for_timeout(120)
        s2 = state_snapshot(pg)
        rec('B-annex', '합병 확정 직후(월 틱 없이) wars 0 · inWar false · 배너 소멸', s2['wars'] == [] and s2['inWar'] is False and s2['banner'] is False and s2['badge'] == '평시 상태', s2)
        annex = pg.evaluate("() => ({status: state.world.france.status, owner: state.world.france.owner})")
        rec('B-annex', '프랑스 합병 상태 반영', annex['status'] == 'annexed' and annex['owner'] == 'player', annex)
        rec('B-annex', '오류 0', not errs, errs[:3])
        ctx.close()

        # ---------- C. 이벤트 종전(endAllWars) 직후 즉시 ----------
        ctx, pg, errs = boot(b, port)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        # 이벤트 선택지 적용 경로 그대로(applyEffect + 모달 후처리 렌더)를 한 실행 안에서
        out = pg.evaluate("""() => {
            state.eventWar = true;
            const t0 = performance.now();
            applyEffect({ endAllWars: true, truceYears: 12 });
            renderFocus(); renderIndustry(); renderDiplomacy(); renderIntel(); updateUI();
            const dt = performance.now() - t0;
            return { dt, wars: state.wars.length, inWar: state.inWar, eventWar: !!state.eventWar,
                     banner: !!document.querySelector('#panel-diplomacy .war-banner'),
                     peace: (document.querySelector('#panel-diplomacy .peace-banner') || {}).innerText || '',
                     badge: document.getElementById('ui-war-status').innerText };
        }""")
        rec('C-event', '종전 이벤트 적용 즉시 wars 0 · inWar false · eventWar false', out['wars'] == 0 and out['inWar'] is False and out['eventWar'] is False, out)
        rec('C-event', '외교 탭 배너 소멸 · 상단 배지 평시', out['banner'] is False and '현재 전쟁 중인 국가가 없습니다' in out['peace'] and out['badge'] == '평시 상태', out)
        rec('C-event', '갱신 소요 0ms대', out['dt'] < 500, f"dt={out['dt']:.1f}ms")
        # 실제 모달 흐름: 종전 선택지 eff {endAllWars:true}를 가진 팝업을 클릭
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        pg.evaluate("""() => showModal('세계사 이벤트', '1945년', '제2차 세계대전 종전 · 핵시대의 개막', '종전 이벤트 흐름 확인', [{ text: '종전하고 비동맹 자주 노선을 걷는다', eff: { endAllWars: true, truceYears: 12, tension: -12 } }], { force: true })""")
        pg.wait_for_timeout(800)
        click_modal(pg, 0)
        pg.wait_for_timeout(100)
        s3 = state_snapshot(pg)
        rec('C-event', '종전 이벤트 선택지 클릭 직후(월 틱 없이) 외교 탭 정리', s3['wars'] == [] and s3['inWar'] is False and s3['banner'] is False, s3)
        rec('C-event', '오류 0', not errs, errs[:3])
        ctx.close()

        # ---------- D. 월 틱 자동 종전 경로: updateUI만 불려도 외교 탭 갱신 ----------
        ctx, pg, errs = boot(b, port)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        # (1) 합병·점령으로 사라진 상대 정리: processWars → endWar → updateUI (renderDiplomacy 직접 호출 없음)
        out = pg.evaluate("""() => {
            Math.random = () => 0.999;
            state.wars = []; state.aiWars = [];
            const w = startPlayerWar('france', false, { forceEventWar: true });
            renderDiplomacy();
            const before = { wars: state.wars.length, banner: !!document.querySelector('#panel-diplomacy .war-banner'), inWar: state.inWar };
            state.world.france.status = 'annexed'; state.world.france.owner = 'player';
            processWars(); updateUI();
            return { before, wars: state.wars.length, inWar: state.inWar, banner: !!document.querySelector('#panel-diplomacy .war-banner'),
                     peace: (document.querySelector('#panel-diplomacy .peace-banner') || {}).innerText || '', badge: document.getElementById('ui-war-status').innerText };
        }""")
        rec('D-tick', '유령 전쟁 정리 후 updateUI만으로 외교 탭 배너 소멸(inWar false)', out['before']['wars'] == 1 and out['before']['banner'] is True and out['wars'] == 0 and out['inWar'] is False and out['banner'] is False and out['badge'] == '평시 상태', out)
        ctx.close()

        ctx, pg, errs = boot(b, port)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        # (2) 진영전 장기전 종전(endFactionWar) → updateUI (월 틱 유지보수가 부르는 경로)
        out = pg.evaluate("""() => {
            Math.random = () => 0.999;
            state.factionWars = [{ a: 'axis', b: 'allies', sinceYear: state.year, sinceMonth: state.month, months: 59, worldWar: 'wwi' }];
            processFactionMaintenance();
            updateUI();
            return { wars: state.wars.length, inWar: state.inWar, fw: (state.factionWars || []).length,
                     banner: !!document.querySelector('#panel-diplomacy .war-banner'),
                     peace: (document.querySelector('#panel-diplomacy .peace-banner') || {}).innerText || '',
                     badge: document.getElementById('ui-war-status').innerText, modal: document.getElementById('result-title').innerText };
        }""")
        rec('D-tick', '진영전 집단 휴전(월 유지보수) 직후 updateUI만으로 외교 탭 배너 소멸', out['wars'] == 0 and out['inWar'] is False and out['banner'] is False, out)
        close_result(pg)
        rec('D-tick', '오류 0', not errs, errs[:3])
        ctx.close()

        # ---------- E. syncWarFlags · 표시 조건 ----------
        ctx, pg, errs = boot(b, port)
        out = pg.evaluate("""() => {
            // 낡은 inWar=true인데 실제 전쟁 0 → 렌더가 실제 배열로 정정
            state.wars = []; state.aiWars = []; state.eventWar = false; state.inWar = true;
            renderDiplomacy();
            const a = { inWar: state.inWar, banner: !!document.querySelector('#panel-diplomacy .war-banner'), peace: document.querySelector('#panel-diplomacy .peace-banner').innerText };
            // eventWar(전시 동원 체제)는 전쟁 배열 없이도 inWar 유지
            state.eventWar = true; renderDiplomacy();
            const b = { inWar: state.inWar };
            state.eventWar = false;
            // 합병된 나라와의 유령 전쟁 정리
            state.world.france.status = 'annexed'; state.world.france.owner = 'player';
            state.wars = [{ target: 'france', progress: 10, months: 3, role: 'principal', defensive: false }];
            const removed = (typeof syncWarFlags === 'function') ? syncWarFlags() : null;
            const c = { removed, wars: state.wars.length, inWar: state.inWar };
            // AI끼리 전쟁만 있으면 본국은 평시 배너 + '다른 나라 전쟁' 접기
            state.world.france.status = 'independent'; state.world.france.owner = null;
            state.wars = []; state.aiWars = [{ a: 'france', b: 'uk', progress: 0, months: 7, role: 'principal' }];
            updateUI();
            const d = { banner: !!document.querySelector('#panel-diplomacy .war-banner'),
                        peace: (document.querySelector('#panel-diplomacy .peace-banner') || {}).innerText || '',
                        other: [...document.querySelectorAll('#panel-diplomacy details summary')].map(x => x.innerText).filter(t => t.includes('다른 나라')).join('|'),
                        inWar: state.inWar };
            // 타국 전쟁에 끼인 나라는 '타국과 전쟁 중' 칩
            const fr = [...document.querySelectorAll('#panel-diplomacy .nation-card')].find(x => (x.querySelector('.card-title') || {}).innerText && x.querySelector('.card-title').innerText.includes('프랑스'));
            const chip = fr ? fr.querySelector('.chips').innerText : '';
            return { a, b, c, d, chip };
        }""")
        rec('E-sync', '낡은 inWar=true → 실제 배열 기준 false로 정정·평화 배너', out['a']['inWar'] is False and out['a']['banner'] is False and '현재 전쟁 중인 국가가 없습니다' in out['a']['peace'], out['a'])
        rec('E-sync', 'eventWar만 있으면 inWar 유지(전시 동원 체제)', out['b']['inWar'] is True, out['b'])
        rec('E-sync', '합병국과의 유령 전쟁 정리(removed 1 · wars 0 · inWar false)', out['c']['removed'] == 1 and out['c']['wars'] == 0 and out['c']['inWar'] is False, out['c'])
        rec('E-sync', 'AI끼리 전쟁만 → 본국 평시 배너 · "다른 나라 전쟁 1건" 접기', out['d']['banner'] is False and '본국은 전쟁 중인 국가가 없습니다' in out['d']['peace'] and '다른 나라 전쟁 1건' in out['d']['other'] and out['d']['inWar'] is False, out['d'])
        rec('E-sync', '타국끼리 싸우는 나라 카드 = "타국과 전쟁 중" 칩', '타국과 전쟁 중' in out['chip'] and '대영제국' in out['chip'] and '⚔ 전쟁 중:' not in out['chip'], out['chip'])
        # 본국 전쟁 상대 카드 = "전쟁 중" 칩, 종전 후 = 평시
        pg.evaluate("() => { state.aiWars = []; state.pp = 300; state.treasury = 8000; state.warSupport = 85; state.stability = 85; state.relations.france = -60; state.relations.uk = 20; state.relations.russia = 20; Math.random = () => 0.5; executeDeclareWar('france'); }")
        pg.wait_for_timeout(750)
        close_result(pg)
        chips = pg.evaluate("""() => { const fr=[...document.querySelectorAll('#panel-diplomacy .nation-card')].find(x => x.querySelector('.card-title').innerText.includes('프랑스')); return { wars: state.wars.map(w=>w.target+':'+w.role), chip: fr ? fr.querySelector('.chips').innerText : '' }; }""")
        rec('E-sync', '본국 전쟁 중 상대 카드 = "⚔ 전쟁 중: ... (본국)"', '⚔ 전쟁 중' in chips['chip'] and '(본국)' in chips['chip'], chips)
        pg.evaluate("() => { [...state.wars].forEach(w => endWar(w)); updateUI(); }")
        chip2 = pg.evaluate("() => { const fr=[...document.querySelectorAll('#panel-diplomacy .nation-card')].find(x => x.querySelector('.card-title').innerText.includes('프랑스')); return { chip: fr ? fr.querySelector('.chips').innerText : '', banner: !!document.querySelector('#panel-diplomacy .war-banner'), inWar: state.inWar }; }")
        rec('E-sync', '종전 후 같은 카드 = 평시 · 배너 없음', '평시' in chip2['chip'] and '전쟁 중' not in chip2['chip'] and chip2['banner'] is False and chip2['inWar'] is False, chip2)
        rec('E-sync', '오류 0', not errs, errs[:3])
        ctx.close()

        # ---------- F. 탭 전환 재렌더 ----------
        ctx, pg, errs = boot(b, port)
        pg.evaluate(DECLARE)
        pg.wait_for_timeout(750)
        close_result(pg)
        out = pg.evaluate("""() => {
            const before = !!document.querySelector('#panel-diplomacy .war-banner');
            // 상태만 바꾸고 렌더는 하지 않은 채 탭을 옮겼다 돌아온다
            state.wars = []; state.aiWars = []; state.inWar = false;
            const staleBanner = !!document.querySelector('#panel-diplomacy .war-banner');
            switchTab('industry'); switchTab('diplomacy');
            const after = !!document.querySelector('#panel-diplomacy .war-banner');
            const panels = ['industry', 'diplomacy', 'focus', 'intel'].map(t => { switchTab(t); const el = document.getElementById('panel-' + t); return [t, el.innerText.length > 20]; });
            switchTab('diplomacy');
            return { before, staleBanner, after, panels };
        }""")
        rec('F-tab', '탭을 다시 열면 최신 상태로 재그려짐(묻힌 전쟁 배너 제거)', out['before'] is True and out['staleBanner'] is True and out['after'] is False, out)
        rec('F-tab', '4개 탭 전환 모두 패널 재렌더 정상', all(x[1] for x in out['panels']), out['panels'])
        rec('F-tab', '오류 0', not errs, errs[:3])
        ctx.close()

        b.close()
    srv.shutdown()
    srv.server_close()
    out = {'target': TARGET, 'label': LABEL, 'total': len(RESULTS), 'fails': [r for r in RESULTS if not r['ok']], 'results': RESULTS}
    os.makedirs(os.path.join(ROOT, 'evidence'), exist_ok=True)
    with open(os.path.join(ROOT, 'evidence', f'war_sync_tests_{LABEL}.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\nTOTAL {len(RESULTS)}  FAILS {len(out['fails'])}")
    for r in out['fails']:
        print(' FAIL:', r['section'], r['name'], '::', r['detail'])


if __name__ == '__main__':
    main()
