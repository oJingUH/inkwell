#!/usr/bin/env python3
"""Inkwell companion habitats - pixel-art rail backdrops (owned by Episteme, art lane).

Builds 5 scenes x 3 times of day:
  public/assets/habitat/<id>-<tod>.png   224x680 (logical 112x340 drawn at 2x, nearest)
  public/assets/habitat/habitats.json    wall colour (top row) per variant
  assets_src/habitat_preview.png         contact sheet 3 cols (day/dusk/night) x 5 rows

Scenes:
  inky  - aquarium (water, light shafts, seaweed, sand, treasure chest)
  mochi - sunlit windowsill (window w/ sky, plant, cushion, wood floor)
  bloop - mossy forest floor (trunks, mist, ferns, mushrooms)
  watt  - charging nook (steel panels, LED strip, shelf + dock, grate floor)
  pip   - moonlit branch (sky, stars/moon, branch, leaves)

Run:  python assets_src/build_habitats.py
"""

from __future__ import annotations

import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "public", "assets", "habitat")

W, H = 112, 340
SCALE = 2
FLOOR = 272

TODS = ("day", "dusk", "night")


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(round(v))


def C(c):
    return (clamp(c[0]), clamp(c[1]), clamp(c[2]))


def lerp(a, b, t):
    return C((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t))


def mix(c, other, t):
    return lerp(c, other, t)


def tod_tint(c, tod):
    """Shift a base colour for the time of day."""
    if tod == "day":
        return lerp(c, (255, 250, 240), 0.08)
    if tod == "dusk":
        return lerp((c[0] * 0.88, c[1] * 0.84, c[2] * 0.84), (255, 150, 96), 0.20)
    return lerp((c[0] * 0.56, c[1] * 0.58, c[2] * 0.66), (44, 62, 132), 0.30)


def band(img, x0, y0, x1, y1, top, bot, bands=10):
    """Vertical gradient in a few discrete bands (keeps the pixel-art look)."""
    d = ImageDraw.Draw(img)
    h = max(1, y1 - y0)
    for i in range(bands):
        a = y0 + (h * i) // bands
        b = y0 + (h * (i + 1)) // bands - 1
        if b < a:
            b = a
        d.rectangle([x0, a, x1 - 1, b], fill=lerp(top, bot, i / max(1, bands - 1)))


def px(img, x, y, c):
    w, h = img.size
    if 0 <= x < w and 0 <= y < h:
        img.putpixel((x, y), (clamp(c[0]), clamp(c[1]), clamp(c[2]), clamp(c[3])) if len(c) == 4 else C(c))


def rect(img, x0, y0, x1, y1, c):
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=C(c))


def dither_band(img, x0, x1, y, c_top, c_bottom, seed=1, density=0.5):
    """One-row checker dither edge to break up a hard seam."""
    rnd = random.Random(seed)
    for x in range(x0, x1):
        r = rnd.random()
        if r < density / 2:
            px(img, x, y, c_top)
        elif r < density:
            px(img, x, y, c_bottom)


def stars(img, n, y0, y1, col, seed=3):
    rnd = random.Random(seed)
    for _ in range(n):
        x = rnd.randint(1, W - 2)
        y = rnd.randint(y0, y1)
        px(img, x, y, col)
        if rnd.random() < 0.18:
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                if rnd.random() < 0.5:
                    px(img, x + dx, y + dy, mix(col, (10, 14, 40), 0.55))


