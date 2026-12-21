#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원스토어(ONE store) Web 상품용 실행 페이지 생성 — 《세계대전 : 슈퍼파워 1870》.

- 원본: ../index.html (웹판. 게임 로직·밸런스·문턱·국가 구성은 건드리지 않는다)
- 하는 일:
  1. window.__ONESTORE_BUILD__ = true 를 head 초입에 넣어 광고 어댑터가 원스토어 분기를 타게 한다.
  2. AD_CONFIG.mode 를 'onestore' 로 고정하고 지면 ID 자리(빈 값)를 유지한다.
  3. 외부 광고(구글 애드센스) 로더·배너 렌더를 제거한다(원스토어는 인앱 광고만 허용).
  4. 상단·하단 배너 자리를 숨기고, 지면 ID가 없으면 '개발자 응원' 바를 숨긴다.
  5. 원스토어 브리지(one-bridge.js) 태그를 넣고 PWA(매니페스트·서비스워커) 배선을 뺀다.
  6. 검색 색인 제외(noindex,follow) + canonical 을 실행 URL 로 바꾼다.
- 실행 URL: https://mkkplus1-star.github.io/world-conquest-1870/onestore/
- 전면광고: 연대 마일스톤 1900·1920·1945·1970·2000년 전환 시에만 요청한다.
  180초 쿨다운 · 하루 3회 상한 · 지면 ID 없으면 요청하지 않는다(비차단).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "index.html")
OUT_DIR = HERE

FLAG = (
    '    <meta charset="UTF-8" />\n'
    '    <script>window.__ONESTORE_BUILD__ = true;</script>\n'
)
BRIDGE = (
    "    <!-- 원스토어 Web 상품 전용 브리지 (원스토어 빌드에서만 로드) -->\n"
    '    <script type="module" src="./one-bridge.js"></script>\n'
)

HELPERS = '''    // 원스토어 빌드: 배너 자리 숨김 · 지면 제한 상태
    let adsLimited = false;
    function hideAdArea(id) {
        try {
            const el = document.getElementById(id);
            if (!el) return;
            if (el.classList) el.classList.add('hidden');
            if (el.style) el.style.display = 'none';
        } catch (e) {}
    }
    function hideAllAdAreas() { hideAdArea('ad-top'); hideAdArea('ad-bottom'); }

'''

