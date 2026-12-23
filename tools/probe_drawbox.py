"""Isolate which drawbox form this ffmpeg build accepts, over a real concatenated stream."""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
WORK = os.path.join(ROOT, "build_probe")
os.makedirs(WORK, exist_ok=True)

DUR = "4"

VARIANTS = {
    "fixed-width": "drawbox=x=0:y=1070:w=1920:h=10:color=0xE8A838@0.9:thickness=fill",
    "dyn-max-fill": "drawbox=x=0:y=1070:w='max(2,iw*t/4)':h=10:color=0xE8A838@0.9:thickness=fill",
    "dyn-max-tfill": "drawbox=x=0:y=1070:w='max(2,iw*t/4)':h=10:color=0xE8A838@0.9:t=fill",
    "dyn-clamped": ("drawbox=x=0:y=1070:w='iw*max(0.002,min(1,t/4))':h=10:"
                    "color=0xE8A838@0.9:thickness=fill"),
    "dyn-noquotes": "drawbox=x=0:y=1070:w=max(2\\,iw*t/4):h=10:color=0xE8A838@0.9:thickness=fill",
    "static-then-none": "drawbox=x=0:y=1070:w=1:h=10:color=0xE8A838@0.9:thickness=fill",
}

for name, vf in VARIANTS.items():
    out = os.path.join(WORK, f"bar_{name}.mp4")
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "lavfi", "-i", f"color=c=0x101018:s=1920x1080:d={DUR}:r=30",
           "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
           "-pix_fmt", "yuv420p", out]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode == 0 and os.path.exists(out):
        print(f"  OK    {name:<18} ({os.path.getsize(out):,} bytes)")
    else:
        err = (r.stderr or "").strip().splitlines()
        print(f"  FAIL  {name:<18} {err[-1] if err else 'no stderr'}")
