#!/usr/bin/env python3
"""Inkwell characters — pixel sprite atlas builder (owned by Episteme, art lane).

Builds four new companions next to Inky the squid:
  mochi  — ginger-cream cat      (ears, whiskers, curling tail)
  bloop  — wobbling blue slime    (dome, puddle, jiggles)
  watt   — mint CRT robot         (antenna, screen face, bolts)
  pip    — lilac owl              (disc eyes, ear tufts, wings, beak)

Layout matches the original inky atlas so the renderer stays one code path:
  8x3 grid of 32x32 frames, single 24-frame animation table, same frame indices:
    idle 0-3 · blink 4-5 · groove 6-9 · hot 10-11 · wow 12-15 · sleep 16-19 · boop 20-21

Outputs:
  public/assets/characters/<id>.png   sprite sheet
  public/assets/characters/<id>.json  manifest (image, cell, cols, animations, name, tagline, lines)
  assets_src/chars_preview.png        contact sheet for visual review (all 5 characters)
  assets_src/chars/<id>/preview.png   per-character animation strip

Run:  python assets_src/build_chars.py
"""

from __future__ import annotations

import json
import math
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build_inky as bi  # noqa: E402  (original Inky art stays the source of truth)

CELL = 32
COLS = 8
ROWS = 3

# Shared fixed keys; body triple (b / s / h) comes from each character.
BASE_PAL = {
    "k": (42, 27, 38),     # outline ink
    "e": (55, 32, 46),     # eye dark
    "w": (255, 244, 230),  # glint / white
    "p": (255, 107, 143),  # cheek pink / hearts
    "c": (88, 214, 196),   # accent
    "d": (143, 227, 255),  # sweat cyan / bubble
    "y": (255, 205, 110),  # sparkle amber / LED / beak
    "z": (178, 196, 220),  # standby LED (kept readable on the dark screen)
    "n": (120, 92, 100),   # body deep shade (4-tone ramp: h / b / s / n)
}

CHARS = {
    "mochi": {
        "name": "Mochi", "tagline": "the ginger cat",
        "pal": {"b": (255, 209, 158), "s": (219, 155, 104), "h": (255, 236, 208), "n": (176, 112, 72),
                "c": (255, 155, 126)},
    },
    "bloop": {
        "name": "Bloop", "tagline": "the slime",
        "pal": {"b": (138, 217, 255), "s": (82, 154, 214), "h": (208, 243, 255), "n": (48, 104, 164),
                "c": (180, 240, 255)},
    },
    "watt": {
        "name": "Watt", "tagline": "the little robot",
        "pal": {"b": (164, 226, 209), "s": (94, 168, 154), "h": (224, 249, 241), "n": (54, 116, 106),
                "c": (255, 155, 126), "d": (214, 232, 240)},
    },
    "pip": {
        "name": "Pip", "tagline": "the owl",
        "pal": {"b": (204, 178, 232), "s": (144, 112, 178), "h": (236, 220, 250), "n": (96, 68, 134),
                "c": (255, 155, 126), "d": (143, 227, 255)},
    },
}

IDLE_LINES = {
    "mochi": ["Mochi on watch.", "Mrrp.", "Pet me. I allow it.", "I knocked nothing over.", "Sunbeam spot: taken.", "Tail report: twitchy."],
    "bloop": ["Bloop.", "Wobble wobble.", "I'm a puddle with opinions.", "Boop me and I jiggle.", "Blub.", "Hydration: excellent."],
    "watt": ["Systems nominal.", "Beep.", "Battery: vibes.", "Ping received.", "All circuits cozy.", "Running at 32 bits of joy."],
    "pip": ["Hoo.", "Who's awake? Me.", "Night shift ready.", "Head tilt: 15 degrees.", "Feathers: fluffed.", "Wide awake. Mostly."],
}

