#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build en/index.html from ../index.html using translations/*.json + English head/PWA wiring.

Usage: python3 en/tools/build_en.py
Deterministic: reads ../index.html + translations/*.json, writes en/index.html.
"""
import json, os, re, glob, sys

HERE = os.path.dirname(os.path.abspath(__file__))
EN = os.path.dirname(HERE)
ROOT = os.path.dirname(EN)
SRC = os.path.join(ROOT, 'index.html')
OUT = os.path.join(EN, 'index.html')

SITE_KO = 'https://mkkplus1-star.github.io/world-conquest-1870/'
SITE_EN = 'https://mkkplus1-star.github.io/world-conquest-1870/en/'
MK = re.compile(r'⟦(\d+)⟧')
HANG = re.compile(r'[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]')
KW_BEFORE_REGEX = {'return','typeof','case','do','else','in','of','new','delete','void','instanceof','yield','await','throw'}
REGEX_OK = set('(,;:=!&|?+-*%~^<>[]{')

# translation map keyed by the *source text* (unit ids come from strings/units.json)
_idtr = {}
for f in sorted(glob.glob(os.path.join(EN, 'translations', '*.json'))):
    d = json.load(open(f, encoding='utf-8'))
    for k, v in d.items():
        _idtr[str(k)] = v
_units = json.load(open(os.path.join(EN, 'strings', 'units.json'), encoding='utf-8'))
tr = {}
for u in _units:
    k = str(u['id'])
    if k not in _idtr:
        sys.exit('missing translation for unit %s (%s)' % (k, u['text'][:40]))
    tr[u['text']] = _idtr[k]

missed = set()

def escape_js(inner, q):
    out = []; i = 0; n = len(inner)
    while i < n:
        c = inner[i]
        if c == '\\':
            out.append(inner[i:i+2]); i += 2; continue
        if c == q:
            out.append('\\' + c); i += 1; continue
        out.append(c); i += 1
    return ''.join(out)

def escape_regex(body):
    out = []; i = 0; n = len(body)
    while i < n:
        c = body[i]
        if c == '\\':
            out.append(body[i:i+2]); i += 2; continue
        if c == '/':
            out.append('\\/'); i += 1; continue
        out.append(c); i += 1
    return ''.join(out)

def transform_code(code):
    n = len(code)

    def skip_quoted(i, q):
        j = i
        while j < n:
            c = code[j]
            if c == '\\': j += 2; continue
            if c == q: return j
            if c == '\n' and q != '`': return None
            j += 1
        return None

    def skip_regex_raw(i):
        j = i + 1; in_class = False
        while j < n:
            c = code[j]
            if c == '\\': j += 2; continue
            if c == '\n': return None
            if c == '[': in_class = True
            elif c == ']': in_class = False
            elif c == '/' and not in_class:
                j += 1
                while j < n and code[j].isalpha(): j += 1
                return j
            j += 1
        return None

    def skip_template_raw(i):
        j = i + 1
        while j < n:
            c = code[j]
            if c == '\\': j += 2; continue
            if c == '`': return j + 1
            if c == '$' and j+1 < n and code[j+1] == '{':
                depth = 1; k = j + 2; pv = 'x'
                while k < n and depth > 0:
                    ck = code[k]
                    if ck == '\\': k += 2; continue
                    if ck in ("'", '"'):
                        e = skip_quoted(k+1, ck); k = (e if e is not None else k) + 1; continue
                    if ck == '`': k = skip_template_raw(k); continue
                    if ck == '/' and k+1 < n and code[k+1] == '/':
                        e = code.find('\n', k); k = n if e < 0 else e; continue
                    if ck == '/' and k+1 < n and code[k+1] == '*':
                        e = code.find('*/', k+2); k = n if e < 0 else e+2; continue
                    if ck == '/' and (pv == '' or pv in REGEX_OK):
                        e = skip_regex_raw(k)
                        if e: k = e; continue
                    if ck == '{': depth += 1
                    elif ck == '}': depth -= 1
                    if not ck.isspace(): pv = ck
                    k += 1
                j = k; continue
            j += 1
        return n

    def parse_template(i):
        j = i + 1; out = []; exprs = []; buf = j
        while j < n:
            c = code[j]
            if c == '\\': j += 2; continue
            if c == '`':
                out.append(code[buf:j]); return j + 1, ''.join(out), exprs
            if c == '$' and j+1 < n and code[j+1] == '{':
                out.append(code[buf:j])
                depth = 1; k = j + 2; pv = ''
                while k < n and depth > 0:
                    ck = code[k]
                    if ck == '\\': k += 2; continue
                    if ck in ("'", '"'):
                        e = skip_quoted(k+1, ck); k = (e if e is not None else k) + 1; pv = ck; continue
                    if ck == '`': k = skip_template_raw(k); pv = '`'; continue
                    if ck == '/' and k+1 < n and code[k+1] == '/':
                        e = code.find('\n', k); k = n if e < 0 else e; continue
                    if ck == '/' and k+1 < n and code[k+1] == '*':
                        e = code.find('*/', k+2); k = n if e < 0 else e+2; continue
                    if ck == '/' and (pv is None or pv == '' or pv in REGEX_OK):
                        e = skip_regex_raw(k)
                        if e: k = e; pv = '/'; continue
                    if ck == '{': depth += 1
                    elif ck == '}': depth -= 1
                    if not ck.isspace(): pv = ck
                    k += 1
                exprs.append(code[j+2:k-1])
                out.append('⟦%d⟧' % (len(exprs)-1))
                buf = k; j = k; continue
            j += 1
        return n, ''.join(out), exprs

    out = []
    i = 0
    prev_char = ''
    prev_word = ''

    # NOTE: templates are handled with a closure so attribute values can expand the template's own expressions.
    def emit_template_full(i):
        end, skeleton, exprs = parse_template(i)
        tr_exprs = [transform_code(e) for e in exprs]
        def expand(text):
            return MK.sub(lambda m: '${' + tr_exprs[int(m.group(1))] + '}', text)
        if re.search(r'</?[a-zA-Z][^>]*>', skeleton):
            parts = re.split(r'(<[^>]*>)', skeleton)
            rebuilt = []
            for p in parts:
                if not p:
                    continue
                if p.startswith('<'):
                    def attr_sub(m):
                        name = m.group(1)
                        dq = m.group(2) is not None
                        q = '"' if dq else "'"
                        val = m.group(2) if dq else m.group(3)
                        if name.lower().startswith('on'):
                            return '%s=%s%s%s' % (name, q, transform_code(val), q)
                        if val in tr:
                            return '%s=%s%s%s' % (name, q, expand(tr[val]), q)
                        return m.group(0)
                    p2 = re.sub(r'([\w:-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', attr_sub, p)
                    rebuilt.append(expand(p2))
                else:
                    st = p.strip()
                    if st and st in tr:
                        lead = p[:len(p) - len(p.lstrip())]
                        trail = p[len(p.rstrip()):]
                        rebuilt.append(lead + expand(tr[st]) + trail)
                    else:
                        if st and HANG.search(st):
                            missed.add(st)
                        rebuilt.append(expand(p))
            return '`' + ''.join(rebuilt) + '`', end
        else:
            st = skeleton.strip()
            if st in tr:
                lead = skeleton[:len(skeleton) - len(skeleton.lstrip())]
                trail = skeleton[len(skeleton.rstrip()):]
                return '`' + lead + expand(tr[st]) + trail + '`', end
            if HANG.search(st):
                missed.add(st)
            return '`' + expand(skeleton) + '`', end

    while i < n:
        c = code[i]
        if c == '/' and i+1 < n and code[i+1] == '/':
            j = code.find('\n', i); j = n if j < 0 else j
            out.append(code[i:j]); i = j; continue
        if c == '/' and i+1 < n and code[i+1] == '*':
            j = code.find('*/', i+2); j = n if j < 0 else j+2
            out.append(code[i:j]); i = j; continue
        if c in ("'", '"'):
            end = skip_quoted(i+1, c)
            if end is None:
                out.append(c); i += 1; continue
            inner = code[i+1:end]
            if inner in tr:
                out.append(c + escape_js(tr[inner], c) + c)
            else:
                if HANG.search(inner): missed.add(inner)
                out.append(code[i:end+1])
            i = end + 1; prev_char = c; prev_word = ''; continue
        if c == '`':
            lit, end = emit_template_full(i)
            out.append(lit); i = end; prev_char = '`'; prev_word = ''; continue
        if c == '/':
            allowed = (prev_char == '' or prev_char in REGEX_OK or prev_word in KW_BEFORE_REGEX)
            if allowed:
                end = skip_regex_raw(i)
                if end:
                    close = code.rfind('/', i, end)
                    body = code[i+1:close]
                    flags = code[close+1:end]
                    if body in tr:
                        out.append('/' + escape_regex(tr[body]) + '/' + flags)
                    else:
                        if HANG.search(body): missed.add(body)
                        out.append(code[i:end])
                    i = end; prev_char = '/'; prev_word = ''; continue
            out.append('/'); i += 1; prev_char = '/'; continue
        if c.isalpha() or c == '_' or c == '$':
            j = i
            while j < n and (code[j].isalnum() or code[j] in '_$'): j += 1
            prev_word = code[i:j]; prev_char = code[j-1]
            out.append(code[i:j]); i = j; continue
        if c.isspace():
            out.append(c); i += 1; continue
        prev_char = c; prev_word = ''
        out.append(c); i += 1
    return ''.join(out)

