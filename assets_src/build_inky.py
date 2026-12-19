#!/usr/bin/env python3
"""Inky the pixel squid — sprite atlas builder for the Inkwell dashboard.

Authoring pipeline for the mascot assets (owned by Episteme, not by the app code):
  public/assets/inky-sheet.png  — 8x3 grid of 32x32 frames (row-major)
  public/assets/inky.json       — animation table the renderer reads
  public/icons/icon-192.png / icon-512.png — PWA icons
  assets_src/preview.png        — 4x contact sheet on the dashboard bg (inspection only)

Run:  python assets_src/build_inky.py
"""

from __future__ import annotations

import json
import os
import math
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CELL = 32
COLS = 8
ROWS = 3

PAL = {
    "k": (42, 27, 38),       # outline ink
    "b": (126, 217, 87),     # body neon green
    "s": (72, 156, 74),      # body shade
    "h": (198, 244, 170),    # body highlight
    "e": (55, 32, 46),       # eye dark
    "w": (255, 244, 230),    # white glint
    "p": (255, 107, 143),    # cheek pink
    "c": (88, 214, 196),     # headphones teal
    "d": (143, 227, 255),    # sweat cyan
    "y": (255, 205, 110),    # sparkle amber
    "n": (40, 104, 54),      # body deep shade (4-tone ramp: h / b / s / n)
    "C": (46, 158, 146),     # headphone deep shade
}

# Mantle silhouette: row -> half width (body spans cols 16-hw .. 15+hw, centre 15.5)
MANTLE = {2: 1, 3: 2, 4: 3, 5: 4, 6: 6, 7: 7, 8: 8, 9: 8,
          10: 9, 11: 9, 12: 9, 13: 9, 14: 9, 15: 9, 16: 8, 17: 8, 18: 7, 19: 6}
# fins: extra cells on the left side, touching the mantle (mirrored to the right)
FINS = [(5, 10), (5, 11), (6, 8), (6, 9), (7, 7), (7, 8)]
# tentacles: 4 arms hanging from the mantle base. (x0 top of the 2px arm, length below row 18,
# outward drift direction). The arms splay outward as they descend so they never float free.
ARMS = [(10, 8, -1.5), (13, 11, -0.5), (16, 11, 0.5), (19, 8, 1.5)]
SPLAY = 2.4


def put(g, x, y, c):
    if 0 <= x < CELL and 0 <= y < CELL:
        g[(x, y)] = c


def arms(g, dy, phase, amp=1.0, lscale=1.0, spread=0.0, splay=SPLAY):
    base_y = 18 + dy
    for k, (x0, ln, d) in enumerate(ARMS):
        ln2 = max(2, int(round(ln * lscale)))
        dx = 0
        xsh = 0
        for t in range(ln2 + 1):
            frac = t / ln2
            dx = int(round(math.sin(phase + k * 0.9) * amp * frac))
            xsh = int(round(d * (splay + spread) * frac))
            x = x0 + dx + xsh
            put(g, x, base_y + t, "b")
            put(g, x + 1, base_y + t, "s")
        put(g, x0 + dx + xsh + 1, base_y + ln2 + 1, "s")


def mantle(g, dy, hw_delta=0, skip_top=0, extra_drop=0):
    for r, hw in MANTLE.items():
        if r < 2 + skip_top:
            continue
        y = r + dy + extra_drop
        hw2 = max(1, hw + hw_delta)
        for x in range(16 - hw2, 16 + hw2):
            put(g, x, y, "b")
    for (r, x) in FINS:
        if r < 2 + skip_top:
            continue
        y = r + dy + extra_drop
        x2 = x - (hw_delta if r >= 6 else 0)
        put(g, x2, y, "b")
        put(g, 31 - x2, y, "b")


