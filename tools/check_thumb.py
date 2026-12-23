"""Check the thumbnail's text does not collide with the artwork, by measuring both.

Same reason as check_layout.py: this session cannot look at the PNG, so overlap has to be
computed. The geometry and the text sizes are imported from make_thumb.py rather than copied,
so this cannot pass while the renderer has drifted.
"""
import importlib.util
import os
import sys

from PIL import ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
spec = importlib.util.spec_from_file_location("make_thumb",
                                              os.path.join(ROOT, "tools", "make_thumb.py"))
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)

W, H = mt.W, mt.H
G = mt.GEOM
TX = G["text_x"]


def bbox(text, path, size, y):
    f = ImageFont.truetype(path, size)
    x0, y0, x1, y1 = f.getbbox(mt.shaped(text), anchor="rm")
    return (TX + x0, y + y0, TX + x1, y + y1)


texts = {
    "big   (۱۶۷۰)": bbox("۱۶۷۰", mt.cards.FONT_BOLD, G["big_size"], G["big_y"]),
    "small (کیلومتر)": bbox("کیلومتر", mt.cards.FONT_BOLD, G["small_size"], G["small_y"]),
    "tag   (زمین می‌ایستد)": bbox("زمین می‌ایستد", mt.cards.FONT_REG, G["tag_size"], G["tag_y"]),
}

art_right = mt.art_right_edge()
print(f"  artwork reaches x = {art_right:.0f}   text anchored at x = {TX}\n")

ok = True
tightest = None
for name, b in texts.items():
    gap = b[0] - art_right
    tightest = gap if tightest is None else min(tightest, gap)
    print(f"  {name:<22} x {b[0]:>6.0f}..{b[2]:<6.0f}  y {b[1]:>5.0f}..{b[3]:<5.0f}  "
          f"gap from artwork = {gap:>6.1f}")
    if b[0] < 20 or b[2] > W - 20 or b[1] < 20 or b[3] > H - 20:
        print(f"       FAIL outside the safe frame")
        ok = False

print()
if tightest < 12:
    print(f"  FAIL tightest artwork/text gap is {tightest:.1f}px")
    ok = False
print(f"  {'PASS' if ok else 'FAIL'} thumbnail layout "
      f"(tightest gap {tightest:.1f}px)")
sys.exit(0 if ok else 1)
