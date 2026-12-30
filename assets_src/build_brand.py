#!/usr/bin/env python3
"""Inkwell pixel wordmark (art lane).

Builds public/assets/brand/wordmark.svg - the 'INKWELL' wordmark as a 5px-tall pixel
font (viewBox 41x5, one <path> of square pixels, fill=currentColor so it inherits the
theme text colour when inlined) - plus a review sheet assets_src/wordmark_preview.png.

Run:  python assets_src/build_brand.py
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "public", "assets", "brand")

GLYPHS = {
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#.#.#", "#..##", "#...#", "#...#"],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
}


def pixels(word="INKWELL"):
    px = []
    x = 0
    h = len(GLYPHS["I"])
    for ch in word:
        g = GLYPHS[ch]
        for j, row in enumerate(g):
            for i, c in enumerate(row):
                if c == "#":
                    px.append((x + i, j))
        x += len(g[0]) + 1
    return px, x - 1, h


def write_svg(pairs, w, h=7):
    d = []
    for (x, y) in sorted(pairs, key=lambda p: (p[1], p[0])):
        d.append(f"M{x} {y}h1v1h-1z")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'shape-rendering="crispEdges" role="img" aria-label="Inkwell">'
        f'<path fill="currentColor" d="{"".join(d)}"/></svg>\n'
    )
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "wordmark.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    print("wrote", path, f"{w}x{h}", len(svg), "bytes")
    return path


def preview(pairs, w, h=7):
    scale = 12
    pad = 14
    W_ = w * scale + pad * 2
    H_ = h * scale + pad * 2
    img = Image.new("RGB", (W_, H_), (21, 17, 15))
    d = ImageDraw.Draw(img)
    for (x, y) in pairs:
        d.rectangle((pad + x * scale, pad + y * scale,
                     pad + x * scale + scale - 1, pad + y * scale + scale - 1),
                    fill=(240, 230, 214))
    out = os.path.join(HERE, "wordmark_preview.png")
    img.save(out)
    print("preview", out, img.size)


def main():
    pairs, w, h = pixels()
    write_svg(pairs, w, h)
    preview(pairs, w, h)


if __name__ == "__main__":
    main()
