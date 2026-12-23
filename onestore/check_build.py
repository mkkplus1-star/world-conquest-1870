#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어 빌드 검증 — 로컬/라이브 공용 (《세계대전 : 슈퍼파워 1870》).

확인 항목
 1) __ONESTORE_BUILD__ 플래그 · one-bridge(모듈) 로드 · 지면 2종 발급 ID · 원스토어 광고 지면 상태
 2) 상·하단 배너 자리 숨김, 지면 발급 후 응원 바 노출(브리지 늦은 로드 대비) · 지면 없으면 숨김
 3) 외부 광고(애드센스·애드핏) 네트워크 요청 0건, 콘솔 에러·pageerror 0건, 광고 SDK 호스트 접속
 4) 리워드: 시청 완료 즉시 완료 / 중도 이탈 미지급 / 지면 없으면 요청 안 함 (가짜 브리지)
 5) 전면광고: 연대 마일스톤(1900·1945·1991)에만 · 420초(7분) 쿨다운 · 하루 2회 상한 · 실패 무영향
 6) 게임 진행: 시작 → 한 달 진행 → 지도/맵 컨트롤 정상
사용: python3 onestore/check_build.py <URL> <출력PNG접두>
"""
import asyncio
import json
import os
import re
import sys
from urllib.parse import urlparse

from playwright.async_api import async_playwright

CHROME = os.environ.get("CHROME", "/workspace/.chromelibs/chrome-wrap.sh")
LAUNCH = {"args": ["--no-sandbox", "--disable-gpu"]}
if not os.path.exists(CHROME):
    CHROME = None

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/onestore/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/workspace/work/world-conquest-1870/onestore/evidence/check"

AD_HOSTS = re.compile(r"(googlesyndication|doubleclick|googleadservices|pagead2|adsbygoogle|daumcdn|adfit)", re.I)

# 2026-12-21 ONEconsole 인앱 광고 발급 상용 ID (전면·리워드)
REAL_PLACEMENTS = {"support": "xP3FY-ZXJS-DL3Z-2Z4U", "interstitial": "xPZVQ-A2V4-BQU6-TN3M"}


async def main():
    console, errors, ad_requests, hosts, page_errors = [], [], [], set(), []

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, **LAUNCH)
        page = await browser.new_page(viewport={"width": 430, "height": 932})

        page.on("console", lambda m: console.append(f"{m.type}: {m.text}"))
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        def on_request(req):
            hosts.add(urlparse(req.url).netloc)
            if AD_HOSTS.search(req.url):
                ad_requests.append(req.url)

        page.on("request", on_request)

        await page.goto(URL, wait_until="load", timeout=60000)
        await page.wait_for_timeout(4500)

        boot = await page.evaluate(
            """() => {
                const vis = (el) => { if (!el) return null; const s = getComputedStyle(el); const r = el.getBoundingClientRect(); return !(s.display === 'none' || s.visibility === 'hidden') && r.width > 0 && r.height > 0; };
                const ads = window.__ONESTORE_ADS__ || null;
                return {
                    title: document.title,
                    buildFlag: !!window.__ONESTORE_BUILD__,
                    bridge: ads ? { placements: ads.placements, methods: ['isSupported','showRewarded','showInterstitial','getRewardStatus'].filter(k => typeof ads[k] === 'function') } : null,
                    bridgeScript: !!document.querySelector('script[src="./one-bridge.js"]'),
                    limited: (typeof AdBridge !== 'undefined' && typeof AdBridge.isLimited === 'function') ? AdBridge.isLimited() : null,
                    adTopVisible: vis(document.getElementById('ad-top')),
                    adBottomVisible: vis(document.getElementById('ad-bottom')),
                    supportBarVisible: vis(document.getElementById('support-bar')),
                    supportBtnText: (document.getElementById('btn-support-ad') || {}).textContent || null,
                    robots: (document.querySelector('meta[name=robots]') || {}).content || null,
                    canonical: (document.querySelector('link[rel=canonical]') || {}).href || null,
                    manifestLink: !!document.querySelector('link[rel=manifest]'),
                    adStringsInDom: (document.documentElement.innerHTML.match(/adsbygoogle|pagead2\\.googlesyndication|daumcdn/gi) || []).length,
                    resourceHosts: [...new Set(performance.getEntriesByType('resource').map(e => { try { return new URL(e.name).host; } catch (x) { return ''; } }))],
                };
            }"""
        )
        await page.screenshot(path=OUT + "-boot.png")

        # 게임 시작 (1870 · 독일)
        started = {}
        try:
            await page.evaluate("""() => { [...document.querySelectorAll('#scenario-grid button')].find(x => x.innerText.trim().startsWith('1870')).click(); }""")
            await page.wait_for_timeout(100)
            await page.evaluate("""() => { const b=[...document.querySelectorAll('#nation-grid button')].find(x => x.innerText.includes('독일') || x.innerText.includes('🇩🇪')); if (b) b.click(); }""")
            await page.wait_for_timeout(100)
            await page.evaluate("() => startGame()")
            await page.wait_for_timeout(700)
            for _ in range(8):
                st = await page.evaluate("""() => ({ev: !document.getElementById('event-modal').classList.contains('hidden'), res: !document.getElementById('result-modal').classList.contains('hidden')})""")
                if st["ev"]:
                    await page.evaluate("() => { const b=document.querySelector('#event-choices button'); if (b) b.click(); }")
                    await page.wait_for_timeout(120)
                    await page.evaluate("() => { const b=document.querySelector('#event-choices button'); if (b && b.dataset.armed) b.click(); }")
                    await page.wait_for_timeout(160)
                elif st["res"]:
                    await page.evaluate("() => document.getElementById('result-ok').click()")
                    await page.wait_for_timeout(120)
                else:
                    break
            await page.evaluate("() => setSpeed(0)")
            started = await page.evaluate("""() => ({nation: state.nationId, year: state.year, mapNations: document.querySelectorAll('.map-nation').length, mapCtrls: document.querySelectorAll('#map-controls button').length, supportBarVisible: (() => { const el = document.getElementById('support-bar'); if (!el) return null; const s = getComputedStyle(el); return !(s.display === 'none' || s.visibility === 'hidden') && el.getBoundingClientRect().height > 0; })(), supportBtnText: (document.getElementById('btn-support-ad') || {}).textContent || null, supportBtnDisabled: !!(document.getElementById('btn-support-ad') || {}).disabled, limited: (typeof AdBridge !== 'undefined' && typeof AdBridge.isLimited === 'function') ? AdBridge.isLimited() : null})""")
            await page.screenshot(path=OUT + "-game.png")
        except Exception as e:
            started = {"error": str(e)}

        # 가짜 브리지로 리워드·전면 가드 검사
        flow = {}
        try:
            flow = await page.evaluate(
                """async () => {
                    const real = window.__ONESTORE_ADS__;
                    const out = {};
                    // 지면 없음(가짜 브리지): 요청하지 않고 no-placement
                    try {
                        window.__ONESTORE_ADS__ = { placements: { support: '', interstitial: '' }, isSupported: () => true, showRewarded: async () => ({ status: 'rewarded' }), showInterstitial: async () => ({ status: 'shown' }), getRewardStatus: async () => ({ status: 'pending' }) };
                        out.noPlacement = await AdBridge.showRewarded('support');
                        window.__ONESTORE_ADS__ = real;
                    } catch (e) { out.noPlacement = String(e); }
                    // 실발급 지면 ID가 브리지 호출 인자로 그대로 전달되는지
                    try {
                        let gotOpt = null;
                        window.__ONESTORE_ADS__ = { placements: Object.assign({}, real.placements), isSupported: () => true, showRewarded: async (o) => { gotOpt = o; return { status: 'rewarded' }; }, showInterstitial: async () => ({ status: 'shown' }), getRewardStatus: async () => ({ status: 'pending' }) };
                        out.realPlacement = await AdBridge.showRewarded('support');
                        out.realPlacementId = gotOpt && gotOpt.placementId;
                        window.__ONESTORE_ADS__ = real;
                    } catch (e) { out.realPlacement = String(e); }
                    const mk = (status, placements) => ({
                        placements: placements || { support: 'test-support', interstitial: 'test-interstitial' },
                        isSupported: () => true,
                        showRewarded: async () => ({ status: status, reason: status === 'rewarded' ? '' : 'user_canceled' }),
                        showInterstitial: async () => ({ status: 'shown' }),
                        getRewardStatus: async () => ({ status: 'pending' })
                    });
                    try {
                        window.__ONESTORE_ADS__ = mk('rewarded');
                        const t0 = Date.now();
                        out.rewarded = await AdBridge.showRewarded('support');
                        out.ms = Date.now() - t0;
                        window.__ONESTORE_ADS__ = mk('dismissed');
                        out.dismissed = await AdBridge.showRewarded('support');
                        window.__ONESTORE_ADS__ = real;
                    } catch (e) { out.error = String(e); }
                    return out;
                }"""
            )
        except Exception as e:
            flow = {"error": str(e)}

        # 전면광고 타이밍 가드 (연대 마일스톤 1900·1945·1991 · 420초 · 하루 2회 · 실패 무영향)
        ad = {}
        try:
            ad = await page.evaluate(
                """() => {
                    const real = window.__ONESTORE_ADS__;
                    const KEY = 'worldConquest1870Int.v1';
                    const calls = [];
                    const today = (() => { const d = new Date(); return d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate(); })();
                    const setSt = (o) => { try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {} };
                    const clearSt = () => { try { localStorage.removeItem(KEY); } catch (e) {} };
                    const mk = (opt) => {
                        opt = opt || {};
                        return {
                            placements: Object.assign({}, real.placements, opt.placements || { support: 'test-support', interstitial: 'test-interstitial' }),
                            isSupported: () => opt.supported === false ? false : true,
                            showRewarded: async () => ({ status: 'rewarded' }),
                            getRewardStatus: async () => ({ status: 'received' }),
                            showInterstitial: (o) => {
                                calls.push(o);
                                if (opt.fail) return Promise.reject(new Error('sdk fail'));
                                if (opt.throw) throw new Error('sdk throw');
                                return Promise.resolve({ status: 'shown' });
                            }
                        };
                    };
                    const out = { phase: {} };
                    try {
                        // A) 연대 전체 스윕 — 마일스톤 해에만 호출
                        window.__ONESTORE_ADS__ = mk();
                        clearSt();
                        const hits = [];
                        for (let y = 1870; y <= 2030; y++) {
                            setSt({ date: today, count: 0, last: 0, milestoneYear: 0 });
                            const n = calls.length;
                            if (AdBridge.interstitialOnYear(y) === true && calls.length === n + 1) hits.push(y);
                        }
                        out.phase.hits = hits;
                        // 같은 해 중복 요청 금지
                        clearSt();
                        const a = AdBridge.interstitialOnYear(1945);
                        const b = AdBridge.interstitialOnYear(1945);
                        out.phase.sameYearOnce = (a === true && b === false);

                        // 비마일스톤 해(1920·1970·2000)는 호출 금지
                        const blockedHits = [];
                        for (const yb of [1920, 1970, 2000]) {
                            clearSt();
                            const nb = calls.length;
                            const rb = AdBridge.interstitialOnYear(yb);
                            if (rb !== false || calls.length !== nb) blockedHits.push(yb);
                        }
                        out.phase.nonMilestoneBlocked = (blockedHits.length === 0);

                        // B) 420초(7분) 쿨다운 — 420,000ms 미만 차단 / 421,000ms 통과
                        clearSt();
                        setSt({ date: today, count: 0, last: Date.now(), milestoneYear: 0 });
                        out.phase.cooldownBlocks = (AdBridge.interstitialOnYear(1900) === false);
                        setSt({ date: today, count: 0, last: Date.now() - 419000, milestoneYear: 0 });
                        out.phase.before7MinBlocks = (AdBridge.interstitialOnYear(1900) === false);
                        setSt({ date: today, count: 0, last: Date.now() - 421000, milestoneYear: 0 });
                        out.phase.afterCooldown = (AdBridge.interstitialOnYear(1900) === true);

                        // C) 하루 2회 상한
                        clearSt();
                        setSt({ date: today, count: 1, last: 0, milestoneYear: 0 });
                        out.phase.underCapPasses = (AdBridge.interstitialOnYear(1900) === true);
                        clearSt();
                        setSt({ date: today, count: 2, last: 0, milestoneYear: 0 });
                        out.phase.dailyCapBlocks = (AdBridge.interstitialOnYear(1945) === false);

                        // D) 지면 없음 → 요청 안 함
                        window.__ONESTORE_ADS__ = mk({ placements: { support: '', interstitial: '' } });
                        clearSt();
                        const c0 = calls.length;
                        const r0 = AdBridge.interstitialOnYear(1900);
                        out.phase.noPlacementNoCall = (r0 === false && calls.length === c0);

                        // E) SDK 실패·예외 → 게임 진행 영향 없음
                        window.__ONESTORE_ADS__ = mk({ fail: true });
                        clearSt();
                        let threw = false;
                        try { out.phase.failReturnsFalse = (AdBridge.interstitialOnYear(1991) === true); } catch (e) { threw = true; }
                        out.phase.noThrowOnFail = !threw;

                        // F) 실발급 전면 지면 ID가 호출 인자로 그대로 전달되는지
                        window.__ONESTORE_ADS__ = mk({ placements: real.placements });
                        clearSt();
                        const n0 = calls.length;
                        AdBridge.interstitialOnYear(1945);
                        out.phase.realIntId = (calls.length === n0 + 1 && calls[n0].placementId) || null;

                        // G) 이전 버전 저장값 호환 — 옛 마일스톤(1920)·옛 상한 카운트(3)
                        clearSt();
                        setSt({ date: today, count: 0, last: 0, milestoneYear: 1920 });
                        out.phase.oldMilestoneYearOk = (AdBridge.interstitialOnYear(1945) === true);
                        clearSt();
                        setSt({ date: today, count: 3, last: 0, milestoneYear: 0 });
                        out.phase.oldCount3Blocks = (AdBridge.interstitialOnYear(1991) === false);

                        window.__ONESTORE_ADS__ = real;
                    } catch (e) { out.error = String(e); }
                    return out;
                }"""
            )
        except Exception as e:
            ad = {"error": str(e)}

        # 한 달 진행(tick) 확인 — 전면 호출 훅 포함
        tick_ok = {}
        try:
            tick_ok = await page.evaluate(
                """() => {
                    const real = window.__ONESTORE_ADS__;
                    let called = null;
                    window.__ONESTORE_ADS__ = {
                        placements: { support: 'test-support', interstitial: 'test-interstitial' },
                        isSupported: () => true,
                        showRewarded: async () => ({ status: 'rewarded' }),
                        showInterstitial: (o) => { called = o; return Promise.resolve({ status: 'shown' }); },
                        getRewardStatus: async () => ({ status: 'received' })
                    };
                    try { localStorage.removeItem('worldConquest1870Int.v1'); } catch (e) {}
                    state.year = 1899; state.month = 12;
                    state.paused = false; state.modalOpen = false;
                    tick();
                    state.paused = true;
                    const out = { year: state.year, month: state.month, interstitialCalled: called ? called.tag : null };
                    window.__ONESTORE_ADS__ = real;
                    return out;
                }"""
            )
        except Exception as e:
            tick_ok = {"error": str(e)}

        # 페이지 마지막 상태 기준: 지면 없음 → markLimited 시 응원 바 숨김·버튼 비활성 (다른 검사 뒤에 실행)
        limited = {}
        try:
            limited = await page.evaluate(
                """() => {
                    const real = window.__ONESTORE_ADS__ || {};
                    const saved = real.placements;
                    try { real.placements = { support: '', interstitial: '' }; } catch (e) {}
                    AdBridge.markLimited();
                    try { renderSupportBar(); } catch (e) {}
                    const el = document.getElementById('support-bar');
                    const btn = document.getElementById('btn-support-ad');
                    const out = { hidden: !el || getComputedStyle(el).display === 'none', isLimited: AdBridge.isLimited(), btnDisabled: !!(btn && btn.disabled), btnText: btn ? btn.textContent : null };
                    try { real.placements = saved; } catch (e) {}
                    return out;
                }"""
            )
        except Exception as e:
            limited = {"error": str(e)}

        await browser.close()

    console_errors = [c for c in console if c.startswith("error")]
    checks = [
        ("빌드 플래그", boot.get("buildFlag") is True),
        ("one-bridge 스크립트", boot.get("bridgeScript") is True),
        ("원스토어 브리지 노출", bool(boot.get("bridge")) and len(boot["bridge"]["methods"]) == 4),
        ("지면 2종 발급 ID 반영", boot.get("bridge", {}).get("placements") == REAL_PLACEMENTS),
        ("지면 발급 상태(제한 아님)", boot.get("limited") is False),
        ("상단 배너 숨김", boot.get("adTopVisible") is False),
        ("하단 배너 숨김", boot.get("adBottomVisible") is False),
        ("광고 문자열(DOM) 0", boot.get("adStringsInDom") == 0),
        ("광고 호스트 요청 0", len(ad_requests) == 0),
        ("광고 SDK 호스트 접속(h5sdk.onestore.net)", "h5sdk.onestore.net" in (boot.get("resourceHosts") or [])),
        ("noindex,follow", boot.get("robots") == "noindex,follow"),
        ("canonical onestore", "/world-conquest-1870/onestore/" in (boot.get("canonical") or "")),
        ("PWA 매니페스트 제거", boot.get("manifestLink") is False),
        ("게임 시작", started.get("nation") == "germany" and started.get("year") == 1870),
        ("지도 국가·컨트롤 렌더", (started.get("mapNations") or 0) >= 20 and started.get("mapCtrls") == 8),
        ("게임 중 응원 바 노출(지면 발급)", started.get("supportBarVisible") is True and started.get("supportBtnDisabled") is False and "응원 광고 보기" in (started.get("supportBtnText") or "")),
        ("지면 없음 → no-placement", isinstance(flow.get("noPlacement"), dict) and flow["noPlacement"].get("ok") is False and flow["noPlacement"].get("reason") == "no-placement"),
        ("리워드 지면 ID = 발급 support ID", flow.get("realPlacementId") == REAL_PLACEMENTS["support"]),
        ("전면 지면 ID = 발급 interstitial ID", ad.get("phase", {}).get("realIntId") == REAL_PLACEMENTS["interstitial"]),
        ("리워드 완료 즉시 지급", isinstance(flow.get("rewarded"), dict) and flow["rewarded"].get("ok") is True),
        ("리워드 중도 이탈 미지급", isinstance(flow.get("dismissed"), dict) and flow["dismissed"].get("ok") is False and flow["dismissed"].get("reason") == "dismissed"),
        ("전면 마일스톤 [1900,1945,1991]", ad.get("phase", {}).get("hits") == [1900, 1945, 1991]),
        ("비마일스톤 해(1920·1970·2000) 차단", ad.get("phase", {}).get("nonMilestoneBlocked") is True),
        ("같은 해 1회만", ad.get("phase", {}).get("sameYearOnce") is True),
        ("420초(7분) 쿨다운(419초 차단·421초 통과)", ad.get("phase", {}).get("cooldownBlocks") is True and ad.get("phase", {}).get("before7MinBlocks") is True and ad.get("phase", {}).get("afterCooldown") is True),
        ("하루 2회 상한(1회는 통과·2회에서 차단)", ad.get("phase", {}).get("underCapPasses") is True and ad.get("phase", {}).get("dailyCapBlocks") is True),
        ("이전 저장값 호환(옛 마일스톤 1920·옛 카운트 3)", ad.get("phase", {}).get("oldMilestoneYearOk") is True and ad.get("phase", {}).get("oldCount3Blocks") is True),
        ("지면 없으면 전면 미요청", ad.get("phase", {}).get("noPlacementNoCall") is True),
        ("SDK 실패 무영향", ad.get("phase", {}).get("failReturnsFalse") is True and ad.get("phase", {}).get("noThrowOnFail") is True),
        ("tick 연 전환 시 전면 호출", tick_ok.get("year") == 1900 and tick_ok.get("interstitialCalled") == "year1900"),
        ("지면 없으면 응원 바 숨김·버튼 비활성", limited.get("hidden") is True and limited.get("isLimited") is True and limited.get("btnDisabled") is True),
        ("콘솔 에러 0건", len(console_errors) == 0),
        ("pageerror 0건", len(page_errors) == 0),
    ]
    for name, ok in checks:
        print(("OK   " if ok else "FAIL ") + name)
    passed = sum(1 for _, ok in checks if ok)
    print("RESULT %d/%d" % (passed, len(checks)))
    print(json.dumps({
        "boot": boot, "started": started, "flow": flow, "ad": ad, "tick": tick_ok, "limited": limited,
        "ad_requests": ad_requests, "console_errors": console_errors, "pageerrors": page_errors,
        "console_tail": console[-10:],
    }, ensure_ascii=False, indent=1)[:6000])
    sys.exit(0 if passed == len(checks) else 1)


asyncio.run(main())
