"""Per-pet fitted accessories for Inkwell (each companion gets its own sprite + rect).

Every accessory is drawn against a per-pet profile (head width, where the ears/tufts
are, where the neck band goes), so a hat sits between Mochi's ears, a scarf wraps
Inky's tentacle collar and Bell collar hangs off Bloop's belly - not one shared rect.

Head items stay in rows 0..5 (interior 0..4, ink outline closes row 5): every
companion's eyes start at row 6 in at least one bounce frame.
Neck items start at the pet's own neck row (below every mouth/eye row of that pet).
"""
import json
import os
import sys

from PIL import Image, ImageDraw

CELL = 32
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "public", "assets", "accessories")
PREVIEW = os.path.join(HERE, "accessories_preview.png")

# ink outline shared with the sprite sheets
K = (20, 18, 30, 255)
W = (252, 248, 240, 255)
P = (255, 110, 140, 255)
C = (40, 224, 200, 255)
SR, SRD, SRH = (224, 72, 95, 255), (156, 44, 68, 255), (255, 154, 158, 255)
CREAM, CREAMD = (255, 230, 206, 255), (214, 178, 150, 255)
HB, HS, HH, HC, HCD = (92, 120, 150, 255), (54, 76, 104, 255), (146, 176, 204, 255), (255, 138, 114, 255), (196, 92, 84, 255)
PR, PRD, PAM, PAMD = (255, 122, 128, 255), (196, 76, 92, 255), (255, 214, 132, 255), (214, 166, 92, 255)
PT, PTD, PTH = (88, 214, 196, 255), (44, 158, 148, 255), (180, 248, 238, 255)
GB, GS, GH = (255, 205, 110, 255), (200, 146, 58, 255), (255, 240, 190, 255)
WB, WS, WH = (104, 92, 208, 255), (60, 50, 146, 255), (162, 152, 242, 255)
DB, DS, DH = (78, 92, 122, 255), (44, 54, 80, 255), (136, 152, 186, 255)

# per-pet fit profile
#   crown_half : half width of a hat crown that sits on that skull
#   brim_half  : half width of the brim (narrow on eared pets so ears stay visible)
#   cup_x      : x of the outer edge of a headphone cup (sits beside the head)
#   neck_y     : first row of a neck band for that pet
#   neck_half  : half width of the neck band
DJ_FIT = {                     # lx/rx = outer edges of the two cups, cy = top row of the cups
    "inky":  (3, 28, 5),
    "mochi": (3, 28, 5),
    "bloop": (2, 29, 11),
    "watt":  (2, 29, 6),
    "pip":   (2, 29, 6),
}

PROFILES = {
    # scarf wraps round at mouth height (covering the mouth line), full body width incl. side
    # features, then tapers back to the body - Pip's wrap is the reference for all five.
    "inky":  {"crown_half": 4, "brim_half": 8, "cup": 4, "neck_y": 15, "neck_half": 8,
              "scarf_half": [11, 11, 9, 8]},
    "mochi": {"crown_half": 4, "brim_half": 4, "cup": 3, "neck_y": 14, "neck_half": 6,
              "scarf_half": [11, 10, 9, 8]},
    "bloop": {"crown_half": 5, "brim_half": 9, "cup": 4, "neck_y": 18, "neck_half": 8,
              "scarf_half": [11, 11, 10, 9]},
    "watt":  {"crown_half": 4, "brim_half": 8, "cup": 4, "neck_y": 15, "neck_half": 6,
              "scarf_half": [11, 10, 9, 8]},
    "pip":   {"crown_half": 3, "brim_half": 4, "cup": 3, "neck_y": 16, "neck_half": 8,
              "scarf_half": [12, 12, 10, 9]},
}
# head top row per pet: headgear brim (row 4) + outline (row 5) must reach it
HEAD_TOP = {"inky": 2, "mochi": 4, "bloop": 6, "watt": 4, "pip": 5}


def put(g, x, y, c):
    if 0 <= x < CELL and 0 <= y < CELL:
        g[(x, y)] = c


def span(g, y, x0, x1, c):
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
    return [min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]


def img(g):
    im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    for (x, y), c in g.items():
        im.putpixel((x, y), c if len(c) == 4 else tuple(c) + (255,))
    return im


