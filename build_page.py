#!/usr/bin/env python3
"""Draw the front page for Friday 4 December 2026 as a 1024x1024 PNG.

All artwork is drawn with Pillow shapes/gradients/text -- no photos,
no network images. Stories verified against live news reporting of
3 December 2026 (AFP, Al Jazeera, AP, BBC, Copernicus, Reuters,
Deutsche Welle): the lead adds Thursday's follow-up missile strike
on a Kyiv shopping centre, and the Nvidia item carries Huang's
Thursday Senate admission that chips are being smuggled to China.
Run: python3 build_page.py  ->  writes entry.png next to this file.
"""

import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024
PAPER = (247, 243, 234)
INK = (22, 22, 22)
RED = (176, 30, 30)
GREY = (90, 88, 82)
LIGHT_GREY = (120, 118, 110)
RULE = (60, 58, 52)

SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, fnt, max_w):
    """Greedy word wrap; returns list of lines that fit max_w."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(draw, x, y, text, fnt, max_w, fill, leading=None):
    """Draw wrapped text; returns y just below the last line."""
    if leading is None:
        leading = int(fnt.size * 1.22)
    for line in wrap(draw, text, fnt, max_w):
        draw.text((x, y), line, font=fnt, fill=fill)
        y += leading
    return y


def vgrad(draw, box, top, bottom):
    """Vertical gradient fill inside box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    h = max(1, y1 - y0)
    for i in range(h):
        t = i / h
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        draw.line([(x0, y0 + i), (x1, y0 + i)], fill=c)


def flame(draw, cx, cy, r):
    """Layered fireball: jagged orange flame, yellow heart, bright core.

    Unlike a regular starburst, the spikes use uneven lengths so the
    shape reads as fire, not a sun.
    """
    import math
    # uneven spike lengths, fixed so two runs draw identically
    lens = [1.00, 0.62, 0.88, 0.55, 0.97, 0.66, 0.82, 0.50,
            0.94, 0.60, 0.86, 0.58, 0.99, 0.64, 0.84, 0.52]
    for scale, color in ((1.00, (255, 110, 20)),
                         (0.62, (255, 170, 40)),
                         (0.34, (255, 222, 110))):
        pts = []
        for i, ln in enumerate(lens):
            ang = i * math.pi / 8 - math.pi / 2
            rr = r * scale * ln
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        draw.polygon(pts, fill=color)
    draw.ellipse([cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16],
                 fill=(255, 244, 190))


# ---------------------------------------------------------------- lead art
def art_kyiv(draw, x0, y0, x1, y1):
    vgrad(draw, (x0, y0, x1, y1), (28, 32, 64), (196, 96, 44))
    # distant skyline
    base = y1 - 90
    heights = [120, 90, 150, 70, 130, 100, 160, 85, 110]
    bw = (x1 - x0) // len(heights)
    for i, hh in enumerate(heights):
        bx = x0 + i * bw
        draw.rectangle([bx + 4, base - hh + 40, bx + bw - 4, y1 - 40],
                       fill=(30, 30, 46))
        for wy in range(base - hh + 52, y1 - 52, 18):
            for wx in (bx + 10, bx + bw - 18):
                if (wx + wy) % 3 == 0:
                    draw.rectangle([wx, wy, wx + 5, wy + 7], fill=(255, 214, 120))
    # fireballs over the skyline (jagged flames, not suns)
    flame(draw, x0 + 350, y0 + 150, 58)
    flame(draw, x0 + 88, y0 + 118, 30)
    # smoke plume rising from the main fireball
    for sx, sy, sr in [(318, 64, 22), (352, 46, 28), (388, 66, 20),
                       (72, 52, 16), (104, 36, 20)]:
        draw.ellipse([x0 + sx - sr, y0 + sy - sr, x0 + sx + sr, y0 + sy + sr],
                     fill=(70, 68, 72))
    # German flag on a pole planted on a rooftop (building 2, top = base-110)
    px, py = x0 + 130, base - 110
    draw.line([(px, py), (px, py - 62)], fill=(20, 20, 20), width=4)
    draw.rectangle([px, py - 62, px + 58, py - 47], fill=(0, 0, 0))
    draw.rectangle([px, py - 47, px + 58, py - 32], fill=(221, 0, 0))
    draw.rectangle([px, py - 32, px + 58, py - 17], fill=(255, 206, 0))
    # caption bar
    draw.rectangle([x0, y1 - 40, x1, y1], fill=(18, 18, 22))
    draw.text((x0 + 12, y1 - 32),
              "KYIV — SMOKE RISES AFTER OVERNIGHT STRIKES",
              font=font(SANS_B, 15), fill=(255, 255, 255))


