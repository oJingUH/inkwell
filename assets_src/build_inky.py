"""Inky the squid - Inkwell's mascot (new 'Neon Sticker' art, 32x32 cells, 8x8 sheet)."""
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artkit as ak  # noqa: E402

CELL = ak.CELL
COLS = 8
ROWS = 8

PAL = {
    "K": (20, 18, 30), "B": (86, 224, 110), "S": (44, 164, 84), "D": (28, 112, 62),
    "H": (186, 255, 150), "E": (22, 18, 34), "W": (250, 255, 240), "P": (255, 110, 140),
    "Y": (255, 204, 92), "C": (40, 224, 200),
}

SPANS = [(2, 14, 17), (3, 12, 19), (4, 10, 21), (5, 9, 22), (6, 8, 23), (7, 7, 24),
         (8, 6, 25), (9, 6, 25), (10, 6, 25), (11, 5, 26), (12, 5, 26), (13, 5, 26),
         (14, 6, 25), (15, 6, 25), (16, 7, 24), (17, 8, 23), (18, 9, 22), (19, 10, 21)]
TENTACLES = ((9, 26), (12, 28), (15, 29), (18, 28), (21, 26))

# The first 24 cells are the original sheet, unchanged and in the same order.
OLD_SPEC = [
    ("idle", 0), ("idle", 1), ("idle", 2), ("idle", 3),
    ("blink", 0), ("blink", 1), ("groove", 0), ("groove", 1),
    ("groove", 2), ("groove", 3), ("hot", 0), ("hot", 1),
    ("wow", 0), ("wow", 1), ("wow", 2), ("wow", 3),
    ("sleep", 0), ("sleep", 1), ("sleep", 2), ("sleep", 3),
    ("boop", 0), ("boop", 1), ("idle", 0), ("idle", 0),
]

# 10 new animations: 4 cells each, appended at indices 24..63 (rows 3..7 of the 8x8 sheet).
NEW_KINDS = ["jump", "spin", "wave", "yawn", "sneeze", "laugh", "stretch", "munch", "dizzy", "heart"]
FRAME_SPEC = OLD_SPEC + [(k, i) for k in NEW_KINDS for i in range(4)]

ANIMATIONS = {
    "idle":    {"frames": [0, 1, 2, 3], "fps": 4, "loop": True},
    "blink":   {"frames": [4, 5, 4], "fps": 14, "loop": False},
    "groove":  {"frames": [6, 7, 8, 9], "fps": 7, "loop": True},
    "hot":     {"frames": [10, 11], "fps": 3, "loop": True},
    "wow":     {"frames": [12, 13, 14, 15], "fps": 7, "loop": True},
    "sleep":   {"frames": [16, 17, 18, 19], "fps": 2, "loop": True},
    "boop":    {"frames": [20, 21, 20], "fps": 12, "loop": False},
    "jump":    {"frames": [24, 25, 26, 27], "fps": 10, "loop": False},
    "spin":    {"frames": [28, 29, 30, 31], "fps": 11, "loop": True},
    "wave":    {"frames": [32, 33, 34, 35], "fps": 8, "loop": True},
    "yawn":    {"frames": [36, 37, 38, 39], "fps": 5, "loop": False},
    "sneeze":  {"frames": [40, 41, 42, 43], "fps": 8, "loop": False},
    "laugh":   {"frames": [44, 45, 46, 47], "fps": 8, "loop": True},
    "stretch": {"frames": [48, 49, 50, 51], "fps": 6, "loop": False},
    "munch":   {"frames": [52, 53, 54, 55], "fps": 6, "loop": True},
    "dizzy":   {"frames": [56, 57, 58, 59], "fps": 6, "loop": True},
    "heart":   {"frames": [60, 61, 62, 63], "fps": 7, "loop": True},
}

