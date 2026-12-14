#!/usr/bin/env python3
"""Loaf Achieved: A Flour-Dusted Robot's First Sourdough.

One original picture, drawn procedurally with the Python standard
library only: a tiny earnest kitchen robot -- apron and face dusted
white, one glowing eye squinting with pride, the other squeezed shut
in joy -- hoists a hilariously lopsided sourdough loaf overhead on a
wooden board.  The loaf leans, sags and steams; flour clouds puff
around it; a tipped flour sack, rolling pin and warm oven tell how
the fight went.

The scene is rasterised at twice final size (rectangles, ellipses,
scanline polygons, capsule strokes, alpha blends and deterministic
speckle on a bytearray canvas), box-downsampled for anti-aliasing,
and written as a 1024x1024 PNG with zlib/struct.  No fonts, no
images, no randomness beyond a fixed-seed LCG: identical every run.
Output: /output/entry.png (override with ENTRY_PNG).
"""

import math
import os
import struct
import zlib

W = 1024
SS = 2
CW = CH = W * SS
canvas = bytearray(CW * CH * 3)
YOFF = 0          # vertical offset for a whole layer (the hoisted loaf)

# ---------------------------------------------------------------- palette
INK = (74, 44, 34)            # warm cocoa outline
WALL_TOP = (250, 214, 170)
WALL_BOT = (244, 184, 138)
FLOOR = (176, 116, 76)
FLOOR_DARK = (150, 94, 60)
WOOD = (196, 138, 88)
WOOD_DARK = (158, 104, 62)
CREAM = (255, 246, 226)
WHITE = (255, 253, 248)
FLOUR = (252, 248, 238)
SKY_TOP = (168, 216, 240)
SKY_BOT = (252, 232, 186)
SUN = (255, 206, 92)
LEAF = (96, 168, 96)
LEAF_DARK = (66, 132, 74)
MINT = (150, 214, 196)
MINT_DARK = (104, 178, 160)
MINT_LIGHT = (196, 238, 224)
SCREEN = (34, 62, 72)
EYE = (255, 196, 84)
CHEEK = (250, 150, 140)
APRON = (255, 250, 238)
APRON_SHADE = (238, 224, 198)
CORAL = (240, 116, 96)
CORAL_DARK = (214, 88, 72)
LOAF = (222, 158, 82)
LOAF_LIGHT = (244, 196, 122)
LOAF_DARK = (188, 120, 56)
CRUST = (168, 102, 48)
OVEN = (120, 128, 140)
OVEN_DARK = (88, 96, 110)
OVEN_GLOW = (255, 166, 72)
GLOW = (255, 226, 160)
RED = (216, 84, 76)
TEAL = (84, 168, 176)
MUSTARD = (240, 186, 84)
PINK = (246, 168, 188)


def _s(v):
    return int(round(v * SS))


def span(x0, x1, y, color):
    """Fill one horizontal run (final-image coordinates).

    Writes all SS supersampled rows the run covers, so the box
    downsample averages colour with colour, never with black.
    """
    a, b = max(0, _s(x0)), min(CW - 1, _s(x1))
    if b < a:
        return
    run = bytes(color) * (b - a + 1)
    for yy in range(_s(y + YOFF), _s(y + YOFF) + SS):
        if 0 <= yy < CH:
            row = yy * CW * 3
            canvas[row + a * 3: row + (b + 1) * 3] = run


def blend_span(x0, x1, y, color, alpha):
    a, b = max(0, _s(x0)), min(CW - 1, _s(x1))
    if b < a:
        return
    ia = 1.0 - alpha
    for yy in range(_s(y + YOFF), _s(y + YOFF) + SS):
        if not 0 <= yy < CH:
            continue
        row = yy * CW * 3
        for x in range(a, b + 1):
            i = row + x * 3
            canvas[i] = int(canvas[i] * ia + color[0] * alpha)
            canvas[i + 1] = int(canvas[i + 1] * ia + color[1] * alpha)
            canvas[i + 2] = int(canvas[i + 2] * ia + color[2] * alpha)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0), int(y1) + 1):
        span(x0, x1, y, color)