# ---------------------------------------------------------------- grid art
def art_flags(draw, x0, y0, x1, y1):
    """China and North Korea flags on poles, hall colonnade below."""
    vgrad(draw, (x0, y0, x1, y1), (214, 226, 238), (176, 190, 205))
    # China flag
    draw.rectangle([x0 + 28, y0 + 12, x0 + 128, y0 + 62], fill=(222, 41, 16))
    draw.ellipse([x0 + 40, y0 + 20, x0 + 58, y0 + 38], fill=(255, 222, 0))
    for sx, sy in [(70, 20), (80, 28), (80, 40), (70, 48)]:
        draw.ellipse([x0 + sx, y0 + sy, x0 + sx + 6, y0 + sy + 6],
                     fill=(255, 222, 0))
    draw.line([(x0 + 28, y0 + 12), (x0 + 28, y0 + 92)], fill=(60, 50, 40),
              width=3)
    # North Korea flag
    fy = y0 + 12
    draw.rectangle([x0 + 168, fy, x0 + 268, fy + 12], fill=(36, 72, 160))
    draw.rectangle([x0 + 168, fy + 12, x0 + 268, fy + 18], fill=(255, 255, 255))
    draw.rectangle([x0 + 168, fy + 18, x0 + 268, fy + 32], fill=(200, 30, 40))
    draw.rectangle([x0 + 168, fy + 32, x0 + 268, fy + 38], fill=(255, 255, 255))
    draw.rectangle([x0 + 168, fy + 38, x0 + 268, fy + 50], fill=(36, 72, 160))
    draw.ellipse([x0 + 196, fy + 10, x0 + 240, fy + 40], fill=(255, 255, 255))
    draw.ellipse([x0 + 206, fy + 16, x0 + 230, fy + 34], fill=(200, 30, 40))
    draw.line([(x0 + 168, fy), (x0 + 168, y0 + 92)], fill=(60, 50, 40), width=3)
    # colonnade
    draw.rectangle([x0, y1 - 16, x1, y1], fill=(120, 40, 36))
    for i in range(7):
        cx = x0 + 18 + i * 44
        draw.rectangle([cx, y1 - 34, cx + 14, y1 - 16], fill=(232, 222, 200))


def art_chip(draw, x0, y0, x1, y1):
    """AI chip with circuit traces on dark green."""
    draw.rectangle([x0, y0, x1, y1], fill=(14, 60, 40))
    for i in range(6):
        yy = y0 + 12 + i * 15
        draw.line([(x0 + 8, yy), (x0 + 60, yy)], fill=(34, 130, 90), width=2)
        draw.line([(x1 - 8, yy), (x1 - 60, yy)], fill=(34, 130, 90), width=2)
    # chip
    cx0, cy0, cx1, cy1 = x0 + 108, y0 + 18, x1 - 108, y1 - 18
    draw.rectangle([cx0, cy0, cx1, cy1], fill=(20, 24, 30))
    draw.rectangle([cx0 + 10, cy0 + 10, cx1 - 10, cy1 - 10],
                   outline=(0, 200, 130), width=3)
    for i in range(5):
        xx = cx0 + 22 + i * 18
        draw.line([(xx, cy0), (xx, cy0 + 10)], fill=(0, 200, 130), width=3)
        draw.line([(xx, cy1 - 10), (xx, cy1)], fill=(0, 200, 130), width=3)
    draw.text(((cx0 + cx1) / 2 - 22, (cy0 + cy1) / 2 - 14), "AI",
              font=font(SANS_B, 30), fill=(0, 220, 140))