def cloud(img, cx, cy, w, c):
    rect(img, cx - w, cy, cx + w, cy + 3, c)
    rect(img, cx - w // 2 - 2, cy - 2, cx + w // 2 + 2, cy, c)
    rect(img, cx - w // 3, cy - 4, cx + w // 3, cy - 2, c)


def crescent(img, cx, cy, r, col, bg):
    d = ImageDraw.Draw(img)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=C(col))
    d.ellipse([cx - r + 3, cy - r - 1, cx + r + 3, cy + r - 1], fill=C(bg))


# --------------------------------------------------------------------------
# lighting / depth helpers (polish pass) — all additive blends, top row untouched
# --------------------------------------------------------------------------

def glow(img, cx, cy, r, col, strength=0.3, squash=1.0):
    """Soft radial light blend."""
    p = img.load()
    y0 = max(1, int(cy - r * squash))   # row 0 stays the wall colour
    y1 = min(H, int(cy + r * squash) + 1)
    x0 = max(0, int(cx - r))
    x1 = min(W, int(cx + r) + 1)
    for y in range(y0, y1):
        for x in range(x0, x1):
            dist = ((x - cx) ** 2 + ((y - cy) / max(0.05, squash)) ** 2) ** 0.5
            if dist < r:
                t = ((1.0 - dist / r) ** 2) * strength
                p[x, y] = lerp(p[x, y], col, t)


def pool(img, cx, cy, rx, ry, col, strength=0.25):
    """Elliptical light/shadow pool."""
    p = img.load()
    for y in range(max(1, int(cy - ry)), min(H, int(cy + ry) + 1)):
        for x in range(max(0, int(cx - rx)), min(W, int(cx + rx) + 1)):
            dist = ((x - cx) / max(0.5, rx)) ** 2 + ((y - cy) / max(0.5, ry)) ** 2
            if dist < 1.0:
                p[x, y] = lerp(p[x, y], col, strength * (1.0 - dist))


def beam(img, x_top, x_bot, y0, y1, width, col, strength=0.18):
    """Slanted light shaft: bright core fading to soft edges and with depth."""
    p = img.load()
    for y in range(max(1, y0), y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        cx = x_top + (x_bot - x_top) * t
        w = width * (0.55 + 0.65 * t)
        fade = 1.0 - 0.5 * t
        for x in range(max(0, int(cx - w)), min(W, int(cx + w) + 1)):
            dd = abs(x - cx) / max(0.5, w)
            if dd <= 1.0:
                p[x, y] = lerp(p[x, y], col, strength * fade * (1.0 - dd * dd))


def caustics(img, y0, y1, col, strength=0.22):
    """Wavy bright net cast on the seabed."""
    p = img.load()
    for y in range(max(0, y0), min(H, y1)):
        for x in range(W):
            a = math.sin(x * 0.31 + y * 0.17) + math.sin(x * 0.13 - y * 0.29 + 1.7)
            if a > 1.5:
                p[x, y] = lerp(p[x, y], col, strength)


def haze_column(img, y0, y1, col, top_a=0.0, bot_a=0.35):
    """Vertical haze veil (mist / atmospheric depth) with a smooth falloff."""
    p = img.load()
    for y in range(max(0, y0), min(H, y1)):
        t = (y - y0) / max(1, y1 - y0 - 1)
        a = top_a + (bot_a - top_a) * t
        for x in range(W):
            p[x, y] = lerp(p[x, y], col, a)


# --------------------------------------------------------------------------
# scenes
# --------------------------------------------------------------------------

def scene_inky(img, d, tod):
    top = tod_tint((28, 104, 122), tod)
    bot = tod_tint((8, 44, 64), tod)
    sand = tod_tint((196, 170, 118), tod)
    sand2 = tod_tint((158, 132, 88), tod)
    rock = tod_tint((86, 104, 112), tod)
    rock2 = tod_tint((56, 72, 82), tod)
    weed = tod_tint((54, 134, 88), tod)
    weed2 = tod_tint((30, 88, 62), tod)
    chest = tod_tint((150, 88, 50), tod)
    gold = tod_tint((236, 186, 86), tod)
    bub = tod_tint((204, 240, 244), tod)
    band(img, 0, 0, W, FLOOR, top, bot, bands=14)
    if tod == "night":
        pool(img, 56, 190, 104, 150, (34, 78, 108), 0.18)

    # light shafts: soft slanted beams with a bright core + depth fade
    shaft = mix(top, (255, 255, 255), 0.22)
    for sx, wd, s in ((10, 9, 0.26), (44, 12, 0.34), (76, 9, 0.26)):
        beam(img, sx, sx + 36, 0, FLOOR, wd, shaft, strength=s)
    # far reef silhouettes for depth (behind the decor)
    far = mix(bot, top, 0.28)
    for cx, cy, rx, ry in ((22, FLOOR - 4, 18, 26), (62, FLOOR + 2, 22, 16), (104, FLOOR - 12, 13, 30)):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=C(far))

    # bubbles (a few chunky 2x2 ones)
    rnd = random.Random(5)
    for _ in range(14):
        x = rnd.randint(6, W - 8)
        y = rnd.randint(24, FLOOR - 30)
        if 70 <= x <= 104 and 236 <= y <= 272:
            continue
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            px(img, x + dx, y + dy, bub)
        px(img, x, y, mix(bub, (255, 255, 255), 0.5))

    # floor: sand
    rect(img, 0, FLOOR, W, H, sand)
    dither_band(img, 0, W, FLOOR, bot, sand, seed=2, density=0.85)
    dither_band(img, 0, W, FLOOR + 1, sand2, sand, seed=7, density=0.5)
    rnd = random.Random(9)
    for _ in range(34):
        x = rnd.randint(2, W - 3)
        y = rnd.randint(FLOOR + 6, H - 3)
        px(img, x, y, sand2)
        if rnd.random() < 0.4:
            px(img, x + 1, y, sand2)
    # sand ripples
    for ry in (FLOOR + 16, FLOOR + 28, FLOOR + 44):
        for x in range(4, W - 4):
            if (x + ry) % 7 < 4:
                px(img, x, ry + int(round(math.sin(x / 9.0) * 1.5)), sand2)
    # caustic light net on the sand (stronger in daylight)
    caustics(img, FLOOR + 2, H - 1, mix(sand, (255, 255, 255), 0.55), 0.30 if tod == "day" else 0.16)

    # rocks
    def blob(cx, cy, rx, ry, c1, c2):
        dr = ImageDraw.Draw(img)
        dr.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=C(c1))
        dr.ellipse([cx - rx + 2, cy - ry + 2, cx - 1, cy - 1], fill=C(c2))

    blob(64, FLOOR + 2, 13, 9, rock2, rock)
    blob(30, FLOOR + 8, 9, 6, rock2, rock)
    blob(96, H - 10, 10, 6, rock2, rock)

    # seaweed
    def weed_stem(x0, height, c1, c2, phase=0.0):
        for y in range(FLOOR, FLOOR - height, -1):
            t = (FLOOR - y) / float(height)
            xx = x0 + int(round(math.sin(t * 7.0 + phase) * 5))
            px(img, xx, y, c1)
            px(img, xx + 1, y, c2)
            px(img, xx + 2, y, c1)
            if (FLOOR - y) % 9 == 0:
                px(img, xx - 2 if (FLOOR - y) % 18 == 0 else xx + 4, y, c1)

    weed_stem(10, 108, weed, weed2, 0.3)
    weed_stem(17, 78, weed2, weed, 1.5)
    weed_stem(100, 96, weed, weed2, 2.2)
    weed_stem(106, 62, weed2, weed, 0.9)

    # treasure chest (right) - chunky and readable
    cx0, cx1 = 70, 104
    top_y = 238
    rect(img, cx0, top_y, cx1, top_y + 34, chest)
    rect(img, cx0, top_y, cx1, top_y + 10, mix(chest, (255, 220, 180), 0.20))
    rect(img, cx0, top_y, cx1, top_y + 3, mix(chest, (0, 0, 0), 0.30))
    rect(img, cx0 + 8, top_y, cx0 + 12, top_y + 34, gold)
    rect(img, cx1 - 12, top_y, cx1 - 8, top_y + 34, gold)
    rect(img, cx0, top_y + 10, cx1, top_y + 13, gold)
    rect(img, cx0, top_y + 30, cx1, top_y + 34, mix(chest, (0, 0, 0), 0.35))
    rect(img, (cx0 + cx1) // 2 - 4, top_y + 14, (cx0 + cx1) // 2 + 4, top_y + 21, gold)
    rect(img, (cx0 + cx1) // 2 - 1, top_y + 16, (cx0 + cx1) // 2 + 1, top_y + 19, mix(gold, (0, 0, 0), 0.55))
    # little gold glints so the chest reads at night too
    px(img, cx0 + 2, top_y + 2, mix(gold, (255, 255, 255), 0.4))
    px(img, cx1 - 3, top_y + 2, mix(gold, (255, 255, 255), 0.25))
    # contact shadows ground the rocks, weeds and chest on the sand
    pool(img, 64, FLOOR + 11, 16, 4.5, mix(sand, (0, 0, 0), 0.6), 0.55)
    pool(img, 30, FLOOR + 14, 11, 3.5, mix(sand, (0, 0, 0), 0.6), 0.5)
    pool(img, 87, FLOOR + 36, 22, 5.5, mix(sand, (0, 0, 0), 0.6), 0.55)
    pool(img, 96, H - 8, 12, 4, mix(sand, (0, 0, 0), 0.55), 0.45)
    # gold spill from the chest at night / warm rim at dusk
    if tod == "night":
        glow(img, 87, 250, 30, (236, 186, 86), 0.24)
    elif tod == "dusk":
        glow(img, 87, 250, 22, (236, 186, 86), 0.10)
    # drifting motes inside the beams
    rnd2 = random.Random(17)
    for _ in range(26):
        px(img, rnd2.randint(2, W - 3), rnd2.randint(8, FLOOR - 16), mix(bub, top, 0.45))


def sky_pair(tod, day=((126, 198, 232), (206, 236, 246)),
             dusk=((240, 138, 93), (247, 200, 115)),
             night=((22, 30, 66), (46, 60, 108))):
    return {"day": day, "dusk": dusk, "night": night}[tod]


def scene_mochi(img, d, tod):
    wall = tod_tint((98, 72, 64), tod)
    wall2 = tod_tint((88, 64, 58), tod)
    floor = tod_tint((116, 80, 56), tod)
    floor2 = tod_tint((84, 56, 40), tod)
    frame = tod_tint((228, 210, 184), tod)
    frame2 = tod_tint((188, 168, 146), tod)
    pot = tod_tint((176, 98, 70), tod)
    pot2 = tod_tint((136, 70, 48), tod)
    leaf = tod_tint((84, 152, 94), tod)
    leaf2 = tod_tint((54, 114, 70), tod)
    cush = tod_tint((214, 96, 86), tod)
    cush2 = tod_tint((166, 62, 60), tod)

    rect(img, 0, 0, W, FLOOR, wall)
    for x in range(6, W, 16):
        rect(img, x, 0, x + 1, FLOOR, wall2)
    # picture rail above the window + soft vertical wall light
    rect(img, 0, 7, W, 10, frame2)
    rect(img, 0, 7, W, 8, mix(frame2, (255, 255, 255), 0.18))
    for y in range(11, FLOOR):
        a = 0.10 * (1.0 - (y - 11) / float(FLOOR - 11))
        lit = (255, 236, 214) if tod == "day" else ((255, 190, 140) if tod == "dusk" else (96, 108, 176))
        row = img.crop((0, y, W, y + 1))
        for x in range(W):
            ra, rb, rc = row.getpixel((x, 0))
            img.putpixel((x, y), lerp((ra, rb, rc), lit, a))

    # window
    wx0, wy0, wx1, wy1 = 18, 16, 94, 152
    s_top, s_bot = sky_pair(tod)
    band(img, wx0, wy0, wx1, wy1, s_top, s_bot, bands=10)
    if tod == "night":
        stars(img, 30, wy0 + 2, wy1 - 8, (232, 232, 250), seed=4)
        crescent(img, 74, 44, 8, (242, 238, 214), s_top)
    elif tod == "dusk":
        cx = 72
        d.ellipse([cx - 9, 120, cx + 9, 140], fill=C((250, 214, 122)))
        cloud(img, 40, 60, 12, mix(s_top, (255, 220, 200), 0.55))
        cloud(img, 60, 104, 9, mix(s_bot, (255, 230, 200), 0.45))
    else:
        cx, cy = 36, 40
        d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=C((255, 236, 160)))
        cloud(img, 60, 56, 13, (250, 252, 255))
        cloud(img, 42, 106, 10, (236, 246, 252))
        cloud(img, 78, 84, 8, (236, 246, 252))
    # frame + mullions
    rect(img, wx0 - 3, wy0 - 3, wx1 + 3, wy0, frame)
    rect(img, wx0 - 3, wy1, wx1 + 3, wy1 + 3, frame)
    rect(img, wx0 - 3, wy0, wx0, wy1, frame)
    rect(img, wx1, wy0, wx1 + 3, wy1, frame)
    rect(img, (wx0 + wx1) // 2 - 1, wy0, (wx0 + wx1) // 2 + 1, wy1, frame)
    rect(img, wx0, 82, wx1, 84, frame)
    # sill
    rect(img, 10, wy1 + 3, 102, wy1 + 11, frame)
    rect(img, 10, wy1 + 9, 102, wy1 + 11, frame2)
    # curtains framing the window (soft folds)
    curt = tod_tint((150, 92, 78), tod)
    curt2 = tod_tint((112, 66, 58), tod)
    rect(img, 8, 12, 16, 156, curt)
    rect(img, 96, 12, 104, 156, curt)
    for x in (10, 13, 98, 101):
        rect(img, x, 12, x + 1, 156, curt2)
    rect(img, 6, 9, 106, 12, frame2)
    # sill shadow on the wall below
    pool(img, 56, wy1 + 16, 48, 6, mix(wall, (0, 0, 0), 0.5), 0.35)

    # plant on the sill (left)
    px0 = 26
    rect(img, px0, 184, px0 + 16, 190, pot2)
    rect(img, px0 + 1, 166, px0 + 15, 184, pot)
    rect(img, px0, 166, px0 + 16, 170, pot2)
    for i, (lx, ly, rx, ry) in enumerate([(px0 - 4, 148, 6, 4), (px0 + 6, 142, 6, 5), (px0 + 14, 150, 5, 4), (px0 + 4, 154, 5, 4)]):
        d.ellipse([lx, ly, lx + rx, ly + ry], fill=C(leaf if i % 2 == 0 else leaf2))
    rect(img, px0 + 7, 154, px0 + 9, 166, leaf2)

    # floor
    rect(img, 0, FLOOR, W, H, floor)
    for y in (FLOOR + 12, FLOOR + 26, FLOOR + 42, FLOOR + 58):
        rect(img, 0, y, W, y + 1, floor2)
        for x in range(8 + (y % 3) * 10, W, 36):
            rect(img, x, y - 11, x + 1, y, floor2)
    dither_band(img, 0, W, FLOOR, floor2, floor, seed=13, density=0.8)
    # baseboard + wall/floor junction shadow so the floor plane reads
    rect(img, 0, FLOOR - 7, W, FLOOR, frame2)
    rect(img, 0, FLOOR - 7, W, FLOOR - 6, mix(frame2, (255, 255, 255), 0.18))
    pool(img, 56, FLOOR + 5, 72, 11, mix(floor, (0, 0, 0), 0.65), 0.5)

    # cushion (with a contact shadow under it)
    pool(img, 64, 336, 36, 7, mix(floor, (0, 0, 0), 0.6), 0.55)
    d.ellipse([34, 306, 94, 338], fill=C(cush))
    d.ellipse([42, 302, 86, 330], fill=C(mix(cush, (255, 220, 200), 0.16)))
    d.ellipse([50, 308, 78, 324], outline=C(cush2))

    # light spill from the window onto the floor / rug
    if tod == "day":
        beam(img, 50, 66, wy1, FLOOR + 16, 30, (255, 244, 214), 0.11)
        pool(img, 64, FLOOR + 26, 46, 22, (255, 240, 206), 0.16)
    elif tod == "dusk":
        beam(img, 58, 72, wy1, FLOOR + 16, 28, (255, 190, 130), 0.12)
        pool(img, 66, FLOOR + 26, 44, 20, (255, 176, 110), 0.16)
    else:
        beam(img, 50, 62, wy1, FLOOR + 16, 24, (150, 170, 230), 0.09)
        pool(img, 60, FLOOR + 26, 40, 18, (140, 160, 226), 0.11)

    # night: the window moon + the warm lamp spill on the floor carry the light
    if tod == "night":
        pool(img, 64, FLOOR + 34, 50, 24, (246, 196, 118), 0.10)
        pool(img, 64, 70, 34, 26, (200, 214, 255), 0.08)


def scene_bloop(img, d, tod):
    bg = tod_tint((36, 72, 56), tod)
    haze = tod_tint((64, 112, 86), tod)
    trunk = tod_tint((28, 52, 42), tod)
    trunk_far = tod_tint((46, 82, 64), tod)
    moss = tod_tint((70, 130, 66), tod)
    moss2 = tod_tint((46, 96, 54), tod)
    moss3 = tod_tint((98, 164, 86), tod)
    rockc = tod_tint((112, 120, 114), tod)
    rock2 = tod_tint((76, 86, 82), tod)
    cap = tod_tint((224, 104, 96), tod)
    cap2 = tod_tint((242, 150, 134), tod)
    stem = tod_tint((240, 228, 202), tod)
    fern = tod_tint((88, 160, 94), tod)
    fern2 = tod_tint((52, 118, 76), tod)
    band(img, 0, 0, W, FLOOR, bg, haze, bands=6)
    # canopy light shafts filtering between the trunks
    shaft = mix(haze, (255, 255, 255), 0.40)
    for sx, wd, s in ((12, 9, 0.22), (40, 12, 0.28), (82, 9, 0.20)):
        beam(img, sx, sx + 20, 0, FLOOR - 20, wd, shaft, strength=s if tod != "night" else s * 0.55)
    # dark leaf canopy overhang at the very top for depth (rows 2+ keep the wall hex intact)
    canopy = mix(bg, (0, 0, 0), 0.36)
    for cx, cy, rx, ry in ((6, 11, 16, 9), (30, 9, 14, 8), (54, 12, 18, 9), (80, 9, 14, 8), (104, 11, 14, 9)):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=C(canopy))
    rndl = random.Random(71)
    for _ in range(40):
        lx = rndl.randint(0, W - 2)
        ly = rndl.randint(4, 14)
        px(img, lx, ly, mix(canopy, haze, 0.30 + rndl.random() * 0.35))
        px(img, lx + 1, ly + 1, canopy)

    # far trunks (lighter, hazy)
    for x, w in ((4, 7), (26, 5), (92, 6)):
        rect(img, x, 0, x + w, FLOOR, trunk_far)
    # near trunks (dark, chunky, bark notches)
    for x, w in ((44, 11), (66, 9)):
        rect(img, x, 0, x + w, FLOOR, trunk)
        rect(img, x + 2, 0, x + 3, FLOOR, mix(trunk, (255, 255, 255), 0.09))
        for y in range(24, FLOOR, 42):
            rect(img, x + 2, y, x + w - 2, y + 2, mix(trunk, (0, 0, 0), 0.35))

    # ground mist: three soft solid bands
    for i, y in enumerate((FLOOR - 42, FLOOR - 36, FLOOR - 30)):
        c = mix(haze, (255, 255, 255), 0.05 + 0.05 * i)
        rnd = random.Random(120 + i)
        for x in range(0, W):
            if rnd.random() < 0.85:
                px(img, x, y, c)
                if i > 0 and rnd.random() < 0.4:
                    px(img, x, y + 1, c)

    # ground mist: soft veil rising off the moss
    haze_column(img, FLOOR - 64, FLOOR, mix(haze, (255, 255, 255), 0.12), 0.0, 0.34)

    # floor
    rect(img, 0, FLOOR, W, H, moss)
    rect(img, 0, FLOOR, W, FLOOR + 4, mix(moss2, haze, 0.35))
    rnd = random.Random(22)
    for _ in range(16):
        x = rnd.randint(3, W - 4)
        y = rnd.randint(FLOOR + 12, H - 6)
        px(img, x, y, moss2)
        px(img, x + 1, y, moss2)
    for _ in range(9):
        x = rnd.randint(3, W - 4)
        y = rnd.randint(FLOOR + 8, H - 6)
        px(img, x, y, moss3)
    # rocks
    d.ellipse([56, FLOOR + 12, 74, FLOOR + 22], fill=C(rock2))
    d.ellipse([58, FLOOR + 10, 68, FLOOR + 15], fill=C(rockc))
    d.ellipse([92, H - 18, 106, H - 6], fill=C(rock2))
    d.ellipse([94, H - 19, 102, H - 14], fill=C(rockc))

    # mushrooms (bigger)
    def mushroom(x, y, h, capc, stemc):
        rect(img, x, y - h, x + 5, y, stemc)
        rect(img, x + 1, y - h, x + 2, y, mix(stemc, (0, 0, 0), 0.14))
        d.ellipse([x - 7, y - h - 10, x + 12, y - h + 2], fill=C(capc))
        rect(img, x - 1, y - h + 2, x + 6, y - h + 4, mix(capc, (0, 0, 0), 0.28))
        px(img, x + 1, y - h - 7, mix(capc, (255, 255, 255), 0.65))
        px(img, x + 2, y - h - 7, mix(capc, (255, 255, 255), 0.65))
        px(img, x + 5, y - h - 5, mix(capc, (255, 255, 255), 0.4))

    mushroom(8, FLOOR + 2, 11, cap, stem)
    mushroom(24, FLOOR + 6, 7, cap2, stem)
    mushroom(88, FLOOR - 2, 10, cap, stem)
    mushroom(76, FLOOR + 8, 6, cap2, stem)

    # ferns left / right
    def frond(x0, y0, direction, length, c1, c2):
        for i in range(length):
            t = i / float(length)
            x = x0 + int(round(direction * (t * 26)))
            y = y0 - int(round(math.sin(t * 2.4) * 30))
            px(img, x, y, c1)
            px(img, x, y + 1, c1)
            px(img, x, y + 2, c2)
            if i % 5 == 0 and i > 4:
                px(img, x - direction * 3, y + 2, c2)
                px(img, x + direction * 3, y, c1)
                px(img, x - direction * 4, y + 3, c2)

    frond(2, FLOOR + 2, 1, 26, fern, fern2)
    frond(110, FLOOR + 2, -1, 26, fern, fern2)
    frond(4, FLOOR + 16, 1, 16, fern2, fern)
    frond(108, FLOOR + 14, -1, 15, fern2, fern)

    # light dapples + tiny moss flowers on the ground, glow under the caps at night
    pool(img, 30, FLOOR + 22, 32, 16, mix(moss, (255, 255, 255), 0.5), 0.12 if tod != "night" else 0.05)
    pool(img, 86, FLOOR + 30, 28, 14, mix(moss, (255, 255, 255), 0.5), 0.10 if tod != "night" else 0.04)
    rndf = random.Random(44)
    for _ in range(16):
        x = rndf.randint(4, W - 5)
        y = rndf.randint(FLOOR + 8, H - 5)
        px(img, x, y, moss3)
        px(img, x + 1, y - 1, mix(moss3, (255, 255, 255), 0.25))
        if rndf.random() < 0.3:
            px(img, x, y - 1, mix(cap2, (255, 255, 255), 0.3))
    if tod == "night":
        for mx, my in ((10, FLOOR - 9), (26, FLOOR - 4), (90, FLOOR - 12), (78, FLOOR + 1)):
            glow(img, mx, my, 11, (170, 240, 190), 0.26)
        for mx, my in ((10, FLOOR - 9), (26, FLOOR - 4), (90, FLOOR - 12)):
            px(img, mx, my, mix(cap2, (255, 255, 255), 0.55))

    # fireflies at night (with a soft halo)
    if tod == "night":
        rnd = random.Random(31)
        for _ in range(10):
            x = rnd.randint(6, W - 6)
            y = rnd.randint(60, FLOOR - 30)
            glow(img, x, y, 6, (248, 238, 152), 0.30)
            px(img, x, y, (248, 238, 152))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                px(img, x + dx, y + dy, mix(mix(bg, haze, 0.4), (248, 238, 152), 0.55))


def scene_watt(img, d, tod):
    panel = tod_tint((50, 60, 84), tod)
    panel2 = tod_tint((38, 46, 66), tod)
    seam = tod_tint((28, 34, 50), tod)
    rivet = tod_tint((102, 116, 146), tod)
    led = tod_tint((112, 238, 228), tod)
    shelf = tod_tint((80, 94, 122), tod)
    shelf2 = tod_tint((56, 68, 92), tod)
    dock = tod_tint((66, 80, 108), tod)
    dock2 = tod_tint((96, 112, 144), tod)
    cable = tod_tint((162, 172, 196), tod)
    floor = tod_tint((42, 48, 66), tod)
    grate = tod_tint((26, 30, 42), tod)
    amber = tod_tint((248, 194, 102), tod)

    rect(img, 0, 0, W, FLOOR, panel)
    # panel grid: clear seams
    for x in (0, 54, 110):
        rect(img, x, 0, x + 2, FLOOR, seam)
    rect(img, 0, 130, W, 133, seam)
    rect(img, 0, 130, W, 131, mix(panel, (255, 255, 255), 0.06))
    # bevels beside each seam + wall depth gradient toward the floor
    for x in (0, 54, 110):
        rect(img, x + 2, 0, x + 3, FLOOR, mix(panel, (255, 255, 255), 0.07))
    rect(img, 0, 133, W, 134, mix(panel, (0, 0, 0), 0.28))
    for y in range(134, FLOOR):
        a = 0.22 * ((y - 134) / float(FLOOR - 134))
        row = img.crop((0, y, W, y + 1))
        for x in range(W):
            ra, rb, rc = row.getpixel((x, 0))
            img.putpixel((x, y), lerp((ra, rb, rc), seam, a))
    # conduit pipe down the right panel with clamps (depth detail)
    rect(img, 106, 12, 109, 196, mix(shelf2, panel, 0.35))
    rect(img, 106, 12, 107, 196, mix(shelf, (255, 255, 255), 0.10))
    for y in (40, 96, 152):
        rect(img, 104, y, 111, y + 3, seam)
    if tod == "night":
        pool(img, 56, 190, 106, 152, (74, 90, 128), 0.22)
    # rivets at panel corners
    for x in (7, 46, 62, 104):
        for y in (16, 118, 144, 250):
            px(img, x, y, rivet)
            px(img, x + 1, y, mix(rivet, seam, 0.4))

    # LED strip across the top
    rect(img, 0, 5, W, 9, seam)
    for x in range(2, W - 2, 10):
        rect(img, x, 6, x + 6, 8, led)
    if tod == "night":
        for x in range(2, W - 2, 10):
            rect(img, x, 9, x + 6, 11, mix(led, panel, 0.65))
    # LED spill onto the wall + a glow per lamp (stronger at night)
    for x in range(2, W - 2, 10):
        glow(img, x + 3, 7, 10, led, 0.18 if tod == "night" else 0.10)
    pool(img, 56, 16, 108, 44, led, 0.10 if tod == "night" else 0.05)

    # vent top-left
    rect(img, 12, 30, 44, 58, panel2)
    for y in range(34, 55, 4):
        rect(img, 16, y, 40, y + 2, seam)
        rect(img, 16, y, 40, y + 1, mix(panel2, (255, 255, 255), 0.10))
    rect(img, 12, 30, 44, 32, mix(panel2, (255, 255, 255), 0.12))
    for sx, sy in ((14, 32), (42, 32), (14, 56), (42, 56)):
        px(img, sx, sy, rivet)

    # shelf + big charging dock
    sy = 196
    rect(img, 52, sy, 112, sy + 6, shelf)
    rect(img, 52, sy + 6, 112, sy + 9, shelf2)
    rect(img, 58, sy + 9, 65, sy + 24, shelf2)
    rect(img, 99, sy + 9, 106, sy + 24, shelf2)
    # dock body
    rect(img, 66, sy - 28, 98, sy, dock)
    rect(img, 68, sy - 26, 96, sy - 22, dock2)
    rect(img, 68, sy - 26, 96, sy - 24, mix(dock2, (255, 255, 255), 0.28))
    rect(img, 72, sy - 18, 92, sy - 14, seam)      # cradle slot
    rect(img, 76, sy - 10, 88, sy - 5, amber)      # charging light
    rect(img, 78, sy - 9, 86, sy - 6, mix(amber, (255, 255, 255), 0.55))
    # charge light spill + status LEDs beside the cradle
    glow(img, 82, sy - 8, 18, amber, 0.18)
    pool(img, 82, sy + 12, 26, 10, amber, 0.08)
    rect(img, 70, sy - 18, 72, sy - 17, led)
    rect(img, 92, sy - 18, 94, sy - 17, led)
    # cable highlight
    for i in range(0, 68):
        y = sy + 9 + i
        x = 82 + int(round(math.sin(i / 14.0) * 12))
        px(img, x + 2, y, mix(cable, (255, 255, 255), 0.35))
    # cable from dock down to the floor (2px, smooth)
    for i in range(0, 68):
        y = sy + 9 + i
        x = 82 + int(round(math.sin(i / 14.0) * 12))
        rect(img, x, y, x + 2, y + 1, cable)
    # little crate right of the dock
    rect(img, 100, sy - 14, 110, sy, mix(amber, panel, 0.2))
    rect(img, 100, sy - 14, 110, sy - 12, mix(amber, (255, 255, 255), 0.3))
    rect(img, 103, sy - 8, 105, sy - 6, seam)

    # floor: metal grate with perspective ribs
    rect(img, 0, FLOOR, W, H, floor)
    for y in range(FLOOR + 14, H, 16):
        rect(img, 0, y, W, y + 3, grate)
        rect(img, 0, y - 1, W, y, mix(floor, (255, 255, 255), 0.10))
    for x in range(8, W, 20):
        rect(img, x, FLOOR + 6, x + 1, H, mix(floor, (0, 0, 0), 0.30))
    dither_band(img, 0, W, FLOOR, floor, panel2, seed=41, density=0.75)
    # hazard stripes along the wall/floor seam, with a contact shadow below
    for x in range(0, W, 16):
        rect(img, x, FLOOR, x + 8, FLOOR + 5, amber)
        rect(img, x + 8, FLOOR, x + 14, FLOOR + 5, seam)
    pool(img, 56, FLOOR + 8, 80, 7, mix(floor, (0, 0, 0), 0.6), 0.4)
    pool(img, 82, FLOOR + 34, 40, 22, amber, 0.08)


def scene_pip(img, d, tod):
    sky_t, sky_b = sky_pair(tod,
                            day=((72, 96, 172), (162, 142, 206)),
                            dusk=((84, 62, 132), (226, 134, 130)),
                            night=((18, 22, 54), (44, 52, 108)))
    branch = tod_tint((88, 66, 104), tod)
    branch2 = tod_tint((56, 40, 70), tod)
    branch3 = tod_tint((118, 92, 132), tod)
    leaf = tod_tint((150, 122, 200), tod)
    leaf2 = tod_tint((100, 80, 158), tod)

    band(img, 0, 0, W, H, sky_t, sky_b, bands=12)
    if tod == "night":
        glow(img, 76, 44, 32, (244, 240, 218), 0.30)
        stars(img, 34, 2, 232, (228, 230, 252), seed=6)
        crescent(img, 76, 44, 11, (244, 240, 218), sky_t)
    elif tod == "dusk":
        glow(img, 34, 160, 40, (252, 220, 140), 0.30)
        d.ellipse([22, 148, 46, 172], fill=C((252, 220, 140)))
        cloud(img, 70, 92, 13, mix(sky_b, (255, 214, 194), 0.5))
        cloud(img, 36, 198, 11, mix(sky_b, (255, 226, 204), 0.45))
        cloud(img, 96, 132, 8, mix(sky_b, (255, 214, 194), 0.35))
    else:
        glow(img, 92, 28, 26, (255, 250, 222), 0.26)
        d.ellipse([87, 22, 97, 32], fill=C((255, 248, 214)))
        cloud(img, 28, 64, 14, (234, 234, 250))
        cloud(img, 78, 118, 12, (220, 220, 246))
        cloud(img, 46, 206, 10, (212, 212, 242))
        cloud(img, 62, 150, 7, (222, 222, 248))

    # distant rolling hills + haze so the sky has a middle distance
    far = mix(sky_b, (14, 14, 34), 0.48)
    for cx, cy, rx, ry in ((0, 296, 62, 28), (56, 294, 52, 32), (112, 298, 42, 28)):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=C(far))
    far2 = mix(sky_b, (10, 10, 26), 0.66)
    d.ellipse([-20, 292, 132, 312], fill=C(far2))
    haze_column(img, 240, 286, mix(sky_b, (255, 255, 255), 0.25), 0.0, 0.16)

    def thick(p0, p1, width, col):
        d.line([p0, p1], fill=C(col), width=width)

    # fat branch across the bottom (the mascot stands on it)
    thick((0, 330), (112, 302), 24, branch2)
    thick((0, 326), (112, 300), 16, branch)
    thick((0, 322), (112, 297), 3, branch3)
    # bark grain: notches + a rim light along the top edge
    rndb = random.Random(12)
    for _ in range(22):
        t = rndb.random()
        bx = int(2 + t * 106)
        by = int(326 - t * 28 + rndb.randint(-4, 4))
        for k in range(rndb.choice((2, 3, 4))):
            px(img, bx + k, by, branch2)
    for x in range(2, W - 2, 3):
        px(img, x, 318 - int(x * 0.245), mix(branch3, (255, 255, 255), 0.28))
    if tod == "dusk":
        for x in range(2, W - 2, 2):
            px(img, x, 319 - int(x * 0.245), mix(branch3, (255, 170, 110), 0.55))
    elif tod == "night":
        for x in range(4, W - 4, 5):
            px(img, x, 317 - int(x * 0.245), mix(branch3, (170, 186, 255), 0.5))

    # twigs
    for tx, ty in ((16, 314), (50, 310), (88, 304)):
        thick((tx, ty), (tx - 6, ty - 28), 4, branch2)
        thick((tx, ty), (tx - 6, ty - 28), 2, branch)

    # chunky leaf clusters along the branch edges
    def cluster(cx, cy, c1, c2, n=9):
        for k in range(n):
            ang = (k / float(n)) * math.tau
            lx = cx + int(round(math.cos(ang) * 11))
            ly = cy + int(round(math.sin(ang) * 5.5))
            for dx in range(-2, 3):
                px(img, lx + dx, ly, c1)
            px(img, lx, ly + 1, c2)
            px(img, lx - 1, ly + 1, c2)
            px(img, lx - 1, ly - 1, mix(c1, (255, 255, 255), 0.25))

    cluster(6, 302, leaf, leaf2)
    cluster(24, 292, leaf2, leaf)
    cluster(38, 294, leaf2, leaf)
    cluster(96, 290, leaf, leaf2)
    cluster(106, 300, leaf2, leaf)
    # dark ground under the branch
    rect(img, 0, H - 10, W, H, branch2)
    for x in range(2, W - 3, 5):
        px(img, x, H - 12, mix(branch2, leaf2, 0.5))
        px(img, x + 1, H - 14, mix(branch2, leaf2, 0.65))
        if x % 3 == 0:
            px(img, x + 2, H - 11, mix(branch2, leaf, 0.35))
    # night motes drifting over the branch
    if tod == "night":
        rndm = random.Random(53)
        for _ in range(10):
            x = rndm.randint(6, W - 6)
            y = rndm.randint(40, 236)
            glow(img, x, y, 5, (248, 238, 180), 0.26)
            px(img, x, y, (252, 244, 196))
    elif tod == "day":
        for bx, by in ((30, 96), (36, 92), (70, 160), (76, 157)):
            px(img, bx, by, mix(sky_t, (40, 40, 80), 0.5))
            px(img, bx + 1, by + 1, mix(sky_t, (40, 40, 80), 0.5))


