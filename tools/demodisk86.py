#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make the CADzilla x86 demo machines: the CP/M-86 programs, and GSX-86.

    tools/demodisk86.py [--build] [--only x86|gsx86] [--verbose]

The 16-bit twin of tools/demodisk.py. It writes two demo machines, directories
of the gitignored demodisk/ (made again from scratch every run), each with a
README.md, the machine files that boot its disks in pascal100, and the
session's log:

  demodisk/x86/      every CADzilla CP/M-86 program
    CZ86.DSK           pascal100's CP/M-86 1.1 system disk (tools/pascal100/
                       pristine/CPM86SYS.DSK: ASM86, GENCMD, DDT86, PIP, R/W ...)
                       plus every x86 program and a README.TXT listing them
    CZ86B.DSK          B: of the 8086 and 80286, an empty disk
    CPM816FD.DSK       the 8088's A:, the CP/M 8-16 system floppy, copied from
                       tools/pascal100/pristine/; CZ86.DSK is its B:
    cadzilla86.toml    CP/M-86 on the CPU 86/87 (8086), SW1-6 16-bit (word I/O)
    cadzilla286.toml   CP/M-86 on the CPU 286 (80286), SW1-6 16-bit (word I/O)
    cadzilla88.toml    CP/M 8-16 on the CPU 8085/88 (8088), SW1-6 8-bit (byte I/O)
  demodisk/gsx86/    GSX-86 with the ddcz86 drivers and the serial mouse
    CZGSX86A.DSK       A:, the CP/M-86 1.1 system disk with a README.TXT
    CZGSX86B.DSK       B:, a copy of tools/pascal100/pristine/GSX86.DSK
                       (GSX-86 1.3's GRAPHICS, GSXTEST, DR Graph, DR Draw) plus
                       the GSX-86 driver project's (software/x86/ddcz86) drivers
                       and ASSIGN.SYS. A: has no room for them.
    cadzilla86.toml, cadzilla286.toml   as in x86/
  Each machine also as <machine>-real.toml: the hardware's speed, drawing in
  real time.

    cd demodisk/x86 && pascal100 cadzilla86.toml

The machines are the pristine ones (tools/pascal100/pristine/) with these
disks mounted, so they carry the System Support 1's serial mouse. cz86gfx 1.8
and czdiag86 1.1 find the host bus themselves, so the same .CMDs run on all
three x86 machines.

What goes on the disks: build/*.CMD of every project under software/x86/ that
has a machine.toml, except the hello example (hello86), on CZ86.DSK. The
library (cz86gfx) has none, so its link check is left off. A GSX-86 driver
project (one with a gsx86-runtime file) gives its build/*.SYS and
src/ASSIGN.SYS, which go on CZGSX86B.DSK. With none, gsx86/ isn't made. A
project is first built with tools/build.sh if build/ has no program, or a file
in its src/ is newer than it; --build rebuilds every one.

Don't run this while a pascal100 has a demodisk/ disk loaded (an assistant's
MCP server, say): the new disk replaces the one it has mounted. It shares
demodisk.py's lock.

Exit status: 0 made, 1 a build or the CP/M session failed, 2 usage or setup.
"""
import argparse
import fcntl
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
P100 = REPO / "tools" / "pascal100"
PRISTINE = P100 / "pristine"
OUT = REPO / "demodisk"
MODE = "1024x768"

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(P100 / "scripts"))
sys.path.insert(0, str(REPO / "tools" / "altairsim" / "scripts"))
from cpmsession import BuildError, SetupError, scan          # noqa: E402
from p100session import P100Session                          # noqa: E402
sys.path.insert(0, str(REPO / "tools"))
import demodisk                                              # noqa: E402

# The machines: pristine file -> (what it is, cad0 host_bus, where the
# programs are)
MACHINES = {
    "cadzilla86": ("8086 (CompuPro CPU 86/87), CP/M-86 1.1, SW1-6 16-bit (word I/O)", "16", "A:"),
    "cadzilla286": ("80286 (CompuPro CPU 286), CP/M-86 1.1, SW1-6 16-bit (word I/O)", "16", "A:"),
    "cadzilla88": ("8088 (CompuPro CPU 8085/88), CP/M 8-16 1.1, SW1-6 8-bit (byte I/O)", "8", "B:"),
}


class Demo:
    """A demo machine: its directory, disks and machines."""
    def __init__(self, name, title, disk_a, disk_b, base_b, machines, log):
        self.name, self.title = name, title
        self.disk_a, self.disk_b, self.base_b = disk_a, disk_b, base_b
        self.machines = machines
        self.dir = OUT / name
        self.log = self.dir / log
        # each pristine machine's mounts, renamed to this machine's disks
        self.mounts = {'mount = "CPM86SYS.DSK"': f'mount = "{disk_a}"',
                       'mount = "SCRATCH.DSK"': f'mount = "{disk_b}"'}


X86 = Demo("x86", "x86", "CZ86.DSK", "CZ86B.DSK", "EMPTY.DSK",
           ["cadzilla86", "cadzilla286", "cadzilla88"], "CZ86.LOG")
GSX86 = Demo("gsx86", "GSX-86", "CZGSX86A.DSK", "CZGSX86B.DSK", "GSX86.DSK",
             ["cadzilla86", "cadzilla286"], "CZGSX86.LOG")
# What demodisk86.py wrote at the top of demodisk/ before the demo machines
LEGACY = ["CADZ86.DSK", "CADZ86B.DSK", "CADZ86.LOG", "CPM816FD.DSK", "CPM816HD.DSK",
          ".build86"] + [f"{m}{r}.toml" for m in MACHINES for r in ("", "-real")]

# README.TXT's line for each program; anything else is listed by name alone
DESCRIBE = {
    "DEMO86.CMD": "the cz86gfx library demo: shapes, text, overlay, a pixel read back",
    "AUTODM86.CMD": "free-running demo, seven screens (any key pauses): AUTODM86 [640|800|1024]",
    "CZPTST86.CMD": "cz86gfx PAINT-seed, ELPS-limit and AREA-stop check",
    "ROCKFL86.CMD": "space rock shooter: W thrust, A/D turn, space fire, Q",
    "CZDIAG86.CMD": "board diagnostics, PASS/FAIL, from a menu (A runs all; destructive)",
    "DDCZ1K.SYS": "GSX-86 driver, 1024x768 (workstation 01)",
    "DDCZ800.SYS": "GSX-86 driver, 800x600 (workstation 02; SET cad0 mode=800x600)",
    "DDCZ640.SYS": "GSX-86 driver, 640x480 (workstation 03; SET cad0 mode=640x480)",
    "ASSIGN.SYS": "GSX-86 workstation numbers to drivers",
}
# GSX86.DSK's own files, for GSX86 README.md (its README.TXT has the rest)
GSX86_DESCRIBE = {
    "GRAPHICS.CMD": "GSX-86 1.3's loader: run it at B: (it reads ASSIGN.SYS there)",
    "GSXTEST.CMD": "GSXTEST 2, a screen per GSX function (John Elliott)",
    "GRAPH.CMD": "DR Graph (DRI)",
    "DRAW.CMD": "DR Draw (DRI): run it from B:, its overlays are there",
}


def board(toml, id_):
    """The [[board]] table with this id in a machine.toml, or {}."""
    with open(toml, "rb") as f:
        boards = tomllib.load(f).get("board", [])
    return next((b for b in boards if b.get("id") == id_), {})


class Project:
    def __init__(self, path):
        self.path = path
        self.key = f"{path.parent.name}/{path.name}"
        self.mode = board(path / "machine.toml", "cad0").get("mode", MODE)
        self.gsx = (path / "gsx86-runtime").is_file()   # a GSX-86 driver: its .SYS files

    def programs(self):
        build = self.path / "build"
        if not build.is_dir():
            return []
        ext = ".SYS" if self.gsx else ".CMD"
        return sorted(f for f in build.iterdir() if f.is_file() and f.suffix == ext)

    def stale(self):
        progs = self.programs()
        if not progs:
            return True
        built = min(f.stat().st_mtime for f in progs)
        version = self.path / "cz86gfx.version"
        srcs = [f for f in (self.path / "src").rglob("*") if f.is_file()]
        if version.is_file():
            srcs.append(version)
        return any(f.stat().st_mtime > built for f in srcs)


def find_projects():
    return [Project(p) for p in sorted((REPO / "software" / "x86").iterdir())
            if (p / "machine.toml").is_file() and "hello" not in p.name]


def build_projects(projects, rebuild_all):
    for p in projects:
        if rebuild_all or p.stale():
            r = subprocess.run([str(REPO / "tools" / "build.sh"), str(p.path)])
            if r.returncode != 0:
                raise BuildError(f"tools/build.sh software/{p.key} failed")
            if not p.programs():
                raise BuildError(f"software/{p.key}: still no .CMD in build/")


def stage(projects, stagedir, stage_b):
    """Copy the programs into stagedir, and a GSX-86 driver project's files into
    stage_b; returns (sections, gsx sections, warnings)."""
    warnings, sections, gsx_sections, seen = [], [], [], {}
    for p in projects:
        if p.mode != MODE:
            warnings.append(f"software/{p.key} left off: it draws at {p.mode}, "
                            f"the machines are strapped {MODE}")
            continue
        names, files = [], p.programs()
        if p.gsx and (p.path / "src" / "ASSIGN.SYS").is_file():
            files.append(p.path / "src" / "ASSIGN.SYS")
        for f in files:
            if f.name in seen:
                raise SetupError(f"{f.name} comes from both {seen[f.name]} and {f}")
            seen[f.name] = f
            shutil.copyfile(f, (stage_b if p.gsx else stagedir) / f.name)
            names.append(f.name)
        (gsx_sections if p.gsx else sections).append((f"software/{p.key}", names))
    return sections, gsx_sections, warnings


def pad(lines):
    data = ("\r\n".join(lines) + "\r\n").encode("ascii")
    return data + b"\x1a" * (-len(data) % 128 or 128)


def readme(sections):
    """README.TXT of the x86 machine's CZ86.DSK."""
    lines = [
        "CADzilla x86 demo disk",
        "======================",
        "",
        f"Made {time.strftime('%Y-%m-%d')} by tools/demodisk86.py. Every CADzilla",
        "CP/M-86 program, on the CP/M-86 1.1 system disk (ASM86, GENCMD, DDT86,",
        "PIP, STAT and R/W are here too). It boots on pascal100, the board at",
        f"{MODE}:",
    ]
    for m in X86.machines:
        desc, _, drive = MACHINES[m]
        lines.append(f"    cd demodisk/x86 && pascal100 {m}.toml")
        lines.append(f"        {desc.split(', ', 1)[0]}; the programs are on {drive}")
    lines += [
        "    (each also as <machine>-real.toml: the hardware's speed)",
        "",
        "cz86gfx 1.8 and CZDIAG86 find the host bus (SW1-6) themselves: word I/O",
        "in 16-bit mode, bytes in 8-bit mode. An 8088 needs SW1-6 On (8-bit).",
        "GSX-86 is the gsx86 demo machine (demodisk/gsx86).",
    ]
    for title, names in sections:
        lines += ["", title]
        for n in names:
            lines.append(f"  {n:<14}{DESCRIBE.get(n, '')}".rstrip())
    return pad(lines)


def readme_gsx(gsx_sections):
    """README.TXT of the GSX-86 machine's A:."""
    lines = [
        "CADzilla GSX-86 demo disks",
        "==========================",
        "",
        f"Made {time.strftime('%Y-%m-%d')} by tools/demodisk86.py. A: is the CP/M-86",
        "1.1 system disk; B: is the GSX-86 disk (GSX-86 1.3's GRAPHICS, GSXTEST 2,",
        "DR Graph, DR Draw, and its own README.TXT) with the CADzilla drivers:",
        "",
        "    B:",
        "    GRAPHICS          loads GSX-86 and DDCZ1K, first in ASSIGN.SYS",
        "    GSXTEST           (or GRAPH, or DRAW)",
        "",
        "Run them at B:, as above: GRAPHICS reads ASSIGN.SYS, and DR Draw its",
        "overlays, from the current drive.",
        "",
        "The mouse: the System Support 1's serial port is a Microsoft serial",
        "mouse, which the drivers use for the locator and valuator. Once a GSX",
        "program runs, click in the cad0 window to grab the pointer (Ctrl+Alt",
        "lets go); left = PICK, right = DONE in DR Draw. The keys work too: the",
        "arrows move, space is PICK, ! is DONE, TAB/BS step DR Draw's menus.",
    ]
    for title, names in gsx_sections:
        lines += ["", title + ", on B:"]
        for n in names:
            lines.append(f"  {n:<14}{DESCRIBE.get(n, '')}".rstrip())
    return pad(lines)


HEADER = """\
# The CADzilla {title} demo machine's {name}, written by tools/demodisk86.py
# (edit that, not this): tools/pascal100/pristine/{name}.toml with this
# directory's disks mounted{host}. The disks are found beside this file, so
# the directory can be copied anywhere.
#
#     pascal100 {name}.toml

"""
REAL_HEADER = """\
# The CADzilla {title} demo machine's {name} at the hardware's speed, written
# by tools/demodisk86.py: tools/pascal100/pristine/{name}-real.toml, a delta on
# {name}.toml beside it. Its notes below are pristine's.
#
#     pascal100 {name}-real.toml

"""


def write_machines(demo, d, machines):
    """The demo's run machines (and their -real twins) into d."""
    for m in machines:
        _, host_bus, _ = MACHINES[m]
        text = (PRISTINE / f"{m}.toml").read_text()
        for old, new in demo.mounts.items():
            text = text.replace(old, new)
        if f'mount = "{demo.disk_a}"' not in text:
            raise SetupError(f"pristine/{m}.toml mounts no CPM86SYS.DSK")
        if host_bus != "16":
            if text.count('host_bus  = "16"') != 1:
                raise SetupError(f"pristine/{m}.toml: no single host_bus line to change")
            text = text.replace('host_bus  = "16"', f'host_bus  = "{host_bus}"')
        host = "" if host_bus == "16" else f", and cad0 host_bus = \"{host_bus}\""
        (d / f"{m}.toml").write_text(
            HEADER.format(title=demo.title, name=m, host=host) + text)
        real = PRISTINE / f"{m}-real.toml"
        if real.is_file():
            (d / real.name).write_text(REAL_HEADER.format(title=demo.title, name=m)
                                       + real.read_text())


def cpm816_disk(d):
    """cadzilla88's system floppy into d, from pristine, when missing or older."""
    s, t = PRISTINE / "CPM816FD.DSK", d / "CPM816FD.DSK"
    if not t.is_file() or t.stat().st_mtime < s.stat().st_mtime:
        shutil.copyfile(s, t)
        t.chmod(0o644)


def make_disk(demo, builddir, stagedir, stage_b, verbose):
    """The CP/M-86 session: R stagedir onto A:, a copy of the system disk, and
    stage_b (if given) onto B:, a copy of demo.base_b."""
    disks = ((PRISTINE / "CPM86SYS.DSK", demo.disk_a), (PRISTINE / demo.base_b, demo.disk_b))
    for src, name in disks:
        shutil.copyfile(src, builddir / name)
        (builddir / name).chmod(0o644)
    session = P100Session(builddir / "cadzilla86.toml", demo.log, verbose)
    try:
        session.boot()
        mounts = session.monitor("SHOW MOUNTS")
        if "pristine" in mounts or "write-protect" in mounts:
            raise SetupError("drive 0 isn't the new writable demo disk:\n" + mounts)
        session.hostdir(stagedir)
        session.cmd("R *.*", 600)
        session.cmd("DIR")
        session.cmd("STAT A:")
        if stage_b:
            session.hostdir(stage_b)
            session.PROMPT = "B>"
            session.cmd("B:")
            session.cmd("A:R *.*", 600)         # R and STAT are on A:
            listing = session.cmd("DIR")
            session.cmd("A:STAT B:")
            session.PROMPT = "A>"
            session.cmd("A:")
            for f in stage_b.iterdir():
                base, ext = f.name.split(".")
                if not re.search(rf"\b{base}\s+{ext}\b", listing):
                    raise BuildError(f"{f.name} didn't arrive on B:")
        session.close()
    finally:
        if session.proc.poll() is None:
            session.proc.stdin.close()
            try:
                session.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                session.proc.kill()
    errors = scan(session.transcript, prompts=(P100Session.PROMPT, "B>"))
    errors += [f"R: {step}: the disk is full" for step, out in session.transcript
               if "disk is full" in out]
    if errors:
        raise BuildError("\n".join(errors))
    r = subprocess.run([sys.executable, str(P100 / "scripts" / "check_dsk86.py"),
                        str(builddir / demo.disk_a), str(builddir / demo.disk_b)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise BuildError("the new disk's directory is damaged:\n" + r.stdout + r.stderr)


def make_demo(demo, files_a, files_b, verbose):
    """One demo machine into demo.dir: stage, the session, then move into place."""
    builddir = OUT / f".build-{demo.name}"
    shutil.rmtree(builddir, ignore_errors=True)
    stagedir, stage_b = builddir / "stage", builddir / "stageb"
    stagedir.mkdir(parents=True)
    demo.dir.mkdir(exist_ok=True)
    for name, data in files_a.items():
        (stagedir / name).write_bytes(data)
    if files_b is not None:
        stage_b.mkdir()
        for f in files_b:
            shutil.copyfile(f, stage_b / f.name)
    write_machines(demo, builddir, ["cadzilla86"])
    demo.log.write_text(f"tools/demodisk86.py  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")
    print(f"== demodisk/{demo.name}/: {demo.disk_a} + {demo.disk_b}")
    make_disk(demo, builddir, stagedir, stage_b if files_b is not None else None, verbose)
    for name in (demo.disk_a, demo.disk_b):
        (builddir / name).replace(demo.dir / name)
    write_machines(demo, demo.dir, demo.machines)
    if "cadzilla88" in demo.machines:
        cpm816_disk(demo.dir)
    shutil.rmtree(builddir)


# ---- README.md

def md_machines(demo):
    lines = ["| Machine file | CPU and system | A: | B: |", "|---|---|---|---|"]
    for m in demo.machines:
        desc, _, _ = MACHINES[m]
        a, b = ((f"`CPM816FD.DSK`", f"`{demo.disk_a}`") if m == "cadzilla88"
                else (f"`{demo.disk_a}`", f"`{demo.disk_b}`"))
        lines.append(f"| `{m}.toml` | {desc} | {a} | {b} |")
    return lines


def write_readme(demo, intro, run_notes, sections, describe, files):
    first = demo.machines[0]
    lines = [
        f"# CADzilla {demo.title} demo machine",
        "",
        *intro,
        "",
        f"Made {time.strftime('%Y-%m-%d')} by `tools/demodisk86.py` in the CADzilla repo.",
        "Everything in this directory is generated, and made again from scratch",
        f"by `tools/demodisk86.py --only {demo.name}`.",
        "",
        "## Run it",
        "",
        "```",
    ]
    for m in demo.machines:
        lines.append(f"pascal100 {m}.toml")
    lines += [
        f"pascal100 {first}-real.toml     # (each) at the hardware's speed, drawing in real time",
        "```",
        "",
        "A machine boots by itself to CP/M's `A>` prompt. `^E` returns to pascal100's",
        "monitor, and `QUIT` there ends it; type at the CP/M prompt, not at",
        "`pascal100>`. The machine files find their disks beside them, so run",
        "pascal100 here or give the path.",
        "",
        *run_notes,
        "",
        "They need a pascal100 with the CADzilla board and the serial mouse with",
        "pointer capture (pascal100 52092de, 2026-12-16, or later): an older one",
        "refuses the machine files (`unknown option 'capture'`).",
        "",
        "## The machines",
        "",
        "Each is a CompuPro system with a Disk 1 floppy controller, a System Support 1",
        f"and the CADzilla board at {MODE}, flat out:",
        "",
        *md_machines(demo),
        "",
        "The System Support 1's serial port (5C-5F, a 2651) is a Microsoft serial mouse,",
        "moved by the cad0 window: once a GSX program has turned it on, a click there",
        "grabs the pointer, and Ctrl+Alt lets go.",
        "",
        "## Files",
        "",
        "| File | What |",
        "|---|---|",
        *[f"| `{n}` | {w} |" for n, w in files],
        "| `<machine>.toml`, `<machine>-real.toml` | the machines above, flat out and at the hardware's speed |",
        f"| `{demo.log.name}` | the CP/M-86 session that made the disks |",
        "| `README.md` | this file |",
        "",
        "## What's on the disks",
        *demodisk.md_files(sections, describe),
        "",
        "## Real hardware",
        "",
        "The disks are CompuPro Disk 1 8-inch floppy images, for pascal100. An FDC+",
        "serial disk server serves only Altair-format disks, so it can't serve these;",
        "a real CompuPro system needs them written to 8-inch floppies.",
        "",
        "## Copying it",
        "",
        "The directory is self-contained: copy it anywhere and run pascal100 in it.",
        "Running programs writes to the images, as on any CP/M disk; to start clean,",
        "copy it again or remake it.",
    ]
    (demo.dir / "README.md").write_text("\n".join(lines) + "\n")


def readme_x86(sections):
    intro = [
        "An 8086, an 80286 or an 8088 with the CADzilla board in 16-bit or 8-bit host",
        "mode, booting CP/M-86 (CP/M 8-16 on the 8088) from 8-inch floppies that hold",
        "every CADzilla CP/M-86 program: the cz86gfx demo, the free-running demo, the",
        "PAINT/ELPS check, the space rock shooter and the board diagnostics.",
    ]
    notes = [
        "On `cadzilla86` and `cadzilla286` the programs are on A:; on `cadzilla88` they",
        "are on B: (`B:DEMO86`). `TYPE README.TXT` lists them. cz86gfx 1.8 and CZDIAG86",
        "find the host bus (SW1-6) themselves, so the same `.CMD`s run on all three.",
        "The GSX-86 drivers are the `gsx86` demo machine.",
    ]
    files = [
        (X86.disk_a, "A: of the 8086 and 80286 (B: of the 8088): CP/M-86 1.1 with ASM86, GENCMD, DDT86, PIP, STAT and R/W, plus the programs below and a `README.TXT`"),
        (X86.disk_b, "B: of the 8086 and 80286, an empty disk"),
        ("CPM816FD.DSK", "A: of the 8088, the CP/M 8-16 1.1 system floppy"),
    ]
    write_readme(X86, intro, notes, sections, DESCRIBE, files)


def readme_gsx86(gsx_sections):
    intro = [
        "An 8086 or an 80286 with the CADzilla board, booting CP/M-86 with Digital",
        "Research's GSX-86 1.3 and the CADzilla GSX-86 driver: GSXTEST, DR Graph and",
        "DR Draw draw on the board through `DDCZ1K`, and a serial mouse drives the",
        "locator and valuator. A: is the system disk; B: holds GSX-86.",
    ]
    notes = [
        "At `A>`:",
        "",
        "```",
        "B:",
        "GRAPHICS        loads GSX-86 and DDCZ1K, first in ASSIGN.SYS",
        "GSXTEST         or GRAPH (DR Graph), or DRAW (DR Draw)",
        "```",
        "",
        "Run them from B:. `GRAPHICS` reads `ASSIGN.SYS`, and DR Draw its overlays",
        "(`DRAW.001`...), from the current drive, so `B:DRAW` from A: fails.",
        "",
        "The mouse: once a GSX program runs, click in the cad0 window to grab the",
        "pointer (a banner and the window title say so); Ctrl+Alt lets go, and it",
        "lets go by itself when the program ends. Left is PICK, right is DONE. The",
        "keys work too: the arrows move, space is PICK, `!` is DONE. DR Draw's menus",
        "follow their highlight, not the pointer: TAB and BS move it, PICK runs it.",
        "`DDCZ800` and `DDCZ640` need the board strapped to their mode",
        "(`SET cad0 mode=800x600` at the monitor).",
    ]
    files = [
        (GSX86.disk_a, "A:, CP/M-86 1.1 with ASM86, GENCMD, DDT86, PIP, STAT and R/W, and a `README.TXT`"),
        (GSX86.disk_b, "B:, the GSX-86 disk: GSX-86 1.3's `GRAPHICS`, GSXTEST 2, DR Graph, DR Draw and its `README.TXT`, plus the CADzilla drivers below"),
    ]
    sections = [(t + ", on B:", n) for t, n in gsx_sections]
    sections.append(("The GSX-86 disk (tools/pascal100/pristine/GSX86.DSK), on B:",
                     list(GSX86_DESCRIBE)))
    describe = dict(DESCRIBE, **GSX86_DESCRIBE)
    write_readme(GSX86, intro, notes, sections, describe, files)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true", help="rebuild every project first")
    ap.add_argument("--only", choices=["x86", "gsx86"], help="make one demo machine")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M-86 transcript")
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    lock = open(OUT / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("error: another demo disk script is running", file=sys.stderr)
        return 2
    made, demo = [], None
    try:
        projects = find_projects()
        build_projects(projects, args.build)
        demodisk.remove_legacy(LEGACY)
        staged = OUT / ".build86-stage"
        shutil.rmtree(staged, ignore_errors=True)
        (staged / "b").mkdir(parents=True)
        sections, gsx_sections, warnings = stage(projects, staged, staged / "b")
        drivers = sorted((staged / "b").iterdir())
        if args.only != "gsx86":
            demo = X86
            progs = {f.name: f.read_bytes() for f in staged.iterdir() if f.is_file()}
            progs["README.TXT"] = readme(sections)
            make_demo(X86, progs, None, args.verbose)
            readme_x86(sections)
            made.append(X86)
        if args.only != "x86":
            if not drivers:
                warnings.append("no GSX-86 driver project: demodisk/gsx86/ not made")
            else:
                demo = GSX86
                make_demo(GSX86, {"README.TXT": readme_gsx(gsx_sections)}, drivers,
                          args.verbose)
                readme_gsx86(gsx_sections)
                made.append(GSX86)
        shutil.rmtree(staged)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        if demo and demo.log.exists():
            print(f"  transcript: {demo.log.relative_to(REPO)}", file=sys.stderr)
        return 1
    finally:
        demodisk.write_index()
        lock.close()
    for title, names in sections + gsx_sections:
        print(f"  {title}: {' '.join(names)}")
    for w in warnings:
        print(f"  warning: {w}")
    for d in made:
        print(f"  boot it: cd demodisk/{d.name} && pascal100 cadzilla86.toml"
              f"   ({', '.join(m + '.toml' for m in d.machines)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
