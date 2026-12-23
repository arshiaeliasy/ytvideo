"""Localise what actually changes at a scene boundary.

The aggregate boundary diff says "something moved a lot" but not what. This restricts the
comparison to horizontal bands and reports the bounding box of the strongly-changed pixels,
so a 1px rig drift can be told apart from an effect popping on or a shadow switching off.

    python probe_boundary_where.py [pair_index]
"""
import os
import sys

from PIL import Image, ImageChops

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CHAR_ROOT = os.path.join(ROOT, "assets", "char")
SCENES = sorted(d for d in os.listdir(CHAR_ROOT) if os.path.isdir(os.path.join(CHAR_ROOT, d)))

PAIR = int(sys.argv[1]) if len(sys.argv) > 1 else 5     # 0-based: 5 means s06 -> s07


def last(d):
    fs = sorted(f for f in os.listdir(d) if f.startswith("char_"))
    return Image.open(os.path.join(d, fs[-1])).convert("RGBA")


def first(d):
    fs = sorted(f for f in os.listdir(d) if f.startswith("char_"))
    return Image.open(os.path.join(d, fs[0])).convert("RGBA")


a_dir = os.path.join(CHAR_ROOT, SCENES[PAIR])
b_dir = os.path.join(CHAR_ROOT, SCENES[PAIR + 1])
a, b = last(a_dir), first(b_dir)
diff = ImageChops.difference(a, b)
px = diff.load()
w, h = diff.size

print(f"\n{a_dir.split(os.sep)[-1]}  ->  {b_dir.split(os.sep)[-1]}\n")

band = h // 6
print("  horizontal bands (mean changed value):")
for k in range(6):
    y0, y1 = k * band, (k + 1) * band
    total = n = 0
    for y in range(y0, y1):
        for x in range(0, w, 2):
            r, g, bb, aa = px[x, y]
            total += (r + g + bb + aa) / 4
            n += 1
    print(f"    y {y0:>3}..{y1:<3}  {'#' * int(total / n * 4):<40} {total / n:.2f}")

# where a and b disagree strongly
minx, miny, maxx, maxy, strong = w, h, -1, -1, 0
for y in range(h):
    for x in range(w):
        r, g, bb, aa = px[x, y]
        if (r + g + bb + aa) / 4 > 40:
            strong += 1
            minx, miny = min(minx, x), min(miny, y)
            maxx, maxy = max(maxx, x), max(maxy, y)
print(f"\n  strongly changed pixels: {strong}")
if strong:
    print(f"  their bounding box: x {minx}..{maxx}  y {miny}..{maxy}")

# alpha-only: did the silhouette change shape, or did something inside it move?
da = ImageChops.difference(a.getchannel("A"), b.getchannel("A"))
print(f"  alpha-only mean diff: {sum(da.getdata()) / (w * h):.2f}")