# Shared recipe for the 10 new animations (4 frames each). "img" ops run in image space
# after the cell is rasterised: flip -> squash/stretch (fit keeps it inside the cell,
# lift = airborne gap under the feet) -> lean (row shear, base anchored) -> shift.
NEW_ANIM = {
    "jump": [
        {"eyes": "open",  "mouth": "small", "img": {"sy": 0.84, "sx": 1.10, "fit": True}},
        {"eyes": "happy", "mouth": "open",  "img": {"sy": 1.05, "narrow": 0.96, "fit": True}},
        {"eyes": "happy", "mouth": "open",  "img": {"sy": 0.92, "narrow": 0.98, "lift": 3, "fit": True}},
        {"eyes": "happy", "mouth": "open",  "img": {"sy": 0.80, "sx": 1.14, "fit": True}},
    ],
    "spin": [
        {"eyes": "open",  "mouth": "smile", "img": {}},
        {"eyes": "happy", "mouth": "smile", "img": {"narrow": 0.70}},
        {"back": True,                      "img": {"narrow": 0.92}},
        {"eyes": "happy", "mouth": "smile", "img": {"narrow": 0.70, "flip": True}},
    ],
    "wave": [
        {"eyes": "happy", "mouth": "open",  "img": {"lean": 2}},
        {"eyes": "happy", "mouth": "smile", "img": {"lean": 1}},
        {"eyes": "happy", "mouth": "open",  "img": {"lean": -2}},
        {"eyes": "happy", "mouth": "smile", "img": {"lean": -1}},
    ],
    "yawn": [
        {"eyes": "half",  "mouth": "small", "img": {"sy": 0.90, "fit": True}},
        {"eyes": "half",  "mouth": "open",  "img": {"sy": 1.00, "fit": True}},
        {"eyes": "sleep", "mouth": "yawn",  "img": {"sy": 1.06, "narrow": 0.94, "fit": True}},
        {"eyes": "half",  "mouth": "small", "img": {"sy": 0.97, "fit": True}},
    ],
    "sneeze": [
        {"eyes": "half",   "mouth": "small", "img": {}},
        {"eyes": "shut",   "mouth": "small", "img": {"lean": -2, "sy": 1.03, "fit": True}},
        {"eyes": "shut",   "mouth": "open",  "img": {"lean": 2, "sy": 0.94, "sx": 1.04}, "props": ("sneeze",)},
        {"eyes": "droopy", "mouth": "small", "img": {"lean": 1, "sy": 0.97}},
    ],
    "laugh": [
        {"eyes": "happy", "mouth": "open",  "img": {"sy": 0.93, "fit": True}},
        {"eyes": "happy", "mouth": "open",  "img": {"lift": 1, "fit": True}},
        {"eyes": "happy", "mouth": "open",  "img": {"lift": 2, "sy": 1.02, "fit": True}},
        {"eyes": "happy", "mouth": "smile", "img": {"lift": 1, "fit": True}},
    ],
    "stretch": [
        {"eyes": "open",  "mouth": "small", "img": {"sy": 0.86, "fit": True}},
        {"eyes": "half",  "mouth": "small", "img": {"sy": 0.93, "fit": True}},
        {"eyes": "happy", "mouth": "open",  "img": {"sy": 1.00, "narrow": 0.90, "fit": True}},
        {"eyes": "happy", "mouth": "smile", "img": {"sy": 0.95, "fit": True}},
    ],
    "munch": [
        {"eyes": "open",  "mouth": "open",  "img": {}, "props": ("cookie",), "stage": 0},
        {"eyes": "happy", "mouth": "small", "img": {"sy": 0.97}, "props": ("cookie",), "stage": 1},
        {"eyes": "open",  "mouth": "open",  "img": {}, "props": ("cookie",), "stage": 2},
        {"eyes": "happy", "mouth": "small", "img": {"sy": 0.97}, "props": ("cookie",), "stage": 3},
    ],
    "dizzy": [
        {"eyes": "dizzy",   "mouth": "small", "img": {"lean": 2}},
        {"eyes": "dizzy_b", "mouth": "small", "img": {"lean": 1}},
        {"eyes": "dizzy",   "mouth": "small", "img": {"lean": -2}},
        {"eyes": "dizzy_b", "mouth": "small", "img": {"lean": -1}},
    ],
    "heart": [
        {"eyes": "heart", "mouth": "smile", "img": {"sy": 0.95, "fit": True}},
        {"eyes": "heart", "mouth": "open",  "img": {"lift": 1, "fit": True}},
        {"eyes": "heart", "mouth": "open",  "img": {"lift": 2, "sy": 1.02, "fit": True}},
        {"eyes": "heart", "mouth": "smile", "img": {"lift": 1, "fit": True}},
    ],
}