LINES = {
    "mochi": {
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

# ---------------------------------------------------------------- primitives

def clampf(v, lo, hi):
    return max(lo, min(hi, v))


def put(g, x, y, c):
    if 0 <= x < CELL and 0 <= y < CELL:
        if c is None:
            g.pop((x, y), None)
        else:
            g[(x, y)] = c


def ell(g, cx, cy, rx, ry, col):
    for y in range(CELL):
        for x in range(CELL):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                put(g, x, y, col)


def rect(g, x0, y0, x1, y1, col):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            put(g, x, y, col)


def mirror_x(x):
    return 31 - x


def mpair(g, x, y, col):
    """Set (x,y) and its mirror across the 15.5/16.0 axis."""
    put(g, x, y, col)
    put(g, mirror_x(x), y, col)


def shade(g, hl_rows=3):
    """Clean 4-tone ramp (h highlight / b base / s shade / n deep) from a top-left light."""
    rows = {}
    for (x, y), c in g.items():
        if c == "b":
            rows.setdefault(y, []).append(x)
    if not rows:
        return
    top, bot = min(rows), max(rows)
    for (x, y), c in list(g.items()):
        if c != "b":
            continue
        xs = rows[y]
        x0, x1 = min(xs), max(xs)
        span = max(1, x1 - x0)
        if y >= bot:
            g[(x, y)] = "n"
        elif y >= bot - 1 and x >= x1 - max(2, span // 5):
            g[(x, y)] = "n"
        elif y <= top + hl_rows and x <= x0 + 3:
            g[(x, y)] = "h"
        elif x >= x1 - 1 and y > top + 3:
            g[(x, y)] = "n" if y >= bot - 3 else "s"
        elif x >= x1 - max(2, span // 6) and y > top + hl_rows + 2:
            g[(x, y)] = "s"


def outline(g):
    edge = set()
    for (x, y) in list(g.keys()):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in g:
                edge.add(n)
    for (x, y) in edge:
        put(g, x, y, "k")


def sparkle(g, x, y, col="y"):
    put(g, x, y - 1, col)
    put(g, x - 1, y, col)
    put(g, x, y, "w")
    put(g, x + 1, y, col)
    put(g, x, y + 1, col)


def sweat_big(g, x, y):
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


NOTE = ["..#.", "..#.", ".##.", "###."]
NOTE_SMALL = [".#.", ".#.", ".#.", "##."]


def note(g, x, y, col="y", small=False):
    pat = NOTE_SMALL if small else NOTE
    for j, row in enumerate(pat):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x + i, y + j, col)


def eyes_pattern(g, pattern, x0, y0, col="e", mirror=True, glints=()):
    w = len(pattern[0])
    for j, row in enumerate(pattern):
        for i, ch in enumerate(row):
            if ch == "#":
                put(g, x0 + i, y0 + j, col)
                if mirror:
                    put(g, mirror_x(x0 + i), y0 + j, col)
    for (gx, gy) in glints:
        put(g, x0 + gx, y0 + gy, "w")
        if mirror:
            put(g, mirror_x(x0 + gx), y0 + gy, "w")


# standard 4x5 eye shapes (left eye, drawn top-left at x0,y0; mirrored to the right)
E_OPEN = [".##.", "####", "####", "####", ".##."]
E_HALF = ["####", "####", ".##."]
E_SHUT = ["####"]
E_HAPPY = [".##.", "#..#"]
E_SLEEP = ["#..#", ".##."]


# ================================================================ MOCHI (cat)

def mochi_head_rows():
    return 5, 16


def mochi(g, P):
    dy = P.get("dy", 0)
    sqx = P.get("sqx", 1.0)
    sqy = P.get("sqy", 1.0)
    eyes = P.get("eyes", "open")
    mouth = P.get("mouth", "smile")
    tail = P.get("tail", 0.0)        # tail curl bias (radians)
    ears = P.get("ears", 0.0)        # ear flatten (pixels down)

    # ---- body (sitting teardrop)
    bcy = 21.0 + dy
    ell(g, 16.0, bcy, 8.0 * sqx, 7.6 * sqy, "b")

    # ---- head
    hcy = 10.6 + dy
    ell(g, 16.0, hcy, 10.2 * sqx, 5.6 * sqy, "b")

    # ---- ears (triangles) — drawn over the head
    ear_dy = int(round(ears))
    for side in (0, 1):
        tri = [(9, 1), (8, 2), (9, 2), (10, 2), (7, 3), (8, 3), (9, 3), (10, 3), (11, 3),
               (7, 4), (8, 4), (9, 4), (10, 4), (11, 4), (12, 4),
               (6, 5), (7, 5), (8, 5), (9, 5), (10, 5), (11, 5), (12, 5)]
        for (x, y) in tri:
            xx = x if side == 0 else mirror_x(x)
            put(g, xx, y + dy + ear_dy, "b")
    # inner ear pink
    for (x, y) in [(9, 3), (9, 4), (10, 4)]:
        put(g, x, y + dy + ear_dy, "p")
        put(g, mirror_x(x), y + dy + ear_dy, "p")

    shade(g, hl_rows=2)

    # belly patch
    ell(g, 16.0, 23.0 + dy, 4.7 * sqx, 4.9 * sqy, "h")
    # muzzle + chin line separate the head from the chest
    ell(g, 16.0, 15.6 + dy, 4.6 * sqx, 2.6 * sqy, "h")
    for x in range(12, 20):
        if g.get((x, 18 + dy)) in ("h", "b"):
            g[(x, 18 + dy)] = "s"
    # soft fur scallops on the belly
    for (fx, fy) in ((12, 24), (20, 24), (16, 26)):
        if g.get((fx, fy + dy)) == "h":
            g[(fx, fy + dy)] = "s"
    # front paws
    for side in (0, 1):
        px = 12 if side == 0 else 19
        ell(g, px, 27.4 + dy, 2.2, 1.5, "b")
    # re-shade paws only lightly
    for y in range(28 + dy, 30 + dy):
        for x in range(CELL):
            if g.get((x, y)) == "b":
                g[(x, y)] = "s"
    for px in (11, 20):
        if g.get((px, 26 + dy)) in ("b", "h"):
            g[(px, 26 + dy)] = "h"

    # ---- tail: clean two-pixel curl on the right, wagging with `tail`
    tail_rows = {25: (22, 23), 24: (23, 25), 23: (25, 27), 22: (26, 28), 21: (27, 28),
                 20: (27, 28), 19: (26, 27), 18: (25, 26), 17: (24, 25)}
    wag = int(round(clampf(tail, -0.4, 0.6) * 3.0))
    for ty, (xa, xb) in tail_rows.items():
        w = wag if ty <= 22 else (1 if (ty == 23 and wag > 0) else 0)
        for tx in range(xa, xb + 1):
            put(g, tx + w, ty + dy, "s" if tx == xb else ("h" if ty <= 18 else "b"))

    outline(g)

    # whiskers: two short strokes, cream tips over the dark bg and a warm root on the cheek
    for x in range(1, 5):
        col = "w" if x <= 2 else "s"
        put(g, x, 12 + dy, col)
        put(g, mirror_x(x), 12 + dy, col)
        put(g, x, 14 + dy, col)
        put(g, mirror_x(x), 14 + dy, col)

    # eyes
    ey = 9 + dy
    if eyes == "open":
        eyes_pattern(g, E_OPEN, 9, ey, glints=((1, 1), (2, 3)))
    elif eyes == "half":
        eyes_pattern(g, E_HALF, 9, ey + 2, glints=((1, 0),))
    elif eyes == "shut":
        eyes_pattern(g, E_SHUT, 9, ey + 2)
    elif eyes == "happy":
        eyes_pattern(g, E_HAPPY, 9, ey + 1)
    elif eyes == "sleep":
        eyes_pattern(g, E_SLEEP, 9, ey + 2)
    elif eyes == "droopy":
        eyes_pattern(g, E_HALF, 9, ey + 3, glints=((1, 0),))
    elif eyes == "big":
        eyes_pattern(g, E_OPEN, 8, ey - 1, glints=((1, 1), (2, 3)))

    # nose + mouth
    if eyes != "sleep":
        put(g, 15, 13 + dy, "p")
        put(g, 16, 13 + dy, "p")
    if mouth == "smile":
        for x in (13, 14, 17, 18):
            put(g, x, 15 + dy, "e")
        put(g, 15, 16 + dy, "e")
        put(g, 16, 16 + dy, "e")
    elif mouth == "small":
        put(g, 15, 15 + dy, "e")
        put(g, 16, 15 + dy, "e")
    elif mouth == "open":
        for x in (14, 15, 16, 17):
            put(g, x, 15 + dy, "e")
        put(g, 15, 16 + dy, "e")
        put(g, 16, 16 + dy, "e")

    # cheeks
    for x in (7, 8):
        put(g, x, 13 + dy, "p")
        put(g, mirror_x(x), 13 + dy, "p")

    # props
    for kind in P.get("props", ()):
        if kind == "notes":
            note(g, 27, 3 + (P.get("i", 0) % 2), "y")
            note(g, 2, 7, "d", small=True)
        elif kind == "spark":
            sparkle(g, 27, 3)
            sparkle(g, 3, 6)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                sweat_big(g, 26, 5)
            else:
                sweat_big(g, 27, 9)
                sweat_small(g, 22, 3)


def mochi_frame(kind, i):
    if kind == "idle":
        return {"dy": (0, 0, 1, 1)[i], "sqx": (1.0, 1.02, 1.0, 0.98)[i], "sqy": (1.0, 0.98, 1.0, 1.03)[i],
                "tail": (0.0, 0.18, 0.30, 0.14)[i], "eyes": "open", "i": i}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i], "tail": 0.1, "i": i}
    if kind == "groove":
        return {"dy": (0, -2, 0, -1)[i], "sqy": (1.0, 1.05, 0.97, 1.03)[i], "tail": (0.35, -0.2, 0.4, -0.15)[i],
                "eyes": ("happy", "open")[i % 2], "mouth": "open" if i % 2 else "smile", "props": ("notes",), "i": i}
    if kind == "hot":
        return {"dy": 1, "sqy": 0.94, "sqx": 1.05, "eyes": "droopy", "mouth": "small", "ears": 1.0, "tail": -0.25,
                "props": ("sweat",), "i": i}
    if kind == "wow":
        return {"dy": (0, -1, 0, -1)[i], "sqy": (1.0, 1.04, 1.0, 1.05)[i], "eyes": "big", "mouth": "open",
                "tail": 0.55, "props": ("spark",), "i": i}
    if kind == "sleep":
        return {"dy": 1, "sqy": 0.92, "sqx": 1.05, "eyes": "sleep", "mouth": "small", "ears": 1.0, "tail": -0.5,
                "i": i}
    if kind == "boop":
        return {"dy": (1, 2)[i], "sqx": (1.08, 1.13)[i], "sqy": (0.9, 0.84)[i], "eyes": "happy", "mouth": "open",
                "tail": 0.3, "i": i}
    raise ValueError(kind)


# ================================================================ BLOOP (slime)

def bloop(g, P):
    dy = P.get("dy", 0)
    sqx = P.get("sqx", 1.0)
    sqy = P.get("sqy", 1.0)
    eyes = P.get("eyes", "open")
    mouth = P.get("mouth", "smile")
    a = P.get("amp", 1.0)  # wobble amplitude on the puddle rim

    cy = 21.0 + dy
    rx = 11.4 * sqx
    ry = 10.6 * sqy
    # dome, flattened at the puddle line
    for y in range(CELL):
        for x in range(CELL):
            if y > 27:
                continue
            if ((x + 0.5 - 16.0) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                put(g, x, y, "b")
    # wavy puddle rim along the base (only if the dome reaches it)
    wav = P.get("wave", 0.0)
    half = 11.9 * sqx
    dome_base = {x for (x, y) in list(g.keys()) if y == 27}
    if dome_base:
        for x in range(CELL):
            if abs(x + 0.5 - 16.0) <= half:
                put(g, x, 27 + dy * 0, "b")
                if math.sin(x * 0.85 + wav + P.get("i", 0) * 0.7) > -0.25:
                    put(g, x, 28, "b")
        # keep the dome's vertical offset on the rim rows
        if dy:
            pass

    shade(g, hl_rows=3)

    # one clean highlight blob + a couple of bubbles (no stray specks)
    ell(g, 11.2, 15.4 + dy, 3.1 * sqx, 2.3, "h")
    put(g, 9, 13 + dy, "w")
    put(g, 10, 13 + dy, "w")
    put(g, 21, 21 + dy, "d")
    put(g, 22, 20 + dy, "d")
    put(g, 9, 24 + dy, "h")

    outline(g)

    ey = 14 + dy
    if eyes == "open":
        eyes_pattern(g, E_OPEN, 9, ey, glints=((1, 1), (2, 3)))
        eyes_pattern(g, ["####", "####", ".##."][:0] or E_OPEN, 9, ey)  # noop guard
    elif eyes == "half":
        eyes_pattern(g, E_HALF, 9, ey + 2, glints=((1, 0),))
    elif eyes == "shut":
        eyes_pattern(g, E_SHUT, 9, ey + 2)
    elif eyes == "happy":
        eyes_pattern(g, E_HAPPY, 9, ey + 1)
    elif eyes == "sleep":
        eyes_pattern(g, E_SLEEP, 9, ey + 2)
    elif eyes == "droopy":
        eyes_pattern(g, E_HALF, 9, ey + 3, glints=((1, 0),))
    elif eyes == "big":
        eyes_pattern(g, E_OPEN, 8, ey - 1, glints=((1, 1), (2, 3)))

    if eyes != "sleep":
        if mouth == "smile":
            put(g, 15, 20 + dy, "e")
            put(g, 16, 20 + dy, "e")
            put(g, 14, 19 + dy, "e")
            put(g, 17, 19 + dy, "e")
        elif mouth == "open":
            rect(g, 15, 19 + dy, 16, 20 + dy, "e")
            put(g, 15, 20 + dy, "p")
            put(g, 16, 20 + dy, "p")
        elif mouth == "small":
            put(g, 15, 20 + dy, "e")
            put(g, 16, 20 + dy, "e")

    for x in (6, 7):
        put(g, x, 19 + dy, "p")
        put(g, mirror_x(x), 19 + dy, "p")

    for kind in P.get("props", ()):
        if kind == "notes":
            note(g, 27, 3 + (P.get("i", 0) % 2), "y")
            note(g, 2, 6, "d", small=True)
        elif kind == "spark":
            sparkle(g, 27, 3)
            sparkle(g, 3, 5)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                sweat_big(g, 26, 4)
            else:
                sweat_big(g, 27, 7)
                sweat_small(g, 22, 2)
        elif kind == "bubbles":
            put(g, 27, 6 - (P.get("i", 0) % 2), "d")
            put(g, 28, 4 - (P.get("i", 0) % 2), "d")
            put(g, 3, 8, "d")


def bloop_frame(kind, i):
    if kind == "idle":
        return {"sqx": (1.0, 0.95, 1.0, 1.04)[i], "sqy": (1.0, 1.06, 1.0, 0.95)[i],
                "wave": (0.0, 1.2, 2.4, 3.6)[i], "amp": 1.0, "i": i}
    if kind == "blink":
        return {"sqx": 1.0, "sqy": (1.0, 0.98)[i], "eyes": ("half", "shut")[i], "wave": 0.4, "i": i}
    if kind == "groove":
        return {"dy": (0, -3, 0, -2)[i], "sqx": (1.03, 0.92, 1.03, 0.94)[i],
                "sqy": (0.97, 1.08, 0.97, 1.07)[i], "wave": i * 1.5,
                "eyes": ("happy", "open")[i % 2], "mouth": "open" if i % 2 else "smile",
                "props": ("notes", "bubbles"), "i": i}
    if kind == "hot":
        return {"dy": 2, "sqx": 1.14, "sqy": 0.80, "eyes": "droopy", "mouth": "small",
                "props": ("sweat",), "wave": 0.6, "i": i}
    if kind == "wow":
        return {"dy": (0, -2, 0, -2)[i], "sqx": (0.94, 0.88, 0.94, 0.88)[i],
                "sqy": (1.05, 1.12, 1.05, 1.12)[i], "eyes": "big", "mouth": "open",
                "props": ("spark", "bubbles"), "i": i}
    if kind == "sleep":
        return {"dy": 3, "sqx": 1.22, "sqy": 0.62, "eyes": "sleep", "mouth": "small", "amp": 0.35,
                "wave": 0.3, "i": i}
    if kind == "boop":
        return {"dy": (1, 2)[i], "sqx": (1.16, 1.24)[i], "sqy": (0.78, 0.68)[i], "eyes": "happy",
                "mouth": "open", "amp": 1.8, "wave": i, "i": i}
    raise ValueError(kind)


# ================================================================ WATT (robot)

def watt(g, P):
    dy = P.get("dy", 0)
    eyes = P.get("eyes", "open")
    mouth = P.get("mouth", "smile")
    arms = P.get("arms", 0)        # 0 rest, 1 up, -1 down
    bulb = P.get("bulb", "on")     # on / dim / flash

    # antenna stem + bulb
    for y in range(2, 4):
        put(g, 15, y + dy, "s")
        put(g, 16, y + dy, "s")
    if bulb == "on":
        rect(g, 15, 0 + dy, 16, 1 + dy, "y")
    elif bulb == "dim":
        rect(g, 15, 0 + dy, 16, 1 + dy, "s")
    else:
        rect(g, 15, 0 + dy, 16, 1 + dy, "w")
        put(g, 15, 0 + dy, "y")

    # side bolts (coral)
    rect(g, 1, 8 + dy, 3, 11 + dy, "c")
    rect(g, 28, 8 + dy, 30, 11 + dy, "c")

    # head (rounded rect)
    for y in range(4, 17):
        yy = y + dy
        for x in range(4, 28):
            corner = (y in (4, 16)) and (x in (4, 27))
            if corner:
                continue
            put(g, x, yy, "b")

    # torso
    for y in range(18, 27):
        yy = y + dy
        for x in range(9, 23):
            corner = (y in (18, 26)) and (x in (9, 22))
            if corner:
                continue
            put(g, x, yy, "b")

    # arms
    ay = 19 + dy - (2 if arms == 1 else 0) + (1 if arms == -1 else 0)
    ax = 1 if arms == 1 else 0
    rect(g, 4 - ax, ay, 6 - ax, ay + 3, "b")
    rect(g, 25 + ax, ay, 27 + ax, ay + 3, "b")

    # feet
    rect(g, 10, 27 + dy, 14, 28 + dy, "b")
    rect(g, 17, 27 + dy, 21, 28 + dy, "b")

    shade(g, hl_rows=2)

    # bolts read as hardware: highlight top-left, shade the outer edge
    put(g, 1, 8 + dy, "h")
    put(g, 2, 8 + dy, "h")
    put(g, 28, 8 + dy, "h")
    put(g, 29, 8 + dy, "h")
    for y in (10 + dy, 11 + dy):
        put(g, 3, y, "s")
        put(g, 30, y, "s")

    outline(g)

    # antenna glow pixels beside the bulb
    if bulb in ("on", "flash"):
        put(g, 14, 1 + dy, "y")
        put(g, 17, 1 + dy, "y")

    # screen (inset on the head)
    sx0, sy0, sx1, sy1 = 6, 6, 25, 14
    for y in range(sy0, sy1 + 1):
        for x in range(sx0, sx1 + 1):
            corner = (y in (sy0, sy1)) and (x in (sx0, sx1))
            if corner:
                put(g, x, y + dy, None)
            else:
                put(g, x, y + dy, "e")

    # LED face on the screen
    led = "y" if eyes not in ("sleep", "dim") else "z"
    if eyes == "happy":
        # ^ ^ closed happy arcs (single clean glyph per eye, no blocks underneath)
        for side in (0, 1):
            x0 = 9 if side == 0 else 20
            put(g, x0, 11 + dy, "y")
            put(g, x0 + 1, 10 + dy, "y")
            put(g, x0 + 2, 10 + dy, "y")
            put(g, x0 + 3, 11 + dy, "y")
    elif eyes in ("open", "big", "half", "droopy"):
        # LED eyes: 3 wide x 4 tall blocks
        e_top = 8 + dy
        e_h = 4
        if eyes == "half":
            e_top += 2
            e_h = 2
        elif eyes == "droopy":
            e_top += 3
            e_h = 2
        elif eyes == "big":
            e_top -= 1
            e_h = 4
        for side in (0, 1):
            x0 = 9 if side == 0 else 20
            rect(g, x0, e_top, x0 + 2, e_top + e_h - 1, led)
            if eyes == "open":
                put(g, x0, e_top, "w")
                put(g, x0 + 1, e_top, "w")
            elif eyes == "big":
                put(g, x0, e_top, "w")
                put(g, x0 + 1, e_top, "w")
                put(g, x0 + 2, e_top, "w")
                put(g, x0, e_top - 1, "w")
    elif eyes == "sleep":
        for side in (0, 1):
            x0 = 9 if side == 0 else 20
            rect(g, x0, 10 + dy, x0 + 2, 10 + dy, "z")
    elif eyes == "shut":
        for side in (0, 1):
            x0 = 9 if side == 0 else 20
            rect(g, x0, 10 + dy, x0 + 2, 10 + dy, "y")

    # LED mouth
    if eyes != "sleep":
        if mouth == "smile":
            for x in (12, 19):
                put(g, x, 12 + dy, "y")
            for x in range(13, 19):
                put(g, x, 13 + dy, "y")
        elif mouth == "open":
            rect(g, 14, 13 + dy, 17, 14 + dy, "y")
        elif mouth == "small":
            rect(g, 14, 13 + dy, 17, 13 + dy, "y")
    else:
        rect(g, 14, 13 + dy, 17, 13 + dy, "z")

    # chest light on a small bezel so it reads as a module
    rect(g, 14, 21 + dy, 17, 22 + dy, "s")
    rect(g, 15, 21 + dy, 16, 22 + dy, "y" if eyes != "sleep" else "z")
    put(g, 15, 21 + dy, "w" if eyes != "sleep" else "z")
    if bulb == "flash":
        put(g, 15, 20 + dy, "w")
        put(g, 16, 20 + dy, "w")

    for kind in P.get("props", ()):
        if kind == "notes":
            note(g, 27, 2 + (P.get("i", 0) % 2), "y")
            note(g, 2, 5, "d", small=True)
        elif kind == "spark":
            sparkle(g, 27, 2)
            sparkle(g, 2, 4)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                sweat_big(g, 28, 5)
            else:
                sweat_big(g, 28, 9)
                sweat_small(g, 24, 2)
        elif kind == "steam":
            # little puffs over the head
            off = P.get("i", 0) % 2
            for (px, py) in ((22, 1), (25, 2 - off), (3, 3)):
                put(g, px, py, "w")
                put(g, px + 1, py, "d")
                put(g, px, py + 1, "d")


def watt_frame(kind, i):
    if kind == "idle":
        return {"dy": (0, -1, 0, 0)[i], "bulb": ("on", "on", "flash", "on")[i], "i": i}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i], "i": i}
    if kind == "groove":
        return {"dy": (0, -2, 0, -1)[i], "arms": (1, 1, 0, 1)[i], "eyes": ("happy", "open")[i % 2],
                "mouth": "open" if i % 2 else "smile", "bulb": ("flash", "on", "flash", "on")[i],
                "props": ("notes",), "i": i}
    if kind == "hot":
        return {"dy": 1, "eyes": "droopy", "mouth": "small", "bulb": "dim",
                "props": ("sweat",), "i": i}
    if kind == "wow":
        return {"dy": (0, -2, 0, -2)[i], "eyes": "big", "mouth": "open", "arms": 1,
                "bulb": ("flash", "on", "flash", "on")[i], "props": ("spark",), "i": i}
    if kind == "sleep":
        return {"dy": 1, "eyes": "sleep", "mouth": "small", "bulb": "dim", "arms": -1, "i": i}
    if kind == "boop":
        return {"dy": (1, 2)[i], "eyes": "happy", "mouth": "open", "bulb": "flash", "arms": (1, 1)[i],
                "i": i}
    raise ValueError(kind)


