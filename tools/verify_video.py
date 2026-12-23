"""Verify the finished video by measuring it, since this session cannot watch it.

Every claim about the output is checked against pixels or ffprobe, not against the fact that
ffmpeg exited 0:
  * streams and duration
  * a full decode pass, so a broken container cannot pass
  * audio actually contains narration (volumedetect), not silence
  * the Ken Burns move is real - two frames from inside one scene must differ
  * the guide character is present in its column, and drifts - tracked by the centroid of its
    white suit pixels, which nothing else in that column is bright enough to fake
  * the motif layer moves independently of the card
  * captions are visible in the burned-in band
  * the progress bar advances across the runtime
  * the fade in and fade out actually darken the ends

    python verify_video.py <video.mp4>
"""
import json
import os
import re
import subprocess
import sys

from PIL import Image, ImageChops, ImageStat

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
FFPROBE = os.path.join(ROOT, "bin", "ffprobe.exe")
WORK = os.path.join(ROOT, "build_verify")
os.makedirs(WORK, exist_ok=True)

VIDEO = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "earth_stops_fa.mp4")

CAPTION_BAND = (960, 1040)
BAR_ROW = 1075
# zones are (left, upper, right, lower) - PIL's order, so crop() takes them directly
CHAR_ZONE = (58, 555, 448, 1022)     # mirrors compose.py's placement
MOTIF_ZONE = (830, 110, 1430, 700)
fails = []


def note(ok, label, detail):
    print(f"  {'PASS' if ok else 'FAIL'}  {label:<30} {detail}")
    if not ok:
        fails.append(label)


def frame(t):
    png = os.path.join(WORK, f"v_{t}.png")
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(t), "-i", VIDEO, "-frames:v", "1", png], check=True)
    return Image.open(png).convert("RGB")


def crop(img, zone):
    return img.crop(zone)


def bright_in_band(img, band):
    px = img.load()
    n = 0
    for y in range(band[0], min(band[1], img.height)):
        for x in range(0, img.width, 2):
            r, g, b = px[x, y]
            if r > 190 and g > 190 and b > 190:
                n += 1
    return n


def bar_width(img):
    px = img.load()
    n = 0
    for x in range(img.width):
        r, g, b = px[x, BAR_ROW]
        if r > 170 and g > 100 and b < 120:
            n += 1
    return n


def mean_diff(a, b):
    return ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]


def suit_centroid(img):
    """Centre of mass of near-white pixels in the character column."""
    x0, y0, x1, y1 = CHAR_ZONE
    px = img.load()
    sx = sy = n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            r, g, b = px[x, y]
            if r > 200 and g > 210 and b > 215:
                sx += x
                sy += y
                n += 1
    return (sx / n, sy / n, n) if n else (None, None, 0)


def figure_stats(img):
    """Area and centre of mass of the whole figure, thresholded on luminance.

    Counting only the white suit hid the pose changes: arms folded across the chest, or a
    body leaning, mostly trade white pixels for backpack and gold panel. The silhouette is
    suit + pack + dark trim + chest plate, so all of it is counted.
    """
    x0, y0, x1, y1 = CHAR_ZONE
    px = img.load()
    sx = sy = n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b = px[x, y]
            if (r + g + b) / 3 > 90:
                sx += x
                sy += y
                n += 1
    return (sx / n, sy / n, n) if n else (None, None, 0)


def luma(img):
    return ImageStat.Stat(img.convert("L")).mean[0]


print(f"\nvideo: {VIDEO} ({os.path.getsize(VIDEO):,} bytes)\n")

probe = subprocess.run(
    [FFPROBE, "-v", "error", "-show_entries",
     "format=duration,size:stream=index,codec_type,codec_name,width,height,r_frame_rate,"
     "sample_rate,channels", "-of", "json", VIDEO],
    capture_output=True, text=True, check=True).stdout
info = json.loads(probe)
streams = info["streams"]
dur = float(info["format"]["duration"])
v = next((s for s in streams if s["codec_type"] == "video"), None)
a = next((s for s in streams if s["codec_type"] == "audio"), None)
print(f"  duration {dur:.2f}s   streams: " +
      ", ".join(f"{s['codec_type']}/{s['codec_name']}" for s in streams))
note(v is not None and v["width"] == 1920 and v["height"] == 1080, "video 1920x1080",
     f"{v['width']}x{v['height']} @ {v.get('r_frame_rate')}")
note(a is not None and a.get("channels") == 2, "audio stereo",
     f"{a.get('codec_name')} {a.get('sample_rate')}Hz {a.get('channels')}ch")
note(abs(dur - 132.288) < 0.5, "duration matches cue table", f"{dur:.3f}s vs 132.288s")

dec = subprocess.run([FFMPEG, "-v", "error", "-i", VIDEO, "-f", "null", "-"],
                     capture_output=True, text=True, encoding="utf-8", errors="replace")
note(dec.returncode == 0 and not dec.stderr.strip(), "full decode, zero errors",
     (dec.stderr.strip().splitlines()[-1][:70] if dec.stderr.strip() else "clean"))

vol = subprocess.run([FFMPEG, "-hide_banner", "-i", VIDEO, "-af", "volumedetect",
                      "-f", "null", "-"], capture_output=True, text=True,
                     encoding="utf-8", errors="replace").stderr
mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", vol)
peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", vol)
ok = bool(mean) and -35 < float(mean.group(1)) < -10
note(ok, "narration present", f"mean {mean.group(1)} dB, peak {peak.group(1)} dB"
     if mean and peak else "no volumedetect output")

# Ken Burns
md = mean_diff(frame(1.5), frame(9.0))
note(md > 0.8, "card is not a static slide", f"mean diff inside scene 1 = {md:.2f}")
md2 = mean_diff(frame(62.0), frame(70.0))
note(md2 > 0.8, "motion in a later scene", f"mean diff inside scene 7 = {md2:.2f}")

# guide character: present, travelling, and actually acting a different beat per scene
SCENE_MIDS = (5.0, 17.0, 26.0, 37.0, 47.0, 56.0, 66.0, 79.0, 85.0, 92.0, 98.0, 106.0,
              115.0, 126.0)
pose = []
for t in SCENE_MIDS:
    f = frame(t)
    cx, cy, n = suit_centroid(f)
    fx_, fy_, fn = figure_stats(f)
    pose.append((t, cx, cy, n, fx_, fy_, fn))
print("  character per scene (left column):")
for t, cx, cy, n, fx_, fy_, fn in pose:
    print(f"      t={t:>6.1f}s  suit x={cx if cx else -1:>6.1f} y={cy if cy else -1:>6.1f} "
          f"n={n:>5}  |  figure x={fx_ if fx_ else -1:>6.1f} y={fy_ if fy_ else -1:>6.1f} "
          f"area={fn:>6}")
present = all(n > 300 for _, _, _, n, *_ in pose)
note(present, "guide character is present",
     f"min suit pixels across {len(pose)} scenes = {min(n for _, _, _, n, *_ in pose)}")
if present:
    xs = [cx for _, cx, _, _, *_ in pose]
    note(max(xs) - min(xs) > 3.0, "guide character drifts",
         f"centroid x travels {max(xs) - min(xs):.1f}px")
    # A single idle loop pasted into all 14 scenes would give one silhouette area. The acts
    # have genuinely different shapes - leaning, arms folded, arms out, floating - so the
    # figure's area and its centre of mass both have to move between scenes.
    areas = [fn for *_, fn in pose]
    ys = [fy_ for _, _, _, _, _, fy_, _ in pose]
    spread = (max(areas) - min(areas)) / max(1, max(areas))
    yspan = max(ys) - min(ys)
    note(spread > 0.12 and yspan > 15.0, "pose changes between scenes",
         f"silhouette area varies {spread * 100:.0f}% ({min(areas)}..{max(areas)}), "
         f"centre of mass spans {yspan:.1f}px")

# motif layer moves independently of the card
mz = MOTIF_ZONE
ma = mean_diff(crop(frame(40.0), mz), crop(frame(48.0), mz))
cb = mean_diff(crop(frame(40.0), mz), crop(frame(40.5), mz))
note(ma > cb * 1.3, "motif layer moves on its own",
     f"motif-zone diff over 8s = {ma:.2f} vs 0.5s = {cb:.2f}")

cap = bright_in_band(frame(2.0), CAPTION_BAND)
note(cap > 300, "captions rendered", f"{cap} bright samples in y{CAPTION_BAND}")

w = [bar_width(frame(t)) for t in (10, 60, 120)]
note(all(b > a_ for a_, b in zip(w, w[1:])), "progress bar advances",
     f"widths at 10s/60s/120s = {w}")

# fades
l_start, l_a, l_b, l_end = luma(frame(0.05)), luma(frame(1.6)), luma(frame(dur - 2.2)), \
    luma(frame(dur - 0.08))
note(l_start < l_a - 8, "fades in from black", f"luma {l_start:.1f} at 0.05s -> {l_a:.1f} at 1.6s")
note(l_end < l_b - 8, "fades out to black", f"luma {l_b:.1f} at {dur - 2.2:.1f}s -> {l_end:.1f}")

# --- smoothness across the cuts: this is the property the whole animation pass exists for ---
# A hard cut between two busy cards changes 100% of the frame in one frame-step. A dissolve
# changes it gradually. Measuring 0.1s of change either side of every scene boundary and
# comparing it with 0.1s of change mid-scene tells the two apart without watching anything.
bounds = [11.117, 20.837, 31.404, 42.087, 52.487, 60.839, 71.423, 80.159,
          87.626, 93.782, 101.438, 109.121, 119.777]
mids = [5.0, 25.0, 45.0, 65.0, 85.0, 105.0, 125.0]


def step(t):
    return mean_diff(frame(t - 0.05), frame(t + 0.05))


b_steps = [step(t) for t in bounds]
m_steps = [step(t) for t in mids]
b_mean = sum(b_steps) / len(b_steps)
m_mean = sum(m_steps) / len(m_steps)
ratio = b_mean / max(1e-6, m_mean)
note(ratio < 2.5, "no visible step at the cuts",
     f"boundary change {b_mean:.2f} vs mid-scene {m_mean:.2f} (ratio {ratio:.2f}); "
     f"worst boundary {max(b_steps):.2f}")

print(f"\n{len(fails)} failure(s)" + (": " + ", ".join(fails) if fails else " - all checks passed"))
sys.exit(1 if fails else 0)