SCENES = {
    "inky": ("Aquarium", scene_inky),
    "mochi": ("Windowsill", scene_mochi),
    "bloop": ("Mossy Grove", scene_bloop),
    "watt": ("Charging Nook", scene_watt),
    "pip": ("Moonlit Branch", scene_pip),
}


def render(cid, tod):
    img = Image.new("RGB", (W, H), (20, 20, 28))
    d = ImageDraw.Draw(img)
    SCENES[cid][1](img, d, tod)
    return img


def hexc(c):
    return "#%02x%02x%02x" % (c[0], c[1], c[2])


def build_icons():
    """Two tiny 32x32 UI icons (16x16 logical, 2x): play ball + treat cookie."""
    ball = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(ball)
    d.ellipse([1, 1, 14, 14], fill=(42, 27, 38, 255))
    d.ellipse([2, 2, 13, 13], fill=(255, 107, 143, 255))
    d.ellipse([4, 3, 7, 5], fill=(255, 190, 205, 255))
    for y in range(3, 13):
        x = 8 + int(round(math.sin((y - 3) / 9.0 * math.pi) * 1.4)) - 1
        px(ball, x, y, (255, 240, 232, 255))
        px(ball, x + 1, y, (255, 240, 232, 255))
    d.ellipse([3, 3, 12, 12], outline=(214, 72, 108, 255))
    ball.resize((32, 32), Image.NEAREST).save(os.path.join(OUT_DIR, "toy-ball.png"))

    cookie = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(cookie)
    d.ellipse([1, 1, 14, 14], fill=(42, 27, 38, 255))
    d.ellipse([2, 2, 13, 13], fill=(226, 176, 116, 255))
    d.ellipse([3, 3, 6, 5], fill=(248, 214, 162, 255))
    for cx, cy in ((5, 5), (9, 6), (6, 9), (10, 10), (8, 11)):
        px(cookie, cx, cy, (112, 70, 46, 255))
        px(cookie, cx + 1, cy, (112, 70, 46, 255))
        px(cookie, cx, cy + 1, (112, 70, 46, 255))
    d.ellipse([3, 3, 12, 12], outline=(178, 130, 80, 255))
    cookie.resize((32, 32), Image.NEAREST).save(os.path.join(OUT_DIR, "treat.png"))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    meta = {}
    preview = Image.new("RGB", (W * 3 + 16, (H + 8) * 5), (18, 18, 24))
    for r, cid in enumerate(["inky", "mochi", "bloop", "watt", "pip"]):
        meta[cid] = {"name": SCENES[cid][0], "wall": {}}
        for c, tod in enumerate(TODS):
            img = render(cid, tod)
            big = img.resize((W * SCALE, H * SCALE), Image.NEAREST)
            out = os.path.join(OUT_DIR, f"{cid}-{tod}.png")
            big.save(out, optimize=True)
            top_col = img.getpixel((0, 0))
            meta[cid]["wall"][tod] = hexc(top_col)
            preview.paste(img, (4 + c * (W + 4), 4 + r * (H + 8)))
            print(f"{cid}-{tod}: {out} {big.size} wall={meta[cid]['wall'][tod]}")
    with open(os.path.join(OUT_DIR, "habitats.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    build_icons()
    prev_path = os.path.join(HERE, "habitat_preview.png")
    preview.save(prev_path, optimize=True)
    print("preview:", prev_path)


if __name__ == "__main__":
    main()
