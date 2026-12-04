#!/usr/bin/env python3
"""Render the Friday 4 December 2026 front page as a 1024x1024 PNG.

Every mark on the page is drawn with Pillow primitives -- flat shapes,
blends and text -- so the entry needs no photographs and no network
access. The six stories and the lead were checked against live wire
reporting from 3 December 2026 (AFP, Al Jazeera, AP, BBC, Copernicus,
Reuters, Deutsche Welle): the lead carries Thursday's follow-up strike
on a Kyiv shopping centre, and the technology item carries Huang's
Thursday Senate admission about smuggled Nvidia chips.

Run:  python3 build_page.py   ->   writes entry.png beside this file.
"""

import math
import os
from dataclasses import dataclass
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

PAGE = 1024
MARGIN = 24
FRAME = 6

PAPER_TONE = (247, 243, 234)
INK_COLOUR = (22, 22, 22)
BODY_COLOUR = (40, 40, 40)
ACCENT = (176, 30, 30)
MUTED = (90, 88, 82)
FAINT = (120, 118, 110)
RULE_COLOUR = (60, 58, 52)
BAND_TONE = (233, 229, 217)

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
SERIF_BOLD = os.path.join(FONT_DIR, "DejaVuSerif-Bold.ttf")
SERIF_REG = os.path.join(FONT_DIR, "DejaVuSerif.ttf")
SANS_BOLD = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")
SANS_REG = os.path.join(FONT_DIR, "DejaVuSans.ttf")

MASTHEAD = "THE WORLD TODAY"
DATELINE = "FRIDAY, 4 DECEMBER 2026"
LEAD_KICKER = "UKRAINE — LEAD STORY"
LEAD_HEADLINE = "Russian strikes kill at least 24 across Ukraine"
LEAD_BODY = ("Strikes hit Kyiv, damaging the German embassy; 10 of the dead "
             "were in the Kyiv area. A day later a missile hit a Kyiv "
             "shopping centre, killing at least four, as Germany summoned "
             "Russia's ambassador.")
LEAD_SOURCES = "Sources: BBC, AFP, Reuters"
CAPTION_KYIV = "KYIV — SMOKE RISES AFTER OVERNIGHT STRIKES"
ALSO_TODAY = ("Ford recalls 704,000 vehicles in the US over a "
              "carbon-monoxide leak  ·  US Supreme Court split on "
              "assault-weapons bans  ·  Ukraine fires hundreds of drones "
              "into Russia  ·  Australia beat England by 33 runs in the "
              "T20")


# ------------------------------------------------------------------ fonts
_FONT_CACHE = {}


def load_font(path, size):
    """Truetype font, cached so the same face/size is loaded once."""
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


# ------------------------------------------------------------- primitives
def vertical_shade(canvas, box, top, bottom):
    """Fill box with a smooth top-to-bottom blend of two colours."""
    x0, y0, x1, y1 = box
    span = max(1, y1 - y0)
    shades = [tuple(round(top[c] + (bottom[c] - top[c]) * i / span)
                    for c in range(3)) for i in range(span)]
    for i, colour in enumerate(shades):
        canvas.line([(x0, y0 + i), (x1, y0 + i)], fill=colour)


def star5(canvas, cx, cy, outer, fill, inner=None, tilt=-90.0):
    """Five-pointed star centred at (cx, cy)."""
    if inner is None:
        inner = outer * 0.42
    points = []
    for k in range(10):
        radius = outer if k % 2 == 0 else inner
        angle = math.radians(tilt + k * 36.0)
        points.append((cx + radius * math.cos(angle),
                       cy + radius * math.sin(angle)))
    canvas.polygon(points, fill=fill)