def vgradient(x0, y0, x1, y1, top, bot):
    steps = max(1, int(y1 - y0))
    for i in range(steps + 1):
        t = i / steps
        c = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        span(x0, x1, y0 + i, c)


def ellipse(cx, cy, rx, ry, color):
    for dy in range(-int(ry), int(ry) + 1):
        t = dy / ry
        half = rx * math.sqrt(max(0.0, 1.0 - t * t))
        span(cx - half, cx + half, cy + dy, color)


def blend_ellipse(cx, cy, rx, ry, color, alpha):
    for dy in range(-int(ry), int(ry) + 1):
        t = dy / ry
        half = rx * math.sqrt(max(0.0, 1.0 - t * t))
        blend_span(cx - half, cx + half, cy + dy, color, alpha)


def ring(cx, cy, rx, ry, thick, color):
    ellipse(cx, cy, rx, ry, color)
    # inner hole is punched by caller colour; here we just outline via arcs
    for deg in range(0, 360, 2):
        a = math.radians(deg)
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                thick, thick, color)


def rrect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if y1 == y2:
                continue
            if min(y1, y2) <= y < max(y1, y2):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(xs[i], xs[i + 1], y, color)


def capsule(x1, y1, x2, y2, r, color):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(1.0, r * 0.45)))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color)


def arc(cx, cy, rx, ry, a0, a1, r, color):
    steps = max(2, int(abs(a1 - a0) / 4))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, color)
        prev = p


class Lcg:
    """Fixed-seed speckle source: same flour dust every run."""

    def __init__(self, seed):
        self.state = seed

    def next(self):
        self.state = (self.state * 1103515245 + 12345) % (2 ** 31)
        return self.state / 2 ** 31

    def between(self, lo, hi):
        return lo + (hi - lo) * self.next()


def speckle(rng, cx, cy, rx, ry, count, color, rmax=4.0):
    for _ in range(count):
        a = rng.between(0, 2 * math.pi)
        d = math.sqrt(rng.next())
        r = rng.between(1.2, rmax)
        ellipse(cx + rx * d * math.cos(a), cy + ry * d * math.sin(a),
                r, r * 0.8, color)