# ================================================================ PIP (owl)

def pip(g, P):
    dy = P.get("dy", 0)
    sqx = P.get("sqx", 1.0)
    sqy = P.get("sqy", 1.0)
    eyes = P.get("eyes", "open")
    wings = P.get("wings", 0)     # 0 folded, 1 half, 2 up
    tufts = P.get("tufts", 0.0)   # raise pixels

    bcy = 17.6 + dy
    # round body
    ell(g, 16.0, bcy, 10.6 * sqx, 11.0 * sqy, "b")

    shade(g, hl_rows=3)

    # ear tufts: drawn after shade so they stay body-coloured and merge with the head
    tr = int(round(tufts))
    for (x, y) in [(9, 3), (8, 4), (9, 4), (10, 4), (8, 5), (9, 5), (10, 5), (11, 5),
                   (7, 5), (8, 6), (9, 6), (10, 6), (11, 6)]:
        put(g, x, y + dy - tr, "b")
        put(g, mirror_x(x), y + dy - tr, "b")
    put(g, 9, 4 + dy - tr, "h")
    put(g, mirror_x(9), 4 + dy - tr, "h")

    # belly patch
    ell(g, 16.0, 21.6 + dy, 6.6 * sqx, 6.8 * sqy, "h")
    # feather scallops on the chest
    for (fx, fy) in ((12, 23), (16, 25), (20, 23)):
        for dx in (-1, 0):
            if g.get((fx + dx, fy + dy)) == "h":
                put(g, fx + dx, fy + dy, "s")

    # wings (darker s, drawn over the body edge)
    wy = 19.0 + dy + (1.5 if wings == 0 else (-1.0 if wings == 1 else -3.0))
    wx = 6.0 - (0.0 if wings == 0 else (1.2 if wings == 1 else 1.6))
    for side in (0, 1):
        wcx = wx if side == 0 else 32.0 - wx
        ell(g, wcx, wy, 2.8, 5.6 if wings == 0 else 4.8, "s")
    # wing highlight edge
    for side in (0, 1):
        wcx = wx if side == 0 else 32.0 - wx
        ell(g, wcx - 0.4 if side == 0 else wcx + 0.4, wy - 1.0, 1.3, 2.0, "b")
        ell(g, wcx, wy + 2.4, 1.9, 2.4, "n")

    # feet
    rect(g, 10, 28 + dy, 13, 29 + dy, "y")
    rect(g, 18, 28 + dy, 21, 29 + dy, "y")
    rect(g, 10, 29 + dy, 13, 29 + dy, "s")
    rect(g, 18, 29 + dy, 21, 29 + dy, "s")

    outline(g)

    # ---- face
    lcx, rcx = 11.6, 20.4
    eyc = 12.8 + dy
    if eyes in ("open", "big", "half", "droopy", "dim"):
        rr = 3.5 if eyes == "big" else 3.2
        ell(g, lcx, eyc, rr + 0.7, rr + 0.7, "s")
        ell(g, rcx, eyc, rr + 0.7, rr + 0.7, "s")
        ell(g, lcx, eyc, rr, rr, "w")
        ell(g, rcx, eyc, rr, rr, "w")
        pr = 1.9 if eyes == "big" else 1.7
        if eyes in ("half", "droopy"):
            # upper lid: body colour over the top half
            for y in range(int(eyc - rr - 1), int(eyc) + (0 if eyes == "half" else 1)):
                for x in range(CELL):
                    if g.get((x, y)) == "w":
                        put(g, x, y, "b" if eyes == "half" else "s")
            ell(g, lcx, eyc + 0.9, pr, pr, "e")
            ell(g, rcx, eyc + 0.9, pr, pr, "e")
        else:
            ell(g, lcx, eyc, pr, pr, "e")
            ell(g, rcx, eyc, pr, pr, "e")
        # glints
        put(g, 10, int(eyc - 1), "w")
        put(g, 19, int(eyc - 1), "w")
    elif eyes == "happy":
        for side, cx in ((0, 11), (1, 20)):
            pts = [(cx - 2, 13), (cx - 1, 12), (cx, 11), (cx + 1, 12), (cx + 2, 13)]
            for (x, y) in pts:
                put(g, x, y + dy, "e")
                put(g, mirror_x(x) if side == 0 else x, y + dy, "e")
        # draw right eye explicitly since mirror only handles left
        for (x, y) in [(18, 13), (19, 12), (20, 11), (21, 12), (22, 13)]:
            put(g, x, y + dy, "e")
        for (x, y) in [(9, 13), (10, 12), (11, 11), (12, 12), (13, 13)]:
            put(g, x, y + dy, "e")
    elif eyes == "sleep":
        for x in range(9, 14):
            put(g, x, 13 + dy, "e")
            put(g, x, 12 + dy, "b")
        for x in range(18, 23):
            put(g, x, 13 + dy, "e")
            put(g, x, 12 + dy, "b")
    elif eyes == "shut":
        # blink: closed lines, erase discs
        ell(g, lcx, eyc, 3.4, 3.4, "b")
        ell(g, rcx, eyc, 3.4, 3.4, "b")
        for x in range(9, 14):
            put(g, x, 13 + dy, "e")
        for x in range(18, 23):
            put(g, x, 13 + dy, "e")

    # beak (amber diamond)
    for (bx, by) in [(15, 16), (16, 16), (14, 17), (15, 17), (16, 17), (17, 17), (15, 18), (16, 18)]:
        put(g, bx, by + dy, "y")
    put(g, 15, 18 + dy, "w")
    if eyes in ("open", "big"):
        put(g, 15, 15 + dy, "k")
        put(g, 16, 15 + dy, "k")

    # cheeks
    for x in (7, 8):
        put(g, x, 16 + dy, "p")
        put(g, mirror_x(x), 16 + dy, "p")

    for kind in P.get("props", ()):
        if kind == "notes":
            note(g, 27, 2 + (P.get("i", 0) % 2), "y")
            note(g, 2, 5, "d", small=True)
        elif kind == "spark":
            sparkle(g, 28, 2)
            sparkle(g, 2, 4)
        elif kind == "sweat":
            if P.get("i", 0) == 0:
                sweat_big(g, 27, 4)
            else:
                sweat_big(g, 28, 8)
                sweat_small(g, 23, 2)


