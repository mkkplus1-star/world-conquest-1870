#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract Korean-bearing translatable units from ../index.html (recursive, JS + regex + template aware)."""
import json, re, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'index.html')
OUTDIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'strings'))

HANGUL = re.compile(r'[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]')
KW_BEFORE_REGEX = {'return','typeof','case','do','else','in','of','new','delete','void','instanceof','yield','await','throw'}

class Collector:
    def __init__(self):
        self.units = []; self.seen = {}
    def add(self, kind, text):
        if not text or not HANGUL.search(text): return
        if text in self.seen:
            self.seen[text]['count'] += 1
            if kind not in self.seen[text]['kinds']: self.seen[text]['kinds'].append(kind)
            return
        u = {'id': len(self.units), 'kind': kind, 'kinds': [kind], 'text': text, 'count': 1}
        self.seen[text] = u; self.units.append(u)

def scan_code(code, C):
    n = len(code)
    i = 0
    prev_char = ''     # last significant char
    prev_word = ''     # last identifier/keyword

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

    def skip_template(i):
        # i at ` ; returns (end_after_backtick, skeleton, exprs)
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
                    if ck == '`':
                        k = skip_template_raw(k); pv = '`'; continue
                    if ck == '/' and k+1 < n and code[k+1] == '/':
                        e = code.find('\n', k); k = n if e < 0 else e; continue
                    if ck == '/' and k+1 < n and code[k+1] == '*':
                        e = code.find('*/', k+2); k = n if e < 0 else e+2; continue
                    if ck == '/' and (pv is None or pv == '' or pv in '(,;:=!&|?+-*%~^<>[]{}'):
                        # regex literal inside expression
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

    def skip_template_raw(i):
        j = i + 1
        while j < n:
            c = code[j]
            if c == '\\': j += 2; continue
            if c == '`': return j + 1
            if c == '$' and j+1 < n and code[j+1] == '{':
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
                    if ck == '/' and (pv is None or pv == '' or pv in '(,;:=!&|?+-*%~^<>[]{}'):
                        e = skip_regex_raw(k)
                        if e: k = e; pv = '/'; continue
                    if ck == '{': depth += 1
                    elif ck == '}': depth -= 1
                    if not ck.isspace(): pv = ck
                    k += 1
                j = k; continue
            j += 1
        return n

    def try_regex(i):
        # i at '/', prev token allows regex; returns end index after flags or None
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

    regex_ok_after_char = set('(,;:=!&|?+-*%~^<>[]{')
    while i < n:
        c = code[i]
        # comments
        if c == '/' and i+1 < n and code[i+1] == '/':
            j = code.find('\n', i); i = n if j < 0 else j; continue
        if c == '/' and i+1 < n and code[i+1] == '*':
            j = code.find('*/', i+2); i = n if j < 0 else j+2; continue
        if c in ("'", '"'):
            end = skip_quoted(i+1, c)
            if end is None: i += 1; continue
            C.add('js', code[i+1:end]); i = end + 1
            prev_char = c; prev_word = ''; continue
        if c == '`':
            end, skeleton, exprs = skip_template(i)
            for ex in exprs: scan_code(ex, C)
            if re.search(r'</?[a-zA-Z][^>]*>', skeleton):
                parts = re.split(r'(<[^>]*>)', skeleton)
                for p in parts:
                    if not p: continue
                    if p.startswith('<'):
                        for am in re.finditer(r'([\w:-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')', p):
                            name = am.group(1)
                            val = am.group(3) if am.group(3) is not None else am.group(4)
                            if name.lower().startswith('on'):
                                C.add('attrjs', val)
                            else:
                                C.add('attrtpl', val)
                    else:
                        if HANGUL.search(p):
                            C.add('tpltext', p.strip())
            else:
                C.add('tpl', skeleton.strip())
            i = end; prev_char = '`'; prev_word = ''; continue
        if c == '/':
            allowed = (prev_char == '' or prev_char in regex_ok_after_char or prev_word in KW_BEFORE_REGEX)
            if allowed:
                end = try_regex(i)
                if end:
                    body = code[i+1:code.rfind('/', i, end)]
                    C.add('regex', body)
                    i = end; prev_char = '/'; prev_word = ''; continue
            i += 1; prev_char = '/'; continue
        if c.isalpha() or c == '_' or c == '$':
            j = i
            while j < n and (code[j].isalnum() or code[j] in '_$'): j += 1
            prev_word = code[i:j]; prev_char = code[j-1]; i = j; continue
        if c.isspace(): i += 1; continue
        if c == ')': prev_char = ')'; prev_word = ''; i += 1; continue
        prev_char = c; prev_word = ''; i += 1

def extract_html_units(chunk, C):
    chunk = re.sub(r'(<style\b[^>]*>)(.*?)(</style>)', lambda m: m.group(1)+' '*len(m.group(2))+m.group(3), chunk, flags=re.S)
    chunk = re.sub(r'<!--.*?-->', lambda m: ' '*len(m.group(0)), chunk, flags=re.S)
    parts = re.split(r'(<[^>]+>)', chunk)
    for p in parts:
        if not p: continue
        if p.startswith('<'):
            for am in re.finditer(r'([\w:-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')', p):
                name = am.group(1); val = am.group(3) if am.group(3) is not None else am.group(4)
                if not HANGUL.search(val or ''): continue
                if name.lower().startswith('on'): scan_code(val, C)
                else: C.add('attr', val)
        else:
            t = p.strip()
            if t and HANGUL.search(t): C.add('html', t)

def main():
    html = open(SRC, encoding='utf-8').read()
    C = Collector()
    pos = 0
    for m in re.finditer(r'<script\b([^>]*)>(.*?)</script>', html, re.S):
        if m.start() > pos: extract_html_units(html[pos:m.start()], C)
        tag = m.group(1)
        if 'ld+json' not in tag and 'googletagmanager' not in tag: scan_code(m.group(2), C)
        pos = m.end()
    if pos < len(html): extract_html_units(html[pos:], C)
    os.makedirs(OUTDIR, exist_ok=True)
    json.dump(C.units, open(os.path.join(OUTDIR, 'units.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    print('unique units', len(C.units), Counter(u['kind'] for u in C.units))
    print('total chars', sum(len(u['text']) for u in C.units))
    lens = sorted(len(u['text']) for u in C.units)
    print('median', lens[len(lens)//2], 'p90', lens[int(len(lens)*0.9)], 'p99', lens[int(len(lens)*0.99)], 'max', lens[-1])
    print('occurrences', sum(u['count'] for u in C.units))
    # sanity: report any suspicious unit containing code-like text
    sus=[u for u in C.units if ('function ' in u['text'] or '=>' in u['text'] or 'const ' in u['text']) and u['kind'] in ('tpl','js')]
    print('suspicious', len(sus), [ (u['id'],u['kind'],len(u['text']),u['text'][:60]) for u in sus[:5]])

if __name__ == '__main__':
    main()
