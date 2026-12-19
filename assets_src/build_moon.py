#!/usr/bin/env python3
"""Inkwell moon phase sprites (owned by Episteme, art lane).

Builds 8 phase sprites at 24x24 logical pixels scaled 3x -> 72x72 PNG:
  public/assets/moon/<slug>.png
  public/assets/moon/moon.json     ordered list of {slug, name}
  assets_src/moon_preview.png      contact sheet (8 phases on dark bg)

slugs: new, waxing-crescent, first-quarter, waxing-gibbous, full,
       waning-gibbous, last-quarter, waning-crescent

Run:  python assets_src/build_moon.py
"""

from __future__ import annotations

import json
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "public", "assets", "moon")

GRID = 24
SCALE = 3
CX = CY = GRID / 2.0
R = 9.6
RIM = 10.9

PHASES = [
    ("new", "New Moon", 0.0),
    ("waxing-crescent", "Waxing Crescent", 0.125),
    ("first-quarter", "First Quarter", 0.25),
    ("waxing-gibbous", "Waxing Gibbous", 0.375),
    ("full", "Full Moon", 0.5),
    ("waning-gibbous", "Waning Gibbous", 0.625),
    ("last-quarter", "Last Quarter", 0.75),
    ("waning-crescent", "Waning Crescent", 0.875),
]

INK = (34, 24, 40, 255)
LIT = (246, 240, 214, 255)
LIT_HI = (255, 252, 236, 255)
LIT_SH = (206, 196, 164, 255)
LIT_CRATER = (186, 176, 146, 255)
DARK = (58, 68, 104, 255)
DARK_HI = (74, 86, 126, 255)
DARK_LO = (42, 50, 82, 255)
# a few craters in disc-normalised coords (x, y, radius)
CRATERS = [(-0.35, -0.30, 0.20), (0.25, -0.10, 0.16), (-0.05, 0.38, 0.22),
           (0.40, 0.35, 0.13), (-0.50, 0.25, 0.12), (0.10, -0.50, 0.11)]


def render(phase_frac):
    """phase_frac: 0 = new, 0.25 = first quarter, 0.5 = full, 0.75 = last quarter."""
    phi = 2.0 * math.pi * phase_frac
    s = math.sin(phi)
    c = math.cos(phi)
    im = Image.new("RGBA", (GRID, GRID), (0, 0, 0, 0))
    px = im.load()
    for py in range(GRID):
        for px_ in range(GRID):
            x = (px_ + 0.5 - CX) / R
            y = (py + 0.5 - CY) / R
            r = math.hypot(x, y)
            if r > RIM / R:
                continue
            if r > 1.0:
                px[px_, py] = INK
                continue
            z = math.sqrt(max(0.0, 1.0 - r * r))
            lit = (x * s) > (z * c)
            # pick colour
            if lit:
                col = LIT
                if x < -0.15 and y < -0.05:
                    col = LIT_HI
                elif r > 0.80:
                    col = LIT_SH
                for cx_, cy_, cr in CRATERS:
                    if math.hypot(x - cx_, y - cy_) <= cr:
                        col = LIT_CRATER
                        break
            else:
                col = DARK
                if r > 0.86:
                    col = DARK_LO
                elif x < -0.2 and y < -0.1:
                    col = DARK_HI
                for cx_, cy_, cr in CRATERS:
                    if math.hypot(x - cx_, y - cy_) <= cr:
                        col = DARK_LO
                        break
            # softened limb (outer ring) slightly darker on the lit side
            if 0.90 < r <= 1.0 and lit:
                col = LIT_SH if col == LIT else col
            px[px_, py] = col
    big = im.resize((GRID * SCALE, GRID * SCALE), Image.NEAREST)
    return big


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    meta = []
    sheet = Image.new("RGBA", (GRID * SCALE * 8 + 9 * 6, GRID * SCALE + 16), (16, 16, 26, 255))
    for i, (slug, name, frac) in enumerate(PHASES):
        big = render(frac)
        out = os.path.join(OUT_DIR, slug + ".png")
        big.save(out, optimize=True)
        meta.append({"slug": slug, "name": name})
        sheet.alpha_composite(big, (6 + i * (GRID * SCALE + 6), 8))
        print(slug, name, frac, "->", out, big.size)
    with open(os.path.join(OUT_DIR, "moon.json"), "w", encoding="utf-8") as f:
        json.dump({"phases": meta}, f, indent=2)
    prev = os.path.join(HERE, "moon_preview.png")
    sheet.save(prev, optimize=True)
    print("preview:", prev)


if __name__ == "__main__":
    main()