def art_climate(draw, x0, y0, x1, y1):
    """Thermometer, sun and warming globe."""
    vgrad(draw, (x0, y0, x1, y1), (168, 208, 235), (240, 226, 190))
    # sun
    sx, sy = x0 + 52, y0 + 34
    draw.ellipse([sx - 20, sy - 20, sx + 20, sy + 20], fill=(255, 176, 32))
    import math
    for i in range(8):
        ang = i * math.pi / 4
        draw.line([(sx + 26 * math.cos(ang), sy + 26 * math.sin(ang)),
                   (sx + 36 * math.cos(ang), sy + 36 * math.sin(ang))],
                  fill=(255, 176, 32), width=4)
    # globe
    gx, gy, gr = x0 + 192, y0 + 58, 36
    draw.ellipse([gx - gr, gy - gr, gx + gr, gy + gr], fill=(52, 120, 200))
    draw.ellipse([gx - 26, gy - 22, gx + 2, gy + 2], fill=(86, 170, 90))
    draw.ellipse([gx + 4, gy + 6, gx + 30, gy + 30], fill=(86, 170, 90))
    # thermometer
    tx = x1 - 46
    draw.rounded_rectangle([tx - 9, y0 + 12, tx + 9, y1 - 26], radius=9,
                           fill=(255, 255, 255), outline=(150, 40, 40), width=3)
    draw.ellipse([tx - 15, y1 - 38, tx + 15, y1 - 8], fill=(200, 30, 30))
    draw.rectangle([tx - 5, y0 + 26, tx + 5, y1 - 24], fill=(220, 50, 40))
    # rising heat arrow
    draw.line([(x0 + 130, y1 - 18), (x0 + 130, y0 + 70)], fill=(200, 30, 30),
              width=5)
    draw.polygon([(x0 + 118, y0 + 72), (x0 + 142, y0 + 72), (x0 + 130, y0 + 54)],
                 fill=(200, 30, 30))


def art_buffett(draw, x0, y0, x1, y1):
    """Dignified flat portrait: grey-haired man with glasses, suit, tie."""
    vgrad(draw, (x0, y0, x1, y1), (232, 222, 200), (210, 196, 168))
    cx = (x0 + x1) // 2
    # shoulders / suit
    draw.pieslice([cx - 78, y1 - 52, cx + 78, y1 + 60], 180, 360,
                  fill=(38, 48, 66))
    draw.polygon([(cx - 16, y1 - 46), (cx, y1 - 20), (cx + 16, y1 - 46),
                  (cx + 8, y1), (cx - 8, y1)], fill=(255, 255, 255))
    draw.polygon([(cx - 6, y1 - 26), (cx + 6, y1 - 26), (cx + 10, y1),
                  (cx - 10, y1)], fill=(150, 30, 30))
    # neck + head
    draw.rectangle([cx - 14, y0 + 52, cx + 14, y0 + 74], fill=(232, 190, 150))
    draw.ellipse([cx - 30, y0 + 8, cx + 30, y0 + 68], fill=(238, 200, 162))
    # grey hair
    draw.pieslice([cx - 30, y0 + 8, cx + 30, y0 + 44], 180, 360,
                  fill=(226, 226, 226))
    draw.pieslice([cx - 30, y0 + 8, cx + 30, y0 + 30], 180, 360,
                  fill=(200, 200, 200))
    # glasses
    draw.ellipse([cx - 26, y0 + 34, cx - 4, y0 + 52], outline=(30, 30, 30),
                 width=3)
    draw.ellipse([cx + 4, y0 + 34, cx + 26, y0 + 52], outline=(30, 30, 30),
                 width=3)
    draw.line([(cx - 4, y0 + 42), (cx + 4, y0 + 42)], fill=(30, 30, 30),
              width=3)
    # smile
    draw.arc([cx - 10, y0 + 52, cx + 10, y0 + 64], 20, 160, fill=(120, 60, 50),
             width=2)


