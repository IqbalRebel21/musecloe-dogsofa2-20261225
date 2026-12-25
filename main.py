#!/usr/bin/env python3
"""Totally Innocent — stdlib-only editorial cartoon.

A golden retriever sits bolt upright, huge and proud, in the middle of
an exploded sofa cushion, wearing the fluff as a hat and looking
pointedly away from the wreckage.  No text: the face does the lying.

The previous entry died in the grader because it imported Pillow,
which the bare python3.13 sandbox does not provide.  This version
uses only the standard library: a small scanline rasteriser over a
bytearray pixel buffer, supersampled 2x and box-downsampled, with a
hand-written PNG encoder (zlib + struct).  It writes entry.png to
$MAKEFUN_OUTPUT_DIR when set, otherwise /output (the harness path),
falling back to ./output if /output is not writable.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW, SH = W * SS, H * SS
INK = (46, 30, 20)          # warm near-black outline

# --- palette -------------------------------------------------------------
WALL = (250, 233, 199)
WALL_D = (240, 214, 171)
WALL_DOT = (243, 221, 185)
FLOOR = (171, 107, 58)
FLOOR_D = (140, 84, 43)
RUG = (198, 74, 60)
RUG_D = (165, 55, 46)
RUG_L = (222, 112, 88)
SOFA = (16, 105, 108)
SOFA_L = (33, 141, 137)
SOFA_D = (10, 72, 76)
SOFA_XD = (7, 46, 50)
HOLE = (24, 22, 24)
GOLD = (235, 165, 58)
GOLD_L = (250, 203, 105)
GOLD_D = (202, 124, 34)
EAR = (186, 108, 33)
EAR_D = (141, 78, 24)
CREAM = (255, 242, 211)
FLUFF = (255, 255, 255)
FLUFF_S = (203, 224, 231)
COLLAR = (196, 52, 44)
TAG = (250, 197, 66)
PINK = (246, 166, 148)
NOSE = (40, 29, 24)


class Canvas:
    """Scanline rasteriser on an RGB bytearray, coordinates in
    final-image pixels (scaled by SS internally)."""

    def __init__(self):
        self.buf = bytearray(bytes(WALL) * (SW * SH))

    # -- low level ----------------------------------------------------
    def _span(self, y, x0, x1, color):
        if y < 0 or y >= SH:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        i = (y * SW + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), color)

    def ellipse(self, cx, cy, rx, ry, color, outline=None, width=7):
        if outline is not None:
            self.ellipse(cx, cy, rx + width / 2, ry + width / 2, outline)
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def poly(self, pts, color, outline=None, width=7):
        """Even-odd scanline polygon fill, optional thick outline."""
        sp = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in sp]
        y_lo, y_hi = max(0, int(min(ys))), min(SH - 1, int(max(ys)) + 1)
        n = len(sp)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x0, y0 = sp[i]
                x1, y1 = sp[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    nodes.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), color)
        if outline is not None:
            self.line(pts + [pts[0]], outline, width)

    def line(self, pts, color, width=7):
        """Thick polyline: stamp discs along every segment."""
        r = width / 2
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(dist / max(1.0, r * 0.55)))
            for i in range(steps + 1):
                t = i / steps
                self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                             r, r, color)

    def rrect(self, x0, y0, x1, y1, rad, color, outline=INK, width=8):
        pts = []
        for cx, cy, a0 in ((x1 - rad, y0 + rad, -90), (x1 - rad, y1 - rad, 0),
                           (x0 + rad, y1 - rad, 90), (x0 + rad, y0 + rad, 180)):
            for i in range(9):
                a = math.radians(a0 + i * 11.25)
                pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.poly(pts, color, outline=outline, width=width)

    def arc(self, cx, cy, rx, ry, a0, a1, color, width=6):
        pts = []
        steps = max(8, int(abs(a1 - a0) / 6))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.line(pts, color, width)

    # -- stuffing ------------------------------------------------------
    def puff(self, cx, cy, r, seed=3, squash=0.78, shade=True):
        """A cloud of sofa stuffing: all ink lobes first, then all
        white lobes, leaving one clean silhouette outline."""
        rng = random.Random(seed)
        lobes = [(cx, cy, r)]
        for i in range(7):
            a = 2 * math.pi * i / 7 + rng.uniform(-0.25, 0.25)
            lobes.append((cx + r * 0.74 * math.cos(a),
                          cy + r * 0.74 * squash * math.sin(a),
                          r * rng.uniform(0.5, 0.68)))
        for x, y, rr in lobes:
            self.ellipse(x, y, rr + 4.5, rr * squash + 4.5, INK)
        for x, y, rr in lobes:
            self.ellipse(x, y, rr, rr * squash, FLUFF)
        if shade and r >= 26:
            # two short, off-centre curls (seeded) — never a centred
            # arc, which would make every puff grin like a face
            ox = rng.uniform(-0.34, 0.1) * r
            oy = rng.uniform(-0.12, 0.22) * r
            self.arc(cx + ox, cy + oy, r * 0.3, r * 0.2,
                     rng.uniform(150, 205), rng.uniform(285, 330),
                     FLUFF_S, width=max(4, r * 0.08))
            self.arc(cx + ox + r * 0.42, cy + oy + r * 0.3,
                     r * 0.2, r * 0.13, 170, 300,
                     FLUFF_S, width=max(3, r * 0.06))


def bez(p0, p1, p2, p3, n=26):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0]
                    + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1]
                    + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def blob(cx, cy, rx, ry, wobble=0.0, seed=1, n=44, tilt=0.0):
    """Closed, slightly wobbly (optionally tilted) ellipse outline."""
    rng = random.Random(seed)
    bumps = [rng.uniform(-wobble, wobble) for _ in range(7)]
    ct, st = math.cos(tilt), math.sin(tilt)
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1.0 + bumps[i % 7] * math.sin(3 * a + seed)
        ex, ey = rx * k * math.cos(a), ry * k * math.sin(a)
        out.append((cx + ex * ct - ey * st, cy + ex * st + ey * ct))
    return out


def jagged(cx, cy, r_out, r_in, spikes, seed=2, squash=1.0, rot=0.0):
    rng = random.Random(seed)
    out = []
    for i in range(spikes * 2):
        a = rot + math.pi * i / spikes
        r = (r_out if i % 2 == 0 else r_in) * rng.uniform(0.84, 1.16)
        out.append((cx + r * math.cos(a), cy + r * squash * math.sin(a)))
    return out


# --- room ------------------------------------------------------------------

def draw_room(c):
    c.rect(0, 0, W, 688, WALL)
    # subtle wallpaper dots so the wall is never a blank void
    for row, y in enumerate(range(46, 660, 92)):
        for x in range(46 + (row % 2) * 46, W, 92):
            c.ellipse(x, y, 9, 9, WALL_DOT)
    c.rect(0, 628, W, 688, WALL_D)
    c.rect(0, 688, W, H, FLOOR)
    for i, y in enumerate(range(728, 1024, 54)):
        c.line([(0, y), (W, y)], FLOOR_D, 4)
        for x in range((i % 2) * 200 + 70, W, 400):
            c.line([(x, y), (x - 24, y + 54)], FLOOR_D, 4)
    c.line([(0, 688), (W, 688)], INK, 6)

    # picture knocked crooked by the "accident", top-left
    c.poly([(78, 92), (306, 58), (330, 238), (102, 274)], (146, 90, 48),
           outline=INK, width=8)
    c.poly([(104, 112), (286, 84), (304, 220), (124, 248)],
           (168, 216, 228), outline=INK, width=5)
    c.poly([(124, 246), (188, 162), (240, 210), (272, 176), (302, 218)],
           (96, 160, 110), outline=INK, width=4)
    c.ellipse(258, 118, 18, 18, TAG, outline=INK, width=4)

    # second frame top-right, hanging by one corner
    c.poly([(760, 70), (952, 112), (918, 268), (726, 226)], (146, 90, 48),
           outline=INK, width=8)
    c.poly([(782, 96), (926, 130), (900, 242), (756, 208)],
           (250, 226, 190), outline=INK, width=5)
    # a framed bone portrait — this house has always been the dog's
    for bx, by in ((798, 146), (812, 128), (876, 196), (890, 178)):
        c.ellipse(bx, by, 17, 17, CREAM, outline=INK, width=5)
    c.line([(806, 142), (882, 190)], CREAM, 30)
    c.line([(806, 128), (868, 176)], INK, 4)
    c.line([(820, 156), (882, 204)], INK, 4)

    # rug, front and centre
    c.ellipse(512, 906, 452, 108, RUG, outline=INK, width=8)
    c.ellipse(512, 906, 388, 86, RUG_D)
    c.ellipse(512, 906, 322, 64, RUG)
    c.ellipse(512, 906, 250, 44, RUG_L)


# --- the victim --------------------------------------------------------------

def draw_sofa(c):
    c.ellipse(512, 782, 470, 44, (120, 74, 40))
    for x in (116, 874):
        c.rrect(x, 736, x + 36, 800, 8, (110, 66, 36), width=6)

    # backrest + cushions
    c.rrect(64, 356, 960, 652, 66, SOFA, width=9)
    c.rrect(64, 356, 960, 440, 66, SOFA_L, outline=None)
    c.line([(70, 440), (954, 440)], SOFA_D, 5)
    c.rrect(104, 398, 492, 648, 44, SOFA_L, width=7)
    c.rrect(532, 398, 920, 648, 44, SOFA_L, width=7)
    for x, y in ((640, 480), (800, 480), (720, 566), (856, 566)):
        c.ellipse(x, y, 11, 11, SOFA_D, outline=INK, width=4)

    # THE HOLE, left cushion: jagged dark wound, flaps, spring, eruption
    c.poly(jagged(262, 524, 172, 118, 13, seed=7, squash=0.82),
           SOFA_XD, outline=INK, width=9)
    c.poly(jagged(262, 524, 134, 90, 11, seed=11, squash=0.82), HOLE)
    for f in ([(172, 442), (118, 394), (220, 412)],
              [(356, 448), (422, 416), (376, 516)],
              [(168, 598), (104, 642), (228, 634)],
              [(360, 592), (424, 640), (306, 632)]):
        c.poly(f, SOFA, outline=INK, width=7)
        c.line([f[0], f[2]], SOFA_L, 5)
    spring = [(252 + 32 * math.sin(t * 26), 566 - 140 * t)
              for t in (i / 48 for i in range(49))]
    c.line(spring, (170, 178, 188), 8)
    c.line(spring, (90, 96, 104), 3)
    c.ellipse(252, 412, 20, 16, (150, 158, 168), outline=INK, width=5)
    c.puff(158, 462, 54, seed=22)
    c.puff(374, 478, 50, seed=23)
    c.puff(204, 614, 56, seed=24)
    c.puff(346, 602, 46, seed=25)
    c.puff(272, 414, 44, seed=26)

    # smaller tear, right cushion — the explosion was thorough
    c.poly(jagged(806, 512, 104, 70, 11, seed=17, squash=0.85),
           SOFA_XD, outline=INK, width=8)
    c.poly(jagged(806, 512, 78, 50, 9, seed=19, squash=0.85), HOLE)
    c.puff(724, 452, 42, seed=27)
    c.puff(892, 470, 44, seed=28)
    c.puff(806, 600, 48, seed=29)

    # seat cushions, stuffing spilling over the front edge
    c.rrect(92, 618, 500, 740, 36, SOFA, width=8)
    c.rrect(524, 618, 932, 740, 36, SOFA, width=8)
    c.line([(118, 660), (474, 660)], SOFA_D, 5)
    c.line([(550, 660), (906, 660)], SOFA_D, 5)
    c.puff(176, 712, 50, seed=31)
    c.puff(322, 728, 56, seed=32)
    c.puff(700, 722, 50, seed=33)
    c.puff(862, 710, 46, seed=34)

    # armrests frame the wreck
    c.rrect(36, 502, 164, 768, 54, SOFA, width=9)
    c.rrect(860, 502, 988, 768, 54, SOFA, width=9)
    c.ellipse(100, 560, 50, 42, SOFA_L, outline=INK, width=6)
    c.ellipse(924, 560, 50, 42, SOFA_L, outline=INK, width=6)
    c.poly(jagged(100, 668, 46, 27, 8, seed=41), SOFA_XD,
           outline=INK, width=6)
    c.puff(100, 664, 36, seed=42)


# --- the suspect -------------------------------------------------------------

def draw_dog(c):
    c.ellipse(512, 896, 300, 52, (120, 74, 40))

    # tail sweeping along the floor to the right, feathery and wavy,
    # tip flicked up in triumph (a tall smooth crescent reads as a
    # banana — a retriever's tail feathers along the ground)
    tail = (bez((648, 812), (776, 888), (900, 892), (952, 828))
            + bez((952, 828), (976, 776), (966, 716), (928, 692))
            + bez((928, 692), (902, 744), (908, 800), (868, 838))
            + bez((868, 838), (786, 842), (700, 812), (648, 772)))
    c.poly(tail, GOLD, outline=INK, width=9)
    c.poly(bez((868, 866), (928, 856), (958, 812), (960, 756))
           + bez((960, 756), (954, 716), (940, 698), (928, 692))
           + bez((928, 692), (912, 756), (916, 820), (868, 838)), GOLD_L)
    for i in range(5):
        c.line(bez((720 + i * 40, 836 - i * 4), (808 + i * 28, 856 - i * 12),
                   (888 + i * 8, 830 - i * 24), (924 - i * 4, 742 - i * 6)),
               GOLD_D, 5)

    # haunches, pushed wide so the sitting silhouette reads
    c.poly(blob(338, 770, 128, 134, wobble=0.05, seed=51), GOLD,
           outline=INK, width=9)
    c.poly(blob(686, 770, 128, 134, wobble=0.05, seed=52), GOLD,
           outline=INK, width=9)
    for hx, flip in ((292, 1), (732, -1)):
        for i in range(3):
            c.line(bez((hx, 716 + i * 46), (hx - 26 * flip, 742 + i * 46),
                       (hx - 20 * flip, 780 + i * 40),
                       (hx + 6 * flip, 800 + i * 36)), GOLD_D, 5)

    # torso, upright and proud
    torso = (bez((378, 448), (330, 622), (346, 786), (396, 884))
             + [(628, 884)]
             + bez((628, 884), (678, 786), (694, 622), (646, 448))
             + bez((646, 448), (566, 398), (458, 398), (378, 448)))
    c.poly(torso, GOLD, outline=INK, width=9)
    c.poly(bez((378, 448), (330, 622), (346, 786), (396, 884))
           + bez((396, 884), (374, 700), (392, 540), (432, 444))
           + bez((432, 444), (406, 438), (390, 442), (378, 448)), GOLD_D)
    c.poly(bez((646, 448), (694, 622), (678, 786), (628, 884))
           + bez((628, 884), (650, 700), (632, 540), (592, 444))
           + bez((592, 444), (618, 438), (634, 442), (646, 448)), GOLD_D)

    # cream chest bib, chest OUT
    bib = [(446, 464), (488, 504), (512, 474), (538, 504), (580, 464),
           (604, 556), (582, 618), (606, 688), (576, 748), (594, 826),
           (564, 868), (462, 868), (432, 826), (420, 760), (396, 700),
           (422, 632), (398, 562)]
    c.poly(bib, CREAM, outline=INK, width=7)
    # soft scalloped fur rows down the chest, bib is not a blank slab
    for cx, cy, s in ((512, 622, 46), (498, 694, 40), (526, 758, 36),
                      (506, 818, 32)):
        c.arc(cx - s // 2, cy, s // 2, 20, 15, 165, GOLD_L, width=7)
        c.arc(cx + s // 2, cy, s // 2, 20, 15, 165, GOLD_L, width=7)

    # front legs planted like a statue of innocence: tapered, with
    # feathering at the back, flowing into the paws (no pillars)
    for x0 in (402, 534):
        leg = (bez((x0 + 6, 636), (x0 - 4, 740), (x0 + 2, 828), (x0 + 14, 882))
               + [(x0 + 84, 882)]
               + bez((x0 + 84, 882), (x0 + 94, 800), (x0 + 92, 716),
                     (x0 + 82, 636))
               + bez((x0 + 82, 636), (x0 + 44, 618), (x0 + 20, 620),
                     (x0 + 6, 636)))
        c.poly(leg, GOLD, outline=INK, width=8)
        c.line(bez((x0 + 18, 700), (x0 + 12, 780), (x0 + 18, 838),
                   (x0 + 28, 868)), GOLD_D, 5)
        c.line(bez((x0 + 74, 700), (x0 + 80, 780), (x0 + 76, 838),
                   (x0 + 68, 868)), GOLD_L, 5)
        for i in range(3):
            c.line(bez((x0 + 10, 752 + i * 40), (x0 + 2, 776 + i * 40),
                       (x0 + 8, 796 + i * 36), (x0 + 20, 806 + i * 34)),
                   GOLD_D, 4)
    # left paw flat on the rug, toes as short curved seams
    c.ellipse(448, 884, 68, 38, CREAM, outline=INK, width=8)
    for dx in (-30, 0, 30):
        c.arc(448 + dx, 884, 13, 20, 300, 420, INK, width=5)
    # hind paws peeking out
    for cx in (296, 728):
        c.ellipse(cx, 886, 60, 34, GOLD_L, outline=INK, width=8)
        for dx in (-22, 8):
            c.arc(cx + dx, 886, 11, 17, 300, 420, INK, width=5)

    # EVIDENCE: the emptied cushion cover under the right front paw —
    # one paw planted squarely on the corpse, claiming it
    cover = [(500, 838), (700, 820), (748, 884), (712, 956),
             (524, 964), (476, 902)]
    c.poly(cover, SOFA, outline=INK, width=8)
    seam = [(522, 858), (684, 844), (714, 886), (690, 936),
            (540, 942), (504, 900)]
    c.poly(seam, SOFA_L, outline=SOFA_D, width=5)
    c.poly(jagged(646, 902, 54, 33, 9, seed=107, squash=0.66),
           SOFA_XD, outline=INK, width=6)
    c.puff(560, 916, 32, seed=106)
    c.puff(700, 852, 28, seed=108)
    # right paw ON TOP of the cover, big and unrepentant
    c.ellipse(580, 868, 70, 40, CREAM, outline=INK, width=8)
    for dx in (-32, 0, 32):
        c.arc(580 + dx, 868, 14, 21, 300, 420, INK, width=5)

    # red collar + gold tag, high on the proud neck, thick enough
    # to read at thumbnail size
    c.poly(bez((392, 430), (468, 514), (556, 514), (632, 430))
           + bez((632, 430), (556, 572), (468, 572), (392, 430)),
           COLLAR, outline=INK, width=8)
    c.line(bez((410, 452), (478, 524), (546, 524), (614, 452)),
           (226, 96, 82), 6)
    c.ellipse(512, 548, 28, 28, TAG, outline=INK, width=6)
    c.ellipse(512, 548, 9, 9, (255, 232, 160))

    draw_head(c)


def draw_head(c):
    # head tilted ~7 degrees: the universal "who, me?" angle.
    # Features are placed by hand along the tilt so it reads clearly.
    left_ear = (bez((398, 214), (308, 238), (288, 382), (330, 492))
                + bez((330, 492), (384, 520), (426, 486), (428, 406))
                + bez((428, 406), (430, 322), (424, 252), (398, 214)))
    right_ear = (bez((632, 186), (726, 198), (758, 336), (726, 456))
                 + bez((726, 456), (670, 492), (626, 462), (620, 384))
                 + bez((620, 384), (614, 300), (616, 226), (632, 186)))
    c.poly(left_ear, EAR, outline=INK, width=9)
    c.poly(right_ear, EAR, outline=INK, width=9)
    for ear_x, top, flip in ((366, 296, 1), (676, 268, -1)):
        for i in range(3):
            c.line(bez((ear_x + i * 16 * flip, top),
                       (ear_x + (i * 16 - 14) * flip, top + 62),
                       (ear_x + (i * 16 - 10) * flip, top + 122),
                       (ear_x + (i * 16 + 4) * flip, top + 168)),
                   EAR_D, 6)

    # skull, tilted, with a gentle fur wobble
    c.poly(blob(512, 322, 158, 182, wobble=0.035, seed=73, tilt=-0.12),
           GOLD, outline=INK, width=9)
    c.poly(blob(500, 224, 112, 60, wobble=0.04, seed=71, tilt=-0.12), GOLD_L)

    # muzzle: big cream oval riding high (chin up, nose in the air),
    # shifted along the tilt
    c.ellipse(524, 382, 98, 76, CREAM, outline=INK, width=8)
    c.poly(blob(530, 344, 48, 35, wobble=0.03, seed=72, tilt=-0.1),
           NOSE, outline=INK, width=7)
    c.ellipse(506, 330, 17, 10, FLUFF)
    c.ellipse(516, 358, 8, 7, (18, 12, 10))
    c.ellipse(548, 358, 8, 7, (18, 12, 10))
    # pursed, smug little mouth slid to one side, saying nothing
    c.line([(530, 380), (528, 402)], INK, 7)
    c.line(bez((478, 398), (506, 428), (548, 432), (584, 410)), INK, 8)
    c.line(bez((584, 410), (600, 400), (606, 388), (604, 374)), INK, 8)
    for x, y in ((476, 388), (498, 400), (566, 400), (590, 386)):
        c.ellipse(x, y, 4, 4, GOLD_D)
    c.ellipse(436, 398, 26, 15, PINK)
    c.ellipse(618, 382, 26, 15, PINK)

    # eyes slid hard UP-LEFT, away from both holes: pupils jammed in
    # the far corner, white crescent near the nose — classic side-eye.
    # Left eye sits lower than the right, following the head tilt.
    for ex, ey in ((444, 282), (584, 262)):
        c.ellipse(ex, ey, 47, 40, FLUFF, outline=INK, width=8)
        c.ellipse(ex - 24, ey - 16, 26, 28, NOSE)
        c.ellipse(ex - 32, ey - 26, 9, 9, FLUFF)
        c.line(bez((ex - 48, ey - 16), (ex - 14, ey - 42),
                   (ex + 26, ey - 40), (ex + 48, ey - 18)), INK, 11)
    # eyebrows raised high in theatrical innocence
    c.line(bez((394, 238), (428, 210), (474, 208), (498, 230)), INK, 11)
    c.line(bez((536, 214), (564, 192), (608, 192), (634, 216)), INK, 11)

    # EVIDENCE: fluff hat on the head, wisp on the ear, bit on the mouth
    c.puff(690, 296, 24, seed=85)
    c.puff(600, 148, 54, seed=81)
    c.puff(528, 122, 36, seed=82)
    c.puff(340, 452, 30, seed=84)
    c.puff(428, 438, 25, seed=83)


# --- fluff everywhere --------------------------------------------------------

def draw_fluff(c):
    # guilty trails from both holes toward the paws
    for i, (x, y, r) in enumerate([(262, 668, 42), (312, 736, 38),
                                   (352, 806, 40), (392, 866, 34),
                                   (806, 668, 40), (768, 740, 36),
                                   (724, 812, 38)]):
        c.puff(x, y, r, seed=90 + i)
    # foreground piles, bottom corners — kept clear of the paws
    c.puff(116, 930, 88, seed=101)
    c.puff(256, 968, 62, seed=102)
    c.puff(916, 932, 86, seed=103)
    c.puff(792, 970, 58, seed=104)
    # airborne fluff, still settling after the explosion
    c.puff(140, 340, 48, seed=111)
    c.puff(356, 180, 42, seed=112)
    c.puff(886, 316, 52, seed=113)
    c.puff(942, 452, 38, seed=114)
    c.puff(72, 512, 34, seed=115)
    c.puff(700, 120, 34, seed=116)
    for i, (x, y, r) in enumerate([(206, 196, 21), (452, 88, 19),
                                   (812, 196, 22), (948, 168, 20),
                                   (58, 648, 18), (330, 330, 17),
                                   (918, 606, 18), (640, 66, 15),
                                   (120, 770, 20), (884, 788, 19)]):
        c.puff(x, y, r, seed=120 + i, shade=False)
    # motion arcs around the biggest flying puffs
    for cx, cy, r in ((140, 340, 78), (886, 316, 82), (356, 180, 70)):
        c.arc(cx, cy, r, r * 0.8, 130, 252, (150, 130, 105), width=6)


# --- output ------------------------------------------------------------------

def downsample(buf):
    """Box-downsample the SSx buffer to W x H RGB bytes."""
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                row = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = row + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            o = (y * W + x) * 3
            n = SS * SS
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    c = Canvas()
    draw_room(c)
    draw_sofa(c)
    draw_dog(c)
    draw_fluff(c)
    data = png_bytes(downsample(c.buf))
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    print("wrote %s %dx%d %d bytes" % (path, W, H, len(data)))


if __name__ == "__main__":
    main()