# ---------------------------------------------------------------- kitchen
def draw_kitchen():
    vgradient(0, 0, W, 800, WALL_TOP, WALL_BOT)
    # tiled splashback band
    rect(0, 640, W, 800, (246, 226, 196))
    for x in range(0, W + 1, 86):
        rect(x, 640, x + 3, 800, (232, 204, 168))
    rect(0, 716, W, 719, (232, 204, 168))
    # floor boards
    vgradient(0, 800, W, W, FLOOR, FLOOR_DARK)
    for y in (852, 908, 964):
        rect(0, y, W, y + 4, FLOOR_DARK)
    for x in range(60, W, 190):
        rect(x, 800, x + 4, W, FLOOR_DARK)

    # arched window, left: morning sky, sun, hills, plant on the sill
    rrect(56, 120, 300, 520, 90, WOOD_DARK)
    rrect(74, 138, 282, 502, 76, SKY_TOP)
    vgradient(90, 300, 266, 490, SKY_TOP, SKY_BOT)
    ellipse(222, 222, 40, 40, SUN)
    ellipse(222, 222, 54, 54, (255, 224, 140))
    ellipse(222, 222, 40, 40, SUN)
    ellipse(120, 470, 120, 62, (150, 206, 150))
    ellipse(250, 486, 110, 54, (126, 190, 132))
    rect(172, 150, 182, 500, WOOD_DARK)
    rect(80, 316, 276, 326, WOOD_DARK)
    rrect(44, 504, 312, 534, 10, WOOD)
    polygon([(128, 504), (196, 504), (186, 452), (138, 452)], CORAL)
    rect(132, 442, 192, 456, CORAL_DARK)
    for dx, dy, r in ((-34, -34, 26), (0, -52, 32), (36, -30, 24),
                      (-14, -16, 22), (20, -14, 20)):
        ellipse(162 + dx, 442 + dy, r, r * 0.78, LEAF)
        ellipse(162 + dx - 6, 442 + dy - 6, r * 0.55, r * 0.4, LEAF_DARK)

    # shelf with jars, right top
    rrect(726, 238, 986, 262, 8, WOOD_DARK)
    rrect(726, 238, 986, 250, 6, WOOD)
    jars = [(752, 150, 812, TEAL), (826, 132, 892, MUSTARD),
            (906, 158, 962, PINK)]
    for x0, y0, x1, lid in jars:
        rrect(x0, y0, x1, 238, 14, (252, 240, 214))
        rrect(x0 + 8, y0 + 34, x1 - 8, 230, 10, (240, 220, 180))
        rrect(x0 - 3, y0 - 14, x1 + 3, y0 + 6, 7, lid)
        ellipse((x0 + x1) / 2, y0 + 78, 13, 16, lid)
    # hanging utensils under the shelf
    for x, col in ((770, CORAL), (838, TEAL), (906, MUSTARD)):
        capsule(x, 262, x, 306, 5, INK)
        ellipse(x, 326, 17, 23, col)
        ellipse(x, 320, 10, 14, CREAM)

    # oven, right: glowing window, knobs, mitt on the handle
    rrect(756, 540, 992, 826, 22, OVEN_DARK)
    rrect(766, 550, 982, 816, 18, OVEN)
    rect(766, 550, 982, 612, OVEN_DARK)
    for x in (806, 874, 942):
        ellipse(x, 581, 19, 19, (70, 76, 90))
        ellipse(x, 581, 8, 8, MUSTARD)
    rrect(792, 640, 956, 772, 16, (70, 52, 44))
    rrect(804, 652, 944, 760, 12, OVEN_GLOW)
    ellipse(874, 706, 58, 34, (255, 196, 110))
    ellipse(874, 712, 40, 22, LOAF)
    arc(874, 700, 30, 12, 200, 340, 5, CRUST)
    capsule(792, 622, 956, 622, 8, (70, 76, 90))
    polygon([(922, 622), (966, 622), (972, 700), (946, 726),
             (916, 700)], RED)
    ellipse(944, 668, 15, 20, (246, 170, 150))

    # bunting across the top
    arc(512, -330, 620, 430, 38, 142, 4, INK)
    flags = [RED, MUSTARD, TEAL, PINK, LEAF, CORAL, MUSTARD, TEAL]
    for i, col in enumerate(flags):
        a = math.radians(122 - i * 9.2)
        x = 512 + 620 * math.cos(a)
        y = -330 + 430 * math.sin(a)
        polygon([(x - 30, y), (x + 30, y), (x, y + 56)], col)

    # hanging lamp + warm cone of light over the hero
    capsule(512, 0, 512, 66, 6, INK)
    polygon([(452, 128), (572, 128), (536, 62), (488, 62)], CORAL_DARK)
    polygon([(462, 128), (562, 128), (534, 74), (490, 74)], CORAL)
    ellipse(512, 132, 34, 13, GLOW)
    blend_polygon([(470, 140), (554, 140), (820, 830), (204, 830)],
                  GLOW, 0.16)
    blend_ellipse(512, 470, 330, 360, GLOW, 0.08)