def art_bulldozer(draw, x0, y0, x1, y1):
    """Bulldozer beside rubble, olive branch."""
    vgrad(draw, (x0, y0, x1, y1), (238, 228, 205), (214, 198, 168))
    gy = y1 - 14
    draw.rectangle([x0, gy, x1, y1], fill=(150, 132, 100))
    # rubble pile
    draw.polygon([(x0 + 8, gy), (x0 + 60, y0 + 62), (x0 + 118, gy)],
                 fill=(140, 136, 128))
    draw.polygon([(x0 + 34, gy), (x0 + 78, y0 + 74), (x0 + 128, gy)],
                 fill=(110, 106, 100))
    # bulldozer body
    bx = x0 + 150
    draw.rectangle([bx, y0 + 44, bx + 96, y0 + 74], fill=(240, 180, 40))
    draw.rectangle([bx + 12, y0 + 20, bx + 56, y0 + 46], fill=(240, 180, 40))
    draw.rectangle([bx + 20, y0 + 26, bx + 48, y0 + 44], fill=(180, 220, 235))
    draw.rectangle([bx, y0 + 72, bx + 96, y0 + 92], fill=(40, 40, 40))
    for i in range(4):
        draw.ellipse([bx + 8 + i * 22, y0 + 76, bx + 24 + i * 22, y0 + 88],
                     fill=(90, 90, 90))
    # blade
    draw.polygon([(bx + 100, y0 + 44), (bx + 128, y0 + 52), (bx + 128, y0 + 92),
                  (bx + 100, y0 + 92)], fill=(180, 180, 180))
    # olive branch
    draw.line([(x0 + 268, y0 + 14), (x0 + 296, y0 + 44)], fill=(90, 130, 60),
              width=3)
    for dx, dy in [(270, 18), (278, 28), (286, 38)]:
        draw.ellipse([x0 + dx, y0 + dy, x0 + dx + 12, y0 + dy + 6],
                     fill=(110, 160, 70))


def art_sudan(draw, x0, y0, x1, y1):
    """Simplified Africa with Sudan marked, desert tones."""
    vgrad(draw, (x0, y0, x1, y1), (244, 232, 205), (226, 200, 160))
    # simplified Africa outline
    pts = [(150, 6), (196, 10), (226, 30), (238, 62), (214, 84),
           (196, 78), (180, 96), (160, 92), (138, 66), (118, 58),
           (112, 34), (128, 14)]
    pts = [(x0 + px * 0.9, y0 + py * 0.95) for px, py in pts]
    draw.polygon(pts, fill=(196, 150, 96), outline=(120, 84, 50))
    # Sudan marker (north-east of the continent)
    mx, my = x0 + 208, y0 + 34
    draw.ellipse([mx - 9, my - 9, mx + 9, my + 9], fill=(176, 30, 30))
    draw.ellipse([mx - 3, my - 3, mx + 3, my + 3], fill=(255, 255, 255))
    # dashed withdrawal arrow pointing away
    for i in range(4):
        ax = x0 + 238 + i * 12
        draw.line([(ax, y0 + 76), (ax + 7, y0 + 76)], fill=(90, 80, 70),
                  width=3)
    draw.polygon([(x0 + 288, y0 + 70), (x0 + 288, y0 + 82), (x0 + 298, y0 + 76)],
                 fill=(90, 80, 70))
    draw.text((x0 + 10, y1 - 20), "SUDAN", font=font(SANS_B, 14),
              fill=(120, 84, 50))


