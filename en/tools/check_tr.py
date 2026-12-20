#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, re, sys, glob
HERE=os.path.dirname(os.path.abspath(__file__))
EN=os.path.dirname(HERE)
units=json.load(open(os.path.join(EN,'strings','units.json'),encoding='utf-8'))
tr={}
for f in sorted(glob.glob(os.path.join(EN,'translations','*.json'))):
    d=json.load(open(f,encoding='utf-8'))
    for k,v in d.items():
        tr[str(k)]=v
HANG=re.compile(r'[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]')
MK=re.compile(r'⟦(\d+)⟧')
missing=[]; problems=[]
for u in units:
    k=str(u['id'])
    if k not in tr:
        missing.append(u['id']); continue
    t=tr[k]
    if not isinstance(t,str) or not t.strip():
        problems.append((u['id'],'empty')); continue
    if HANG.search(t): problems.append((u['id'],'hangul: '+t[:60]))
    sm=sorted(set(MK.findall(u['text']))); tm=sorted(set(MK.findall(t)))
    if sm!=tm: problems.append((u['id'],'markers %s != %s | %s'%(sm,tm,u['text'][:50])))
    if '⟦' in t and not MK.search(t): problems.append((u['id'],'bad marker'))
    if u['kind']=='attr' and '"' in t: problems.append((u['id'],'attr has double quote'))
print('units',len(units),'translated',len(units)-len(missing),'missing',len(missing),'problems',len(problems))
if missing: print('missing ids:', missing[:80], '...' if len(missing)>80 else '')
for p in problems[:60]: print('  P', p)
