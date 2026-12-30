#!/usr/bin/env python3
"""Inkwell companion accessories - 32x32 pixel sprites (art lane).

The client (public/mascot.js) draws each accessory over the pet's 32x32 cell using
`rect: [x, y, w, h]` as BOTH source and destination box, i.e. the sprite keeps the
exact position it has inside its 32x32 PNG. One rect per accessory, so placement is
a compromise that has to read on all five companions (squid, cat, slime, robot, owl).

Placement for the 'Neon Sticker' companion sprites (see assets_src/artkit.py):

  Headgear (hat, party, crown) lives in rows y=0..5 and x=9..21: that band is
  eye-free on all five companions in all 24 cells (the wide 'wow' eyes reach
  y=6 at the highest; x=22 is the first column an eye can appear in).
  scarf lives in rows y=26..31: bloop's lowest eye rows reach y=25 in its boop
  and sleep frames, so the band sits under the last possible eye row.

  hat    crown y=1..2, band y=3, brim y=4    -> outline closes rows 0..5
  party  pom+cone y=1..3, brim y=4           -> same box, drawn after the hat
  crown  spikes y=1..2, band y=3..4          -> same box, drawn last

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

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "public", "assets", "accessories")
CELL = 32

# ink outline shared with the sprite sheets
K = (20, 18, 30, 255)
W = (252, 248, 240, 255)
P = (255, 110, 140, 255)
C = (40, 224, 200, 255)

# scarf (coral knit)
SR = (224, 72, 95, 255)
SRD = (156, 44, 68, 255)
SRH = (255, 154, 158, 255)
CREAM = (255, 230, 206, 255)
CREAMD = (214, 178, 150, 255)

# hat (slate felt + coral band)
HB = (92, 120, 150, 255)
HS = (54, 76, 104, 255)
HH = (146, 176, 204, 255)
HC = (255, 138, 114, 255)
HCD = (196, 92, 84, 255)

# party hat (coral / cream stripes + teal brim)
PR = (255, 122, 128, 255)
PRD = (196, 76, 92, 255)
PAM = (255, 214, 132, 255)
PAMD = (214, 166, 92, 255)
PT = (88, 214, 196, 255)
PTD = (44, 158, 148, 255)

# crown (gold)
GB = (255, 205, 110, 255)
GS = (200, 146, 58, 255)
GH = (255, 240, 190, 255)


def grid_px(g):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    for (x, y), c in g.items():
        if 0 <= x < CELL and 0 <= y < CELL and c is not None:
            img.putpixel((x, y), c if len(c) == 4 else tuple(c) + (255,))
    return img


def put(g, x, y, c):
    if 0 <= x < CELL and 0 <= y < CELL:
        if c is None:
            g.pop((x, y), None)
        else:
            g[(x, y)] = c


def rect(g, x0, y0, x1, y1, c):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put(g, x, y, c)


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
    # band rows 21..24: below every mouth and eye in rest poses (eyes live in rows
    # 6..19, mouths end at row 20). Lower than this and it reads as a bar on the floor.
    for x in range(7, 25):
        top = SRH if 8 <= x <= 22 else SR
        if x in (7, 24):
            top = SR
        put(g, x, 21, top)
        put(g, x, 22, SR)
        put(g, x, 23, SR)
        put(g, x, 24, SRD if 8 <= x <= 23 else SR)
    # cream knit stripes
    for x in (11, 12, 13, 18, 19, 20):
        put(g, x, 22, CREAM)
        put(g, x, 23, CREAMD)
    put(g, 8, 21, SR); put(g, 23, 21, SR)
    # knot + hanging tail on the right
    rect(g, 21, 21, 24, 23, SR)
    put(g, 21, 21, SRH); put(g, 22, 21, SRH)
    rect(g, 22, 25, 24, 26, SR)
    put(g, 22, 27, SRD); put(g, 23, 27, SRD); put(g, 24, 27, SRD)
    put(g, 23, 25, CREAM); put(g, 24, 25, CREAMD)
    put(g, 23, 26, CREAMD)
    outline(g)
    return g


def hat():
    g = {}
    # crown: 2 rows, domed top, highlight left, shade right
    rows = {1: (13, 18), 2: (12, 19)}
    for y, (xa, xb) in rows.items():
        for x in range(xa, xb + 1):
            col = HB
            if y == 1 or x <= xa + 1:
                col = HH
            if x >= xb - 1:
                col = HS
            put(g, x, y, col)
    # coral band
    for x in range(11, 21):
        put(g, x, 3, HC if x < 18 else HCD)
    # brim (interior row 4; outline closes row 5)
    for x in range(10, 21):
        col = HB
        if x <= 11:
            col = HH
        elif x >= 19:
            col = HS
        put(g, x, 4, col)
    outline(g)
    return g


def party():
    g = {}
    # pom-pom + cone: apex row 1, base row 3, diagonal coral/cream stripes
    for y in range(2, 4):
        half = (y - 1) * 1.15 + 1.6
        xa = int(round(15.5 - half))
        xb = int(round(16.5 + half)) - 1
        if y == 3:
            xa, xb = 11, 20
        for x in range(xa, xb + 1):
            stripe = ((x + y) // 2) % 2 == 0
            col = PR if stripe else PAM
            if x >= xb:
                col = PRD if stripe else PAMD
            put(g, x, y, col)
    # teal brim (interior row 4; outline closes row 5)
    for x in range(10, 21):
        put(g, x, 4, PT if x < 19 else PTD)
    # pom-pom
    put(g, 14, 1, P); put(g, 15, 1, W); put(g, 16, 1, W); put(g, 17, 1, P)
    outline(g)
    return g


def crown():
    g = {}
    # band rows 3..4
    for x in range(11, 21):
        put(g, x, 3, GB if x < 18 else GS)
    for x in range(11, 21):
        put(g, x, 4, GS if x >= 14 else GB)
    # three spikes: left (11..12), centre (15..16), right (19..20)
    for x in (11, 12, 19, 20):
        put(g, x, 2, GB if x < 16 else GS)
    put(g, 11, 1, GH); put(g, 12, 1, GB)
    put(g, 19, 1, GS); put(g, 20, 1, GS)
    put(g, 15, 1, GH); put(g, 16, 1, GB)
    # gems on the band
    put(g, 12, 3, P); put(g, 13, 3, P)
    put(g, 15, 3, GH); put(g, 16, 3, C); put(g, 17, 3, C)
    put(g, 19, 3, P); put(g, 20, 3, P)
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
    if cid == "inky":
        path = os.path.join(ROOT, "public", "assets", "inky-sheet.png")
    else:
        path = os.path.join(ROOT, "public", "assets", "characters", f"{cid}.png")
    return Image.open(path).convert("RGBA").crop((0, 0, 32, 32))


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
        x0, y0, w, h = sp["rect"]
        if sp["id"] == "scarf":
            # eye + mouth pixels live in rows 6..20 on every companion; a scarf lower than
            # row 25 reads as a bar lying on the floor, so the band starts at row 21
            assert y0 >= 20 and y0 <= 21, f"scarf band must start at row 20-21 (got {sp['rect']})"
        else:
            assert 9 <= x0 and x0 + w - 1 <= 21 and y0 >= 0 and y0 + h - 1 <= 5, (
                f"{sp['id']} must stay in the eye-free head box x=9..21 y=0..5 (got {sp['rect']})")
        unlocks.append({"id": sp["id"], "name": sp["name"], "at": sp["at"],
                        "file": f"{sp['id']}.png", "rect": sp["rect"]})
        print(sp["id"], "rect", sp["rect"], "->", os.path.join(OUT_DIR, f"{sp['id']}.png"))
    with open(os.path.join(OUT_DIR, "accessories.json"), "w", encoding="utf-8") as f:
        json.dump({"unlocks": unlocks}, f, indent=2)
    preview(SPRITES)


if __name__ == "__main__":
    main()
