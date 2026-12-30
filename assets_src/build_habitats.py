#!/usr/bin/env python3
"""Inkwell companion habitats - 'Neon Sticker' pixel-art rail backdrops.

Output contract (the app depends on it, do not break):
  public/assets/habitat/<id>-<tod>.png   224x680 RGB (112x340 logical, nearest x2)
  public/assets/habitat/habitats.json    {id: {name, wall: {day, dusk, night}}}
  public/assets/habitat/toy-ball.png     32x32 RGBA (transparent)
  public/assets/habitat/treat.png        32x32 RGBA (transparent)
  assets_src/habitat_preview.png         5 cols x 3 rows (day / dusk / night) contact sheet

Scene layout (logical 112x340 grid):
  rows   0..271   sky / wall + midground props (props stay above y=240 where they can)
  rows 272..339   floor band (68 logical px = 136 device px) kept clear for the mascot,
                  whose foot line sits ~57 logical px above the bottom edge
  row 0           never touched after the wall fill (the rail above uses that hex)

Style rules (matches artkit.py 'Neon Sticker' sprites):
  * Explicit 3-tone ramps per material (H / B / S) - every scene has a fixed, hand-picked
    palette per time of day (~14-20 colours). No continuous alpha gradients: glows are
    ordered-dither halos in palette colours, skies are discrete bands with a 1px dither seam.
  * Midground props are drawn to an RGBA layer and stamped with a 1px ink outline
    (lighter than the 2.5-logical-px outline the 5x mascot carries) so they read as stickers.
  * Light always comes from the top-left; contact shadows are a single palette shade colour.

Motifs:
  inky  - reef tank: light shafts, kelp, branching coral, treasure chest, pebbles, bubbles
  mochi - cozy room: big window with sky, curtains, sill plants, teal rug, wall shelf + lamp
  bloop - bamboo glade: near/far bamboo, leaves, mossy boulders, mushrooms, flowers
  watt  - tech dock: steel panels, server rack, LED strip, shelf with dock, cable, deck floor
  pip   - hillside: layered hills, stars / sun / moon, clouds, flowers, tree

Run:  python assets_src/build_habitats.py
"""

from __future__ import annotations

import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "public", "assets", "habitat")

W, H = 112, 340
SCALE = 2
FLOOR = 272                      # logical y of the floor line (device y 544)
TODS = ("day", "dusk", "night")
IDS = ("inky", "mochi", "bloop", "watt", "pip")

_B2 = ((0, 2), (3, 1))           # 2x2 ordered dither thresholds


# --------------------------------------------------------------------------- palette
def hx(s):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def pal(spec):
    """spec: {role: (day_hex, dusk_hex, night_hex)} -> {tod: {role: rgb}}"""
    return {tod: {k: hx(v[i]) for k, v in spec.items()} for i, tod in enumerate(TODS)}


def hexc(c):
    return "#%02x%02x%02x" % (c[0], c[1], c[2])


# --------------------------------------------------------------------------- canvas
class Surf:
    """Thin pixel surface over a PIL image. Row 0 is locked (wall colour only)."""

    def __init__(self, img):
        self.img = img
        self.p = img.load()
        self.rgba = img.mode == "RGBA"
        self.clip = None

    def put(self, x, y, c):
        if y <= 0 or y >= H or x < 0 or x >= W:
            return
        if self.clip:
            x0, y0, x1, y1 = self.clip
            if not (x0 <= x < x1 and y0 <= y < y1):
                return
        if self.rgba:
            self.p[x, y] = (c[0], c[1], c[2], 255)
        else:
            self.p[x, y] = c

    def clear(self, x, y):
        if 0 <= x < W and 0 <= y < H and self.rgba:
            self.p[x, y] = (0, 0, 0, 0)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1):
            if y <= 0 or y >= H:
                continue
            for x in range(x0, x1):
                self.put(x, y, c)

    def col(self, x, y0, y1, c):
        self.rect(x, y0, x + 1, y1, c)

    def row(self, y, x0, x1, c):
        self.rect(x0, y, x1, y + 1, c)

    def disc(self, cx, cy, r, c):
        for (x, y) in disc_pts(cx, cy, r):
            self.put(x, y, c)

    def ell(self, cx, cy, rx, ry, c):
        for (x, y) in ellipse_pts(cx, cy, rx, ry):
            self.put(x, y, c)

    def set_clip(self, x0, y0, x1, y1):
        self.clip = (x0, y0, x1, y1)

    def reset_clip(self):
        self.clip = None


def layer():
    return Surf(Image.new("RGBA", (W, H), (0, 0, 0, 0)))


def stamp(base, lay, ink=None):
    """Composite an RGBA prop layer onto the base with an optional 1px 4-neighbour ink outline."""
    ap = lay.img.split()[3].load()
    opaque = set()
    for y in range(1, H):
        for x in range(W):
            if ap[x, y]:
                opaque.add((x, y))
    if ink is not None:
        edge = set()
        for (x, y) in opaque:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 1 <= ny < H and 0 <= nx < W and (nx, ny) not in opaque:
                    edge.add((nx, ny))
        for (x, y) in edge:
            base.put(x, y, ink)
    base.img.paste(lay.img, (0, 0), lay.img)


# --------------------------------------------------------------------------- primitives
def vgrad(s, y0, y1, cols, weights=None, dither=0, x0=0, x1=W):
    """Discrete vertical bands with an optional 1px ordered-dither seam (level 1-3)."""
    n = len(cols)
    w = list(weights) if weights else [1] * n
    tot = float(sum(w))
    bounds = [y0]
    acc = 0.0
    for i in range(n):
        acc += w[i]
        bounds.append(y0 + int(round((y1 - y0) * acc / tot)))
    for i in range(n):
        s.rect(x0, bounds[i], x1, bounds[i + 1], cols[i])
    if dither:
        for i in range(1, n):
            y = bounds[i]
            if y <= 1:
                continue
            for x in range(x0, x1):
                if _B2[y & 1][x & 1] < dither:
                    s.put(x, y, cols[i - 1])


def dither_row(s, y, upper, lower, level=2, x0=0, x1=W):
    for x in range(x0, x1):
        s.put(x, y, upper if _B2[y & 1][x & 1] < level else lower)


def glow(s, cx, cy, rx, ry, col, steps=((1.75, 1), (1.35, 2), (1.0, 3))):
    """Ordered-dither halo: levels 1/2/3 = 25/50/75% of the palette colour. Outer rings first."""
    for (sc, lv) in steps:
        ex = rx * sc
        ey = ry * sc
        for y in range(max(1, int(cy - ey) - 1), min(H, int(cy + ey) + 2)):
            for x in range(max(0, int(cx - ex) - 1), min(W, int(cx + ex) + 2)):
                dx = (x + 0.5 - cx) / ex
                dy = (y + 0.5 - cy) / ey
                if dx * dx + dy * dy <= 1.0 and _B2[y & 1][x & 1] < lv:
                    s.put(x, y, col)


def disc_pts(cx, cy, r):
    return ellipse_pts(cx, cy, r, r)


def ellipse_pts(cx, cy, rx, ry):
    pts = set()
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            dx = (x + 0.5 - cx) / max(0.05, rx)
            dy = (y + 0.5 - cy) / max(0.05, ry)
            if dx * dx + dy * dy <= 1.0:
                pts.add((x, y))
    return pts


def bezier(p0, p1, p2, p3, n=60):
    out = []
    for i in range(n + 1):
        t = i / float(n)
        a = (1 - t) ** 3
        b = 3 * (1 - t) ** 2 * t
        cc = 3 * (1 - t) * t * t
        dd = t ** 3
        out.append((a * p0[0] + b * p1[0] + cc * p2[0] + dd * p3[0],
                    a * p0[1] + b * p1[1] + cc * p2[1] + dd * p3[1]))
    return out


def poly_pts(points, r=1.0):
    pts = set()
    for i in range(len(points) - 1):
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for k in range(n + 1):
            t = k / float(n)
            cx = x0 + (x1 - x0) * t
            cy = y0 + (y1 - y0) * t
            pts |= disc_pts(cx, cy, r)
    return pts


def leaf_pts(x0, y0, dx, dy, length, width):
    """Teardrop blade from (x0,y0) along unit (dx,dy)."""
    ln = math.hypot(dx, dy) or 1.0
    dx, dy = dx / ln, dy / ln
    nx, ny = -dy, dx
    pts = set()
    for i in range(length + 1):
        t = i / float(max(1, length))
        w = math.sin(t * math.pi) ** 0.8 * width
        cx = x0 + dx * i
        cy = y0 + dy * i
        for k in range(-int(w), int(w) + 1):
            pts.add((int(round(cx + nx * k)), int(round(cy + ny * k))))
    return pts


