#!/usr/bin/env python3
"""Inkwell moon phase sprites (art lane).

8 phase sprites at 24x24 logical pixels scaled 3x -> 72x72 PNG, in the same
'Neon Sticker' language as the companions: one ink outline ring, a lit face with a
clean 3-tone ramp (highlight top-left, base, shade bottom-right), a deep blue earthshine
face, and a couple of clustered maria instead of scattered crater speckle.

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

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "public", "assets", "moon")

GRID = 24
SCALE = 3
CX = CY = GRID / 2.0
R = 9.4
RIM = 10.6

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

INK = (20, 18, 30, 255)
LIT = (246, 240, 214, 255)
LIT_HI = (255, 253, 240, 255)
LIT_SH = (198, 190, 162, 255)
MARIA = (170, 162, 136, 255)
DARK = (56, 66, 104, 255)
DARK_HI = (72, 84, 126, 255)
DARK_LO = (40, 48, 82, 255)

# clusters of 2-3 px soft maria (disc-normalised coords), only drawn where they fit
MARIA_SPOTS = [(-0.34, -0.20), (-0.28, -0.26), (0.22, -0.06), (0.28, -0.02),
               (0.06, 0.36), (0.12, 0.30), (0.46, 0.26)]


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
            if lit:
                col = LIT
                if r > 0.80 and (x * 0.6 + y * 0.8) > 0.15:      # lower-right limb shade
                    col = LIT_SH
                if x < -0.15 and y < 0.05 and r < 0.88:           # top-left highlight
                    col = LIT_HI
                for (mx, my) in MARIA_SPOTS:
                    if math.hypot(x - mx, y - my) <= 0.11:
                        col = MARIA
                        break
            else:
                col = DARK
                if r > 0.84 and (x * 0.6 + y * 0.8) > -0.1:
                    col = DARK_LO
                if x < -0.25 and y < -0.05 and r < 0.84:
                    col = DARK_HI
            px[px_, py] = col
    return im.resize((GRID * SCALE, GRID * SCALE), Image.NEAREST)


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
