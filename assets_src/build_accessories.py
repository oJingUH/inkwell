#!/usr/bin/env python3
"""Inkwell companion accessories — 32x32 pixel sprites (owned by Episteme, art lane).

The client (public/mascot.js) draws each accessory over the pet's 32x32 cell using
`rect: [x, y, w, h]` as BOTH source and destination box, i.e. the sprite keeps the
exact position it has inside its 32x32 PNG. One rect per accessory, so placement is
a compromise that has to read on all five companions (squid, cat, slime, robot, owl):

  scarf  band + knot at y=19..25   -> necks of cat/robot/owl, mid-body of slime,
                                      mantle base / tentacle collar of the squid
  hat    brim at y=8, crown y=3..7 -> sits just above every head (slime's dome top
                                      is y=10, the others y=1..6)
  party  cone y=0..8               -> same perch, drawn after the hat
  crown  y=0..6                    -> same perch, drawn last

The app renders every unlocked accessory at once (cumulative, catalog order), so the
stack reads as scarf -> hat -> party -> crown with the later items on top.

Outputs:
  public/assets/accessories/<id>.png    32x32 RGBA, transparent, nearest
  public/assets/accessories/accessories.json
  assets_src/accessories_preview.png    each accessory alone + composed over all 5 pets

Run:  python assets_src/build_accessories.py
"""

from __future__ import annotations

import json
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "public", "assets", "accessories")
CELL = 32

K = (42, 27, 38, 255)        # outline ink (shared with the sprite sheets)
W = (255, 244, 230, 255)
P = (255, 107, 143, 255)
C = (88, 214, 196, 255)
Y = (255, 205, 110, 255)

# scarf
SR = (214, 72, 96, 255)
SRD = (150, 44, 68, 255)
SRH = (255, 148, 150, 255)
CREAM = (255, 238, 214, 255)
CREAMD = (222, 196, 166, 255)

# hat (slate felt + coral band)
HB = (92, 120, 150, 255)
HS = (60, 80, 108, 255)
HH = (140, 168, 196, 255)
HC = (255, 155, 126, 255)

# party hat (coral / cream stripes + teal base)
PR = (255, 122, 128, 255)
PRD = (196, 76, 92, 255)
PAM = (255, 214, 132, 255)
PT = (88, 214, 196, 255)

# crown (gold)
GB = (255, 205, 110, 255)
GS = (204, 150, 62, 255)
GH = (255, 240, 190, 255)


def grid_px(g):
    """{ (x,y): rgba } -> 32x32 RGBA image (putpixel needs a 4-tuple on RGBA)."""
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    for (x, y), c in g.items():
        if 0 <= x < CELL and 0 <= y < CELL and c is not None:
            img.putpixel((x, y), c if len(c) == 4 else tuple(c) + (255,))
    return img


def put(g, x, y, c):
    if 0 <= x < CELL and 0 <= y < CELL:
        g[(x, y)] = c


def outline(g):
    edge = set()
    for (x, y) in list(g.keys()):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in g:
                edge.add(n)
    for (x, y) in edge:
        if 0 <= x < CELL and 0 <= y < CELL:
            g[(x, y)] = K


def bbox(g):
    xs = [x for (x, y) in g]
    ys = [y for (x, y) in g]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [x0, y0, x1 - x0 + 1, y1 - y0 + 1]


# ------------------------------------------------------------------ sprites

def scarf():
    g = {}
    # main band y=19..22 with rounded ends
    for x in range(8, 24):
        put(g, x, 19, SRH if 9 <= x <= 22 else SR)
        put(g, x, 20, SR)
        put(g, x, 21, SR if 9 <= x <= 22 else SRD)
        put(g, x, 22, SRD if 9 <= x <= 22 else SRD)
    put(g, 8, 19, SR)
    put(g, 23, 19, SR)
    # cream knit stripes
    for x in (11, 12, 13, 18, 19, 20):
        put(g, x, 20, CREAM)
    for x in (11, 12, 13, 18, 19, 20):
        put(g, x, 21, CREAMD)
    # knot + hanging tail on the right
    for y, xa, xb in ((21, 20, 23), (22, 20, 23), (23, 20, 23), (24, 21, 23), (25, 21, 22)):
        for x in range(xa, xb + 1):
            put(g, x, y, SR if y < 23 else SRD)
    put(g, 20, 21, SRH)
    put(g, 21, 23, CREAM)
    put(g, 22, 23, CREAMD)
    put(g, 21, 24, CREAMD)
    outline(g)
    # tuck the outline back outside the sprite rim where the outline sat on the band
    return g


def hat():
    g = {}
    rows = {3: (12, 19), 4: (11, 20), 5: (11, 20), 6: (11, 20), 7: (10, 21)}
    for y, (xa, xb) in rows.items():
        for x in range(xa, xb + 1):
            col = HB
            if y == 3:
                col = HH
            elif x >= xb - 1:
                col = HS
            put(g, x, y, col)
    put(g, 12, 4, HH)
    put(g, 12, 5, HH)
    # coral band
    for x in range(11, 21):
        put(g, x, 6, HC if x < 18 else (214, 112, 96, 255))
    # brim
    for x in range(8, 24):
        col = HS if x >= 21 else HB
        if x <= 10:
            col = HH
        put(g, x, 8, col)
        put(g, x, 9, HS if 10 <= x <= 21 else HS)
    for x in (8, 9, 22, 23):
        put(g, x, 8, HS)
    # soften brim corners
    put(g, 8, 9, None)
    put(g, 23, 9, None)
    outline(g)
    return g


