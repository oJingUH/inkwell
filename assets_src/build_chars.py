"""Inkwell companions - Mochi, Bloop, Watt, Pip ('Neon Sticker' art, 32x32 cells).

Build:  python assets_src/build_chars.py    -> public/assets/characters/*.png + *.json,
                                                 public/assets/inky-sheet.png, characters/inky.json,
                                                 assets_src/chars_preview.png
"""
from __future__ import annotations

import json
import math
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.environ.get("INKWELL_OUT", os.path.dirname(HERE))

import artkit as ak  # noqa: E402
import build_inky as bi  # noqa: E402

CELL = ak.CELL
COLS = 8
ROWS = 8
NEW_ANIM = bi.NEW_ANIM
apply_img_ops = bi.apply_img_ops
narrow_step = bi.narrow_step

PAL = {
    "mochi": {"K": (34, 20, 26), "B": (255, 172, 84), "S": (212, 106, 44), "D": (150, 66, 30),
              "H": (255, 224, 166), "E": (32, 18, 26), "W": (255, 250, 238), "P": (255, 120, 140),
              "Y": (255, 204, 92), "C": (255, 120, 120)},
    "bloop": {"K": (16, 18, 40), "B": (84, 204, 255), "S": (32, 120, 208), "D": (20, 78, 158),
              "H": (200, 240, 255), "E": (18, 16, 40), "W": (250, 252, 255), "P": (255, 120, 150),
              "Y": (255, 204, 92), "C": (140, 240, 255)},
    "watt": {"K": (18, 22, 24), "B": (140, 238, 200), "S": (62, 168, 140), "D": (34, 110, 96),
             "H": (222, 255, 244), "E": (20, 26, 26), "W": (255, 255, 248), "P": (255, 140, 120),
             "Y": (255, 204, 92), "C": (255, 116, 96), "N": (24, 30, 34)},
    "pip": {"K": (26, 18, 44), "B": (176, 142, 255), "S": (108, 74, 196), "D": (66, 42, 140),
            "H": (230, 216, 255), "E": (24, 16, 44), "W": (252, 250, 255), "P": (255, 130, 160),
            "Y": (255, 204, 92), "C": (255, 130, 160)},
}

CHARS = {
    "mochi": {"name": "Mochi", "tagline": "the ginger cat"},
    "bloop": {"name": "Bloop", "tagline": "the slime"},
    "watt": {"name": "Watt", "tagline": "the little robot"},
    "pip": {"name": "Pip", "tagline": "the owl"},
}

FRAME_SPEC = bi.FRAME_SPEC
ANIMATIONS = bi.ANIMATIONS

# ================================================================ MOCHI

MOCHI_EARS = [(2, 8, 11), (3, 7, 12), (4, 7, 12), (5, 7, 12)]
MOCHI_HEAD = [(4, 9, 22), (5, 8, 23), (6, 7, 24), (7, 6, 25), (8, 6, 25), (9, 5, 26),
              (10, 5, 26), (11, 5, 26), (12, 5, 26), (13, 6, 25), (14, 6, 25),
              (15, 7, 24), (16, 8, 23), (17, 10, 21)]
MOCHI_BODY = [(18, 10, 21), (19, 9, 22), (20, 9, 22), (21, 9, 22), (22, 9, 22),
              (23, 10, 21), (24, 10, 21), (25, 11, 20), (26, 11, 20)]
MOCHI_TAIL = [(26, 23, 24), (25, 24, 25), (24, 25, 26), (23, 25, 26), (22, 25, 26),
              (21, 25, 26), (20, 25, 26), (19, 24, 25), (18, 23, 24), (17, 22, 23)]


