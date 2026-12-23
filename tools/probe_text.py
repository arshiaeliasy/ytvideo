"""Compare Persian text rendering paths so the cards use the correct one.

Renders the same phrase with plain PIL, PIL direction='rtl', and PIL with the
presentation-form substitution, so one of them can be chosen from the output.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OUT = r"~\Desktop\ytvideo\build\probe"
os.makedirs(OUT, exist_ok=True)
FONT_BOLD = r"C:\Windows\Fonts\tahomabd.ttf"
TEXT = "یک کوزه سفالی دو هزار ساله"
W, H = 1200, 200


def render(name: str, draw_fn) -> None:
    img = Image.new("RGB", (W, H), (10, 12, 18))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_BOLD, 64)
    try:
        draw_fn(draw, font)
        path = os.path.join(OUT, f"{name}.png")
        img.save(path)
        print(f"{name}: OK -> {path}")
    except Exception as exc:  # noqa: BLE001
        print(f"{name}: FAILED {type(exc).__name__}: {exc}")


render("a_plain", lambda d, f: d.text((600, 100), TEXT, font=f, fill=(240, 240, 240), anchor="mm"))
render("b_rtl", lambda d, f: d.text((600, 100), TEXT, font=f, fill=(240, 240, 240), anchor="mm", direction="rtl"))
render("c_rtl_lang", lambda d, f: d.text((600, 100), TEXT, font=f, fill=(240, 240, 240), anchor="mm", direction="rtl", language="fa"))

# What glyphs actually exist for the Persian letters in Tahoma?
font = ImageFont.truetype(FONT_BOLD, 64)
print("\nglyph widths (0 means missing from the font):")
for ch in "کوزهسفالی":
    try:
        glyph, mask = font.font.getmask(ch).getbbox(), None
        print(f"  {ch} U+{ord(ch):04X} width={font.getlength(ch):.1f}")
    except Exception as exc:  # noqa: BLE001
        print(f"  {ch} U+{ord(ch):04X} ERROR {exc}")
