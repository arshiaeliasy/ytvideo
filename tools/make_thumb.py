"""Render the 1280x720 thumbnail.

The thumbnail is deliberately not a shrunken card. A card is built to be watched for nine
seconds next to narration; a thumbnail is built to survive at 320px wide in a feed next to
ten competitors. So: one object, one number, maximum contrast, and words that the title does
not already use.

GEOM lives here and check_thumb.py imports it, so the layout checker cannot drift away from
what is actually drawn - which is how the first draft shipped with the number sitting 44px
inside the wind streaks.

    python make_thumb.py <content.json> <out.png> ["<two words>"]
"""
import importlib.util
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "earth_stops.json")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "thumbnail_earth_stops.png")

W, H = 1280, 720
ACCENT = (240, 172, 56)
ALERT = (236, 96, 72)
INK = (247, 250, 255)

# Single source of truth for the artwork and the text anchors.
GEOM = {
    "globe": {"cx": 308, "cy": 348, "r": 198},
    "streaks": {"x0_extra": 22, "items": ((-40, 168, 12), (0, 196, 10), (40, 132, 8))},
    "chunks": ((78, -140), (-96, 126), (112, 66)),
    "text_x": W - 74,
    "big_size": 196, "big_y": 232,
    "small_size": 98, "small_y": 382,
    "tag_size": 50, "tag_y": 532,
    "rule_y": 466, "rule_len": 420,
}

spec = importlib.util.spec_from_file_location("cards", os.path.join(ROOT, "tools", "cards.py"))
cards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cards)
shaped = cards.shape_for_display


def background() -> Image.Image:
    img = Image.new("RGB", (W, H), (4, 6, 12))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = (y / (H - 1)) ** 1.3
        d.line((0, y, W, y),
               fill=(int(15 - 11 * t), int(19 - 13 * t), int(32 - 21 * t)))
    return img


def glow(img, colour, cx, cy, radius, strength):
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                                 fill=strength)
    mask = mask.filter(ImageFilter.GaussianBlur(radius * 0.5))
    img.paste(Image.blend(img, Image.new("RGB", (W, H), colour), 0.45), (0, 0), mask)


def draw_art(d: ImageDraw.ImageDraw) -> None:
    g = GEOM["globe"]
    cx, cy, r = g["cx"], g["cy"], g["r"]
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(13, 20, 34))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ACCENT, width=8)
    d.arc((cx - r + 48, cy - r, cx + r - 48, cy + r), 0, 360, fill=(70, 96, 140), width=5)
    d.line((cx - r, cy, cx + r, cy), fill=(70, 96, 140), width=5)
    d.arc((cx - r, cy - r + 70, cx + r, cy + r + 70), 195, 345, fill=(70, 96, 140), width=5)
    d.arc((cx - r, cy - r - 70, cx + r, cy + r - 70), 15, 165, fill=(70, 96, 140), width=5)

    crack = [(cx - 24, cy - r + 8), (cx + 28, cy - 108), (cx - 36, cy - 24),
             (cx + 40, cy + 56), (cx - 10, cy + 118), (cx + 48, cy + r - 6)]
    d.line(crack, fill=ALERT, width=15, joint="curve")
    d.line(crack, fill=(255, 190, 170), width=6, joint="curve")

    for dx, dy in GEOM["chunks"]:
        bx, by = cx + dx, cy + dy
        d.polygon([(bx, by), (bx + 34, by - 16), (bx + 40, by + 22)], fill=ACCENT)

    s = GEOM["streaks"]
    x0 = cx + r + s["x0_extra"]
    for i, (off, ln, wd) in enumerate(s["items"]):
        d.arc((x0 - 70, cy + off - 54, x0 + ln, cy + off + 54), 200, 340,
              fill=ACCENT if i == 1 else (150, 120, 60), width=wd)


def art_right_edge() -> float:
    g = GEOM["globe"]
    s = GEOM["streaks"]
    right = g["cx"] + g["r"]
    right = max(right, g["cx"] + g["r"] + s["x0_extra"] + max(i[1] for i in s["items"]))
    right = max(right, max(g["cx"] + dx + 40 for dx, _ in GEOM["chunks"]))
    return right


def main() -> None:
    with open(CONTENT, encoding="utf-8") as fh:
        json.load(fh)  # keep the CLI contract; the thumb text is passed explicitly
    words = (sys.argv[3] if len(sys.argv) > 3 else "۱۶۷۰ کیلومتر").split()
    big, small = words[0], " ".join(words[1:])

    img = background()
    cards.starfield(img, seed=4242)
    glow(img, ACCENT, GEOM["globe"]["cx"] + 40, GEOM["globe"]["cy"], 300, 70)
    glow(img, ALERT, GEOM["globe"]["cx"] + 30, GEOM["globe"]["cy"] + 110, 180, 40)

    d = ImageDraw.Draw(img, "RGBA")
    draw_art(d)

    tx = GEOM["text_x"]
    d.text((tx, GEOM["big_y"]), shaped(big),
           font=ImageFont.truetype(cards.FONT_BOLD, GEOM["big_size"]), fill=INK, anchor="rm")
    d.text((tx, GEOM["small_y"]), shaped(small),
           font=ImageFont.truetype(cards.FONT_BOLD, GEOM["small_size"]), fill=ACCENT, anchor="rm")
    d.line((tx - GEOM["rule_len"], GEOM["rule_y"], tx, GEOM["rule_y"]), fill=ALERT, width=9)
    d.text((tx, GEOM["tag_y"]), shaped("زمین می‌ایستد"),
           font=ImageFont.truetype(cards.FONT_REG, GEOM["tag_size"]),
           fill=(178, 190, 210), anchor="rm")

    d.rectangle((10, 10, W - 11, H - 11), outline=(46, 56, 76), width=3)

    img.save(OUT, "PNG")
    print(f"OK -> {OUT} ({os.path.getsize(OUT):,} bytes, {W}x{H})")
    print(f"   big: {big!r}  small: {small!r}  artwork right edge: {art_right_edge():.0f}")


if __name__ == "__main__":
    main()
