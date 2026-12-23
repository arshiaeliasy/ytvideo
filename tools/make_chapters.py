"""Emit YouTube chapters from the real cue table and validate them against YouTube's rules.

Chapters are derived from the same mp3 durations compose.py uses, so a chapter can never
point at the wrong second of the video. Chapters shorter than the 10-second minimum are
merged into the one before, which is what the rules require and what a human would do.

    python make_chapters.py <content.json> <build_dir> [out.txt]
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
FFPROBE = os.path.join(ROOT, "bin", "ffprobe.exe")
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "sample.json")
BUILD = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "build")
OUT = sys.argv[3] if len(sys.argv) > 3 else None

# The label on the card is short by design; these are what a viewer reads in the description.
CHAPTER_TITLES = {
    "s01": "شروع — زمین با ۱۶۷۰ کیلومتر بر ساعت",
    "s02": "چرا این سرعت را حس نمی‌کنی",
    "s03": "ثانیه صفر: زمین می‌ایستد",
    "s04": "دقیقه اول: باد فراصوتی",
    "s05": "ساعت اول: اقیانوس‌ها بلند می‌شوند",
    "s06": "ساعت ششم: پوسته ترک می‌خورد",
    "s07": "روز اول: برآمدگی استوا فرو می‌ریزد",
    "s08": "هفته اول: آب به سمت قطب‌ها می‌رود",
    "s09": "ماه اول: یک ابرقاره در استوا",
    "s10": "سال اول: یک شبانه‌روز می‌شود یک سال",
    "s11": "شش ماه روز، شش ماه شب",
    "s12": "سال‌های بعد: یخچال‌ها تا استوا",
    "s13": "حقیقت: این قرار نیست اتفاق بیفتد",
    "s14": "پایان",
}

MIN_CHAPTER_MS = 10_000


def duration_ms(path):
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True,
                         check=True).stdout.strip()
    return int(round(float(out) * 1000))


def ts(ms):
    m, rem = divmod(ms, 60_000)
    s = rem // 1000
    return f"{m}:{s:02d}"


def main() -> int:
    with open(CONTENT, encoding="utf-8") as fh:
        scenes = json.load(fh)["scenes"]

    starts, cursor = [], 0
    for i, sc in enumerate(scenes):
        label = CHAPTER_TITLES.get(sc["id"], sc.get("label", sc["id"]))
        starts.append({"ms": cursor, "label": label, "kind": "scene", "i": i})
        cursor += duration_ms(os.path.join(BUILD, f"{sc['id']}.mp3"))
    total = cursor

    # merge anything under the minimum into the chapter that precedes it
    merged = [starts[0]]
    for ch in starts[1:]:
        if ch["ms"] - merged[-1]["ms"] < MIN_CHAPTER_MS:
            merged[-1]["label"] += "، " + ch["label"].split(":")[0]
        else:
            merged.append(ch)

    lines, problems = [], []
    if merged[0]["ms"] != 0:
        problems.append("the first chapter does not start at 0:00")
    for i, ch in enumerate(merged):
        end = merged[i + 1]["ms"] if i + 1 < len(merged) else total
        length = end - ch["ms"]
        lines.append(f"{ts(ch['ms'])} {ch['label']}")
        if i and length < MIN_CHAPTER_MS:
            problems.append(f"chapter at {ts(ch['ms'])} is only {length} ms")
        print(f"  {ts(ch['ms']):>6}  {length / 1000:>6.1f}s  {ch['label']}")

    print(f"\n  {len(merged)} chapters (from {len(starts)} scenes), "
          f"runtime {total / 1000:.1f}s")
    if len(merged) < 3:
        problems.append("YouTube needs at least 3 chapters")
    for p in problems:
        print(f"  FAIL {p}")
    print(f"  {'PASS' if not problems else 'FAIL'} chapter rules")

    text = "\n".join(lines)
    if OUT:
        with open(OUT, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"\nwrote {OUT}")
    else:
        print("\n" + text)
    return 1 if problems else 0


sys.exit(main())