def new_frame(kind, i, extras=None):
    """Base recipe for a new-animation frame + optional per-pet extras ({key: 4-tuple})."""
    P = dict(NEW_ANIM[kind][i])
    P["i"] = i
    if extras:
        for k, vals in extras.items():
            P[k] = vals[i]
    return P


def apply_img_ops(img, P):
    """Run the image-space ops (flip, squash/stretch, lean, shift) for a new-anim frame.
    (narrowing is a geometry op - see artkit.narrow_g - and runs before rasterising.)"""
    ops = P.get("img") or {}
    if not ops:
        return img
    if ops.get("flip"):
        img = ak.flip_h(img)
    if ops.get("sx") or ops.get("sy") or ops.get("lift"):
        img = ak.squash_img(img, sy=ops.get("sy", 1.0), sx=ops.get("sx", 1.0),
                            lift=ops.get("lift", 0), fit=ops.get("fit", False))
    if ops.get("lean"):
        img = ak.lean_img(img, ops["lean"])
    if ops.get("dx") or ops.get("dy"):
        img = ak.shift_img(img, ops.get("dx", 0), ops.get("dy", 0))
    # safety: a lean on a wide frame can push a pixel off the cell edge; nudge back in
    bb = img.getbbox()
    if bb and (bb[0] < 1 or bb[2] > CELL - 1):
        n = (1 - bb[0]) if bb[0] < 1 else (CELL - 1) - bb[2]
        img = ak.shift_img(img, n, 0)
    return img


def narrow_step(g, P):
    return ak.narrow_g(g, (P.get("img") or {}).get("narrow", 1.0))


def inky(g, P):
    dy = P.get("dy", 0)
    wag = P.get("wag", 0)
    for (y, x0, x1) in SPANS:
        ak.span(g, y + dy, x0, x1)
    for i, (xa, end) in enumerate(TENTACLES):
        sway = wag * (1 if i < 2 else (-1 if i > 2 else 0))
        for y in range(20, end + 2):
            off = sway if y >= 26 else 0
            ak.span(g, y + dy, xa + off, xa + 1 + off)
    ak.shade(g, hi_rows=3, hi_cols=2, sh_cols=2)
    ak.outline(g, "K")


def inky_face(g, P, dy):
    state = P.get("eyes", "open")
    mouth = P.get("mouth", "smile")
    if not P.get("back"):
        ak.eye_state(g, 9, 8 + dy, state)
        if state != "sleep":
            ak.sym_px(g, 6, 14 + dy, "P"); ak.sym_px(g, 7, 14 + dy, "P")
        if mouth == "smile":
            ak.px(g, 14, 16 + dy, "E"); ak.px(g, 17, 16 + dy, "E")
            ak.px(g, 15, 17 + dy, "E"); ak.px(g, 16, 17 + dy, "E")
        elif mouth == "open":
            for x in (14, 15, 16, 17):
                ak.px(g, x, 16 + dy, "E")
            ak.px(g, 15, 17 + dy, "E"); ak.px(g, 16, 17 + dy, "E")
        elif mouth == "small":
            ak.px(g, 15, 16 + dy, "E"); ak.px(g, 16, 16 + dy, "E")
        elif mouth == "yawn":
            for x in (14, 15, 16, 17):
                ak.px(g, x, 16 + dy, "E")
            ak.px(g, 14, 17 + dy, "E"); ak.px(g, 17, 17 + dy, "E")
            ak.px(g, 15, 17 + dy, "P"); ak.px(g, 16, 17 + dy, "P")
            ak.px(g, 15, 18 + dy, "E"); ak.px(g, 16, 18 + dy, "E")
    # props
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
                ak.sweat_drop(g, 21, 3)
        elif kind == "zzz":
            ak.zzz(g, 23 + (P.get("i", 0) % 2), 6 - (P.get("i", 0) % 2), P.get("i", 0))
        elif kind == "sneeze":
            ak.sneeze_spray(g, 19, 14, P.get("i", 0))
        elif kind == "cookie":
            ak.cookie(g, 18, 15, P.get("stage", 0))