def paint_set(s, pts, base, shade=None, hi=None, top=None):
    """Flat fill with automatic edge tones: top edge, bottom/right shade, top/left highlight."""
    for (x, y) in pts:
        col = base
        if top is not None and (x, y - 1) not in pts:
            col = top
        if shade is not None and ((x + 1, y) not in pts or (x, y + 1) not in pts):
            col = shade
        if hi is not None and ((x - 1, y) not in pts or (x, y - 1) not in pts):
            col = hi
        s.put(x, y, col)


def bevel_rect(s, x0, y0, x1, y1, c, hi, sh):
    s.rect(x0, y0, x1, y1, c)
    s.rect(x0, y0, x1, y0 + 1, hi)
    s.rect(x0, y0, x0 + 1, y1, hi)
    s.rect(x0, y1 - 1, x1, y1, sh)
    s.rect(x1 - 1, y0, x1, y1, sh)


def rrect_pts(x0, y0, x1, y1, rad):
    pts = set()
    for y in range(y0, y1):
        for x in range(x0, x1):
            cx = min(max(x + 0.5, x0 + rad), x1 - rad)
            cy = min(max(y + 0.5, y0 + rad), y1 - rad)
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= rad * rad + 0.2:
                pts.add((x, y))
    return pts


def diag(s, x0, y0, n, col, thick=1):
    for i in range(n):
        for k in range(thick):
            s.put(x0 + i, y0 - i + k, col)


def cloud(s, cx, by, shape, body, shade, hi):
    """Chunky pixel cloud from a span table (top row = highlight, bottom row = shade)."""
    width = max(b for a, b in shape) + 1
    left = cx - width // 2
    rows = len(shape)
    for j, (a, b) in enumerate(shape):
        y = by - (rows - 1) + j
        for i in range(a, b + 1):
            col = body
            if j == rows - 1:
                col = shade
            elif j == 0 and i <= (a + b) // 2 + 1:
                col = hi
            s.put(left + i, y, col)


CLOUD_SM = [(5, 9), (2, 12), (1, 13), (0, 14)]
CLOUD_MD = [(6, 11), (3, 15), (1, 19), (0, 21), (0, 22), (1, 22)]
CLOUD_LG = [(7, 15), (4, 20), (1, 25), (0, 28), (0, 30), (0, 31), (2, 31)]


def stars(s, rng, n, x0, x1, y0, y1, col, avoid=None, min_dist=4):
    placed = []
    tries = 0
    while len(placed) < n and tries < n * 60:
        tries += 1
        x = rng.randint(x0, x1)
        y = rng.randint(y0, y1)
        if avoid and avoid(x, y):
            continue
        if any(abs(x - px) + abs(y - py) < min_dist for (px, py) in placed):
            continue
        placed.append((x, y))
    for (x, y) in placed:
        s.put(x, y, col)
    return placed


def sparkle(s, x, y, arm, core):
    s.put(x, y - 1, arm)
    s.put(x - 1, y, arm)
    s.put(x + 1, y, arm)
    s.put(x, y + 1, arm)
    s.put(x, y, core)


def ridge(s, base_y, bumps, col, rim=None, bottom=FLOOR, rim_h=2):
    """Rolling hill silhouette: sum of round bumps, filled down to the floor line."""
    for x in range(W):
        yy = base_y
        for (bx, bh, bw) in bumps:
            d = (x + 0.5 - bx) / float(bw)
            if -1.0 < d < 1.0:
                yy = min(yy, base_y - bh * (math.cos(d * math.pi / 2.0) ** 0.85))
        top = int(round(yy))
        s.rect(x, top, x + 1, bottom, col)
        if rim is not None:
            s.rect(x, top, x + 1, top + rim_h, rim)