def draw_counter_props(rng):
    # counter the robot stands behind / on
    rrect(96, 806, 928, 846, 14, WOOD_DARK)
    rrect(96, 806, 928, 830, 12, WOOD)
    for x in range(150, 920, 128):
        capsule(x, 818, x + 62, 818, 3, WOOD_DARK)

    # tipped flour sack, left, spilling
    polygon([(128, 806), (150, 688), (252, 664), (286, 806)], (232, 206, 164))
    polygon([(150, 688), (252, 664), (240, 716), (168, 734)], (216, 186, 140))
    ellipse(202, 690, 56, 20, FLOUR)
    ellipse(212, 752, 34, 26, CORAL)
    ellipse(212, 746, 20, 14, CREAM)
    ellipse(300, 800, 84, 20, FLOUR)
    ellipse(268, 788, 52, 16, WHITE)
    speckle(rng, 310, 796, 110, 22, 46, WHITE, 3.4)

    # rolling pin + dough blob, right of the robot
    capsule(700, 786, 858, 762, 17, WOOD)
    capsule(676, 790, 706, 786, 8, WOOD_DARK)
    capsule(852, 763, 884, 758, 8, WOOD_DARK)
    ellipse(790, 800, 66, 15, (248, 232, 198))

    # mixing bowl with eggs, far left foreground
    polygon([(92, 872), (252, 872), (226, 952), (118, 952)], TEAL)
    ellipse(172, 872, 82, 17, (110, 192, 200))
    ellipse(172, 868, 66, 12, (252, 240, 210))
    for x in (300, 344):
        ellipse(x, 930, 24, 30, CREAM)
        ellipse(x - 6, 918, 8, 10, WHITE)
    # cracked shell + yolk
    polygon([(392, 946), (440, 946), (428, 922), (416, 938),
             (404, 920)], WHITE)
    ellipse(416, 950, 15, 9, MUSTARD)


def blend_polygon(points, color, alpha):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if y1 == y2:
                continue
            if min(y1, y2) <= y < max(y1, y2):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            blend_span(xs[i], xs[i + 1], y, color, alpha)


# ------------------------------------------------------------------- loaf
def draw_loaf(rng):
    """The lopsided hero loaf on its board, hoisted overhead."""
    global YOFF
    YOFF = -58        # lift the whole loaf clear of the robot's face
    # board, tilted: left end high, right end dipping under the weight
    polygon([(252, 356), (788, 398), (780, 430), (244, 388)], WOOD_DARK)
    polygon([(252, 356), (788, 398), (786, 414), (250, 372)], WOOD)
    capsule(300, 372, 720, 404, 3, WOOD_DARK)
    ellipse(770, 414, 17, 13, WOOD_DARK)      # board handle hole end
    ellipse(770, 414, 8, 6, WALL_BOT)

    # loaf body: a tall dome leaning right, sagging over the board edge
    ellipse(524, 292, 206, 122, CRUST)
    ellipse(516, 284, 198, 116, LOAF)
    ellipse(488, 248, 150, 82, LOAF_LIGHT)
    ellipse(688, 344, 70, 62, LOAF)           # the sagging right cheek
    ellipse(694, 362, 54, 44, LOAF_DARK)
    ellipse(348, 328, 58, 54, LOAF_DARK)      # heavy left heel
    ellipse(520, 378, 196, 34, LOAF_DARK)     # baked base shadow
    ellipse(512, 366, 190, 30, LOAF)
    # flour dusting on top
    ellipse(468, 206, 92, 24, FLOUR)
    ellipse(552, 220, 62, 17, WHITE)
    speckle(rng, 500, 252, 190, 52, 90, FLOUR, 4.2)
    # scoring slashes, opening pale
    for cx, cy, ln in ((392, 262, 62), (500, 240, 76), (606, 258, 62)):
        capsule(cx - ln / 2, cy + 12, cx + ln / 2, cy - 12, 13, CRUST)
        capsule(cx - ln / 2 + 6, cy + 10, cx + ln / 2 - 6, cy - 10,
                8, (250, 230, 196))
    # one brave raisin eye on the sag (the loaf has seen things)
    ellipse(712, 344, 9, 11, INK)
    ellipse(715, 340, 3, 4, WHITE)
    # steam curls
    for x, phase in ((400, 0), (520, 2), (636, 4)):
        pts = []
        for i in range(13):
            t = i / 12
            pts.append((x + 26 * math.sin(phase + t * 5.2),
                        196 - t * 104))
        for a, b in zip(pts, pts[1:]):
            capsule(a[0], a[1], b[0], b[1], 7, WHITE)
    # flour cloud puffs bursting around the loaf
    for cx, cy, r in ((252, 300, 40), (292, 250, 30), (768, 300, 44),
                      (736, 244, 30), (512, 168, 34), (368, 196, 26),
                      (660, 190, 26)):
        ellipse(cx, cy, r, r * 0.74, FLOUR)
        ellipse(cx - r * 0.3, cy - r * 0.24, r * 0.55, r * 0.4, WHITE)
    speckle(rng, 512, 280, 360, 170, 130, WHITE, 3.6)
    YOFF = 0


