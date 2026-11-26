#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Run DOS command lines headlessly in DOSBox, in one host folder.

    dosrun.py [--timeout S] <dir> <command>...

<dir> becomes C: and the current drive; tools/dos86/bin (DRI's RASM86, LINKCMD,
LINKEXE, LIB86, XREF86, SID86, INDEXER) is D: and on the PATH. Each command's output
is redirected into <dir>/DOSRUN.OUT under a '===== <command>' header, and the whole
file is printed when DOSBox exits. There is no window and no sound: SDL's dummy video
and audio drivers, a generated dosbox.conf, `exit` at the end of [autoexec].

DOSBox gives no exit status from inside, so callers judge the run from DOSRUN.OUT
(tools/dos86/dosbuild.py does). The tools are 8.3 DOS programs: <dir>'s files must
have 8.3 names, and DOSBox creates new files on the host in UPPERCASE.

Uses `dosbox` from the PATH, or $DOSBOX. Tested with DOSBox 0.74-3.

As a module: run(dir, commands, timeout) -> the text of DOSRUN.OUT (LF line ends).
Exit status (CLI): 0 ran, 2 couldn't run (no DOSBox, a timeout).
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BIN = Path(__file__).resolve().parent / "bin"
OUT = "DOSRUN.OUT"


class DosRunError(Exception):
    pass


def find_dosbox():
    env = os.environ.get("DOSBOX")
    if env:
        if os.access(env, os.X_OK):
            return env
        raise DosRunError(f"$DOSBOX is {env}, which is not an executable")
    found = shutil.which("dosbox")
    if not found:
        raise DosRunError("dosbox not found: install it (apt install dosbox) or set $DOSBOX")
    return found


def run(folder, commands, timeout=120):
    folder = Path(folder).resolve()
    for c in commands:
        if any(ch in c for ch in "<>|\r\n"):
            raise DosRunError(f"a command may not redirect or pipe: {c!r}")
    out = folder / OUT
    if out.exists():
        out.unlink()
    lines = [
        f'mount c "{folder}"',
        f'mount d "{BIN}"',
        "PATH Z:\\;D:\\",
        "c:",
    ]
    for c in commands:
        # echo. first: some messages ("No file: X.A86") end without a line end.
        lines.append(f"echo.>>{OUT}")
        lines.append(f"echo ===== {c}>>{OUT}")
        lines.append(f"{c}>>{OUT}")
    lines.append("exit")
    conf = "\n".join([
        "[sdl]", "fullscreen=false", "output=surface",
        "[dosbox]", "machine=svga_s3", "memsize=16",
        "[cpu]", "core=auto", "cycles=max",
        "[mixer]", "nosound=true",
        "[speaker]", "pcspeaker=false", "tandy=off",
        "[midi]", "mpu401=none",
        "[autoexec]", *lines, "",
    ])
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    with tempfile.TemporaryDirectory(prefix="dosrun-") as tmp:
        cfile = Path(tmp) / "dosbox.conf"
        cfile.write_text(conf)
        try:
            subprocess.run([find_dosbox(), "-conf", str(cfile)], cwd=tmp, env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise DosRunError(f"DOSBox didn't finish in {timeout} s: a tool waiting for "
                              f"input? (output so far in {out})")
    if not out.exists():
        raise DosRunError(f"DOSBox ran but wrote no {out}")
    return out.read_bytes().decode("latin-1").replace("\r\n", "\n").replace("\x1a", "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("dir")
    ap.add_argument("commands", nargs="+")
    args = ap.parse_args()
    try:
        sys.stdout.write(run(args.dir, args.commands, args.timeout))
    except DosRunError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
