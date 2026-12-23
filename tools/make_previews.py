"""Make the animation reviewable without a video player.

  char_flow.gif    - the character alone, uncut, across the moment the world stops (18s-33s).
                     This is the direct evidence for "is it smooth": one continuous
                     performance, no pose swaps, follow-through on the antenna.
  video_dissolve.gif - three seconds of the actual video straddling a scene boundary, so the
                     dissolve and the eased camera can be seen rather than measured.

    python make_previews.py <video.mp4>
"""
import importlib.util
import json
import os
import subprocess
import sys

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
FFPROBE = os.path.join(ROOT, "bin", "ffprobe.exe")
CHAR_ROOT = os.path.join(ROOT, "assets", "char")
OUT_DIR = os.path.join(ROOT, "preview")
os.makedirs(OUT_DIR, exist_ok=True)

CONTENT = os.path.join(ROOT, "content", "earth_stops.json")
BUILD = os.path.join(ROOT, "build_earth")
VIDEO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "earth_stops_fa.mp4")

FPS = 60
BG = (9, 12, 21)


def build_index():
    """Global frame index -> (scene directory, local frame number)."""
    with open(CONTENT, encoding="utf-8") as fh:
        scenes = json.load(fh)["scenes"]
    spans, start = [], 0.0
    for i, sc in enumerate(scenes):
        d = float(subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
             os.path.join(BUILD, f"{sc['id']}.mp3")],
            capture_output=True, text=True, check=True).stdout.strip())
        spans.append((start, start + d, os.path.join(CHAR_ROOT, f"{i:02d}_{sc['id']}")))
        start += d
    return spans


def char_flow(t0, t1, fps_out, name):
    spans = build_index()
    frames = []
    k = int(t0 * FPS)
    k_end = int(t1 * FPS)
    while k <= k_end:
        t = k / FPS
        pick = None
        for a, b, d in spans:
            if a <= t < b:
                pick = (d, k - int(round(a * FPS)))
                break
        if pick is None:
            k += FPS // fps_out
            continue
        d, local = pick
        path = os.path.join(d, f"char_{local:04d}.png")
        if not os.path.exists(path):
            k += FPS // fps_out
            continue
        src = Image.open(path).convert("RGBA")
        bg = Image.new("RGB", src.size, BG)
        bg.paste(src, (0, 0), src)
        frames.append(bg.resize((src.width // 2, src.height // 2), Image.LANCZOS))
        k += FPS // fps_out

    out = os.path.join(OUT_DIR, name)
    frames[0].save(out, save_all=True, append_images=frames[1:],
                   duration=int(1000 / fps_out), loop=0, optimize=True)
    print(f"OK -> {out} ({os.path.getsize(out):,} bytes, {len(frames)} frames "
          f"covering {t0}s..{t1}s)")


def video_slice(t0, secs, name):
    out = os.path.join(OUT_DIR, name)
    vf = ("fps=14,scale=720:-1:flags=lanczos,split[a][b];"
          "[a]palettegen=max_colors=160[p];[b][p]paletteuse=dither=bayer")
    r = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", str(t0), "-t", str(secs), "-i", VIDEO, "-vf", vf, out],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"{name} failed:", r.stderr.strip()[-400:])
        return
    print(f"OK -> {out} ({os.path.getsize(out):,} bytes, {secs}s from {t0}s)")


char_flow(18.0, 33.0, 20, "char_flow.gif")
video_slice(9.8, 3.2, "video_dissolve.gif")