# ---------------------------------------------------------------- head items (rows 0..4)
def hat(g, pr):
    ch, bh = pr["crown_half"], pr["brim_half"]
    for y in range(0, 4):
        hw = ch if y > 0 else ch - 1
        for x in range(16 - hw, 16 + hw):
            c = HB
            if y == 0 or (x <= 16 - hw + 1 and y <= 2):
                c = HH
            if x >= 15 + hw:
                c = HS
            put(g, x, y, c)
    for x in range(16 - ch, 15 + ch + 2):          # coral band
        put(g, x, 3, HC if x < 18 else HCD)
    for x in range(16 - bh, 16 + bh):              # brim row 4
        c = HB
        if x <= 16 - bh + 1:
            c = HH
        elif x >= 15 + bh:
            c = HS
        put(g, x, 4, c)


def wizard(g, pr):
    ch, bh = pr["crown_half"], pr["brim_half"]
    rows = {0: max(1, ch - 3), 1: max(2, ch - 2), 2: max(2, ch - 1), 3: ch}
    for y, hw in rows.items():
        for x in range(16 - hw, 16 + hw):
            c = WB
            if x <= 16 - hw and y <= 2:
                c = WH
            if x >= 15 + hw:
                c = WS
            if y == 3:
                c = GB if x < 18 else GS
            put(g, x, y, c)
    put(g, 15, 1, GH); put(g, 16, 2, GB)
    for x in range(16 - bh, 16 + bh):
        c = WB
        if x <= 16 - bh + 2:
            c = WH
        elif x >= 14 + bh:
            c = WS
        put(g, x, 4, c)


def beanie(g, pr):
    ch, bh = pr["crown_half"], pr["brim_half"]
    for y in range(1, 4):
        hw = ch if y >= 2 else ch - 1
        for x in range(16 - hw, 16 + hw):
            c = PT
            if y == 1 or (x <= 16 - hw + 1 and y == 2):
                c = PTH
            if x >= 15 + hw:
                c = PTD
            put(g, x, y, c)
    for x in range(16 - bh, 16 + bh):              # ribbed cuff
        put(g, x, 4, CREAM if x % 2 == 0 else CREAMD)
    put(g, 15, 0, W); put(g, 16, 0, W)             # pom
    put(g, 15, 1, W); put(g, 16, 1, P)