def shade(g):
    """Clean 4-tone ramp (h highlight / b base / s shade / n deep) from a top-left light."""
    rows = {}
    for (x, y), c in g.items():
        if c == "b":
            rows.setdefault(y, []).append(x)
    if not rows:
        return
    top = min(rows)
    bot = max(rows)
    for (x, y), c in list(g.items()):
        if c != "b":
            continue
        xs = rows[y]
        x0, x1 = min(xs), max(xs)
        if y >= bot:
            g[(x, y)] = "n"
        elif y >= bot - 1 and x >= x1 - 2:
            g[(x, y)] = "n"
        elif y <= top + 4 and x <= x0 + 4 and x < 16:
            g[(x, y)] = "h"
        elif x >= x1 - 1 and y > top + 5:
            g[(x, y)] = "n" if y >= bot - 3 else "s"
        elif x >= x1 - 3 and y > top + 9:
            g[(x, y)] = "s"


def outline(g):
    edge = set()
    for (x, y), c in g.items():
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in g:
                edge.add(n)
    for (x, y) in edge:
        if 0 <= x < CELL and 0 <= y < CELL:
            g[(x, y)] = "k"


def eye_pair(g, dy, rows_left):
    """rows_left: list of (row, cols) for the LEFT eye shape; right eye mirrors around 15.5."""
    for r, cols in rows_left:
        for x in cols:
            put(g, x, r + dy, "e")
            put(g, 31 - x, r + dy, "e")


def eye_pair_glints(g, dy, glints):
    for r, cols in glints:
        for x in cols:
            put(g, x, r + dy, "w")
            put(g, 31 - x, r + dy, "w")


def face(g, dy, eyes="open", mouth="smile", cheeks=True):
    if eyes == "open":
        eye_pair(g, dy, [(10, (11, 12)), (11, (10, 11, 12, 13)), (12, (10, 11, 12, 13)),
                         (13, (10, 11, 12, 13)), (14, (11, 12))])
        eye_pair_glints(g, dy, [(11, (10, 11)), (12, (10,)), (13, (12,))])
    elif eyes == "big":
        eye_pair(g, dy, [(9, (12,)), (10, (11, 12, 13)), (11, (10, 11, 12, 13)),
                         (12, (10, 11, 12, 13)), (13, (11, 12, 13)), (14, (12,))])
        eye_pair_glints(g, dy, [(10, (11, 12)), (11, (11, 12)), (12, (11,))])
    elif eyes == "half":
        eye_pair(g, dy, [(11, (10, 11, 12, 13)), (12, (10, 11, 12, 13)), (13, (10, 11, 12, 13)),
                         (14, (11, 12))])
        eye_pair_glints(g, dy, [(12, (10, 11))])
    elif eyes == "closedline":
        eye_pair(g, dy, [(13, (10, 11, 12, 13))])
    elif eyes == "closed_up":  # happy ^ ^
        eye_pair(g, dy, [(12, (11, 12)), (13, (10, 13))])
    elif eyes == "closed_down":  # sleeping u u
        eye_pair(g, dy, [(12, (10, 13)), (13, (11, 12))])
    elif eyes == "droopy":  # tired: heavy lid, half-open
        eye_pair(g, dy, [(11, (10, 11, 12, 13)), (12, (10, 11, 12, 13)), (13, (10, 11, 12, 13)),
                         (14, (11, 12))])
    if cheeks:
        for x in (7, 8, 23, 24):
            for y in (15, 16):
                if g.get((x, y + dy)) in ("b", "s", "h"):
                    put(g, x, y + dy, "p")
    if mouth == "smile":
        put(g, 15, 17 + dy, "e")
        put(g, 16, 17 + dy, "e")
    elif mouth == "dot":
        put(g, 15, 17 + dy, "e")
        put(g, 16, 17 + dy, "e")
    elif mouth == "o":
        for x in (15, 16):
            for y in (16, 17):
                put(g, x, y + dy, "e")
    elif mouth == "open":
        for x in (14, 15, 16, 17):
            put(g, x, 17 + dy, "e")
        for x in (15, 16):
            put(g, x, 16 + dy, "e")
            put(g, x, 18 + dy, "e")
    elif mouth == "none":
        pass


