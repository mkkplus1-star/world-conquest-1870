#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re, sys, collections
path = sys.argv[1]
html = open(path, encoding='utf-8').read()
m_s = re.search(r'<style>(.*?)</style>', html, re.S)
css = m_s.group(1)
# class selectors in CSS (normalize escapes)
css_cls = set()
for m in re.finditer(r'\.((?:[A-Za-z0-9_\-]|\\.)+)', css):
    css_cls.add(m.group(1).replace('\\', ''))
# also attribute/id-based styles are irrelevant
def strip_expr(s):
    out=[]; i=0
    while i < len(s):
        if s.startswith('${', i):
            depth=1; i+=2
            while i < len(s) and depth>0:
                if s[i]=='{': depth+=1
                elif s[i]=='}': depth-=1
                i+=1
        else:
            out.append(s[i]); i+=1
    return ''.join(out)

used = collections.Counter()
# 1) plain HTML class="..."
for m in re.finditer(r'class="([^"]*)"', html):
    for c in strip_expr(m.group(1)).split():
        used[c]+=1
# 2) JS template class=\"...\" inside script (the html var already covers it because regex over whole html catches class="..." even inside backticks)
# 3) single-quoted class='...'
for m in re.finditer(r"class='([^']*)'", html):
    for c in strip_expr(m.group(1)).split():
        used[c]+=1
# 4) classes assigned via JS className = '...'
for m in re.finditer(r"className\s*=\s*['\"`]([^'\"`]*)['\"`]", html):
    for c in strip_expr(m.group(1)).split():
        used[c]+=1

missing = {c: n for c, n in used.items() if c not in css_cls}
print('defined css classes:', len(css_cls), 'used:', len(used), 'missing:', len(missing))
for c, n in sorted(missing.items(), key=lambda x: -x[1]):
    print(f'{n:3d}  {c}')
