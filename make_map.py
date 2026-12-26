#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세계대전 : 슈퍼파워 1870 — 실제 해안선·국경 지도 데이터 생성 (2026-12-20).

- 원천: world-atlas@2 `countries-110m.json` (Natural Earth 1:110m, 퍼블릭 도메인 TopoJSON).
  빌드 시점에 map-src/countries-110m.json 으로 내려받아 두고, 결과는 index.html 안에 인라인 SVG path 로만 넣는다
  (런타임 외부 CDN·네트워크 요청 없음 · 오프라인 단일 HTML 유지).
- 투영: Equirectangular, 경도 -165°~195° → x 0~1000, 위도 84°~-60° → y 12~490 (viewBox="0 12 1000 478").
  기존 지도 좌표계와 같은 viewBox 안에서 수평·수직이 모두 정합한다.
- 생성 결과: MAP_SHAPES(22개 국가) · KOREA_WHOLE_PATH(남+북) · MAP_CITIES(도시 좌표) · MAP_CONTINENTS(비플레이 배경 육지)
- 다시 실행해도 같은 결과(멱등): index.html 의 '// ===== 세계지도 데이터 ...' ~ 'const KOREA_WHOLE_PATH' 블록을 교체한다.
"""
import json
import math
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'map-src', 'countries-110m.json')
URL = 'https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json'
HTML = os.path.join(HERE, 'index.html')

# --- 투영 (Equirectangular) ---
LON0, LON1 = -165.0, 195.0
LAT_TOP, LAT_BOT = 84.0, -60.0
VB_X, VB_Y, VB_W, VB_H = 0.0, 12.0, 1000.0, 478.0
SX = VB_W / (LON1 - LON0)
SY = VB_H / (LAT_TOP - LAT_BOT)


def project(lon, lat):
    return ((lon - LON0) * SX + VB_X, (LAT_TOP - lat) * SY + VB_Y)


# 게임 국가 id → (world-atlas ISO numeric id, 다각형 필터)
COUNTRIES = {
    'usa':         ('840', None),
    'uk':          ('826', None),
    'france':      ('250', lambda ring: sum(p[1] for p in ring) / len(ring) > 40.0),  # 본토·코르시카만 (프랑스령 기아나 제외)
    'germany':     ('276', None),
    'russia':      ('643', None),
    'china':       ('156', None),
    'taiwan':      ('158', None),
    'korea':       ('410', None),
    'north_korea': ('408', None),
    'italy':       ('380', None),
    'ottoman':     ('792', None),   # 튀르키예 = 오스만 제국 핵심 영역
    'austria':     ('040', None),
    'spain':       ('724', None),
    'india':       ('356', None),
    'brazil':      ('076', None),
    'canada':      ('124', None),
    'australia':   ('036', None),
    'iran':        ('364', None),
    'saudi':       ('682', None),
    'egypt':       ('818', None),
    'mexico':      ('484', None),
    'japan':       ('392', None),
    # 2026-12-23 신규 10개국 (21 → 31개국)
    'poland':      ('616', None),
    'netherlands': ('528', None),
    'sweden':      ('752', None),
    'portugal':    ('620', None),
    'greece':      ('300', None),
    'vietnam':     ('704', None),
    'indonesia':   ('360', None),
    'argentina':   ('032', None),
    'south_africa':('710', None),
    'ukraine':     ('804', None),
    # 2026-12-25 신규 6개국 (31 → 37개국)
    'ethiopia':    ('231', None),
    'thailand':    ('764', None),
    'philippines': ('608', None),
    'chile':       ('152', None),
    'finland':     ('246', None),
    'new_zealand': ('554', None),
    # 2026-12-26 신규 3개국 (37 → 40개국)
    'iraq':        ('368', None),
    'israel':      ('376', None),
    'syria':       ('760', None),
    # 2026-12-27 신규 국가 (40 → 41개국)
    'afghanistan': ('004', None),
}

# 게임 국가별 색·약칭은 기존 MAP_SHAPES 그대로 유지한다.
COLORS = {
    'usa': '#2563eb', 'uk': '#38bdf8', 'france': '#6366f1', 'germany': '#94a3b8', 'russia': '#a21caf',
    'china': '#dc2626', 'taiwan': '#2563eb', 'korea': '#14b8a6', 'north_korea': '#dc2626',
    'italy': '#16a34a', 'ottoman': '#b45309', 'austria': '#eab308', 'spain': '#f97316',
    'india': '#ea580c', 'brazil': '#65a30d', 'canada': '#ef4444', 'australia': '#f59e0b',
    'iran': '#059669', 'saudi': '#16a34a', 'egypt': '#d97706', 'mexico': '#65a30d', 'japan': '#ec4899',
    'poland': '#e11d48', 'netherlands': '#f97316', 'sweden': '#0ea5e9', 'portugal': '#16a34a', 'greece': '#3b82f6',
    'vietnam': '#dc2626', 'indonesia': '#d946ef', 'argentina': '#67e8f9', 'south_africa': '#a3e635', 'ukraine': '#facc15',
    'ethiopia': '#22c55e', 'thailand': '#f43f5e', 'philippines': '#0ea5e9', 'chile': '#ef4444', 'finland': '#60a5fa', 'new_zealand': '#14b8a6',
    'iraq': '#d97706', 'israel': '#38bdf8', 'syria': '#a78bfa',
    'afghanistan': '#7c3aed',
}
SHORTS = {
    'usa': '미국', 'uk': '영국', 'france': '프랑스', 'germany': '독일', 'russia': '러시아', 'china': '중국',
    'taiwan': '대만', 'korea': '한국', 'north_korea': '북한', 'italy': '이탈리아', 'ottoman': '오스만',
    'austria': '오스트리아', 'spain': '스페인', 'india': '인도', 'brazil': '브라질', 'canada': '캐나다',
    'australia': '호주', 'iran': '이란', 'saudi': '사우디', 'egypt': '이집트', 'mexico': '멕시코', 'japan': '일본',
    'poland': '폴란드', 'netherlands': '네덜란드', 'sweden': '스웨덴', 'portugal': '포르투갈', 'greece': '그리스',
    'vietnam': '베트남', 'indonesia': '인도네시아', 'argentina': '아르헨티나', 'south_africa': '남아공', 'ukraine': '우크라이나',
    'ethiopia': '에티오피아', 'thailand': '태국', 'philippines': '필리핀', 'chile': '칠레', 'finland': '핀란드', 'new_zealand': '뉴질랜드',
    'iraq': '이라크', 'israel': '이스라엘', 'syria': '시리아',
    'afghanistan': '아프가니스탄',
}

# 라벨 위치(label = SVG 좌표계 x,y 기준선) · 글자 크기 · 지시선 끝점(경도,위도)
LABELS = {
    'usa':         {'label': (165, 185), 'fs': 22},
    'canada':      {'label': (178, 70), 'fs': 19},
    'mexico':      {'label': (112, 262), 'fs': 16, 'leader': (-102.5, 23.0)},
    'brazil':      {'label': (305, 340), 'fs': 20},
    'uk':          {'label': (360, 100), 'fs': 17, 'leader': (-2.3, 54.5)},
    'france':      {'label': (348, 136), 'fs': 17, 'leader': (2.3, 46.5)},
    'spain':       {'label': (330, 166), 'fs': 15, 'leader': (-3.7, 40.2)},
    'germany':     {'label': (488, 68), 'fs': 17, 'leader': (10.4, 51.2)},
    'austria':     {'label': (500, 152), 'fs': 13, 'leader': (14.1, 47.5)},
    'italy':       {'label': (394, 190), 'fs': 16, 'leader': (12.5, 42.8)},
    'ottoman':     {'label': (622, 140), 'fs': 16, 'leader': (35.0, 39.0)},
    'egypt':       {'label': (504, 248), 'fs': 16, 'leader': (30.0, 27.0)},
    'saudi':       {'label': (588, 232), 'fs': 15},
    'iran':        {'label': (612, 180), 'fs': 15},
    'russia':      {'label': (694, 66), 'fs': 24},
    'china':       {'label': (733, 202), 'fs': 23},
    'india':       {'label': (660, 252), 'fs': 16},
    'north_korea': {'label': (760, 122), 'fs': 16, 'leader': (127.8, 40.4)},
    'korea':       {'label': (778, 232), 'fs': 17, 'leader': (127.5, 36.4)},
    'taiwan':      {'label': (848, 240), 'fs': 16, 'leader': (121.0, 23.7)},
    'japan':       {'label': (900, 150), 'fs': 18, 'leader': (138.5, 36.5)},
    'australia':   {'label': (828, 386), 'fs': 19},
    # 신규 10개국 라벨 (기존 라벨과 겹치지 않게 지시선 배치)
    'sweden':      {'label': (440, 50), 'fs': 14, 'leader': (15.5, 60.2)},
    'netherlands': {'label': (420, 96), 'fs': 12, 'leader': (5.3, 52.2)},
    'poland':      {'label': (542, 86), 'fs': 14, 'leader': (19.0, 52.0)},
    'ukraine':     {'label': (566, 112), 'fs': 12, 'leader': (32.0, 49.5)},
    'portugal':    {'label': (318, 196), 'fs': 12, 'leader': (-8.2, 39.5)},
    'greece':      {'label': (498, 190), 'fs': 13, 'leader': (22.5, 38.5)},
    'vietnam':     {'label': (720, 281), 'fs': 12, 'leader': (108.0, 14.5)},
    'indonesia':   {'label': (786, 320), 'fs': 13, 'leader': (113.0, -2.0)},
    'argentina':   {'label': (318, 420), 'fs': 14},
    'south_africa':{'label': (504, 400), 'fs': 12, 'leader': (25.5, -29.0)},
    # 신규 6개국 라벨 (2026-12-25)
    'ethiopia':    {'label': (600, 300), 'fs': 13, 'leader': (42.0, 9.0)},
    'thailand':    {'label': (668, 224), 'fs': 11, 'leader': (100.5, 14.5)},
    'philippines': {'label': (868, 286), 'fs': 11, 'leader': (122.0, 12.5)},
    'chile':       {'label': (210, 420), 'fs': 13, 'leader': (-70.7, -33.5)},
    'finland':     {'label': (468, 124), 'fs': 11, 'leader': (25.5, 62.5)},
    'new_zealand': {'label': (912, 452), 'fs': 12, 'leader': (173.0, -41.0)},
    # 신규 3개국 라벨 (2026-12-26) — 좁은 레반트·메소포타미아에 몰려 있어 지시선으로 분산
    'iraq':        {'label': (614, 206), 'fs': 11, 'leader': (44.0, 33.0)},
    'israel':      {'label': (468, 214), 'fs': 10, 'leader': (34.9, 31.8)},
    'syria':       {'label': (557, 191), 'fs': 11, 'leader': (38.0, 35.0)},
    # 2026-12-27 신규 국가 라벨 — 중앙아시아·남아시아 사이, 지시선으로 카불 북동쪽에 연결
    'afghanistan': {'label': (706, 174), 'fs': 10, 'leader': (66.0, 34.0)},
}

# 도시 좌표(이름, 경도, 위도) — 첫 번째가 수도(★). 기존 MAP_CITIES와 같은 이름·순서.
CITIES = {
    'germany': [('베를린', 13.40, 52.52), ('함부르크', 10.00, 53.55), ('뮌헨', 11.58, 48.14), ('쾰른', 6.96, 50.94)],
    'uk': [('런던', -0.13, 51.51), ('리버풀', -2.98, 53.41), ('에든버러', -3.19, 55.95), ('포츠머스', -1.09, 50.80)],
    'france': [('파리', 2.35, 48.86), ('리옹', 4.84, 45.76), ('마르세유', 5.37, 43.30), ('보르도', -0.58, 44.84)],
    'russia': [('모스크바', 37.62, 55.76), ('상트페테르부르크', 30.31, 59.94), ('키예프', 30.52, 50.45), ('블라디보스토크', 131.89, 43.12)],
    'usa': [('워싱턴', -77.04, 38.90), ('뉴욕', -74.01, 40.71), ('시카고', -87.63, 41.88), ('샌프란시스코', -122.42, 37.77)],
    'japan': [('도쿄', 139.69, 35.69), ('오사카', 135.50, 34.69), ('나고야', 136.91, 35.18), ('후쿠오카', 130.40, 33.59)],
    'korea': [('한성(서울)', 126.98, 37.57), ('부산', 129.08, 35.18), ('인천', 126.71, 37.46), ('대전', 127.38, 36.35)],
    'north_korea': [('평양', 125.75, 39.02), ('개성', 126.55, 37.97), ('함흥', 127.54, 39.92), ('신의주', 124.42, 40.10)],
    'china': [('베이징', 116.40, 39.90), ('상하이', 121.47, 31.23), ('광저우', 113.26, 23.13), ('우한', 114.31, 30.59)],
    'taiwan': [('타이베이', 121.56, 25.03), ('타이중', 120.68, 24.14), ('가오슝', 120.31, 22.62), ('타이난', 120.21, 22.99)],
    'italy': [('로마', 12.50, 41.90), ('밀라노', 9.19, 45.46), ('나폴리', 14.27, 40.85), ('토리노', 7.69, 45.07)],
    'ottoman': [('이스탄불', 28.98, 41.01), ('앙카라', 32.85, 39.93), ('이즈미르', 27.14, 38.42), ('트라브존', 39.72, 41.00)],
    'austria': [('빈', 16.37, 48.21), ('프라하', 14.42, 50.08), ('부다페스트', 19.04, 47.50), ('트리에스테', 13.77, 45.65)],
    'spain': [('마드리드', -3.70, 40.42), ('바르셀로나', 2.17, 41.39), ('발렌시아', -0.38, 39.47), ('세비야', -5.98, 37.39)],
    'india': [('뉴델리', 77.21, 28.61), ('뭄바이', 72.88, 19.08), ('콜카타', 88.36, 22.57), ('첸나이', 80.27, 13.08)],
    'brazil': [('브라질리아', -47.88, -15.79), ('상파울루', -46.63, -23.55), ('리우데자네이루', -43.17, -22.91), ('살바도르', -38.50, -12.97)],
    'canada': [('오타와', -75.70, 45.42), ('토론토', -79.38, 43.65), ('몬트리올', -73.57, 45.50), ('밴쿠버', -123.12, 49.28)],
    'australia': [('캔버라', 149.13, -35.28), ('시드니', 151.21, -33.87), ('멜버른', 144.96, -37.81), ('퍼스', 115.86, -31.95)],
    'iran': [('테헤란', 51.39, 35.69), ('이스파한', 51.67, 32.65), ('마슈하드', 59.61, 36.30), ('타브리즈', 46.29, 38.08)],
    'saudi': [('리야드', 46.72, 24.69), ('제다', 39.17, 21.49), ('메카', 39.83, 21.39), ('담맘', 50.10, 26.43)],
    'egypt': [('카이로', 31.24, 30.04), ('알렉산드리아', 29.92, 31.20), ('기자', 31.21, 30.01), ('포트사이드', 32.30, 31.26)],
    'mexico': [('멕시코시티', -99.13, 19.43), ('과달라하라', -103.35, 20.66), ('몬테레이', -100.32, 25.69), ('베라크루스', -96.13, 19.17)],
    'poland': [('바르샤바', 21.01, 52.23), ('크라쿠프', 19.94, 50.06), ('그단스크', 18.65, 54.35), ('우치', 19.46, 51.76)],
    'netherlands': [('암스테르담', 4.90, 52.37), ('로테르담', 4.48, 51.92), ('헤이그', 4.30, 52.07), ('위트레흐트', 5.12, 52.09)],
    'sweden': [('스톡홀름', 18.07, 59.33), ('예테보리', 11.97, 57.71), ('말뫼', 13.00, 55.61), ('웁살라', 17.64, 59.86)],
    'portugal': [('리스본', -9.14, 38.72), ('포르투', -8.61, 41.15), ('코임브라', -8.41, 40.21), ('브라가', -8.43, 41.55)],
    'greece': [('아테네', 23.73, 37.98), ('테살로니키', 22.94, 40.64), ('파트라', 21.73, 38.25), ('이라클리오', 25.14, 35.34)],
    'vietnam': [('하노이', 105.85, 21.03), ('호찌민', 106.63, 10.82), ('하이퐁', 106.69, 20.86), ('다낭', 108.20, 16.05)],
    'indonesia': [('자카르타', 106.85, -6.21), ('수라바야', 112.75, -7.25), ('메단', 98.67, 3.59), ('반둥', 107.61, -6.91)],
    'argentina': [('부에노스아이레스', -58.38, -34.60), ('로사리오', -60.64, -32.95), ('코르도바', -64.18, -31.42), ('멘도사', -68.85, -32.89)],
    'south_africa': [('프리토리아', 28.19, -25.75), ('케이프타운', 18.42, -33.92), ('더반', 31.02, -29.86), ('요하네스버그', 28.05, -26.20)],
    'ukraine': [('키이우', 30.52, 50.45), ('하르키우', 36.23, 49.99), ('오데사', 30.73, 46.48), ('리비우', 24.03, 49.84)],
    'ethiopia': [('아디스아바바', 38.74, 9.03), ('디레다와', 41.87, 9.59), ('곤다르', 37.47, 12.60), ('메켈레', 39.47, 13.50)],
    'thailand': [('방콕', 100.50, 13.75), ('치앙마이', 98.98, 18.79), ('푸껫', 98.39, 7.88), ('콘깬', 102.83, 16.43)],
    'philippines': [('마닐라', 120.98, 14.60), ('세부', 123.89, 10.32), ('다바오', 125.46, 7.19), ('일로일로', 122.56, 10.72)],
    'chile': [('산티아고', -70.67, -33.45), ('발파라이소', -71.62, -33.05), ('안토파가스타', -70.40, -23.65), ('콘셉시온', -73.05, -36.83)],
    'finland': [('헬싱키', 24.94, 60.17), ('투르쿠', 22.27, 60.45), ('탐페레', 23.76, 61.50), ('오울루', 25.47, 65.01)],
    'new_zealand': [('웰링턴', 174.78, -41.29), ('오클랜드', 174.76, -36.85), ('크라이스트처치', 172.64, -43.53), ('더니딘', 170.50, -45.87)],
    'iraq': [('바그다드', 44.36, 33.32), ('바스라', 47.78, 30.51), ('모술', 43.13, 36.34), ('아르빌', 44.01, 36.19)],
    'israel': [('예루살렘', 35.22, 31.78), ('텔아비브', 34.78, 32.09), ('하이파', 34.99, 32.79), ('베어셰바', 34.79, 31.25)],
    'syria': [('다마스쿠스', 36.29, 33.51), ('알레포', 37.13, 36.20), ('홈스', 36.71, 34.73), ('라타키아', 35.79, 35.53)],
    'afghanistan': [('카불', 69.21, 34.56), ('칸다하르', 65.71, 31.61), ('헤라트', 62.20, 34.35), ('마자르이샤리프', 67.11, 36.71)],
}

# 배경 육지(비플레이 지역) 묶음 라벨: 대륙별로 path 문자열을 나눠 넣는다 (진단·유지보수용).
BG_GROUPS = [
    ('africa', lambda lon, lat: -20 < lon < 55 and lat < 36 and lat > -40),
    ('europe', lambda lon, lat: -12 < lon < 50 and 35 < lat < 72),
    ('asia', lambda lon, lat: 25 < lon < 150 and 5 < lat < 75),
    ('oceania', lambda lon, lat: 110 < lon < 180 and lat < 0),
    ('north_america', lambda lon, lat: -170 < lon < -50 and lat > 10),
    ('south_america', lambda lon, lat: -85 < lon < -30 and lat < 15),
    ('other', lambda lon, lat: True),
]


def load_topo():
    if not os.path.exists(SRC):
        os.makedirs(os.path.dirname(SRC), exist_ok=True)
        print('downloading', URL)
        urllib.request.urlretrieve(URL, SRC)
    return json.load(open(SRC, encoding='utf-8'))


def decode_arcs(topo):
    tr = topo['transform']
    sx, sy = tr['scale']
    tx, ty = tr['translate']
    out = []
    for arc in topo['arcs']:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        out.append(pts)
    return out


def ring_points(arcs, idxs):
    out = []
    for k, idx in enumerate(idxs):
        a = arcs[~idx][::-1] if idx < 0 else arcs[idx]
        if k > 0 and out and a and out[-1] == a[0]:
            out.extend(a[1:])
        else:
            out.extend(a)
    return out


def geometry_polys(arcs, g):
    if g['type'] == 'Polygon':
        return [[ring_points(arcs, r) for r in g['arcs']]]
    if g['type'] == 'MultiPolygon':
        return [[ring_points(arcs, r) for r in poly] for poly in g['arcs']]
    return []


def rdp(pts, eps):
    """Douglas-Peucker (열린 폴리라인)."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        ax, ay = pts[a]
        bx, by = pts[b]
        dx, dy = bx - ax, by - ay
        den = math.hypot(dx, dy)
        best = -1.0
        bi = -1
        for i in range(a + 1, b):
            px, py = pts[i]
            if den == 0:
                d = math.hypot(px - ax, py - ay)
            else:
                d = abs(dx * (ay - py) - dy * (ax - px)) / den
            if d > best:
                best = d
                bi = i
        if best > eps:
            keep[bi] = True
            stack.append((a, bi))
            stack.append((bi, b))
    return [p for p, k in zip(pts, keep) if k]


