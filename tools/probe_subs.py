"""Measure what the subtitles filter actually renders.

The model running this session has no image input, so "does the caption look right" cannot
be answered by looking. It can be answered by counting pixels: render white captions on a
black frame, pull one frame out, and read the bounding box of the bright pixels. That gives
font size and baseline position in real pixels, which is what the ASS PlayRes scaling hides.
"""
import os
import subprocess
import sys

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
FONTS = os.path.join(ROOT, "fonts")
WORK = os.path.join(ROOT, "build_probe")
os.makedirs(WORK, exist_ok=True)

SRT = os.path.join(WORK, "probe.srt")
with open(SRT, "w", encoding="utf-8") as fh:
    fh.write("1\n00:00:00,000 --> 00:00:02,000\n"
             "زمین زیر پای تو با ۱۶۷۰ کیلومتر بر ساعت می‌چرخد\n\n")

STYLES = [
    None,
    "FontName=Vazirmatn,FontSize=16",
    "FontName=Vazirmatn,FontSize=20",
    "FontName=Vazirmatn,FontSize=26",
    "FontName=Vazirmatn,FontSize=20,MarginV=26",
    "FontName=Vazirmatn,FontSize=20,MarginV=26,Outline=3,Shadow=0",
]


def measure(style):
    png = os.path.join(WORK, "frame.png")
    subs = SRT.replace("\\", "/").replace(":", r"\:")
    fonts = FONTS.replace("\\", "/").replace(":", r"\:")
    vf = f"subtitles='{subs}':fontsdir='{fonts}'"
    if style:
        vf += f":force_style='{style}'"
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-i", "color=c=black:s=1920x1080:d=1",
           "-vf", vf, "-frames:v", "1", png]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return style, "FFMPEG FAILED: " + r.stderr.strip()[-300:]
    im = Image.open(png).convert("L")
    w, h = im.size
    px = im.load()
    minx, miny, maxx, maxy = w, h, -1, -1
    count = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if px[x, y] > 110:
                count += 1
                minx = min(minx, x); maxx = max(maxx, x)
                miny = min(miny, y); maxy = max(maxy, y)
    if maxx < 0:
        return style, "NO BRIGHT PIXELS (caption rendered nothing)"
    return style, (f"box x{minx}-{maxx} (w={maxx - minx + 1}) y{miny}-{maxy} "
                   f"(h={maxy - miny + 1}) | bottom margin = {h - maxy - 1}px | "
                   f"bright px = {count * 4}")


for s in STYLES:
    name, out = measure(s)
    print(f"\n  style: {name}\n    {out}")
