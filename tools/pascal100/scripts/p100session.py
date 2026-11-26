#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Drive a pascal100 cadzilla86 work/ machine (CP/M-86 on an 8086) headlessly.

The pascal100 twin of tools/altairsim/scripts/cpmsession.py, and built on
it: P100Session is cpmsession's Session with the pascal100 specifics -- the
binary, the A> prompt, the 8086 boot address FFFF0, and the Disk 1's drives.
It starts `pascal100 <work>/cadzilla86.toml --mcp` as a child process, speaks
its line-delimited JSON-RPC on stdio, and types one CP/M-86 line per `run`.

Commands:
  smoke <work-dir>            boot, DIR A: and B:, R a host file onto B:, W it
                              back, compare; proves the machine, both disks and
                              the host bridge work
  exec <work-dir> CMD...      boot, type each CP/M-86 command, print the
                              transcript (--hostdir sets hb0's folder first)

<work-dir> is made by tools/pascal100/scripts/sync_pristine.sh. Never run this
on a work/ that an MCP pascal100 server has loaded: both would write the same
disk images. work/.lock keeps two of these off one disk. Every session closes
as it must: a run with no input until the guest is idle (the BIOS flushes its
buffers), then UNMOUNT both drives; then check_dsk86.py checks the images.

Exit status: 0 ok, 1 a CP/M step failed, 2 couldn't run at all.
"""
import argparse
import fcntl
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS.parent.parent / "altairsim" / "scripts"))
from cpmsession import BuildError, Session, SetupError  # noqa: E402

DEFAULT_BINARY = Path.home() / "Projects" / "Open_Source" / "pascal100" / "build" / "pascal100"
MACHINE = "cadzilla86.toml"


def find_pascal100():
    """$PASCAL100, then PATH, then ~/Projects/Open_Source/pascal100/build/pascal100."""
    env = os.environ.get("PASCAL100")
    if env:
        if os.access(env, os.X_OK):
            return env
        raise SetupError(f"$PASCAL100 is {env}, which is not an executable")
    found = shutil.which("pascal100")
    if found:
        return found
    if os.access(DEFAULT_BINARY, os.X_OK):
        return str(DEFAULT_BINARY)
    raise SetupError(f"pascal100 not found: set $PASCAL100, put it on PATH, "
                     f"or build it at {DEFAULT_BINARY}")


class P100Session(Session):
    """One pascal100 --mcp child process on a cadzilla86 machine."""

    NAME = "pascal100"
    PROMPT = "A>"
    BOOT = 0xFFFF0
    DRIVES = ("fd0:drive0", "fd0:drive1")
    find_binary = staticmethod(find_pascal100)


class WorkSession:
    """Lock a work/ dir, boot its machine, guard against pristine; close on exit."""

    def __init__(self, work, log, verbose):
        self.work = Path(work).resolve()
        if not (self.work / MACHINE).is_file():
            raise SetupError(f"no {self.work / MACHINE} -- run "
                             "tools/pascal100/scripts/sync_pristine.sh on it first")
        if "pristine" in self.work.parts:
            raise SetupError("refusing to touch pristine/")
        self.log, self.verbose = log, verbose

    def __enter__(self):
        self.lock = open(self.work / ".lock", "w")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close()
            raise SetupError(f"{self.work} is in use by another p100session.py")
        self.session = None
        try:
            self.session = P100Session(self.work / MACHINE, self.log, self.verbose)
            self.session.boot()
            mounts = self.session.monitor("SHOW MOUNTS")
            if "pristine" in mounts or re.search(r"drive0 .*(write-protect|WP)", mounts):
                raise SetupError("drive 0 isn't this work/'s writable disk:\n" + mounts)
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self.session

    def __exit__(self, *exc):
        try:
            if self.session:
                self.session.close()
        finally:
            self.lock.close()
        r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk86.py"),
                            *map(str, sorted(self.work.glob("*.DSK")))],
                           capture_output=True, text=True)
        if r.returncode != 0 and exc[0] is None:
            raise BuildError("a work disk's directory is damaged:\n" + r.stdout + r.stderr)
        return False


def smoke(work, verbose):
    work = Path(work).resolve()
    log = work / "SMOKE.LOG"
    log.write_text(f"p100session.py smoke {work}\n")
    payload = os.urandom(2048)
    with tempfile.TemporaryDirectory(dir=work, prefix="smoke-") as tmp:
        tmp = Path(tmp)
        (tmp / "SMOKE.BIN").write_bytes(payload)
        with WorkSession(work, log, verbose) as s:
            s.cmd("DIR A:")
            out = s.cmd("DIR B:")
            s.hostdir(tmp)
            s.cmd("R SMOKE.BIN B:SMOKE.BIN")
            out = s.cmd("DIR B:")
            if "SMOKE" not in out:
                raise BuildError("R didn't put SMOKE.BIN on B:")
            s.cmd("W B:SMOKE.BIN BACK.BIN B")
            s.cmd("ERA B:SMOKE.BIN")
        back = tmp / "BACK.BIN"
        if not back.is_file():
            raise BuildError("W didn't write SMOKE.BIN back to the host")
        if back.read_bytes() != payload:
            raise BuildError(f"the R/W round trip changed the file "
                             f"({len(payload)} bytes in, {back.stat().st_size} back)")
    print(f"  smoke: {work} boots CP/M-86, both drives work, R/W round trip ok "
          f"(transcript {log.name})")


def exec_cmds(work, cmds, hostdir, verbose):
    work = Path(work).resolve()
    log = work / "EXEC.LOG"
    log.write_text(f"p100session.py exec {work}\n")
    with WorkSession(work, log, verbose) as s:
        if hostdir:
            s.hostdir(Path(hostdir).resolve())
        for c in cmds:
            out = s.cmd(c)
            if not verbose:
                print(f"===== {c}\n{out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sm = sub.add_parser("smoke", help="prove a work/ machine boots and its disks and R/W work")
    sm.add_argument("work")
    sm.add_argument("--verbose", action="store_true")
    ex = sub.add_parser("exec", help="boot a work/ machine and type CP/M-86 commands")
    ex.add_argument("work")
    ex.add_argument("commands", nargs="+")
    ex.add_argument("--hostdir", help="hb0's folder for R/W (default: the work dir)")
    ex.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    try:
        if args.cmd == "smoke":
            smoke(args.work, args.verbose)
        else:
            exec_cmds(args.work, args.commands, args.hostdir, args.verbose)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
