#!/usr/bin/env python3
"""Proud Cat, Obvious Crime Scene -- a wordless picture.

Pure-stdlib rasterizer: draws the scene at 2x with scanline polygon /
ellipse fills and stamped-circle strokes, box-downsamples for
antialiasing, and writes a 1024x1024 PNG with its own encoder.
No Pillow, no fonts, no network.
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
IW = IH = W * S
px = bytearray(IW * IH * 3)


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def blend_row(y, x0, x1, col, alpha=1.0):
    if y < 0 or y >= IH:
        return
    x0 = max(0, x0)
    x1 = min(IW - 1, x1)
    if x1 < x0:
        return
    base = (y * IW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 0.999:
        px[base:base + n * 3] = bytes(col) * n
    else:
        ia = 1.0 - alpha
        r, g, b = col
        for i in range(base, base + n * 3, 3):
            px[i] = int(px[i] * ia + r * alpha)
            px[i + 1] = int(px[i + 1] * ia + g * alpha)
            px[i + 2] = int(px[i + 2] * ia + b * alpha)


def rect(x, y, w, h, col, alpha=1.0):
    for yy in range(int(y * S), int((y + h) * S)):
        blend_row(yy, int(x * S), int((x + w) * S) - 1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        blend_row(y, int(cx - dx), int(cx + dx), col, alpha)


def poly(pts, col, alpha=1.0):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            blend_row(y, int(xs[i]), int(xs[i + 1]), col, alpha)


def rot(x, y, cx, cy, deg):
    a = math.radians(deg)
    dx, dy = x - cx, y - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))


def rellipse(cx, cy, rx, ry, deg, col, alpha=1.0, seg=72):
    pts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        pts.append(rot(cx + rx * math.cos(a), cy + ry * math.sin(a),
                       cx, cy, deg))
    poly(pts, col, alpha)


def stamp(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def stroke(pts, width, col, alpha=1.0):
    """Thick polyline via stamped circles along each segment."""
    r = width / 2.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        d = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(d / max(2.0, r * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, alpha)


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def arc(cx, cy, r, a0, a1, n=40):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def leaf(cx, cy, length, width, deg, col):
    """Pointed leaf along +x, rotated by deg."""
    pts = []
    for i in range(21):
        t = i / 20
        pts.append((cx + length * t,
                    cy - width * math.sin(math.pi * t) * (1 - t * 0.35)))
    for i in range(20, -1, -1):
        t = i / 20
        pts.append((cx + length * t,
                    cy + width * math.sin(math.pi * t) * (1 - t * 0.35)))
    poly([rot(x, y, cx, cy, deg) for x, y in pts], col)
    vein = [rot(cx + 6, cy, cx, cy, deg),
            rot(cx + length * 0.92, cy, cx, cy, deg)]
    stroke(vein, 3.5, C('#2e6b34'), 0.55)


def star4(cx, cy, r, col, alpha=1.0):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, col, alpha)


def paw_print(cx, cy, scale, deg, col, alpha=0.85):
    def rp(x, y):
        return rot(cx + x * scale, cy + y * scale, cx, cy, deg)
    p = rp(0, 8)
    rellipse(p[0], p[1], 13 * scale, 10 * scale, deg, col, alpha)
    for tx, ty in ((-16, -6), (-6, -12), (6, -12), (16, -6)):
        p = rp(tx, ty)
        rellipse(p[0], p[1], 5.5 * scale, 7 * scale, deg, col, alpha)


# ---------------------------------------------------------------- palette
WALL_T, WALL_B = C('#f7e3c2'), C('#f0cf9f')
FLOOR_T, FLOOR_B = C('#c98d5a'), C('#a96f3e')
INK = C('#4a2f22')
ORANGE = C('#f59a3c')
ORANGE_D = C('#dd7f26')
ORANGE_L = C('#ffb45e')
CREAM = C('#fff3dd')
PINK = C('#f28ba8')
PINK_D = C('#e56b8c')
TERRA = C('#c25e3a')
TERRA_D = C('#a34a2c')
TERRA_L = C('#d97a52')
SOIL = C('#5b3a26')
SOIL_D = C('#402818')
SOIL_L = C('#7a5136')
GREEN = C('#4da653')
GREEN_D = C('#35793d')
GREEN_L = C('#71c46a')
GOLD = C('#f6c945')
TEAL = C('#3e8e8a')
TEAL_D = C('#2f6f6c')


def draw():
    # ---- room: wall gradient, floor, baseboard
    for y in range(0, 724):
        t = y / 724
        col = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t)
                    for i in range(3))
        rect(0, y, W, 1, col)
    for y in range(724, H):
        t = (y - 724) / (H - 724)
        col = tuple(int(FLOOR_T[i] + (FLOOR_B[i] - FLOOR_T[i]) * t)
                    for i in range(3))
        rect(0, y, W, 1, col)
    # floorboards
    for i, y in enumerate((782, 848, 924)):
        rect(0, y, W, 4, C('#8a5a30'), 0.55)
    for x in (140, 430, 720, 950):
        stroke([(x, 728), (x - 70, 1024)], 4, C('#8a5a30'), 0.4)
    rect(0, 706, W, 20, C('#e8c491'))
    rect(0, 706, W, 4, C('#caa06c'))

    # ---- window, top-left, with sun and light shaft
    rect(56, 64, 252, 356, C('#bfe6f2'))
    ellipse(150, 150, 44, 44, C('#ffd94d'))
    ellipse(238, 128, 52, 22, C('#ffffff'), 0.9)
    ellipse(272, 140, 40, 18, C('#ffffff'), 0.9)
    poly([(56, 420), (56, 372), (140, 336), (216, 384), (308, 348),
          (308, 420)], C('#8fd07a'))
    poly([(56, 420), (150, 378), (238, 408), (308, 382), (308, 420)],
         C('#74bd63'))
    for x, y, w, h in ((48, 56, 268, 16), (48, 412, 268, 16),
                       (48, 56, 16, 372), (300, 56, 16, 372),
                       (174, 56, 12, 372), (48, 232, 268, 12)):
        rect(x, y, w, h, C('#fff8ec'))
    poly([(90, 428), (316, 428), (760, 1024), (330, 1024)],
         C('#ffe9a8'), 0.16)

    # ---- picture frame knocked askew, top-right
    fcx, fcy, fd = 806, 218, 11
    frame = [rot(x, y, fcx, fcy, fd) for x, y in
             ((fcx - 128, fcy - 96), (fcx + 128, fcy - 96),
              (fcx + 128, fcy + 96), (fcx - 128, fcy + 96))]
    poly([(x + 8, y + 12) for x, y in frame], C('#000000'), 0.12)
    poly(frame, C('#8a5a30'))
    inner = [rot(x, y, fcx, fcy, fd) for x, y in
             ((fcx - 108, fcy - 76), (fcx + 108, fcy - 76),
              (fcx + 108, fcy + 76), (fcx - 108, fcy + 76))]
    poly(inner, C('#cdeef5'))
    sun = rot(fcx + 58, fcy - 34, fcx, fcy, fd)
    ellipse(sun[0], sun[1], 24, 24, C('#ffd94d'))
    hills = [rot(x, y, fcx, fcy, fd) for x, y in
             ((fcx - 108, fcy + 76), (fcx - 40, fcy + 6),
              (fcx + 18, fcy + 48), (fcx + 62, fcy + 12),
              (fcx + 108, fcy + 76))]
    poly(hills, C('#6fb85e'))

    # ---- rug
    ellipse(512, 902, 472, 118, TEAL_D)
    ellipse(512, 898, 452, 108, TEAL)
    ellipse(512, 898, 372, 82, C('#57a8a2'))
    ellipse(512, 898, 288, 58, TEAL)

    # ---- soft shadows
    ellipse(400, 948, 250, 40, C('#3a2415'), 0.22)
    ellipse(770, 918, 220, 36, C('#3a2415'), 0.22)

    # ============================================================ CAT
    # haunches + body (chest out, sitting tall)
    ellipse(395, 806, 218, 148, ORANGE)
    ellipse(395, 806, 218, 148, ORANGE_L, 0.0)
    ellipse(395, 636, 168, 214, ORANGE)
    ellipse(340, 600, 105, 180, ORANGE_L, 0.45)      # lit side
    ellipse(395, 676, 98, 156, CREAM)                  # chest bib
    # body stripes on the flanks
    for sx, sy, ln in ((252, 620, 52), (246, 690, 58), (540, 626, 50)):
        stroke([(sx, sy), (sx + (ln if sx < 395 else -ln), sy + 16)],
               15, ORANGE_D)

    # tail curling around the front of the haunches, striped, cream tip
    tail = bez((252, 788), (168, 918), (360, 978), (584, 934))
    stroke(tail, 60, ORANGE_D)
    stroke(tail, 49, ORANGE)
    for t in (0.16, 0.36, 0.56, 0.76):
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        stroke([(x - 4, y - 19), (x + 7, y + 17)], 11, ORANGE_D)
    stamp(tail[-1][0], tail[-1][1], 24, CREAM)
    stamp(tail[-1][0] - 4, tail[-1][1] - 4, 15, C('#fffaf0'))

    # front leg planted straight down, paw neat (darker edge so it reads)
    stroke([(322, 706), (316, 896)], 72, ORANGE_D)
    stroke([(322, 706), (316, 896)], 60, ORANGE)
    ellipse(316, 914, 58, 34, CREAM)
    for tx in (292, 316, 340):
        stroke([(tx, 892), (tx, 916)], 5, C('#d9b98c'))

    # raised paw, held up daintily -- with soil on it (the evidence)
    stroke([(486, 632), (574, 512)], 60, ORANGE)
    rellipse(592, 478, 47, 58, -18, ORANGE)
    rellipse(596, 486, 34, 44, -18, CREAM)
    for bx, by in ((574, 452), (596, 442), (618, 452)):
        ellipse(bx, by, 9, 12, PINK)                   # toe beans
    ellipse(596, 492, 15, 18, PINK)                    # main pad
    ellipse(566, 512, 17, 12, SOIL, 0.9)               # soil smudge
    ellipse(584, 524, 11, 8, SOIL_D, 0.9)
    ellipse(552, 498, 8, 6, SOIL_L, 0.9)

    # ears
    for sgn in (-1, 1):
        bx = 395 + sgn * 108
        poly([(bx - 62, 330), (bx + sgn * 30, 176), (bx + 66, 318)],
             ORANGE)
        poly([(bx - 34, 318), (bx + sgn * 24, 214), (bx + 42, 306)],
             PINK)

    # head, chin up
    ellipse(395, 404, 158, 146, ORANGE)
    ellipse(338, 372, 96, 104, ORANGE_L, 0.4)
    # forehead + cheek stripes
    for sx in (352, 395, 438):
        stroke([(sx, 272), (sx, 316)], 14, ORANGE_D)
    for sgn in (-1, 1):
        for dy in (0, 34):
            stroke([(395 + sgn * 148, 420 + dy),
                    (395 + sgn * 104, 434 + dy)], 12, ORANGE_D)
    # muzzle
    ellipse(395, 470, 88, 62, CREAM)
    # serene closed eyes: smug little arcs, brows raised
    for ex in (322, 468):
        stroke(arc(ex, 404, 36, 195, 345), 11, INK)
        stroke(arc(ex, 362, 30, 210, 330), 7, ORANGE_D)
    # nose + self-satisfied asymmetric smile
    poly([(378, 448), (412, 448), (395, 468)], PINK_D)
    stroke(bez((395, 468), (394, 484), (376, 492), (356, 486)), 8, INK)
    stroke(bez((395, 468), (398, 486), (422, 496), (444, 484)), 8, INK)
    # a tell-tale smudge of soil on the cheek and chest bib
    ellipse(512, 430, 13, 9, SOIL, 0.85)
    ellipse(524, 442, 8, 6, SOIL_D, 0.85)
    ellipse(448, 612, 12, 9, SOIL, 0.8)
    ellipse(462, 626, 8, 6, SOIL_L, 0.8)
    # blush + whiskers
    ellipse(282, 466, 30, 17, PINK, 0.45)
    ellipse(508, 466, 30, 17, PINK, 0.45)
    for sgn, reach in ((-1, 196), (1, 128)):
        for dy, tilt in ((-16, -14), (2, 2), (20, 18)):
            stroke([(395 + sgn * 66, 458 + dy),
                    (395 + sgn * reach, 452 + dy + tilt)], 5,
                   C('#fff8ec'), 0.9)

    # halo of innocence + sparkles
    halo = [(395 + 108 * math.cos(a), 196 + 27 * math.sin(a))
             for a in [2 * math.pi * i / 60 for i in range(61)]]
    halo = [rot(x, y, 395, 196, -7) for x, y in halo]
    stroke(halo, 17, C('#e8a91c'))
    stroke(halo, 10, GOLD)
    star4(252, 168, 26, GOLD)
    star4(548, 150, 20, GOLD)
    star4(576, 262, 15, C('#ffd94d'))

    # ====================================================== CRIME SCENE
    # soil spill spreading from the pot mouth toward the cat
    ellipse(640, 884, 150, 44, SOIL)
    ellipse(586, 866, 96, 36, SOIL)
    ellipse(668, 856, 104, 40, SOIL_L)
    ellipse(612, 848, 62, 28, SOIL_L)
    ellipse(652, 838, 52, 24, SOIL)
    ellipse(622, 824, 44, 26, SOIL)                     # heaped mound
    ellipse(606, 812, 28, 17, SOIL_L)
    ellipse(648, 806, 20, 13, SOIL)
    for cx, cy, r in ((520, 906, 13), (556, 928, 10), (700, 916, 12),
                      (486, 884, 9), (742, 894, 9), (596, 902, 8),
                      (640, 872, 7), (572, 856, 7)):
        ellipse(cx, cy, r, r * 0.72, SOIL_D)
    for cx, cy, r in ((624, 844, 6), (676, 862, 6), (548, 880, 5)):
        ellipse(cx, cy, r, r * 0.7, SOIL_L)

    # paw-print trail: from the spill, straight to the culprit
    paw_print(712, 934, 1.0, -72, SOIL_D, 0.8)
    paw_print(648, 962, 1.0, -94, SOIL_D, 0.8)
    paw_print(578, 984, 0.95, -78, SOIL_D, 0.75)

    # overturned terracotta pot on its side, wide mouth facing the cat,
    # narrow base away -- clearly tapered, resting on the soil
    poly([(676, 700), (858, 728), (858, 838), (676, 896)], TERRA)
    poly([(676, 700), (858, 728), (858, 764), (676, 756)], TERRA_L,
         0.6)
    poly([(784, 717), (820, 722), (820, 843), (784, 855)], TERRA_D,
         0.5)                                           # band
    poly([(676, 700), (724, 707), (724, 880), (676, 896)], TERRA_L)
    poly([(676, 700), (724, 707), (724, 732), (676, 728)], TERRA_D,
         0.5)
    ellipse(858, 783, 26, 55, TERRA_D)                  # base
    ellipse(858, 783, 17, 42, TERRA)
    ellipse(858, 783, 6, 10, C('#8a3d22'))             # drain hole
    ellipse(676, 798, 41, 98, TERRA_L)                  # rim
    ellipse(676, 798, 30, 82, SOIL_D)                   # dark soil mouth
    ellipse(668, 768, 18, 42, SOIL)
    ellipse(682, 830, 14, 30, SOIL_L)
    # crack + a broken shard on the floor
    stroke([(800, 742), (822, 778), (806, 812)], 5, C('#7c3520'))
    poly([(884, 896), (946, 884), (928, 922), (880, 926)], TERRA)
    poly([(884, 896), (946, 884), (936, 902), (892, 908)], TERRA_L)

    # uprooted plant sprawled out of the mouth, roots in the air
    for rx, ry, ex, ey in ((652, 812, 606, 776), (660, 830, 612, 818),
                           (648, 796, 612, 750), (668, 848, 626, 858)):
        stroke(bez((rx, ry), ((rx + ex) / 2, ry - 14),
                   ((rx + ex) / 2, ey + 10), (ex, ey)), 6,
               C('#c9a06a'))
    stem = bez((664, 806), (596, 736), (552, 696), (500, 692))
    stroke(stem, 13, GREEN_D)
    stem2 = bez((656, 828), (606, 796), (574, 776), (540, 782))
    stroke(stem2, 10, GREEN_D)
    leaf(618, 748, 100, 30, -156, GREEN)
    leaf(586, 714, 108, 33, -102, GREEN_L)
    leaf(552, 700, 94, 28, -30, GREEN)
    leaf(644, 776, 86, 26, 172, GREEN_D)
    leaf(596, 740, 80, 24, 104, GREEN)
    leaf(566, 782, 76, 23, 148, GREEN_L)
    # one brave flower still on it, flopped toward the cat
    for i in range(6):
        a = math.pi / 3 * i
        ellipse(474 + 26 * math.cos(a), 692 + 26 * math.sin(a),
                20, 20, PINK)
    ellipse(474, 692, 17, 17, GOLD)
    ellipse(468, 686, 6, 6, C('#e8a91c'))

    # a couple of fallen leaves on the rug
    leaf(742, 946, 62, 19, 24, GREEN)
    leaf(468, 874, 54, 17, 160, GREEN_L)


def write_png(path):
    # box-downsample 2x2
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * IW * 3
        r1 = (2 * y + 1) * IW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            raw.append((px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2)
            raw.append((px[i0 + 1] + px[i0 + 4] + px[i1 + 1] +
                        px[i1 + 4]) >> 2)
            raw.append((px[i0 + 2] + px[i0 + 5] + px[i1 + 2] +
                        px[i1 + 5]) >> 2)

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out = '/output/entry.png' if os.path.isdir('/output') else 'entry.png'
    size = write_png(out)
    print('wrote', out, size, 'bytes')


if __name__ == '__main__':
    main()
