#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Check Z88DEMO's linked port accesses against the revision A board's rules.

REVA-HAZARD. On the real revision A board
  - the opcode fetched right after an ACRTC access must have A1 = 0 after port
    70H and A1 = 1 after port 72H;
  - any board IN or OUT whose next fetch has a low address byte of 70H-77H
    makes a spurious access to the board (stale S-100 status).
altairsim models neither. (Adapted from software/zcc/arctest/tools/chkio.py.)

The program's own modules do no port I/O: it is all in cz88gfx's, and where
the linker puts them decides the second rule. This checks that, then every
IN and OUT to ports 70H-77H in the linked library modules. The pad before the
stack in src/Z88DEMO.Z88 fixes a failure: change its size and rebuild, or let
--pads list the sizes that would do.

Usage: tools/chkio.py [--pads]   (from anywhere; exit status 1 on a failure)
"""
import re
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
A1 = {0x70: 0, 0x72: 2}             # port -> A1 (as a mask) its next fetch needs
# cz88gfx's modules with an IN or OUT; the scan stays out of fonts and tables
IOMODS = ("CZPORT", "CZINIT", "CZPAL", "CZOVL", "CZDBUF")


def accesses(com, syms):
    """(address, op, port, module, label) of every board IN/OUT."""
    out = []
    for i, (a, name, mod) in enumerate(syms):
        if mod not in IOMODS:
            continue
        end = syms[i + 1][0] if i + 1 < len(syms) else 0x100 + len(com)
        for p in range(a, min(end, 0xFF + len(com))):
            op, port = com[p - 0x100], com[p - 0x100 + 1]
            # (a CALL, LXI or JMP operand can look like one: not after CDH)
            if op in (0xD3, 0xDB) and 0x70 <= port <= 0x77 \
                    and com[p - 0x101] != 0xCD:
                out.append((p, "IN" if op == 0xDB else "OUT", port, mod, name))
    return out


def faults(found, shift=0):
    bad = []
    for a, op, port, mod, label in found:
        nxt = a + 2 + shift
        why = []
        if port in A1 and nxt & 2 != A1[port]:
            why.append("wrong A1 in the next fetch")
        if 0x70 <= nxt & 0xFF <= 0x77:
            why.append("next fetch %04XH is in xx70H-77H" % nxt)
        if why:
            bad.append("%04XH %s %02XH in %s (%s): %s"
                       % (a, op, port, label, mod, ", ".join(why)))
    return bad


def main():
    for src in (PROJ / "src").glob("*.Z88"):
        for n, line in enumerate(src.read_text().splitlines(), 1):
            if re.match(r"(\w+:)?\s+(IN|OUT)\s", line):
                sys.exit("chkio: %s:%d has port I/O of its own; this check "
                         "doesn't cover it" % (src.name, n))
    com = (PROJ / "build" / "Z88DEMO.COM").read_bytes()
    syms = sorted((int(a, 16), n, m) for n, a, m in re.findall(
        r"^(\S+)\s+= \$([0-9A-F]+) ; addr, \w+, \S*, (\w+),",
        (PROJ / "build" / "Z88DEMO.MAP").read_text(), re.M))
    found = accesses(com, syms)
    if {m for *_, m, _ in found} != set(IOMODS):
        sys.exit("chkio: the scan missed a module; is the map's format new?")
    if "--pads" in sys.argv[1:]:
        # CZPORT is aligned to 4, so only shifts by 4 move everything alike
        good = [s for s in range(-128, 129, 4) if not faults(found, s)]
        print("chkio: change the pad by one of:", *("%+d" % s for s in good))
        return 0
    bad = faults(found)
    for f in bad:
        print("chkio: " + f, file=sys.stderr)
    if bad:
        print("chkio: FAILED -- change the REVA-HAZARD pad in src/Z88DEMO.Z88 "
              "(--pads lists sizes)", file=sys.stderr)
        return 1
    print("chkio: ok -- %d board accesses, all followed by a safe fetch" % len(found))
    return 0


if __name__ == "__main__":
    sys.exit(main())