# per-kind secondary motion on Inky only (tentacle sway)
INKY_EXTRA = {
    "jump": {"wag": (0, 1, 2, 1)},
    "wave": {"wag": (2, 1, -2, -1)},
    "sneeze": {"wag": (0, 0, -2, -1)},
    "laugh": {"wag": (1, 0, -1, 0)},
    "stretch": {"wag": (0, 1, 1, 0)},
    "munch": {"wag": (0, 1, 0, -1)},
    "dizzy": {"wag": (1, 0, -1, 0)},
    "heart": {"wag": (0, 1, 0, -1)},
}


def frame(kind, i):
    if kind in NEW_ANIM:
        return new_frame(kind, i, INKY_EXTRA.get(kind))
    if kind == "idle":
        return {"dy": (0, 0, 1, 1)[i], "eyes": "open", "wag": (0, 1, 0, -1)[i]}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i], "wag": 0}
    if kind == "groove":
        return {"dy": (0, -1, -2, -1)[i], "eyes": ("happy", "open")[i % 2],
                "mouth": "open" if i % 2 else "smile", "props": ("notes",), "i": i,
                "wag": (1, 0, -1, 0)[i]}
    if kind == "hot":
        return {"dy": 1, "eyes": "droopy", "mouth": "small", "props": ("sweat",), "i": i, "wag": 0}
    if kind == "wow":
        return {"dy": (0, -1, 0, -1)[i], "eyes": "big", "mouth": "open",
                "props": ("spark",), "i": i, "wag": (0, 1, 0, -1)[i]}
    if kind == "sleep":
        return {"dy": 1, "eyes": "sleep", "mouth": "small", "props": ("zzz",), "i": i, "wag": 0}
    if kind == "boop":
        return {"dy": 0, "eyes": "happy", "mouth": "open", "i": i, "sq": (0.9, 0.84)[i]}
    raise ValueError(kind)


def render_frame(kind, i):
    """Return the finished 32x32 RGBA cell image."""
    P = frame(kind, i)
    dy = P.get("dy", 0)
    g = {}
    inky(g, P)
    inky_face(g, P, dy)
    img = cell_image(narrow_step(g, P))
    if P.get("sq"):
        img = ak.squash_img(img, sy=P["sq"], sx=1.0 + (1 - P["sq"]) * 0.8)
    img = apply_img_ops(img, P)
    return img


def cell_image(g, pal=None):
    pal = pal or PAL
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    p = img.load()
    for (x, y), c in g.items():
        if c in pal:
            p[x, y] = pal[c] + (255,)
    return img


def build_sheet():
    sheet = Image.new("RGBA", (COLS * CELL, ROWS * CELL), (0, 0, 0, 0))
    for idx, (kind, i) in enumerate(FRAME_SPEC):
        sheet.paste(render_frame(kind, i), ((idx % COLS) * CELL, (idx // COLS) * CELL))
    return sheet


if __name__ == "__main__":
    root = os.environ.get("INKWELL_OUT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = os.path.join(root, "public", "assets", "inky-sheet.png")
    build_sheet().save(out)
    print("wrote", out)