def flame_shape(canvas, cx, cy, size, palette):
    """Teardrop flame: round base, tongue rising to a point, hot core."""
    outer, mid, core = palette
    for scale, colour in ((1.0, outer), (0.62, mid), (0.32, core)):
        r = size * scale
        canvas.ellipse([cx - r, cy - r * 0.7, cx + r, cy + r * 0.7],
                       fill=colour)
        canvas.polygon([(cx - r * 0.85, cy - r * 0.1),
                        (cx + r * 0.85, cy - r * 0.1),
                        (cx + r * 0.12, cy - r * 1.5)], fill=colour)
    canvas.ellipse([cx - size * 0.10, cy - size * 0.10,
                    cx + size * 0.10, cy + size * 0.10],
                   fill=(255, 246, 200))


def _wrap_lines(canvas, text, fnt, width):
    """Split text into lines that fit width, measured with textlength."""
    words = text.split()
    lines, start = [], 0
    while start < len(words):
        end = start + 1
        while end <= len(words):
            trial = " ".join(words[start:end])
            if canvas.textlength(trial, font=fnt) > width:
                break
            end += 1
        if end - 1 == start:
            # A single word alone overflows: keep it rather than looping.
            end = start + 2
        lines.append(" ".join(words[start:end - 1]))
        start = end - 1
    return lines


def flow_text(canvas, x, y, text, fnt, width, fill, leading=None):
    """Lay text out word by word inside width; return the y below it."""
    if leading is None:
        leading = round(fnt.size * 1.22)
    cursor = y
    for line in _wrap_lines(canvas, text, fnt, width):
        canvas.text((x, cursor), line, font=fnt, fill=fill)
        cursor += leading
    return cursor


def centred(canvas, cx, y, text, fnt, fill):
    """Draw text centred on cx at height y."""
    canvas.text((cx, y), text, font=fnt, fill=fill, anchor="ma")


def rule(canvas, y, x0=MARGIN, x1=PAGE - MARGIN, colour=RULE_COLOUR,
         width=2):
    """Horizontal rule across the page (or a slice of it)."""
    canvas.line([(x0, y), (x1, y)], fill=colour, width=width)


# -------------------------------------------------------------- panel book
@dataclass
class Story:
    """One grid story: its labels, its deck, and its artwork key."""
    kicker: str
    headline: str
    deck: str
    art: str


PANEL_BOOK = {}


def panel(key):
    """Register an artwork painter under key in the panel book."""
    def wrap_fn(fn):
        PANEL_BOOK[key] = fn
        return fn
    return wrap_fn


def paint_panel(canvas, key, box):
    """Paint the registered artwork for key inside box (x0, y0, x1, y1)."""
    PANEL_BOOK[key](canvas, *box)


# ---------------------------------------------------------------- lead art
@panel("kyiv")
def paint_kyiv(canvas, x0, y0, x1, y1):
    vertical_shade(canvas, (x0, y0, x1, y1), (24, 28, 58), (198, 98, 46))
    ground = y1 - 84
    towers = [96, 142, 78, 168, 108, 138, 82, 156, 118, 92]
    slot = (x1 - x0) // len(towers)
    for idx, height in enumerate(towers):
        bx = x0 + idx * slot
        canvas.rectangle([bx + 5, ground - height, bx + slot - 5, y1 - 40],
                         fill=(28, 28, 44))
        for wy in range(ground - height + 14, y1 - 52, 20):
            for wx in (bx + 12, bx + slot - 20):
                if (wx * 7 + wy * 3) % 5 < 2:
                    canvas.rectangle([wx, wy, wx + 5, wy + 6],
                                     fill=(255, 214, 120))
    flame_shape(canvas, x0 + 296, y0 + 178, 54,
                ((255, 104, 16), (255, 168, 38), (255, 220, 105)))
    flame_shape(canvas, x0 + 118, y0 + 138, 27,
                ((255, 104, 16), (255, 168, 38), (255, 220, 105)))
    for sx, sy, sr in [(268, 66, 20), (300, 44, 26), (336, 68, 18),
                       (96, 58, 15), (128, 40, 19)]:
        canvas.ellipse([x0 + sx - sr, y0 + sy - sr, x0 + sx + sr, y0 + sy + sr],
                       fill=(72, 70, 74))
    # German flag on the fourth tower, pole planted on its roof.
    px = x0 + 3 * slot + slot // 2
    py = ground - towers[3]
    canvas.line([(px, py), (px, py - 58)], fill=(18, 18, 18), width=4)
    for j, stripe in enumerate(((0, 0, 0), (221, 0, 0), (255, 206, 0))):
        canvas.rectangle([px, py - 58 + j * 15, px + 56, py - 43 + j * 15],
                         fill=stripe)
    canvas.rectangle([x0, y1 - 40, x1, y1], fill=(16, 16, 20))
    canvas.text((x0 + 12, y1 - 32), CAPTION_KYIV,
                font=load_font(SANS_BOLD, 15), fill=(255, 255, 255))


