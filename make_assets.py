#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""세계대전 : 슈퍼파워 1870 — 밝은 아이콘 파생 이미지 · OG · 스토어 그래픽 일괄 생성 (2026-12-20).

원본 아이콘: work/world-conquest-1870/icon-candidates/icon-v1-commander.png (1024×1024, images 생성·육안 검수)
출력:
  icons/            icon-1024/512/192 · maskable-512/192(78% 안전영역) · apple-touch-180 · favicon-16/32/48
  og-image.png      1200×630 OG 카드
  onestore-assets/  icon-512x512.png · graphic-1024x578.png
  toss-assets/      toss-icon-600.png
  ms-store/listing/ app-icon-300x300.png · app-icon-150x150.png · app-icon-71x71.png
                    poster-720x1080.png · box-art-1080x1080.png · package-logo-1024.png
"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MASTER = os.path.join(HERE, "icon-candidates", "icon-v1-commander.png")
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"

TITLE = "세계대전 : 슈퍼파워 1870"
SHORT = "슈퍼파워 1870"


def square(img, size, scale=1.0):
    canvas = img.resize((size, size), Image.LANCZOS)
    if scale >= 0.999:
        return canvas
    bg = canvas.getpixel((1, 1))
    out = Image.new("RGB", (size, size), bg)
    inner = int(round(size * scale))
    off = (size - inner) // 2
    out.paste(canvas.resize((inner, inner), Image.LANCZOS), (off, off))
    return out


def font(size):
    return ImageFont.truetype(FONT, size)


def make_icons(src):
    d = os.path.join(HERE, "icons")
    os.makedirs(d, exist_ok=True)
    src.save(os.path.join(d, "icon-1024.png"), optimize=True)
    for size in (512, 192):
        square(src, size).save(os.path.join(d, "icon-%d.png" % size), optimize=True)
    for size in (512, 192):
        square(src, size, 0.78).save(os.path.join(d, "icon-maskable-%d.png" % size), optimize=True)
    square(src, 180).save(os.path.join(d, "apple-touch-icon-180.png"), optimize=True)
    for size in (16, 32, 48):
        square(src, size).save(os.path.join(d, "favicon-%d.png" % size), optimize=True)


def gradient_bg(w, h, top, bot):
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return img


def wrap(d, text, fnt, maxw):
    words = text.split(" ")
    line, lines = "", []
    for w in words:
        cand = (line + " " + w).strip()
        if d.textlength(cand, font=fnt) <= maxw:
            line = cand
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def draw_bold(d, xy, text, size, fill, stroke=2):
    d.text(xy, text, font=font(size), fill=fill, stroke_width=stroke, stroke_fill=fill)


def make_og(src):
    W, H = 1200, 630
    bg_top, bg_bot = (10, 18, 33), (24, 36, 64)
    accent = (245, 158, 11)
    accent_soft = (66, 48, 20)
    white = (247, 250, 255)
    muted = (176, 190, 212)
    img = gradient_bg(W, H, bg_top, bg_bot).convert("RGBA")
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, W, 40):
        gd.line([(x, 0), (x, H)], fill=(255, 255, 255, 8))
    for y in range(0, H, 40):
        gd.line([(0, y), (W, y)], fill=(255, 255, 255, 8))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([-260, -300, 640, 380], fill=(245, 158, 11, 52))
    img = Image.alpha_composite(Image.alpha_composite(img, grid), glow)

    # 아이콘 (오른쪽)
    ic = src.resize((380, 380), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (380, 380), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 379, 379], radius=72, fill=255)
    img.paste(ic, (760, 125), mask)

    d = ImageDraw.Draw(img)
    x = 64
    d.rounded_rectangle([x, 56, x + 76, 132], radius=20, fill=accent)
    bw = d.textlength("戰", font=font(42))
    d.text((x + 38 - bw / 2, 72), "戰", font=font(42), fill=(15, 23, 42))
    draw_bold(d, (x + 96, 62), "무료 웹게임 · 세계대전 전략 시뮬레이션", 32, white, 1)
    d.text((x + 96, 102), "CHEMTECH WEBTOOLS", font=font(20), fill=muted)

    y = 196
    draw_bold(d, (x, y), "세계대전 : 슈퍼파워 1870", 64, white, 3)
    y += 92
    draw_bold(d, (x, y), "2030 세계 패권을 노려라", 48, (251, 191, 36), 2)
    y += 82
    for ln in wrap(d, "1870년 조선·독일·미국·오스만… 21개국 중 하나를 골라 정책·외교·전쟁으로 세계 패권국까지 키우는 역사 시뮬레이션", font(27), 660)[:3]:
        d.text((x, y), ln, font=font(27), fill=muted)
        y += 38
    y += 14
    cx = x
    for c in ("시나리오 6종", "플레이 21개국", "정밀 세계지도", "무료 · 설치 없음"):
        tw = d.textlength(c, font=font(23))
        d.rounded_rectangle([cx, y, cx + tw + 34, y + 46], radius=23, fill=accent_soft)
        d.text((cx + 17, y + 8), c, font=font(23), fill=(254, 240, 199))
        cx += tw + 44
    d.line([(x, H - 88), (W - 64, H - 88)], fill=(255, 255, 255, 30), width=1)
    d.text((x, H - 62), "mkkplus1-star.github.io/world-conquest-1870/", font=font(24), fill=muted)
    d.text((W - 64 - d.textlength("무료 · 설치 없이", font=font(24)), H - 62), "무료 · 설치 없이", font=font(24), fill=accent)
    img.convert("RGB").save(os.path.join(HERE, "og-image.png"), optimize=True)