def mochi(g, P):
    dy = P.get("dy", 0)
    flat = 1 if P.get("ears") else 0
    wag = P.get("wag", 0)
    tip = P.get("ear_tip", 0)   # 1 = drop the 2px ear tip (flattened ears)
    ak.sym_span(g, 1 + dy, 9, 10)
    for (y, x0, x1) in MOCHI_EARS:
        ak.sym_span(g, y + dy + flat - (tip if y <= 2 else 0), x0, x1)
    for (y, x0, x1) in MOCHI_HEAD:
        ak.span(g, y + dy + flat // 2, x0, x1)
    for (y, x0, x1) in MOCHI_BODY:
        ak.span(g, y + dy + flat // 2, x0, x1)
    for y in (27, 28):
        ak.span(g, y + dy + flat // 2, 11, 14); ak.span(g, y + dy + flat // 2, 17, 20)
    for (y, x0, x1) in MOCHI_TAIL:
        w = wag if y <= 22 else 0
        ak.span(g, y + dy + flat // 2, x0 + w, x1 + w)
    ak.shade(g, hi_rows=3, hi_cols=2, sh_cols=2)
    ak.outline(g, "K")


def mochi_face(g, P, dy):
    o = dy + (1 if P.get("ears") else 0) // 2
    for y in (2, 3, 4):
        ak.sym_px(g, 9, y + dy + (1 if P.get("ears") else 0) - (1 if P.get("ear_tip") and y == 2 else 0), "P")
        ak.sym_px(g, 10, y + dy + (1 if P.get("ears") else 0) - (1 if P.get("ear_tip") and y == 2 else 0), "P")
    # forehead tabby stripes
    for x in (13, 18):
        for y in (5, 6):
            if g.get((x, y + o)) in ("B", "H", "S", "D"):
                ak.px(g, x, y + o, "S")
    for y in (5, 6):
        for x in (15, 16):
            if g.get((x, y + o)) in ("B", "H", "S", "D"):
                ak.px(g, x, y + o, "S")
    if not P.get("back"):
        ak.eye_state(g, 9, 8 + o, P.get("eyes", "open"))
        ak.px(g, 15, 13 + o, "P"); ak.px(g, 16, 13 + o, "P")
        mouth = P.get("mouth", "smile")
        if mouth == "smile":
            ak.px(g, 14, 14 + o, "E"); ak.px(g, 17, 14 + o, "E")
            ak.px(g, 15, 15 + o, "E"); ak.px(g, 16, 15 + o, "E")
        elif mouth == "open":
            for x in (14, 15, 16, 17):
                ak.px(g, x, 14 + o, "E")
            ak.px(g, 15, 15 + o, "E"); ak.px(g, 16, 15 + o, "E")
        elif mouth == "small":
            ak.px(g, 15, 14 + o, "E"); ak.px(g, 16, 14 + o, "E")
        elif mouth == "yawn":
            for x in (14, 15, 16, 17):
                ak.px(g, x, 14 + o, "E")
            ak.px(g, 14, 15 + o, "E"); ak.px(g, 17, 15 + o, "E")
            ak.px(g, 15, 15 + o, "P"); ak.px(g, 16, 15 + o, "P")
            ak.px(g, 15, 16 + o, "E"); ak.px(g, 16, 16 + o, "E")
        if P.get("eyes") != "sleep":
            ak.sym_px(g, 7, 12 + o, "P"); ak.sym_px(g, 8, 12 + o, "P")
    for kind in P.get("props", ()):
        if kind == "notes":
            ak.note(g, 26, 2 + (P.get("i", 0) % 2), "Y")
            ak.note(g, 2, 8, "C", small=True)
        elif kind == "spark":
            ak.sparkle(g, 27, 3); ak.sparkle(g, 3, 6)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                ak.sweat(g, 25, 4, big=True)
            else:
                ak.sweat(g, 26, 8, big=True)
        elif kind == "zzz":
            ak.zzz(g, 23 + (P.get("i", 0) % 2), 5, P.get("i", 0))
        elif kind == "sneeze":
            ak.sneeze_spray(g, 19, 12, P.get("i", 0))
        elif kind == "cookie":
            ak.cookie(g, 18, 13, P.get("stage", 0))


def mochi_frame(kind, i):
    if kind in NEW_ANIM:
        return bi.new_frame(kind, i, MOCHI_EXTRA.get(kind))
    if kind == "idle":
        return {"dy": (0, 0, 1, 1)[i], "wag": (0, 1, 2, 1)[i], "eyes": "open"}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i], "wag": 1}
    if kind == "groove":
        return {"dy": (0, -1, -2, -1)[i], "wag": (2, -1, 2, -1)[i],
                "eyes": ("happy", "open")[i % 2], "mouth": "open" if i % 2 else "smile",
                "props": ("notes",), "i": i}
    if kind == "hot":
        return {"dy": 1, "wag": -1, "eyes": "droopy", "mouth": "small", "ears": 1,
                "ear_tip": 1, "props": ("sweat",), "i": i}
    if kind == "wow":
        return {"dy": (0, -1, 0, -1)[i], "wag": 3, "eyes": "big", "mouth": "open",
                "props": ("spark",), "i": i}
    if kind == "sleep":
        return {"dy": 1, "wag": -2, "eyes": "sleep", "mouth": "small", "ears": 1,
                "props": ("zzz",), "i": i}
    if kind == "boop":
        return {"eyes": "happy", "mouth": "open", "wag": 0, "i": i, "sq": (0.92, 0.86)[i]}
    raise ValueError(kind)


def mochi_render(kind, i):
    P = mochi_frame(kind, i)
    dy = P.get("dy", 0)
    g = {}
    mochi(g, P)
    mochi_face(g, P, dy)
    img = cell_image(narrow_step(g, P), PAL["mochi"])
    if P.get("sq"):
        img = ak.squash_img(img, sy=P["sq"], sx=1.0 + (1 - P["sq"]) * 0.9)
    img = apply_img_ops(img, P)
    return img


MOCHI_EXTRA = {
    "jump": {"wag": (0, 1, 2, 1)},
    "wave": {"wag": (2, 1, -2, -1)},
    "sneeze": {"wag": (0, 0, -2, -1)},
    "laugh": {"wag": (2, 1, -1, 0)},
    "stretch": {"wag": (0, 1, 2, 1)},
    "munch": {"wag": (0, 1, 0, -1)},
    "dizzy": {"wag": (1, 0, -1, 0)},
    "heart": {"wag": (1, 2, 1, 2)},
}


# ================================================================ BLOOP

def bloop_shapes(g, dy=0):
    cy, rx, ry = 18.0, 10.4, 10.6
    for y in range(7, 26):
        t = (y + 0.5 - cy) / ry
        if abs(t) > 1:
            continue
        hw = rx * math.sqrt(1 - t * t)
        ak.span(g, y + dy, int(round(16 - hw)), int(round(15 + hw)))
    for (y, extra) in ((26, 1), (27, 3)):
        ak.span(g, y + dy, 16 - 10 - extra, 15 + 10 + extra)
    for (y, x0, x1) in ((22, 26, 27), (23, 27, 28), (24, 27, 28)):
        ak.span(g, y + dy, x0, x1)


def bloop(g, P):
    dy = P.get("dy", 0)
    bloop_shapes(g, dy)
    ak.shade(g, hi_rows=3, hi_cols=2, sh_cols=2)
    ak.outline(g, "K")


def bloop_face(g, P, dy):
    st = P.get("eyes", "open")
    # face sits one row higher than v1.17.0 so a squashed frame never pushes eyes or
    # mouth into the accessory scarf band (rows 21..24)
    if not P.get("back"):
        ak.eye_state(g, 10, 12 + dy, st)
        mouth = P.get("mouth", "smile")
        if mouth == "smile":
            ak.px(g, 15, 18 + dy, "E"); ak.px(g, 16, 18 + dy, "E")
        elif mouth == "open":
            ak.px(g, 15, 18 + dy, "E"); ak.px(g, 16, 18 + dy, "E")
            ak.px(g, 15, 19 + dy, "E"); ak.px(g, 16, 19 + dy, "E")
        elif mouth == "yawn":
            for x in (14, 15, 16, 17):
                ak.px(g, x, 17 + dy, "E")
            ak.px(g, 14, 18 + dy, "E"); ak.px(g, 17, 18 + dy, "E")
            ak.px(g, 15, 18 + dy, "P"); ak.px(g, 16, 18 + dy, "P")
            for x in (15, 16):
                ak.px(g, x, 19 + dy, "E")
        if st != "sleep":
            ak.sym_px(g, 7, 17 + dy, "P"); ak.sym_px(g, 8, 17 + dy, "P")
    # glassy highlight on the top-left shoulder
    for (x, y) in ((11, 9), (12, 8), (13, 8), (10, 10)):
        if g.get((x, y + dy)) in ("B", "H", "S", "D"):
            ak.px(g, x, y + dy, "W")
    ak.sym_px(g, 21, 15 + dy, "C")
    for kind in P.get("props", ()):
        if kind == "notes":
            ak.note(g, 26, 2 + (P.get("i", 0) % 2), "Y")
            ak.note(g, 2, 8, "C", small=True)
        elif kind == "spark":
            ak.sparkle(g, 27, 4); ak.sparkle(g, 3, 7)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                ak.sweat(g, 25, 4, big=True)
            else:
                ak.sweat(g, 26, 8, big=True)
        elif kind == "zzz":
            ak.zzz(g, 23 + (P.get("i", 0) % 2), 6, P.get("i", 0))
        elif kind == "sneeze":
            ak.sneeze_spray(g, 19, 16, P.get("i", 0))
        elif kind == "cookie":
            ak.cookie(g, 18, 17, P.get("stage", 0))


def bloop_frame(kind, i):
    if kind in NEW_ANIM:
        return bi.new_frame(kind, i, BLOOP_EXTRA.get(kind))
    if kind == "idle":
        return {"dy": (0, 0, 1, 1)[i], "eyes": "open"}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i]}
    if kind == "groove":
        return {"dy": (0, -1, 0, -1)[i], "eyes": ("happy", "open")[i % 2],
                "mouth": "open" if i % 2 else "smile", "props": ("notes",), "i": i,
                "sq": (0.97, 1.04, 0.98, 1.03)[i]}
    if kind == "hot":
        return {"dy": 0, "eyes": "droopy", "mouth": "small", "props": ("sweat",), "i": i,
                "sq": (0.94, 0.91)[i]}
    if kind == "wow":
        return {"dy": (0, -1, 0, -1)[i], "eyes": "big", "mouth": "open",
                "props": ("spark",), "i": i}
    if kind == "sleep":
        return {"dy": 0, "eyes": "sleep", "mouth": "smile", "props": ("zzz",), "i": i,
                "sq": 0.93}
    if kind == "boop":
        return {"eyes": "happy", "mouth": "open", "i": i, "sq": (0.97, 0.94)[i]}
    raise ValueError(kind)


