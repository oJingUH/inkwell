"""Accessory overlap check for Inkwell companion sheets.

For every pet, every frame in its sheet, and all 12 accessories: composite the pet's
per-pet fitted accessory sprite the way public/mascot.js does (rect placed, then
transformed by the frame's opaque-bbox scale/offset relative to the idle frame 0
rest box) and count accessory pixels landing on the pet's eye / mouth pixels.

Rule (the hairline): head items must cover ZERO eye/mouth pixels on every frame.
scarf / cape are designed to wrap the face/mouth line and are reported but allowed.

The default (bbox-follow) mode is what public/mascot.js actually does: the accessory
is re-placed per frame from the frame's opaque bbox relative to idle cell 0.
--static ignores that and leaves every accessory at rest; it is a stricter diagnostic
and it flags the four pre-existing pip "big eye" wow cells (12..15) where the widened
eyes touch the dj headband's inner edge under rest placement only - those cells are
byte-identical to the v1.17.x sheet and clear in the runtime (bbox-follow) mode.

Run:  python assets_src/check_accessories.py            (reads the shipped PNG + json)
      python assets_src/check_accessories.py --static   (rest placement only, no bbox fit)
Exit code 0 = PASS (zero head-item overlaps), 1 = FAIL.
"""
from __future__ import annotations

import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAR_DIR = os.path.join(ROOT, "public", "assets", "characters")
ACC_DIR = os.path.join(ROOT, "public", "assets", "accessories")
PETS = ["inky", "mochi", "bloop", "watt", "pip"]

# Face boxes (x0, y0, x1, y1 inclusive) inside the 32x32 cell: eyes + mouth live here.
FACE_BOX = {
    "inky": (5, 6, 26, 21),
    "mochi": (5, 6, 26, 17),
    "bloop": (6, 10, 25, 22),
    "watt": (9, 7, 22, 15),
    "pip": (7, 8, 24, 19),
}

# Eye/mouth colours per pet palette (RGB) - E ink for all, watt's LED face is Y.
FACE_RGB = {
    "inky": {(22, 18, 34)},
    "mochi": {(32, 18, 26)},
    "bloop": {(18, 16, 40)},
    "watt": {(255, 204, 92)},
    "pip": {(24, 16, 44)},
}

ALLOWED = {"scarf", "cape"}     # intentionally cover the mouth line


def load_manifest(cid):
    if cid == "inky":
        png = os.path.join(ROOT, "public", "assets", "inky-sheet.png")
        js = os.path.join(CHAR_DIR, "inky.json")
    else:
        png = os.path.join(CHAR_DIR, f"{cid}.png")
        js = os.path.join(CHAR_DIR, f"{cid}.json")
    with open(js, encoding="utf-8") as f:
        m = json.load(f)
    return Image.open(png).convert("RGBA"), m