# ---------------------------------------------------------------- grid art
@panel("flags")
def paint_flags(canvas, x0, y0, x1, y1):
    """China and North Korea flags on poles, hall colonnade below."""
    vertical_shade(canvas, (x0, y0, x1, y1), (216, 228, 240), (178, 192, 206))
    # China: red field, one large star and four small stars.
    canvas.rectangle([x0 + 22, y0 + 10, x0 + 112, y0 + 54], fill=(222, 41, 16))
    star5(canvas, x0 + 40, y0 + 26, 10, (255, 222, 0))
    for sx, sy in [(66, 18), (76, 26), (76, 36), (66, 44)]:
        star5(canvas, x0 + sx, y0 + sy, 4, (255, 222, 0))
    canvas.line([(x0 + 22, y0 + 10), (x0 + 22, y0 + 74)],
                fill=(58, 48, 38), width=3)
    # North Korea: five stripes with a disc and star at the centre.
    fy = y0 + 8
    stripe_rows = [(10, (36, 72, 160)), (5, (255, 255, 255)),
                   (16, (200, 30, 40)), (5, (255, 255, 255)),
                   (10, (36, 72, 160))]
    cursor = fy
    for height, colour in stripe_rows:
        canvas.rectangle([x0 + 158, cursor, x0 + 258, cursor + height],
                         fill=colour)
        cursor += height
    canvas.ellipse([x0 + 188, fy + 8, x0 + 232, fy + 38],
                   fill=(255, 255, 255))
    canvas.ellipse([x0 + 198, fy + 14, x0 + 222, fy + 32],
                   fill=(200, 30, 40))
    star5(canvas, x0 + 210, fy + 23, 7, (255, 255, 255))
    canvas.line([(x0 + 158, fy), (x0 + 158, y0 + 74)],
                fill=(58, 48, 38), width=3)
    # Colonnade: entablature, six pillars, plinth.
    canvas.rectangle([x0, y1 - 14, x1, y1], fill=(118, 38, 34))
    canvas.rectangle([x0, y1 - 20, x1, y1 - 14], fill=(232, 222, 200))
    for i in range(6):
        px = x0 + 22 + i * 46
        canvas.rectangle([px, y1 - 36, px + 13, y1 - 20],
                         fill=(232, 222, 200))


