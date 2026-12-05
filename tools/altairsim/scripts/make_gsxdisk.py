#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make tools/altairsim/pristine/GSX80.DSK, the GSX disk, from the upstream archives.

    make_gsxdisk.py [--out DSK] [--verbose]

GSX80.DSK is a tracked 8MB CP/M disk holding the GSX-80 software, so that a
fresh clone runs GSX programs with no download. tools/build.sh (install_gsx.py)
and tools/demodisk.py mount a read-only copy of it as B: and PIP the runtime
from it. Its system tracks are the pristine CPM22SYS.DSK's, so it also boots
CP/M 2.2 (62K) on its own. This script is only for re-creating it from upstream.

What goes on it (tools/altairsim/upstream/README.md has each file's source):
  user 0  GSX-80 1.0 (GSX.SYS, GENGRAF.COM), DEMOGRAF.COM, GSXTEST with its
          sources, notes and licence, Udo Munk's driver sources (XTEK.MAC,
          DDXTEK.FOR), DR Graph with its sample charts, and README.TXT
  user 1  DR Draw, with its own GSX.SYS (GSX-80 1.1), which its loader needs.
          It is a separate user area so that the two GSX.SYS files can both
          be on the disk.

How:
  1. run fetch_upstream.sh, which downloads anything missing from the
     upstream cache and checks every archive and extracted file against its
     pinned SHA-256;
  2. on a temporary copy of the pristine machine, R each file onto a copy of
     the pristine EMPTY.DSK in B: (user 0, then user 1), W each one back and
     compare it with the original;
  3. copy the two system tracks (the boot loader, CCP, BDOS and BIOS) from
     the pristine CPM22SYS.DSK, as SYSGEN would;
  4. only if every file came back intact and check_dsk.py passes, write the
     disk to --out, by default the pristine GSX80.DSK, read-only.

The same inputs give the same image (the disk has no time stamps). It takes
about 30 s.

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

# The 8MB disk's two system tracks: 32 sectors of 137 bytes each.
SYSTRACKS = 2 * 32 * 137

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(SCRIPTS))
import cpmsession                                   # noqa: E402
from cpmsession import BuildError, Session, SetupError   # noqa: E402

# (upstream cache dir, files) for each user area. The lists are explicit, so
# a stray file in the cache can never reach the disk.
USER0 = [
    ("GSX", ["GSX.SYS", "GENGRAF.COM", "DEMOGRAF.COM",
             "GSXTEST.COM", "GSXTEST.TXT", "GSXTEST.ASM", "SINES.ASM", "GSXTEST.LIC",
             "XTEK.MAC", "DDXTEK.FOR"]),
    ("DRGRAPH", ["GRAPH.COM"]
     + [f"GRAPH{c}.OVL" for c in "123456789ABCD"]
     + ["GRAPHY.MNU", "GRAPHZ.TBL",
        "SAMPLE1", "SAMPLE2", "MULTIP1", "PRUEBA", "PRUVIC", "VICTOR"]),
]
USER1 = [
    ("DRDRAW", ["DRAW.COM"] + [f"DRAW.{n:03d}" for n in range(1, 10)]
     + ["FONTA.BIN", "FONTB.BIN", "FONTC.BIN", "KEYS.DRW",
        "DRMSG40.TXT", "DRMSG80.TXT", "README.TXT", "SAMPLE1.PIX", "GSX.SYS"]),
]

README = """\
GSX80.DSK -- the GSX-80 disk for CADzilla
=========================================

Made by tools/altairsim/scripts/make_gsxdisk.py from the upstream archives
listed in tools/altairsim/upstream/README.md. It boots CP/M 2.2 (62K), the
system of CPM22SYS.DSK. Mounted read-only; copy what a program needs onto its
own disk with PIP.

User 0
  GSX.SYS       GSX-80 1.0 (15 Nov 82), the GDOS (DRI)
  GENGRAF.COM   attaches the GSX loader to a program: GENGRAF NAME (DRI)
  DEMOGRAF.COM  GSX business-graphics demo, already GENGRAF'd (DRI)
  GSXTEST.COM   GSX driver test, a screen per function (John Elliott)
  GSXTEST.TXT   what each GSXTEST screen should look like
  GSXTEST.ASM, SINES.ASM   GSXTEST's RMAC source
  GSXTEST.LIC   GSXTEST's licence (zlib)
  XTEK.MAC, DDXTEK.FOR     Udo Munk's xterm Tektronix GSX driver source
  GRAPH.COM     DR Graph 1.0 (19 May 83), with GRAPH1-9.OVL, GRAPHA-D.OVL,
                GRAPHY.MNU and GRAPHZ.TBL (DRI)
  SAMPLE1, SAMPLE2, MULTIP1, PRUEBA, PRUVIC, VICTOR   DR Graph charts
  README.TXT    this file

  Run GSX programs with the CADzilla drivers (software/rmac/ddcz):
    PIP A:=B:*.*[V]      then ASSIGN.SYS and DDCZ*.PRL on A:

User 1 (USER 1)
  DR Draw: DRAW.COM, DRAW.001-009, FONTA-C.BIN, KEYS.DRW, DRMSG40/80.TXT,
  README.TXT, SAMPLE1.PIX, and its own GSX.SYS (GSX-80 1.1, 01 Oct 83),
  which DR Draw's loader needs. DR Draw needs CP/M Plus, a Z80 and about
  61K of TPA, so it does not run on this CP/M 2.2.

Digital Research's software here is public domain. GSXTEST is under the
zlib licence; Munk's driver source says "All Rights Granted".
"""


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stage(groups, dest):
    """Copy each group's files from the upstream cache into dest; returns the names."""
    names = []
    for sub, files in groups:
        for f in files:
            src = UPSTREAM / sub / f
            if not src.is_file():
                raise SetupError(f"{src} is missing after fetch_upstream.sh")
            if (dest / f).exists():
                raise SetupError(f"{f} is on the disk twice in one user area")
            shutil.copyfile(src, dest / f)
            names.append(f)
    return names


