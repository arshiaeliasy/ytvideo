"""Draw the 1920x1080 scene cards, and the transparent motif layer that moves over them.

The card and the motif are rendered separately on purpose. A motif baked into the card is a
still image for nine seconds; the same motif on its own RGBA layer can be turned and floated
by ffmpeg while the card holds still underneath. That is the difference between a slideshow
and a motion graphic.

Pillow here has no libraqm, so Persian is shaped by hand (see arabic_shaping.py) and rendered
with Vazirmatn.

Layout, left to right: a reserved column for the guide character, then the motif, then the
text block. Text sits right of centre so an RTL reader meets it early. Nothing is drawn below
y=950, because compose.py burns captions into that band, and nothing is drawn in the character
column below y=560, because compose.py overlays the guide there.

    python cards.py <content.json> <out_dir>
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arabic_shaping import shape_for_display  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "sample.json")
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "build", "frames")
FONT_DIR = os.path.join(ROOT, "fonts")
FONT_BOLD = os.path.join(FONT_DIR, "Vazirmatn-Bold.ttf")
FONT_REG = os.path.join(FONT_DIR, "Vazirmatn-Regular.ttf")

W, H = 1920, 1080
TOP_BG = (11, 15, 26)
BOT_BG = (4, 6, 11)
INK = (243, 246, 251)
MUTED = (126, 138, 158)

TEXT_CX = 1130          # text block centre; the left column belongs to the character
HEADLINE_Y = 772
RULE_Y = 856
KICKER_Y = 914

MOTIF_CX, MOTIF_CY = 1130, 396
MOTIF_W, MOTIF_H = 1500, 820   # overlay canvas; compose.py places it at MOTIF_X/MOTIF_Y

# Motifs, in the order the timeline wants them. A scene gets the motif at its own index and
# any scene past the end keeps cycling, so the renderer never runs out.
MOTIFS = ["globe", "orbit", "arrow", "wind", "wave", "crack",
          "bulge", "globe", "map", "clock", "sun", "ice", "scale", "orbit"]

# Motifs with no meaningful "up" can spin all the way round; the rest only sway, because a
# rotating arrow or a rotating pair of scales reads as a mistake rather than as motion.
# "wave" is excluded on geometry, not taste: it is 660 wide and only 284 tall, so a full
# turn swings it to 660 tall and its crest reaches the headline.
SPINNING = {"globe", "orbit", "clock", "sun", "ice"}

ACCENTS = [
    (232, 168, 56), (86, 170, 232), (120, 210, 140), (196, 130, 232),
    (232, 108, 108), (96, 200, 214), (240, 196, 92), (140, 160, 240),
]


def load(path, size):
    return ImageFont.truetype(path, size)


def fit_font(path, text, target_width, max_size=132, min_size=30):
    size = max_size
    while size > min_size:
        font = load(path, size)
        if font.getlength(text) <= target_width:
            return font
        size -= 3
    return load(path, min_size)


def gradient() -> Image.Image:
    img = Image.new("RGB", (W, H), BOT_BG)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = (y / (H - 1)) ** 1.35
        d.line((0, y, W, y), fill=tuple(
            int(TOP_BG[i] + (BOT_BG[i] - TOP_BG[i]) * t) for i in range(3)))
    return img


def glow(img: Image.Image, accent, cx, cy, radius) -> None:
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=58)
    mask = mask.filter(ImageFilter.GaussianBlur(radius * 0.55))
    img.paste(Image.blend(img, Image.new("RGB", (W, H), accent), 0.34), (0, 0), mask)


def starfield(img: Image.Image, seed: int) -> None:
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(230):
        x = rnd.randrange(0, W)
        y = rnd.randrange(0, int(H * 0.72))
        r = rnd.choice([1, 1, 1, 2, 2, 3])
        a = rnd.randrange(26, 150)
        d.ellipse((x, y, x + r, y + r), fill=(226, 234, 250, a))


def vignette(img: Image.Image) -> None:
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse((-W // 3, -H // 3, W + W // 3, H + H // 3), fill=170)
    mask = mask.filter(ImageFilter.GaussianBlur(190))
    img.paste(Image.new("RGB", (W, H), (3, 4, 8)), (0, 0),
              Image.eval(mask, lambda v: 255 - v))


def motif(d: ImageDraw.ImageDraw, kind: str, accent, cx: int, cy: int) -> None:
    soft = tuple(min(255, c + 40) for c in accent)
    dim = tuple(int(c * 0.45) for c in accent)

    if kind == "globe":
        r = 170
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=soft, width=7)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=dim, width=2)
        d.ellipse((cx - r + 46, cy - r, cx + r - 46, cy + r), outline=dim, width=4)
        d.line((cx - r, cy, cx + r, cy), fill=soft, width=5)
        d.arc((cx - r, cy - r + 60, cx + r, cy + r + 60), 200, 340, fill=dim, width=4)

    elif kind == "orbit":
        d.ellipse((cx - 232, cy - 92, cx + 232, cy + 92), outline=dim, width=5)
        d.ellipse((cx - 190, cy - 190, cx + 190, cy + 190), outline=soft, width=6)
        d.ellipse((cx + 168, cy - 96, cx + 208, cy - 56), fill=soft)
        d.ellipse((cx - 206, cy + 62, cx - 170, cy + 98), fill=dim)

    elif kind == "arrow":
        d.line((cx - 250, cy, cx + 170, cy), fill=soft, width=16)
        d.polygon([(cx + 250, cy), (cx + 158, cy - 62), (cx + 158, cy + 62)], fill=soft)
        for i in range(4):
            x = cx - 210 + i * 96
            d.line((x, cy - 96, x - 44, cy - 30), fill=dim, width=7)

    elif kind == "wind":
        for i, (dy, wdt, span) in enumerate([(-78, 12, 250), (0, 9, 300), (78, 7, 210)]):
            d.arc((cx - span, cy + dy - 60, cx + span, cy + dy + 60), 190, 350,
                  fill=soft if i == 1 else dim, width=wdt)
            d.line((cx + span - 56, cy + dy + 8, cx + span + 40, cy + dy + 8),
                   fill=soft if i == 1 else dim, width=wdt)

    elif kind == "wave":
        for amp, off, wdt, col in [(84, 58, 11, soft), (58, 0, 8, dim), (38, -58, 6, dim)]:
            pts = [(cx - 330 + x, cy + off + amp * math.sin(x / 96.0))
                   for x in range(0, 661, 10)]
            d.line(pts, fill=col, width=wdt, joint="curve")

    elif kind == "crack":
        d.ellipse((cx - 168, cy - 168, cx + 168, cy + 168), outline=dim, width=6)
        pts = [(cx - 10, cy - 178), (cx + 26, cy - 92), (cx - 34, cy - 18),
               (cx + 34, cy + 54), (cx - 6, cy + 112), (cx + 42, cy + 180)]
        d.line(pts, fill=soft, width=13, joint="curve")
        for a, b in ((1, 2), (3, 4)):
            d.line((pts[a][0], pts[a][1], pts[a][0] - 88, pts[a][1] + 34),
                   fill=dim, width=7)

    elif kind == "bulge":
        d.ellipse((cx - 268, cy - 176, cx + 268, cy + 176), outline=soft, width=8)
        d.line((cx - 268, cy, cx + 268, cy), fill=dim, width=4)
        d.arc((cx - 368, cy - 176, cx + 368, cy + 176), 168, 192, fill=soft, width=6)
        d.polygon([(cx, cy - 232), (cx - 22, cy - 186), (cx + 22, cy - 186)], fill=soft)

    elif kind == "map":
        d.ellipse((cx - 200, cy - 200, cx + 200, cy + 200), outline=dim, width=5)
        d.ellipse((cx - 168, cy - 92, cx + 168, cy + 92), outline=soft, width=10)
        d.ellipse((cx - 78, cy - 176, cx + 78, cy - 88), fill=dim)
        d.ellipse((cx - 78, cy + 88, cx + 78, cy + 176), fill=dim)

    elif kind == "clock":
        d.ellipse((cx - 176, cy - 176, cx + 176, cy + 176), outline=soft, width=8)
        for i in range(12):
            a = i * math.pi / 6
            d.line((cx + 136 * math.sin(a), cy - 136 * math.cos(a),
                    cx + 158 * math.sin(a), cy - 158 * math.cos(a)), fill=dim, width=5)
        d.line((cx, cy, cx, cy - 116), fill=soft, width=9)
        d.line((cx, cy, cx + 88, cy + 40), fill=accent, width=7)

    elif kind == "sun":
        d.ellipse((cx - 108, cy - 108, cx + 108, cy + 108), fill=accent)
        d.ellipse((cx - 108, cy - 108, cx + 108, cy + 108), outline=soft, width=6)
        for i in range(16):
            a = i * math.pi / 8
            d.line((cx + 140 * math.sin(a), cy - 140 * math.cos(a),
                    cx + 232 * math.sin(a), cy - 232 * math.cos(a)),
                   fill=soft if i % 2 == 0 else dim, width=8)

    elif kind == "ice":
        for i in range(6):
            a = i * math.pi / 3
            d.line((cx - 176 * math.sin(a), cy - 176 * math.cos(a),
                    cx + 176 * math.sin(a), cy + 176 * math.cos(a)),
                   fill=soft if i % 2 == 0 else dim, width=8)
        d.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), fill=accent)

    else:  # scale - two pans, the imbalance idea
        d.line((cx, cy - 168, cx, cy + 96), fill=soft, width=9)
        d.line((cx - 208, cy - 128, cx + 208, cy - 128), fill=soft, width=9)
        d.line((cx - 208, cy - 128, cx - 208, cy - 60), fill=dim, width=5)
        d.line((cx + 208, cy - 128, cx + 208, cy - 20), fill=dim, width=5)
        d.arc((cx - 268, cy - 158, cx - 148, cy - 42), 0, 180, fill=accent, width=9)
        d.arc((cx + 148, cy - 118, cx + 268, cy - 2), 0, 180, fill=accent, width=9)
        d.line((cx - 76, cy + 112, cx + 76, cy + 112), fill=soft, width=9)


def chip(d: ImageDraw.ImageDraw, text: str, accent, x: int, y: int, right: bool) -> None:
    font = load(FONT_REG, 40)
    tw = font.getlength(text)
    w = tw + 60
    h = 72
    x0 = x - w if right else x
    d.rounded_rectangle((x0, y, x0 + w, y + h), radius=10,
                        outline=tuple(int(c * 0.7) for c in accent), width=3)
    d.text((x0 + w / 2, y + h / 2 - 2), text, font=font, fill=accent, anchor="mm")


def build_motif(scene: dict, index: int) -> str:
    """The motif on its own transparent canvas, so ffmpeg can turn and float it."""
    accent = ACCENTS[index % len(ACCENTS)]
    kind = MOTIFS[index % len(MOTIFS)]
    img = Image.new("RGBA", (MOTIF_W, MOTIF_H), (0, 0, 0, 0))

    halo = Image.new("L", (MOTIF_W, MOTIF_H), 0)
    ImageDraw.Draw(halo).ellipse((MOTIF_W // 2 - 300, MOTIF_H // 2 - 300,
                                  MOTIF_W // 2 + 300, MOTIF_H // 2 + 300), fill=64)
    halo = halo.filter(ImageFilter.GaussianBlur(150))
    tint = Image.new("RGBA", (MOTIF_W, MOTIF_H), accent + (255,))
    img.paste(tint, (0, 0), halo)

    motif(ImageDraw.Draw(img), kind, accent, MOTIF_W // 2, MOTIF_H // 2)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{index:02d}_{scene['id']}_motif.png")
    img.save(path, "PNG")
    return path


def build_card(scene: dict, index: int, total: int) -> str:
    accent = ACCENTS[index % len(ACCENTS)]
    img = gradient()
    starfield(img, seed=index * 7919 + 13)
    glow(img, accent, MOTIF_CX, MOTIF_CY - 6, 430)

    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((56, 56, W - 56, H - 56), outline=(34, 41, 56), width=2)

    label = shape_for_display(scene.get("label", ""))
    if label:
        chip(d, label, accent, 96, 84, right=False)
    chip(d, shape_for_display(f"{index + 1} / {total}"), MUTED, W - 96, 84, right=True)

    headline = shape_for_display(scene["subtitle"])
    hf = fit_font(FONT_BOLD, headline, 1280, 120)
    d.text((TEXT_CX, HEADLINE_Y), headline, font=hf, fill=INK, anchor="mm")

    d.line((TEXT_CX - 200, RULE_Y, TEXT_CX + 200, RULE_Y),
           fill=tuple(int(c * 0.8) for c in accent), width=4)

    kicker = shape_for_display(scene["kicker"])
    kf = fit_font(FONT_REG, kicker, 1220, 56)
    d.text((TEXT_CX, KICKER_Y), kicker, font=kf, fill=accent, anchor="mm")

    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{index:02d}_{scene['id']}.png")
    img.save(path, "PNG")
    return path


def main() -> None:
    with open(CONTENT, encoding="utf-8") as fh:
        data = json.load(fh)
    scenes = data["scenes"]
    for i, scene in enumerate(scenes):
        card = build_card(scene, i, len(scenes))
        mot = build_motif(scene, i)
        kind = MOTIFS[i % len(MOTIFS)]
        print(f"card {i:>2}: {os.path.basename(card):<18} "
              f"{os.path.getsize(card):>7,} B   + motif {kind:<7} "
              f"{'spin' if kind in SPINNING else 'sway'}  {os.path.getsize(mot):>7,} B")


if __name__ == "__main__":
    main()