@panel("chip")
def paint_chip(canvas, x0, y0, x1, y1):
    """AI chip with elbow circuit traces on dark green."""
    canvas.rectangle([x0, y0, x1, y1], fill=(12, 52, 38))
    # Elbow traces running in from both sides, ending in solder dots.
    for i in range(5):
        yy = y0 + 12 + i * 13
        canvas.line([(x0 + 6, yy), (x0 + 52, yy), (x0 + 52, yy + 7)],
                    fill=(36, 132, 92), width=2)
        canvas.line([(x1 - 6, yy), (x1 - 52, yy), (x1 - 52, yy + 7)],
                    fill=(36, 132, 92), width=2)
        canvas.ellipse([x0 + 49, yy + 4, x0 + 55, yy + 10],
                       fill=(0, 200, 130))
        canvas.ellipse([x1 - 55, yy + 4, x1 - 49, yy + 10],
                       fill=(0, 200, 130))
    # The chip itself, pins on all four sides.
    cx0, cy0, cx1, cy1 = x0 + 104, y0 + 14, x1 - 104, y1 - 14
    canvas.rectangle([cx0, cy0, cx1, cy1], fill=(18, 22, 28))
    canvas.rectangle([cx0 + 8, cy0 + 8, cx1 - 8, cy1 - 8],
                     outline=(0, 200, 130), width=3)
    for i in range(6):
        xx = cx0 + 18 + i * 14
        canvas.line([(xx, cy0), (xx, cy0 + 8)], fill=(0, 200, 130), width=3)
        canvas.line([(xx, cy1 - 8), (xx, cy1)], fill=(0, 200, 130), width=3)
    for i in range(3):
        yy = cy0 + 14 + i * 13
        canvas.line([(cx0, yy), (cx0 + 8, yy)], fill=(0, 200, 130), width=3)
        canvas.line([(cx1 - 8, yy), (cx1, yy)], fill=(0, 200, 130), width=3)
    label = "AI"
    label_w = canvas.textlength(label, font=load_font(SANS_BOLD, 28))
    canvas.text(((cx0 + cx1 - label_w) / 2, (cy0 + cy1) / 2 - 14), label,
                font=load_font(SANS_BOLD, 28), fill=(0, 220, 140))


@panel("climate")
def paint_climate(canvas, x0, y0, x1, y1):
    """Sun with triangular rays, warming globe, thermometer, heat arrow."""
    vertical_shade(canvas, (x0, y0, x1, y1), (170, 210, 236), (242, 228, 192))
    # Sun with triangular rays.
    sx, sy = x0 + 48, y0 + 30
    canvas.ellipse([sx - 17, sy - 17, sx + 17, sy + 17], fill=(255, 176, 32))
    for i in range(8):
        ang = math.radians(i * 45.0)
        bx = sx + 22 * math.cos(ang)
        by = sy + 22 * math.sin(ang)
        tx = sx + 34 * math.cos(ang)
        ty = sy + 34 * math.sin(ang)
        px = sx + 22 * math.cos(ang + 0.22)
        py = sy + 22 * math.sin(ang + 0.22)
        canvas.polygon([(bx, by), (tx, ty), (px, py)], fill=(255, 176, 32))
    # Globe with two landmasses and a highlight arc.
    gx, gy, gr = x0 + 186, y0 + 42, 30
    canvas.ellipse([gx - gr, gy - gr, gx + gr, gy + gr], fill=(52, 120, 200))
    canvas.ellipse([gx - 22, gy - 18, gx - 2, gy + 2], fill=(86, 170, 90))
    canvas.polygon([(gx + 2, gy + 2), (gx + 24, gy + 6), (gx + 18, gy + 24),
                    (gx + 2, gy + 22)], fill=(86, 170, 90))
    canvas.arc([gx - gr, gy - gr, gx + gr, gy + gr], 200, 320,
               fill=(255, 255, 255), width=2)
    # Thermometer on the right edge, mercury three-fifths up the tube.
    tx = x1 - 42
    canvas.rounded_rectangle([tx - 8, y0 + 10, tx + 8, y1 - 24], radius=8,
                             fill=(255, 255, 255), outline=(150, 40, 40),
                             width=3)
    canvas.ellipse([tx - 14, y1 - 36, tx + 14, y1 - 8], fill=(200, 30, 30))
    canvas.rectangle([tx - 4, y0 + 34, tx + 4, y1 - 22], fill=(220, 50, 40))
    for j in range(4):
        my = y0 + 22 + j * 12
        canvas.line([(tx + 8, my), (tx + 14, my)], fill=(150, 40, 40), width=2)
    # Zigzag heat arrow climbing from the lower left.
    path = [(x0 + 118, y1 - 16), (x0 + 118, y0 + 62), (x0 + 132, y0 + 62),
            (x0 + 132, y0 + 44)]
    canvas.line(path, fill=(200, 30, 30), width=5, joint="curve")
    canvas.polygon([(x0 + 120, y0 + 46), (x0 + 144, y0 + 46),
                    (x0 + 132, y0 + 28)], fill=(200, 30, 30))