ONESTORE_ADS = '''    // ---------- 원스토어 H5 Game SDK (리워드) ----------
    function isOnestore() {
        const mode = (AD_CONFIG && AD_CONFIG.mode) || '';
        if (mode === 'onestore') return true;
        if (mode === 'web' || mode === 'toss') return false;
        return !!(window.__ONESTORE_BUILD__ || window.__ONESTORE_ADS__);
    }

    // 지면 ID는 브리지(one-bridge.js)가 주입한 값을 우선 쓰고, 없으면 AD_CONFIG 값을 쓴다.
    function onestorePlacement(type) {
        const b = window.__ONESTORE_ADS__ || {};
        const bridge = b.placements || {};
        const conf = (AD_CONFIG.onestore && AD_CONFIG.onestore.placements) || {};
        const pick = (k) => bridge[k] || conf[k] || '';
        return (type && pick(type)) || '';
    }

    function onestoreHasPlacements() {
        return !!(onestorePlacement('support') || onestorePlacement('interstitial'));
    }

    async function onestoreRewarded(type) {
        const b = window.__ONESTORE_ADS__;
        if (!b || !b.showRewarded) return { ok: false, reason: 'unsupported' };
        if (b.isSupported && !b.isSupported('rewarded')) return { ok: false, reason: 'unsupported' };
        const placementId = onestorePlacement(type);
        if (!placementId) return { ok: false, reason: 'no-placement' };

        // requestId: 광고 요청마다 새로 발급.
        const requestId = 'wc-' + Date.now() + '-' + Math.random().toString(36).slice(2, 10);
        let res;
        try { res = await b.showRewarded({ placementId: placementId, requestId: requestId }); }
        catch (e) { return { ok: false, reason: 'error' }; }
        if (!res || res.status !== 'rewarded') {
            const r = (res && res.reason) || '';
            if (res && res.status === 'dismissed') return { ok: false, reason: 'dismissed' };
            if (r === 'no_fill') return { ok: false, reason: 'no-fill' };
            if (r === 'ad_opt_out' || r === 'platform_not_supported') return { ok: false, reason: 'unsupported' };
            if (r === 'already_showing') return { ok: false, reason: 'error' };
            return { ok: false, reason: 'failed' };
        }

        // 정적 웹 게임이라 SSV 콜백 서버가 없다 — 시청 완료(rewarded) 즉시 완료 처리, 중도 이탈(dismissed)은 미지급.
        gtagEvent('ad_impression', { reward_type: type, env: 'onestore' });
        return { ok: true, reason: 'rewarded' };
    }

    function markLimited() {
        adsLimited = true;
        hideAllAdAreas();
        try {
            if (!document.getElementById('onestore-limited-style')) {
                const st = document.createElement('style');
                st.id = 'onestore-limited-style';
                st.textContent = '#support-bar{display:none!important}';
                document.head.appendChild(st);
            }
        } catch (e) {}
    }
    function isLimited() { return adsLimited; }

    // ---------- 원스토어 전면(인터스티셜) 광고 — 연대 마일스톤 가드 ----------
    //  · 원스토어 빌드 + 전면 지면 ID가 있을 때만 — 웹판은 요청 자체를 하지 않는다
    //  · 마일스톤: 연대 전환 1900 · 1920 · 1945 · 1970 · 2000년 (한 판에 최대 5회, 같은 해는 1회만)
    //  · 180초(3분) 쿨다운 · 로컬 날짜 기준 하루 3회 상한
    //  · SDK 미지원/에러/타임아웃은 게임 진행에 영향이 없다(비차단)
    const INT_GATE = { milestones: [1900, 1920, 1945, 1970, 2000], minGapMs: 180000, dailyCap: 3, key: 'worldConquest1870Int.v1' };
    const intMem = { last: 0, date: '', count: 0, milestoneYear: 0 };   // localStorage가 막힌 웹뷰에서 쓰는 세션 기억

    function intLoad() {
        let raw = null, usable = false;
        try { raw = localStorage.getItem(INT_GATE.key); usable = true; } catch (e) { usable = false; }
        let st = null;
        if (usable && raw) { try { st = JSON.parse(raw); } catch (e) { st = null; } }
        if (!usable) st = intMem;
        if (!st || typeof st !== 'object') st = { last: 0, date: '', count: 0, milestoneYear: 0 };
        return {
            last: Number(st.last) || 0,
            date: typeof st.date === 'string' ? st.date : '',
            count: Number(st.count) || 0,
            milestoneYear: Number(st.milestoneYear) || 0
        };
    }
    function intSave(st) {
        intMem.last = st.last; intMem.date = st.date; intMem.count = st.count; intMem.milestoneYear = st.milestoneYear;
        try { localStorage.setItem(INT_GATE.key, JSON.stringify(st)); } catch (e) {}
    }
    function intDayKey() {
        const d = new Date();
        return d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
    }

    function interstitialCan() {
        try {
            if (!isOnestore()) return false;
            const b = window.__ONESTORE_ADS__;
            if (!b || typeof b.showInterstitial !== 'function') return false;
            if (b.isSupported && !b.isSupported('interstitial')) return false;
            if (!onestorePlacement('interstitial')) return false;
            const st = intLoad();
            if (st.date !== intDayKey()) { st.count = 0; st.date = intDayKey(); intSave(st); }
            if (st.count >= INT_GATE.dailyCap) return false;
            if (Date.now() - st.last < INT_GATE.minGapMs) return false;
            return true;
        } catch (e) { return false; }
    }

    function interstitialShow(tag) {
        try {
            if (!interstitialCan()) return false;
            const st = intLoad();
            const today = intDayKey();
            if (st.date !== today) st.count = 0;
            st.date = today;
            st.last = Date.now();
            st.count += 1;
            intSave(st);   // 요청 전에 기록 — 응답이 없어도 쿨다운·상한이 지켜진다
            const b = window.__ONESTORE_ADS__;
            const p = b.showInterstitial({ placementId: onestorePlacement('interstitial'), tag: tag || 'turn' });
            if (p && typeof p.catch === 'function') p.catch(function () {});
            gtagEvent('ad_impression', { reward_type: 'interstitial', env: 'onestore' });
            return true;
        } catch (e) { return false; }
    }

    // 연대 마일스톤(1900·1920·1945·1970·2000년)에만 요청한다. 같은 해는 한 번만.
    function interstitialOnYear(year) {
        try {
            const y = Math.floor(Number(year));
            if (!isFinite(y)) return false;
            if (INT_GATE.milestones.indexOf(y) < 0) return false;
            const st0 = intLoad();
            if (st0.milestoneYear === y) return false;
            if (!interstitialShow('year' + y)) return false;
            const st = intLoad();
            st.milestoneYear = y;
            intSave(st);
            return true;
        } catch (e) { return false; }
    }

'''

