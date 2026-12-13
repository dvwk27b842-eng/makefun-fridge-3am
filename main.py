#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Builds one PNG image of a fridge's secret 3 a.m. night life and writes it
to /output/entry.png.

The scene, readable at thumbnail size:
  * top shelf: the milk carton standing guard (helmet + celery spear),
    and the pickles playing poker in their jar;
  * middle shelf: the leftovers holding a meeting around a plate, one of
    them presenting a rising chart;
  * bottom: the cake with a slice already gone, wearing sunglasses and
    pretending it was never touched; a cheese wedge peeks nearby.
A little wall clock reads 3:00 under the fridge bulb's warm glow.

Pure standard library only (struct, zlib, math, os): the grader runs
`python3 -P -s main.py` in a pinned image with no site packages, so no
Pillow. The picture is drawn on a tiny software rasterizer with 2x
supersampling, then written out as a PNG. Everything is fixed coordinates:
no randomness, no time, no network, so two runs are byte-identical.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor
SW, SH = W * SS, H * SS
OUT = "/output/entry.png"

buf = bytearray(SW * SH * 3)


# ---------------------------------------------------------------- colors
def C(hexs):
    hexs = hexs.lstrip("#")
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16))


WALL_TOP = C("182242")
WALL_BOT = C("0a0e22")
EDGE = C("05070f")
SHELF_TOP = C("aab4cc")
SHELF_FRONT = C("6d7a9c")
SHELF_EDGE = C("4c5878")
GLOW = C("ffdf9e")
BULB = C("fff3c4")
WHITE = C("f5f2e8")
INK = C("1c1c22")
MILK = C("f7f4ea")
MILK_CAP = C("d94f3d")
MILK_LABEL = C("3d7ac2")
HELMET = C("9aa2b5")
CELERY = C("7fae4e")
CRACKER = C("e0b96f")
JAR = C("cfe3b8")
PICKLE = C("5d8a3c")
PICKLE2 = C("6f9c46")
LID = C("b9bec9")
CARD = C("fbfaf6")
CHIP_Y = C("f2c94c")
CHIP_R = C("d94f3d")
PLATE = C("eef0f4")
BOARD = C("f5f2e8")
BAR = C("58a05c")
ARROW = C("d94f3d")
CAKE_FROST = C("f2a7b8")
CAKE_BODY = C("f7d9a0")
CHERRY = C("d94f3d")
CHEESE = C("f2c94c")
CHEESE_HOLE = C("d9a83c")
JAM = C("b84a62")

LID_COLORS = [C("58a05c"), C("e08a3c"), C("c94f4f"), C("4f7ec2"), C("8a5fc2")]
BODY_COLORS = [C("7cc47f"), C("eda964"), C("d97575"), C("74a0d8"), C("a37fd6")]


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ------------------------------------------------------------ rasterizer
# All drawing coordinates are in final 1024x1024 space; they are scaled
# by SS inside the primitives.

