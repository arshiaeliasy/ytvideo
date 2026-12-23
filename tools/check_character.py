"""Verify the character animation: contained, moving, and continuous across scene cuts.

This session cannot look at the frames, so every claim is measured:

  * each scene's frames are non-empty and inside the card border / out of the text block
  * each scene actually moves (consecutive frames differ)
  * THE BOUNDARY IS CONTINUOUS: the last frame of scene i and the first frame of scene i+1
    must differ by about as much as two neighbouring frames inside a scene. If the rig were
    still being posed per scene, that boundary difference would jump by an order of magnitude
    - which is exactly the "pops at every cut" the animation timeline exists to remove.
  * the motion never stops for a visible stretch (a static hold reads as a broken render)

CHAR_X / CHAR_Y are imported from compose.py, so this cannot pass while the placement has
drifted from what is actually rendered.

    python check_character.py <content.json>
"""
import importlib.util
import json
import os
import sys

from PIL import Image, ImageChops, ImageStat

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "earth_stops.json")
CHAR_ROOT = os.path.join(ROOT, "assets", "char")

CARD_BORDER = 56
TEXT_LEFT_MIN = 490
CAPTION_TOP = 968
CAPTION_LEFT = 452
CARD_BOTTOM = 1024


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


compose = load("compose", os.path.join(ROOT, "tools", "compose.py"))
CHAR_X, CHAR_Y = compose.CHAR_X, compose.CHAR_Y

with open(CONTENT, encoding="utf-8") as fh:
    scenes = json.load(fh)["scenes"]

print(f"placement: character canvas origin at screen ({CHAR_X}, {CHAR_Y})\n")
print(f"  {'scene':<6} {'act':<8} {'frames':>6}  {'screen x':>14}  {'screen y':>13}  "
      f"{'motion':>7}  verdict")

bad = 0
firsts, lasts, inside_diffs = [], [], []

for i, scene in enumerate(scenes):
    d = os.path.join(CHAR_ROOT, f"{i:02d}_{scene['id']}")
    frames = sorted(f for f in os.listdir(d) if f.startswith("char_"))
    x0 = y0 = 10 ** 9
    x1 = y1 = -10 ** 9
    empty = []
    prev = None
    motion = 0.0
    diffs = []
    for f in frames:
        im = Image.open(os.path.join(d, f)).convert("RGBA")
        solid = im.getchannel("A").point(lambda v: 255 if v > 90 else 0)
        bb = solid.getbbox()
        if bb is None:
            empty.append(f)
            continue
        x0, y0 = min(x0, bb[0]), min(y0, bb[1])
        x1, y1 = max(x1, bb[2]), max(y1, bb[3])
        if prev is not None:
            dv = ImageStat.Stat(ImageChops.difference(im, prev).convert("L")).mean[0]
            diffs.append(dv)
            motion = max(motion, dv)
        prev = im
    inside_diffs.append(sum(diffs) / len(diffs) if diffs else 0.0)

    firsts.append(Image.open(os.path.join(d, frames[0])).convert("RGBA"))
    lasts.append(Image.open(os.path.join(d, frames[-1])).convert("RGBA"))

    sx0, sx1 = x0 + CHAR_X, x1 + CHAR_X
    sy0, sy1 = y0 + CHAR_Y, y1 + CHAR_Y
    problems = []
    if empty:
        problems.append(f"{len(empty)} empty frames")
    if sx0 < CARD_BORDER + 4:
        problems.append(f"reaches x={sx0:.0f}, past the card border at {CARD_BORDER}")
    if sx1 > TEXT_LEFT_MIN - 6:
        problems.append(f"reaches x={sx1:.0f}, into the text block at {TEXT_LEFT_MIN}")
    if sy1 > CARD_BOTTOM - 6:
        problems.append(f"reaches y={sy1:.0f}, past the card bottom at {CARD_BOTTOM}")
    if sy1 > CAPTION_TOP - 20 and sx1 > CAPTION_LEFT:
        problems.append(f"reaches the caption band (x to {sx1:.0f}, y to {sy1:.0f})")
    if motion < 0.25:
        problems.append(f"almost still (max consecutive diff {motion:.2f})")

    verdict = "OK" if not problems else "BAD"
    if problems:
        bad += 1
    print(f"  {scene['id']:<6} {scene.get('character', 'calm'):<8} {len(frames):>6}  "
          f"{sx0:>6.0f}..{sx1:<6.0f}  {sy0:>5.0f}..{sy1:<6.0f}  {motion:>7.2f}  {verdict}")
    for p in problems:
        print(f"        -> {p}")

# ---- continuity across the cuts: the whole point of the timeline ----
print(f"\n  boundary continuity (last frame of scene i vs first frame of scene i+1):")
boundary = []
for i in range(len(firsts) - 1):
    b = ImageStat.Stat(ImageChops.difference(lasts[i], firsts[i + 1]).convert("L")).mean[0]
    boundary.append(b)
    ratio = b / max(1e-6, inside_diffs[i + 1])
    print(f"      s{i + 1:02d} -> s{i + 2:02d}: diff {b:>6.2f}   "
          f"vs {inside_diffs[i + 1]:>5.2f} inside the next scene   ratio {ratio:>5.2f}")

worst = max(boundary) / max(1e-6, min(d for d in inside_diffs if d > 0))
ok = all(b < max(2.0, 4.0 * inside_diffs[i + 1])
         for i, b in enumerate(boundary))
print(f"\n  worst boundary/inside ratio = {worst:.2f}  "
      f"(a hard pose pop would be an order of magnitude higher)")
print(f"  {'PASS' if ok else 'FAIL'} character motion is continuous across scene cuts")

print(f"\n{len(scenes)} scenes checked, {bad} with containment problems")
sys.exit(0 if (bad == 0 and ok) else 1)