INIT_OLD = """    function init() {
        loadAdSense();
        renderWebBanner('top');
        renderWebBanner('bottom');
    }
"""

INIT_NEW = """    function init() {
        if (isOnestore()) {
            // 원스토어 Web SDK에는 배너 지면이 없다 — 상·하단 배너 자리를 숨긴다.
            hideAllAdAreas();
            // one-bridge.js(ES 모듈)는 이 인라인 스크립트보다 늦게 실행된다 — 잠깐 기다렸다가 지면 유무를 판단한다.
            if (onestoreHasPlacements()) return;
            const t0 = Date.now();
            const check = function () {
                if (onestoreHasPlacements()) {
                    try { renderSupportBar(); } catch (e) {}
                    return;
                }
                if (Date.now() - t0 >= 4000) {
                    markLimited(); // 지면 발급 전: 응원 광고 버튼 숨김
                    try { renderSupportBar(); } catch (e) {}
                    return;
                }
                setTimeout(check, 100);
            };
            check();
            return;
        }
        loadAdSense();
        renderWebBanner('top');
        renderWebBanner('bottom');
    }
"""

SHOW_OLD = """    async function showRewarded(type) {
        gtagEvent('ad_reward_click', { reward_type: type, env: 'web', ad_status: adConfigured() ? 'live' : 'pending' });
        // 승인 전(adsenseClient === '')에는 광고를 부르지 않고 즉시 지급 → 플레이가 막히지 않는다
        if (!adConfigured()) return { ok: true, reason: 'pending' };
        if (AD_CONFIG.h5Rewarded && typeof window.adBreak === 'function') {
            const r = await h5Rewarded(type);
            if (r.ok) { gtagEvent('ad_impression', { reward_type: type, env: 'web' }); return r; }
            if (r.reason === 'frequencyCapped') return r;
        }
        return demoRewarded(type);
    }
"""

SHOW_NEW = """    async function showRewarded(type) {
        const env = isOnestore() ? 'onestore' : 'web';
        const live = env === 'onestore' ? onestoreHasPlacements() : adConfigured();
        gtagEvent('ad_reward_click', { reward_type: type, env: env, ad_status: live ? 'live' : 'pending' });
        if (env === 'onestore') {
            if (!onestoreHasPlacements()) return { ok: false, reason: 'no-placement' };
            return onestoreRewarded(type);
        }
        // 승인 전(adsenseClient === '')에는 광고를 부르지 않고 즉시 지급 → 플레이가 막히지 않는다
        if (!adConfigured()) return { ok: true, reason: 'pending' };
        if (AD_CONFIG.h5Rewarded && typeof window.adBreak === 'function') {
            const r = await h5Rewarded(type);
            if (r.ok) { gtagEvent('ad_impression', { reward_type: type, env: 'web' }); return r; }
            if (r.reason === 'frequencyCapped') return r;
        }
        return demoRewarded(type);
    }
"""

EXTERNAL_AD_FUNCS = {
    "loadAdSense": "원스토어 빌드: 구글 애드센스 스크립트 로드 제거",
    "renderWebBanner": "원스토어 빌드: 웹 배너(애드센스) 렌더 제거",
}