@panel("buffett")
def paint_buffett(canvas, x0, y0, x1, y1):
    """Flat portrait: grey-haired man with round spectacles, suit, tie."""
    vertical_shade(canvas, (x0, y0, x1, y1), (234, 224, 202), (212, 198, 170))
    cx = (x0 + x1) // 2
    # Suit shoulders, white shirt front, red tie.
    canvas.polygon([(cx - 82, y1), (cx - 66, y1 - 44), (cx - 20, y1 - 52),
                    (cx + 20, y1 - 52), (cx + 66, y1 - 44), (cx + 82, y1)],
                   fill=(36, 46, 64))
    canvas.polygon([(cx - 14, y1 - 50), (cx, y1 - 24), (cx + 14, y1 - 50),
                    (cx + 7, y1), (cx - 7, y1)], fill=(250, 250, 250))
    canvas.polygon([(cx - 5, y1 - 30), (cx + 5, y1 - 30), (cx + 9, y1),
                    (cx - 9, y1)], fill=(148, 28, 28))
    # Neck and head.
    canvas.rectangle([cx - 13, y0 + 48, cx + 13, y0 + 76],
                     fill=(230, 188, 148))
    canvas.ellipse([cx - 29, y0 + 6, cx + 29, y0 + 66],
                   fill=(238, 200, 162))
    # Swept-back grey hair with a shaded edge.
    canvas.pieslice([cx - 29, y0 + 6, cx + 29, y0 + 40], 180, 360,
                    fill=(228, 228, 228))
    canvas.arc([cx - 29, y0 + 6, cx + 29, y0 + 40], 195, 345,
               fill=(198, 198, 198), width=3)
    # Round spectacles and a small smile.
    for sign in (-1, 1):
        ex = cx + sign * 15
        canvas.rounded_rectangle([ex - 12, y0 + 32, ex + 12, y0 + 50],
                                 radius=6, outline=(28, 28, 28), width=3)
    canvas.line([(cx - 3, y0 + 40), (cx + 3, y0 + 40)], fill=(28, 28, 28),
                width=3)
    canvas.arc([cx - 9, y0 + 50, cx + 9, y0 + 62], 15, 165,
               fill=(118, 58, 48), width=2)


@panel("bulldozer")
def paint_bulldozer(canvas, x0, y0, x1, y1):
    """Bulldozer beside a rubble heap, olive branch at top right."""
    vertical_shade(canvas, (x0, y0, x1, y1), (240, 230, 206), (216, 200, 170))
    ground = y1 - 12
    canvas.rectangle([x0, ground, x1, y1], fill=(148, 130, 98))
    # Rubble heap on the left, three overlapping slabs.
    canvas.polygon([(x0 + 6, ground), (x0 + 52, y0 + 46), (x0 + 108, ground)],
                   fill=(138, 134, 126))
    canvas.polygon([(x0 + 30, ground), (x0 + 72, y0 + 54), (x0 + 118, ground)],
                   fill=(108, 104, 98))
    canvas.polygon([(x0 + 58, y0 + 50), (x0 + 70, y0 + 42), (x0 + 82, y0 + 50)],
                   fill=(160, 156, 148))
    # Machine body, cab and window.
    bx = x0 + 146
    canvas.rectangle([bx, y0 + 36, bx + 92, y0 + 58], fill=(238, 178, 38))
    canvas.rectangle([bx + 10, y0 + 16, bx + 52, y0 + 38], fill=(238, 178, 38))
    canvas.rectangle([bx + 18, y0 + 22, bx + 44, y0 + 36],
                     fill=(178, 218, 234))
    # Track with four wheels.
    canvas.rounded_rectangle([bx - 2, y0 + 56, bx + 94, y0 + 72], radius=6,
                             fill=(38, 38, 38))
    for i in range(4):
        wx = bx + 8 + i * 21
        canvas.ellipse([wx, y0 + 60, wx + 12, y0 + 70], fill=(88, 88, 88))
    # Blade angled down to the ground.
    canvas.polygon([(bx + 94, y0 + 36), (bx + 122, y0 + 46),
                    (bx + 122, y0 + 72), (bx + 94, y0 + 72)],
                   fill=(178, 178, 178))
    canvas.line([(bx + 94, y0 + 36), (bx + 122, y0 + 46)],
                fill=(120, 120, 120), width=2)
    # Olive branch, stem with three pointed leaves.
    canvas.line([(x0 + 262, y0 + 10), (x0 + 292, y0 + 38)],
                fill=(88, 128, 58), width=3)
    for lx, ly in [(264, 14), (272, 24), (280, 34)]:
        canvas.polygon([(x0 + lx, y0 + ly), (x0 + lx + 14, y0 + ly + 2),
                        (x0 + lx + 2, y0 + ly + 10)], fill=(108, 158, 68))


