"""Assemble the video, in two passes, with everything driven by one continuous clock.

WHY TWO PASSES. The single-graph version had 56 inputs and ~130 filters live at once. Every
part measured fast alone (a scene chain is ~60 ms/frame; the 88-box progress bar costs
8.7 ms/frame whether it has 88 segments or 14) but the combined graph stalled: 20 minutes
with the output file flat after the first minute. So: one clip per scene, then a final pass.
A wrong scene can now be re-rendered alone.

WHAT MAKES IT ANIMATION RATHER THAN MOTION GRAPHICS:

  * Ken Burns is eased, not linear. The push uses (0.5-0.5*cos(pi*p)), so the camera
    accelerates off the mark and settles into the next scene. Linear zoom reads mechanical.
  * The motif's rotation and float are functions of ABSOLUTE time, so they carry through a
    cut without restarting. Same for the character's drift in the left column.
  * Scenes dissolve into each other instead of cutting. The previous clip's final frame is
    faded out over the first 0.45 s of the next one, so the timeline is continuous while
    every clip keeps its exact audio length - a plain xfade would shorten the video and pull
    the narration out of sync.
  * The character itself is one continuous performance; character.py renders each scene as a
    slice of the same timeline, so frame N continues frame N-1 exactly.

    python compose.py <content.json> <build_dir> <out.mp4> [--force]
"""
import json
import math
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFMPEG = os.path.join(ROOT, "bin", "ffmpeg.exe")
FFPROBE = os.path.join(ROOT, "bin", "ffprobe.exe")

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
FORCE = "--force" in sys.argv

CONTENT = ARGS[0] if len(ARGS) > 0 else os.path.join(ROOT, "content", "sample.json")
BUILD = ARGS[1] if len(ARGS) > 1 else os.path.join(ROOT, "build")
OUT = ARGS[2] if len(ARGS) > 2 else os.path.join(BUILD, "sample.mp4")

FRAMES = os.path.join(BUILD, "frames")
SCENES_DIR = os.path.join(BUILD, "scenes")
FONTS = os.path.join(ROOT, "fonts")
CHAR_ROOT = os.path.join(ROOT, "assets", "char")

W, H = 1920, 1080
FPS = 60
ZOOM = 1.16
XFADE = 0.45
MAX_CAPTION_CHARS = 46
BAR_COLOUR = "0xE8A838"
KEYFRAME = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-ar", "48000",
            "-movflags", "+faststart"]

MOTIF_CX, MOTIF_CY = 1130, 396
MOTIF_W, MOTIF_H = 1500, 820
MOTIF_X, MOTIF_Y = MOTIF_CX - MOTIF_W // 2, MOTIF_CY - MOTIF_H // 2

CHAR_FEET_X, CHAR_FEET_Y = 230, 984
CHAR_X, CHAR_Y = CHAR_FEET_X - 330, CHAR_FEET_Y - 400

SPIN_DEG_PER_S = 9.0
SWAY_DEG = 4.0
STYLE = ("FontName=Vazirmatn,FontSize=24,MarginV=20,Outline=3,Shadow=0,"
         "PrimaryColour=&H00FFFFFF,OutlineColour=&H70000000")


def run(cmd, label):
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"  {label}: FFMPEG FAILED")
        print((r.stderr or "")[-3000:])
        sys.exit(1)
    return time.time() - t0


def duration_ms(path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True).stdout.strip()
    return int(round(float(out) * 1000))


def ts_srt(ms):
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, msec = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{msec:03d}"


def split_sentence(text, limit=MAX_CAPTION_CHARS):
    words = text.split()
    chunks, cur = [], ""
    for w in words:
        candidate = f"{cur} {w}".strip()
        if cur and len(candidate) > limit:
            chunks.append(cur)
            cur = w
        else:
            cur = candidate
    if cur:
        chunks.append(cur)
    return chunks or [text]


def caption_cues(meta, scene_start, scene_len):
    cues = []
    sentences = meta.get("sentences") or []
    if not sentences:
        cues.append({"start": scene_start, "end": scene_start + scene_len,
                     "text": meta.get("text", "")})
        return cues
    for s in sentences:
        text = s["text"].strip()
        if not text:
            continue
        s_start = max(0, s["start_ms"])
        s_end = min(scene_len, s["end_ms"])
        if s_end - s_start < 350:
            s_end = min(scene_len, s_start + 350)
        chunks = split_sentence(text)
        total = sum(len(c) for c in chunks) or 1
        cursor = s_start
        for i, chunk in enumerate(chunks):
            span = (s_end - s_start) * (len(chunk) / total)
            end = s_end if i == len(chunks) - 1 else int(round(cursor + span))
            cues.append({"start": scene_start + int(round(cursor)),
                         "end": scene_start + int(round(end)), "text": chunk})
            cursor += span
    return cues