def party(g, pr):
    ch, bh = pr["crown_half"], pr["brim_half"]
    for y in range(0, 4):
        hw = max(1, int(round(ch * (y + 1) / 4.0)))
        for x in range(16 - hw, 16 + hw):
            stripe = ((x + y) // 2) % 2 == 0
            c = PR if stripe else PAM
            if x >= 15 + hw:
                c = PRD if stripe else PAMD
            put(g, x, y, c)
    put(g, 15, 0, P); put(g, 16, 0, W)
    for x in range(16 - bh, 16 + bh):
        put(g, x, 4, PT if x < 14 + bh else PTD)


def crown(g, pr):
    ch, bh = pr["crown_half"], pr["brim_half"]
    w = min(ch + 1, bh)
    for x in range(16 - w, 16 + w):
        put(g, x, 3, GB if x < 18 else GS)
        put(g, x, 4, GS if x >= 14 else GB)
    for x in (16 - w, 16 + w - 1):                 # side spikes
        put(g, x, 2, GB if x < 16 else GS)
    put(g, 16 - w, 1, GH)
    put(g, 15, 1, GB); put(g, 16, 1, GS)           # centre spike
    put(g, 15, 2, GB); put(g, 16, 2, GS)
    put(g, 16, 3, GH)                              # gem
    put(g, 16 - w + 2, 3, P); put(g, 17, 3, C)


def headphones(g, pr):
    cup = pr["cup"]                                # outer edge distance from centre
    for x in range(16 - cup - 1, 16 + cup + 1):    # top band rows 0..1
        put(g, x, 0, DH if x < 16 else DB)
        put(g, x, 1, DB if x < 16 else DS)
    xl0, xl1 = 16 - cup - 2, 16 - cup + 1          # left cup 4 wide
    xr0, xr1 = 15 + cup - 1, 15 + cup + 2          # right cup 4 wide
    for (xa, xb, left) in ((xl0, xl1, True), (xr0, xr1, False)):
        for y in (2, 3, 4):
            for x in range(xa, xb + 1):
                c = DB
                if y == 2:
                    c = DH if left else DS
                if y == 4:
                    c = DS
                put(g, x, y, c)
        pad = xb if left else xa                   # pad faces the head
        put(g, pad, 3, HC); put(g, pad, 4, HCD)


# ---------------------------------------------------------------- neck items
def scarf(g, pr):
    ny, nh = pr["neck_y"], pr["neck_half"]
    hs = pr.get("scarf_half", [nh, nh, nh, nh])
    for r, hw in enumerate(hs):
        for x in range(16 - hw, 16 + hw):
            c = SRH if r == 0 and 16 - hw + 1 <= x <= 14 + hw else (SR if r < 3 else SRD)
            put(g, x, ny + r, c)
    for x in range(16 - nh, 16 + nh):
        put(g, x, ny, SRH if 16 - nh + 1 <= x <= 14 + nh else SR)
        put(g, x, ny + 1, SR)
        put(g, x, ny + 2, SR)
        put(g, x, ny + 3, SRD)
    for x in (11, 12, 13, 18, 19, 20):
        if 16 - nh <= x < 16 + nh:
            put(g, x, ny + 1, CREAM)
            put(g, x, ny + 2, CREAMD)
    # knot + tail on the right
    for y in (ny, ny + 1, ny + 2):
        for x in range(14 + nh - 2, 14 + nh + 1):
            put(g, x, y, SR)
    put(g, 14 + nh - 2, ny, SRH)
    for y in (ny + 4, ny + 5):
        put(g, 14 + nh - 1, y, SR)
        put(g, 14 + nh, y, SRD)
    put(g, 14 + nh, ny + 4, CREAMD)
    for x in (15, 16):                             # chin notch: beak shows in the boop frame
        g.pop((x, ny - 1), None)


def bowtie(g, pr):
    ny, nh = pr["neck_y"] + 1, pr["neck_half"]
    w = min(4, nh - 2)
    for (side, (xa, xb)) in ((0, (16 - w - 2, 14)), (1, (17, 17 + w))):
        for y, ins in ((0, 1), (1, 0), (2, 0), (3, 1)):
            for x in range(xa + ins, xb - ins + 1):
                c = SR
                if y == 0:
                    c = SRH
                if y == 3 or (side == 1 and x >= xb - 1):
                    c = SRD
                if side == 0 and x == xa + ins and y == 1:
                    c = SRH
                put(g, x, y + ny, c)
    for y in (1, 2):
        put(g, 15, ny + y, CREAM); put(g, 16, ny + y, CREAMD)
    put(g, 15, ny + 1, W)


def bellcollar(g, pr):
    ny, nh = pr["neck_y"], pr["neck_half"]
    for x in range(16 - nh, 16 + nh):
        put(g, x, ny, SRH if 16 - nh + 1 <= x <= 14 + nh else SR)
        put(g, x, ny + 1, CREAM if x in (11, 12, 13, 18, 19, 20) else SR)
    for y, (xa, xb) in {ny + 2: (15, 16), ny + 3: (14, 17), ny + 4: (14, 17),
                        ny + 5: (13, 18), ny + 6: (15, 16)}.items():
        for x in range(xa, xb + 1):
            c = GB
            if y in (ny + 3, ny + 4) and x >= 16:
                c = GS
            if y == ny + 2 or (y == ny + 3 and x == 14):
                c = GH
            if y == ny + 6:
                c = GS
            put(g, x, y, c)
    put(g, 15, ny + 4, SRD); put(g, 16, ny + 4, SRD)


def bandana(g, pr):
    ny, nh = pr["neck_y"], pr["neck_half"]
    for x in range(16 - nh, 16 + nh):
        put(g, x, ny, PTH if 16 - nh + 1 <= x <= 14 + nh else PT)
        put(g, x, ny + 1, PT)
    rows = [(ny + 2, 6), (ny + 3, 4), (ny + 4, 2), (ny + 5, 1), (ny + 6, 1)]
    for (y, hw) in rows:
        hw = min(hw, nh - 2)
        for x in range(16 - hw, 16 + hw):
            put(g, x, y, PT if x < 15 + hw else PTD)
    for (x, y) in ((16 - nh + 3, ny), (16, ny), (14 + nh - 3, ny), (14, ny + 2), (17, ny + 3)):
        put(g, x, y, CREAM)



# ---------------------------------------------------------------- new concepts
LW, LSD = (232, 222, 255, 255), (170, 148, 232, 255)   # wings lavender
CB, CS = (196, 72, 96, 255), (140, 44, 66, 255)         # cape crimson
FC_P, FC_Y, FC_W = (255, 138, 170, 255), (255, 214, 120, 255), (255, 250, 240, 255)


def halo(g, pr):
    r = pr["crown_half"] + 2
    for x in range(16 - r, 16 + r):
        put(g, x, 0, GH if x <= 11 else GB)
    put(g, 16 - r, 1, GB); put(g, 16 - r + 1, 1, GH)
    put(g, 15 + r, 1, GS); put(g, 14 + r, 1, GB)


def flowercrown(g, pr):
    hw = min(pr["brim_half"], pr["crown_half"] + 2)
    for x in range(16 - hw, 16 + hw):
        put(g, x, 2, FC_Y if x % 2 == 0 else FC_P)
        put(g, x, 3, FC_P if x % 3 else FC_Y)
    # little blossoms along the band
    for x in range(16 - hw, 16 + hw, 3):
        put(g, x, 1, FC_W)
        put(g, x + 1, 2, FC_W)


def wings(g, pr):
    shape = {12: (4, 5), 13: (3, 5), 14: (2, 5), 15: (2, 6), 16: (1, 6), 17: (1, 6),
             18: (1, 5), 19: (2, 5), 20: (2, 4), 21: (3, 4), 22: (4, 4)}
    for y, (xa, xb) in shape.items():
        for x in range(xa, xb + 1):
            c = LW
            if x == xa:
                c = LSD
            if y >= 20:
                c = LSD
            put(g, x, y, c)
            put(g, 31 - x, y, c)


def cape(g, pr):
    ny, nh = pr["neck_y"], pr.get("scarf_half", [pr["neck_half"]])[0]
    for x in range(16 - nh, 16 + nh):              # clasp / collar
        put(g, x, ny, CB if x < 18 else CS)
    put(g, 16, ny, GB)
    g.pop((15, ny - 1), None); g.pop((16, ny - 1), None)
    top = 16 - nh + 1                              # shoulder edge
    for d in range(1, 9):                          # draped panel, flares downward
        xa = top - 1 - (d // 4)
        xb = top + (d // 3)
        for x in range(xa, xb + 1):
            c = CB
            if x <= xa + 0:
                c = CS
            if d >= 7 and x % 2 == 0:
                c = CS                           # hem notch
            put(g, x, ny + d, c)
            put(g, 31 - x, ny + d, c)


def balloon(g, pr):
    anchor_x = 15 + min(pr["neck_half"] + 2, 9)
    anchor_y = pr["neck_y"] - 1
    # heart-shaped balloon
    heart = ["..##.##..", ".#######.", ".#######.", "..#####..", "...###...", "....#...."]
    bx, by = 21, 1
    for j, row in enumerate(heart):
        for i, ch in enumerate(row):
            if ch == "#":
                c = SRH if (j <= 1 and i <= 4) else (SRD if (j >= 3 or i >= 6) else SR)
                put(g, bx + i, by + j, c)
    put(g, bx + 4, by + 6, SRD)                    # knot
    # string down to the pet
    sx = bx + 4
    for yy in range(by + 7, anchor_y + 2):
        if yy < anchor_y:
            put(g, sx, yy, W)
    put(g, anchor_x, anchor_y - 1, W)
    put(g, anchor_x, anchor_y - 2, W)


def sparkles(g, pr):
    spots = [(2, 2), (29, 3), (1, 21), (30, 20)]
    for (x, y) in spots:
        put(g, x, y, W)
        put(g, x - 1, y, GB); put(g, x + 1, y, GB)
        put(g, x, y - 1, GB); put(g, x, y + 1, GB)



# ---------------------------------------------------------------- DJ headphones + laptop
DJB, DJD, DJH = (34, 32, 44, 255), (16, 14, 24, 255), (104, 100, 132, 255)
NEON_T, NEON_M = (40, 224, 200, 255), (255, 80, 160, 255)
LC, LCH, LCS, LCD = (150, 156, 174, 255), (214, 220, 234, 255), (92, 98, 120, 255), (40, 42, 60, 255)
SCR, SCG = (28, 92, 112, 255), (96, 226, 232, 255)


def dj(g, pr):
    lx, rx, cy = DJ_FIT[pr["_pet"]]
    import math
    # arching band from cup to cup over the top of the head (2px thick, light on top)
    lc, rc = lx + 2, rx - 2
    for x in range(lc, rc + 1):
        t = (x - lc) / float(rc - lc)
        yb = int(round((cy - 1) - (cy - 2) * math.sin(math.pi * t)))
        put(g, x, yb, LCH if x < 16 else DJH)
        put(g, x, yb + 1, DJB)
    put(g, 15, 1, NEON_T); put(g, 16, 1, NEON_M)
    # 5x4 cups hugging the sides of the head
    for left in (True, False):
        xa = lx if left else rx - 4
        for y in range(cy, cy + 4):
            for x in range(xa, xa + 5):
                c = DJB
                if y == cy:
                    c = DJH if left else DJB
                if y == cy + 3:
                    c = DJD
                if x == xa or x == xa + 4:
                    c = DJD if y > cy else c
                put(g, x, y, c)
        pad = xa + 4 if left else xa                       # neon pad facing the head
        put(g, pad - 1 if left else pad + 1, cy + 1, NEON_T)
        put(g, pad, cy + 1, NEON_T)
        put(g, pad, cy + 2, NEON_M)
        put(g, pad - 1 if left else pad + 1, cy + 2, NEON_M)


def laptop(g, pr):
    # open little laptop in front of the pet: upright lid + keyboard base
    for y in range(21, 26):
        for x in range(11, 21):
            c = LCD
            if y == 21:
                c = LCS
            put(g, x, y, c)
    for y in range(22, 25):                               # glowing screen
        for x in range(12, 20):
            put(g, x, y, SCR)
    for x in range(13, 19):
        put(g, x, 22, SCG)
    put(g, 13, 23, SCG); put(g, 14, 23, SCG); put(g, 17, 24, SCG); put(g, 18, 24, SCG)
    for x in range(9, 23):                                # keyboard base
        put(g, x, 26, LCH if 10 <= x <= 21 else LC)
        put(g, x, 27, LC if x < 22 else LCS)
    put(g, 15, 26, LCD); put(g, 16, 26, LCD)              # touchpad / hinge shadow


ITEMS = [
    ("scarf", "Scarf", 0, scarf),
    ("hat", "Hat", 0, hat),
    ("party", "Party hat", 0, party),
    ("crown", "Crown", 0, crown),
    ("halo", "Halo", 0, halo),
    ("flowercrown", "Flower crown", 0, flowercrown),
    ("wings", "Wings", 0, wings),
    ("cape", "Cape", 0, cape),
    ("balloon", "Balloon", 0, balloon),
    ("sparkles", "Sparkles", 0, sparkles),
    ("dj", "DJ headphones", 0, dj),
    ("laptop", "Laptop", 0, laptop),
]
PETS = ["inky", "mochi", "bloop", "watt", "pip"]


def char_cell(cid):
    if cid == "inky":
        path = os.path.join(ROOT, "public", "assets", "inky-sheet.png")
    else:
        path = os.path.join(ROOT, "public", "assets", "characters", f"{cid}.png")
    return Image.open(path).convert("RGBA").crop((0, 0, 32, 32))


def build():
    os.makedirs(OUT, exist_ok=True)
    catalog = []
    sprites = {}
    for (aid, name, at, fn) in ITEMS:
        variants = {}
        for pid in PETS:
            g = {}
            PROFILES[pid]["_pet"] = pid
            fn(g, PROFILES[pid])
            outline(g)
            for k in PROFILES[pid].get("notch", ()):
                g.pop(k, None)
            im = img(g)
            fnm = f"{aid}-{pid}.png"
            im.save(os.path.join(OUT, fnm))
            sprites[(aid, pid)] = im
            variants[pid] = {"image": f"assets/accessories/{fnm}", "rect": bbox(g)}
        catalog.append({"id": aid, "name": name, "at": at, "variants": variants})
    with open(os.path.join(OUT, "accessories.json"), "w", encoding="utf-8") as f:
        json.dump({"unlocks": catalog}, f, indent=2)
    # contact sheet: rows = items, cols = pet composed
    cells = {p: char_cell(p) for p in PETS}
    scale, pad, label_w = 3, 6, 78
    cw = CELL * scale
    Wd = label_w + len(PETS) * (cw + pad) + pad
    Ht = 18 + len(ITEMS) * (cw + pad) + pad
    bg = Image.new("RGB", (Wd, Ht), (21, 17, 15))
    d = ImageDraw.Draw(bg)
    for i, p in enumerate(PETS):
        d.text((label_w + i * (cw + pad) + 4, 4), p.upper(), fill=(214, 200, 184))
    for r, (aid, name, at, fn) in enumerate(ITEMS):
        y0 = 18 + r * (cw + pad)
        d.text((4, y0 + cw // 2 - 4), aid.upper(), fill=(255, 205, 110))
        for c, pid in enumerate(PETS):
            comp = cells[pid].copy()
            acc = sprites[(aid, pid)]
            comp.alpha_composite(acc)
            big = comp.resize((cw, cw), Image.NEAREST)
            bg.paste(big, (label_w + c * (cw + pad), y0), big)
    bg.save(PREVIEW)
    print("built", len(ITEMS) * len(PETS), "sprites;", PREVIEW)
    return catalog


if __name__ == "__main__":
    build()