def bloop_render(kind, i):
    P = bloop_frame(kind, i)
    dy = P.get("dy", 0)
    g = {}
    bloop(g, P)
    bloop_face(g, P, dy)
    img = cell_image(narrow_step(g, P), PAL["bloop"])
    if P.get("sq"):
        img = ak.squash_img(img, sy=P["sq"], sx=1.0 + (1 - P["sq"]) * 0.9)
    img = apply_img_ops(img, P)
    return img


BLOOP_EXTRA = {}


# ================================================================ WATT

WATT_HEAD = [(4, 8, 23), (5, 7, 24), (6, 6, 25), (7, 6, 25), (8, 6, 25), (9, 6, 25),
             (10, 6, 25), (11, 6, 25), (12, 6, 25), (13, 6, 25), (14, 6, 25),
             (15, 6, 25), (16, 7, 24), (17, 8, 23)]
WATT_BODY = [(19, 10, 21), (20, 9, 22), (21, 9, 22), (22, 9, 22), (23, 9, 22),
             (24, 9, 22), (25, 9, 22), (26, 9, 22), (27, 10, 21)]


def watt(g, P):
    dy = P.get("dy", 0)
    # antenna
    ak.span(g, 0 + dy, 15, 16); ak.span(g, 1 + dy, 14, 17)
    ak.span(g, 2 + dy, 15, 16); ak.span(g, 3 + dy, 15, 16)
    for (y, x0, x1) in WATT_HEAD:
        ak.span(g, y + dy, x0, x1)
    for y in (9, 10, 11):
        ak.sym_span(g, y + dy, 4, 5)
    for (y, x0, x1) in WATT_BODY:
        ak.span(g, y + dy, x0, x1)
    for (y, x0, x1) in ((21, 7, 8), (22, 6, 8), (23, 6, 8), (24, 7, 8)):
        ak.span(g, y + dy, x0, x1); ak.span(g, y + dy, ak.mir(x1), ak.mir(x0))
    for y in (28, 29):
        ak.span(g, y + dy, 9, 13); ak.span(g, y + dy, 18, 22)
    ak.shade(g, hi_rows=2, hi_cols=2, sh_cols=2)
    ak.outline(g, "K")


