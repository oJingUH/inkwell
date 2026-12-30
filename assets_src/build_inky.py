"""Inky the squid - Inkwell's mascot (new 'Neon Sticker' art, 32x32 cells, 8x3 sheet)."""
import json
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artkit as ak  # noqa: E402

CELL = ak.CELL
COLS = 8
ROWS = 3

PAL = {
    "K": (20, 18, 30), "B": (86, 224, 110), "S": (44, 164, 84), "D": (28, 112, 62),
    "H": (186, 255, 150), "E": (22, 18, 34), "W": (250, 255, 240), "P": (255, 110, 140),
    "Y": (255, 204, 92), "C": (40, 224, 200),
}

SPANS = [(2, 14, 17), (3, 12, 19), (4, 10, 21), (5, 9, 22), (6, 8, 23), (7, 7, 24),
         (8, 6, 25), (9, 6, 25), (10, 6, 25), (11, 5, 26), (12, 5, 26), (13, 5, 26),
         (14, 6, 25), (15, 6, 25), (16, 7, 24), (17, 8, 23), (18, 9, 22), (19, 10, 21)]
TENTACLES = ((9, 26), (12, 28), (15, 29), (18, 28), (21, 26))

FRAME_SPEC = [
    ("idle", 0), ("idle", 1), ("idle", 2), ("idle", 3),
    ("blink", 0), ("blink", 1), ("groove", 0), ("groove", 1),
    ("groove", 2), ("groove", 3), ("hot", 0), ("hot", 1),
    ("wow", 0), ("wow", 1), ("wow", 2), ("wow", 3),
    ("sleep", 0), ("sleep", 1), ("sleep", 2), ("sleep", 3),
    ("boop", 0), ("boop", 1), ("idle", 0), ("idle", 0),
]
ANIMATIONS = {
    "idle":   {"frames": [0, 1, 2, 3], "fps": 4, "loop": True},
    "blink":  {"frames": [4, 5, 4], "fps": 14, "loop": False},
    "groove": {"frames": [6, 7, 8, 9], "fps": 7, "loop": True},
    "hot":    {"frames": [10, 11], "fps": 3, "loop": True},
    "wow":    {"frames": [12, 13, 14, 15], "fps": 7, "loop": True},
    "sleep":  {"frames": [16, 17, 18, 19], "fps": 2, "loop": True},
    "boop":   {"frames": [20, 21, 20], "fps": 12, "loop": False},
}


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


def frame(kind, i):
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
    img = cell_image(g)
    if P.get("sq"):
        img = ak.squash_img(img, sy=P["sq"], sx=1.0 + (1 - P["sq"]) * 0.8)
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