# ------------------------------------------------------------------ robot
def draw_robot(rng):
    cx = 512
    # soft shadow on the counter
    blend_ellipse(cx, 820, 196, 26, INK, 0.18)

    # arms raised, straining up to the board (drawn first, behind body)
    capsule(392, 640, 308, 452, 34, MINT_DARK)     # left upper arm
    capsule(308, 452, 292, 330, 30, MINT)          # left forearm
    capsule(632, 640, 716, 492, 34, MINT_DARK)     # right upper arm
    capsule(716, 492, 730, 370, 30, MINT)          # right forearm
    # effort tremble marks
    for x, y in ((262, 470), (246, 520), (762, 512), (778, 562)):
        capsule(x, y, x - 22, y + 26, 6, CORAL)
    # hands gripping the board underside
    ellipse(292, 326, 34, 26, MINT_LIGHT)
    ellipse(732, 366, 34, 26, MINT_LIGHT)
    for dx in (-18, 0, 18):
        capsule(292 + dx, 308, 292 + dx, 290, 8, MINT_LIGHT)
        capsule(732 + dx, 348, 732 + dx, 330, 8, MINT_LIGHT)

    # legs + feet peeking under the apron
    capsule(452, 776, 446, 818, 24, MINT_DARK)
    capsule(572, 776, 578, 818, 24, MINT_DARK)
    ellipse(438, 826, 44, 17, CORAL_DARK)
    ellipse(586, 826, 44, 17, CORAL_DARK)
    ellipse(438, 820, 40, 13, CORAL)
    ellipse(586, 820, 40, 13, CORAL)

    # round body
    ellipse(cx, 668, 168, 150, MINT_DARK)
    ellipse(cx, 660, 162, 144, MINT)
    ellipse(cx - 52, 600, 84, 62, MINT_LIGHT)

    # apron: bib, skirt, straps, pocket, heart, flour smears
    polygon([(438, 574), (586, 574), (640, 792), (384, 792)], APRON_SHADE)
    polygon([(446, 574), (578, 574), (628, 784), (396, 784)], APRON)
    capsule(446, 574, 428, 516, 13, APRON)
    capsule(578, 574, 596, 516, 13, APRON)
    polygon([(384, 700), (640, 700), (646, 728), (378, 728)], CORAL)
    rrect(466, 716, 558, 780, 12, APRON_SHADE)
    rrect(474, 724, 550, 772, 9, APRON)
    # heart on the bib
    ellipse(492, 616, 19, 17, RED)
    ellipse(532, 616, 19, 17, RED)
    polygon([(476, 622), (548, 622), (512, 664)], RED)
    # flour handprint + smears on the apron
    ellipse(440, 668, 26, 20, FLOUR)
    for dx in (-16, -5, 6, 17):
        capsule(440 + dx, 654, 440 + dx, 636, 6, FLOUR)
    ellipse(584, 756, 34, 18, FLOUR)
    speckle(rng, cx, 690, 120, 96, 70, WHITE, 3.8)

    # neck ring + head dome
    rrect(466, 512, 558, 544, 12, MINT_DARK)
    ellipse(cx, 452, 158, 128, MINT_DARK)
    ellipse(cx, 444, 152, 122, MINT)
    ellipse(cx - 58, 382, 76, 48, MINT_LIGHT)
    # ear caps
    ellipse(356, 452, 30, 44, CORAL_DARK)
    ellipse(668, 452, 30, 44, CORAL_DARK)
    ellipse(356, 452, 17, 30, CORAL)
    ellipse(668, 452, 17, 30, CORAL)
    # antenna with a proud star light
    capsule(cx, 330, cx, 282, 8, MINT_DARK)
    star = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 30 if i % 2 == 0 else 13
        star.append((cx + r * math.cos(a), 256 + r * math.sin(a)))
    polygon(star, MUSTARD)
    ellipse(cx, 256, 9, 9, (255, 226, 150))

    # face screen
    rrect(396, 372, 628, 532, 58, SCREEN)
    rrect(408, 384, 616, 520, 50, (44, 78, 90))
    blend_ellipse(470, 420, 90, 44, WHITE, 0.10)
    # left eye: squeezed shut in joy (happy arc)
    arc(462, 446, 34, 26, 180, 360, 9, EYE)
    # right eye: big, glowing, squinting with pride under a lid
    ellipse(566, 448, 30, 34, EYE)
    ellipse(566, 452, 15, 19, INK)
    ellipse(560, 440, 6, 8, WHITE)
    polygon([(532, 420), (602, 410), (602, 438), (532, 444)], SCREEN)
    arc(566, 430, 36, 20, 190, 350, 7, EYE)
    # raised proud brow over the squint, relaxed brow over the arc
    arc(462, 404, 32, 14, 200, 340, 7, EYE)
    arc(566, 392, 38, 16, 195, 345, 8, EYE)
    # open delighted smile with tongue
    ellipse(cx, 492, 40, 28, (24, 40, 48))
    ellipse(cx, 506, 26, 13, PINK)
    rect(cx - 34, 466, cx + 34, 484, (44, 78, 90))
    arc(cx, 480, 40, 30, 15, 165, 8, EYE)
    # rosy cheeks
    blend_ellipse(428, 492, 26, 15, CHEEK, 0.75)
    blend_ellipse(596, 492, 26, 15, CHEEK, 0.75)
    # flour dusted over the dome and one cheek: lost the flour fight
    ellipse(440, 352, 74, 30, FLOUR)
    ellipse(548, 338, 56, 24, WHITE)
    ellipse(620, 500, 30, 20, FLOUR)
    speckle(rng, cx, 396, 150, 90, 90, WHITE, 3.8)
    speckle(rng, cx, 470, 130, 70, 40, FLOUR, 3.0)


