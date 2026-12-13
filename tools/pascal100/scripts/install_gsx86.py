#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Put the GSX-86 runtime into a project's pascal100 work/.

    install_gsx86.py <work-dir> [--verbose]

The GSX-86 disks, tools/pascal100/pristine/GSX86.DSK and GSX86TST.DSK
(tracked; made by make_gsx86disk.py), hold GSX-86 1.3's GRAPHICS.CMD, GSXTEST
2, DR Graph and DR Draw, and DRI's test suite. This:
  1. copies both into <work-dir> (again if pristine's differ), to mount as B:
     for a run: MOUNT fd0:drive1 "<work-dir>/GSX86.DSK";
  2. boots the work/ cadzilla86 machine headlessly, mounts that GSX86.DSK copy
     as B: in place of SCRATCH.DSK (CP/M-86 has not touched B: yet), and PIPs
     GRAPHICS.CMD onto A:, where the project's drivers are, and Rs the
     project's src/ASSIGN.SYS (if it has one) beside it: GRAPHICS reads
     ASSIGN.SYS from the current drive, not the one it was loaded from
     (A:GRAPHICS typed at B> says "Unable to Open Assign.Sys");
  3. idles, unmounts every drive, and checks the disks with check_dsk86.py.

The work machine files are not changed: the next boot has SCRATCH.DSK as B:
again. tools/build.sh runs this for a project with a tracked `gsx86-runtime`
file beside its src/ (software/x86/ddcz86). Never run it on a work/ that an
MCP pascal100 server has loaded.

Exit status: 0 installed, 1 a check failed, 2 couldn't run.
"""
import argparse
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PRISTINE = SCRIPTS.parent / "pristine"
DISKS = ("GSX86.DSK", "GSX86TST.DSK")

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(SCRIPTS))
import p100session                                  # noqa: E402
from p100session import BuildError, SetupError, WorkSession   # noqa: E402

ERRORS = p100session.X86_ERRORS + [
    (r"(?i)^\s*(NO FILE|VERIFY ERROR|INVALID FORMAT|BAD DELIMITER|BAD PARAMETER).*", "PIP"),
]


def local_copies(work):
    """Copy each GSX-86 disk into work/ if missing or different; writable there."""
    for name in DISKS:
        src, dest = PRISTINE / name, work / name
        if not src.is_file():
            raise SetupError(f"{src} not found -- make it with make_gsx86disk.py")
        if dest.is_file() and dest.read_bytes() == src.read_bytes():
            continue
        if dest.exists():
            os.chmod(dest, stat.S_IRUSR | stat.S_IWUSR)
        shutil.copyfile(src, dest)
        os.chmod(dest, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("work", help="the project's work/ directory")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M-86 transcript")
    args = ap.parse_args()
    work = Path(args.work).resolve()
    try:
        if work == PRISTINE.resolve() or "pristine" in work.parts:
            raise SetupError("that is the pristine directory -- never use it")
        local_copies(work)
        log = work.parent / "build" / "GSX86.LOG"
        if not log.parent.is_dir():
            log = work / "GSX86.LOG"
        with WorkSession(work, log, args.verbose) as s:
            s.monitor("UNMOUNT fd0:drive1")
            s._note("mount B: (GSX-86 disk)",
                    s.monitor(f'MOUNT fd0:drive1 "{work / "GSX86.DSK"}"'))
            s.cmd("ERA A:GRAPHICS.CMD")
            s.cmd("PIP A:=B:GRAPHICS.CMD[V]", 300)
            out = s.cmd("DIR A:GRAPHICS.CMD")
            assign = work.parent / "src" / "ASSIGN.SYS"
            if assign.is_file():
                s.hostdir(assign.parent)
                s.cmd("ERA A:ASSIGN.SYS")
                s.cmd("R ASSIGN.SYS")
                if "ASSIGN" not in s.cmd("DIR A:ASSIGN.SYS"):
                    raise BuildError(f"ASSIGN.SYS didn't arrive on A:\n  transcript: {log}")
        errors = p100session.scan(s.transcript, errors=ERRORS, prompts=("A>",))
        if errors or "GRAPHICS" not in out:
            raise BuildError("\n".join(errors or ["GRAPHICS.CMD didn't arrive on A:"])
                             + f"\n  transcript: {log}")
        r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk86.py"),
                            *[str(work / d) for d in DISKS]], capture_output=True, text=True)
        if r.returncode != 0:
            raise BuildError("a GSX-86 disk copy is damaged:\n" + r.stdout + r.stderr)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"GSX-86 runtime: GRAPHICS.CMD on A: of {work}, and {', '.join(DISKS)} there "
          f"to mount as B: (transcript {log.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