@panel("sudan")
def paint_sudan(canvas, x0, y0, x1, y1):
    """Simplified Africa with Sudan ringed, dashed withdrawal arrow."""
    vertical_shade(canvas, (x0, y0, x1, y1), (246, 234, 206), (228, 202, 162))
    outline = [(148, 8), (192, 12), (220, 30), (234, 58), (212, 82),
               (194, 74), (178, 92), (158, 88), (136, 64), (116, 56),
               (110, 32), (126, 14)]
    scaled = [(x0 + px * 0.92, y0 + py * 0.78) for px, py in outline]
    canvas.polygon(scaled, fill=(198, 152, 98), outline=(122, 86, 52))
    # Sudan marker: red ring with a filled centre.
    mx, my = x0 + 204, y0 + 32
    canvas.ellipse([mx - 11, my - 11, mx + 11, my + 11],
                   outline=(176, 30, 30), width=3)
    canvas.ellipse([mx - 5, my - 5, mx + 5, my + 5], fill=(176, 30, 30))
    # Dashed arrow pointing away to the right.
    for i in range(4):
        ax = x0 + 236 + i * 12
        canvas.line([(ax, y0 + 66), (ax + 7, y0 + 66)], fill=(88, 78, 68),
                    width=3)
    canvas.polygon([(x0 + 286, y0 + 60), (x0 + 286, y0 + 72),
                    (x0 + 296, y0 + 66)], fill=(88, 78, 68))
    canvas.text((x0 + 10, y1 - 20), "SUDAN", font=load_font(SANS_BOLD, 14),
                fill=(122, 86, 52))


# ------------------------------------------------------------------- page
STORIES = [
    Story(kicker="CHINA · NORTH KOREA",
          headline="Xi and Kim pledge closer ties",
          deck=("Kim's first state visit to Beijing ends with a vow "
                "to deepen cooperation."),
          art="flags"),
    Story(kicker="TECHNOLOGY",
          headline="Nvidia chief grilled over China chips",
          deck=("Huang tells senators computers with Nvidia chips are "
                "being smuggled to China."),
          art="chip"),
    Story(kicker="CLIMATE",
          headline="November breaks the 2°C warming mark",
          deck=("Global temperatures averaged 2.05°C above pre-industrial "
                "levels, Copernicus says."),
          art="climate"),
    Story(kicker="BUSINESS",
          headline="Warren Buffett dies aged 96",
          deck=("Tributes pour in for the Berkshire Hathaway investor, "
                "praised by Obama and Clinton."),
          art="buffett"),
    Story(kicker="MIDDLE EAST",
          headline="Israel razes six settler outposts",
          deck=("The army acts after arson attacks on West Bank churches "
                "drew the Pope's rebuke."),
          art="bulldozer"),
    Story(kicker="AFRICA · GULF",
          headline="UAE quits Sudan peace group",
          deck=("Abu Dhabi pulls out of the US-led effort as attempts to "
                "end Sudan's war falter."),
          art="sudan"),
]


