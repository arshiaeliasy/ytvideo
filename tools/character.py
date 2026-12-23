"""The character, animated as ONE continuous performance across the whole video.

The previous version rendered twelve independent loops and hard-cut between them at scene
boundaries. That is a mascot being swapped out, not a character acting: the pose popped at
every cut and every loop restarted its own oscillation. It read as motion graphics.

This version is the fix, and it is three separate things:

  1. A KEYFRAME TIMELINE over the entire runtime. Each scene contributes a state; at a scene
     boundary the rig eases from the previous state to the new one over a per-state `enter`
     duration (a quarter of a second when he is thrown, nearly a second when he is calm).
     Between boundaries the pose is continuous, so nothing pops.

  2. OSCILLATION DRIVEN BY GLOBAL TIME, not loop phase. The bob, the lean sway and the arm
     drift are sine terms in absolute seconds at incommensurate frequencies, so the motion
     never visibly repeats and never restarts at a cut.

  3. SECONDARY MOTION. The antenna and the trailing hand are driven by the *lagged
     derivative* of the lean - they are evaluated at t and at t-0.14s and pushed by the
     difference. When the body snaps upright the antenna keeps going for a moment and then
     settles. That overlap is most of what separates animation from a rig being posed.

Scenes are rendered as slices of that one timeline, so frame N of scene 3 continues frame
N-1 of scene 2 exactly.

    python character.py <content.json> <build_dir> [out_root]
"""
import json
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFPROBE = os.path.join(ROOT, "bin", "ffprobe.exe")

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
CONTENT = ARGS[0] if len(ARGS) > 0 else os.path.join(ROOT, "content", "earth_stops.json")
BUILD = ARGS[1] if len(ARGS) > 1 else os.path.join(ROOT, "build_earth")
OUT_ROOT = ARGS[2] if len(ARGS) > 2 else os.path.join(ROOT, "assets", "char")

FPS = 60
LAG = 0.14          # seconds of follow-through on the antenna and hands

W, H = 660, 480
FEET = (330, 400)

EX0, EX1 = 180, 545
EY0, EY1 = 20, 420
SHADOW_HALF = 84

GOLD = (240, 172, 56)
SUIT = (238, 242, 248)
SUIT_DARK = (188, 199, 214)
PACK = (138, 150, 170)
VISOR = (16, 26, 46)
VISOR_EDGE = (70, 92, 128)
BOOT = (86, 96, 114)
ICE = (150, 214, 240)

# Symmetric arm pairs. An arm is (upper-arm angle, elbow bend) in SCREEN space:
# 0 = straight up, 90 = to the right, 180 = straight down, 270 = to the left.
ARM_PAIRS = {
    "down":  ((174, 6), (186, -6)),
    "calm":  ((166, 10), (194, -10)),
    "out":   ((96, 8), (264, -8)),
    "wide":  ((128, 12), (232, -12)),
    "up":    ((38, 10), (322, -10)),
    "guard": ((128, 66), (232, -66)),
    "trail": ((252, 22), (288, -22)),
    "hug":   ((150, -104), (210, 104)),
    "visor": ((34, 74), (190, -8)),
    "wave":  ((44, -40), (188, -8)),
}
UP_LEN, LO_LEN = 42, 42
SHOULDER = 40


def arms_of(name):
    if isinstance(name, str):
        return ARM_PAIRS[name]
    return (ARM_PAIRS[name[0]][0], ARM_PAIRS[name[1]][1])


