"""Shared pixel-art kit for Inkwell's companion sprites (32x32 cells).

Style rules (the 'Neon Sticker' look):
  * Silhouettes come from hand-tuned span tables or a single clean ellipse - never
    unions of overlapping blobs (that is what made the old art muddy).
  * Three tone shading: H highlight top-left, B base, S shade right/bottom, D deep
    on the bottom row. Light always comes from the top-left.
  * One 1px ink outline (K) around the whole silhouette, generated after shading.
  * Faces are painted after shading so eyes never get swallowed by a shade pass.
"""
CELL = 32
W = H = CELL

def put(g, x, y, c):
    if 0 <= x < W and 0 <= y < H and c:
        g[(x, y)] = c

def span(g, y, x0, x1, c="B"):
    for x in range(x0, x1 + 1):
        put(g, x, y, c)

def mir(x):
    return 31 - x

def sym_span(g, y, x0, x1, c="B"):
    span(g, y, x0, x1, c)
    span(g, y, mir(x1), mir(x0), c)

def px(g, x, y, c):
    put(g, x, y, c)

def sym_px(g, x, y, c):
    put(g, x, y, c); put(g, mir(x), y, c)

def clear(g, x, y):
    g.pop((x, y), None)

def sym_clear(g, x, y):
    g.pop((x, y), None); g.pop((mir(x), y), None)


# ---------------------------------------------------------------- eyes
EYE5 = [".###.", "#####", "#####", "#####", "#####", ".###."]
EYE5_HALF = ["#####", "#####", "#####", ".###."]
EYE5_SHUT = ["#####"]
EYE5_HAPPY = [".###.", "#...#"]          # closed, arcs bulging up
EYE5_SLEEP = ["#####", "..#.."]          # closed line with a lash dip
EYE5_WIDE = [".###.", "#####", "#####", "#####", "#####", "#####", ".###."]
EYE3 = [".#.", "###", "###", ".#."]       # owl / robot style 3 wide
# dizzy: a 5x5 spiral; B is the same spiral turned 180 deg so alternating frames spin
DIZZY5 = [".###.", "#...#", "#.#.#", "#..##", ".##.."]
DIZZY5_B = [s[::-1] for s in DIZZY5[::-1]]
# heart: 5x5 heart for heart-eyes
HEART5 = [".#.#.", "#####", "#####", ".###.", "..#.."]


def eye_pair(g, x0, y0, rows, fill="E", glints=((1, 1), (4, 3)), gcol="W", mirror=True):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x0 + i, y0 + j, fill)
                if mirror:
                    put(g, mir(x0 + i), y0 + j, fill)
    for (gx, gy) in glints:
        if 0 <= gy < len(rows) and 0 <= gx < len(rows[0]) and rows[gy][gx] == "#":
            put(g, x0 + gx, y0 + gy, gcol)
            if mirror:
                put(g, mir(x0 + gx), y0 + gy, gcol)

def eye_state(g, x0, y0, state, wide_shift=0):
    """Shared eye states for the 5x5-6 eye family."""
    if state == "open":
        eye_pair(g, x0, y0, EYE5)
    elif state == "half":
        eye_pair(g, x0, y0 + 2, EYE5_HALF, glints=((1, 0),))
    elif state == "shut":
        eye_pair(g, x0, y0 + 3, EYE5_SHUT, glints=())
    elif state == "happy":
        eye_pair(g, x0, y0 + 2, EYE5_HAPPY, glints=())
    elif state == "sleep":
        eye_pair(g, x0, y0 + 3, EYE5_SLEEP, glints=())
    elif state == "big":
        eye_pair(g, x0 - 1, y0 - 1 + wide_shift, EYE5_WIDE, glints=((1, 1), (5, 4)))
    elif state == "droopy":
        eye_pair(g, x0, y0 + 2, EYE5_HALF, glints=((1, 0),))
    elif state == "dizzy":
        eye_pair(g, x0, y0, DIZZY5, glints=())
    elif state == "dizzy_b":
        eye_pair(g, x0, y0, DIZZY5_B, glints=())
    elif state == "heart":
        eye_pair(g, x0, y0 + 1, HEART5, fill="P", glints=((1, 1),), gcol="W")
    else:
        raise ValueError(state)


# ---------------------------------------------------------------- shading / outline
def shade(g, hi_rows=3, hi_cols=2, sh_cols=2):
    rows = {}
    for (x, y), c in g.items():
        if c == "B":
            rows.setdefault(y, []).append(x)
    if not rows:
        return
    ys = sorted(rows)
    top, bot = ys[0], ys[-1]
    for y in ys:
        xs = rows[y]
        x0, x1 = min(xs), max(xs)
        for x in xs:
            c = None
            if y >= bot:
                c = "D"
            elif y >= bot - 1:
                c = "D" if x >= x1 - 2 else "S"
            elif y <= top + hi_rows and x <= x0 + hi_cols:
                c = "H"
            elif x >= x1 - (sh_cols - 1):
                c = "S"
            if c:
                g[(x, y)] = c


def outline(g, col="K"):
    edge = set()
    for (x, y) in list(g.keys()):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in g:
                edge.add(n)
    for (x, y) in edge:
        put(g, x, y, col)


# ---------------------------------------------------------------- transforms
def shifted(g, dx=0, dy=0):
    return {(x + dx, y + dy): c for (x, y), c in g.items() if 0 <= x + dx < W and 0 <= y + dy < H}