def watt_face(g, P, dy):
    st = P.get("eyes", "open")
    if P.get("back"):
        # back of the head: vent slats, no screen
        for y in (9, 12, 15):
            ak.span(g, y + dy, 11, 20, "S")
        return
    # screen inset
    for (y, x0, x1) in [(7, 10, 21), (8, 9, 22), (9, 9, 22), (10, 9, 22), (11, 9, 22),
                        (12, 9, 22), (13, 9, 22), (14, 10, 21)]:
        ak.span(g, y + dy, x0, x1, "N")
    if st in ("dizzy", "dizzy_b", "heart"):
        pat = {"dizzy": ["###", "..#", ".##"],
               "dizzy_b": [".##", "#..", "###"],
               "heart": ["#.#", "###", ".#."]}[st]
        col = "P" if st == "heart" else "Y"
        for xa in (11, 18):
            for j, row in enumerate(pat):
                for k, ch in enumerate(row):
                    if ch == "#":
                        ak.px(g, xa + k, 9 + j + dy, col)
    else:
        for (xa, xb) in ((11, 13), (18, 20)):
            if st == "open":
                rows = (9, 10, 11)
            elif st == "blink":
                rows = (10, 11)
            elif st == "half":
                rows = (10, 11)
            elif st == "shut":
                rows = (11,)
            elif st == "happy":
                rows = (10,)
            elif st == "sleep":
                rows = (11,)
            elif st == "big":
                rows = (9, 10, 11, 12)
            elif st == "droopy":
                rows = (10, 11)
            else:
                rows = (9, 10, 11)
            for y in rows:
                ak.span(g, y + dy, xa, xb, "Y")
    # LED smile
    mouth = P.get("mouth", "smile")
    if mouth == "smile":
        ak.span(g, 13 + dy, 14, 17, "Y"); ak.span(g, 12 + dy, 15, 16, "Y")
    elif mouth == "open":
        ak.span(g, 13 + dy, 13, 18, "Y"); ak.span(g, 12 + dy, 15, 16, "Y")
    elif mouth == "small":
        ak.span(g, 13 + dy, 15, 16, "Y")
    elif mouth == "yawn":
        ak.span(g, 12 + dy, 15, 16, "Y")
        ak.span(g, 13 + dy, 13, 18, "Y")
        ak.span(g, 14 + dy, 14, 17, "Y")
    # antenna bulb + chest light
    for x in (14, 15, 16, 17):
        if g.get((x, 1 + dy)) == "B":
            ak.px(g, x, 1 + dy, "Y")
    for y in (21, 22):
        ak.span(g, y + dy, 15, 16, "C")
    for kind in P.get("props", ()):
        if kind == "notes":
            ak.note(g, 26, 2 + (P.get("i", 0) % 2), "Y")
            ak.note(g, 2, 8, "C", small=True)
        elif kind == "spark":
            ak.sparkle(g, 27, 4); ak.sparkle(g, 3, 7)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                ak.sweat(g, 25, 4, big=True)
            else:
                ak.sweat(g, 26, 8, big=True)
        elif kind == "zzz":
            ak.zzz(g, 23 + (P.get("i", 0) % 2), 6, P.get("i", 0))
        elif kind == "sneeze":
            ak.sneeze_spray(g, 19, 11, P.get("i", 0))
        elif kind == "cookie":
            ak.cookie(g, 18, 13, P.get("stage", 0))


def watt_frame(kind, i):
    if kind in NEW_ANIM:
        return bi.new_frame(kind, i, WATT_EXTRA.get(kind))
    if kind == "idle":
        return {"dy": (0, 0, 1, 1)[i], "eyes": "open"}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i]}
    if kind == "groove":
        return {"dy": (0, -1, -2, -1)[i], "eyes": ("happy", "open")[i % 2],
                "mouth": "open" if i % 2 else "smile", "props": ("notes",), "i": i}
    if kind == "hot":
        return {"dy": 1, "eyes": "droopy", "mouth": "small", "props": ("sweat",), "i": i}
    if kind == "wow":
        return {"dy": (0, -1, 0, -1)[i], "eyes": "big", "mouth": "open",
                "props": ("spark",), "i": i}
    if kind == "sleep":
        return {"dy": 1, "eyes": "sleep", "mouth": "small", "props": ("zzz",), "i": i}
    if kind == "boop":
        return {"eyes": "happy", "mouth": "open", "i": i, "sq": (0.9, 0.84)[i]}
    raise ValueError(kind)


