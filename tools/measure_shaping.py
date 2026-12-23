"""Measure rendered text width with and without ffmpeg's shaping.

Correctly joined Persian is narrower than the same letters drawn as isolated
forms, so the two widths differ when shaping is actually active.
"""
import os
import subprocess
import sys

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FFMPEG = r"~\Desktop\ytvideo\bin\ffmpeg.exe"
OUT = r"~\Desktop\ytvideo\build\probe"
FONT = "C\\:/Windows/Fonts/tahoma.ttf"
TEXT = "یک کوزه سفالی دو هزار ساله"


def render(name: str, shaping: int) -> str:
    path = os.path.join(OUT, f"{name}.png")
    vf = (
        f"drawtext=fontfile='{FONT}':text='{TEXT}':fontsize=58:fontcolor=0xF0F0F0:"
        f"x=10:y=60:text_shaping={shaping}"
    )
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
         "-i", "color=c=0x0A0C12:s=1200x200", "-vf", vf, "-frames:v", "1", path],
        check=True,
    )
    return path


def text_bbox(path: str):
    img = Image.open(path).convert("L")
    # anything brighter than the background is text
    mask = img.point(lambda v: 255 if v > 60 else 0)
    return mask.getbbox()


for name, shaping in (("shape_on", 1), ("shape_off", 0)):
    p = render(name, shaping)
    box = text_bbox(p)
    width = (box[2] - box[0]) if box else 0
    print(f"{name}: bbox={box} width={width}px")
