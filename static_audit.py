#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static audit of world-conquest-1870 original.html:
- duplicate ids in static HTML
- getElementById('x') references missing from static HTML and not created dynamically
- onclick="fn(...)" references missing functions
- used class names missing from <style>
- unbalanced script/template literals quick checks
"""
import re, sys, collections, json

path = sys.argv[1] if len(sys.argv) > 1 else 'work/world-conquest-1870/original.html'
html = open(path, encoding='utf-8').read()
lines = html.split('\n')
m_s = re.search(r'<style>(.*?)</style>', html, re.S)
css = m_s.group(1) if m_s else ''
m_b = re.search(r'<body[^>]*>(.*?)<script>', html, re.S)
body = m_b.group(1) if m_b else ''
m_j = re.search(r'<script>(.*?)</script>', html, re.S)
js = m_j.group(1) if m_j else ''

print('=== 1. Static duplicate ids in body ===')
ids = re.findall(r'\bid="([^"]+)"', body)
dup = [k for k, v in collections.Counter(ids).items() if v > 1]
print('dup ids:', dup)
print('total static ids:', len(ids))

# ids created dynamically in JS template strings
dyn_ids = set(re.findall(r'id="([A-Za-z0-9_\-\.]+)"', js)) | set(re.findall(r"id='([A-Za-z0-9_\-\.]+)'", js)) | set(re.findall(r'id=\\?"([A-Za-z0-9_\-\.]+)', js))
all_ids = set(ids) | dyn_ids
print('\n=== 2. getElementById references missing ===')
refs = set(re.findall(r"getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)", js + body))
missing = sorted(r for r in refs if r not in all_ids)
print('missing ids:', missing)

print('\n=== 3. onclick/onchange/oninput handlers ===')
handlers = set()
for src in (body, js):
    for attr in ('onclick', 'onchange', 'oninput', 'onkeydown', 'onsubmit'):
        for m in re.finditer(attr + r"=" + r'(?:"([^"]*)"|\\?\'([^\']*)\\?\')', src):
            code = m.group(1) or m.group(2) or ''
            for fn in re.findall(r'([A-Za-z_$][\w$]*)\s*\(', code):
                handlers.add((attr, fn, code[:90]))
defined = set(re.findall(r'function\s+([A-Za-z_$][\w$]*)\s*\(', js))
defined |= set(re.findall(r'(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:function|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)', js))
defined |= set(re.findall(r'window\.([A-Za-z_$][\w$]*)\s*=', js))
builtins = {'location', 'alert', 'confirm', 'event', 'parseInt', 'parseFloat', 'Number', 'String', 'JSON', 'Math', 'setTimeout', 'clearTimeout', 'encodeURIComponent', 'decodeURIComponent', 'prompt', 'open', 'scrollTo', 'focus'}
missing_handlers = collections.Counter()
for attr, fn, code in handlers:
    if fn not in defined and fn not in builtins:
        missing_handlers[(fn, code)] += 1
for (fn, code), c in missing_handlers.most_common(60):
    print(f'  MISSING handler fn={fn!r} x{c} code={code!r}')

print('\n=== 4. class names used but not defined in CSS (heuristic) ===')
css_classes = set(re.findall(r'\.((?:[A-Za-z0-9_\-]|\\.)+)', css))
css_classes = {c.replace('\\', '') for c in css_classes}
used = set()
for src in (body, js):
    for m in re.finditer(r'class="([^"]+)"', src):
        for c in m.group(1).split():
            used.add(c)
    for m in re.finditer(r"class=\\?\"([^\"\\]+)", src):
        for c in m.group(1).split():
            used.add(c)
probably_ok = {c for c in used if re.match(r'^(text|bg|p[xy]?|m[xy]?|w|h|gap|space|rounded|border|flex|grid|items|justify|font|leading|tracking|opacity|shadow|z|top|inset|overflow|fixed|sticky|hidden|block|inline|col|row|min|max|sm:|md:|lg:)$', c)}
missing_cls = sorted(c for c in used if c not in css_classes)
print('possibly missing classes (%d):' % len(missing_cls))
for c in missing_cls[:120]:
    print('  ', c)