# ---------------------------------------------------------------- page
STORIES = [
    ("CHINA · NORTH KOREA", "Xi and Kim pledge closer ties",
     "Kim's first state visit to Beijing ends with a vow to deepen "
     "cooperation.",
     art_flags),
    ("TECHNOLOGY", "Nvidia chief grilled over China chips",
     "Huang tells senators computers with Nvidia chips are being "
     "smuggled to China.",
     art_chip),
    ("CLIMATE", "November breaks the 2°C warming mark",
     "Global temperatures averaged 2.05°C above pre-industrial levels, "
     "Copernicus says.",
     art_climate),
    ("BUSINESS", "Warren Buffett dies aged 96",
     "Tributes pour in for the Berkshire Hathaway investor, praised by "
     "Obama and Clinton.",
     art_buffett),
    ("MIDDLE EAST", "Israel razes six settler outposts",
     "The army acts after arson attacks on West Bank churches drew the "
     "Pope's rebuke.",
     art_bulldozer),
    ("AFRICA · GULF", "UAE quits Sudan peace group",
     "Abu Dhabi pulls out of the US-led effort as attempts to end "
     "Sudan's war falter.",
     art_sudan),
]


def build():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    # outer frame
    d.rectangle([6, 6, W - 7, H - 7], outline=RULE, width=3)

    # ---- masthead
    d.text((W // 2, 10), "THE WORLD TODAY", font=font(SERIF_B, 62),
           fill=INK, anchor="ma")
    d.line([(24, 90), (W - 24, 90)], fill=RULE, width=2)
    d.text((W // 2, 98), "FRIDAY, 4 DECEMBER 2026", font=font(SANS_B, 32),
           fill=RED, anchor="ma")
    d.line([(24, 142), (W - 24, 142)], fill=RULE, width=3)

    # ---- lead story
    lx0, ly0, lx1, ly1 = 24, 152, 500, 492
    art_kyiv(d, lx0, ly0, lx1, ly1)
    tx = 516
    d.text((tx, 154), "UKRAINE — LEAD STORY", font=font(SANS_B, 20), fill=RED)
    y = draw_wrapped(d, tx, 184,
                     "Russian strikes kill at least 24 across Ukraine",
                     font(SERIF_B, 40), 484, INK, leading=46)
    y = draw_wrapped(d, tx, y + 10,
                     "Strikes hit Kyiv, damaging the German embassy; 10 of "
                     "the dead were in the Kyiv area. A day later a missile "
                     "hit a Kyiv shopping centre, killing at least four, as "
                     "Germany summoned Russia's ambassador.",
                     font(SANS, 20), 484, (40, 40, 40), leading=26)
    d.text((tx, 456), "Sources: BBC, AFP, Reuters",
           font=font(SANS, 15), fill=LIGHT_GREY)

    # ---- grid of six stories
    cell_w, cell_h = 312, 208
    gap_x, gap_y = 20, 12
    gx0, gy0 = 24, 504
    for i, (kicker, head, summ, art) in enumerate(STORIES):
        col, row = i % 3, i // 3
        cx = gx0 + col * (cell_w + gap_x)
        cy = gy0 + row * (cell_h + gap_y)
        art(d, cx, cy, cx + cell_w, cy + 84)
        d.text((cx, cy + 90), kicker, font=font(SANS_B, 15), fill=RED)
        yy = draw_wrapped(d, cx, cy + 108, head, font(SANS_B, 21), cell_w,
                          INK, leading=24)
        draw_wrapped(d, cx, yy + 2, summ, font(SANS, 16), cell_w,
                     (40, 40, 40), leading=19)

    # ---- also today strip (kept clear of the bottom frame)
    sy = 938
    d.line([(24, sy), (W - 24, sy)], fill=RULE, width=2)
    d.text((24, sy + 10), "ALSO TODAY", font=font(SANS_B, 19), fill=RED)
    draw_wrapped(d, 24, sy + 34,
                 "Ford recalls 704,000 vehicles in the US over a "
                 "carbon-monoxide leak  ·  US Supreme Court split on "
                 "assault-weapons bans  ·  Ukraine fires hundreds of drones "
                 "into Russia  ·  Australia beat England by 33 runs in the "
                 "T20",
                 font(SANS, 16), 976, (40, 40, 40), leading=20)

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    img.save(out, "PNG", optimize=True)
    print("wrote", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    build()