def cell_of(sheet, cols, frame):
    sz = 32
    x0, y0 = (frame % cols) * sz, (frame // cols) * sz
    if x0 + sz > sheet.width or y0 + sz > sheet.height:
        return None
    return sheet.crop((x0, y0, x0 + sz, y0 + sz))


def bbox(img):
    a = img.split()[3]
    xs0, ys0, xs1, ys1 = 32, 32, -1, -1
    px = a.load()
    for y in range(32):
        for x in range(32):
            if px[x, y] >= 16:
                if x < xs0:
                    xs0 = x
                if x > xs1:
                    xs1 = x
                if y < ys0:
                    ys0 = y
                if y > ys1:
                    ys1 = y
    if xs1 < xs0:
        return None
    return {"cx": (xs0 + xs1 + 1) / 2.0, "top": ys0, "bot": ys1 + 1,
            "w": xs1 - xs0 + 1, "h": ys1 - ys0 + 1}


def transform(rest, cur):
    if not rest or not cur:
        return None
    sx = max(0.5, min(2.0, cur["w"] / float(rest["w"])))
    sy = max(0.5, min(2.0, cur["h"] / float(rest["h"])))
    return {"sx": sx, "sy": sy,
            "dx": cur["cx"] - rest["cx"] * sx,
            "dy": cur["bot"] - rest["bot"] * sy}


def placed_pixels(acc_sheet, rect, tr):
    """Opaque pixel coords (cell space) of the accessory after the mascot.js rect+bbox fit."""
    r = rect
    crop = acc_sheet.crop((0, 0, r[2], r[3]))
    ap = crop.load()
    out = []
    if tr is None:
        X0, Y0, X1, Y1 = r[0], r[1], r[0] + r[2], r[1] + r[3]
        sx = sy = 1.0
        offx, offy = 0.0, 0.0
    else:
        sx, sy = tr["sx"], tr["sy"]
        offx, offy = tr["dx"], tr["dy"]
        X0 = int(r[0] * sx + offx) - 1
        Y0 = int(r[1] * sy + offy) - 1
        X1 = int((r[0] + r[2]) * sx + offx) + 2
        Y1 = int((r[1] + r[3]) * sy + offy) + 2
    # nearest-neighbour forward map of opaque source pixels
    for ly in range(r[3]):
        for lx in range(r[2]):
            if ap[lx, ly][3] < 16:
                continue
            if tr is None:
                out.append((r[0] + lx, r[1] + ly))
            else:
                gx0 = r[0] * sx + offx + lx * sx
                gy0 = r[1] * sy + offy + ly * sy
                gx1 = gx0 + sx
                gy1 = gy0 + sy
                for py in range(int(gy0 - 0.5), int(gy1 - 0.5) + 1):
                    for pxx in range(int(gx0 - 0.5), int(gx1 - 0.5) + 1):
                        if 0 <= pxx < 32 and 0 <= py < 32:
                            out.append((pxx, py))
    return set(out)


def face_pixels(img, cid):
    x0, y0, x1, y1 = FACE_BOX[cid]
    rgb = FACE_RGB[cid]
    p = img.load()
    out = set()
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            r, g, b, a = p[x, y]
            if a >= 128 and (r, g, b) in rgb:
                out.add((x, y))
    return out


def run(static=False):
    with open(os.path.join(ACC_DIR, "accessories.json"), encoding="utf-8") as f:
        cat = json.load(f)["unlocks"]
    accs = []
    for u in cat:
        per_pet = {}
        for pid, v in u["variants"].items():
            fnm = os.path.basename(v["image"])
            per_pet[pid] = (Image.open(os.path.join(ACC_DIR, fnm)).convert("RGBA"), v["rect"])
        accs.append((u["id"], u["name"], per_pet))

    fails = []
    total_cells = 0
    allowed_hits = {}
    for cid in PETS:
        sheet, man = load_manifest(cid)
        cols = man.get("cols", 8)
        n = (sheet.width // 32) * (sheet.height // 32)
        rest = bbox(cell_of(sheet, cols, 0))
        for fr in range(n):
            c = cell_of(sheet, cols, fr)
            if c is None:
                continue
            cur = bbox(c)
            if cur is None:
                continue
            face = face_pixels(c, cid)
            tr = None if static else transform(rest, cur)
            total_cells += 1
            for aid, _name, per_pet in accs:
                acc_img, rect = per_pet[cid]
                hit = placed_pixels(acc_img, rect, tr) & face
                if hit:
                    if aid in ALLOWED:
                        allowed_hits[aid] = allowed_hits.get(aid, 0) + len(hit)
                    else:
                        fails.append((cid, fr, aid, len(hit)))

    print(f"checked {total_cells} cells x {len(accs)} accessories "
          f"({total_cells * len(accs)} composites, mode={'static' if static else 'bbox-follow'})")
    for aid in sorted(allowed_hits):
        print(f"  allowed  {aid:<12} mouth/face-line pixels covered across frames: {allowed_hits[aid]}")
    if fails:
        by_item = {}
        for cid, fr, aid, k in fails:
            by_item.setdefault(aid, []).append((cid, fr, k))
        for aid, rows in sorted(by_item.items()):
            print(f"  FAIL     {aid:<12} {len(rows)} frames: " +
                  ", ".join(f"{c}@{f}({k}px)" for c, f, k in rows[:12]) +
                  (" ..." if len(rows) > 12 else ""))
        print("RESULT: FAIL -", len(fails), "head-item overlaps")
        return 1
    print("RESULT: PASS - zero head-item eye/mouth overlap across all frames")
    return 0


if __name__ == "__main__":
    sys.exit(run(static="--static" in sys.argv))