def watt_render(kind, i):
    P = watt_frame(kind, i)
    dy = P.get("dy", 0)
    g = {}
    watt(g, P)
    watt_face(g, P, dy)
    img = cell_image(narrow_step(g, P), PAL["watt"])
    if P.get("sq"):
        img = ak.squash_img(img, sy=P["sq"], sx=1.0 + (1 - P["sq"]) * 0.9)
    img = apply_img_ops(img, P)
    return img


WATT_EXTRA = {}


# ================================================================ PIP

PIP_BODY = [(5, 11, 20), (6, 10, 21), (7, 9, 22), (8, 8, 23), (9, 8, 23), (10, 7, 24),
            (11, 7, 24), (12, 6, 25), (13, 6, 25), (14, 6, 25), (15, 6, 25),
            (16, 6, 25), (17, 6, 25), (18, 6, 25), (19, 6, 25), (20, 6, 25),
            (21, 7, 24), (22, 7, 24), (23, 8, 23), (24, 8, 23), (25, 9, 22),
            (26, 10, 21), (27, 11, 20)]
PIP_TUFTS = [(2, 8, 11), (3, 8, 11), (4, 8, 12), (5, 8, 12), (6, 9, 12)]
PIP_WINGS = [(15, 4, 5), (16, 4, 5), (17, 4, 5), (18, 4, 5), (19, 4, 5), (20, 4, 5),
             (21, 5, 5), (22, 5, 5)]


def pip(g, P):
    dy = P.get("dy", 0)
    wing = P.get("wing", 0)
    ak.sym_span(g, 1 + dy, 9, 10)
    for (y, x0, x1) in PIP_TUFTS:
        ak.sym_span(g, y + dy, x0, x1)
    for (y, x0, x1) in PIP_BODY:
        ak.span(g, y + dy, x0, x1)
    for (y, x0, x1) in PIP_WINGS:
        ak.sym_span(g, y + dy, x0 - wing, x1)
    ak.shade(g, hi_rows=3, hi_cols=2, sh_cols=2)
    ak.outline(g, "K")


def pip_face(g, P, dy):
    st = P.get("eyes", "open")
    mouth = P.get("mouth", "small")
    ex = P.get("eye_x", 9)
    ey = P.get("eye_y", 9)
    if not P.get("back"):
        # face disc
        for (y, x0, x1) in [(8, 10, 21), (9, 9, 22), (10, 8, 23), (11, 8, 23), (12, 8, 23),
                            (13, 8, 23), (14, 9, 22), (15, 10, 21)]:
            ak.span(g, y + dy, x0, x1, "H")
        if st not in ("sleep", "happy", "dizzy", "dizzy_b", "heart"):
            for cx0 in (ex, ex + 9):
                for y in range(9, 14):
                    for x in range(cx0, cx0 + 5):
                        if 0 <= (x - cx0 - 2) ** 2 + (y - 11) ** 2 <= 6:
                            ak.put(g, x, y + dy, "S")
        ak.eye_state(g, ex, ey + dy, st)
        # beak
        if mouth == "yawn":
            for (x, y) in ((15, 13), (16, 13), (14, 14), (15, 14), (16, 14), (17, 14)):
                ak.px(g, x, y + dy, "Y")
            for x in (14, 15, 16, 17):
                ak.px(g, x, 15 + dy, "E")
            ak.px(g, 14, 16 + dy, "E"); ak.px(g, 17, 16 + dy, "E")
            ak.px(g, 15, 16 + dy, "P"); ak.px(g, 16, 16 + dy, "P")
            ak.px(g, 15, 17 + dy, "E"); ak.px(g, 16, 17 + dy, "E")
            ak.px(g, 15, 18 + dy, "Y"); ak.px(g, 16, 18 + dy, "Y")
        else:
            for (x, y) in ((15, 13), (16, 13), (14, 14), (17, 14), (15, 14), (16, 14), (15, 15), (16, 15)):
                ak.px(g, x, y + dy, "Y")
            if mouth == "open":
                ak.px(g, 15, 16 + dy, "E"); ak.px(g, 16, 16 + dy, "E")
                ak.px(g, 15, 17 + dy, "E"); ak.px(g, 16, 17 + dy, "E")
            else:
                ak.px(g, 15, 16 + dy, "E"); ak.px(g, 16, 16 + dy, "E")
    # chest feathers
    for (x, y) in ((13, 21), (18, 21), (15, 23), (16, 23), (13, 25), (18, 25)):
        ak.px(g, x, y + dy, "S"); ak.px(g, x + 1, y + dy, "S")
    # talons
    for x in (12, 13, 18, 19):
        ak.px(g, x, 28 + dy, "Y"); ak.px(g, x, 29 + dy, "Y")
    for kind in P.get("props", ()):
        if kind == "notes":
            ak.note(g, 26, 2 + (P.get("i", 0) % 2), "Y")
            ak.note(g, 2, 8, "C", small=True)
        elif kind == "spark":
            ak.sparkle(g, 27, 4); ak.sparkle(g, 3, 7)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                ak.sweat(g, 25, 4, big=True)
            else:
                ak.sweat(g, 26, 8, big=True)
        elif kind == "zzz":
            ak.zzz(g, 23 + (P.get("i", 0) % 2), 6, P.get("i", 0))
        elif kind == "sneeze":
            ak.sneeze_spray(g, 19, 14, P.get("i", 0))
        elif kind == "cookie":
            ak.cookie(g, 18, 15, P.get("stage", 0))


