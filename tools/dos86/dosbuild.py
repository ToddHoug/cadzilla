#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Build a CADzilla x86 project on the host, with DRI's DOS-hosted x86 tools in DOSBox.

    dosbuild.py software/x86/<name>

The default build host of tools/build.sh (--host dos); --host cdos runs the same
script inside Concurrent DOS instead (p100session.py build), to the same .CMD.

The project:
  src/<NAME>.SUB   the build script, one tool per line, e.g.
                       RASM86 PRINT
                       RASM86 HELLO86
                       LINK86 HELLO86,PRINT
                   LINK86 runs as LINKCMD, its DOS twin with the same command
                   line, which writes a CP/M-86 .CMD (LINKEXE, a DOS .EXE, can't
                   run on the cadzilla86 machine). Its name is the program's.
  src/*.A86        the modules (8.3 names, UPPERCASE), and any INCLUDE files
  cz86gfx.version optional: pins the cz86gfx library (a release, or 'dev'); its
                   CZ86GFX.INC and CZ86GFX.L86 are put beside the sources
  cpmbuild.conf    optional, as for the CP/M toolchains: name, submit (another
                   .SUB), binary, text, put; and sys = A B, linked .CMDs that are
                   GSX-86 drivers: each A.CMD is also copied to A.SYS

All the lines run in one DOSBox session (tools/dos86/dosrun.py, headless) on a fresh
copy of src/, so nothing stale can be linked. Its output is scanned for the tools' error messages
(p100session.X86_ERRORS); LINKCMD writes a .CMD even with undefined symbols, so a
failed build keeps only the listings.

Writes into build/ (gitignored): <NAME>.CMD, any sys .SYS, the listings (*.LST,
*.SYM, *.MAP) and <NAME>.OUT, the DOSBox transcript. Prints '  build/<FILE> <n> bytes'
for each program last; then p100session.py build puts the .CMD (or the .SYSs) on the
cadzilla86 machine's A:.

Exit status: 0 built, 1 the build failed, 2 couldn't run.
"""
import fnmatch
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "pascal100" / "scripts"))
from dosrun import DosRunError, run  # noqa: E402
from p100session import (BuildError, SetupError, make_sys,  # noqa: E402
                         remove_stale, x86_errors, x86_pin, x86_project, x86_sys)


def transcript(text):
    """dosrun's output as (command, output) steps, split at its '===== ' headers."""
    steps = []
    for chunk in text.split("\n===== ")[1:]:
        cmd, _, body = chunk.partition("\n")
        steps.append((cmd.strip(), body))
    return steps


def build(proj):
    proj = Path(proj).resolve()
    tc, name, script, conf, lines, objs, binary, text = x86_project(proj)
    # LINK86 is CP/M-86's linker; LINKCMD is the same LINK86 2.02 for DOS.
    lines = [re.sub(r"(?i)^LINK86\b", "LINKCMD", ln) for ln in lines]
    src, out = proj / "src", proj / "build"
    out.mkdir(exist_ok=True)
    sys_files = x86_sys(conf)
    remove_stale(out, binary + sys_files + text + [f"{name}.OUT"])
    with tempfile.TemporaryDirectory(prefix="dosbuild-") as tmp:
        tmp = Path(tmp)
        for f in src.iterdir():
            if f.is_file():
                shutil.copy(f, tmp / f.name.upper())
        for f in x86_pin(proj):         # the pinned cz86gfx: CZ86GFX.INC, CZ86GFX.L86
            shutil.copyfile(f, tmp / f.name)    # (not copy: a release is read-only,
                                                # and the tools open files for writing)
        for d in conf.get("put", "").split():
            for f in (proj / d).iterdir():
                if f.is_file():
                    shutil.copy(f, tmp / f.name.upper())
        try:
            log = run(tmp, lines)
        except DosRunError as e:
            raise SetupError(str(e))
        (out / f"{name}.OUT").write_text(log)
        errors = x86_errors(transcript("\n" + log), ())
        made = [f for f in tmp.iterdir() if f.is_file()]
        for f in made:
            if any(fnmatch.fnmatch(f.name, p) for p in text):
                shutil.copy(f, out / f.name)
        if errors:
            raise BuildError("\n".join(errors))
        for p in binary:
            hits = [f for f in made if fnmatch.fnmatch(f.name, p)]
            if not hits:
                raise BuildError(f"  {script.name} made no {p}")
            for f in hits:
                shutil.copy(f, out / f.name)
    make_sys(out, sys_files)
    return name, binary + sys_files


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    proj = Path(sys.argv[1])
    try:
        name, binary = build(proj)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: the DOS build of {proj} failed:\n{e}\n"
              f"  transcript: {proj / 'build' / (x86_project(proj)[1] + '.OUT')}",
              file=sys.stderr)
        return 1
    out = proj.resolve() / "build"
    for p in binary:
        for f in sorted(out.iterdir()):
            if fnmatch.fnmatch(f.name, p):
                print(f"  build/{f.name} {f.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