def transform_html(chunk):
    # keep <style> untouched, comments untouched
    def style_sub(m):
        return m.group(1) + ' ' * len(m.group(2)) + m.group(3)
    parts = re.split(r'(<style\b[^>]*>.*?</style>|<!--.*?-->)', chunk, flags=re.S)
    out = []
    for blk in parts:
        if not blk:
            continue
        if blk.startswith('<style') or blk.startswith('<!--'):
            out.append(blk); continue
        sub = re.split(r'(<[^>]+>)', blk)
        for p in sub:
            if not p:
                continue
            if p.startswith('<'):
                def attr_sub(m):
                    name = m.group(1)
                    dq = m.group(2) is not None
                    q = '"' if dq else "'"
                    val = m.group(2) if dq else m.group(3)
                    if name.lower().startswith('on'):
                        return '%s=%s%s%s' % (name, q, transform_code(val), q)
                    if val in tr:
                        return '%s=%s%s%s' % (name, q, tr[val].replace('"', '&quot;'), q)
                    return m.group(0)
                out.append(re.sub(r'([\w:-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', attr_sub, p))
            else:
                st = p.strip()
                if st and st in tr:
                    lead = p[:len(p) - len(p.lstrip())]
                    trail = p[len(p.rstrip()):]
                    out.append(lead + tr[st] + trail)
                else:
                    if st and HANG.search(st):
                        missed.add(st)
                    out.append(p)
    return ''.join(out)