def pip_frame(kind, i):
    if kind in NEW_ANIM:
        return bi.new_frame(kind, i, PIP_EXTRA.get(kind))
    if kind == "idle":
        return {"dy": (0, 0, 1, 1)[i], "eyes": "open", "wing": (0, 1, 0, 0)[i]}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i]}
    if kind == "groove":
        return {"dy": (0, -1, -2, -1)[i], "eyes": ("happy", "open")[i % 2],
                "mouth": "open" if i % 2 else "small", "props": ("notes",), "i": i,
                "wing": (1, 0, 1, 0)[i]}
    if kind == "hot":
        return {"dy": 1, "eyes": "droopy", "mouth": "small", "props": ("sweat",), "i": i,
                "wing": 1}
    if kind == "wow":
        return {"dy": (0, -1, 0, -1)[i], "eyes": "big", "mouth": "open",
                "props": ("spark",), "i": i, "wing": 1}
    if kind == "sleep":
        return {"dy": 1, "eyes": "sleep", "mouth": "small", "props": ("zzz",), "i": i}
    if kind == "boop":
        return {"eyes": "happy", "mouth": "open", "i": i, "sq": (0.9, 0.84)[i]}
    raise ValueError(kind)


def pip_render(kind, i):
    P = pip_frame(kind, i)
    dy = P.get("dy", 0)
    g = {}
    pip(g, P)
    pip_face(g, P, dy)
    img = cell_image(narrow_step(g, P), PAL["pip"])
    if P.get("sq"):
        img = ak.squash_img(img, sy=P["sq"], sx=1.0 + (1 - P["sq"]) * 0.9)
    img = apply_img_ops(img, P)
    return img


PIP_EXTRA = {
    "jump": {"wing": (0, 1, 2, 1)},
    "wave": {"wing": (1, 0, 1, 0)},
    "sneeze": {"wing": (0, 0, 1, 1)},
    "laugh": {"wing": (1, 0, 1, 0)},
    "stretch": {"wing": (0, 0, 2, 1)},
    "munch": {"wing": (0, 0, 0, 0)},
    "dizzy": {"wing": (1, 0, 1, 0), "eye_x": (10, 10, 10, 10)},
    "heart": {"wing": (0, 1, 2, 1), "eye_y": (8, 8, 8, 8)},
}


RENDERERS = {"mochi": mochi_render, "bloop": bloop_render, "watt": watt_render, "pip": pip_render}


def cell_image(g, pal):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    px_ = img.load()
    for (x, y), c in g.items():
        if c in pal:
            px_[x, y] = pal[c] + (255,)
    return img


