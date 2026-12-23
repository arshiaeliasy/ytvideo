"""Find a drawbox expression that this ffmpeg build actually evaluates per frame.

The obvious `t/6` form renders a full-width bar at every timestamp, so `t` is not usable
here - it collides with drawbox's own `t` (thickness) option. This tests alternatives and
grades each one on measured bar width, not on whether the command exited 0.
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

DUR, RATE = 6, 30
STAMPS = (0.5, 2.0, 3.5, 5.5)

CANDIDATES = {
    "t-var": "iw*max(0.002,min(1,t/6))",
    "n-var": "iw*max(0.002,min(1,n/180))",
    "n-plus": "iw*(0.002+0.998*n/180)",
    "t-noclamp": "iw*t/6",
    "n-noclamp": "iw*n/180",
    "in_w-t": "in_w*max(0.002,min(1,t/6))",
}


def bar_width(mp4, t):
    png = os.path.join(WORK, "_w.png")
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(t), "-i", mp4, "-frames:v", "1", png], check=True)
    im = Image.open(png).convert("RGB")
    px = im.load()
    n = 0
    for x in range(im.width):
        rr, gg, bb = px[x, 1075]
        if rr > 170 and gg > 100 and bb < 120:
            n += 1
    return n


for name, expr in CANDIDATES.items():
    out = os.path.join(WORK, f"cand_{name}.mp4")
    vf = (f"drawbox=x=0:y=1070:w='{expr}':h=10:"
          f"color=0xE8A838@0.9:thickness=fill")
    r = subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", f"color=c=0x101018:s=1920x1080:d={DUR}:r={RATE}",
         "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
         "-pix_fmt", "yuv420p", out],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"  FAIL  {name:<12} {expr}\n        {(r.stderr or '').strip().splitlines()[-1][:120]}")
        continue
    widths = [bar_width(out, t) for t in STAMPS]
    growing = all(b > a for a, b in zip(widths, widths[1:]))
    tag = "ANIMATES" if growing else ("STATIC" if len(set(widths)) == 1 else "PARTIAL")
    print(f"  {tag:<9} {name:<12} {expr}")
    print(f"            widths at {STAMPS} = {widths}")
