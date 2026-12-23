"""Decide whether ffmpeg's text_shaping really joins Persian letters.

Test 1: render a word ending in a joining letter with shaping on and off.
        If shaping works, the final-form glyph is narrower than the isolated one.
Test 2: render one text left-to-right and right-aligned in a wide canvas.
        The ink must sit on the right side when the layout is RTL-correct.
"""
import os
import subprocess
import sys

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FF = r"~\Desktop\ytvideo\bin\ffmpeg.exe"
OUT = r"~\Desktop\ytvideo\build\probe"
FONT = "C\\:/Windows/Fonts/tahoma.ttf"
os.makedirs(OUT, exist_ok=True)


def run(name: str, text: str, extra: str = "") -> str:
    path = os.path.join(OUT, name + ".png")
    vf = f"drawtext=fontfile='{FONT}':text='{text}':fontsize=90:fontcolor=white:x=0:y=0{extra}"
    subprocess.run(
        [FF, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
         "-i", "color=c=black:s=600x160", "-vf", vf, "-frames:v", "1", path],
        check=True,
    )
    return path


def ink(path: str):
    img = Image.open(path).convert("L")
    mask = img.point(lambda v: 255 if v > 60 else 0)
    return mask.getbbox()


# Test 1: the word "باره" - the final heh joins to the preceding reh.
for shaping in (1, 0):
    p = run(f"join_{shaping}", "باره", f":text_shaping={shaping}")
    box = ink(p)
    w = box[2] - box[0] if box else 0
    print(f"join shaping={shaping}: width={w}px bbox={box}")

# Test 2: does it start from the right edge or the left edge of the same ink box?
p = run("order", "سلام", ":text_shaping=1")
print("order bbox:", ink(p))