def headphones(g, dy):
    for side in (0, 1):
        x0 = 2 if side == 0 else 26
        for x in range(x0, x0 + 4):
            for y in range(9 + dy, 15 + dy):
                put(g, x, y, "c")
        gx = x0 + 1 if side == 0 else x0 + 1
        put(g, gx, 10 + dy, "w")
        put(g, gx, 11 + dy, "w")
        # cup shading: deeper teal on the bottom rows + outer edge
        for y in (13 + dy, 14 + dy):
            for x in range(x0, x0 + 4):
                put(g, x, y, "C")
        ox = x0 if side == 0 else x0 + 3
        for y in range(11 + dy, 15 + dy):
            put(g, ox, y, "C")
    for x in range(6, 26):
        t = (x - 6) / 19.0
        y = 6 + dy - math.sin(math.pi * t) * 5.0
        yi = int(round(y))
        put(g, x, yi, "c")
        put(g, x, yi + 1, "c")
    # join the band ends down to the ear cups
    for x in (6, 7, 24, 25):
        for yy in range(6 + dy, 10 + dy):
            put(g, x, yy, "c")


def sweat_big(g, x, y):
    """3x5 droplet (the 'hot' cue) — drawn after the outline pass."""
    for yy in range(5):
        for xx in range(3):
            put(g, x + xx, y + yy, "d")
    put(g, x, y, None)
    put(g, x + 2, y, None)
    put(g, x, y + 4, None)
    put(g, x + 2, y + 4, None)
    put(g, x + 1, y + 1, "w")


def sweat_small(g, x, y):
    put(g, x, y, "d")
    put(g, x, y + 1, "d")
    put(g, x + 1, y + 1, "d")
    put(g, x + 1, y + 2, "d")


def sparkle(g, x, y, col="y"):
    put(g, x, y - 1, col)
    put(g, x - 1, y, col)
    put(g, x, y, "w")
    put(g, x + 1, y, col)
    put(g, x, y + 1, col)


def frame(kind, i):
    """Build one 32x32 frame as {cell: palette key}."""
    g = {}
    if kind == "idle":
        p = dict(dy=(0, -1, 0, 1)[i], phase=i * math.pi / 2, amp=0.9)
    elif kind == "blink":
        p = dict(dy=0, phase=1.0, amp=0.5, eyes=("half", "closedline")[i])
    elif kind == "groove":
        p = dict(dy=(0, -2, 0, -1)[i], phase=i * math.pi / 2, amp=1.5, hp=True,
                 eyes="open", mouth="o")
    elif kind == "hot":
        p = dict(dy=(0, 1)[i], phase=i * math.pi, amp=0.3, eyes="droopy", mouth="o",
                 lscale=0.9, sweat=i)
    elif kind == "wow":
        p = dict(dy=(0, -2, 0, -2)[i], phase=i * math.pi / 2, amp=1.2, lscale=0.75,
                 eyes="big", mouth="open", sparkle=True)
    elif kind == "sleep":
        p = dict(dy=(1, 2, 1, 0)[i], phase=i * math.pi / 2 * 0.5, amp=0.5, lscale=0.75,
                 spread=1.0, eyes="closed_down", mouth="smile")
    elif kind == "boop":
        p = dict(dy=(2, 3)[i], phase=0.3, amp=0.4, lscale=(0.8, 0.7)[i],
                 spread=(2.0, 2.6)[i], hw_delta=(2, 3)[i], skip_top=(2, 3)[i],
                 eyes="closed_up", mouth="open")
    else:
        raise ValueError(kind)

    dy = p.get("dy", 0)
    arms(g, dy, p.get("phase", 0.0), p.get("amp", 1.0), p.get("lscale", 1.0), p.get("spread", 0.0))
    mantle(g, dy, hw_delta=p.get("hw_delta", 0), skip_top=p.get("skip_top", 0))
    if p.get("hp"):
        headphones(g, dy)
    shade(g)
    outline(g)
    face(g, dy, eyes=p.get("eyes", "open"), mouth=p.get("mouth", "smile"))
    if kind == "hot":
        if i == 0:
            sweat_big(g, 26, 5)
        else:
            sweat_big(g, 27, 9)
            sweat_small(g, 23, 3)
    if kind == "wow":
        sparkle(g, 27, 3)
        sparkle(g, 4, 7)
    return {k: v for k, v in g.items() if v}


def cell_image(g):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    px = img.load()
    for (x, y), c in g.items():
        if c in PAL:
            px[x, y] = PAL[c] + (255,)
    return img