def ken_burns(index, frames):
    """Eased camera move. (0.5-0.5*cos(pi*p)) has zero velocity at both ends."""
    p = f"(on/{max(1, frames - 1)})"
    ease = f"(0.5-0.5*cos(PI*{p}))"
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    kind = index % 4
    if kind == 0:
        z, x, y = f"1+{ZOOM - 1:.6f}*{ease}", cx, cy
    elif kind == 1:
        z, x, y = f"{ZOOM}-{ZOOM - 1:.6f}*{ease}", cx, cy
    elif kind == 2:
        z, x, y = f"{ZOOM}", f"(iw-iw/zoom)*{ease}", cy
    else:
        z, x, y = f"{ZOOM}", f"(iw-iw/zoom)*(1-{ease})", cy
    return (f"scale=3840:2160,zoompan=z='{z}':x='{x}':y='{y}'"
            f":d=1:s={W}x{H}:fps={FPS},format=yuv420p,setsar=1")


def motif_motion(index, spinning, clock):
    """Absolute time, so the turn does not restart at a cut."""
    kind = spinning["kinds"][index % len(spinning["kinds"])]
    if kind in spinning["spinning"]:
        return f"{math.radians(SPIN_DEG_PER_S):.6f}*{clock}"
    return f"{math.radians(SWAY_DEG):.6f}*sin(0.7*{clock})"


def extract_last(clip, png):
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-sseof", "-0.10", "-i", clip, "-frames:v", "1", "-update", "1", png],
                   check=True, capture_output=True)


def render_scene(i, scene, meta, ms, card, motif, char_pat, start_s, prev_last):
    os.makedirs(SCENES_DIR, exist_ok=True)
    clip = os.path.join(SCENES_DIR, f"{i:02d}_{scene['id']}.mp4")
    last = os.path.join(SCENES_DIR, f"{i:02d}_{scene['id']}_last.png")
    d = ms / 1000.0

    if os.path.exists(clip) and not FORCE:
        if os.path.getmtime(clip) > max(os.path.getmtime(card), os.path.getmtime(motif)):
            if not os.path.exists(last):
                extract_last(clip, last)
            return clip, 0.0

    frames = max(2, int(round(d * FPS)))
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import cards as cards_mod
    spin = {"kinds": cards_mod.MOTIFS, "spinning": cards_mod.SPINNING}

    # absolute clock, so every motion carries across the cut
    clock = f"(t+{start_s:.3f})"
    char_x = f"{CHAR_X:.1f}+22*sin(0.21*{clock})+8*sin(0.47*{clock}+1.1)"
    char_y = f"{CHAR_Y:.1f}+10*sin(0.33*{clock}+0.5)"
    motif_y = f"{MOTIF_Y:.1f}+11*sin(0.85*{clock})"

    graph = [
        f"[0:v]{ken_burns(i, frames)}[card]",
        f"[1:v]format=rgba,rotate=a='{motif_motion(i, spin, clock)}':c=none:ow=iw:oh=ih[mot]",
        f"[card][mot]overlay=x={MOTIF_X}:y='{motif_y}':format=auto[vm]",
        f"[2:v]format=rgba,setsar=1[chr]",
        f"[vm][chr]overlay=x='{char_x}':y='{char_y}':format=auto[vc]",
    ]
    inputs = ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", card,
              "-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", motif,
              "-stream_loop", "-1", "-framerate", str(FPS), "-i", char_pat]

    if prev_last and os.path.exists(prev_last):
        # dissolve in from the previous scene's final frame instead of cutting
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", prev_last]
        graph.append(f"[3:v]format=rgba,fade=t=out:st=0:d={XFADE}:alpha=1[prevf]")
        graph.append("[vc][prevf]overlay=format=auto[vd]")
        vlabel = "vd"
    else:
        vlabel = "vc"

    # The narration input index depends on whether the dissolve frame was added, so the
    # audio label is built from the actual count rather than hard-coded.
    a_idx = 4 if (prev_last and os.path.exists(prev_last)) else 3
    inputs += ["-i", os.path.join(BUILD, f"{scene['id']}.mp3")]
    graph.append(f"[{a_idx}:a]aresample=48000,apad=whole_dur={d:.3f},atrim=0:{d:.3f},"
                 f"asetpts=PTS-STARTPTS[ao]")

    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", ";".join(x for x in graph if x),
           "-map", f"[{vlabel}]", "-map", "[ao]",
           *KEYFRAME, "-t", f"{d:.3f}", clip]
    secs = run(cmd, f"scene {i}")
    extract_last(clip, last)
    return clip, secs


