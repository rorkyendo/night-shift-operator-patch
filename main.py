#!/usr/bin/env python3
"""Retro-futuristic mission patch for a night-shift AI operator.

Everything is drawn with a tiny screen-print rasteriser written
against the standard library only: shapes become polygons, polygons
are even-odd scanline filled on a double-size canvas, the canvas is
box-downsampled, and the result is wrapped as a 1024x1024 PNG at
/output/entry.png (MAKEFUN_OUTPUT_DIR relocates it locally).
"""
import math
import os
import struct
import zlib

EDGE = 1024         # final image edge in pixels
OVER = 2            # supersampling factor
GRID = EDGE * OVER  # working canvas edge

# Flat inks, screen-print style.
DEEP = (11, 24, 48)
NAVY = (18, 40, 75)
SKY = (23, 58, 94)
TEAL = (31, 122, 120)
CREAM = (244, 233, 208)
PAPER = (250, 243, 222)
EMBER = (232, 93, 38)
GOLD = (242, 183, 5)
ALERT = (196, 48, 49)

pixels = bytearray(GRID * GRID * 3)


def paint(shapes, ink):
    """Even-odd fill of polygons expressed in final-image units."""
    sides = []
    top, bottom = GRID, 0
    for shape in shapes:
        scaled = [(x * OVER, y * OVER) for x, y in shape]
        for (ax, ay), (bx, by) in zip(scaled, scaled[1:] + scaled[:1]):
            if ay == by:
                continue
            if ay > by:
                ax, ay, bx, by = bx, by, ax, ay
            sides.append((ay, by, ax, (bx - ax) / (by - ay)))
            top = min(top, int(ay))
            bottom = max(bottom, int(by))
    run = bytes(ink)
    for row_y in range(max(0, top), min(GRID, bottom + 1)):
        probe = row_y + 0.5
        hits = sorted(ax + (probe - ay) * slope
                      for ay, by, ax, slope in sides
                      if ay <= probe < by)
        base = row_y * GRID * 3
        for k in range(0, len(hits) - 1, 2):
            start = max(0, int(math.ceil(hits[k] - 0.5)))
            stop = min(GRID, int(math.ceil(hits[k + 1] - 0.5)))
            if stop > start:
                pixels[base + start * 3:base + stop * 3] = \
                    run * (stop - start)


def orbit(cx, cy, rx, ry, angles):
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a))
            for a in angles]


def disc(cx, cy, radius, steps=72):
    return orbit(cx, cy, radius, radius,
                 [2 * math.pi * i / steps for i in range(steps)])


def oval(cx, cy, rx, ry, tilt=0.0, steps=72):
    ct, st = math.cos(tilt), math.sin(tilt)
    return [(cx + x * ct - y * st, cy + x * st + y * ct)
            for x, y in orbit(0, 0, rx, ry,
                              [2 * math.pi * i / steps
                               for i in range(steps)])]


def rounded(x, y, w, h, radius):
    """Rounded rectangle polygon; each corner swept in 9 points."""
    outline = []
    corners = ((x + w - radius, y + radius, -90),
               (x + w - radius, y + h - radius, 0),
               (x + radius, y + h - radius, 90),
               (x + radius, y + radius, 180))
    for cx, cy, begin in corners:
        outline += orbit(cx, cy, radius, radius,
                         [math.radians(begin + i * 11.25)
                          for i in range(9)])
    return outline