ANIMATIONS = {
    "idle":   {"frames": [0, 1, 2, 3], "fps": 4, "loop": True},
    "blink":  {"frames": [4, 5, 4], "fps": 14, "loop": False},
    "groove": {"frames": [6, 7, 8, 9], "fps": 7, "loop": True},
    "hot":    {"frames": [10, 11], "fps": 3, "loop": True},
    "wow":    {"frames": [12, 13, 14, 15], "fps": 7, "loop": True},
    "sleep":  {"frames": [16, 17, 18, 19], "fps": 2, "loop": True},
    "boop":   {"frames": [20, 21, 20], "fps": 12, "loop": False},
}

FRAME_SPEC = [
    ("idle", 0), ("idle", 1), ("idle", 2), ("idle", 3),
    ("blink", 0), ("blink", 1), ("groove", 0), ("groove", 1),
    ("groove", 2), ("groove", 3), ("hot", 0), ("hot", 1),
    ("wow", 0), ("wow", 1), ("wow", 2), ("wow", 3),
    ("sleep", 0), ("sleep", 1), ("sleep", 2), ("sleep", 3),
    ("boop", 0), ("boop", 1), ("idle", 0), ("idle", 0),
]


def build_sheet():
    sheet = Image.new("RGBA", (COLS * CELL, ROWS * CELL), (0, 0, 0, 0))
    for idx, (kind, i) in enumerate(FRAME_SPEC):
        img = cell_image(frame(kind, i))
        sheet.paste(img, ((idx % COLS) * CELL, (idx // COLS) * CELL))
    out = os.path.join(ROOT, "public", "assets", "inky-sheet.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print("sheet", out, sheet.size)
    return sheet


def build_icons(idle0):
    for size, scale in ((512, 14), (192, 5)):
        tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        px = tile.load()
        tile_fill = (36, 28, 26, 255)
        border = (64, 50, 43, 255)
        radius = int(size * 0.22)
        for y in range(size):
            for x in range(size):
                cx = min(x, size - 1 - x)
                cy = min(y, size - 1 - y)
                if cx < radius and cy < radius:
                    if (radius - cx) ** 2 + (radius - cy) ** 2 > radius * radius:
                        continue
                px[x, y] = tile_fill if (cx >= 2 and cy >= 2) else border
        big = idle0.resize((CELL * scale, CELL * scale), Image.NEAREST)
        tile.alpha_composite(big, ((size - big.width) // 2, (size - big.height) // 2))
        out = os.path.join(ROOT, "public", "icons", f"icon-{size}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        tile.save(out)
        print("icon", out)


def build_preview(sheet):
    scale = 4
    pad = 8
    w = COLS * (CELL * scale + pad) + pad
    h = ROWS * (CELL * scale + pad) + pad
    bg = Image.new("RGB", (w, h), (21, 17, 15))
    up = sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)
    cellp = CELL * scale + pad
    for idx in range(len(FRAME_SPEC)):
        cx = (idx % COLS) * cellp + pad
        cy = (idx // COLS) * cellp + pad
        box = ((idx % COLS) * CELL * scale, (idx // COLS) * CELL * scale,
               ((idx % COLS) + 1) * CELL * scale, ((idx // COLS) + 1) * CELL * scale)
        piece = up.crop(box)
        bg.paste(piece, (cx, cy), piece)
    out = os.path.join(HERE, "preview.png")
    bg.save(out)
    print("preview", out, bg.size)


def write_manifest():
    m = {
        "image": "assets/inky-sheet.png",
        "cell": CELL,
        "cols": COLS,
        "nativeScale": 5,
        "animations": ANIMATIONS,
    }
    out = os.path.join(ROOT, "public", "assets", "inky.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2)
    print("manifest", out)


if __name__ == "__main__":
    idle0 = cell_image(frame("idle", 0))
    idle0.save(os.path.join(HERE, "idle0.png"))
    sheet = build_sheet()
    # public/icons/ is off-limits to the art pass unless explicitly asked for.
    if "--icons" in sys.argv:
        build_icons(idle0)
    build_preview(sheet)
    write_manifest()
