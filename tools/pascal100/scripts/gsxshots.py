#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Picture every GSXTEST screen of a CADzilla GSX driver, and compare two sets.

    gsxshots.py shoot gsx86 <work-dir> <out-dir> [--machine M] [--device N] [--tests ...]
    gsxshots.py shoot gsx80 <work-dir> <out-dir> [--device N] [--tests ...]
    gsxshots.py suite <work-dir> <out-dir> "RUN TESTGIOS" ... [--disk D] [--machine M]
    gsxshots.py compare <dir-a> <dir-b> [--diff <dir>]

shoot boots the work/ machine headlessly, starts GSXTEST 2 on device N (1, 2 or
3: the 1024x768, 800x600 or 640x480 driver; the board's mode is set to match),
and runs each test, waiting for its picture to stop changing, then saves it as
<out-dir>/<TEST>.png (frame and overlay, as the monitor shows them) with what
the console printed in <TEST>.txt.
  gsx86  ddcz86: pascal100 (cadzilla86 by default, or --machine), with the
         work/'s GSX86.DSK as B:, GRAPHICS first, then B:GSXTEST.
  gsx80  ddcz: altairsim, GSXTEST on A: (tools/build.sh puts the GSX-80 runtime
         there).
suite runs DRI's GSX-86 test programs (GSX86TST.DSK as B: by default) after
GRAPHICS, typed at B> (RUN takes no drive): each command line in turn, a picture of every screen it shows
(<PROG>-NN.png), then RETURN, until the prompt is back.
compare says, for each test in both, whether the pictures are the same pixel
for pixel, and how many pixels differ; --diff writes the differing pixels in
white over a dimmed copy of the first.

Tests are a group letter and an item: X (the background), A1-A2, C1-C5, E5,
F1-F5, G1-G9, L1-L6, M1-M4, T2-T6; the input tests (I) wait for keys and are
left out. GSXTEST drops a key typed while it prints a menu, so each key goes
only after the menu has printed and a moment has passed.

Never run this on a work/ that an MCP server has loaded. Each test takes a few
seconds; all of them about 5 minutes.
"""
import argparse
import hashlib
import os
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO / "tools" / "altairsim" / "scripts"))
import cadzilla_png                                   # noqa: E402
import cpmsession                                     # noqa: E402
import p100session                                    # noqa: E402

TESTS = (["X", "A1", "A2"] + [f"C{i}" for i in range(1, 6)] + ["E5"]
         + [f"F{i}" for i in range(1, 6)] + [f"G{i}" for i in range(1, 10)]
         + [f"L{i}" for i in range(1, 7)] + [f"M{i}" for i in range(1, 5)]
         + [f"T{i}" for i in range(2, 7)])
SIZES = {1: (1024, 768), 2: (800, 600), 3: (640, 480)}
MAIN_END = "ESC  exit"
SUITE_KEYS = ["\r", " ", "1", "\r", "ESC", "\r"]
SUB_END = "Main menu"


class Shooter:
    def __init__(self, session, out, device, prog="GSXTEST"):
        self.s, self.out, self.device, self.prog = session, Path(out), device, prog
        self.size = SIZES[device]
        self.tmp = Path(tempfile.mkdtemp(prefix="gsxshots-"))

    def key(self, k, text, ms=60000):
        """Type k and run until text appears, then the rest of the menu and a pause."""
        out, stopped = self.s.run(ms, input=k, until=text)
        if stopped != "match":
            raise RuntimeError(f"{k!r}: no {text!r} (stopped: {stopped}): {out[-300:]!r}")
        more, _ = self.s.run(600)
        return out + more

    def picture(self):
        """Snapshot until the picture stops changing (3 the same, 2.5 s apart: an Open
        Workstation can take 5 s to clear the frame); the image and the console text."""
        snap, last, same, text = self.tmp / "s.snap", None, 0, ""
        for _ in range(60):
            out, _ = self.s.run(2500)
            text += out
            self.s.tool("snapshot", {"path": str(snap)})
            data = snap.read_bytes()
            frame, palette, _, mode, ovl = cadzilla_png.board_state(data)
            h = hashlib.sha256(frame + bytes(palette) + bytes([mode]) + ovl).digest()
            same = same + 1 if h == last else 0
            if same == 2:
                return cadzilla_png.render(str(snap), *self.size), text
            last = h
        raise RuntimeError("the picture never settled")

    def test(self, name):
        group, item = name[0], name[1:]
        if item:
            self.key(group, SUB_END)
            self.s.run(100, input=item)
        else:
            self.s.run(100, input=group)
        img, text = self.picture()
        img.save(self.out / f"{name}.png", optimize=True)
        (self.out / f"{name}.txt").write_text(text.replace("\r", ""))
        print(f"  {name}", flush=True)
        self.key("M" if name == "E5" else " ", SUB_END if item else MAIN_END, 30000)
        if item:
            self.key("M", MAIN_END)

    def suite(self, cmd, name, most=60):
        """Type cmd, a program that pauses between screens; picture each screen
        (<name>-NN.png), then press RETURN, until the prompt is back. A key that
        changes nothing is followed by the next of SUITE_KEYS (the SCRN tests
        want SPACE, a choice a digit, a locator any key, a stuck screen ESC)."""
        self.out.mkdir(parents=True, exist_ok=True)
        self.s.run(100, input=cmd + "\r")
        last, n, stuck, log = None, 0, 0, ""
        while n < most:
            img, text = self.picture()
            log += text
            if "Bdos Err" in text or "\n?" in text.replace("\r", ""):
                raise RuntimeError(f"{name}: {text.strip()[-200:]!r}")
            h = img.tobytes()
            if h != last or text.strip():
                n += 1
                img.save(self.out / f"{name}-{n:02d}.png", optimize=True)
                (self.out / f"{name}-{n:02d}.txt").write_text(text.replace("\r", ""))
                print(f"  {name}-{n:02d}", flush=True)
                last, stuck = h, 0
            else:
                stuck += 1
                if stuck >= len(SUITE_KEYS):
                    raise RuntimeError(f"{name}: no key moves it on: {log[-300:]!r}")
            if log.rstrip().endswith(self.s.PROMPT):
                return n
            key = SUITE_KEYS[stuck]
            if key == "ESC":
                self.s.monitor('TYPE "\\^["')
            else:
                self.s.run(100, input=key)
        raise RuntimeError(f"{name}: still going after {most} screens")

    def run(self, tests):
        self.out.mkdir(parents=True, exist_ok=True)
        self.key(f"{self.prog} {self.device}\r", MAIN_END)
        for t in tests:
            self.test(t)
        self.s.monitor('TYPE "\\^["')                  # ESC: out of GSXTEST
        self.s.run(20000, until=self.s.PROMPT)


def gsx_runtime(s, work, machine, disk):
    """Mount the work/'s GSX disk and run GRAPHICS; the drive GSXTEST is on.
    cadzilla86/286: the disk replaces SCRATCH.DSK as B:. cadzilla88: A: is the
    CP/M 8-16 floppy (the work/'s copy) and B: the work/ disk with GRAPHICS and
    the drivers (and too little room for more); the BIOS has no C:. So
    GSXTEST is R'd onto A: from the upstream cache (fetch_upstream.sh) and
    erased again by gsx_done, and the session works from B:, where GRAPHICS
    finds ASSIGN.SYS and the drivers. An 8088 also needs
    SW1-6 8-bit, which takes effect at the ACRTC's next reset."""
    if machine == "cadzilla88":
        if disk != "GSX86.DSK":
            raise SystemExit("cadzilla88 has two drives: only GSXTEST runs there")
        cache = SCRIPTS.parent / "upstream" / "GSX86"
        if not (cache / "GSXTEST.CMD").is_file():
            raise SystemExit(f"no {cache}/GSXTEST.CMD -- run fetch_upstream.sh")
        s.monitor("SET cad0 host_bus=8")
        s.tool("reset", {"kind": "bus"})
        s.boot()
        s.hostdir(cache)
        if "disk is full" in s.cmd("R GSXTEST.CMD"):
            raise SystemExit("no room for GSXTEST.CMD on A:")
        s.PROMPT = "B>"
        s.cmd("B:")
        s.cmd("GRAPHICS")
        return "A:"
    s.monitor("UNMOUNT fd0:drive1")
    s.monitor(f'MOUNT fd0:drive1 "{work / disk}"')
    s.cmd("GRAPHICS")
    return "B:"


def gsx_done(s, machine):
    if machine == "cadzilla88":
        s.cmd("ERA A:GSXTEST.CMD")


def shoot(args):
    tests = args.tests.split(",") if args.tests else TESTS
    work = Path(args.work).resolve()
    if "pristine" in work.parts:
        raise SystemExit("refusing to touch pristine/")
    log = Path(args.out).resolve() / "SESSION.LOG"
    Path(args.out).mkdir(parents=True, exist_ok=True)
    log.write_text(f"gsxshots.py shoot {args.kind} {work}\n")
    mode = "x".join(map(str, SIZES[args.device]))
    if args.kind == "gsx86":
        with p100session.WorkSession(work, log, args.verbose, args.machine) as s:
            s.monitor(f"SET cad0 mode={mode}")
            prog = gsx_runtime(s, work, args.machine, "GSX86.DSK")
            Shooter(s, args.out, args.device, f"{prog}GSXTEST").run(tests)
            gsx_done(s, args.machine)
            s.monitor("SET cad0 mode=1024x768")
    else:
        toml = work / "cadzilla.toml"
        s = cpmsession.Session(toml, log, args.verbose)
        try:
            s.boot()
            s.monitor(f"SET cad0 mode={mode}")
            Shooter(s, args.out, args.device).run(tests)
            s.monitor("SET cad0 mode=1024x768")
        finally:
            s.close()


def suite(args):
    work = Path(args.work).resolve()
    if "pristine" in work.parts:
        raise SystemExit("refusing to touch pristine/")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    log = out / "SESSION.LOG"
    log.write_text(f"gsxshots.py suite {work} {args.cmds}\n")
    mode = "x".join(map(str, SIZES[args.device]))
    with p100session.WorkSession(work, log, args.verbose, args.machine) as s:
        s.monitor(f"SET cad0 mode={mode}")
        gsx_runtime(s, work, args.machine, args.disk)
        s.PROMPT = "B>"                        # RUN takes no drive: work from B:
        s.cmd("B:")
        sh = Shooter(s, out, args.device)
        for cmd in args.cmds:
            name = cmd.split()[-1].split(":")[-1]
            sh.suite(cmd, name)
        s.monitor("SET cad0 mode=1024x768")


def shifted(ia, ib):
    """', each a 1-pixel shift (dx, dy)' when every pixel where ia and ib differ is
    matched by ib's pixel one step away in one direction, else ''. That is what
    text placed a pixel apart over a plain background gives: GSX-80 and GSX-86
    scale some NDC values a pixel apart (software/x86/ddcz86/README.md)."""
    w, h = ia.size
    pa, pb = ia.load(), ib.load()
    diff = [(x, y) for y in range(h) for x in range(w) if pa[x, y] != pb[x, y]]
    for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        if all(0 <= x + dx < w and 0 <= y + dy < h and pa[x, y] == pb[x + dx, y + dy]
               for x, y in diff):
            return f", each a 1-pixel shift ({dx:+d}, {dy:+d})"
    return ""


def compare(args):
    from PIL import Image, ImageChops
    a, b = Path(args.a), Path(args.b)
    names = sorted({p.stem for p in a.glob("*.png")} & {p.stem for p in b.glob("*.png")},
                   key=lambda n: (TESTS.index(n) if n in TESTS else 99, n))
    if args.diff:
        Path(args.diff).mkdir(parents=True, exist_ok=True)
    same = 0
    for n in names:
        ia, ib = Image.open(a / f"{n}.png").convert("RGB"), Image.open(b / f"{n}.png").convert("RGB")
        if ia.size != ib.size:
            print(f"  {n:4} sizes differ: {ia.size} {ib.size}")
            continue
        d = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v else 0)
        count = sum(1 for v in d.getdata() if v)
        if count == 0:
            same += 1
            print(f"  {n:4} same")
        else:
            box = d.getbbox()
            print(f"  {n:4} {count} pixels differ, within {box}{shifted(ia, ib)}")
            if args.diff:
                dim = ia.point(lambda v: v // 3)
                dim.paste((255, 255, 255), (0, 0), d)
                dim.save(Path(args.diff) / f"{n}.png", optimize=True)
    print(f"{same} of {len(names)} the same")
    return 0 if same == len(names) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("shoot")
    sp.add_argument("kind", choices=("gsx86", "gsx80"))
    sp.add_argument("work")
    sp.add_argument("out")
    sp.add_argument("--device", type=int, default=1, choices=(1, 2, 3))
    sp.add_argument("--machine", default="cadzilla86")
    sp.add_argument("--tests", help="comma-separated, e.g. X,F5,G2 (default: all)")
    sp.add_argument("--verbose", action="store_true")
    rp = sub.add_parser("suite", help="DRI's test programs: every screen, RETURN between")
    rp.add_argument("work")
    rp.add_argument("out")
    rp.add_argument("cmds", nargs="+", help='command lines, typed at B>, e.g. "RUN TESTGIOS"')
    rp.add_argument("--disk", default="GSX86TST.DSK", help="the work/ disk for B:")
    rp.add_argument("--device", type=int, default=1, choices=(1, 2, 3))
    rp.add_argument("--machine", default="cadzilla86")
    rp.add_argument("--verbose", action="store_true")
    cp = sub.add_parser("compare")
    cp.add_argument("a")
    cp.add_argument("b")
    cp.add_argument("--diff")
    args = ap.parse_args()
    if args.cmd == "shoot":
        shoot(args)
        return 0
    if args.cmd == "suite":
        suite(args)
        return 0
    return compare(args)


if __name__ == "__main__":
    sys.exit(main())