# --------------------------------------------------------------------------- prop builders
def kelp_pts(x0, base_y, height, phase, amp):
    pts = set()
    for i in range(height):
        t = i / float(height)
        xx = x0 + math.sin(t * 3.1 + phase) * amp * (0.15 + t)
        y = base_y - i
        w = 6 if t < 0.45 else (5 if t < 0.8 else 3)
        xl = int(round(xx - w / 2.0))
        for k in range(w):
            pts.add((xl + k, y))
        if i % 12 == 8 and i > height * 0.2:
            d = 1 if (i // 12) % 2 == 0 else -1
            pts |= leaf_pts(xx, y, d * 0.85, -0.52, 11, 2.3)
    return pts


def coral_pts(bx, by):
    pts = set()
    def tube(x0, y0, x1, y1, r0, r1):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for k in range(n + 1):
            t = k / float(n)
            r = r0 + (r1 - r0) * t
            pts.update(disc_pts(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r))
    tube(bx, by, bx - 1, by - 22, 3.2, 2.6)
    tube(bx - 1, by - 20, bx - 10, by - 36, 2.3, 1.6)
    tube(bx - 10, by - 34, bx - 15, by - 46, 1.8, 1.9)
    tube(bx - 9, by - 32, bx - 4, by - 44, 1.9, 1.8)
    tube(bx - 1, by - 20, bx + 7, by - 40, 2.5, 1.7)
    tube(bx + 5, by - 32, bx + 13, by - 36, 1.6, 1.9)
    tube(bx + 7, by - 38, bx + 4, by - 50, 1.7, 1.8)
    tube(bx + 6, by - 40, bx + 11, by - 50, 1.6, 1.7)
    return pts


def bubble(s, x, y, big, c, hi):
    if big:
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            s.put(x + dx, y + dy, c)
        s.put(x, y, hi)
    else:
        s.put(x, y, c)
        s.put(x, y - 1, hi)


def flower(s, x, y, petal, centre, stem):
    """5px blossom with a 4px stem; (x, y) is the blossom centre."""
    s.rect(x, y + 1, x + 1, y + 5, stem)
    s.put(x - 1, y, petal)
    s.put(x + 1, y, petal)
    s.put(x, y - 1, petal)
    s.put(x, y + 1, petal)
    s.put(x, y, centre)
    if (x + y) % 3 == 0:
        s.put(x - 2, y + 2, stem)
        s.put(x - 2, y + 3, stem)


def tuft(s, x, y, col, h=4):
    s.rect(x, y - h, x + 1, y, col)
    s.rect(x + 1, y - h + 2, x + 2, y, col)
    s.rect(x + 2, y - h + 1, x + 3, y, col)
    s.rect(x - 1, y - h + 3, x, y, col)


# --------------------------------------------------------------------------- palettes
PALETTES = {
    # ------------------------------------------------------------------ inky (reef tank)
    "inky": pal({
        "wall": ("#2ba7c9", "#3f6396", "#1d3166"),
        "w0":   ("#2ba7c9", "#3f6396", "#1d3166"),
        "w1":   ("#2192b6", "#355287", "#182858"),
        "w2":   ("#177da2", "#2b4277", "#131f4a"),
        "w3":   ("#10688c", "#213365", "#0f1838"),
        "sh":   ("#3dbfd6", "#5b6aa6", "#2b4f8c"),
        "sc":   ("#7fe3ee", "#c98a9e", "#4a78b8"),
        "reef": ("#1f86a6", "#2f4a80", "#204a84"),
        "sand": ("#edcf97", "#d9ab8a", "#8d89a8"),
        "sand2": ("#c6a269", "#ae7d6e", "#6a6688"),
        "sand3": ("#fbeabf", "#f6d2a8", "#bab4d0"),
        "kelp": ("#35c47a", "#3f9a76", "#24897c"),
        "kelp2": ("#1d8f5c", "#256a5c", "#156060"),
        "kelp3": ("#86e88f", "#7fd39a", "#59c4a6"),
        "coral": ("#ff7f6e", "#ff8c78", "#d2647e"),
        "coral2": ("#d54e60", "#c95a6c", "#98395f"),
        "coral3": ("#ffb4a2", "#ffc0a4", "#f0949a"),
        "wood": ("#b46b3e", "#a05a44", "#85504a"),
        "wood2": ("#7c4527", "#6d3a34", "#54303a"),
        "gold": ("#ffcf55", "#ffc460", "#ffd45e"),
        "gold2": ("#e09a34", "#d18f3a", "#d99a3c"),
        "ink":  ("#0e2a48", "#141639", "#08102a"),
    }),
    # ------------------------------------------------------------------ mochi (cozy room)
    "mochi": pal({
        "wall":  ("#f7d9a8", "#d9a488", "#3d3b66"),
        "cream": ("#f7d9a8", "#d9a488", "#3d3b66"),
        "cream2": ("#e9c088", "#c08a76", "#33315a"),
        "frame": ("#cf9c69", "#a8755f", "#4a4a78"),
        "sky0":  ("#7fd3f4", "#ff9b78", "#16265c"),
        "sky1":  ("#cdefff", "#ffd88f", "#2c4184"),
        "white": ("#fff6e4", "#ffe9c8", "#c9d4f5"),
        "wood":  ("#c98652", "#a86a50", "#3f3a5c"),
        "wood2": ("#9a5c37", "#7a4640", "#2e2a48"),
        "wood3": ("#e5ac74", "#c98a68", "#4f4a70"),
        "coral": ("#ff7c6c", "#ff8068", "#8a3a58"),
        "coral2": ("#d14e58", "#b84450", "#5a2642"),
        "coral3": ("#ffb9a2", "#ffb08a", "#b05a6e"),
        "leaf":  ("#46c46a", "#4a9a68", "#2a7a5a"),
        "leaf2": ("#248b54", "#2a6a50", "#1a5444"),
        "leaf3": ("#96e892", "#7fc27a", "#3f9a6e"),
        "teal":  ("#5fd0c0", "#4a9a94", "#2a7f86"),
        "teal2": ("#2a9994", "#2a6a6e", "#1b5563"),
        "lamp":  ("#ffe58c", "#ffe08a", "#ffd97a"),
        "lamp2": ("#ffb550", "#ffb04a", "#ff9a3c"),
        "ink":   ("#3a2236", "#2c1830", "#161430"),
    }),
    # ------------------------------------------------------------------ bloop (bamboo glade)
    "bloop": pal({
        "wall":  ("#d6f5c0", "#ffe0a8", "#16324a"),
        "g0":    ("#d6f5c0", "#ffe0a8", "#16324a"),
        "g1":    ("#b7ebb3", "#ffc98c", "#122a44"),
        "g2":    ("#97dfa8", "#f5a878", "#0f243f"),
        "g3":    ("#74cf98", "#d98a6a", "#0c1e38"),
        "far":   ("#79cf95", "#d39a72", "#163a55"),
        "bam":   ("#2f9a60", "#7a8f52", "#1d6a66"),
        "bam2":  ("#1c6b52", "#4f5f42", "#11444f"),
        "bam3":  ("#6fdc86", "#c9c76a", "#3f9d92"),
        "ring":  ("#f2e6a4", "#ffe9a8", "#9fe0c0"),
        "moss":  ("#57bd60", "#6f9a4e", "#1f6a5e"),
        "moss2": ("#358f58", "#48703f", "#134a4e"),
        "moss3": ("#8ae27e", "#a8c261", "#2f8f78"),
        "flower": ("#ffb6cf", "#ffa0b0", "#a8e6f4"),
        "cap":   ("#ff6f61", "#f26a58", "#e86a8a"),
        "stem":  ("#ffeccb", "#ffe0b0", "#d6e4e0"),
        "ink":   ("#14402f", "#2c2436", "#08172c"),
    }),
    # ------------------------------------------------------------------ watt (tech dock)
    "watt": pal({
        "wall":  ("#63738f", "#6e6478", "#1c2646"),
        "st0":   ("#63738f", "#6e6478", "#1c2646"),
        "st1":   ("#556482", "#5f556c", "#18203c"),
        "st2":   ("#49566f", "#4f465f", "#141b34"),
        "st3":   ("#3d485f", "#423a52", "#10162c"),
        "seam":  ("#27314a", "#2c2438", "#0a0f20"),
        "bevel": ("#8598b6", "#96879c", "#2c3a5e"),
        "rivet": ("#a9bbd4", "#b9a8b8", "#3f5074"),
        "led":   ("#57f2e2", "#5ff0e0", "#66fff0"),
        "led2":  ("#2bb7c8", "#2bb7c8", "#2bc8d8"),
        "glow":  ("#a8f8f0", "#b0f8f0", "#b8fff8"),
        "amber": ("#ffc05e", "#ffb452", "#ffbe58"),
        "amber2": ("#d98a34", "#d17a30", "#e0892e"),
        "pink":  ("#ff6f8a", "#ff6a8a", "#ff6f8a"),
        "shelf": ("#4d5d7c", "#54465e", "#1f2a48"),
        "shelf2": ("#323d56", "#382e44", "#131a30"),
        "cable": ("#ff9f4a", "#ff9a4a", "#ff8f3f"),
        "deck":  ("#3f4b63", "#493d54", "#1a2338"),
        "deck2": ("#2c364c", "#332a40", "#121928"),
        "ink":   ("#1a2038", "#1c1828", "#070b18"),
    }),
    # ------------------------------------------------------------------ pip (hillside)
    "pip": pal({
        "wall":  ("#58c2ee", "#7a5aa0", "#101a40"),
        "s0":    ("#58c2ee", "#7a5aa0", "#101a40"),
        "s1":    ("#7fd6f4", "#a866a2", "#1c2c66"),
        "s2":    ("#a9e8fa", "#d47a98", "#2c3f86"),
        "s3":    ("#d2f5ff", "#ff9f80", "#3b4f9a"),
        "sun":   ("#ffe98a", "#ffc25c", "#fff6cf"),
        "hi":    ("#ffffff", "#fff0e0", "#f4f8ff"),
        "cl":    ("#f6fcff", "#ffd2b8", "#3d4f92"),
        "cl2":   ("#c9e8f8", "#e39a9a", "#2a3a74"),
        "moon":  ("#fff6cf", "#fff6cf", "#fff6cf"),
        "moon2": ("#e3d6a0", "#e3d6a0", "#e3d6a0"),
        "hfar":  ("#8fd8b0", "#b57aa8", "#263f6e"),
        "hmid":  ("#6cc694", "#8a5a94", "#1d3358"),
        "grass": ("#52b86c", "#6a8a52", "#1d5257"),
        "grass2": ("#3a9558", "#4f6a45", "#16414c"),
        "grass3": ("#8ee08a", "#b0b96a", "#2f7a72"),
        "tree":  ("#2f8a5e", "#4a5a5c", "#17414e"),
        "tree2": ("#6fd68a", "#8a9a6a", "#2e6f74"),
        "tree3": ("#1d6448", "#33403f", "#0f2e3c"),
        "flower": ("#ffd0dc", "#ffc0c8", "#a8e6f4"),
        "ink":   ("#14243a", "#1a1430", "#060d1e"),
    }),
}


# --------------------------------------------------------------------------- scenes
def scene_inky(s, P, tod):
    c = P[tod]
    vgrad(s, 0, FLOOR, [c["w0"], c["w1"], c["w2"], c["w3"]], dither=2)

    # slanted light shafts: crisp at the surface, dissolving into the water near the seabed
    for (xt, xb, wt, core_to) in ((6, 40, 3.2, 132), (42, 70, 4.4, 164), (78, 104, 2.6, 112)):
        for y in range(2, FLOOR):
            t = (y - 2) / float(FLOOR - 3)
            cx = xt + (xb - xt) * t
            w = wt * (0.85 + 0.6 * t)
            x0 = int(round(cx - w))
            x1 = int(round(cx + w))
            lv = 4 if y < FLOOR - 84 else (3 if y < FLOOR - 56 else (2 if y < FLOOR - 30 else 1))
            for x in range(x0, x1 + 1):
                if lv == 4 or _B2[y & 1][x & 1] < lv:
                    s.put(x, y, c["sh"])
            if y < FLOOR - 96:
                for x in (x0 - 1, x1 + 1):
                    if _B2[y & 1][x & 1] < 2:
                        s.put(x, y, c["sh"])
            if y < core_to:
                cw = max(1.0, w * 0.38)
                for x in range(int(round(cx - cw)), int(round(cx + cw)) + 1):
                    if y < core_to - 28 or _B2[y & 1][x & 1] < 2:
                        s.put(x, y, c["sc"])

    # far reef mounds (hazy silhouettes with a wet rim)
    for (cx, cy, rx, ry) in ((12, FLOOR + 6, 22, 24), (52, FLOOR + 4, 28, 12), (102, FLOOR + 8, 20, 28)):
        paint_set(s, ellipse_pts(cx, cy, rx, ry), c["reef"], top=c["sh"])

    # sand floor
    s.rect(0, FLOOR, W, H, c["sand"])
    s.rect(0, FLOOR, W, FLOOR + 3, c["sand2"])
    dither_row(s, FLOOR + 3, c["sand2"], c["sand"], 2)
    # ripples (shade) and light dapples (highlight), low contrast so the mascot reads
    for (cx, cy, ln, amp) in ((24, FLOOR + 16, 22, 1.4), (86, FLOOR + 22, 20, 1.2),
                              (44, FLOOR + 42, 28, 1.6), (92, FLOOR + 54, 16, 1.0),
                              (14, FLOOR + 60, 16, 1.0)):
        for i in range(ln):
            x = cx - ln // 2 + i
            y = cy + int(round(math.sin(i / (ln / 6.0)) * amp))
            s.put(x, y, c["sand2"])
    for (cx, cy, ln, amp) in ((20, FLOOR + 9, 18, 1.2), (92, FLOOR + 13, 14, 1.0),
                              (62, FLOOR + 31, 20, 1.3), (28, FLOOR + 50, 16, 1.0)):
        for i in range(ln):
            if (i + cx) % 5 < 3:
                x = cx - ln // 2 + i
                y = cy + int(round(math.sin(i / (ln / 5.0)) * amp))
                s.put(x, y, c["sand3"])
    # pebbles at the sides only (centre stays clear for the mascot)
    for (px_, py_, rx, ry) in ((9, 300, 5, 3), (101, 314, 6, 3), (17, 330, 4, 2), (95, 332, 5, 3)):
        paint_set(s, ellipse_pts(px_, py_, rx, ry), c["sand2"], hi=c["sand3"])

    # contact shadows
    for (cx, rx) in ((16, 13), (91, 17)):
        for (x, y) in ellipse_pts(cx, FLOOR + 3.5, rx, 3.2):
            s.put(x, y, c["sand2"])

    lay = layer()
    # kelp behind the coral and chest
    for (x0, hgt, ph, amp) in ((5, 118, 0.4, 3.2), (11, 74, 1.7, 2.4), (101, 102, 2.6, 2.8), (106, 66, 0.9, 2.2)):
        pts = kelp_pts(x0, FLOOR + 2, hgt, ph, amp)
        paint_set(lay, pts, c["kelp"], c["kelp2"], c["kelp3"])
    # branching coral (left)
    pts = coral_pts(18, FLOOR + 3)
    paint_set(lay, pts, c["coral"], c["coral2"], c["coral3"])
    # treasure chest (right)
    cx0, cx1, ctop = 77, 107, 250
    lid = {ctop: (cx0 + 8, cx1 - 8), ctop + 1: (cx0 + 5, cx1 - 5), ctop + 2: (cx0 + 3, cx1 - 3),
           ctop + 3: (cx0 + 2, cx1 - 2), ctop + 4: (cx0 + 1, cx1 - 1), ctop + 5: (cx0, cx1)}
    for y, (a, b) in lid.items():
        lay.rect(a, y, b, y + 1, c["wood"])
    lay.rect(cx0, ctop + 5, cx1, ctop + 6, c["wood2"])            # lid underside
    lay.rect(cx0, ctop + 6, cx1, ctop + 8, c["gold"])             # gold trim band
    lay.rect(cx0, ctop + 8, cx1, ctop + 9, c["gold2"])
    lay.rect(cx0, ctop + 9, cx1, FLOOR + 2, c["wood"])            # body
    lay.rect(cx1 - 2, ctop + 9, cx1, FLOOR + 2, c["wood2"])
    lay.rect(cx0, FLOOR + 1, cx1, FLOOR + 2, c["wood2"])
    for sx in (cx0 + 7, cx0 + 22):                                # straps
        lay.rect(sx, ctop + 9, sx + 3, FLOOR + 2, c["gold"])
        lay.rect(sx + 2, ctop + 9, sx + 3, FLOOR + 2, c["gold2"])
    lay.rect(cx0 + 12, ctop + 12, cx0 + 20, ctop + 20, c["gold"])  # lock plate
    lay.rect(cx0 + 12, ctop + 19, cx0 + 20, ctop + 20, c["gold2"])
    lay.rect(cx0 + 15, ctop + 14, cx0 + 17, ctop + 18, c["ink"])   # keyhole
    lay.put(cx0 + 2, ctop + 6, c["sand3"])
    lay.put(cx0 + 3, ctop + 6, c["sand3"])
    # night: the chest spills gold light onto the sand (drawn first so the chest stays clean)
    if tod == "night":
        glow(s, 90, 268, 19, 9, c["gold"], steps=((1.45, 1),))
    elif tod == "dusk":
        glow(s, 92, 268, 15, 6, c["gold"], steps=((1.0, 1),))
    stamp(s, lay, c["ink"])

    # bubbles
    for (bx, by, big) in ((27, 206, 1), (32, 184, 0), (22, 160, 1), (31, 138, 0), (25, 116, 0),
                          (94, 230, 1), (101, 202, 0), (95, 176, 1), (62, 118, 1), (58, 92, 0), (67, 66, 0)):
        bubble(s, bx, by, big, c["sc"], c["sand3"])
    if tod == "night":
        sparkle(s, 103, 249, c["gold"], c["sand3"])
        sparkle(s, 84, 246, c["gold"], c["sand3"])


def curtain(lay, x_out, x_in, c_base, c_fold, c_hi, y0=17, y1=172, tie=116):
    step = 1 if x_in > x_out else -1
    n = abs(x_in - x_out)
    for i in range(n):
        x = x_out + step * i
        col = c_base
        if i % 5 == 2 or i == 0:
            col = c_fold
        if i == n - 1:
            col = c_hi
        trim = 2 if (i % 4) in (0, 1) and i > 1 else 0
        for y in range(y0, y1 + 1 - trim):
            lay.put(x, y, col)
    for y in range(tie, tie + 4):
        for i in range(n):
            x = x_out + step * i
            lay.put(x, y, c_fold if y > tie else c_hi)


def scene_mochi(s, P, tod):
    c = P[tod]
    on = tod != "day"
    # wall: warm paper gradient + faint stripes
    vgrad(s, 0, FLOOR, [c["cream"], c["cream"], c["cream2"], c["cream2"]], dither=2)
    for x in range(4, W, 14):
        s.rect(x, 16, x + 2, FLOOR, c["cream2"])
    # crown moulding
    s.rect(0, 9, W, 14, c["frame"])
    s.rect(0, 9, W, 10, c["white"])
    s.rect(0, 13, W, 14, c["cream2"])

    # window
    gx0, gy0, gx1, gy1 = 26, 28, 88, 146
    s.set_clip(gx0, gy0, gx1, gy1)
    vgrad(s, gy0, gy1, [c["sky0"], c["sky0"], c["sky1"], c["sky1"]], x0=gx0, x1=gx1, dither=2)
    if tod == "day":
        s.disc(77, 44, 8, c["lamp"])
        s.disc(77, 44, 5, c["white"])
        cloud(s, 44, 70, CLOUD_MD, c["white"], c["sky1"], c["white"])
        cloud(s, 66, 118, CLOUD_SM, c["white"], c["sky1"], c["white"])
        cloud(s, 38, 138, CLOUD_SM, c["white"], c["sky1"], c["white"])
    elif tod == "dusk":
        s.disc(48, 127, 11, c["lamp2"])
        s.disc(48, 127, 7, c["lamp"])
        cloud(s, 66, 58, CLOUD_MD, c["coral3"], c["coral2"], c["white"])
        cloud(s, 36, 96, CLOUD_SM, c["coral3"], c["coral2"], c["white"])
        cloud(s, 70, 108, CLOUD_SM, c["coral3"], c["coral2"], c["white"])
    else:
        glow(s, 74, 46, 8, 8, c["lamp"], steps=((1.9, 1), (1.35, 2)))
        s.disc(74, 46, 8, c["lamp"])
        for (dx, dy, r) in ((-4, -4, 2.8), (4, 2, 2.2), (-1, 5, 1.6), (5, -5, 1.2)):
            s.disc(74 + dx, 46 + dy, r, c["sky1"])
        rng = random.Random(11)
        for (sx, sy) in stars(s, rng, 9, 28, 86, 30, 138, c["white"], avoid=lambda x, y: (x - 74) ** 2 + (y - 46) ** 2 < 144, min_dist=6):
            pass
        cloud(s, 44, 118, CLOUD_SM, c["frame"], c["sky0"], c["frame"])
    s.reset_clip()

    # frame + mullions
    for (x0, y0, x1, y1, hi_side) in ((22, 24, 92, 28, "top"), (22, 146, 92, 150, "top"),
                                      (22, 24, 26, 150, "left"), (88, 24, 92, 150, "left")):
        s.rect(x0, y0, x1, y1, c["frame"])
        if hi_side == "top":
            s.rect(x0, y0, x1, y0 + 1, c["white"])
            s.rect(x0, y1 - 1, x1, y1, c["wood2"])
        else:
            s.rect(x0, y0, x0 + 1, y1, c["white"])
            s.rect(x1 - 1, y0, x1, y1, c["wood2"])
    s.rect(56, 28, 58, 146, c["frame"])
    s.col(56, 28, 146, c["white"])
    s.col(57, 28, 146, c["wood2"])
    s.rect(26, 86, 88, 88, c["frame"])
    s.row(86, 26, 88, c["white"])
    s.row(87, 26, 88, c["wood2"])

    # sill slab + brackets
    s.rect(14, 150, 100, 152, c["white"])
    s.rect(14, 152, 100, 157, c["frame"])
    s.rect(14, 157, 100, 160, c["wood2"])
    for i in range(4):
        s.rect(20 + i, 160 + i, 30 - i, 161 + i, c["wood2"])
        s.rect(84 + i, 160 + i, 94 - i, 161 + i, c["wood2"])

    # curtains (sticker layer)
    lay = layer()
    curtain(lay, 8, 26, c["coral"], c["coral2"], c["coral3"])
    curtain(lay, 104, 86, c["coral"], c["coral2"], c["coral3"])
    stamp(s, lay, c["ink"])
    # curtain rod + finials
    s.rect(10, 15, 102, 19, c["frame"])
    s.row(15, 10, 102, c["white"])
    s.row(18, 10, 102, c["wood2"])
    for fx in (9, 103):
        s.disc(fx, 17, 3.4, c["frame"])
        s.put(fx - 1, 15, c["white"])

    # sill plants (sticker layer)
    lay = layer()
    # big leafy plant, left
    lay.rect(28, 139, 44, 143, c["coral3"])
    lay.rect(28, 139, 44, 140, c["white"])
    lay.rect(30, 143, 42, 152, c["coral"])
    lay.rect(40, 143, 42, 152, c["coral2"])
    lay.rect(28, 139, 44, 152, c["coral"])
    lay.rect(28, 139, 44, 142, c["coral3"])
    lay.rect(28, 139, 44, 140, c["white"])
    lay.rect(42, 140, 44, 152, c["coral2"])
    for (dx, dy, ln, wd) in ((-0.44, -0.9, 22, 4.6), (0.0, -1.0, 27, 5.2), (0.46, -0.89, 21, 4.4),
                             (-0.9, -0.42, 16, 4.0), (0.93, -0.36, 15, 3.8)):
        bpts = leaf_pts(36, 140, dx, dy, ln, wd)
        paint_set(lay, bpts, c["leaf"], c["leaf2"], c["leaf3"])
    # small sprout pot, middle
    lay.rect(50, 144, 62, 146, c["coral3"])
    lay.rect(51, 146, 61, 152, c["coral"])
    lay.rect(59, 146, 61, 152, c["coral2"])
    lay.rect(50, 144, 62, 145, c["white"])
    for (dx, dy, ln, wd) in ((-0.76, -0.65, 10, 3.4), (0.8, -0.6, 11, 3.4), (0.04, -1.0, 13, 3.2)):
        paint_set(lay, leaf_pts(56, 145, dx, dy, ln, wd), c["leaf"], c["leaf2"], c["leaf3"])
    # cactus, right
    lay.rect(68, 140, 80, 144, c["coral3"])
    lay.rect(70, 144, 78, 152, c["coral"])
    lay.rect(76, 144, 78, 152, c["coral2"])
    lay.rect(68, 140, 80, 143, c["coral"])
    lay.rect(68, 140, 80, 142, c["coral3"])
    cpts = set()
    cpts |= disc_pts(74, 126, 4.4)
    cpts |= rrect_pts(70, 124, 78, 142, 2)
    cpts |= rrect_pts(66, 128, 71, 138, 2)
    cpts |= rrect_pts(64, 130, 68, 138, 2)
    paint_set(lay, cpts, c["leaf"], c["leaf2"], c["leaf3"])
    lay.disc(74, 120, 2.4, c["coral3"])
    lay.put(74, 119, c["white"])
    stamp(s, lay, c["ink"])

    # baseboard + floor
    s.rect(0, 264, W, FLOOR, c["frame"])
    s.row(264, 0, W, c["white"])
    s.rect(0, 269, W, FLOOR, c["wood2"])
    s.rect(0, FLOOR, W, H, c["wood"])
    s.rect(0, FLOOR, W, FLOOR + 3, c["wood2"])
    dither_row(s, FLOOR + 3, c["wood2"], c["wood"], 2)
    for (y, joints) in ((FLOOR + 18, (0, 44, 88)), (FLOOR + 34, (20, 64, 106)), (FLOOR + 52, (6, 50, 94)), (FLOOR + 66, (30, 72))):
        s.rect(0, y - 1, W, y, c["wood3"])
        s.rect(0, y, W, y + 1, c["wood2"])
        for jx in joints:
            s.rect(jx, y - 14, jx + 1, y, c["wood2"])
    # window light patch on the planks
    if tod in ("day", "dusk"):
        for y in range(FLOOR + 4, FLOOR + 42):
            t = (y - FLOOR - 4) / 38.0
            xl = 34 - int(t * 10)
            xr = xl + 32
            s.rect(xl + 2, y, xr - 2, y + 1, c["wood3"])
            for x in range(xl, xl + 2):
                if _B2[y & 1][x & 1] < 2:
                    s.put(x, y, c["wood3"])
            for x in range(xr - 2, xr):
                if _B2[y & 1][x & 1] < 2:
                    s.put(x, y, c["wood3"])
    # teal rug (contrasts the orange mascot)
    for (x0, y0, x1, y1, rad, col) in ((20, 278, 92, 318, 10, c["teal2"]), (23, 281, 89, 315, 8, c["teal"])):
        for (x, y) in rrect_pts(x0, y0, x1, y1, rad):
            s.put(x, y, col)
    for dc in (38, 56, 74):
        for k in range(-3, 4):
            half = 4 - abs(k)
            s.rect(dc - half, 295 + k, dc + half + 1, 296 + k, c["coral3"])

    # wall shelf + lamp + mug (sticker layer)
    lay = layer()
    lay.rect(64, 196, 112, 201, c["shelf"] if "shelf" in c else c["frame"])
    lay.rect(64, 196, 112, 198, c["frame"])
    lay.rect(64, 196, 112, 197, c["white"])
    lay.rect(64, 199, 112, 201, c["wood2"])
    for bx in (70, 100):
        for i in range(5):
            lay.rect(bx + i, 201, bx + 8 - i, 202 + i, c["wood2"])
    # lamp
    shade_c, shade_s, shade_h = (c["lamp"], c["lamp2"], c["white"]) if on else (c["coral3"], c["coral2"], c["white"])
    lay.ell(88, 195, 8, 2.6, c["frame"])
    lay.rect(87, 180, 89, 194, c["frame"])
    lay.col(87, 180, 194, c["white"])
    for i in range(16):
        t = i / 15.0
        hw = 5 + t * 6
        y = 164 + i
        x0, x1 = int(round(88 - hw)), int(round(88 + hw))
        lay.rect(x0, y, x1, y + 1, shade_c)
        lay.put(x0, y, shade_h)
        if y >= 178:
            lay.rect(x0, y, x1, y + 1, shade_s)
        lay.rect(x1 - 2, y, x1, y + 1, shade_s)
    lay.rect(87, 180, 89, 181, shade_s)
    # mug
    lay.rect(68, 188, 77, 196, c["teal"])
    lay.rect(68, 188, 77, 190, c["teal2"])
    lay.rect(75, 189, 77, 196, c["teal2"])
    lay.rect(77, 190, 80, 194, c["teal2"])
    lay.rect(78, 191, 79, 193, c["teal"])
    lay.rect(69, 190, 71, 193, c["white"])
    # lamp glow (dither halo on wall + spill on shelf), drawn before the stamp
    if on:
        glow(s, 88, 176, 14, 12, c["lamp"], steps=((1.45, 1),))
        glow(s, 88, 196, 16, 3.5, c["lamp"], steps=((1.0, 1),))
    stamp(s, lay, c["ink"])


def bamboo(lay, x0, x1, nodes, leaves, c, c2, c3, ring):
    pts = set()
    for y in range(1, FLOOR + 2):
        for x in range(x0, x1):
            pts.add((x, y))
    for ny in nodes:
        for x in range(x0 - 1, x1 + 1):
            pts.add((x, ny))
            pts.add((x, ny + 1))
    paint_set(lay, pts, c, c2, c3)
    for ny in nodes:
        lay.rect(x0 - 1, ny, x1 + 1, ny + 2, ring)
        lay.rect(x0 - 1, ny + 2, x1 + 1, ny + 3, c2)
        lay.rect(x0 - 1, ny, x0, ny + 2, c3)
        lay.rect(x1, ny, x1 + 1, ny + 2, c2)
    lpts = set()
    for (lx, ly, d) in leaves:
        for (dx, dy, ln, wd) in ((d * 0.30, -0.95, 13, 2.4), (d * 0.72, -0.70, 17, 2.8), (d * 0.98, -0.30, 14, 2.4)):
            lpts |= leaf_pts(lx, ly, dx, dy, ln, wd)
    paint_set(lay, lpts, c, c2, c3)


def mushroom(lay, x, y, cap, cap2, stem, spot, r=6):
    """Cap centred at (x, y); stem runs down 8px."""
    lay.rect(x - 1, y, x + 2, y + 9, stem)
    lay.rect(x + 1, y, x + 2, y + 9, cap2)
    cap_pts = set()
    for (xx, yy) in ellipse_pts(x, y, r, r * 0.7):
        if yy <= y + 1:
            cap_pts.add((xx, yy))
    paint_set(lay, cap_pts, cap, None, spot)
    lay.rect(x - r + 1, y + 1, x + r, y + 2, cap2)
    for (dx, dy) in ((-3, -2), (1, -3), (3, 0)):
        lay.put(x + dx, y + dy, spot)
        lay.put(x + dx + 1, y + dy, spot)


def scene_bloop(s, P, tod):
    c = P[tod]
    vgrad(s, 0, FLOOR, [c["g0"], c["g1"], c["g2"], c["g3"]], dither=2)

    # far bamboo (hazy, flat silhouettes)
    for (x0, w) in ((22, 5), (60, 6), (69, 5)):
        s.rect(x0, 1, x0 + w, FLOOR, c["far"])
        for ny in range(26, FLOOR, 46):
            s.rect(x0, ny, x0 + w, ny + 2, c["g2"])
            s.rect(x0 - 1, ny, x0 + w + 1, ny + 1, c["far"])

    lay = layer()
    # near bamboo
    bamboo(lay, 6, 16, (26, 78, 130, 182, 234), ((16, 38, -1), (15, 92, -1), (16, 146, -1)),
           c["bam"], c["bam2"], c["bam3"], c["ring"])
    bamboo(lay, 84, 93, (40, 92, 144, 196, 248), ((93, 34, 1), (92, 78, 1), (93, 118, 1)),
           c["bam"], c["bam2"], c["bam3"], c["ring"])
    bamboo(lay, 99, 106, (16, 60, 104, 148, 192, 236), ((106, 30, 1), (105, 70, 1)),
           c["bam"], c["bam2"], c["bam3"], c["ring"])
    # mossy boulders at the back corners
    b1 = ellipse_pts(90, 265, 16, 12) | ellipse_pts(102, 268, 11, 9)
    paint_set(lay, b1, c["moss"], c["moss2"], c["moss3"])
    b2 = ellipse_pts(11, 266, 12, 9)
    paint_set(lay, b2, c["moss"], c["moss2"], c["moss3"])
    # mushrooms on the right boulder
    mushroom(lay, 91, 251, c["cap"], c["moss2"], c["stem"], c["ring"], 7)
    mushroom(lay, 102, 256, c["cap"], c["moss2"], c["stem"], c["ring"], 5)
    # ferns framing the sides
    for (fx, fy, d) in ((2, FLOOR + 2, 1), (110, FLOOR + 2, -1)):
        fpts = set()
        for (dx, dy, ln, wd) in ((d * 0.55, -0.85, 40, 3.0), (d * 0.9, -0.5, 34, 2.8), (d * 0.15, -1.0, 30, 2.6)):
            fpts |= leaf_pts(fx, fy, dx, dy, ln, wd)
        paint_set(lay, fpts, c["bam"], c["bam2"], c["bam3"])
    stamp(s, lay, c["ink"])

    # moss floor
    s.rect(0, FLOOR, W, H, c["moss"])
    s.rect(0, FLOOR, W, FLOOR + 2, c["moss2"])
    dither_row(s, FLOOR + 2, c["moss2"], c["moss"], 2)
    for (cx, cy, rx, ry) in ((20, FLOOR + 24, 14, 5), (92, FLOOR + 34, 12, 4), (56, FLOOR + 60, 18, 4), (26, FLOOR + 54, 10, 3)):
        glow(s, cx, cy, rx, ry, c["moss3"], steps=((1.0, 1),))
    # tufts + flowers at the sides
    for (tx, ty, hh) in ((8, 302, 5), (22, 322, 4), (100, 298, 5), (84, 332, 4), (6, 332, 4), (104, 322, 4)):
        tuft(s, tx, ty, c["moss2"], hh)
    for (fx, fy) in ((14, FLOOR + 16), (101, FLOOR + 12), (20, FLOOR + 44), (96, FLOOR + 46)):
        flower(s, fx, fy, c["flower"], c["ring"], c["moss2"])
    if tod == "night":
        rng = random.Random(31)
        for _ in range(6):
            fx = rng.randint(8, W - 8)
            fy = rng.randint(60, FLOOR - 40)
            s.put(fx, fy, c["ring"])
            glow(s, fx, fy, 2.5, 2.5, c["ring"], steps=((1.0, 1),))
        glow(s, 91, 249, 9, 6, c["cap"], steps=((1.0, 1),))
    elif tod == "dusk":
        for (fx, fy) in ((34, 150), (70, 118)):
            s.put(fx, fy, c["ring"])
            glow(s, fx, fy, 2.5, 2.5, c["ring"], steps=((1.0, 1),))


def scene_watt(s, P, tod):
    c = P[tod]
    on = tod != "day"
    vgrad(s, 0, FLOOR, [c["st0"], c["st0"], c["st1"], c["st2"], c["st3"]], weights=[2, 2, 2, 2, 1], dither=1)
    # panel seams
    for x in (37, 73):
        s.rect(x - 1, 0, x, FLOOR, c["bevel"])
        s.rect(x, 0, x + 2, FLOOR, c["seam"])
    s.rect(0, 149, W, 150, c["bevel"])
    s.rect(0, 150, W, 152, c["seam"])
    for x in (8, 32, 43, 69, 78, 102):
        for y in (18, 142, 158, 260):
            s.rect(x, y, x + 2, y + 2, c["rivet"])
            s.put(x, y, c["bevel"])
            s.put(x + 1, y + 1, c["seam"])

    # LED strip across the top
    s.rect(0, 6, W, 13, c["seam"])
    s.rect(0, 6, W, 7, c["bevel"])
    for x in range(4, W - 7, 12):
        s.rect(x, 8, x + 8, 11, c["led2"])
        s.rect(x + 1, 8, x + 7, 10, c["led"])
    if on:
        spill = (3, 2, 1, 1, 1, 1) if tod == "night" else (2, 1, 1)
        for dy, lv in enumerate(spill):
            y = 13 + dy
            for x in range(W):
                if _B2[y & 1][x & 1] < lv:
                    s.put(x, y, c["glow"])

    # vent grille (left)
    bevel_rect(s, 8, 34, 36, 66, c["st3"], c["bevel"], c["seam"])
    for y in range(39, 62, 5):
        s.rect(12, y, 32, y + 3, c["seam"])
        s.rect(12, y + 3, 32, y + 4, c["st2"])

    # conduit pipe down the left edge
    s.rect(3, 64, 7, 196, c["st2"])
    s.col(3, 64, 196, c["bevel"])
    s.col(6, 64, 196, c["seam"])
    for cy in (92, 148):
        s.rect(1, cy, 9, cy + 3, c["seam"])
        s.row(cy, 1, 9, c["bevel"])

    # server rack (sticker layer)
    lay = layer()
    lay.rect(82, 40, 108, 136, c["shelf"])
    lay.rect(82, 40, 108, 41, c["bevel"])
    lay.col(82, 40, 136, c["bevel"])
    lay.col(106, 40, 136, c["shelf2"])
    lay.col(107, 40, 136, c["shelf2"])
    lay.rect(82, 134, 108, 136, c["shelf2"])
    for i, top in enumerate((44, 76, 108)):
        lay.rect(86, top, 104, top + 24, c["seam"])
        lay.row(top, 86, 104, c["st3"])
        leds = ((c["led"], c["led2"], c["amber"], c["pink"]),
                (c["led2"], c["led"], c["st3"], c["amber"]),
                (c["led"], c["pink"], c["led2"], c["led"]))[i]
        for k, col in enumerate(leds):
            lx = 88 + k * 4
            lay.rect(lx, top + 4, lx + 3, top + 7, col)
        for sy in (top + 12, top + 16):
            lay.rect(88, sy, 102, sy + 1, c["st3"])
        lay.rect(86, top + 20, 104, top + 24, c["shelf2"])
    stamp(s, lay, c["ink"])
    if on:
        # a lit core pixel on each active indicator
        for top in (44, 76, 108):
            for k in range(4):
                s.put(89 + k * 4, top + 4, c["glow"])

    # wall shelf + dock + device + cells + cable (sticker layer)
    lay = layer()
    lay.rect(4, 196, 68, 201, c["shelf"])
    lay.rect(4, 196, 68, 197, c["bevel"])
    lay.rect(4, 199, 68, 201, c["shelf2"])
    for bx in (8, 58):
        for i in range(6):
            lay.rect(bx + i, 201, bx + 8 - i, 202 + i, c["shelf2"])
    # dock base
    lay.rect(14, 187, 48, 196, c["shelf"])
    lay.rect(14, 187, 48, 188, c["bevel"])
    lay.rect(14, 194, 48, 196, c["shelf2"])
    lay.rect(20, 187, 42, 192, c["seam"])
    # handheld device standing in the dock
    lay.rect(21, 162, 40, 188, c["shelf"])
    lay.rect(21, 162, 40, 163, c["bevel"])
    lay.col(21, 162, 188, c["bevel"])
    lay.col(39, 162, 188, c["shelf2"])
    lay.rect(25, 167, 37, 180, c["seam"])
    lay.rect(26, 168, 36, 171, c["st3"])
    lay.rect(27, 174, 33, 176, c["led2"])
    lay.rect(27, 183, 35, 185, c["amber"])
    lay.put(28, 183, c["glow"])
    # charge cells on the shelf
    for (cx0, cy0, hh) in ((50, 183, 13), (59, 187, 9)):
        lay.rect(cx0, cy0, cx0 + 7, 196, c["shelf2"])
        lay.rect(cx0, cy0, cx0 + 7, cy0 + 2, c["bevel"])
        lay.rect(cx0 + 1, cy0 + 4, cx0 + 6, cy0 + 5 + (3 if hh > 10 else 0), c["led"])
        lay.col(cx0 + 6, cy0, 196, c["seam"])
    # cable: from the dock down to the wall grommet
    path = bezier((43, 195), (66, 199), (72, 232), (92, 266))
    paint_set(lay, poly_pts(path, 1.5), c["cable"])
    for k in range(3, len(path), 7):
        lay.put(int(path[k][0]) - 1, int(path[k][1]), c["amber"])
    stamp(s, lay, c["ink"])
    # charge light spill
    if on:
        glow(s, 31, 184, 10, 7, c["amber"], steps=((1.2 if tod == "night" else 1.1, 1),))

    # floor grommet
    bevel_rect(s, 86, 262, 104, FLOOR, c["st3"], c["bevel"], c["seam"])
    s.rect(90, 265, 100, 270, c["seam"])

    # deck floor + hazard stripe
    s.rect(0, FLOOR, W, H, c["deck"])
    for x in range(0, W, 12):
        s.rect(x, FLOOR, min(W, x + 6), FLOOR + 4, c["amber"])
        s.rect(min(W, x + 6), FLOOR, min(W, x + 12), FLOOR + 4, c["seam"])
    s.rect(0, FLOOR + 4, W, FLOOR + 5, c["seam"])
    s.row(FLOOR + 5, 0, W, c["st2"])
    vgrad(s, FLOOR + 6, H, [c["deck"], c["deck"], c["deck2"]], dither=1)
    for (y, joints) in ((FLOOR + 22, (18, 62, 100)), (FLOOR + 44, (36, 82)), (FLOOR + 62, (10, 56, 96))):
        s.row(y - 1, 0, W, c["deck"])
        s.row(y, 0, W, c["deck2"])
        for jx in joints:
            s.rect(jx, y - 16, jx + 1, y, c["deck2"])



def scene_pip(s, P, tod):
    c = P[tod]
    vgrad(s, 0, FLOOR, [c["s0"], c["s1"], c["s2"], c["s3"]], weights=[3, 3, 2, 1], dither=2)
    rng = random.Random(7)

    def in_moon(x, y):
        return (x - 77) ** 2 + (y - 58) ** 2 < 24 ** 2

    # sun / moon
    if tod == "night":
        glow(s, 77, 58, 16, 16, c["moon"], steps=((1.7, 1), (1.2, 2)))
        s.disc(77, 58, 16, c["moon"])
        for (x, y) in disc_pts(77, 58, 16):
            dx = x + 0.5 - 77
            dy = y + 0.5 - 58
            if math.hypot(dx, dy) > 13.4 and (dx + dy) > 9:
                s.put(x, y, c["moon2"])
        for (dx, dy, r) in ((-5, -4, 3.0), (4, 3, 2.4), (-3, 7, 1.8), (8, -6, 1.5)):
            s.disc(77 + dx, 58 + dy, r, c["moon2"])
    elif tod == "dusk":
        glow(s, 30, 214, 15, 15, c["sun"], steps=((2.5, 1), (1.7, 2)))
        s.disc(30, 214, 14, c["sun"])
        s.disc(30, 214, 9, c["sun"])
        s.disc(26, 210, 4, c["hi"])
    else:
        glow(s, 84, 46, 9, 9, c["sun"], steps=((2.6, 1), (1.8, 2)))
        s.disc(84, 46, 9, c["sun"])
        s.disc(84, 46, 5, c["hi"])

    # stars (night carries the scene, dusk gets a few early ones)
    if tod == "night":
        stars(s, rng, 40, 2, W - 3, 4, 214, c["hi"], avoid=in_moon, min_dist=4)
        for (sx, sy) in ((16, 26), (42, 70), (101, 104), (22, 120), (60, 150), (92, 186), (50, 98)):
            sparkle(s, sx, sy, c["moon"], c["hi"])
    elif tod == "dusk":
        stars(s, rng, 12, 2, W - 3, 4, 86, c["hi"], avoid=in_moon, min_dist=5)
        for (sx, sy) in ((18, 30), (98, 40)):
            sparkle(s, sx, sy, c["hi"], c["hi"])

    # clouds
    if tod == "night":
        cloud(s, 32, 108, CLOUD_MD, c["cl"], c["cl2"], c["cl"])
        cloud(s, 88, 142, CLOUD_SM, c["cl"], c["cl2"], c["cl"])
        cloud(s, 54, 176, CLOUD_SM, c["cl"], c["cl2"], c["cl"])
    elif tod == "dusk":
        cloud(s, 62, 92, CLOUD_MD, c["cl"], c["cl2"], c["hi"])
        cloud(s, 22, 142, CLOUD_LG, c["cl"], c["cl2"], c["hi"])
        cloud(s, 92, 166, CLOUD_SM, c["cl"], c["cl2"], c["hi"])
    else:
        cloud(s, 30, 96, CLOUD_MD, c["cl"], c["cl2"], c["hi"])
        cloud(s, 88, 122, CLOUD_SM, c["cl"], c["cl2"], c["hi"])
        cloud(s, 56, 158, CLOUD_SM, c["cl"], c["cl2"], c["hi"])

    # hills
    ridge(s, 258, ((14, 18, 34), (66, 14, 32), (104, 16, 30)), c["hfar"])
    ridge(s, FLOOR, ((10, 22, 30), (58, 16, 36), (106, 20, 28)), c["hmid"], rim=c["hfar"], rim_h=1)

    # tree + bush on the hills (sticker layer)
    lay = layer()
    lay.rect(8, 230, 15, 264, c["tree3"])
    lay.col(8, 230, 264, c["tree"])
    lay.col(9, 230, 264, c["tree"])
    tpts = (disc_pts(11, 212, 16) | disc_pts(3, 224, 10) | disc_pts(20, 223, 11)
            | disc_pts(11, 200, 12) | disc_pts(17, 208, 10))
    paint_set(lay, tpts, c["tree"], c["tree3"], c["tree2"])
    bpts = ellipse_pts(98, 258, 11, 9) | ellipse_pts(107, 261, 8, 7)
    paint_set(lay, bpts, c["tree"], c["tree3"], c["tree2"])
    stamp(s, lay, c["ink"])

    # grass floor
    s.rect(0, FLOOR, W, H, c["grass"])
    s.rect(0, FLOOR, W, FLOOR + 2, c["grass3"])
    dither_row(s, FLOOR + 2, c["grass3"], c["grass"], 2)
    if tod != "night":
        for (cx, cy, rx, ry) in ((22, FLOOR + 34, 14, 5), (94, FLOOR + 44, 12, 4), (52, FLOOR + 60, 16, 4)):
            glow(s, cx, cy, rx, ry, c["grass3"], steps=((1.0, 1),))
    for (tx, ty, hh) in ((8, 306, 5), (24, 326, 4), (100, 302, 5), (86, 334, 4), (6, 334, 4), (104, 326, 4)):
        tuft(s, tx, ty, c["grass2"], hh)
    for (fx, fy) in ((14, FLOOR + 18), (100, FLOOR + 16), (22, FLOOR + 46), (94, FLOOR + 50)):
        flower(s, fx, fy, c["flower"], c["hi"], c["grass2"])
    if tod == "night":
        rp = random.Random(53)
        for _ in range(4):
            fx = rp.randint(12, W - 12)
            fy = rp.randint(FLOOR + 10, FLOOR + 56)
            s.put(fx, fy, c["hi"])
            glow(s, fx, fy, 2.5, 2.5, c["flower"], steps=((1.0, 1),))


SCENES = {
    "inky": ("Aquarium", scene_inky),
    "mochi": ("Windowsill", scene_mochi),
    "bloop": ("Mossy Grove", scene_bloop),
    "watt": ("Charging Nook", scene_watt),
    "pip": ("Moonlit Branch", scene_pip),
}


def render(cid, tod):
    wall = PALETTES[cid][tod]["wall"]
    img = Image.new("RGB", (W, H), wall)
    SCENES[cid][1](Surf(img), PALETTES[cid], tod)
    return img


# --------------------------------------------------------------------------- icons (32x32 RGBA, Neon Sticker)
def grid_img(g, cmap):
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    for (x, y), k in g.items():
        if 0 <= x < 32 and 0 <= y < 32:
            img.putpixel((x, y), cmap[k])
    return img


def _sticker_outline(g, ink="K"):
    edge = set()
    for (x, y) in list(g.keys()):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in g:
                edge.add(n)
    for (x, y) in edge:
        if 0 <= x < 32 and 0 <= y < 32:
            g[(x, y)] = ink


BALL_ROWS = {
    3: (11, 20), 4: (9, 22), 5: (8, 23), 6: (7, 24), 7: (6, 25), 8: (5, 26), 9: (5, 26),
    10: (4, 27), 11: (4, 27), 12: (3, 28), 13: (3, 28), 14: (3, 28), 15: (2, 29),
    16: (2, 29), 17: (2, 29), 18: (3, 28), 19: (3, 28), 20: (3, 28), 21: (4, 27),
    22: (4, 27), 23: (5, 26), 24: (5, 26), 25: (6, 25), 26: (7, 24), 27: (8, 23),
    28: (9, 22), 29: (11, 20),
}


def build_ball():
    g = {}
    for y, (a, b) in BALL_ROWS.items():
        for x in range(a, b + 1):
            bend = ((y - 16) / 13.0) ** 2 * 3.0
            xs = x + (bend if x >= 16 else -bend)
            stripe = 0 if xs < 8.5 else 1 if xs < 15.5 else 2 if xs < 22.5 else 3
            teal = stripe in (0, 2)
            col = "T" if teal else "C"
            dd = (x + 0.5 - 16) + (y + 0.5 - 16)
            if dd > 10.0:
                col = "S" if teal else "D"
            if ((x + 0.5 - 10.6) / 3.2) ** 2 + ((y + 0.5 - 9.8) / 2.4) ** 2 <= 1.0 and dd < 4.0:
                col = "W" if teal else "P"
            g[(x, y)] = col
    _sticker_outline(g)
    cmap = {
        "K": (42, 27, 46, 255),
        "T": (28, 200, 196, 255), "W": (158, 248, 238, 255), "S": (14, 138, 150, 255),
        "C": (255, 118, 102, 255), "P": (255, 194, 174, 255), "D": (208, 78, 92, 255),
    }
    return grid_img(g, cmap)


def build_cookie():
    cx, cy, r = 16.0, 16.5, 12.6
    g = {}
    for y in range(32):
        for x in range(32):
            dx = x + 0.5 - cx
            dy = y + 0.5 - cy
            if dx * dx + dy * dy > r * r:
                continue
            bx = x + 0.5 - 27.5
            by = y + 0.5 - 7.5
            if bx * bx + by * by <= 5.2 * 5.2:
                continue
            col = "B"
            dd = dx + dy
            if dd > 7.5:
                col = "S"
            if dd > 12.5:
                col = "D"
            if ((dx + 5.0) / 3.6) ** 2 + ((dy + 6.2) / 2.6) ** 2 <= 1.0 and dd < 2.0:
                col = "H"
            g[(x, y)] = col
    for (x, y, w, h) in ((10, 12, 3, 2), (18, 13, 3, 3), (13, 19, 3, 2), (20, 21, 2, 2),
                         (16, 25, 3, 2), (8, 18, 2, 2), (21, 17, 2, 2)):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if (xx, yy) in g and g[(xx, yy)] != "H":
                    g[(xx, yy)] = "X"
                elif (xx, yy) in g:
                    g[(xx, yy)] = "X"
    _sticker_outline(g)
    cmap = {
        "K": (42, 27, 46, 255),
        "B": (233, 178, 113, 255), "H": (255, 219, 162, 255),
        "S": (201, 138, 79, 255), "D": (156, 98, 57, 255), "X": (96, 55, 38, 255),
    }
    return grid_img(g, cmap)


def build_icons():
    build_ball().save(os.path.join(OUT_DIR, "toy-ball.png"))
    build_cookie().save(os.path.join(OUT_DIR, "treat.png"))


# --------------------------------------------------------------------------- preview
def _font(size, bold=True):
    names = ("segoeuib.ttf" if bold else "segoeui.ttf",
             "arialbd.ttf" if bold else "arial.ttf",
             "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    for nm in names:
        try:
            return ImageFont.truetype(nm, size)
        except Exception:
            continue
    return ImageFont.load_default()


def build_preview(images):
    cw, ch = W * SCALE, H * SCALE
    pad, gutter, header, gap = 12, 74, 38, 10
    sw = pad + gutter + len(IDS) * cw + (len(IDS) - 1) * gap + pad
    sh = pad + header + len(TODS) * ch + (len(TODS) - 1) * gap + pad
    sheet = Image.new("RGB", (sw, sh), (20, 20, 30))
    d = ImageDraw.Draw(sheet)
    f_col = _font(20, True)
    f_row = _font(22, True)
    for i, cid in enumerate(IDS):
        x = pad + gutter + i * (cw + gap)
        label = "%s  %s" % (cid.upper(), SCENES[cid][0])
        tw = d.textlength(label, font=f_col)
        d.text((x + cw // 2 - tw / 2, pad + 6), label, font=f_col, fill=(232, 228, 244))
    for j, tod in enumerate(TODS):
        y = pad + header + j * (ch + gap)
        d.text((pad + 4, y + ch // 2 - 12), tod.upper(), font=f_row, fill=(232, 228, 244))
        for i, cid in enumerate(IDS):
            x = pad + gutter + i * (cw + gap)
            sheet.paste(images[(cid, tod)], (x, y))
            d.rectangle([x - 1, y - 1, x + cw, y + ch], outline=(52, 52, 70))
    return sheet


# --------------------------------------------------------------------------- main
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    meta = {}
    images = {}
    for cid in IDS:
        meta[cid] = {"name": SCENES[cid][0], "wall": {}}
        for tod in TODS:
            img = render(cid, tod)
            wall = PALETTES[cid][tod]["wall"]
            # contract checks before writing
            assert img.size == (W, H) and img.mode == "RGB"
            assert img.getpixel((0, 0)) == wall, (cid, tod, img.getpixel((0, 0)), wall)
            assert len(img.crop((0, 0, W, 1)).getcolors(W)) == 1, "row 0 must be the wall colour only"
            big = img.resize((W * SCALE, H * SCALE), Image.NEAREST)
            out = os.path.join(OUT_DIR, "%s-%s.png" % (cid, tod))
            big.save(out, optimize=True)
            meta[cid]["wall"][tod] = hexc(wall)
            images[(cid, tod)] = big
            ncol = len(img.getcolors(W * H))
            print("%-6s %-5s  wall=%s  colours=%d" % (cid, tod, hexc(wall), ncol))
    with open(os.path.join(OUT_DIR, "habitats.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    build_icons()
    prev = build_preview(images)
    prev_path = os.path.join(HERE, "habitat_preview.png")
    prev.save(prev_path, optimize=True)
    print("preview:", prev_path, prev.size)
    print("icons: toy-ball.png, treat.png 32x32 RGBA")


if __name__ == "__main__":
    main()
