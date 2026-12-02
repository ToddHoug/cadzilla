#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Check ARCTEST's linked port accesses against the real board's rules.

On the real board an ACRTC IN or OUT goes wrong when the opcode fetched
right after it has the wrong A1 (after port 70H it must be 0, after 72H 1),
and any IN or OUT whose next fetch has a low address byte of 70H-77H makes
a spurious access to the board (stale S-100 status). altairsim models
neither.

ARCTEST's own code keeps them by construction (src/ARCIO.Z88): its only
IN is aw_sr's, which picks a safe copy of itself at run time (the same
code as dxfview's dl_sr, whose chkio.py this is adapted from). cz88gfx's
CZPORT keeps the A1 rule at any address, but where the linker puts it decides whether one of its accesses lands next to 70H-77H.
So this checks:
  1. build/ARCIO.LIS has no IN or OUT but aw_sr's four copies;
  2. every IN and OUT in CZPORT, as linked (build/ARCTEST.COM, .MAP), is
     followed by a fetch with the right A1 and a low byte outside 70H-77H.
     CZRSR is exempt while nothing that calls it (cz88gfx's CZFILL) is
     linked;
  3. every other IN or OUT to the board's ports (70H-77H) in the library
     modules (code_user: CZPAL's Bt453 writes, CZMODE's MODE write) is
     followed by a fetch outside 70H-77H. aw_sr's copies are left to its
     run-time pick. (A byte scan; it found exactly what a disassembly
     does when it was written.) src/ARCIO.Z88's pads fix a failure.

Usage: tools/chkio.py   (from anywhere; exit status 1 on a failure)
"""
import os
import re
import sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(PROJ, "build")
A1 = {0x70: 0, 0x72: 2}             # port -> A1 (as a mask) its next fetch needs

# 8080 instruction lengths for a linear sweep of CZPORT (code only)
LEN3 = {0x01, 0x11, 0x21, 0x31, 0x22, 0x2A, 0x32, 0x3A, 0xC3, 0xCD}
LEN3 |= {op for op in range(0xC2, 0x100, 8)} | {op for op in range(0xC4, 0x100, 8)}
LEN2 = {op for op in range(0x06, 0x40, 8)} | {op for op in range(0xC6, 0x100, 8)}
LEN2 |= {0xD3, 0xDB}


def symbols(mapfile):
    syms = []
    for line in open(mapfile):
        m = re.match(r"(\S+)\s+= \$([0-9A-F]+) ; addr, \w+, \S*, (\w+),", line)
        if m:
            syms.append((int(m.group(2), 16), m.group(1), m.group(3)))
    return sorted(syms)


def main():
    fails = []
    lis = open(os.path.join(BUILD, "ARCIO.LIS")).read().splitlines()
    io = [l for l in lis
          if re.search(r"\b(in\s+a,\s*\(|out\s+\()", l.split(";")[0], re.I)]
    if len(io) != 4 or not all(re.search(r"in\s+a,\s*\(ACRSR\)", l, re.I) for l in io):
        fails.append("ARCIO.Z88 has port accesses other than aw_sr's four "
                     "copies:\n    " + "\n    ".join(io))

    syms = symbols(os.path.join(BUILD, "ARCTEST.MAP"))
    com = open(os.path.join(BUILD, "ARCTEST.COM"), "rb").read()
    port = [s for s in syms if s[2] == "CZPORT"]
    if not port:
        fails.append("CZPORT is not in the map")
    else:
        start = min(a for a, _, _ in port)
        end = int(re.search(r"^__code_home_tail\s+= \$([0-9A-F]+)",
                            open(os.path.join(BUILD, "ARCTEST.MAP")).read(),
                            re.M).group(1), 16)
        fill = any(mod == "CZFILL" for _, _, mod in syms)
        a = start
        while a < end:
            op = com[a - 0x100]
            if op in (0xD3, 0xDB):
                p, nxt = com[a - 0x100 + 1], a + 2
                label = max((s for s in port if s[0] <= a), key=lambda s: s[0])[1]
                bad = []
                if p in A1 and (nxt & 2) != A1[p]:
                    bad.append("A1 of the next fetch")
                if 0x70 <= (nxt & 0xFF) <= 0x77:
                    bad.append("next fetch %04XH in xx70H-77H" % nxt)
                if bad:
                    msg = "%04XH %s %02XH in %s: %s" % (
                        a, "IN" if op == 0xDB else "OUT", p, label, ", ".join(bad))
                    if label == "CZRSR" and not fill:
                        print("note: " + msg + " (unused: no CZFILL)")
                    else:
                        fails.append(msg)
            a += 3 if op in LEN3 else 2 if op in LEN2 else 1

    mapt = open(os.path.join(BUILD, "ARCTEST.MAP")).read()
    head = lambda n: int(re.search(r"^%s\s+= \$([0-9A-F]+)" % n, mapt, re.M).group(1), 16)
    copies = head("srcopy")
    for a in range(head("__code_user_head"), head("__code_user_tail") - 1):
        op, p = com[a - 0x100], com[a - 0x100 + 1]
        if op in (0xD3, 0xDB) and 0x70 <= p <= 0x77 and not copies <= a < copies + 24:
            nxt = a + 2
            bad = []
            if p in A1 and (nxt & 2) != A1[p]:
                bad.append("A1 of the next fetch")
            if 0x70 <= (nxt & 0xFF) <= 0x77:
                bad.append("next fetch %04XH in xx70H-77H" % nxt)
            if bad:
                label = max((s for s in syms if s[0] <= a), key=lambda s: s[0])
                fails.append("%04XH %s %02XH in %s (%s): %s" % (
                    a, "IN" if op == 0xDB else "OUT", p, label[1], label[2],
                    ", ".join(bad)))

    for f in fails:
        print("chkio: " + f, file=sys.stderr)
    if fails:
        print("chkio: FAILED -- this link breaks the board's port rules; "
              "move the code (see the docstring)", file=sys.stderr)
        return 1
    print("chkio: ok -- every board port access keeps the board's port rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
