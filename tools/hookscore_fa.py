#!/usr/bin/env python3
"""hookscore_fa.py - the yt-script hook scorer, ported to Persian.

The pack ships hookscore.py, whose five properties are built out of English regexes
(YOU, STAKE, CURIOSITY, CONCRETE). Run on Persian text every one of them scores ~0, so
the verdict it prints is noise. This is the same five properties, the same 0-100 scale,
the same weakest-link verdict (60% mean + 40% min) and the same brevity band, with the
patterns rewritten against Persian function words.

Word counts and the brevity band are recalibrated: edge-tts fa-IR at -4% reads roughly
2.0 words/second, so a 10-second spoken hook is ~20 words, not the 9-24 English band the
original uses for ~150wpm.

    python hookscore_fa.py hooks.txt
    python hookscore_fa.py --hook "one line"
    python hookscore_fa.py --json hooks.txt
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Persian and Arabic-Indic digits -> ASCII, so the number patterns are one set.
DIGITS = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}
DIGITS.update({ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")})

ZWNJ = "\u200c"

# Words that add nothing to a hook and cost it specificity.
FILLER = {
    "خیلی", "واقعا", "واقعاً", "اصلا", "اصلاً", "فقط", "یه", "یک", "هم", "که", "رو",
    "سلام", "بچه", "بچه‌ها", "دوستان", "امروز", "ویدیو", "کلیپ", "کانال", "سابسکرایب",
    "کنیم", "ببینیم", "بریم",
}
# Adjectives that sound like a promise and contain none.
VAGUE = {
    "شگفت", "شگفت‌انگیز", "باورنکردنی", "وحشتناک", "عجیب", "حیرت", "حیرت‌انگیز",
    "جادویی", "معجزه", "بهترین", "بزرگترین", "فوق", "العاده", "فوق‌العاده",
    "هیجان", "هیجان‌انگیز", "دیوانه", "دیوانه‌کننده", "راز", "رازهای", "قدرتمند",
}

# A number, with a unit when one is present. Specificity is the whole point of this column.
CONCRETE = re.compile(
    r"\b\d[\d,.]*\s?(%|درصد|کیلومتر|کیلومتری|متر|ثانیه|دقیقه|ساعت|روز|هفته|ماه|سال|برابر|ولت|هزار|میلیون|میلیارد)?\b"
)
YOU = re.compile(r"(?<![ا-ی])(تو|شما|خودت|خودتان|برات|برایت|زندگیت|چشمات)(?![ا-ی])")
STAKE = re.compile(
    r"(?<![ا-ی])(از دست|از‌دست|میمری|می‌میری|می‌میرد|میمیرد|نابود|خطر|خطرناک|"
    r"هیچوقت|هیچ‌وقت|هرگز|متوقف|نمی‌فهمی|نفهمیدی|اشتباه|ضرر|باخت|تلف|قبل از|تا وقتی|بایستد)(?![ا-ی])"
)
CURIOSITY = re.compile(
    r"(?<![ا-ی])(چرا|چطور|چگونه|چه|چی|اگر|اما|ولی|هیچ‌کس|هیچکس|کسی|تنها|فقط|مگر|آیا)(?![ا-ی])"
)


def normalize(t: str) -> str:
    return t.translate(DIGITS).replace(ZWNJ, " ")


def words(t: str):
    return re.findall(r"[\w%$.,]+", normalize(t).lower())


def specificity(t: str) -> int:
    n = normalize(t)
    w = words(t)
    if not w:
        return 0
    nums = len(CONCRETE.findall(n))
    vague = sum(1 for x in w if x in VAGUE)
    filler = sum(1 for x in w if x in FILLER)
    s = 34 + nums * 22 - vague * 16 - filler * 5
    s += min(18, 6 * sum(1 for x in n.split()[1:] if x[:1].isupper()))
    return max(0, min(100, s))


def address(t: str) -> int:
    n = len(YOU.findall(normalize(t)))
    first = 30 if YOU.search(" ".join(normalize(t).split()[:6])) else 0
    return max(0, min(100, 26 + n * 20 + first))


def stakes(t: str) -> int:
    n = len(STAKE.findall(normalize(t)))
    return max(0, min(100, 22 + n * 26 + (14 if CONCRETE.search(normalize(t)) else 0)))


def curiosity(t: str) -> int:
    n = len(CURIOSITY.findall(normalize(t)))
    q = 18 if t.strip().endswith("?") or t.strip().endswith("؟") else 0
    closed = -18 if re.search(r"(چون|زیرا|بنابراین|یعنی)", t) else 0
    return max(0, min(100, 24 + n * 17 + q + closed))


def brevity(t: str) -> int:
    n = len(words(t))
    if n == 0:
        return 0
    # 8-20 Persian words is the band a spoken hook lands in inside ~10 seconds at 2.0 w/s
    if 8 <= n <= 20:
        return 100
    if n < 8:
        return max(30, 100 - (8 - n) * 11)
    return max(10, 100 - (n - 20) * 7)


PROPS = [("SPECIFICITY", specificity), ("ADDRESS", address), ("STAKES", stakes),
         ("CURIOSITY", curiosity), ("BREVITY", brevity)]

FIX = {
    "SPECIFICITY": "یک صفت را با عدد، اسم یا تاریخ عوض کن",
    "ADDRESS": "در شش کلمه‌ی اول «تو» را بگو",
    "STAKES": "بگو ندانستنش چه هزینه‌ای برایش دارد",
    "CURIOSITY": "نیمه‌ای از جمله را که خودش جواب می‌دهد حذف کن",
    "BREVITY": "۸ تا ۲۰ کلمه. بلند بخوان و هرجا نفست تمام شد، همان‌جا بایست",
}

# Ported from hooks.json: the matcher patterns, retargeted at Persian.
FORMULAS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "hooks_fa.json"), encoding="utf-8"))["hooks"]


def classify(t: str):
    n = normalize(t)
    best, hits = None, 0
    for f in FORMULAS:
        c = sum(1 for p in f["match"] if re.search(p, n, re.I))
        if c > hits:
            best, hits = f, c
    return (best["name"] if best else "طبقه‌بندی‌نشده"), hits


def band(v: int) -> str:
    return "STRONG" if v >= 72 else "WORKABLE" if v >= 55 else "WEAK"


def score(t: str):
    parts = {n: fn(t) for n, fn in PROPS}
    vals = list(parts.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    name, hits = classify(t)
    return parts, verdict, name, hits


def report(t, parts, verdict, name, hits):
    print(f"\n  {t.strip()}")
    print(f"  {'-' * min(72, max(20, len(t.strip())))}")
    for k, v in parts.items():
        print(f"    {k:<12} {v:3d}  {'#' * (v // 5)}")
    print(f"    {'VERDICT':<12} {verdict:3d}  {band(verdict)}")
    print(f"    formula      {name}" + (f"  ({hits} pattern matched)" if hits else ""))
    low = min(parts, key=parts.get)
    print(f"    weakest      {low} - {FIX[low]}")


def main():
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if "--hook" in a:
        lines = [a[a.index("--hook") + 1]]
    elif a and os.path.exists(a[0]):
        lines = [ln for ln in open(a[0], encoding="utf-8").read().splitlines() if ln.strip()]
    else:
        print(__doc__)
        sys.exit(1 if not a else 0)
    out = []
    for t in lines:
        parts, verdict, name, hits = score(t)
        out.append({"hook": t.strip(), "properties": parts, "verdict": verdict,
                    "band": band(verdict), "formula": name, "matched": hits})
    out.sort(key=lambda r: -r["verdict"])
    if as_json:
        print(json.dumps([{k: v for k, v in r.items() if k != "matched"} for r in out],
                         ensure_ascii=False, indent=1))
        return
    for r in out:
        report(r["hook"], r["properties"], r["verdict"], r["formula"], r["matched"])
    if len(out) > 1:
        print(f"\n  winner: {out[0]['hook'].strip()}  ({out[0]['verdict']}, {out[0]['band']})\n")


if __name__ == "__main__":
    main()
