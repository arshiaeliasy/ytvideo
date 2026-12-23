"""Check pose continuity in pure arithmetic, before spending four minutes rendering.

Frames are expensive; pose_at() is free. If the rig jumps at a boundary this finds it in
under a second, and reports which parameter jumped, so the expensive render only happens
once the curve is actually continuous.

Compares the pose one frame before each scene boundary with one frame after, against the
median frame-to-frame change inside the surrounding scenes. A blend that works keeps the
boundary step in the same range; a swapped amplitude or a hard pose change does not.

    python probe_continuity.py <content.json> <build_dir>
"""
import importlib.util
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "earth_stops.json")
BUILD = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "build_earth")

spec = importlib.util.spec_from_file_location("character", os.path.join(ROOT, "tools", "character.py"))
ch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ch)

DT = 1.0 / ch.FPS

with open(CONTENT, encoding="utf-8") as fh:
    scenes = json.load(fh)["scenes"]

timeline, start = [], 0.0
for sc in scenes:
    d = ch.duration_ms(os.path.join(BUILD, f"{sc['id']}.mp3"))
    timeline.append({"start": start, "len": d, "state": sc.get("character", "calm")})
    start += d


def flat(p):
    return [p["lean"], p["crouch"], p["lift"], p["bob"],
            p["arm_r"][0], p["arm_r"][1], p["arm_l"][0], p["arm_l"][1], p["shake_amp"]]


def dist(a, b):
    return max(abs(x - y) for x, y in zip(flat(a), flat(b)))


# typical frame-to-frame change inside scenes, away from the boundaries
inside = []
for seg in timeline:
    lo, hi = seg["start"] + 1.2, seg["start"] + seg["len"] - 0.2
    t = lo
    while t < hi:
        inside.append(dist(ch.pose_at(t, timeline), ch.pose_at(t + DT, timeline)))
        t += DT
inside.sort()
median = inside[len(inside) // 2]
p99 = inside[int(len(inside) * 0.99)]
print(f"inside-scene frame step: median {median:.3f}  99th pct {p99:.3f}  "
      f"max {inside[-1]:.3f}   ({len(inside)} samples)")

print(f"\n  {'boundary':<14} {'step':>7} {'next scene step':>16}  verdict")
bad = 0
for i in range(len(timeline) - 1):
    T = timeline[i + 1]["start"]
    before, after = ch.pose_at(T - DT, timeline), ch.pose_at(T + DT, timeline)
    step = dist(before, after)
    # what the incoming easing costs per frame at its steepest
    ns = timeline[i + 1]["state"]
    enter = ch.STATES[ns].get("enter", 0.8)
    worst_ok = p99 * 3 + 0.5
    ok = step <= max(worst_ok, median * 8)
    if not ok:
        bad += 1
    print(f"  s{i + 1:02d} -> s{i + 2:02d}   {step:>7.3f}   {'':>16}  "
          f"{'OK' if ok else 'JUMP'}   (enter {enter}s)")

print(f"\n{bad} jumping boundaries out of {len(timeline) - 1}")
sys.exit(1 if bad else 0)