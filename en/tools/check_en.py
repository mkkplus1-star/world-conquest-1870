#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check Korean remnants in en/index.html rendered text/string units (comments excluded)."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
EN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import extract as X

TARGET = os.path.join(EN, 'index.html')
WHITELIST = {'한국어 🇰🇷', '🇰🇷 한국어', '한국어 버전', '세계대전 : 슈퍼파워 1870'}

html = open(TARGET, encoding='utf-8').read()
C = X.Collector()
pos = 0
for m in re.finditer(r'<script\b([^>]*)>(.*?)</script>', html, re.S):
    if m.start() > pos:
        X.extract_html_units(html[pos:m.start()], C)
    tag = m.group(1)
    if 'ld+json' not in tag and 'googletagmanager' not in tag:
        X.scan_code(m.group(2), C)
    pos = m.end()
if pos < len(html):
    X.extract_html_units(html[pos:], C)

bad = [u for u in C.units if u['text'] not in WHITELIST]
print('units with Hangul in en/index.html:', len(C.units), '| whitelisted-lang-switch:', len([u for u in C.units if u['text'] in WHITELIST]), '| non-whitelisted:', len(bad))
for u in bad[:80]:
    print('  REMAINS', u['kind'], repr(u['text'][:120]))
sys.exit(1 if bad else 0)