# A state is a held pose plus its ongoing motion. Numbers are (amplitude, frequency_in_Hz).
# `enter` is how long the rig takes to ease INTO this state from the previous one.
STATES = {
    "wave":    dict(lean=0,   crouch=0.06, arms=("wave", "calm"), lift=0, enter=0.80,
                    bob=(5, 0.30), sway=(1.6, 0.13), shake=0.30, arm=(17, 0.55),
                    effect=None),
    "calm":    dict(lean=0,   crouch=0.00, arms="calm",  lift=0, enter=0.80,
                    bob=(6, 0.30), sway=(2.0, 0.17), shake=0.35, arm=(1.5, 0.40),
                    effect=None),
    "flung":   dict(lean=29,  crouch=0.00, arms="trail", lift=4, enter=0.22,
                    bob=(3, 0.45), sway=(4.5, 0.31), shake=1.60, arm=(6, 0.90),
                    effect="streak"),
    "brace":   dict(lean=26,  crouch=0.55, arms="guard", lift=0, enter=0.40,
                    bob=(2, 0.50), sway=(5.0, 0.42), shake=3.00, arm=(5, 1.10),
                    effect="wind"),
    "surge":   dict(lean=-14, crouch=0.10, arms="up",    lift=2, enter=0.55,
                    bob=(5, 0.35), sway=(3.5, 0.24), shake=0.80, arm=(4, 0.60),
                    effect="water"),
    "quake":   dict(lean=2,   crouch=0.35, arms="out",   lift=0, enter=0.35,
                    bob=(1, 0.60), sway=(3.0, 0.90), shake=4.00, arm=(3, 0.35),
                    effect="crack"),
    "float_a": dict(lean=0,   crouch=0.05, arms="out",   lift=16, enter=0.85,
                    bob=(9, 0.28), sway=(5.5, 0.19), shake=0.20, arm=(3, 0.31),
                    effect=None),
    "float_b": dict(lean=0,   crouch=0.00, arms="wide",  lift=22, enter=0.85,
                    bob=(7, 0.33), sway=(5.5, 0.15), shake=0.20, arm=(3, 0.26),
                    effect=None),
    "float_c": dict(lean=0,   crouch=0.00, arms=("up", "guard"), lift=11, enter=0.85,
                    bob=(11, 0.24), sway=(5.5, 0.21), shake=0.20, arm=(4, 0.29),
                    effect=None),
    "sun":     dict(lean=0,   crouch=0.05, arms=("visor", "down"), lift=0, enter=0.80,
                    bob=(4, 0.30), sway=(1.5, 0.12), shake=0.30, arm=(2, 0.22),
                    effect="rays"),
    "shiver":  dict(lean=-5,  crouch=0.45, arms="hug",   lift=0, enter=0.60,
                    bob=(1, 0.70), sway=(2.0, 1.10), shake=2.20, arm=(4, 1.40),
                    effect="snow"),
    "frozen":  dict(lean=0,   crouch=0.12, arms="hug",   lift=0, enter=0.90,
                    bob=(1.8, 0.22), sway=(2.0, 0.14), shake=0.70, arm=(1.5, 0.18),
                    effect="ice"),
}


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smootherstep(x):
    """Zero velocity and zero acceleration at both ends - no visible snap into a pose."""
    x = clamp01(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def lerp(a, b, w):
    return a + (b - a) * w


def lerp_angle(a, b, w):
    """Shortest way round, so an arm never whips the long way to its next pose."""
    d = ((b - a + 180.0) % 360.0) - 180.0
    return a + d * w


def lerp_arm(a, b, w):
    return (lerp_angle(a[0], b[0], w), lerp(a[1], b[1], w))


def osc(spec, t):
    amp, hz = spec
    return amp * math.sin(2 * math.pi * hz * t)


def pose_at(t, timeline):
    """The pose at absolute time t - one continuous function over the whole video."""
    idx = 0
    for i, seg in enumerate(timeline):
        if t >= seg["start"]:
            idx = i
        else:
            break
    seg = timeline[idx]
    cur = STATES[seg["state"]]

    u = (t - seg["start"]) / max(0.05, cur.get("enter", 0.8))
    w = smootherstep(u)

    if idx == 0 or u >= 1.0:
        base, incoming, outgoing, blend_w = cur, cur, None, 1.0
    else:
        base = STATES[timeline[idx - 1]["state"]]
        incoming, outgoing, blend_w = cur, base, w

    a_in, a_out = arms_of(cur["arms"]), arms_of(base["arms"])
    arm_r = lerp_arm(a_out[0], a_in[0], blend_w)
    arm_l = lerp_arm(a_out[1], a_in[1], blend_w)

    # The oscillations have to be blended as VALUES, not swapped as amplitudes. Swapping the
    # amplitude at the boundary jumps the pose by amp_new*sin(w*t) - amp_old*sin(w*t) in one
    # frame; blending the two evaluated sines keeps the curve continuous because both are
    # continuous in t and the weight goes 0 -> 1. That single change is what removes the pop
    # at every cut.
    def blend_osc(key):
        return lerp(osc(base[key], t), osc(cur[key], t), blend_w)

    lean = lerp(base["lean"], cur["lean"], blend_w) + blend_osc("sway")
    crouch = lerp(base["crouch"], cur["crouch"], blend_w)
    lift = lerp(base["lift"], cur["lift"], blend_w)
    bob = blend_osc("bob")
    arm_osc = blend_osc("arm")

    effects = []
    if incoming.get("effect"):
        effects.append((incoming["effect"], blend_w))
    if outgoing is not None and outgoing.get("effect") and outgoing["effect"] != incoming.get("effect"):
        effects.append((outgoing["effect"], 1.0 - blend_w))

    return {
        "lean": lean,
        "crouch": crouch,
        "lift": lift,
        "bob": bob,
        "shake_amp": lerp(base["shake"], cur["shake"], blend_w),
        "arm_r": (arm_r[0] + arm_osc, arm_r[1]),
        "arm_l": arm_l,
        "effects": effects,
    }


def walk(origin, angle_deg, length):
    a = math.radians(angle_deg)
    return (origin[0] + length * math.sin(a), origin[1] - length * math.cos(a))


def limb(d, p0, p1, width, colour):
    d.line((p0, p1), fill=colour, width=width)
    for p in (p0, p1):
        r = width / 2
        d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=colour)