def strip_function_body(src, name, note):
    """`function name(...) { ... }` 의 본문을 빈 스텁으로 바꾼다. 찾지 못하면 None."""
    marker = "function %s(" % name
    i = src.find(marker)
    if i < 0:
        return None
    line_start = src.rfind("\n", 0, i) + 1
    indent = src[line_start:i]
    j = src.find("{", i)
    depth = 0
    k = j
    quote = None
    while k < len(src):
        c = src[k]
        if quote:
            if c == "\\":
                k += 2
                continue
            if c == quote:
                quote = None
            k += 1
            continue
        if c in "\"'`":
            quote = c
        elif c == "/" and src[k:k + 2] == "//":
            nl = src.find("\n", k)
            if nl < 0:
                return None
            k = nl + 1
            continue
        elif c == "/" and src[k:k + 2] == "/*":
            endc = src.find("*/", k)
            if endc < 0:
                return None
            k = endc + 2
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        k += 1
    else:
        return None
    body_end = src.find("\n", k)
    if body_end < 0:
        body_end = len(src)
    stub = "%sfunction %s() { /* %s */ }" % (indent, name, note)
    return src[:line_start] + stub + src[body_end:]


def cut_block(src, begin, end, label):
    i = src.find(begin)
    if i < 0:
        sys.exit("%s 블록을 찾지 못했습니다" % label)
    line_start = src.rfind("\n", 0, i) + 1
    j = src.find(end, i)
    if j < 0:
        sys.exit("%s 블록 끝을 찾지 못했습니다" % label)
    j = src.find("\n", j) + 1
    return src[:line_start] + src[j:]


html = open(SRC, encoding="utf-8").read()

if "window.__ONESTORE_BUILD__ = true" in html:
    sys.exit("이미 생성된 파일입니다. ../index.html(웹판 원문)에서 다시 생성하세요.")
if "세계대전 : 슈퍼파워 1870" not in html:
    sys.exit("원본이 세계대전 : 슈퍼파워 1870 게임이 아닙니다: %s" % SRC)

# 1) 환경 플래그 — 게임 코드보다 먼저
if html.count('    <meta charset="UTF-8" />\n') != 1:
    sys.exit("charset 앵커를 찾지 못했습니다")
html = html.replace('    <meta charset="UTF-8" />\n', FLAG, 1)

# 2) 광고 모드 고정 (지면 ID 자리는 빈 값 유지)
mode_anchor = "    mode: 'web',\n    adsenseClient: '',"
if html.count(mode_anchor) != 1:
    sys.exit("AD_CONFIG 앵커를 찾지 못했습니다")
html = html.replace(
    mode_anchor,
    "    mode: 'onestore',                         // 원스토어 빌드 고정 — 웹 외부 광고 분기 차단\n"
    "    adsenseClient: '',",
    1,
)

# 3) 숨김 헬퍼
helper_anchor = "const AdBridge = (function () {\n"
if html.count(helper_anchor) != 1:
    sys.exit("AdBridge 앵커를 찾지 못했습니다")
html = html.replace(helper_anchor, HELPERS + helper_anchor, 1)

# 4) 원스토어 광고 분기 (h5Rewarded 앞)
ad_anchor = "    // H5 보상형 광고 (adBreak type:'reward') — 끝까지 본 경우에만 reward\n    function h5Rewarded(type) {"
if html.count(ad_anchor) != 1:
    sys.exit("h5Rewarded 앵커를 찾지 못했습니다")
html = html.replace(ad_anchor, ONESTORE_ADS + ad_anchor, 1)

# 5) init / showRewarded / 공개 API
if html.count(INIT_OLD) != 1:
    sys.exit("init 블록을 찾지 못했습니다")
html = html.replace(INIT_OLD, INIT_NEW, 1)
if html.count(SHOW_OLD) != 1:
    sys.exit("showRewarded 블록을 찾지 못했습니다")
html = html.replace(SHOW_OLD, SHOW_NEW, 1)
ret_old = "    return { init, showRewarded };"
if html.count(ret_old) != 1:
    sys.exit("AdBridge return 앵커를 찾지 못했습니다")
html = html.replace(
    ret_old,
    "    return { init, showRewarded, isLimited, markLimited, isOnestore,\n             interstitialCan, interstitialShow, interstitialOnYear };",
    1,
)

# 6) 외부 광고 로더 본문 제거
for name, note in EXTERNAL_AD_FUNCS.items():
    out = strip_function_body(html, name, note)
    if out is None:
        sys.exit("%s 함수를 찾지 못했습니다" % name)
    html = out

