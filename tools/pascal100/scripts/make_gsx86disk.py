#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make the GSX-86 disks, tools/pascal100/pristine/GSX86.DSK and GSX86TST.DSK.

    make_gsx86disk.py [--from DIR] [--only GSX86|GSX86TST] [--verbose]

Both are tracked 8" CompuPro CP/M-86 data disks (the EMPTY.DSK format, 596K),
so a fresh clone runs GSX-86 programs with no download. A project with a
gsx86-runtime file gets a copy of each in its work/ (install_gsx86.py), to
mount as B:. This script is only for re-creating them from upstream.

What goes on them, all user 0 (tools/pascal100/upstream/README.md has each
file's source):
  GSX86.DSK     GSX-86 1.3's GRAPHICS.CMD (unserialized), GSXTEST 2 with its
                notes and licence, DR Graph 1.0 for CP/M-86 (GRAPH.CMD,
                GRAPHY.MNU, GRAPHZ.TBL, SAMPLE.DAT, and RUN.CMD, its RUN-86
                1.0 loader), DR Draw for CP/M-86 (DRAW.CMD, DRAW.001-008,
                DRAW.BIN, FONTB/C.BIN, DRMSG40/80.TXT, T1.PIX, TEST1.PIX), and
                README.TXT
  GSX86TST.DSK  DRI's GSX-86 test suite: RUN.CMD, TESTGIOS, MODETEST, RUBAND,
                SCRN01-29 (no 06, 16-18 or 20-23), SCRNX0, SCRNX1, the
                SUBMIT files, TSTSUITE.DOC (WordStar), and README.TXT

How:
  1. run fetch_upstream.sh (with --from DIR if given), which fills and checks
     the upstream cache against its pinned SHA-256s;
  2. on a temporary copy of the pristine cadzilla86 machine (sync_pristine.sh),
     R each file onto B:, a copy of the pristine EMPTY.DSK, then W each one
     back and compare it with the original;
  3. only if every file came back intact and check_dsk86.py passes, write the
     disk to pristine/, read-only.

The disk has no time stamps, so the same inputs should give the same image.
R and W through the host bridge are slow: both disks take about 9 minutes
(2026-12-12).

Exit status: 0 written, 1 a check failed, 2 couldn't run.
"""
import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent.parent.parent
PRISTINE = SCRIPTS.parent / "pristine"
UPSTREAM = SCRIPTS.parent / "upstream"

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(SCRIPTS))
import p100session                                  # noqa: E402
from p100session import BuildError, P100Session, SetupError   # noqa: E402

# Each disk's files, in the order they go on. The lists are explicit, so a
# stray file in the cache can never reach a disk.
DISKS = {
    "GSX86": ["GRAPHICS.CMD", "GSXTEST.CMD", "GSXTEST.TXT", "GSXTEST.LIC",
              "GRAPH.CMD", "GRAPHY.MNU", "GRAPHZ.TBL", "SAMPLE.DAT", "RUN.CMD",
              "DRAW.CMD"] + [f"DRAW.{n:03d}" for n in range(1, 9)]
             + ["DRAW.BIN", "FONTB.BIN", "FONTC.BIN", "DRMSG40.TXT", "DRMSG80.TXT",
                "T1.PIX", "TEST1.PIX"],
    "GSX86TST": ["RUN.CMD", "TESTGIOS.CMD", "MODETEST.CMD", "RUBAND.CMD", "RUBAND.DOC"]
                + [f"SCRN{n:02d}.CMD" for n in (1, 2, 3, 4, 5, 7, 8, 9, 10,
                                               11, 12, 13, 14, 15, 19)]
                + ["SCRNX0.CMD", "SCRNX1.CMD"]
                + [f"SCRN{n}.CMD" for n in range(24, 30)]
                + ["GSXTESTS.SUB", "TEST1.SUB", "TEST2.SUB", "TSTSUITE.DOC"],
}

README = {
    "GSX86": """\
GSX86.DSK -- the GSX-86 disk for CADzilla
=========================================

Made by tools/pascal100/scripts/make_gsx86disk.py from the archives listed
in tools/pascal100/upstream/README.md. A data disk: mount it as B: and run
from A:, where a project puts its drivers and ASSIGN.SYS.

  GRAPHICS.CMD  GSX-86 1.3 (14 Feb 84), the GDOS loader: A>GRAPHICS loads
                GSX-86 and the first driver in ASSIGN.SYS (DRI)
  GSXTEST.CMD   GSX driver test, a screen per function (John Elliott):
                GSXTEST {device}
  GSXTEST.TXT   what each GSXTEST screen should look like
  GSXTEST.LIC   GSXTEST's licence (zlib)
  GRAPH.CMD     DR Graph 1.0 for CP/M-86 (the TI Professional release),
                with GRAPHY.MNU, GRAPHZ.TBL and SAMPLE.DAT (DRI). It is a
                large-model program: start it with B>RUN GRAPH
  RUN.CMD       RUN-86 1.0, DR Graph's own loader (DRI). The test suite's
                RUN-86 1.1 on GSX86TST.DSK is another program
  DRAW.CMD      DR Draw for CP/M-86, with DRAW.001-008, DRAW.BIN, FONTB.BIN,
                FONTC.BIN, DRMSG40/80.TXT and the drawings T1.PIX, TEST1.PIX
                (DRI)
  README.TXT    this file

Install GSX-86 with A>GRAPHICS (or B:GRAPHICS with ASSIGN.SYS on B:), then
run the program. GRAPHICS NO removes it.

Digital Research's software here is public domain. GSXTEST is under the
zlib licence.
""",
    "GSX86TST": """\
GSX86TST.DSK -- DRI's GSX-86 test suite
=======================================

Made by tools/pascal100/scripts/make_gsx86disk.py from the archives listed
in tools/pascal100/upstream/README.md. Load GSX-86 (A>GRAPHICS) first.

  TESTGIOS.CMD  17 frames, the first test for a new driver: RUN TESTGIOS
  MODETEST.CMD  every primitive in the four writing modes: RUN MODETEST
  RUBAND.CMD    rubber-band lines (RUBAND.DOC)
  SCRN*.CMD     the test suite proper, one screen each: RUN SCRN01 ...
  RUN.CMD       DRI's loader for the tests
  GSXTESTS.SUB  every SCRN test in order; TEST1/2.SUB are its parts
  TSTSUITE.DOC  DRI's test suite documentation (WordStar, 1 Nov 83)

SCRN01-10 come from the GSX-86 1.3 distribution's Test Suite disk 1. Its
disks 2 and 3 are damaged, so everything else comes from another copy of the
suite (gsx-tst.zip, the Unofficial CP/M Web Site), a different build. There
are no SCRN06 or 16-18. That copy also has SCRN20A, SCRN20B and SCRN21-23,
which GSXTESTS.SUB doesn't run; they don't fit on this disk with the rest.

Digital Research's software here is public domain.
""",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def came_back(orig, back):
    """W writes whole 128-byte records: compare all but the padding."""
    a, b = orig.read_bytes(), back.read_bytes()
    return len(b) == -(-len(a) // 128) * 128 and b[:len(a)] == a


def make(disk, verbose):
    """Build one disk in a temporary work/ copy; returns its image bytes."""
    names = DISKS[disk]
    with tempfile.TemporaryDirectory(prefix="make_gsx86disk-") as tmp:
        tmp = Path(tmp)
        work, src, back = tmp / "work", tmp / "src", tmp / "back"
        src.mkdir()
        back.mkdir()
        for n in names:
            f = UPSTREAM / disk / n
            if not f.is_file():
                raise SetupError(f"{f} is missing after fetch_upstream.sh")
            shutil.copyfile(f, src / n)
        (src / "README.TXT").write_bytes(README[disk].replace("\n", "\r\n").encode() + b"\x1a")
        names = names + ["README.TXT"]
        r = subprocess.run([str(SCRIPTS / "sync_pristine.sh"), str(work)], cwd=REPO,
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise SetupError("sync_pristine.sh failed:\n" + r.stdout + r.stderr)
        image = work / "SCRATCH.DSK"                # B:, a copy of EMPTY.DSK
        log = tmp / f"{disk}.LOG"
        session = P100Session(work / p100session.MACHINE, log, verbose)
        try:
            session.boot()
            mounts = session.monitor("SHOW MOUNTS")
            if "pristine" in mounts:
                raise SetupError("a pristine disk is mounted:\n" + mounts)
            session.hostdir(src)
            for n in names:
                session.cmd(f"R {n} B:{n}", 300)
            session.cmd("DIR B:")
            session.cmd("STAT B:*.*")
            session.hostdir(back)
            for n in names:
                session.cmd(f"W B:{n} {n} B", 300)
            session.close()
        finally:
            if session.proc.poll() is None:
                session.proc.kill()
        errors = p100session.scan(session.transcript, errors=p100session.X86_ERRORS,
                                  prompts=("A>",))
        bad = [n for n in names if not (back / n).is_file() or not came_back(src / n, back / n)]
        if errors or bad:
            shutil.copyfile(log, REPO / f"{disk}.LOG")
            raise BuildError("\n".join(errors + [f"{n} did not come back intact" for n in bad])
                             + f"\n  transcript: {disk}.LOG")
        r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk86.py"), str(image)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise BuildError(f"the new {disk}.DSK's directory is bad:\n" + r.stdout + r.stderr)
        return image.read_bytes(), len(names)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from", dest="src", help="a local GSX collection for fetch_upstream.sh")
    ap.add_argument("--only", choices=sorted(DISKS), help="make just this disk")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M-86 transcript")
    args = ap.parse_args()
    try:
        cmd = [str(SCRIPTS / "fetch_upstream.sh")] + (["--from", args.src] if args.src else [])
        if subprocess.run(cmd, cwd=REPO).returncode != 0:
            raise SetupError("fetch_upstream.sh failed")
        for disk in ([args.only] if args.only else list(DISKS)):
            image, count = make(disk, args.verbose)
            out = PRISTINE / f"{disk}.DSK"
            if out.exists():
                os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
            out.write_bytes(image)
            os.chmod(out, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            print(f"  {out}: {count} files, all round-tripped (SHA-256 {sha(out)})")
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
