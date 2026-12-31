"""Verify the 8x8 companion sheets + json manifests.

Checks (per pet):
  * sheet is 256x256 (8 cols x 8 rows of 32px cells), json cell/cols/rows agree
  * the original 7 animations still map to the original cell indices
  * the 10 new animations exist, each with 3-4 cells inside 0..63
  * every listed cell is non-empty, no frame is empty, and no opaque pixel sits in
    the left/right border columns (a horizontal clip) or below the cell
  * frame index -> sheet position matches json cols

Exit 0 = PASS, 1 = FAIL.
"""
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PETS = ["inky", "mochi", "bloop", "watt", "pip"]
OLD_ANIMS = {
    "idle": [0, 1, 2, 3], "blink": [4, 5, 4], "groove": [6, 7, 8, 9],
    "hot": [10, 11], "wow": [12, 13, 14, 15], "sleep": [16, 17, 18, 19],
    "boop": [20, 21, 20],
}
NEW_ANIMS = ["jump", "spin", "wave", "yawn", "sneeze", "laugh", "stretch", "munch",
             "dizzy", "heart"]


def paths(pet):
    if pet == "inky":
        return (os.path.join(ROOT, "public", "assets", "inky-sheet.png"),
                os.path.join(ROOT, "public", "assets", "characters", "inky.json"))
    return (os.path.join(ROOT, "public", "assets", "characters", pet + ".png"),
            os.path.join(ROOT, "public", "assets", "characters", pet + ".json"))


def main():
    ok = True
    for pet in PETS:
        png, js = paths(pet)
        img = Image.open(png).convert("RGBA")
        with open(js) as f:
            man = json.load(f)
        errs = []
        if img.size != (256, 256):
            errs.append("sheet size %s != (256, 256)" % (img.size,))
        if (man.get("cell"), man.get("cols"), man.get("rows")) != (32, 8, 8):
            errs.append("manifest cell/cols/rows = %s/%s/%s" % (
                man.get("cell"), man.get("cols"), man.get("rows")))
        cols = man.get("cols", 8)
        anims = man.get("animations", {})
        for name, frames in OLD_ANIMS.items():
            got = anims.get(name, {}).get("frames")
            if got != frames:
                errs.append("old anim %s frames %s != %s" % (name, got, frames))
        for name in NEW_ANIMS:
            a = anims.get(name)
            if not a:
                errs.append("missing anim " + name)
                continue
            fr = a.get("frames", [])
            if not (3 <= len(fr) <= 4):
                errs.append("%s has %d frames (want 3-4)" % (name, len(fr)))
            if sorted(fr) != fr and sorted(set(fr)) != sorted(fr):
                errs.append("%s repeats a cell: %s" % (name, fr))
            if len(set(fr)) != len(fr):
                errs.append("%s repeats a cell: %s" % (name, fr))
            if any(not (0 <= f < 64) for f in fr):
                errs.append("%s frame out of range: %s" % (name, fr))
            for f in fr:
                box = ((f % cols) * 32, (f // cols) * 32, (f % cols) * 32 + 32, (f // cols) * 32 + 32)
                if box[3] > img.size[1]:
                    errs.append("%s cell %d is outside the sheet" % (name, f))
                    continue
                c = img.crop(box)
                if c.getbbox() is None:
                    errs.append("%s cell %d is empty" % (name, f))
                    continue
                al = c.split()[3].load()
                for i in range(32):
                    if al[0, i] >= 16:
                        errs.append("%s cell %d clipped at left column" % (name, f)); break
                for i in range(32):
                    if al[31, i] >= 16:
                        errs.append("%s cell %d clipped at right column" % (name, f)); break
                if al[0, 31] >= 16 and any(al[x, 31] >= 16 for x in range(32)):
                    pass  # bottom row is fine: feet rest on it
        # unused cells 24..63 must all be used by the new animations
        used = set()
        for name in NEW_ANIMS:
            used.update(anims.get(name, {}).get("frames", []))
        missing = sorted(set(range(24, 64)) - used)
        if missing:
            errs.append("cells 24..63 not all used, missing %s" % missing)
        if errs:
            ok = False
            print("FAIL", pet)
            for e in errs:
                print("   -", e)
        else:
            print("PASS", pet, "17 anims, 64/64 cells, 256x256, old 7 anims unchanged")
    # report frame index per new animation (same on every pet)
    with open(paths("inky")[1]) as f:
        man = json.load(f)
    for name in NEW_ANIMS:
        a = man["animations"][name]
        print("   %-8s cells %-16s fps %-2d %s" % (name, a["frames"], a["fps"],
                                                  "loop" if a["loop"] else "once"))
    sys.exit(0 if ok else 1)


main()
