"""Can overlay and rotate see a real timestamp? Test before building anything on them.

drawbox's w expression silently ignored `t` in this build, which cost a render. So the two
filters the motion upgrade depends on get probed first:

  * overlay x/y as a function of t  -> the character and motif must actually move
  * rotate a as a function of t     -> the motif must actually turn

Both are measured by rendering and looking at where the pixels ended up, not by reading
the exit code.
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

# a 200x200 opaque red square on transparent, so its position is unambiguous
SQ = os.path.join(WORK, "sq.png")
im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
for y in range(200):
    for x in range(200):
        im.putpixel((x, y), (255, 40, 40, 255))
im.save(SQ)

DUR = "6"


def render(name, vf):
    out = os.path.join(WORK, f"mo_{name}.mp4")
    r = subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", f"color=c=0x000000:s=800x400:d={DUR}:r=30",
         "-loop", "1", "-framerate", "30", "-t", DUR, "-i", SQ,
         "-filter_complex", f"[0:v][1:v]{vf}[o]", "-map", "[o]",
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
         "-pix_fmt", "yuv420p", out],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"  FAIL  {name}: {(r.stderr or '').strip().splitlines()[-1][:140]}")
        return None
    return out


def red_box(mp4, t):
    png = os.path.join(WORK, "_m.png")
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(t), "-i", mp4, "-frames:v", "1", png], check=True)
    img = Image.open(png).convert("RGB")
    px = img.load()
    minx, miny, maxx, maxy, n = img.width, img.height, -1, -1, 0
    for y in range(img.height):
        for x in range(img.width):
            r, g, b = px[x, y]
            if r > 120 and g < 90 and b < 90:
                n += 1
                minx = min(minx, x); maxx = max(maxx, x)
                miny = min(miny, y); maxy = max(maxy, y)
    return (minx, miny, maxx, maxy, n)


CASES = {
    "overlay-static": "overlay=x=50:y=100",
    "overlay-t": "overlay=x='50+t*60':y=100",
    "overlay-t-y": "overlay=x=50:y='40+30*sin(t)'",
    "rotate-static": "overlay=x=300:y=100,rotate=a=0:c=none:ow=iw:oh=ih",
    "rotate-t": "overlay=x=300:y=100,rotate=a='0.5*t':c=none:ow=iw:oh=ih",
}

for name, vf in CASES.items():
    out = render(name, vf)
    if not out:
        continue
    boxes = [red_box(out, t) for t in (0.5, 2.0, 4.0, 5.5)]
    xs = [b[0] for b in boxes]
    ys = [b[1] for b in boxes]
    areas = [b[4] for b in boxes]
    moved_x = len(set(xs)) > 1
    moved_y = len(set(ys)) > 1
    turning = len(set(areas)) > 1
    print(f"  {name:<15} x={xs} y={ys}")
    print(f"  {'':<15} red-pixel area (rotation proxy) = {areas}"
          f"   dx={'yes' if moved_x else 'no'} dy={'yes' if moved_y else 'no'} "
          f"rot={'yes' if turning else 'no'}")
