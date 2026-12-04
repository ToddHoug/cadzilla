#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Copy the GSX disk's user 0 onto a project's work/ system disk (A:).

    install_gsx.py <work-dir> [--verbose]

The GSX disk, tools/altairsim/pristine/GSX80.DSK (tracked; made by
make_gsxdisk.py), holds GSX-80 1.0, GENGRAF, DEMOGRAF, GSXTEST with its sources
and notes, and DR Graph in user 0, and DR Draw in user 1. This puts user 0 on
the work machine's A:, so GSX programs run there with no download:
  1. copy the pristine disk into <work-dir>/GSX80.DSK (again if it differs);
  2. boot the work machine headlessly, mount that copy read-only as B: in
     place of whatever B: holds (CP/M has not touched B: yet, so no warm boot
     is needed), and PIP A:=B:*.*[V];
  3. idle, unmount every drive, and check A: with check_dsk.py.
The work machine file itself is not changed. Files already on A: with the
same names are replaced. DR Draw (user 1) stays on the GSX disk only: it
doesn't run on this CP/M 2.2.

tools/build.sh runs this for a project with a tracked `gsx-runtime` file
beside its src/ (software/rmac/ddcz). tools/demodisk.py uses gsx_session()
the same way. Never run it on a work/ that an MCP server has loaded.

Exit status: 0 copied, 1 a check failed, 2 couldn't run.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PRISTINE = SCRIPTS.parent / "pristine"
GSXDISK = PRISTINE / "GSX80.DSK"

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(SCRIPTS))
import cpmsession                                   # noqa: E402
from cpmsession import BuildError, Session, SetupError   # noqa: E402


# cpmsession's error patterns, plus PIP's
ERRORS = cpmsession.ERRORS + [
    (r"NO FILE.*|VERIFY ERROR.*|INVALID (FORMAT|DIGIT|SEPARATOR).*|BAD (DELIMITER|PARAMETER).*",
     "PIP"),
]


def local_copy(dest_dir):
    """The pristine GSX disk, copied into dest_dir (again if it differs)."""
    if not GSXDISK.is_file():
        raise SetupError(f"{GSXDISK} not found")
    local = Path(dest_dir) / GSXDISK.name
    if not local.is_file() or local.read_bytes() != GSXDISK.read_bytes():
        shutil.copyfile(GSXDISK, local)
        local.chmod(0o644)
    return local


def gsx_session(session, local, files=None):
    """In a booted session that hasn't touched B: yet, mount the GSX disk
    there read-only and PIP its user-0 files (all of them, or the names in
    `files`) onto A:. The caller unmounts dsk0:drive1 when it closes."""
    if "dsk0:drive1  disk  (empty)" not in session.monitor("SHOW MOUNTS"):
        session.monitor("UNMOUNT dsk0:drive1")
    _, text = session.tool("mount", {"id": "dsk0", "unit": "drive1",
                                     "path": str(Path(local).resolve()),
                                     "write_protect": True})
    session._note("mount dsk0:drive1 (GSX disk)", text)
    for spec in (files or ["*.*"]):
        session.cmd(f"PIP A:=B:{spec}[V]", 300)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("work", help="the project's work/ directory")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M transcript")
    args = ap.parse_args()
    work = Path(args.work).resolve()
    toml = work / "cadzilla.toml"
    try:
        if not toml.is_file():
            raise SetupError(f"{toml} not found -- create the work dir with sync_pristine.sh")
        if work == PRISTINE.resolve():
            raise SetupError("that is the pristine directory itself -- never use it")
        local = local_copy(work)
        log = work.parent / "build" / "GSX.LOG"
        if not log.parent.is_dir():
            log = work / "GSX.LOG"
        session = Session(toml, log, args.verbose)
        try:
            session.boot()
            mounts = session.monitor("SHOW MOUNTS")
            if "pristine" in mounts:
                raise SetupError("drive 0 is a pristine disk:\n" + mounts)
            gsx_session(session, local)
            session.cmd("DIR")
            session.close()
        finally:
            if session.proc.poll() is None:
                session.proc.kill()
        errors = cpmsession.scan(session.transcript, errors=ERRORS)
        if errors:
            raise BuildError("\n".join(errors) + f"\n  transcript: {log}")
        disk = work / "CPM22SYS.DSK"
        r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk.py"), str(disk)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise BuildError(f"{disk} has bad sectors:\n" + r.stdout + r.stderr)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"GSX runtime (user 0 of {GSXDISK.name}) copied onto A: of {work} "
          f"(transcript {log.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
