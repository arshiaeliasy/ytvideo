"""Time each part of the compose filtergraph separately, so the slow one can be fixed.

The full graph stalled (20 minutes, output flat after the first minute). Guessing which of
the ~130 filters is responsible is how you waste another hour, so this renders a short slice
of each system on its own and reports seconds per output frame.

    python probe_speed.py [seconds]
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
BUILD = os.path.join(ROOT, "build_earth", "frames")
ACTS = os.path.join(ROOT, "assets", "acts")
WORK = os.path.join(ROOT, "build_probe")
os.makedirs(WORK, exist_ok=True)

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
FPS = 30
W, H = 1920, 1080
BAR_COLOUR = "0xE8A838"


def bar_filters(n_segments, total_s):
    step = W / n_segments
    return ",".join(
        f"drawbox=x={int(round(k * step))}:y={H - 10}:w={int(round(step)) + 1}:h=10:"
        f"color={BAR_COLOUR}@0.9:thickness=fill:enable='gte(t,{total_s * k / n_segments:.3f})'"
        for k in range(n_segments)
    )


CARD = os.path.join(BUILD, "02_s03.png")
MOTIF = os.path.join(BUILD, "02_s03_motif.png")
CHAR = os.path.join(ACTS, "flung", "char_%03d.png")


def run(name, inputs, graph, extra=None):
    out = os.path.join(WORK, f"speed_{name}.mp4")
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", graph, "-map", "[out]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-t", f"{SECONDS}", out]
    if extra:
        cmd = cmd[:-1] + extra + cmd[-1:]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    frames = SECONDS * FPS
    if r.returncode != 0:
        print(f"  {name:<28} FAILED  {(r.stderr or '').strip().splitlines()[-1][:110]}")
        return None
    print(f"  {name:<28} {dt:>7.1f}s   {dt / frames * 1000:>7.1f} ms/frame")
    return dt


card_in = ["-loop", "1", "-framerate", str(FPS), "-t", f"{SECONDS}", "-i", CARD]
motif_in = ["-loop", "1", "-framerate", str(FPS), "-t", f"{SECONDS}", "-i", MOTIF]
char_in = ["-stream_loop", "-1", "-framerate", str(FPS), "-i", CHAR]
char_once = ["-framerate", str(FPS), "-i", CHAR]

print(f"\n{SECONDS}s slices at {W}x{H} / {FPS}fps -> ms per output frame\n")

run("card only (zoompan)",
    card_in,
    f"[0:v]scale=3840:2160,zoompan=z='min(1+0.00085*on,1.16)':x='iw/2-(iw/zoom/2)':"
    f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p,setsar=1[out]")

run("card + rotate motif",
    card_in + motif_in,
    f"[0:v]scale=3840:2160,zoompan=z='min(1+0.00085*on,1.16)':x='iw/2-(iw/zoom/2)':"
    f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p,setsar=1[c];"
    f"[1:v]format=rgba,rotate=a='0.2*t':c=none:ow=iw:oh=ih[m];"
    f"[c][m]overlay=x=380:y=-14:format=auto[out]")

run("... + stream_loop char",
    card_in + motif_in + char_in,
    f"[0:v]scale=3840:2160,zoompan=z='min(1+0.00085*on,1.16)':x='iw/2-(iw/zoom/2)':"
    f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p,setsar=1[c];"
    f"[1:v]format=rgba,rotate=a='0.2*t':c=none:ow=iw:oh=ih[m];"
    f"[c][m]overlay=x=380:y=-14:format=auto[vm];"
    f"[2:v]format=rgba,setsar=1[ch];"
    f"[vm][ch]overlay=x='-110+13*sin(t*0.4)':y='590+7*sin(t*0.61)':format=auto[out]")

run("... char without stream_loop",
    card_in + motif_in + char_once,
    f"[0:v]scale=3840:2160,zoompan=z='min(1+0.00085*on,1.16)':x='iw/2-(iw/zoom/2)':"
    f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p,setsar=1[c];"
    f"[1:v]format=rgba,rotate=a='0.2*t':c=none:ow=iw:oh=ih[m];"
    f"[c][m]overlay=x=380:y=-14:format=auto[vm];"
    f"[2:v]format=rgba,setsar=1[ch];"
    f"[vm][ch]overlay=x='-110+13*sin(t*0.4)':y='590+7*sin(t*0.61)':format=auto[out]")

run("bar staircase only (88)",
    ["-f", "lavfi", "-i", f"color=c=0x101018:s={W}x{H}:d={SECONDS}:r={FPS}"],
    f"[0:v]{bar_filters(88, 132.0)}[out]")

run("bar staircase only (14)",
    ["-f", "lavfi", "-i", f"color=c=0x101018:s={W}x{H}:d={SECONDS}:r={FPS}"],
    f"[0:v]{bar_filters(14, 132.0)}[out]")

print()