def draw_figure(p, jitter, follow):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    fx, fy = FEET[0], FEET[1] - p["lift"]
    ox = fx + jitter[0] * p["shake_amp"]
    oy = fy + jitter[1] * p["shake_amp"] + p["bob"]
    lean = p["lean"]

    hip_h = 118 * (1 - 0.30 * p["crouch"])
    hip = (ox, oy - hip_h)
    chest = (ox, oy - hip_h - 74)
    head = (ox, oy - hip_h - 144)
    hr = 46

    d.rounded_rectangle((chest[0] - 74, chest[1] - 8, ox + 74, hip[1] + 16),
                        radius=26, fill=PACK)

    bend = 8 + 30 * p["crouch"]
    for side in (-1, 1):
        ankle = (ox + side * 18, oy)
        vx, vy = ankle[0] - hip[0], ankle[1] - hip[1]
        vlen = math.hypot(vx, vy) or 1
        px, py = -vy / vlen, vx / vlen
        knee = ((hip[0] + ankle[0]) / 2 + px * bend * -side,
                (hip[1] + ankle[1]) / 2 + py * bend * -side)
        limb(d, hip, knee, 30, SUIT_DARK)
        limb(d, knee, ankle, 26, SUIT_DARK)
        d.rounded_rectangle((ankle[0] - 26, ankle[1] - 26, ankle[0] + 26, ankle[1] + 2),
                            radius=12, fill=BOOT)

    d.rounded_rectangle((ox - 58, chest[1] - 6, ox + 58, hip[1] + 6), radius=26, fill=SUIT)
    d.rounded_rectangle((ox - 24, chest[1] + 18, ox + 24, chest[1] + 56), radius=9, fill=GOLD)
    d.rounded_rectangle((ox - 20, chest[1] + 64, ox + 20, chest[1] + 76), radius=6,
                        fill=SUIT_DARK)

    for side, arm, lag in ((1, p["arm_r"], follow["hand"]), (-1, p["arm_l"], 0.0)):
        sh = (ox + side * SHOULDER, chest[1] + 8)
        u = arm[0] - lean + lag
        elbow = walk(sh, u, UP_LEN)
        hand = walk(elbow, u + arm[1] + lag * 1.5, LO_LEN)
        limb(d, sh, elbow, 24, SUIT)
        limb(d, elbow, hand, 21, SUIT)
        d.ellipse((hand[0] - 12, hand[1] - 12, hand[0] + 12, hand[1] + 12), fill=SUIT_DARK)

    d.ellipse((head[0] - hr, head[1] - hr, head[0] + hr, head[1] + hr), fill=SUIT)
    d.ellipse((head[0] - hr + 6, head[1] - hr + 6, head[0] + hr - 6, head[1] + hr - 6),
              outline=SUIT_DARK, width=4)
    vr = 33
    d.ellipse((head[0] - vr, head[1] - vr + 4, head[0] + vr, head[1] + vr + 4), fill=VISOR)
    d.ellipse((head[0] - vr, head[1] - vr + 4, head[0] + vr, head[1] + vr + 4),
              outline=VISOR_EDGE, width=4)
    d.ellipse((head[0] - 20, head[1] - 14, head[0] - 4, head[1] + 6),
              fill=(120, 168, 214, 165))

    # antenna, swung by the follow-through term
    tip = (head[0] + 26 + follow["antenna"] * 1.8, head[1] - hr - 22 - abs(follow["antenna"]))
    d.line((head[0] + 20, head[1] - hr + 8, tip[0], tip[1]), fill=SUIT_DARK, width=6)
    d.ellipse((tip[0] - 6, tip[1] - 6, tip[0] + 6, tip[1] + 6), fill=GOLD)

    return img