def main():
    with open(CONTENT, encoding="utf-8") as fh:
        data = json.load(fh)
    scenes = data["scenes"]

    # ---------------- pass 1 ----------------
    print(f"pass 1: rendering {len(scenes)} scene clips at {FPS}fps")
    clips, captions, start_ms, prev_last = [], [], 0, None
    for i, scene in enumerate(scenes):
        card = os.path.join(FRAMES, f"{i:02d}_{scene['id']}.png")
        motif = os.path.join(FRAMES, f"{i:02d}_{scene['id']}_motif.png")
        for p in (card, motif):
            if not os.path.exists(p):
                print(f"missing {p} - run tools/cards.py first")
                sys.exit(1)
        char_dir = os.path.join(CHAR_ROOT, f"{i:02d}_{scene['id']}")
        char_pat = os.path.join(char_dir, "char_%04d.png")
        if not os.path.exists(os.path.join(char_dir, "char_0000.png")):
            print(f"missing {char_dir} - run tools/character.py first")
            sys.exit(1)

        meta_path = os.path.join(BUILD, f"{scene['id']}.json")
        meta = {}
        if os.path.exists(meta_path):
            with open(meta_path, encoding="utf-8") as fh:
                meta = json.load(fh)

        ms = duration_ms(os.path.join(BUILD, f"{scene['id']}.mp3"))
        start_s = start_ms / 1000.0
        clip, secs = render_scene(i, scene, meta, ms, card, motif, char_pat,
                                  start_s, prev_last)
        clips.append(clip)
        got = duration_ms(clip)
        captions += caption_cues(meta, start_ms, got)
        start_ms += got
        prev_last = os.path.join(SCENES_DIR, f"{i:02d}_{scene['id']}_last.png")
        print(f"  {scene['id']:<4} {scene.get('character', 'calm'):<8} {got:>6} ms  "
              f"{'cached' if secs == 0 else f'{secs:.1f}s'}")
    total_ms = start_ms
    total_s = total_ms / 1000.0

    # ---------------- pass 2 ----------------
    print(f"\npass 2: concat + captions + bar + fades over {total_s:.1f}s")
    srt = os.path.join(BUILD, "subs.srt")
    with open(srt, "w", encoding="utf-8") as fh:
        for i, c in enumerate(captions, 1):
            fh.write(f"{i}\n{ts_srt(c['start'])} --> {ts_srt(c['end'])}\n{c['text']}\n\n")
    print(f"  {len(captions)} caption cues "
          f"(mean {sum(c['end'] - c['start'] for c in captions) / max(1, len(captions)):.0f} ms)")

    inputs = []
    for clip in clips:
        inputs += ["-i", clip]
    concat_in = "".join(f"[{i}:v][{i}:a]" for i in range(len(clips)))
    filters = [f"{concat_in}concat=n={len(clips)}:v=1:a=1[vc][ac]"]

    segments = max(20, min(120, int(round(total_s / 1.5))))
    step = W / segments
    bar = [
        f"drawbox=x={int(round(k * step))}:y={H - 10}:w={int(round(step)) + 1}:h=10:"
        f"color={BAR_COLOUR}@0.9:thickness=fill:enable='gte(t,{total_s * k / segments:.3f})'"
        for k in range(segments)
    ]
    filters.append(f"[vc]{','.join(bar)}[vbar]")

    subs = srt.replace("\\", "/").replace(":", r"\:")
    fonts = FONTS.replace("\\", "/").replace(":", r"\:")
    filters.append(f"[vbar]subtitles='{subs}':fontsdir='{fonts}':force_style='{STYLE}'[vsub]")
    filters.append(f"[vsub]fade=t=in:st=0:d=0.7,"
                   f"fade=t=out:st={max(0.0, total_s - 0.9):.3f}:d=0.9[vout]")
    filters.append(f"[ac]afade=t=in:st=0:d=0.5,"
                   f"afade=t=out:st={max(0.0, total_s - 1.1):.3f}:d=1.1[af]")

    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", ";".join(filters),
           "-map", "[vout]", "-map", "[af]", *KEYFRAME,
           "-t", f"{total_s:.3f}", OUT]
    secs = run(cmd, "final")
    print(f"  {secs:.1f}s, {segments} bar segments")
    print(f"\nOK -> {OUT} ({os.path.getsize(OUT):,} bytes, {total_s:.2f}s, {FPS}fps)")


if __name__ == "__main__":
    main()