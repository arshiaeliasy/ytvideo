#!/usr/bin/env python3
"""title_fa.py - the yt-package title linter, ported to Persian.

The pack ships title.py, whose word splitter is `[a-z0-9']+`. On a Persian title that
returns an empty list, so three of its eight checks stop meaning anything:

  * front-load always fires "the first three words are all filler" (there are no words);
  * the duplicate check always passes, because two empty word sets never intersect;
  * the number check misses every figure written in Persian digits.

The length rules, the two all-caps ceiling, the 60/40 character cuts and the scoring
formula are unchanged. What is rewritten: the word splitter, the vague list, the stopword
list, the digit normalisation, and question detection for the Arabic question mark.

    python title_fa.py --title "..." --thumb "سه کلمه"
    python title_fa.py titles.txt
    python title_fa.py --title "..." --json
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DESKTOP, MOBILE, HARD = 60, 40, 100

DIGITS = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}
DIGITS.update({ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")})
ZWNJ = "\u200c"

VAGUE = {
    "شگفت", "شگفت‌انگیز", "باورنکردنی", "عجیب", "حیرت‌انگیز", "حیرت", "بهترین",
    "بزرگترین", "فوق‌العاده", "فوق", "العاده", "معجزه", "کامل", "همه‌چیز", "ناب",
    "هیجان‌انگیز", "دیوانه‌کننده", "خارق‌العاده", "بی‌نظیر", "عالی",
}
STOP = {
    "از", "به", "با", "در", "که", "و", "یا", "این", "آن", "برای", "را", "است",
    "می‌شود", "شد", "چه", "چرا", "چطور", "چگونه", "اگر", "تا", "بر", "هم", "یک",
    "های", "ها", "شده", "بود",
}
NUMBER_WORDS = {"هزار", "میلیون", "میلیارد", "صد", "دویست", "سیصد", "هفتاد", "بیست"}


def norm(t: str) -> str:
    return t.translate(DIGITS).replace(ZWNJ, " ")


def words(t: str):
    return re.findall(r"[\w%]+", norm(t).lower())


def check(title: str, thumb: str = None):
    t = title.strip()
    n = len(t)
    nt = norm(t)
    issues, good = [], []

    if n > HARD:
        issues.append(("length", f"{n} کاراکتر - سقف سخت یوتیوب {HARD} است"))
    elif n > DESKTOP:
        issues.append(("length", f"{n} کاراکتر - جست‌وجوی دسکتاپ حدود {DESKTOP} می‌بُرد"))
    else:
        good.append(f"{n} کاراکتر، داخل محدوده‌ی {DESKTOP} کاراکتری دسکتاپ")

    if n > MOBILE:
        head = t[:MOBILE].rsplit(" ", 1)[0]
        issues.append(("mobile", f'فید موبایل حدوداً این را نشان می‌دهد: «{head}...» - '
                                 f"چک کن موضوع اصلی زنده بماند"))

    caps = [w for w in t.split() if len(w) > 2 and w.isupper()]
    if len(caps) > 2:
        issues.append(("shouting", f"{len(caps)} کلمه‌ی تمام‌بزرگ - بیشتر از دو تا اسپم خوانده می‌شود"))
    elif caps:
        good.append(f"{len(caps)} کلمه‌ی تمام‌بزرگ برای تأکید")

    v = [w for w in words(t) if w in VAGUE]
    if v:
        issues.append(("vague", f"{'، '.join(sorted(set(v)))} - با عدد، اسم یا تاریخ عوضش کن"))

    nums = re.findall(r"\d[\d,.]*%?", nt) + [w for w in words(t) if w in NUMBER_WORDS]
    if nums:
        good.append(f"عدد مشخص دارد ({'، '.join(nums[:3])})")
    else:
        issues.append(("no-number", "هیچ عدد، تاریخ یا اسمی ندارد - مطمئن‌ترین اصلاح"))

    if t.rstrip().endswith(("?", "؟")):
        good.append("سؤال باز در عنوان")

    front = [w for w in words(t)[:3] if w not in STOP]
    if not front:
        issues.append(("front-load", "سه کلمه‌ی اول همه پرکننده‌اند - موضوع را جلو بیاور"))

    if thumb:
        # The pairing is the unit: shared vocabulary wastes half the click surface.
        tw = set(words(t)) - STOP
        hw = set(words(thumb)) - STOP
        shared = tw & hw
        if shared:
            issues.append(("duplicate", f"تامبنیل روی {'، '.join(sorted(shared))} عنوان را تکرار "
                                        f"می‌کند - تامبنیل باید چیزی بگوید که عنوان نمی‌گوید"))
        else:
            good.append("تامبنیل و عنوان کلمات متفاوت دارند")
        if len(words(thumb)) > 4:
            issues.append(("thumb-length", f"{len(words(thumb))} کلمه روی تامبنیل - سقف سه است"))

    score = max(0, min(100, 100 - 14 * len(issues) + 4 * len(good)))
    return {"title": t, "chars": n, "score": score, "issues": issues, "good": good}


def show(r):
    print(f'\n  «{r["title"]}»')
    print(f"  {r['chars']} کاراکتر   امتیاز {r['score']}/100")
    for k, m in r["issues"]:
        print(f"    x  {k:<12} {m}")
    for m in r["good"]:
        print(f"    ok              {m}")


def main():
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    thumb = a[a.index("--thumb") + 1] if "--thumb" in a else None
    if "--title" in a:
        rows = [check(a[a.index("--title") + 1], thumb)]
    elif a and os.path.exists(a[0]):
        rows = [check(ln, thumb) for ln in open(a[0], encoding="utf-8").read().splitlines() if ln.strip()]
    else:
        print(__doc__)
        sys.exit(1)
    rows.sort(key=lambda r: -r["score"])
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    for r in rows:
        show(r)
    print()


if __name__ == "__main__":
    main()