def _span(y, x0, x1, c):
    """Fill supersampled row y from x0 to x1 (exclusive) with color c."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW, x1)
    if x1 <= x0:
        return
    i = (y * SW + x0) * 3
    buf[i:(y * SW + x1) * 3] = bytes(c) * (x1 - x0)


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS)
    for y in range(y0, y1):
        _span(y, x0, x1, c)


def circle(cx, cy, r, c):
    cx, cy, r = int(cx * SS), int(cy * SS), int(r * SS)
    for y in range(cy - r, cy + r + 1):
        dy = y - cy
        dx = int(math.sqrt(max(0, r * r - dy * dy)))
        _span(y, cx - dx, cx + dx + 1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = int(cx * SS), int(cy * SS), int(rx * SS), int(ry * SS)
    for y in range(cy - ry, cy + ry + 1):
        dy = (y - cy) / ry
        dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
        _span(y, cx - dx, cx + dx + 1, c)


def rrect(x0, y0, x1, y1, r, c):
    x0, y0, x1, y1, r = int(x0 * SS), int(y0 * SS), int(x1 * SS), int(y1 * SS), int(r * SS)
    for y in range(y0, y1):
        if y < y0 + r:
            dy = (y0 + r) - y
            inset = r - int(math.sqrt(max(0, r * r - dy * dy)))
        elif y >= y1 - r:
            dy = y - (y1 - r)
            inset = r - int(math.sqrt(max(0, r * r - dy * dy)))
        else:
            inset = 0
        _span(y, x0 + inset, x1 - inset, c)


def polygon(points, c):
    """Scanline fill; points are (x, y) in final coordinates."""
    pts = [(int(x * SS), int(y * SS)) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = min(ys), max(ys)
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if yy1 == yy2:
                continue
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(math.ceil(xs[i])), int(math.floor(xs[i + 1])) + 1, c)


def _stamp(cx, cy, r, c):
    circle(cx / SS, cy / SS, r / SS, c)


def line(x0, y0, x1, y1, width, c):
    x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist / max(1, width * SS * 0.4)))
    r = width * SS / 2
    for i in range(steps + 1):
        t = i / steps
        _stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, c)


def arc(cx, cy, r, a0, a1, width, c):
    """Arc from a0 to a1 degrees; 0 deg = east, angles grow clockwise."""
    cx, cy, r = cx * SS, cy * SS, r * SS
    steps = max(4, int(abs(a1 - a0) / 3))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        _stamp(cx + r * math.cos(a), cy + r * math.sin(a), width * SS / 2, c)


def pieslice(cx, cy, r, a0, a1, c):
    """Filled pie wedge; angles as in arc()."""
    cx, cy, r = cx * SS, cy * SS, r * SS
    steps = max(8, int(abs(a1 - a0) / 2))
    pts = [(cx, cy)]
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon([(px / SS, py / SS) for px, py in pts], c)


# ------------------------------------------------------------ face helper
def face(cx, cy, s=1.0, mood="happy"):
    """Two eyes and a mouth at (cx, cy); s scales the face."""
    ex, ey, er = 13 * s, 0, 7 * s
    for sx in (-1, 1):
        circle(cx + sx * ex, cy + ey, er, WHITE)
        circle(cx + sx * ex, cy + ey, er * 0.55, INK)
    if mood == "happy":
        arc(cx, cy + 4 * s, 12 * s, 15, 165, 4 * s, INK)
    elif mood == "serious":
        line(cx - 10 * s, cy + 12 * s, cx + 10 * s, cy + 12 * s, 4 * s, INK)
    elif mood == "ooh":
        circle(cx, cy + 12 * s, 6 * s, INK)


# ---------------------------------------------------------------- scene
def background():
    for y in range(SH):
        t = y / (SH - 1)
        _span(y, 0, SW, lerp(WALL_TOP, WALL_BOT, t))
    # darker side edges: the fridge walls closing in
    rect(0, 0, 46, H, EDGE)
    rect(W - 46, 0, W, H, EDGE)
    rect(0, 0, W, 34, EDGE)
    rect(0, H - 26, W, H, EDGE)
    # faint condensation dots on the back wall
    for (x, y, r) in [(140, 120, 4), (330, 90, 3), (640, 150, 4), (930, 220, 3),
                      (90, 470, 3), (950, 500, 4), (220, 730, 3), (880, 740, 3)]:
        circle(x, y, r, C("2a3560"))


def bulb_and_glow():
    # warm glow: nested ellipses, colour lerped from glow to wall colour
    for i in range(24, 0, -1):
        t = i / 24
        col = lerp(WALL_TOP, GLOW, (1 - t) * 0.9 + 0.1)
        ellipse(512, 96, int(300 * t) + 40, int(150 * t) + 26, col)
    # bulb fitting + bulb
    rect(492, 52, 532, 66, INK)
    circle(512, 82, 24, BULB)
    circle(512, 82, 15, WHITE)


def clock():
    circle(872, 118, 52, INK)
    circle(872, 118, 46, WHITE)
    for a, ln in ((0, 10), (90, 10), (180, 10), (270, 10)):
        r = math.radians(a)
        line(872 + 36 * math.cos(r), 118 + 36 * math.sin(r),
             872 + (36 + ln) * math.cos(r), 118 + (36 + ln) * math.sin(r),
             4, INK)
    # 3:00 -- hour hand east, minute hand north
    line(872, 118, 872 + 26, 118, 6, INK)
    line(872, 118, 872, 118 - 36, 5, INK)
    circle(872, 118, 5, INK)


def shelf(y):
    rect(70, y, 954, y + 8, SHELF_TOP)
    rect(70, y + 8, 954, y + 22, SHELF_FRONT)
    rect(70, y + 22, 954, y + 26, SHELF_EDGE)


def milk_guard():
    # shadow, then celery spear behind the carton
    ellipse(225, 332, 62, 10, C("4c5878"))
    line(292, 196, 306, 332, 9, CELERY)
    ellipse(296, 190, 16, 9, CELERY)
    # shield: a cracker held out front-left
    circle(158, 282, 26, CRACKER)
    circle(158, 282, 18, C("d9a85e"))
    for (dx, dy) in ((-8, -6), (8, -6), (0, 4), (-7, 8), (7, 8)):
        circle(158 + dx, 282 + dy, 2, C("b98a45"))
    # carton: trapezoid, wider at the bottom
    polygon([(184, 196), (256, 196), (272, 330), (168, 330)], MILK)
    polygon([(184, 196), (256, 196), (262, 252), (178, 252)], C("e8e4d6"))
    # red cap + helmet bowl sitting right on it
    rect(202, 168, 238, 196, MILK_CAP)
    pieslice(220, 172, 26, 180, 360, HELMET)
    # blue label stripe
    polygon([(176, 268), (264, 268), (268, 306), (172, 306)], MILK_LABEL)
    # serious guard face + stern brows
    face(220, 236, 0.9, "serious")
    line(196, 218, 210, 222, 4, INK)
    line(230, 222, 244, 218, 4, INK)


def pickle_poker():
    ellipse(790, 332, 72, 10, C("4c5878"))
    # jar: glass body, metal lid, pickles inside
    rrect(722, 186, 858, 330, 16, JAR)
    rrect(728, 192, 852, 324, 12, C("dcecc4"))
    for (x, w) in ((742, 26), (777, 26), (812, 26)):
        rrect(x, 210, x + w, 318, 13, PICKLE)
        rrect(x + 5, 216, x + w - 5, 312, 9, PICKLE2)
        for dy in (236, 262, 288):
            circle(x + w // 2, dy, 3, C("476b2e"))
    rect(716, 168, 864, 188, LID)
    rect(716, 168, 864, 176, C("d4d8e0"))
    # two playing cards leaning on the shelf in front of the jar
    polygon([(690, 292), (724, 284), (736, 322), (702, 330)], CARD)
    polygon([(742, 296), (774, 292), (780, 330), (748, 332)], CARD)
    circle(710, 306, 6, CHIP_R)
    circle(760, 312, 6, INK)
    # poker chips stacked beside the jar
    for i, col in enumerate((CHIP_Y, CHIP_R, CHIP_Y)):
        ellipse(884, 318 - i * 9, 20, 7, col)
    # one pickle leaning out of the jar, watching the game
    rrect(846, 150, 868, 196, 11, PICKLE)
    circle(857, 168, 6, WHITE)
    circle(857, 168, 3, INK)


def container(x, y, w, h, lid, body, mood="happy", tilt=0):
    """A leftover tub with a lid and a face, sitting on shelf y."""
    rrect(x, y - h, x + w, y, 10, body)
    rrect(x - 4, y - h - 12, x + w + 4, y - h + 4, 7, lid)
    face(x + w // 2, y - h + h // 2 + 4, 0.85, mood)


def leftovers_meeting():
    ellipse(512, 646, 170, 12, C("4c5878"))
    # chart board on an easel, right of the meeting
    line(768, 540, 748, 600, 6, INK)
    line(852, 540, 872, 600, 6, INK)
    rrect(742, 424, 878, 544, 10, BOARD)
    rect(742, 424, 878, 436, C("e0dcc8"))
    for i, bh in enumerate((36, 62, 92)):
        rect(762 + i * 34, 524 - bh, 786 + i * 34, 524, BAR)
    line(760, 516, 862, 440, 5, ARROW)
    polygon([(862, 440), (844, 442), (858, 458)], ARROW)
    # the plate table
    ellipse(512, 588, 150, 26, C("d8dce6"))
    ellipse(512, 586, 132, 20, PLATE)
    # four tubs seated around the plate
    container(330, 640, 84, 62, LID_COLORS[0], BODY_COLORS[0])
    container(428, 640, 84, 62, LID_COLORS[1], BODY_COLORS[1], "ooh")
    container(600, 640, 84, 62, LID_COLORS[2], BODY_COLORS[2])
    container(700, 640, 84, 62, LID_COLORS[3], BODY_COLORS[3], "happy")
    # presenter on a cracker podium behind the plate, pointer to the chart
    rrect(478, 560, 546, 578, 6, CRACKER)
    container(484, 560, 56, 48, LID_COLORS[4], BODY_COLORS[4], "happy")
    line(540, 528, 742, 470, 5, C("e8e4d6"))


def cake_and_cheese():
    # floor shadows
    ellipse(760, 948, 150, 14, C("070a18"))
    ellipse(280, 946, 110, 12, C("070a18"))
    # cheese wedge peeking, bottom-left
    polygon([(196, 940), (196, 830), (372, 940)], CHEESE)
    circle(250, 890, 12, CHEESE_HOLE)
    circle(300, 912, 9, CHEESE_HOLE)
    circle(228, 922, 7, CHEESE_HOLE)
    circle(238, 872, 8, WHITE)
    circle(238, 872, 4, INK)
    circle(268, 872, 8, WHITE)
    circle(268, 872, 4, INK)
    # cake plate
    ellipse(760, 936, 142, 24, PLATE)
    # cake with one slice already gone (a narrow wedge on the right)
    pieslice(760, 830, 108, 15, 345, CAKE_BODY)
    # frosting rim along the visible edge, with dollops on top
    arc(760, 830, 102, 15, 345, 14, CAKE_FROST)
    for a in (50, 90, 130, 170, 210, 250, 290, 320):
        r = math.radians(a)
        circle(760 + 96 * math.cos(r), 830 + 96 * math.sin(r), 9, CAKE_FROST)
    # the missing wedge shows the plate through it
    pieslice(760, 830, 108, -15, 15, PLATE)
    # the stolen slice, lying on the plate beside the cake
    polygon([(884, 908), (884, 862), (936, 908)], CAKE_BODY)
    polygon([(884, 862), (884, 876), (906, 888)], CAKE_FROST)
    # cherry on top
    circle(742, 730, 14, CHERRY)
    line(742, 718, 756, 704, 4, CELERY)
    # crumbs where the slice was
    for (x, y, r) in [(872, 884, 5), (890, 902, 4), (858, 912, 4)]:
        circle(x, y, r, CAKE_BODY)
    # sunglasses: the cake pretending it was never touched
    rrect(700, 792, 748, 816, 8, INK)
    rrect(772, 792, 820, 816, 8, INK)
    line(748, 802, 772, 802, 5, INK)
    line(700, 800, 688, 794, 5, INK)
    line(820, 800, 832, 794, 5, INK)
    # jam jar watching from the far left
    rrect(96, 856, 168, 940, 12, JAM)
    rect(104, 838, 160, 858, LID)
    face(132, 900, 0.7, "ooh")


def draw():
    background()
    bulb_and_glow()
    clock()
    shelf(330)
    milk_guard()
    pickle_poker()
    shelf(640)
    leftovers_meeting()
    cake_and_cheese()


# ---------------------------------------------------------------- PNG out
def png_bytes(rgb, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    # 2x2 box downsample to the final 1024x1024
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            for ch in range(3):
                s = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * SW + x * SS) * 3 + ch
                    s += buf[base] + buf[base + 3]
                out[(y * W + x) * 3 + ch] = s // 4
    data = png_bytes(out, W, H)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(data)
    os.chmod(OUT, 0o644)
    print("wrote %s (%d bytes)" % (OUT, len(data)))


if __name__ == "__main__":
    main()