def draw_shadow(img, lift):
    """Fades and shrinks with height instead of switching off at a threshold.

    The earlier version drew the shadow only while lift <= 0.5, so leaving the ground popped
    the silhouette: an 88-alpha ellipse 168px wide vanishing between two frames. Blending the
    shadow with height removes that, and reads as the character actually rising.
    """
    k = max(0.0, 1.0 - lift / 26.0)
    if k <= 0.02:
        return
    d = ImageDraw.Draw(img, "RGBA")
    fx, fy = FEET
    half = SHADOW_HALF * (0.55 + 0.45 * k)
    d.ellipse((fx - half, fy - 12 * k, fx + half, fy + 12 * k),
              fill=(0, 0, 0, int(88 * k)))


def draw_effect(img, kind, t, alpha):
    if alpha <= 0.02:
        return
    d = ImageDraw.Draw(img, "RGBA")
    fx, fy = FEET
    A = lambda base: tuple(list(base[:3]) + [int(base[3] * alpha)]) if len(base) == 4 else base

    if kind == "streak":
        for i in range(7):
            y = fy - 40 - i * 46 + 14 * math.sin(t * 2.1 + i)
            ln = 120 + 90 * ((i * 7 + int(t * 6)) % 5) / 4
            x1 = fx - 60 - 30 * math.sin(t + i)
            x0 = max(EX0, x1 - ln)
            if y < EY0 or y > EY1 or x0 >= EX1:
                continue
            d.line((x0, y, min(EX1, x1), y), fill=A((240, 200, 130, 150)), width=6)
    elif kind == "wind":
        span = EX1 - EX0
        for i in range(12):
            y = EY0 + 24 + i * 32 + 9 * math.sin(t * 3.1 + i * 0.8)
            side = 1 if i % 2 == 0 else -1
            x0 = EX0 + ((t * 70 * side + i * 57) % span)
            ln = 90 + 70 * math.sin(i * 2.1)
            lo, hi = min(x0, x0 + ln), max(x0, x0 + ln)
            a, b = max(EX0, lo), min(EX1, hi)
            if b - a < 12 or y < EY0 or y > EY1:
                continue
            d.line((a, y, b, y), fill=A((190, 210, 240, 120)), width=5)
    elif kind == "water":
        for k, (off, amp, wd, alpha0) in enumerate([(0, 12, 8, 200), (26, 9, 6, 130)]):
            pts = [(x, min(EY1, fy - 6 + off + amp * math.sin(x / 60.0 + t * 2 + k)))
                   for x in range(EX0, EX1 + 1, 12)]
            d.line(pts, fill=A((96, 170, 232, alpha0)), width=wd, joint="curve")
    elif kind == "crack":
        for k in range(3):
            x = fx - 130 + k * 150
            pts = [(x, fy), (x + 26, fy - 30), (x - 18, fy - 52),
                   (x + 30, fy - 66 - 10 * math.sin(t * 4 + k))]
            d.line(pts, fill=A((236, 96, 72, 190)), width=7, joint="curve")
    elif kind == "rays":
        cx, cy = fx, fy - 300
        for i in range(12):
            a = math.radians(i * 30 + t * 40)
            x0, y0 = cx + 150 * math.cos(a), cy + 150 * math.sin(a)
            x1, y1 = cx + 250 * math.cos(a), cy + 250 * math.sin(a)
            if not (EX0 <= x0 <= EX1 and EY0 <= y0 <= EY1):
                continue
            if not (EX0 <= x1 <= EX1 and EY0 <= y1 <= EY1):
                continue
            d.line((x0, y0, x1, y1), fill=A((240, 196, 92, 130)), width=6)
    elif kind == "snow":
        for i in range(46):
            r = 3 + (i % 3)
            x = EX0 + r + (i * 97 + t * 60) % (EX1 - EX0 - 2 * r)
            y = EY0 + r + (i * 53 + t * 210) % (EY1 - EY0 - 2 * r)
            d.ellipse((x - r, y - r, x + r, y + r), fill=A((226, 240, 255, 190)))
    elif kind == "ice":
        for k in range(7):
            x = fx - 140 + k * 52
            hgt = 26 + 20 * math.sin(k * 1.7 + t)
            d.polygon([(x, fy + 12), (x + 13, fy + 12 - hgt), (x + 26, fy + 12)],
                      fill=A(ICE + (255,)))
        for k in range(4):
            x = fx - 120 + k * 80
            d.line((x, fy - 4, x + 16, fy - 34), fill=A((200, 236, 252, 200)), width=5)
            d.line((x + 16, fy - 34, x + 6, fy - 52), fill=A((200, 236, 252, 200)), width=5)