def pip_frame(kind, i):
    if kind == "idle":
        return {"dy": (0, -1, 0, 1)[i], "sqx": (1.0, 0.99, 1.0, 1.01)[i], "sqy": (1.0, 1.02, 1.0, 0.98)[i], "i": i}
    if kind == "blink":
        return {"eyes": ("half", "shut")[i], "i": i}
    if kind == "groove":
        return {"dy": (0, -2, 0, -1)[i], "wings": (1, 2, 1, 2)[i], "tufts": (0, 1, 0, 1)[i],
                "eyes": ("happy", "open")[i % 2], "props": ("notes",), "i": i}
    if kind == "hot":
        return {"dy": 1, "eyes": "droopy", "wings": 1, "sqy": 0.96, "props": ("sweat",), "i": i}
    if kind == "wow":
        return {"dy": (0, -2, 0, -2)[i], "eyes": "big", "wings": 2, "tufts": 1, "props": ("spark",), "i": i}
    if kind == "sleep":
        return {"dy": 1, "sqy": 0.9, "sqx": 1.05, "eyes": "sleep", "wings": 0, "i": i}
    if kind == "boop":
        return {"dy": (1, 2)[i], "sqx": (1.08, 1.14)[i], "sqy": (0.9, 0.84)[i],
                "eyes": "happy", "wings": (1, 2)[i], "i": i}
    raise ValueError(kind)


