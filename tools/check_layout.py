"""Check that every card's text fits and that nothing collides with anything else.

This session's model has no image input, so "does the card look right" has to be answered
numerically. Pillow's getbbox(text, anchor="mm") returns the box relative to the anchor point,
which is exactly what cards.py draws against, so those are real on-screen extents. The motif
boxes are the actual alpha bounding boxes of the rendered motif PNGs, expanded by the envelope
of the rotation that compose.py will apply.

Constants are imported from cards.py, so this cannot pass while the renderer has drifted.

Fails on: text past the frame, headline hitting its own divider rule or the kicker, anything
reaching the caption band, the character column, or the rotating motif.
"""
import importlib.util
import math
import os
import sys

from PIL import Image, ImageFont

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"~\Desktop\ytvideo"
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "content", "sample.json")
FRAMES = sys.argv[2] if len(sys.argv) > 2 else None

CAPTION_TOP = 968          # top of the burned caption line, measured by probe_subs.py
CHAR_ZONE = (56, 440)      # x range compose.py overlays the guide into
SWAY_DEG = 4.0


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cards = load("cards", os.path.join(ROOT, "tools", "cards.py"))
compose = load("compose", os.path.join(ROOT, "tools", "compose.py"))


def box(text, font, cx, cy):
    x0, y0, x1, y1 = font.getbbox(text, anchor="mm")
    return cx + x0, cy + y0, cx + x1, cy + y1


def rotated_envelope(bbox, w, h, radians):
    """Kept for reference; superseded by exact_extent(), which does not assume the bounding
    box corners are occupied. A circle's bounding box has empty corners, so this overestimated
    the sun motif's reach by 100px and produced a collision that was not there."""
    x0, y0, x1, y1 = bbox
    cw, ch = w / 2, h / 2
    pts = [(x0 - cw, y0 - ch), (x1 - cw, y0 - ch), (x1 - cw, y1 - ch), (x0 - cw, y1 - ch)]
    return max(math.hypot(px, py) for px, py in pts)


def _solid_points(mask):
    """Every drawn pixel's offset from the canvas centre, as two arrays."""
    import numpy as np
    a = np.array(mask)
    ys, xs = np.nonzero(a)
    return xs - mask.width / 2.0, ys - mask.height / 2.0


def exact_extent(mask, spinning, sway_deg, float_px=11.0):
    """Vertical range the motif really reaches, from occupied pixels only.

    spinning: a full turn sweeps every point through a circle, so the reach is the largest
    radius of any drawn pixel. swaying: evaluate the real rotation at both extremes.
    """
    import numpy as np
    dx, dy = _solid_points(mask)
    if len(dx) == 0:
        return None
    if spinning:
        reach = float(np.sqrt(dx * dx + dy * dy).max())
        return -reach - float_px, reach + float_px
    lows, highs = [], []
    for deg in (sway_deg, -sway_deg):
        r = math.radians(deg)
        y = dx * math.sin(r) + dy * math.cos(r)
        lows.append(float(y.min()))
        highs.append(float(y.max()))
    return min(lows) - float_px, max(highs) + float_px


def main() -> int:
    import json
    with open(CONTENT, encoding="utf-8") as fh:
        scenes = json.load(fh)["scenes"]
    bad = 0

    for i, scene in enumerate(scenes):
        headline = cards.shape_for_display(scene["subtitle"])
        kicker = cards.shape_for_display(scene["kicker"])
        hf = cards.fit_font(cards.FONT_BOLD, headline, 1280, 120)
        kf = cards.fit_font(cards.FONT_REG, kicker, 1220, 56)
        hb = box(headline, hf, cards.TEXT_CX, cards.HEADLINE_Y)
        kb = box(kicker, kf, cards.TEXT_CX, cards.KICKER_Y)

        problems = []
        for name, b in (("headline", hb), ("kicker", kb)):
            if b[0] < 96 or b[2] > cards.W - 96:
                problems.append(f"{name} horizontal overflow {b[0]:.0f}..{b[2]:.0f}")
        if hb[3] > cards.RULE_Y - 6:
            problems.append(f"headline bottom {hb[3]:.0f} hits the rule at {cards.RULE_Y}")
        if hb[3] > kb[1] - 4:
            problems.append(f"headline bottom {hb[3]:.0f} overlaps kicker top {kb[1]:.0f}")
        if kb[3] > CAPTION_TOP - 6:
            problems.append(f"kicker bottom {kb[3]:.0f} reaches the caption band at {CAPTION_TOP}")
        if min(hb[0], kb[0]) < CHAR_ZONE[1]:
            problems.append(f"text left edge {min(hb[0], kb[0]):.0f} enters the character "
                            f"column (ends at {CHAR_ZONE[1]})")

        # motif: real alpha bbox, expanded by the motion it will get
        motif_note = ""
        if FRAMES:
            path = os.path.join(FRAMES, f"{i:02d}_{scene['id']}_motif.png")
            if os.path.exists(path):
                m = Image.open(path)
                # The motif layer carries a soft accent halo behind the artwork. Its alpha
                # fades to almost nothing across a wide area, so a plain getbbox() measures
                # the glow and reports a collision that is only light. Threshold first: what
                # matters is where the drawn shape is, not where the light reaches.
                solid = m.getchannel("A").point(lambda v: 255 if v > 90 else 0)
                ab = solid.getbbox()
                if ab:
                    kind = cards.MOTIFS[i % len(cards.MOTIFS)]
                    spinning = kind in cards.SPINNING
                    span = exact_extent(solid, spinning, SWAY_DEG)
                    if span:
                        top = cards.MOTIF_CY + span[0]
                        bottom = cards.MOTIF_CY + span[1]
                        motion = "full turn" if spinning else "sway"
                        if bottom > hb[1] - 8:
                            problems.append(f"motif bottom {bottom:.0f} ({motion}) reaches "
                                            f"headline top {hb[1]:.0f}")
                        if top < 62:
                            problems.append(f"motif top {top:.0f} ({motion}) breaks the frame")
                        motif_note = f"motif y {top:>5.0f}..{bottom:<5.0f} ({motion})"

        status = "OK " if not problems else "BAD"
        if problems:
            bad += 1
        print(f"  {status} {scene['id']:<4} headline x {hb[0]:>5.0f}..{hb[2]:<5.0f} "
              f"y {hb[1]:>5.0f}..{hb[3]:<5.0f} | kicker y {kb[1]:>5.0f}..{kb[3]:<5.0f} | "
              f"{motif_note}")
        for p in problems:
            print(f"        -> {p}")

    print(f"\n{len(scenes)} cards checked, {bad} with layout problems")
    return 1 if bad else 0


sys.exit(main())