# 7) PWA 배선 제거 (웹뷰 안에서는 매니페스트·서비스워커가 필요 없다)
html = cut_block(html, "<!-- PWA-STORE-HEAD:BEGIN", "<!-- PWA-STORE-HEAD:END", "PWA head")
html = cut_block(html, "<!-- PWA-STORE:BEGIN", "<!-- PWA-STORE:END", "PWA script")

# 7b) 언어 전환 링크(🇺🇸 EN) 제거 — 원스토어 빌드는 국내 전용, 외부 웹 링크 금지
import re as _re
html = _re.sub(r'[ \t]*<!--LANG-SWITCH:BEGIN-->.*?<!--LANG-SWITCH:END-->\n?', '', html, flags=_re.S)
html = _re.sub(r'[ \t]*<link rel="alternate" hreflang="[^"]+" href="[^"]+"\s*/>\n?', '', html)
html = '\n'.join(ln for ln in html.split('\n') if '.lang-switch' not in ln and '.start-head{' not in ln)
html = html.replace('<div class="text-center mb-6 start-head">', '<div class="text-center mb-6">')
if 'LANG-SWITCH' in html or 'href="./en/"' in html or 'lang-switch' in html or 'hreflang' in html:
    sys.exit("원스토어 빌드에 언어 전환 링크가 남아 있습니다")

# 8) 브리지 태그
if 'src="./one-bridge.js"' in html:
    sys.exit("one-bridge 태그가 이미 있습니다")
if html.count("</body>") != 1:
    sys.exit("</body> 앵커를 찾지 못했습니다")
html = html.replace("</body>", BRIDGE + "</body>", 1)

# 9) canonical 은 실행 URL 로 · 검색 색인 제외
html = html.replace(
    '<link rel="canonical" href="https://mkkplus1-star.github.io/world-conquest-1870/" />',
    '<link rel="canonical" href="https://mkkplus1-star.github.io/world-conquest-1870/onestore/" />',
    1,
)
_ROBOTS_INDEX = '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1" />'
if _ROBOTS_INDEX in html:
    html = html.replace(_ROBOTS_INDEX, '<meta name="robots" content="noindex,follow" />', 1)
else:
    html = html.replace("</head>", '    <meta name="robots" content="noindex,follow" />\n</head>', 1)

open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(html)

checks = [
    ("환경 플래그", "window.__ONESTORE_BUILD__ = true" in html),
    ("one-bridge 태그", 'src="./one-bridge.js"' in html),
    ("광고 모드 고정", "mode: 'onestore'" in html),
    ("원스토어 지면 배선", "onestorePlacement" in html),
    ("지면 ID 빈 값", "placements: { support: '', interstitial: '' }" in html),
    ("전면광고 180초·일 3회", "minGapMs: 180000" in html and "dailyCap: 3" in html),
    ("전면광고 연대 마일스톤", "milestones: [1900, 1920, 1945, 1970, 2000]" in html),
    ("전면광고 호출 지점(tick 연 전환)", "AdBridge.interstitialOnYear(state.year)" in html),
    ("보상 즉시 지급(SSV 폴링 없음)", "getRewardStatus(requestId)" not in html),
    ("리워드 호출 경로", "async function onestoreRewarded(type)" in html),
    ("배너 자리 숨김", "function hideAllAdAreas()" in html),
    ("지면 없으면 응원 바 숨김", "#support-bar{display:none!important}" in html),
    ("애드센스 제거", "adsbygoogle" not in html and "pagead2.googlesyndication" not in html),
    ("광고 호스트 문자열 0(gtag 제외)", "googlesyndication" not in html and "daumcdn" not in html),
    ("PWA 배선 제거", "PWA-STORE" not in html and "manifest.webmanifest" not in html),
    ("noindex,follow", '<meta name="robots" content="noindex,follow" />' in html),
    ("canonical", "world-conquest-1870/onestore/" in html),
]
for name, ok in checks:
    print(("OK   " if ok else "FAIL ") + name)
print("index.html:", len(html.encode("utf-8")), "bytes")
sys.exit(0 if all(ok for _, ok in checks) else 1)