def frame_at(t, timeline):
    p = pose_at(t, timeline)
    prev = pose_at(max(0.0, t - LAG), timeline)
    vel = p["lean"] - prev["lean"]
    follow = {"antenna": -vel * 1.6, "hand": -vel * 0.9}
    # deterministic, non-repeating jitter for the shakes
    jitter = (math.sin(t * 27.3 + 1.1) + 0.5 * math.sin(t * 41.7),
              math.sin(t * 31.9 + 2.3) + 0.5 * math.sin(t * 47.1))

    img = draw_figure(p, jitter, follow)
    if abs(p["lean"]) > 0.05:
        img = img.rotate(-p["lean"], center=(FEET[0], FEET[1] - p["lift"]),
                         resample=Image.BICUBIC)
    for kind, alpha in p["effects"]:
        draw_effect(img, kind, t, alpha)
    draw_shadow(img, p["lift"])
    return img


def duration_ms(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True,
                         check=True).stdout.strip()
    return float(out)


def main():
    with open(CONTENT, encoding="utf-8") as fh:
        scenes = json.load(fh)["scenes"]

    timeline, start = [], 0.0
    for sc in scenes:
        d = duration_ms(os.path.join(BUILD, f"{sc['id']}.mp3"))
        timeline.append({"start": start, "len": d, "state": sc.get("character", "calm")})
        start += d
    total = start

    print(f"timeline: {len(timeline)} scenes, {total:.2f}s, {FPS}fps, "
          f"{int(round(total * FPS))} frames total")
    for i, (sc, seg) in enumerate(zip(scenes, timeline)):
        print(f"  {sc['id']:<4} {seg['start']:>7.2f}s  +{seg['len']:>5.2f}s  "
              f"{seg['state']:<8} enter {STATES[seg['state']].get('enter', 0.8)}s")

    os.makedirs(OUT_ROOT, exist_ok=True)
    grand = 0
    k_start = 0
    for i, (sc, seg) in enumerate(zip(scenes, timeline)):
        out_dir = os.path.join(OUT_ROOT, f"{i:02d}_{sc['id']}")
        os.makedirs(out_dir, exist_ok=True)
        for old in os.listdir(out_dir):
            if old.startswith("char_"):
                os.remove(os.path.join(out_dir, old))
        # Frames are indexed on the GLOBAL 60fps clock, not per scene. Rounding each scene's
        # own length to whole frames left a sub-frame gap between neighbours, so the last
        # frame of scene i and the first of scene i+1 were up to 1.6 frames apart - which
        # showed up as a small jump exactly at the cut. Tiling globally makes them adjacent.
        # The extra trailing frame guarantees the sequence outlasts its clip, so
        # -stream_loop never has to wrap and repeat a frame mid-scene.
        k_end = int(round((seg["start"] + seg["len"]) * FPS))
        n = k_end - k_start + 1
        size = 0
        for j in range(n):
            t = (k_start + j) / FPS
            path = os.path.join(out_dir, f"char_{j:04d}.png")
            frame_at(t, timeline).save(path, "PNG")
            size += os.path.getsize(path)
        grand += size
        print(f"  rendered {sc['id']:<4} frames {k_start}..{k_start + n - 1} "
              f"({n})  {size / 1024:>7.0f} KB")
        k_start = k_end

    print(f"\n{grand / 1024 / 1024:.1f} MB of frames in {OUT_ROOT}")


if __name__ == "__main__":
    main()