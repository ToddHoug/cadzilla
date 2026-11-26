#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Sanity-check pascal100 CompuPro 8" CP/M-86 disk images (cadzilla86 machine).

The images are raw sectors with no per-sector checksum (unlike altairsim's
88-DCDD images, which check_dsk.py checks), so this checks the one structure
that a half-finished write would break: the directory.

Layout (CompuPro Disk 1, 8" double density, 625,920 bytes):
  track 0       26 x 128-byte sectors (single density, boot)
  tracks 1-76   8 x 1024-byte sectors; two system tracks (OFF = 2)
  directory     128 entries in the first 4 logical sectors of track 2,
                stored with skew 3: physical sectors 0, 3, 6, 1
  blocks        2K, 300 of them (DSM = 299), 16-bit pointers, 0-1 = directory

Every entry must be empty (E5) or have a user number 0-15, a printable 8.3
name, a sane extent and record count, block pointers in range, and no block
claimed by two entries.

Usage: check_dsk86.py <image.DSK>...   (exit status 1 if anything is wrong)
"""
import sys

SIZE = 26 * 128 + 76 * 8 * 1024          # 625,920
DIR_TRACK = 26 * 128 + 8 * 1024          # track 2, at 11,520
DIR_SECTORS = (0, 3, 6, 1)
DSM = 299
DIR_BLOCKS = 2


def problems(path):
    data = open(path, "rb").read()
    if len(data) != SIZE:
        return [f"size {len(data)}, expected {SIZE}"]
    out = []
    owner = {}
    for ls, ps in enumerate(DIR_SECTORS):
        for i in range(32):
            off = DIR_TRACK + ps * 1024 + i * 32
            e = data[off:off + 32]
            n = ls * 32 + i
            if e[0] == 0xE5:
                continue
            name = bytes(b & 0x7F for b in e[1:12])
            label = name.decode("ascii", "replace")
            if e[0] > 15:
                out.append(f"entry {n}: user {e[0]:#x}")
                continue
            if not all(0x20 <= b < 0x7F for b in name):
                out.append(f"entry {n}: unprintable name {name!r}")
                continue
            if e[12] > 31 or e[13] != 0 or e[14] > 63 or e[15] > 0x80:
                out.append(f"entry {n} {label}: extent {e[12]}/{e[13]}/{e[14]}, records {e[15]}")
            for j in range(16, 32, 2):
                blk = e[j] | e[j + 1] << 8
                if blk == 0:
                    continue
                if blk < DIR_BLOCKS or blk > DSM:
                    out.append(f"entry {n} {label}: block {blk} out of range")
                elif blk in owner:
                    out.append(f"entry {n} {label}: block {blk} also used by {owner[blk]}")
                else:
                    owner[blk] = label
    return out


def main(paths):
    if not paths:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    status = 0
    for p in paths:
        found = problems(p)
        if found:
            status = 1
            print(f"{p}: BAD")
            for f in found:
                print(f"  {f}")
        else:
            print(f"{p}: ok")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