def make_onestore(src):
    d = os.path.join(HERE, "onestore-assets")
    os.makedirs(d, exist_ok=True)
    square(src, 512).save(os.path.join(d, "icon-512x512.png"), optimize=True)

    W, H = 1024, 578
    bg = gradient_bg(W, H, (15, 23, 42), (30, 41, 59))
    dd = ImageDraw.Draw(bg)
    ic = square(src, 420)
    mask = Image.new("L", (420, 420), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 419, 419], radius=84, fill=255)
    bg.paste(ic, (56, 79), mask)

    x = 516
    draw_bold(dd, (x, 126), "세계대전 :", 50, (255, 255, 255), 2)
    draw_bold(dd, (x, 186), "슈퍼파워 1870", 54, (251, 191, 36), 2)
    dd.text((x, 272), "1870 열강의 시대 → 2030 세계 패권", font=font(27), fill=(226, 232, 240))
    dd.text((x, 330), "시나리오 6종 · 플레이 국가 21개국", font=font(25), fill=(203, 213, 225))
    dd.text((x, 372), "정책·외교·전쟁 역사 시뮬레이션", font=font(25), fill=(203, 213, 225))
    dd.text((x, 414), "실제 해안선·국경 세계지도", font=font(25), fill=(203, 213, 225))
    dd.text((x, 476), "무료 · 설치 없음 · 광고 시청은 선택", font=font(24), fill=(148, 163, 184))
    bg.save(os.path.join(d, "graphic-1024x578.png"), optimize=True)


def make_toss(src):
    d = os.path.join(HERE, "toss-assets")
    os.makedirs(d, exist_ok=True)
    square(src, 600).save(os.path.join(d, "toss-icon-600.png"), optimize=True)


def make_ms(src):
    d = os.path.join(HERE, "ms-store", "listing")
    os.makedirs(d, exist_ok=True)
    for size in (300, 150, 71):
        square(src, size).save(os.path.join(d, "app-icon-%dx%d.png" % (size, size)), optimize=True)
    square(src, 1024).save(os.path.join(d, "package-logo-1024.png"), optimize=True)

    # Box art 1080×1080
    box = gradient_bg(1080, 1080, (12, 30, 66), (6, 22, 48))
    ic = src.resize((700, 700), Image.LANCZOS)
    mask = Image.new("L", (700, 700), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 699, 699], radius=120, fill=255)
    box.paste(ic, (190, 70), mask)
    bd = ImageDraw.Draw(box)
    tt = "세계대전 : 슈퍼파워 1870"
    tw = bd.textlength(tt, font=font(64))
    bd.text(((1080 - tw) / 2, 812), tt, font=font(64), fill=(255, 255, 255), stroke_width=2, stroke_fill=(255, 255, 255))
    sub = "1870~2030 열강 지휘 시뮬레이션"
    sw = bd.textlength(sub, font=font(36))
    bd.text(((1080 - sw) / 2, 906), sub, font=font(36), fill=(251, 191, 36))
    box.save(os.path.join(d, "box-art-1080x1080.png"), optimize=True)

    # Poster 720×1080
    W, H = 720, 1080
    po = gradient_bg(W, H, (12, 30, 66), (6, 22, 48))
    ic2 = src.resize((560, 560), Image.LANCZOS)
    mask2 = Image.new("L", (560, 560), 0)
    ImageDraw.Draw(mask2).rounded_rectangle([0, 0, 559, 559], radius=100, fill=255)
    po.paste(ic2, (80, 70), mask2)
    pd = ImageDraw.Draw(po)
    for i, (txt, size, col, y) in enumerate([
        ("세계대전 :", 74, (255, 255, 255), 690),
        ("슈퍼파워 1870", 78, (251, 191, 36), 776),
    ]):
        tw = pd.textlength(txt, font=font(size))
        pd.text(((W - tw) / 2, y), txt, font=font(size), fill=col, stroke_width=2, stroke_fill=col)
    sub = "1870 조선·독일·미국·오스만… 21개국"
    sw = pd.textlength(sub, font=font(30))
    pd.text(((W - sw) / 2, 900), sub, font=font(30), fill=(203, 213, 225))
    sub2 = "2030 세계 패권국까지 키우는 역사 시뮬레이션"
    sw2 = pd.textlength(sub2, font=font(30))
    pd.text(((W - sw2) / 2, 946), sub2, font=font(30), fill=(203, 213, 225))
    po.save(os.path.join(d, "poster-720x1080.png"), optimize=True)


def main():
    src = Image.open(MASTER).convert("RGB")
    assert src.size == (1024, 1024), src.size
    make_icons(src)
    make_og(src)
    make_onestore(src)
    make_toss(src)
    make_ms(src)
    print("assets generated")


if __name__ == "__main__":
    main()
