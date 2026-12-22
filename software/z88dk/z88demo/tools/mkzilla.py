#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Write src/ZILLA.INC, the CADzilla monster of Z88DEMO's screen A.

The monster is pixel art: five poses of 48 x 48 cells, facing right, each
drawn here from a few low-resolution polygons with Pillow. ZDMONST.Z88 draws
every cell as a 4 x 4 pixel block, into buffer 1's free rasters, once; after
that a pose is one GCOPY.

A pose in ZILLA.INC is a list of filled rectangles, one color after another:
    DB color, n             n = 0..255 rectangles of this color
    DB x, y, w, h           (n times) in cells, y up from the pose's bottom;
                            w, h are the size less one
    ...
    DB 0, 0                 the end (color 0 isn't used)
The sky round the monster isn't in the list: the program fills it first.

Usage (from anywhere):
    python3 software/z88dk/z88demo/tools/mkzilla.py             writes ZILLA.INC
    python3 software/z88dk/z88demo/tools/mkzilla.py --preview f.png    a picture
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

N = 48                              # cells a side
SKY = 0

# The Bt453's default palette: hue * 32 + level (CZ88GFX.INC)
BLUE, GREEN, CYAN, RED, YELLOW, WHITE = 32, 64, 96, 128, 192, 224
EDGE = GREEN + 5                    # outline
SKIN = GREEN + 15
LIT = GREEN + 21                    # scales, near leg
BELLY = YELLOW + 20
FIN = CYAN + 26
FIN2 = CYAN + 14
MOUTH = RED + 26
TOOTH = WHITE + 31
EYE = YELLOW + 31
PUPIL = GREEN + 1

HUES = {1: (0, 0, 1), 2: (0, 1, 0), 3: (0, 1, 1), 4: (1, 0, 0),
        6: (1, 1, 0), 7: (1, 1, 1)}


def pose(front, back, tail, roar):
    """One pose: how far the near and far feet are ahead of the hips, the
    tail tip's lift, and the mouth open or shut."""
    im = Image.new("L", (N, N), SKY)
    d = ImageDraw.Draw(im)

    def leg(dx, lift, col):
        d.ellipse((17 + dx // 2, 27, 29 + dx // 2, 41 - lift), fill=col)
        d.polygon([(20 + dx, 37), (28 + dx, 37), (28 + dx, 47 - lift),
                   (20 + dx, 47 - lift)], fill=col)
        d.rectangle((20 + dx, 44 - lift, 32 + dx, 47 - lift), fill=col)
        for t in (27, 30, 33):      # toes
            d.point((t + dx - 1, 47 - lift), fill=TOOTH)

    t = tail
    # fins first: the body covers their roots
    fins = [((25, 5), (20, 5), (24, 10)), ((23, 9), (15, 9), (21, 16)),
            ((20, 14), (10, 14), (17, 23)), ((17, 21), (6, 21), (13, 30)),
            ((13, 28), (4, 29 - t // 2), (9, 35)),
            ((8, 34), (1, 34 - t), (5, 39 - t // 2))]
    for i, f in enumerate(fins):
        d.polygon(f, fill=FIN2 if i % 2 else FIN)
    leg(back[0], back[1], EDGE + 4)
    # tail, body, neck
    d.polygon([(0, 39 - t), (6, 39 - t // 2), (12, 34), (16, 26), (19, 18),
               (23, 11), (27, 7), (34, 10), (35, 16), (36, 22), (35, 30),
               (32, 38), (18, 40), (11, 43), (5, 43 - t // 2)], fill=SKIN)
    d.polygon([(32, 13), (34, 16), (35, 22), (34, 30), (31, 37), (27, 37),
               (30, 28), (30, 20)], fill=BELLY)
    for y in range(15, 37, 3):      # belly plates
        d.line((28, y, 35, y), fill=0)
    for y in range(15, 37, 3):
        for x in range(28, 36):
            if im.getpixel((x, y)) == 0:
                im.putpixel((x, y), YELLOW + 13)
    # head
    d.polygon([(25, 8), (27, 3), (31, 1), (35, 2), (38, 4), (43, 4), (45, 6),
               (45, 8), (34, 9), (30, 13)], fill=SKIN)
    d.line((29, 2, 34, 2), fill=LIT)
    if roar:
        d.polygon([(33, 9), (45, 9), (40, 14), (34, 13)], fill=MOUTH)
        d.polygon([(29, 9), (33, 9), (35, 12), (42, 14), (42, 16), (39, 18),
                   (32, 18), (28, 14)], fill=SKIN)
        for x in (36, 39, 42, 44):
            d.point((x, 9), fill=TOOTH)
        for x in (37, 40):
            d.point((x, 13), fill=TOOTH)
    else:
        d.polygon([(31, 9), (44, 9), (43, 11), (33, 13)], fill=SKIN)
        d.line((36, 9, 44, 9), fill=MOUTH)
        for x in (38, 41, 44):
            d.point((x, 9), fill=TOOTH)
    d.rectangle((35, 4, 37, 5), fill=EYE)
    d.point((37, 5), fill=PUPIL)
    d.line((34, 3, 37, 3), fill=EDGE)
    d.point((44, 5), fill=EDGE)     # nostril
    leg(front[0], front[1], SKIN)
    d.arc((17 + front[0] // 2, 27, 29 + front[0] // 2, 41), 180, 330, fill=LIT)
    # arm and claws
    ay = 20 if roar else 22
    d.line((31, 20, 37, ay + 2), fill=EDGE, width=2)
    d.line((32, 19, 38, ay + 1), fill=LIT, width=2)
    d.rectangle((38, ay - 1, 40, ay + 1), fill=LIT)
    claws = [(41, ay - 1), (41, ay + 1)]
    for x, y in ((24, 14), (22, 19), (26, 18), (20, 25), (24, 24), (16, 31),
                 (12, 37), (28, 9), (7, 41)):       # scales
        if im.getpixel((x, y)) == SKIN:
            im.putpixel((x, y), LIT)
            im.putpixel((x + 1, y), LIT)
    for c in claws:
        im.putpixel(c, TOOTH)
    # a dark outline: skin cells next to the sky
    src = im.copy()
    for y in range(N):
        for x in range(N):
            if src.getpixel((x, y)) not in (SKIN, LIT):
                continue
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < N and 0 <= ny < N and src.getpixel((nx, ny)) == SKY:
                    im.putpixel((x, y), EDGE)
                    break
    return im


# near foot (dx, lift), far foot, tail lift, mouth
POSES = [("walk 1", pose((4, 0), (-6, 1), 0, False)),
         ("pass", pose((-1, 0), (1, 2), 3, False)),
         ("walk 2", pose((-6, 0), (4, 0), 6, False)),
         ("roar 1", pose((3, 0), (-4, 0), 5, True)),
         ("roar 2", pose((3, 0), (-4, 0), 1, True))]


def rects(im):
    """Cover each color's cells with rectangles, greedily: {color: [x,y,w,h]}"""
    left = {(x, y): im.getpixel((x, N - 1 - y)) for y in range(N)
            for x in range(N) if im.getpixel((x, N - 1 - y)) != SKY}
    out = {}
    while left:
        (x, y), c = min(left.items(), key=lambda k: (k[0][1], k[0][0]))
        w = 1
        while left.get((x + w, y)) == c:
            w += 1
        h = 1
        while all(left.get((x + i, y + h)) == c for i in range(w)):
            h += 1
        for i in range(w):
            for j in range(h):
                del left[(x + i, y + j)]
        out.setdefault(c, []).append((x, y, w - 1, h - 1))
    return out


def write_inc(path):
    out = ["; SPDX-License-Identifier: GPL-3.0-or-later",
           "; Copyright (C) 2026 Todd Houg", ";",
           "; ZILLA.INC -- written by tools/mkzilla.py; don't edit. The poses of",
           "; the CADzilla monster: DB color,n / DB x,y,w-1,h-1 (n times), in",
           "; cells, y up; DB 0,0 ends a pose.", ";"]
    total = 0
    for i, (name, im) in enumerate(POSES):
        out.append("POSE%d:                          ;%s" % (i, name))
        for c, rs in rects(im).items():
            out.append("        DB      %d,%d" % (c, len(rs)))
            for k in range(0, len(rs), 4):
                out.append("        DB      " + ", ".join(
                    "%d,%d,%d,%d" % r for r in rs[k:k + 4]))
            total += 2 + 4 * len(rs)
        out.append("        DB      0,0")
        total += 2
    path.write_text("\n".join(out) + "\n;\n")
    print("%s: %d poses, %d bytes" % (path.name, len(POSES), total))


def preview(path):
    im = Image.new("RGB", (len(POSES) * N * 4, N * 4), (0, 0, 40))
    for i, (_, p) in enumerate(POSES):
        for y in range(N):
            for x in range(N):
                c = p.getpixel((x, y))
                if c != SKY:
                    lv = (c & 31) * 255 // 31
                    rgb = tuple(lv * k for k in HUES[c >> 5])
                    im.paste(rgb, ((i * N + x) * 4, y * 4,
                                   (i * N + x) * 4 + 4, y * 4 + 4))
    im.save(path)


ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--preview", metavar="PNG")
args = ap.parse_args()
if args.preview:
    preview(args.preview)
else:
    write_inc(Path(__file__).resolve().parent.parent / "src" / "ZILLA.INC")
