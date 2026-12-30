#!/usr/bin/env python3
"""Inkwell app icon - built from the live Inky sprite (art lane).

Outputs:
  public/icons/icon-512.png   (master; installer/build.py derives the .ico from this)
  public/icons/icon-192.png

Run:  python assets_src/build_icon.py
"""

from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build_inky as bi  # noqa: E402

OUT = os.path.join(ROOT, "public", "icons")
SS = 4                      # supersample factor for smooth rounded corners
SIZE = 512


def tile(size: int) -> Image.Image:
    s = size * SS
    bg = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(bg)
    r = int(s * 0.22)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=r, fill=(26, 20, 17, 255))
    # warm inner rim + soft top-left light
    d.rounded_rectangle((int(s * 0.035), int(s * 0.035), s - 1 - int(s * 0.035), s - 1 - int(s * 0.035)),
                        radius=int(r * 0.9), outline=(44, 34, 28, 255), width=int(s * 0.012))
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i in range(8):
        rr = int(s * (0.44 - i * 0.045))
        a = 8 + i * 3
        gd.ellipse((s // 2 - rr, s // 2 - rr, s // 2 + rr, s // 2 + rr), fill=(86, 224, 110, a))
    bg.alpha_composite(glow)
    return bg.resize((size, size), Image.LANCZOS)


def render(size: int) -> Image.Image:
    img = tile(size)
    cell = bi.render_frame("idle", 0)
    # integer pixel scale keeps every sprite pixel square (512 -> 12x, 192 -> 4x)
    scale = size // 32 - 4
    target = 32 * scale
    big = cell.resize((target, target), Image.NEAREST)
    x = (size - target) // 2
    y = (size - target) // 2
    img.alpha_composite(big, (x, y))
    # re-apply the rounded corner mask so the sprite never pokes outside the tile
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * 0.22), fill=255)
    img.putalpha(mask)
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    for s in (512, 192):
        im = render(s)
        name = f"icon-{s}.png"
        im.save(os.path.join(OUT, name))
        print("wrote", os.path.join(OUT, name), im.size)


if __name__ == "__main__":
    main()