def draw_sparkles(rng):
    for _ in range(26):
        x = rng.between(70, 954)
        y = rng.between(90, 640)
        if 330 < x < 700 and 300 < y < 560:
            continue
        r = rng.between(7, 15)
        col = MUSTARD if rng.next() > 0.4 else WHITE
        polygon([(x, y - r), (x + r * 0.28, y - r * 0.28),
                 (x + r, y), (x + r * 0.28, y + r * 0.28),
                 (x, y + r), (x - r * 0.28, y + r * 0.28),
                 (x - r, y), (x - r * 0.28, y - r * 0.28)], col)


# ------------------------------------------------------------------- output
def downsample():
    """Box-downsample the supersampled canvas to W x W RGB bytes."""
    out = bytearray(W * W * 3)
    area = SS * SS
    for y in range(W):
        for x in range(W):
            r = g = b = 0
            base = (y * SS * CW + x * SS) * 3
            for dy in range(SS):
                i = base + dy * CW * 3
                for _ in range(SS):
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
                    i += 3
            o = (y * W + x) * 3
            out[o] = r // area
            out[o + 1] = g // area
            out[o + 2] = b // area
    return bytes(out)


def write_png(path, rgb):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    rng = Lcg(20261214)
    draw_kitchen()
    draw_counter_props(rng)   # the tiny robot stands ON the counter
    draw_robot(rng)
    draw_loaf(rng)
    draw_sparkles(rng)
    out = os.environ.get("ENTRY_PNG", "/output/entry.png")
    size = write_png(out, downsample())
    assert size <= 1024 * 1024, "over the 1 MiB gate"
    print(f"wrote {out}: {W}x{W} PNG, {size} bytes")


if __name__ == "__main__":
    main()