def party():
    g = {}
    for y in range(1, 9):
        half = 1 + (y - 1) * 0.55
        xa = int(round(15.5 - half))
        xb = int(round(16.5 + half)) - 1
        for x in range(xa, xb + 1):
            stripe = ((x + y) // 2) % 2 == 0
            col = PR if stripe else PAM
            if x >= xb:
                col = PRD if stripe else (226, 180, 104, 255)
            put(g, x, y, col)
    # teal brim
    for x in range(10, 22):
        put(g, x, 8, PT if x < 19 else (64, 178, 162, 255))
    # pom-pom
    put(g, 15, 0, W)
    put(g, 16, 0, W)
    put(g, 14, 1, P)
    put(g, 15, 1, W)
    put(g, 16, 1, W)
    put(g, 17, 1, P)
    outline(g)
    return g


def crown():
    g = {}
    # base band
    for x in range(10, 22):
        put(g, x, 5, GB if x < 18 else GS)
        put(g, x, 6, GS if x >= 13 else GB)
    # valleys (darker inner rim) and spikes
    for x in range(10, 22):
        put(g, x, 4, GS)
    for y in (2, 3):
        put(g, 10, y, GB)
        put(g, 11, y, GB)
        put(g, 20, y, GS)
        put(g, 21, y, GS)
    put(g, 10, 2, GH)
    put(g, 11, 2, GH)
    put(g, 15, 1, GB)
    put(g, 16, 1, GS)
    put(g, 15, 2, GB)
    put(g, 16, 2, GS)
    put(g, 15, 3, GB)
    put(g, 16, 3, GS)
    # center spike tip
    put(g, 15, 0, GH)
    put(g, 16, 0, GB)
    # gemstones on the band
    put(g, 12, 5, P)
    put(g, 13, 5, P)
    put(g, 16, 5, C)
    put(g, 17, 5, C)
    put(g, 19, 5, P)
    put(g, 20, 5, P)
    put(g, 15, 5, GH)
    put(g, 22, 5, None)
    outline(g)
    return g


SPRITES = [
    {"id": "scarf", "name": "Scarf", "at": 10, "fn": scarf},
    {"id": "hat", "name": "Hat", "at": 25, "fn": hat},
    {"id": "party", "name": "Party hat", "at": 50, "fn": party},
    {"id": "crown", "name": "Crown", "at": 100, "fn": crown},
]


# ------------------------------------------------------------------ preview

def char_cell(cid):
    """Idle frame 0 of each companion as a 32x32 RGBA cell."""
    if cid == "inky":
        path = os.path.join(ROOT, "public", "assets", "inky-sheet.png")
        img = Image.open(path).convert("RGBA")
        return img.crop((0, 0, 32, 32))
    path = os.path.join(ROOT, "public", "assets", "characters", f"{cid}.png")
    img = Image.open(path).convert("RGBA")
    return img.crop((0, 0, 32, 32))


def compose(cell, acc_img, rect):
    out = cell.copy()
    x, y, w, h = rect
    piece = acc_img.crop((x, y, x + w, y + h))
    out.alpha_composite(piece, (x, y))
    return out


def preview(sprites):
    chars = ["inky", "mochi", "bloop", "watt", "pip"]
    cells = {cid: char_cell(cid) for cid in chars}
    scale, pad, label_w = 4, 12, 92
    cw = CELL * scale
    cols = 1 + len(chars)
    Wd = label_w + cols * (cw + pad)
    Ht = len(sprites) * (cw + pad + 10) + pad
    bg = Image.new("RGB", (Wd, Ht), (21, 17, 15))
    from PIL import ImageDraw
    d = ImageDraw.Draw(bg)
    heads = ["alone"] + chars
    for c, name in enumerate(heads):
        d.text((label_w + c * (cw + pad) + 2, 2), name.upper(), fill=(220, 210, 196))
    for r, sp in enumerate(sprites):
        acc = sp["img"]
        rect = sp["rect"]
        ry = pad + 12 + r * (cw + pad + 10)
        d.text((4, ry + cw // 2 - 4), sp["id"].upper(), fill=(255, 205, 110))
        alone = acc.resize((cw, cw), Image.NEAREST)
        bg.paste(alone, (label_w, ry), alone)
        for c, cid in enumerate(chars):
            comp = compose(cells[cid], acc, rect)
            big = comp.resize((cw, cw), Image.NEAREST)
            bg.paste(big, (label_w + (c + 1) * (cw + pad), ry), big)
    out = os.path.join(HERE, "accessories_preview.png")
    bg.save(out, optimize=True)
    print("preview", out, bg.size)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    unlocks = []
    for sp in SPRITES:
        g = sp["fn"]()
        img = grid_px(g)
        img.save(os.path.join(OUT_DIR, f"{sp['id']}.png"))
        sp["img"] = img
        sp["rect"] = bbox(g)
        unlocks.append({"id": sp["id"], "name": sp["name"], "at": sp["at"],
                        "file": f"{sp['id']}.png", "rect": sp["rect"]})
        print(sp["id"], "rect", sp["rect"], "->", os.path.join(OUT_DIR, f"{sp['id']}.png"))
    with open(os.path.join(OUT_DIR, "accessories.json"), "w", encoding="utf-8") as f:
        json.dump({"unlocks": unlocks}, f, indent=2)
    preview(SPRITES)


if __name__ == "__main__":
    main()