JSONLD_EN = ('<script type="application/ld+json">{"@context": "https://schema.org", "@type": "VideoGame", '
    '"name": "World War: Superpower 1870", "alternateName": "세계대전 : 슈퍼파워 1870", "url": "' + SITE_EN + '", '
    '"description": "Pick one of 41 playable nations from 1870 through both World Wars and the Cold War to 2030 — Korea, Germany, the United States, Italy, the Ottomans, India, Brazil, Poland, Vietnam, Ethiopia, Thailand, Chile, Finland, New Zealand, Iraq, Israel, Syria, Ukraine, Afghanistan and more — and lead it to global hegemony. A free historical strategy game with policy, diplomacy, war and a detailed world map.", '
    '"image": "' + SITE_EN + 'og-image.png", "inLanguage": "en-US", '
    '"genre": ["Historical Simulation", "Strategy", "Alternate History"], "applicationCategory": "Game", "operatingSystem": "Web", '
    '"playMode": "SinglePlayer", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, '
    '"publisher": {"@type": "Organization", "name": "ChemiTech Web Tools", "url": "https://mkkplus1-star.github.io/"}}</script>')

def main():
    html = open(SRC, encoding='utf-8').read()

    # 1) translate scripts and html
    pieces = []
    pos = 0
    for m in re.finditer(r'<script\b([^>]*)>(.*?)</script>', html, re.S):
        if m.start() > pos:
            pieces.append(transform_html(html[pos:m.start()]))
        tag = m.group(1)
        if 'ld+json' in tag:
            pieces.append(JSONLD_EN)
        elif 'googletagmanager' in tag:
            pieces.append(m.group(0))
        else:
            pieces.append('<script' + tag + '>' + transform_code(m.group(2)) + '</script>')
        pos = m.end()
    if pos < len(html):
        pieces.append(transform_html(html[pos:]))
    out = ''.join(pieces)

    def rep(old, new, count=1, label=''):
        nonlocal out
        c = out.count(old)
        if c != count:
            sys.exit('anchor mismatch [%s]: found %d expected %d :: %s' % (label, c, count, old[:70]))
        out = out.replace(old, new, count)

    # 2) head / page wiring
    rep('<html lang="ko">', '<html lang="en">', 1, 'html lang')
    # hreflang(ko/en/x-default)은 한국어 원본에 이미 있으므로 그대로 넘어온다 — 여기서 중복 추가하지 않는다.
    rep('<link rel="canonical" href="' + SITE_KO + '" />',
        '<link rel="canonical" href="' + SITE_EN + '" />', 1, 'canonical')
    rep('<meta property="og:url" content="' + SITE_KO + '" />', '<meta property="og:url" content="' + SITE_EN + '" />', 1, 'og:url')
    rep('<meta property="og:locale" content="ko_KR" />', '<meta property="og:locale" content="en_US" />', 1, 'og:locale')
    # English share image and search-tuned title (Korean page untouched)
    rep('<meta property="og:image" content="' + SITE_KO + 'og-image.png" />',
        '<meta property="og:image" content="' + SITE_EN + 'og-image.png" />', 1, 'og:image')
    rep('<meta name="twitter:image" content="' + SITE_KO + 'og-image.png" />',
        '<meta name="twitter:image" content="' + SITE_EN + 'og-image.png" />', 1, 'twitter:image')
    rep('<title>World War: Superpower 1870</title>',
        '<title>World War: Superpower 1870 — Free 41-Nation Strategy Game</title>', 1, 'title')
    rep('<meta property="og:title" content="World War: Superpower 1870" />',
        '<meta property="og:title" content="World War: Superpower 1870 — Free Strategy Game" />', 1, 'og:title')
    rep('<meta name="twitter:title" content="World War: Superpower 1870" />',
        '<meta name="twitter:title" content="World War: Superpower 1870 — Free Strategy Game" />', 1, 'twitter:title')
    # PWA head assets live in parent folder
    rep('<link rel="manifest" href="./manifest.webmanifest">', '<link rel="manifest" href="./manifest.webmanifest">', 1, 'manifest')
    rep('<link rel="apple-touch-icon" href="./icons/apple-touch-icon-180.png">', '<link rel="apple-touch-icon" href="../icons/apple-touch-icon-180.png">', 1, 'apple icon')
    rep('<link rel="icon" type="image/png" sizes="32x32" href="./icons/favicon-32.png">', '<link rel="icon" type="image/png" sizes="32x32" href="../icons/favicon-32.png">', 1, 'fav32')
    rep('<link rel="icon" type="image/png" sizes="16x16" href="./icons/favicon-16.png">', '<link rel="icon" type="image/png" sizes="16x16" href="../icons/favicon-16.png">', 1, 'fav16')
    rep('<link rel="icon" type="image/png" sizes="192x192" href="./icons/icon-192.png">', '<link rel="icon" type="image/png" sizes="192x192" href="../icons/icon-192.png">', 1, 'icon192')

    # 3) language switch -> Korean page
    rep('<a href="./en/" class="lang-switch" hreflang="en" title="English version">🇺🇸 EN</a>',
        '<a href="../" class="lang-switch" hreflang="ko" title="한국어 버전">🇰🇷 한국어</a>', 1, 'lang switch top')
    rep('<a href="./en/" hreflang="en">🇺🇸 English</a>',
        '<a href="../" hreflang="ko">🇰🇷 한국어</a>', 1, 'lang switch nav')

    # 4) separate save slot for the English version (do not collide with the Korean save)
    rep("localStorage.setItem('iron_chronicle_save'", "localStorage.setItem('iron_chronicle_save_en'", 1, 'save set')
    rep("localStorage.getItem('iron_chronicle_save')", "localStorage.getItem('iron_chronicle_save_en')", 1, 'save get')

    # 5) share link -> /en/
    rep("const GAME_PLAY_URL = '" + SITE_KO + "';", "const GAME_PLAY_URL = '" + SITE_EN + "';", 1, 'play url')
    rep("link: 'mkkplus1-star.github.io/world-conquest-1870/'", "link: 'mkkplus1-star.github.io/world-conquest-1870/en/'", 1, 'card link')

    # 6) privacy link on English page points to Korean privacy page (parent dir)
    rep('<a href="./privacy.html">Privacy Policy</a>', '<a href="../privacy.html">Privacy Policy</a>', 1, 'privacy link')

    # 7) English random-row labels are longer than the Korean ones ("🎲 Random Both" vs "🎲 시점·국가 랜덤"),
    #    so tighten font/padding/gap slightly in the English build only: all 3 buttons stay on one line,
    #    no clipping at 360-412px. (Korean CSS in ../index.html is left untouched.)
    rep('.random-row{display:flex;flex-wrap:nowrap;align-items:stretch;gap:clamp(4px,1.5vw,8px)}\n'
        '        .random-row button{white-space:nowrap;min-width:0;flex:0 0 auto;padding-left:clamp(5px,1.8vw,12px);padding-right:clamp(5px,1.8vw,12px);font-size:clamp(11px,3.6vw,15px);line-height:1.25;text-align:center}',
        '.random-row{display:flex;flex-wrap:nowrap;align-items:stretch;gap:clamp(3px,1.1vw,8px)}\n'
        '        .random-row button{white-space:nowrap;min-width:0;flex:0 0 auto;padding-left:clamp(4px,1.25vw,12px);padding-right:clamp(4px,1.25vw,12px);font-size:clamp(10px,3.1vw,15px);line-height:1.25;text-align:center}',
        1, 'random-row en')

    # 8) English map labels are longer than Korean ones, so three crowded label anchors are nudged in the
    #    English build only (UK/Netherlands, Germany-or-West-Germany/Poland, India/South Korea/Vietnam):
    #    zero label overlap at 360/390/1280 across all six scenarios (2076 labels checked).
    rep("label:[360,100], fs:17, color:'#38bdf8', short:'United Kingdom', leader:[451.9,109.9]",
        "label:[286,100], fs:17, color:'#38bdf8', short:'United Kingdom', leader:[451.9,109.9]", 1, 'map label uk')
    rep("label:[542,86], fs:14, color:'#e11d48', short:'Poland', leader:[511.1,118.2]",
        "label:[586,86], fs:14, color:'#e11d48', short:'Poland', leader:[511.1,118.2]", 1, 'map label poland')
    rep("label:[720,281], fs:12, color:'#dc2626', short:'Vietnam', leader:[758.3,242.7]",
        "label:[764,281], fs:12, color:'#dc2626', short:'Vietnam', leader:[758.3,242.7]", 1, 'map label vietnam')
    rep("label:[668,224], fs:11, color:'#f43f5e', short:'Thailand', leader:[737.5,242.7]",
        "label:[622,200], fs:11, color:'#f43f5e', short:'Thailand', leader:[737.5,242.7]", 1, 'map label thailand')
    # 2026-12-26 신규 중동 3개국: 영문 라벨이 길어 기존 라벨과 겹치지 않는 빈 자리로 옮긴다
    rep("label:[614,206], fs:11, color:'#d97706', short:'Iraq', leader:[580.6,181.3]",
        "label:[668,170], fs:11, color:'#d97706', short:'Iraq', leader:[580.6,181.3]", 1, 'map label iraq')
    rep("label:[468,214], fs:10, color:'#38bdf8', short:'Israel', leader:[555.3,185.3]",
        "label:[679,223], fs:10, color:'#38bdf8', short:'Israel', leader:[555.3,185.3]", 1, 'map label israel')
    rep("label:[557,191], fs:11, color:'#a78bfa', short:'Syria', leader:[563.9,174.7]",
        "label:[560,134], fs:11, color:'#a78bfa', short:'Syria', leader:[563.9,174.7]", 1, 'map label syria')
    # 2026-12-27: 아프가니스탄(신규) — 영문 라벨이 길어 이라크 라벨과 겹치므로 위쪽 빈 자리로
    rep("label:[706,174], fs:10, color:'#7c3aed', short:'Afghanistan', leader:[641.7,178]",
        "label:[693,100], fs:10, color:'#7c3aed', short:'Afghanistan', leader:[641.7,178]", 1, 'map label afghanistan')
    #    and anchor leader lines to the real English text width (0.34 per char instead of Korean 0.52)
    rep("shortLabel.length * (sh.fs||19) * 0.52", "shortLabel.length * (sh.fs||19) * 0.34", 1, 'map leader half')

    # 9) Korean particle helper josa(word, form) appends a Korean suffix (이/가, 을/를 ...).
    #    English needs the bare word, so replace the whole helper with a pass-through in the English build only.
    out2, njosa = re.subn(r"function josa\(word, form\) \{.*?\n\}",
                          "function josa(word, form) { return String(word == null ? '' : word); }",
                          out, count=1, flags=re.S)
    if njosa != 1:
        sys.exit('josa override anchor mismatch: %d' % njosa)
    out = out2

    if missed:
        print('MISSED UNITS (%d):' % len(missed))
        for x in sorted(missed)[:40]:
            print('  ', repr(x[:90]))
        sys.exit(1)

    open(OUT, 'w', encoding='utf-8').write(out)
    print('wrote', OUT, len(out.encode('utf-8')), 'bytes')

if __name__ == '__main__':
    main()