def narrow_g(g, k):
    """Squeeze the drawn cell horizontally about x=16 at the geometry level (k<1 only).
    Later writes win, and the ink outline is written last, so the edge stays a clean
    1px line - an image-space downscale drops or doubles it."""
    if k >= 0.999:
        return g
    out = {}
    for (x, y), c in g.items():
        nx = int(round(16 + (x - 16) * k))
        if 0 <= nx < W:
            out[(nx, y)] = c
    return out


def squash_img(img, sy=1.0, sx=1.0, base_y=None, cx=16, lift=0, fit=False):
    """Squash/stretch a rendered 32x32 cell in image space (nearest), anchored on the
    sprite's OWN bottom edge so a pet with blank rows under its feet does not drop
    down the cell (bloop's dome ends at row 27 - pinning to row 31 made it jump).
    lift raises the bottom edge (airborne frames). fit=True caps the height at the
    room above the base (stretch frames must not clip the head)."""
    from PIL import Image
    bbox = img.getbbox()
    if not bbox:
        return img
    piece = img.crop(bbox)
    w, h = piece.size
    nw, nh = max(1, int(round(w * sx))), max(1, int(round(h * sy)))
    bottom = ((bbox[3] - 1) if base_y is None else base_y) - lift
    if fit:
        nh = min(nh, max(1, bottom + 1))
        nw = min(nw, CELL - 2)
    piece = piece.resize((nw, nh), Image.NEAREST)
    out = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    out.paste(piece, (int(round(cx - nw / 2)), bottom + 1 - nh), piece)
    return out


def flip_h(img):
    from PIL import Image
    return img.transpose(Image.FLIP_LEFT_RIGHT)


def lean_img(img, dx_top, base_y=None):
    """Pixel-art tilt: shear rows horizontally, base anchored (no resampling, no gaps).
    dx_top = how many px the top row moves right (+ = lean right)."""
    from PIL import Image
    bbox = img.getbbox()
    if not bbox or not dx_top:
        return img
    top = bbox[1]
    bot = (bbox[3] - 1) if base_y is None else base_y
    span = max(1, bot - top)
    px = img.load()
    out = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    op = out.load()
    for y in range(bbox[1], bbox[3]):
        t = max(0.0, (bot - y) / float(span))
        dx = int(round(dx_top * t))
        for x in range(CELL):
            nx = x + dx
            if 0 <= nx < CELL:
                c = px[x, y]
                if c[3]:
                    op[nx, y] = c
    return out


def shift_img(img, dx=0, dy=0):
    """Translate a rendered cell (nearest paste, clipped at the cell edge)."""
    from PIL import Image
    out = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    out.paste(img, (int(dx), int(dy)), img)
    return out


def squashed(g, sy=1.0, sx=1.0, base_y=29, cx=15.5):
    """Nearest-neighbour squash around a bottom-centre anchor (for boop/hot)."""
    out = {}
    for (x, y), c in g.items():
        ny = int(round(base_y - (base_y - y) * sy))
        nx = int(round(cx + (x - cx) * sx))
        put(out, nx, ny, c)
    return out


# ---------------------------------------------------------------- props
def note(g, x, y, col="Y", small=False):
    pat = [".#.", ".#.", ".#.", "##."] if small else ["..#.", "..#.", ".##.", "###."]
    for j, row in enumerate(pat):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x + i, y + j, col)

def sparkle(g, x, y, col="Y"):
    put(g, x, y - 1, col); put(g, x - 1, y, col); put(g, x, y, "W")
    put(g, x + 1, y, col); put(g, x, y + 1, col)

def sweat(g, x, y, big=True):
    rows = ["..#..", ".###.", "#####", "#####", ".###."] if big else [".#.", "###", "###", ".#."]
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x + i, y + j, "C")
    put(g, x + (2 if big else 1), y + (1 if big else 0), "W")

def sweat_drop(g, x, y):
    for j, row in enumerate([".#.", "###", "###", ".#."]):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x + i, y + j, "C")
    put(g, x + 1, y + 1, "W")

def zzz(g, x, y, k=0, col="W"):
    # little 3x3 z, stacked
    z = ["###", ".#.", "###"]
    for j, row in enumerate(z):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x + i, y + j, col)
    if k % 2 == 1:
        for j, row in enumerate(z):
            for i, ch in enumerate(row):
                if ch == "#":
                    put(g, x + i + 5, y + j - 4, col)


def cookie(g, x, y, stage=0):
    """Little golden treat for the 'munch' animation. stage 0 = whole, 1 = bitten,
    2 = half, 3 = gone (crumbs). Body Y, edge D, chips E."""
    whole = [".YYY.",
             "YDYDY",
             "YYYYY",
             ".YYY."]
    bitten = [".YYY.",
              "YDY..",
              "YYYY.",
              ".YYY."]
    half = [".YY..",
            "YDY..",
            "YYY..",
            ".YY.."]
    if stage == 0:
        pat = whole
    elif stage == 1:
        pat = bitten
    elif stage == 2:
        pat = half
    else:
        pat = []
    for j, row in enumerate(pat):
        for i, ch in enumerate(row):
            if ch != ".":
                put(g, x + i, y + j, "D" if ch == "D" else ("E" if ch == "C" else "Y"))
    if stage >= 3:
        for (cx, cy) in ((0, 2), (2, 1), (3, 3)):
            put(g, x + cx, y + cy, "Y")


def sneeze_spray(g, x, y, k=0):
    """Tight puff of droplets at the mouth corner on the sneeze burst frame."""
    for (dx, dy) in ((0, 0), (2, -2), (3, 1), (5, -1), (4, 3)):
        put(g, x + dx, y + dy, "W")
        put(g, x + dx, y + dy + 1, "C")
