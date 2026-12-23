"""Does drawbox's timeline `enable` option see `t` even though `w` does not?

If it does, a stepped bar is buildable: N fixed-geometry boxes, each switched on at its own
timestamp. Fixed w/h is what this build accepts, and `enable` is evaluated by the filter
framework rather than by the drawbox expression parser.
"""
import os
import subprocess
import sys

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
WORK = os.path.join(ROOT, "build_probe")
os.makedirs(WORK, exist_ok=True)

DUR = "6"


def widths(mp4, stamps):
    out = []
    for t in stamps:
        png = os.path.join(WORK, "_e.png")
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", str(t), "-i", mp4, "-frames:v", "1", png], check=True)
        im = Image.open(png).convert("RGB")
        px = im.load()
        n = 0
        for x in range(im.width):
            rr, gg, bb = px[x, 1075]
            if rr > 170 and gg > 100 and bb < 120:
                n += 1
        out.append(n)
    return out


def render(name, vf):
    out = os.path.join(WORK, f"en_{name}.mp4")
    r = subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", f"color=c=0x101018:s=1920x1080:d={DUR}:r=30",
         "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
         "-pix_fmt", "yuv420p", out],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"  FAIL  {name}: {(r.stderr or '').strip().splitlines()[-1][:130]}")
        return
    stamps = (0.5, 2.0, 3.5, 5.5)
    print(f"  OK    {name}: widths at {stamps} = {widths(out, stamps)}")


BASE = "color=0xE8A838@0.9:thickness=fill"

# 12 fixed-width steps of 160px, each enabled from its own timestamp on.
steps = [f"drawbox=x={k * 160}:y=1070:w=160:h=10:{BASE}:enable='gte(t,{k * 0.5})'"
         for k in range(12)]

render("enable-single-late", f"drawbox=x=0:y=1070:w=1920:h=10:{BASE}:enable='gt(t,3)'")
render("enable-stepped", ",".join(steps))