def build():
    img = Image.new("RGB", (PAGE, PAGE), PAPER_TONE)
    canvas = ImageDraw.Draw(img)
    canvas.rectangle([FRAME, FRAME, PAGE - FRAME - 1, PAGE - FRAME - 1],
                     outline=RULE_COLOUR, width=3)

    # ---- masthead
    centred(canvas, PAGE // 2, 10, MASTHEAD, load_font(SERIF_BOLD, 62),
            INK_COLOUR)
    rule(canvas, 90)
    centred(canvas, PAGE // 2, 98, DATELINE, load_font(SANS_BOLD, 32), ACCENT)
    rule(canvas, 142, width=3)

    # ---- lead story: artwork left, text right
    lead_box = (MARGIN, 152, 500, 480)
    paint_panel(canvas, "kyiv", lead_box)
    text_x = 516
    text_w = PAGE - MARGIN - text_x
    canvas.text((text_x, 154), LEAD_KICKER, font=load_font(SANS_BOLD, 20),
                fill=ACCENT)
    cursor = flow_text(canvas, text_x, 184, LEAD_HEADLINE,
                       load_font(SERIF_BOLD, 40), text_w, INK_COLOUR,
                       leading=46)
    cursor = flow_text(canvas, text_x, cursor + 10, LEAD_BODY,
                       load_font(SANS_REG, 20), text_w, BODY_COLOUR,
                       leading=26)
    canvas.text((text_x, 456), LEAD_SOURCES, font=load_font(SANS_REG, 15),
                fill=FAINT)

    # ---- grid of six stories
    cell_w, cell_h = 312, 198
    gap_x, gap_y = 20, 10
    grid_y0 = 492
    for index, story in enumerate(STORIES):
        col, row = index % 3, index // 3
        cx = MARGIN + col * (cell_w + gap_x)
        cy = grid_y0 + row * (cell_h + gap_y)
        paint_panel(canvas, story.art, (cx, cy, cx + cell_w, cy + 76))
        canvas.text((cx, cy + 82), story.kicker,
                    font=load_font(SANS_BOLD, 15), fill=ACCENT)
        after_head = flow_text(canvas, cx, cy + 100, story.headline,
                               load_font(SANS_BOLD, 20), cell_w, INK_COLOUR,
                               leading=23)
        flow_text(canvas, cx, after_head + 2, story.deck,
                  load_font(SANS_REG, 15), cell_w, BODY_COLOUR, leading=18)

    # ---- inside strip: one line naming every section in the paper
    strip_y0, strip_y1 = 908, 932
    canvas.rectangle([MARGIN, strip_y0, PAGE - MARGIN, strip_y1],
                     fill=BAND_TONE)
    rule(canvas, strip_y0, colour=RULE_COLOUR, width=1)
    rule(canvas, strip_y1, colour=RULE_COLOUR, width=1)
    inside = "INSIDE   " + "   ·   ".join(story.kicker for story in STORIES)
    strip_size = 14
    while strip_size > 10:
        strip_font = load_font(SANS_BOLD, strip_size)
        if canvas.textlength(inside, font=strip_font) <= PAGE - 2 * MARGIN - 20:
            break
        strip_size -= 1
    canvas.text((MARGIN + 10, strip_y0 + 5), inside, font=strip_font,
                fill=INK_COLOUR)

    # ---- also today strip (kept clear of the bottom frame)
    rule(canvas, 938)
    canvas.text((MARGIN, 946), "ALSO TODAY", font=load_font(SANS_BOLD, 19),
                fill=ACCENT)
    flow_text(canvas, MARGIN, 966, ALSO_TODAY, load_font(SANS_REG, 15),
              PAGE - 2 * MARGIN, BODY_COLOUR, leading=18)

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    img.save(out, "PNG", optimize=True)
    print("wrote", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    build()