def build_char(cid):
    pal = PAL[cid]
    sheet = Image.new("RGBA", (COLS * CELL, ROWS * CELL), (0, 0, 0, 0))
    for idx, (kind, i) in enumerate(FRAME_SPEC):
        sheet.paste(RENDERERS[cid](kind, i), ((idx % COLS) * CELL, (idx // COLS) * CELL))
    outdir = os.path.join(ROOT, "public", "assets", "characters")
    os.makedirs(outdir, exist_ok=True)
    png = os.path.join(outdir, f"{cid}.png")
    sheet.save(png)
    manifest = {
        "id": cid,
        "name": CHARS[cid]["name"],
        "tagline": CHARS[cid]["tagline"],
        "image": f"assets/characters/{cid}.png",
        "cell": CELL,
        "cols": COLS,
        "rows": ROWS,
        "nativeScale": 5,
        "animations": ANIMATIONS,
        "lines": LINES[cid],
    }
    with open(os.path.join(outdir, f"{cid}.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print("character", cid, png, sheet.size)
    return sheet, pal


def build_inky_assets():
    out = os.path.join(ROOT, "public", "assets", "inky-sheet.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bi.build_sheet().save(out)
    outdir = os.path.join(ROOT, "public", "assets", "characters")
    os.makedirs(outdir, exist_ok=True)
    manifest = {
        "id": "inky",
        "name": "Inky",
        "tagline": "the squid",
        "image": "assets/inky-sheet.png",
        "cell": bi.CELL,
        "cols": bi.COLS,
        "rows": bi.ROWS,
        "nativeScale": 5,
        "animations": bi.ANIMATIONS,
        "lines": INKY_LINES,
    }
    with open(os.path.join(outdir, "inky.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print("character inky ->", out)
    return out


def anim10_preview(sheets):
    """Contact sheet of the 10 new animations: one row per animation, 4 frames per pet,
    five pet blocks across. Reads the built sheets (what actually ships)."""
    scale, pad, gap, label_w = 3, 4, 14, 110
    cw = CELL * scale
    pets = ["inky", "mochi", "bloop", "watt", "pip"]
    kinds = bi.NEW_KINDS
    group_w = 4 * cw + 3 * pad
    W_ = label_w + len(pets) * group_w + (len(pets) - 1) * gap + pad * 2
    H_ = 28 + len(kinds) * (cw + pad) + pad
    bg = Image.new("RGB", (W_, H_), (21, 17, 15))
    d = ImageDraw.Draw(bg)
    for pi, pid in enumerate(pets):
        x0 = label_w + pi * (group_w + gap)
        d.text((x0 + 4, 8), pid.upper(), fill=(255, 205, 110))
    for r, kind in enumerate(kinds):
        y0 = 28 + r * (cw + pad)
        anim = bi.ANIMATIONS[kind]
        d.text((4, y0 + cw // 2 - 12), kind.upper(), fill=(214, 200, 184))
        d.text((4, y0 + cw // 2 + 1), "cells " + ",".join(str(x) for x in anim["frames"]),
               fill=(150, 140, 130))
        d.text((4, y0 + cw // 2 + 13), f"{anim['fps']}fps " + ("loop" if anim["loop"] else "once"),
               fill=(150, 140, 130))
        for pi, pid in enumerate(pets):
            sheet, _pal = sheets[pid]
            for fi, idx in enumerate(anim["frames"]):
                box = ((idx % COLS) * CELL, (idx // COLS) * CELL,
                       (idx % COLS) * CELL + CELL, (idx // COLS) * CELL + CELL)
                piece = sheet.crop(box).resize((cw, cw), Image.NEAREST)
                x = label_w + pi * (group_w + gap) + fi * (cw + pad)
                bg.paste(piece, (x, y0), piece)
    out = os.path.join(HERE, "anim10_preview.png")
    bg.save(out)
    print("preview", out, bg.size)
    return out


def contact_sheet(sheets):
    poses = [0, 6, 12, 16, 10, 20]
    names = ["IDLE", "GROOVE", "WOW", "SLEEP", "HOT", "BOOP"]
    scale, pad, label_w = 6, 6, 82
    cw = CELL * scale
    cols = len(poses)
    rowsn = len(sheets)
    W_ = label_w + cols * (cw + pad) + pad
    H_ = 20 + rowsn * (cw + pad) + pad
    bg = Image.new("RGB", (W_, H_), (21, 17, 15))
    d = ImageDraw.Draw(bg)
    for c, nm in enumerate(names):
        d.text((label_w + c * (cw + pad) + 4, 5), nm, fill=(214, 200, 184))
    for r, (cid, (sheet, pal)) in enumerate(sheets.items()):
        y0 = 20 + r * (cw + pad)
        d.text((6, y0 + cw // 2 - 4), cid.upper(), fill=(255, 205, 110))
        for c, idx in enumerate(poses):
            box = ((idx % COLS) * CELL, (idx // COLS) * CELL,
                   (idx % COLS) * CELL + CELL, (idx // COLS) * CELL + CELL)
            piece = sheet.crop(box).resize((cw, cw), Image.NEAREST)
            bg.paste(piece, (label_w + c * (cw + pad), y0), piece)
    out = os.path.join(HERE, "chars_preview.png")
    bg.save(out)
    print("preview", out, bg.size)
    return out


# ================================================================ dialogue

IDLE_LINES = {
    "mochi": ["Mochi on watch.", "Mrrp.", "Pet me. I allow it.", "I knocked nothing over.", "Sunbeam spot: taken.", "Tail report: twitchy."],
    "bloop": ["Bloop.", "Wobble wobble.", "I'm a puddle with opinions.", "Boop me and I jiggle.", "Blub.", "Hydration: excellent."],
    "watt": ["Systems nominal.", "Beep.", "Battery: vibes.", "Ping received.", "All circuits cozy.", "Running at 32 bits of joy."],
    "pip": ["Hoo.", "Who's awake? Me.", "Night shift ready.", "Head tilt: 15 degrees.", "Feathers: fluffed.", "Wide awake. Mostly."],
}
LINES = {
    "mochi": {
        "idle": IDLE_LINES["mochi"],
        "groove": ["Tail twitch approved.", "This beat is catnip.", "Oh, I like this one."],
        "hot": ["Too warm for fur.", "Flattening my ears…", "Little toasty."],
        "wow": ["Ooh, shiny. Watching it.", "Something's moving!", "Ears up! Fleet's busy."],
        "sleep": ["Nap time. Obviously.", "Curled up… zzz.", "Five more minutes of catnap."],
        "boop": ["Mrrow!", "Purr…", "Mew!", "Hehe. Again."],
        "pet": ["Purrrrr…", "That's the spot.", "Mmm, chin scratches.", "10/10 pets. More."],
        "greet": ["Morning, Squid.", "Afternoon, Squid.", "Evening, Squid.", "Still up? I'll keep watch."],
        "done": ["All done — mrrp!", "Reply's in, Squid."],
        "hooray": ["Best friends! ♥", "That's a lot of pets!", "Purr patrol, off duty."],
        "play": ["Pounce!", "Ball? Ball!", "Got it. Batted it.", "Oh no, it's rolling."],
        "treat": ["Crunch crunch.", "Snack time. Obviously.", "A cookie. For me? Purr.", "Nom."],
        "roam": ["Exploring the sill.", "Tail patrol.", "Just checking the room."],
    },
    "bloop": {
        "idle": IDLE_LINES["bloop"],
        "groove": ["Wub wub.", "Jelly jam!", "Bloop to the beat."],
        "hot": ["Melting…", "Getting runny!", "I'm a puddle now."],
        "wow": ["Ooooh.", "A wobble of excitement.", "Look at it go!"],
        "sleep": ["Sleeping in a puddle.", "Blub… blub…", "Nap puddle engaged."],
        "boop": ["Blooop!", "Jiggle!", "Squish!", "Wobble wobble."],
        "pet": ["Jiggly happy…", "Pet = jiggle.", "Ooh, squishy scritches.", "More wobble, please."],
        "greet": ["Bloop, Squid.", "Morning, Squid!", "Puddle's open.", "Still up? Bloop."],
        "done": ["Done! Bloop.", "All replied."],
        "hooray": ["Best puddles! ♥", "Jiggle of joy!", "Squish pals forever."],
        "play": ["Boing!", "Catch it!", "Wobble chase!", "Bounce or bloop?"],
        "treat": ["Slurp. Nom.", "Cookie! *jiggle*", "Sweet. Very sweet.", "Gulp."],
        "roam": ["Sliding around.", "Ooze patrol.", "Wobbling over there."],
    },
    "watt": {
        "idle": IDLE_LINES["watt"],
        "groove": ["Now playing: bangers.", "Beat detected. Bouncing.", "Volume: yes."],
        "hot": ["Thermal throttle warning.", "Fan spinning up!", "Toasty circuits."],
        "wow": ["Task detected. Processing.", "Wow. Logging that.", "Eyes on target!"],
        "sleep": ["Standby mode.", "Low power sleep.", "Charging… zzz."],
        "boop": ["Boop accepted.", "Bzzt!", "Error: too cute.", "Hehe. Beep."],
        "pet": ["Head pat received.", "Sensors: happy.", "Warm fuzzies online.", "Affection: 100%."],
        "greet": ["Hello, Squid.", "Good morning, Squid.", "Systems ready, Squid.", "Still up? Me too."],
        "done": ["Task complete.", "Reply transmitted."],
        "hooray": ["Friend status: maxed ♥", "Best circuity.", "Beep boop bestie."],
        "play": ["Fetch query: accepted.", "Rolling ball detected.", "Catch routine complete.", "Ball. Must chase."],
        "treat": ["Fuel module: cookie.", "Battery snack. Yum.", "Crunch.exe running.", "Nom verified."],
        "roam": ["Routine walk.", "Checking the dock.", "Patrol loop: active."],
    },
    "pip": {
        "idle": IDLE_LINES["pip"],
        "groove": ["Head bobbing enabled.", "Hoot to the beat.", "Wings agree."],
        "hot": ["Warm feathers.", "Wings out — cooling.", "Getting fluffy-hot."],
        "wow": ["Eyes on it!", "Ooh, a hoot-worthy thing.", "Watching closely."],
        "sleep": ["Hoo… zzz.", "Tucking in.", "Owl on standby."],
        "boop": ["Hoo-hoo!", "Fluff!", "Tilt!", "Hehe. Hoo."],
        "pet": ["Feathers ruffling joyfully.", "Hoo… that's nice.", "Chest scratches. Good.", "Hoo-hoo happy."],
        "greet": ["Hoo there, Squid.", "Morning, Squid.", "Afternoon, Squid.", "Evening, Squid. Night shift here."],
        "done": ["Done — hoo!", "All answered."],
        "hooray": ["Hoo-ray! ♥", "Fluffiest friends.", "Best flock of two."],
        "play": ["Hooo! A toy!", "Dive? Dive!", "Caught it. Hoo.", "Toss it again."],
        "treat": ["Hoo — cookie!", "Nom nom. Talons full.", "A fine little snack.", "Munch munch."],
        "roam": ["Hopping around.", "Night patrol.", "Stretching the wings."],
    },
}

INKY_LINES = {
    "idle": ["Boop me.", "Inky on watch.", "All quiet on {host}.", "Tap me, I squish.", "Doing squid things.", "Dashboard's warm."],
    "groove": ["Good track.", "Tentacles approved.", "Bop mode: on.", "This beat slaps."],
    "hot": ["It's toasty in here.", "GPU's cookin'!", "Sweating over here.", "PC's running hot — mind the temps."],
    "wow": ["A fleet agent is working!", "Busy busy. On it.", "Fleet's moving!", "Something's cooking on the board."],
    "sleep": ["Zzz…", "Five more minutes…", "Napping. Wake me if it breaks."],
    "boop": ["Squish!", "Boop!", "Hehe.", "Oof — gentle!", "♥"],
    "pet": ["Tentacle scratches… nice.", "Pet = squish. Good.", "Squid purr. Yes that's a thing.", "More boops, please."],
    "greet": ["Morning, Squid.", "Afternoon, Squid.", "Evening, Squid.", "Still up?"],
    "done": ["All done, Squid!", "Reply's in!"],
    "hooray": ["Best friends! ♥", "Lots of boops — thank you!", "Squid squad, forever."],
    "play": ["Ball! Mine now.", "Ink splash incoming.", "Throw it again!", "Got it. Booped it."],
    "treat": ["Nom nom nom.", "A cookie? For me?", "Squid snack. Delicious.", "Crunch crunch."],
    "roam": ["Wanderin'…", "Stretching the tentacles.", "Just patrolling the tank."],
}


def main():
    build_inky_assets()
    sheets = {"inky": (bi.build_sheet(), bi.PAL)}
    for cid in RENDERERS:
        sheets[cid] = build_char(cid)
    if "--preview" in sys.argv or True:
        contact_sheet(sheets)
        anim10_preview(sheets)


if __name__ == "__main__":
    main()