def came_back(orig, back):
    """A binary W pads the file to a 128-byte record: compare all but the padding."""
    a, b = orig.read_bytes(), back.read_bytes()
    return len(b) == -(-len(a) // 128) * 128 and b[:len(a)] == a


def put(session, user, hostdir, names):
    session.PROMPT = f"B{user}>"
    session.cmd(f"USER {user}")
    session.hostdir(hostdir)
    for n in names:
        session.cmd(f"R {n}")
    session.cmd("DIR")


def get(session, user, hostdir, names):
    session.PROMPT = f"B{user}>"
    session.cmd(f"USER {user}")
    session.hostdir(hostdir)
    for n in names:
        session.cmd(f"W {n}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(PRISTINE / "GSX80.DSK"))
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M transcript")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    try:
        r = subprocess.run([str(SCRIPTS / "fetch_upstream.sh")], cwd=REPO)
        if r.returncode != 0:
            raise SetupError("fetch_upstream.sh failed")
        with tempfile.TemporaryDirectory(prefix="make_gsxdisk-") as tmp:
            tmp = Path(tmp)
            mach, u0, u1, b0, b1 = (tmp / d for d in ("machine", "u0", "u1", "b0", "b1"))
            for d in (u0, u1, b0, b1):
                d.mkdir()
            r = subprocess.run([str(SCRIPTS / "sync_pristine.sh"), str(mach)], cwd=REPO,
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise SetupError("sync_pristine.sh failed:\n" + r.stdout + r.stderr)
            disk = mach / "SCRATCH.DSK"             # drive 1, B:: a copy of EMPTY.DSK
            names0 = stage(USER0, u0)
            (u0 / "README.TXT").write_bytes(README.replace("\n", "\r\n").encode() + b"\x1a")
            names0.append("README.TXT")
            names1 = stage(USER1, u1)

            log = tmp / "GSX80.LOG"
            session = Session(mach / "cadzilla.toml", log, args.verbose)
            try:
                session.boot()
                session.PROMPT = "B0>"
                session.cmd("B:")
                put(session, 0, u0, names0)
                put(session, 1, u1, names1)
                get(session, 1, b1, names1)
                get(session, 0, b0, names0)
                session.PROMPT = "A0>"
                session.cmd("A:")
                session.close()
            finally:
                if session.proc.poll() is None:
                    session.proc.kill()
            system = (PRISTINE / "CPM22SYS.DSK").read_bytes()[:SYSTRACKS]
            image = disk.read_bytes()
            if image[:SYSTRACKS].count(0xE5) < SYSTRACKS // 2:
                raise BuildError("the new disk's system tracks are not empty")
            disk.write_bytes(system + image[SYSTRACKS:])

            errors = cpmsession.scan(session.transcript, prompts=("A0>", "B0>", "B1>"))
            bad = [n for n in names0 if not came_back(u0 / n, b0 / n)]
            bad += [f"user 1 {n}" for n in names1 if not came_back(u1 / n, b1 / n)]
            if errors or bad:
                shutil.copyfile(log, REPO / "GSX80.LOG")
                raise BuildError("\n".join(errors + [f"{n} did not come back intact"
                                                      for n in bad])
                                 + "\n  transcript: GSX80.LOG")
            r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk.py"), str(disk)],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise BuildError("the new disk has bad sectors:\n" + r.stdout + r.stderr)

            if out.exists():
                os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
            shutil.copyfile(disk, out)
            os.chmod(out, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"  {out}: user 0 {len(names0)} files, user 1 {len(names1)} files, "
          f"all round-tripped (SHA-256 {sha(out)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