def bar(p, q, width):
    """Thick segment as a rectangle (caps come from trace())."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    return [(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny),
            (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)]


def trace(points, width, ink):
    # Paint segment by segment: one even-odd fill of overlapping
    # bars would punch holes where they cross. A disc at every
    # vertex rounds the joints and the end caps.
    for p, q in zip(points, points[1:]):
        paint([bar(p, q, width)], ink)
    for x, y in points:
        paint([disc(x, y, width / 2, 20)], ink)


def arc(cx, cy, radius, a0, a1, steps=40):
    return orbit(cx, cy, radius, radius,
                 [a0 + (a1 - a0) * i / steps
                  for i in range(steps + 1)])


def star(cx, cy, radius, ink):
    spikes = []
    for i in range(8):
        angle = math.pi * i / 4 - math.pi / 2
        reach = radius if i % 2 == 0 else radius * 0.22
        spikes.append((cx + reach * math.cos(angle),
                       cy + reach * math.sin(angle)))
    paint([spikes], ink)


# ------------------------------------------------------------------
# Lettering. Glyphs are stroke polylines inside a 0.72-by-1.0 box
# (y pointing down), encoded as text: polylines separated by ";",
# points as "x,y" pairs, and "@cx,cy,rx,ry,from,to[,steps]" for an
# elliptical arc segment (angles in degrees).
LETTERS = {
    "N": "0,1 0,0 0.72,1 0.72,0",
    "I": "0.36,0 0.36,1;0.08,0 0.64,0;0.08,1 0.64,1",
    "G": "@0.38,0.5,0.34,0.5,-55,300;0.40,0.55 0.72,0.55 0.72,0.82",
    "H": "0,0 0,1;0.72,0 0.72,1;0,0.5 0.72,0.5",
    "T": "0,0 0.72,0;0.36,0 0.36,1",
    "S": ("0.66,0.16 0.48,0.02 0.22,0.04 0.06,0.20 0.10,0.38 "
          "0.30,0.48 0.54,0.55 0.68,0.70 0.60,0.92 0.36,1.0 "
          "0.12,0.94 0.04,0.80"),
    "F": "0.68,0 0,0 0,1;0,0.48 0.52,0.48",
    "O": "@0.36,0.5,0.36,0.5,0,360,28",
    "P": "0,1 0,0 0.48,0;@0.48,0.25,0.24,0.25,-90,90;0.48,0.5 0,0.5",
    "E": "0.66,0 0,0 0,1 0.68,1;0,0.5 0.54,0.5",
    "R": ("0,1 0,0 0.48,0;@0.48,0.25,0.24,0.25,-90,90;"
          "0.48,0.5 0,0.5;0.38,0.5 0.72,1"),
    "A": "0,1 0.36,0 0.72,1;0.16,0.66 0.56,0.66",
    "0": "@0.36,0.5,0.33,0.5,0,360,28",
    "3": ("0.08,0.10 0.34,0 0.58,0.10 0.62,0.30 0.44,0.47 0.24,0.50;"
          "0.44,0.47 0.64,0.62 0.62,0.86 0.38,1.0 0.10,0.90"),
    ".": "",
    ":": "",
    " ": "",
}
PUNCT = {".": [(0.36, 0.94)], ":": [(0.36, 0.30), (0.36, 0.72)]}


def glyph_paths(spec):
    """Decode one LETTERS entry into a list of polylines."""
    paths = []
    for chunk in spec.split(";"):
        if not chunk:
            continue
        if chunk.startswith("@"):
            nums = [float(v) for v in chunk[1:].split(",")]
            cx, cy, rx, ry, a0, a1 = nums[:6]
            steps = int(nums[6]) if len(nums) > 6 else 18
            paths.append(orbit(
                cx, cy, rx, ry,
                [math.radians(a0 + (a1 - a0) * i / steps)
                 for i in range(steps + 1)]))
        else:
            paths.append([tuple(float(v) for v in pair.split(","))
                          for pair in chunk.split()])
    return paths


def letter(ch, origin, ux, uy, vx, vy, cap, ink):
    """u = rightward unit vector, v = downward, cap = cap height."""
    weight = cap * 0.17

    def place(x, y):
        return (origin[0] + (x * ux + y * vx) * cap,
                origin[1] + (x * uy + y * vy) * cap)

    for path in glyph_paths(LETTERS[ch]):
        trace([place(x, y) for x, y in path], weight, ink)
    for x, y in PUNCT.get(ch, []):
        gx, gy = place(x, y)
        paint([disc(gx, gy, weight * 0.62, 20)], ink)


def curved(text, cx, cy, radius, centre_deg, cap, ink, flip=False):
    step = math.degrees((cap * 0.95) / radius)
    span = step * (len(text) - 1)
    for i, ch in enumerate(text):
        if flip:
            # Bottom arc: tops lean toward the centre while the
            # word still reads left to right.
            ang = math.radians(centre_deg + span / 2 - i * step)
            ux, uy = math.sin(ang), -math.cos(ang)
            vx, vy = math.cos(ang), math.sin(ang)
        else:
            ang = math.radians(centre_deg - span / 2 + i * step)
            ux, uy = -math.sin(ang), math.cos(ang)
            vx, vy = -math.cos(ang), -math.sin(ang)
        gx, gy = cx + radius * math.cos(ang), cy + radius * math.sin(ang)
        origin = (gx - (0.36 * ux + 0.5 * vx) * cap,
                  gy - (0.36 * uy + 0.5 * vy) * cap)
        letter(ch, origin, ux, uy, vx, vy, cap, ink)


def straight(text, cx, cy, cap, ink):
    advance = cap * 0.95
    first = cx - advance * (len(text) - 1) / 2
    for i, ch in enumerate(text):
        letter(ch, (first + i * advance - 0.36 * cap, cy - 0.5 * cap),
               1, 0, 0, 1, cap, ink)


# ------------------------------------------------------------------
# The emblem itself, painted back to front.

def scene():
    paint([[(0, 0), (EDGE, 0), (EDGE, EDGE), (0, EDGE)]], DEEP)
    for x, y, r in ((70, 90, 16), (950, 70, 13), (60, 940, 13),
                    (960, 950, 17), (120, 520, 9), (905, 500, 9)):
        star(x, y, r, GOLD)

    cx = cy = 512
    # Patch body: cream rim, navy lettering ring, sky field.
    paint([disc(cx, cy, 500, 128)], CREAM)
    paint([disc(cx, cy, 486, 128)], NAVY)
    paint([disc(cx, cy, 388, 128)], SKY)

    # Crescent moon upper left: gold disc eclipsed by sky.
    paint([disc(348, 322, 118, 96)], GOLD)
    paint([disc(398, 292, 104, 96)], SKY)
    for x, y, r, ink in ((268, 468, 30, CREAM), (716, 268, 34, CREAM),
                         (792, 420, 22, GOLD), (612, 196, 20, CREAM)):
        star(x, y, r, ink)
    for x, y in ((470, 210), (790, 560), (238, 600), (660, 640)):
        paint([disc(x, y, 9, 20)], CREAM)

    # Orbit swoosh behind the operator, satellite riding the ring.
    ring = oval(cx, 584, 356, 108, math.radians(-16), 128)
    trace(ring + [ring[0]], 26, EMBER)
    paint([disc(824, 452, 28, 40)], EMBER)
    star(824, 452, 18, CREAM)

    # Bust: ember jacket shoulders, navy collar V.
    paint([[(300, 896), (316, 716), (392, 640), (632, 640),
             (708, 716), (724, 896)]], EMBER)
    paint([[(452, 640), (572, 640), (512, 748)]], NAVY)
    # Chest terminal with a bold prompt.
    paint([rounded(436, 692, 152, 92, 18)], DEEP)
    trace([(472, 716), (504, 738), (472, 760)], 15, GOLD)
    trace([(522, 762), (556, 762)], 15, CREAM)
    # Shoulder patches: crescent disc left, star right.
    paint([disc(368, 714, 34, 48)], NAVY)
    paint([disc(368, 714, 22, 48)], GOLD)
    paint([disc(378, 706, 19, 48)], NAVY)
    paint([disc(656, 714, 34, 48)], NAVY)
    star(656, 714, 22, CREAM)

    # Neck, cream dome helmet, dark face screen.
    paint([rounded(472, 584, 80, 72, 16)], NAVY)
    paint([disc(cx, 452, 168, 128)], CREAM)
    paint([rounded(388, 356, 248, 196, 88)], DEEP)
    # Headlamp band and lamp: standard night-shift gear.
    trace(arc(cx, 452, 168, math.radians(222), math.radians(318), 40),
          34, EMBER)
    paint([disc(cx, 292, 34, 48)], NAVY)
    paint([disc(cx, 292, 21, 48)], GOLD)
    # Antenna with its signal ball.
    trace([(640, 356), (700, 262)], 16, CREAM)
    paint([disc(708, 250, 24, 40)], ALERT)
    # Headset ear cups and the microphone boom.
    paint([rounded(330, 428, 46, 104, 20)], EMBER)
    paint([rounded(648, 428, 46, 104, 20)], EMBER)
    trace([(664, 532), (640, 596), (574, 606)], 15, CREAM)
    paint([disc(562, 606, 17, 32)], ALERT)
    # Face: one wide-awake eye, one content wink, small smile.
    paint([disc(462, 448, 27, 48)], GOLD)
    paint([disc(462, 448, 12, 32)], DEEP)
    trace(arc(568, 440, 30, math.radians(15), math.radians(165), 24),
          15, GOLD)
    trace(arc(512, 486, 44, math.radians(25), math.radians(155), 24),
          14, CREAM)
    paint([disc(424, 508, 15, 32)], EMBER)
    paint([disc(600, 508, 15, 32)], EMBER)

    # Coffee mug in the operator's left hand (viewer right).
    trace([(690, 730), (752, 692)], 44, EMBER)        # arm
    paint([disc(758, 688, 28, 48)], CREAM)            # glove
    paint([rounded(706, 600, 98, 92, 14)], CREAM)     # mug body
    paint([rounded(706, 600, 98, 25, 12)], ALERT)     # mug band
    trace(arc(808, 646, 30, math.radians(-80), math.radians(80), 24),
          17, CREAM)                                   # handle
    star(755, 660, 19, NAVY)
    for sx in (736, 776):                              # steam curls
        curl = [(sx + 8 * math.sin(i / 6 * 2 * math.pi), 580 - i * 11)
                for i in range(7)]
        trace(curl, 10, CREAM)

    # Re-cut the lettering ring over anything that spilled out of
    # the sky field, then stitch dashes just inside the rim.
    paint([disc(cx, cy, 486, 128), disc(cx, cy, 388, 128)], NAVY)
    paint([disc(cx, cy, 500, 128), disc(cx, cy, 486, 128)], CREAM)
    for i in range(56):
        a = 2 * math.pi * i / 56
        p = (cx + 479 * math.cos(a), cy + 479 * math.sin(a))
        q = (cx + 479 * math.cos(a + 0.055),
             cy + 479 * math.sin(a + 0.055))
        trace([p, q], 6, CREAM)
    star(76, 512, 26, GOLD)      # separator stars
    star(948, 512, 26, GOLD)

    curved("NIGHT SHIFT", cx, cy, 434, -90, 62, CREAM)
    curved("OPERATOR", cx, cy, 434, 90, 62, CREAM, flip=True)

    # Ribbon banner carrying the shift's founding hour.
    paint([[(314, 792), (710, 792), (688, 862), (336, 862)]], GOLD)
    paint([[(314, 792), (278, 816), (314, 850)]], ALERT)
    paint([[(710, 792), (746, 816), (710, 850)]], ALERT)
    straight("EST. 03:00", 512, 827, 42, NAVY)


def encode_png():
    """Box-downsample the canvas and wrap the rows in a PNG."""
    body = bytearray()
    samples = OVER * OVER
    for y in range(EDGE):
        body.append(0)  # per-row filter byte: none
        for x in range(EDGE):
            totals = [0, 0, 0]
            for dy in range(OVER):
                base = ((y * OVER + dy) * GRID + x * OVER) * 3
                for dx in range(OVER):
                    at = base + dx * 3
                    totals[0] += pixels[at]
                    totals[1] += pixels[at + 1]
                    totals[2] += pixels[at + 2]
            body += bytes((totals[0] // samples,
                           totals[1] // samples,
                           totals[2] // samples))

    def block(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload +
                struct.pack(">I", zlib.crc32(tag + payload)
                            & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", EDGE, EDGE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + block(b"IHDR", header) +
            block(b"IDAT", zlib.compress(bytes(body), 9)) +
            block(b"IEND", b""))


def main():
    scene()
    blob = encode_png()
    # Self-check against the gate: PNG magic, square IHDR naming
    # the full edge, and comfortably inside the one-mebibyte cap.
    assert blob[:8] == b"\x89PNG\r\n\x1a\n", "missing PNG signature"
    assert struct.unpack(">II", blob[16:24]) == (EDGE, EDGE)
    assert len(blob) <= 1 << 20, "patch exceeds the size cap"
    folder = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "entry.png"), "wb") as handle:
        handle.write(blob)


if __name__ == "__main__":
    main()