def ring_area(pts):
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def fmt(v):
    s = ('%.1f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def unwrap_ring(ring):
    """날짜변경선(±180°)을 넘나드는 링을 연속 경도로 펼치고, 우리 경도 범위(-165~195) 안으로 옮긴다."""
    out = [tuple(ring[0])]
    for lon, lat in ring[1:]:
        prev = out[-1][0]
        while lon - prev > 180.0:
            lon -= 360.0
        while lon - prev < -180.0:
            lon += 360.0
        out.append((lon, lat))
    mean = sum(p[0] for p in out) / len(out)
    if mean < LON0:
        out = [(p[0] + 360.0, p[1]) for p in out]
    elif mean > LON1:
        out = [(p[0] - 360.0, p[1]) for p in out]
    return out


def ring_to_d(ring, eps, min_area):
    ring = unwrap_ring(ring)
    pts = [project(lon, lat) for lon, lat in ring]
    if len(pts) >= 2 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return None
    # 닫힌 링: 가장 먼 두 점을 잡아 두 조각으로 나눠 단순화
    p0 = pts[0]
    far = max(range(1, len(pts)), key=lambda i: (pts[i][0] - p0[0]) ** 2 + (pts[i][1] - p0[1]) ** 2)
    a = rdp(pts[:far + 1], eps)
    b = rdp(pts[far:] + [pts[0]], eps)
    simp = a[:-1] + b[:-1]
    if len(simp) < 3 or ring_area(simp) < min_area:
        return None
    return 'M' + 'L'.join(fmt(x) + ',' + fmt(y) for x, y in simp) + 'Z'


def polys_to_d(polys, eps, min_area):
    parts = []
    for poly in polys:
        for ring in poly:  # 외곽선만 (110m 데이터는 섬이 별도 폴리곤)
            d = ring_to_d(ring, eps, min_area)
            if d:
                parts.append(d)
    return ''.join(parts)


def js_str(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'") + "'"


def build(html):
    topo = load_topo()
    arcs = decode_arcs(topo)
    geos = topo['objects']['countries']['geometries']

    by_iso = {}
    for g in geos:
        by_iso.setdefault(g.get('id'), []).append(g)

    shapes = {}
    modeled_iso = set()
    bg_extra_polys = []  # 프랑스령 기아나처럼 모델링 국가지만 게임 영역 밖인 조각
    used_geos = set()

    for nid, (iso, flt) in COUNTRIES.items():
        glist = by_iso.get(iso) or []
        if not glist:
            sys.exit('ISO %s (%s) not found in world-atlas' % (iso, nid))
        polys = []
        for g in glist:
            for poly in geometry_polys(arcs, g):
                if flt is None or flt(poly[0]):
                    polys.append(poly)
                else:
                    bg_extra_polys.append(poly)
        polys = [[unwrap_ring(r) for r in poly] for poly in polys]
        d = polys_to_d(polys, 0.28, 1.0)
        if not d:
            sys.exit('empty geometry for %s' % nid)
        shapes[nid] = d
        modeled_iso.add(iso)
        used_geos.add(g.get('id'))

    # 배경 육지: 모델링하지 않은 모든 국가(남극 제외) + 모델링 국가의 영역 밖 조각
    groups = {name: [] for name, _ in BG_GROUPS}
    bg_pts = 0
    for g in geos:
        iso = g.get('id')
        name = (g.get('properties') or {}).get('name', '')
        if iso == '010' or 'Antarctica' in name:
            continue
        if iso in modeled_iso:
            continue
        for poly in geometry_polys(arcs, g):
            ring = unwrap_ring(poly[0])
            lon = sum(p[0] for p in ring) / len(ring)
            lat = sum(p[1] for p in ring) / len(ring)
            if lat < -58 or lat > 84.5:
                continue
            d = polys_to_d([poly], 0.35, 2.2)
            if not d:
                continue
            bg_pts += len(ring)
            for gname, pred in BG_GROUPS:
                if pred(lon, lat):
                    groups[gname].append(d)
                    break
    for poly in bg_extra_polys:
        d = polys_to_d([poly], 0.35, 2.2)
        if d:
            ring = unwrap_ring(poly[0])
            lat = sum(p[1] for p in ring) / len(ring)
            if lat < 15:
                groups['south_america'].append(d)
            else:
                groups['other'].append(d)

    continents = [''.join(groups[name]) for name, _ in BG_GROUPS if groups[name]]

    # ---- JS 데이터 블록 ----
    out = []
    out.append('// ===== 세계지도 데이터 (Natural Earth 110m · world-atlas countries-110m, 퍼블릭 도메인) =====')
    out.append('// 투영: Equirectangular — 경도 -165°~195° → x 0~1000, 위도 84°~-60° → y 12~490 (viewBox 0 12 1000 478).')
    out.append('// 생성: make_map.py (빌드 시점에 내려받아 인라인 SVG path 로만 포함 — 런타임 외부 요청 없음).')
    out.append('const MAP_SHAPES = {')
    for nid in COUNTRIES:
        lab = LABELS.get(nid, {'label': (500, 250), 'fs': 16})
        parts = ["d:%s" % js_str(shapes[nid]), 'label:[%s,%s]' % (lab['label'][0], lab['label'][1]),
                 'fs:%s' % lab.get('fs', 16), "color:%s" % js_str(COLORS[nid]), "short:%s" % js_str(SHORTS[nid])]
        if 'leader' in lab:
            lx, ly = project(*lab['leader'])
            parts.append('leader:[%s,%s]' % (fmt(lx), fmt(ly)))
        out.append("    %s: { %s }," % (nid, ', '.join(parts)))
    out.append('};')
    out.append("const KOREA_WHOLE_PATH = %s + %s;" % (js_str(shapes['korea']), js_str(shapes['north_korea'])))
    out.append('const MAP_CITIES = {')
    for nid, cities in CITIES.items():
        js = []
        for name, lon, lat in cities:
            x, y = project(lon, lat)
            js.append("[%s,%s,%s]" % (js_str(name), fmt(x), fmt(y)))
        out.append("    %s: [%s]," % (nid, ', '.join(js)))
    out.append('};')
    out.append('const MAP_CONTINENTS = [')
    for d in continents:
        out.append('    %s,' % js_str(d))
    out.append('];')
    out.append("const SEA_NAMES = { germany:'북해', uk:'영국 해협', france:'지중해', russia:'발트해·태평양', usa:'대서양·태평양', japan:'동해', korea:'황해·동해', north_korea:'황해·동해', china:'남중국해', taiwan:'대만 해협', italy:'지중해', ottoman:'에게해·흑해', austria:'아드리아해', spain:'지중해·대서양', india:'인도양', brazil:'대서양', canada:'북대서양·북극해', australia:'태평양·인도양', iran:'페르시아만', saudi:'홍해·페르시아만', egypt:'지중해·홍해', mexico:'태평양·멕시코만', poland:'발트해', netherlands:'북해', sweden:'발트해', portugal:'대서양', greece:'에게해·지중해', vietnam:'남중국해', indonesia:'자바해·인도양', argentina:'남대서양', south_africa:'희망봉·인도양', ukraine:'흑해', ethiopia:'홍해·아덴만', thailand:'남중국해·안다만해', philippines:'필리핀해·남중국해', chile:'태평양·남극해', finland:'발트해', new_zealand:'태즈먼해·태평양', iraq:'페르시아만', israel:'지중해·홍해', syria:'지중해', afghanistan:'내륙국 · 산악 보급로' };")

    block = '\n'.join(out) + '\n'
    return block, shapes, continents


def main():
    html = open(HTML, encoding='utf-8').read()
    block, shapes, continents = build(html)

    pat = re.compile(
        r"// ===== 세계지도 데이터[^\n]*\n.*?\nconst SEA_NAMES = [^\n]*\n",
        re.S,
    )
    if not pat.search(html):
        # 첫 적용: 기존(손그림) 데이터 블록을 찾는다
        pat = re.compile(
            r"// ===== 세계지도 \(인라인 SVG · 외부 참조 없음\) =====\nconst MAP_SHAPES = \{.*?\nconst KOREA_WHOLE_PATH = [^\n]*\n",
            re.S,
        )
    m = pat.search(html)
    if not m:
        sys.exit('지도 데이터 블록을 찾지 못했습니다')
    new_html = html[:m.start()] + block + html[m.end():]
    open(HTML, 'w', encoding='utf-8').write(new_html)

    total_d = sum(len(v) for v in shapes.values()) + sum(len(d) for d in continents)
    print('MAP_SHAPES countries:', len(shapes))
    for k, v in shapes.items():
        print('  %-12s %6d chars' % (k, len(v)))
    print('MAP_CONTINENTS chunks:', len(continents), 'chars:', sum(len(d) for d in continents))
    print('total inline path chars:', total_d, '· html bytes:', len(new_html.encode('utf-8')))


if __name__ == '__main__':
    main()