# ================================================================ assembly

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

ARTISTS = {"mochi": (mochi, mochi_frame), "bloop": (bloop, bloop_frame),
           "watt": (watt, watt_frame), "pip": (pip, pip_frame)}


def cell_image(g, pal):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    px = img.load()
    for (x, y), c in g.items():
        if c in pal:
            px[x, y] = pal[c] + (255,)
    return img


def build_char(cid):
    art, framefn = ARTISTS[cid]
    pal = dict(BASE_PAL)
    pal.update(CHARS[cid]["pal"])
    sheet = Image.new("RGBA", (COLS * CELL, ROWS * CELL), (0, 0, 0, 0))
    for idx, (kind, i) in enumerate(FRAME_SPEC):
        g = {}
        art(g, framefn(kind, i))
        sheet.paste(cell_image(g, pal), ((idx % COLS) * CELL, (idx // COLS) * CELL))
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
        "nativeScale": 5,
        "animations": ANIMATIONS,
        "lines": dict({"idle": IDLE_LINES[cid]}, **LINES[cid]),
    }
    with open(os.path.join(outdir, f"{cid}.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print("character", cid, png, sheet.size)
    return sheet, pal


def build_inky_manifest():
    outdir = os.path.join(ROOT, "public", "assets", "characters")
    os.makedirs(outdir, exist_ok=True)
    manifest = {
        "id": "inky",
        "name": "Inky",
        "tagline": "the squid",
        "image": "assets/inky-sheet.png",
        "cell": bi.CELL,
        "cols": bi.COLS,
        "nativeScale": 5,
        "animations": bi.ANIMATIONS,
        "lines": {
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
        },
    }
    with open(os.path.join(outdir, "inky.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print("character inky (manifest only, sheet stays public/assets/inky-sheet.png)")


def contact_sheet(sheets):
    """Review sheet: all 5 companions x 6 key poses at 6x nearest, labelled."""
    poses = [0, 6, 12, 16, 10, 20]  # idle0, groove0, wow0, sleep0, hot0, boop0
    names = ["IDLE", "GROOVE", "WOW", "SLEEP", "HOT", "BOOP"]
    scale, pad, label_w = 6, 6, 82
    cw = CELL * scale
    cols = len(poses)
    rowsn = len(sheets)
    W = label_w + cols * (cw + pad) + pad
    H = 20 + rowsn * (cw + pad) + pad
    bg = Image.new("RGB", (W, H), (21, 17, 15))
    d = ImageDraw.Draw(bg)
    for c, nm in enumerate(names):
        d.text((label_w + c * (cw + pad) + 4, 5), nm, fill=(214, 200, 184))
    for r, (cid, (sheet, pal)) in enumerate(sheets.items()):
        y0 = 20 + r * (cw + pad)
        d.text((6, y0 + cw // 2 - 4), cid.upper(), fill=(255, 205, 110))
        for c, idx in enumerate(poses):
            box = ((idx % COLS) * CELL, (idx // COLS) * CELL, (idx % COLS) * CELL + CELL, (idx // COLS) * CELL + CELL)
            piece = sheet.crop(box).resize((cw, cw), Image.NEAREST)
            bg.paste(piece, (label_w + c * (cw + pad), y0), piece)
    out = os.path.join(HERE, "chars_preview.png")
    bg.save(out)
    print("preview", out, bg.size)
    return out


if __name__ == "__main__":
    build_inky_manifest()
    sheets = {"inky": (bi.build_sheet(), bi.PAL)}
    for cid in ARTISTS:
        sheets[cid] = build_char(cid)
    if "--preview" in sys.argv or True:
        contact_sheet(sheets)
