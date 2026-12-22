#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make the 8-bit CADzilla demo machines: every CP/M 2.2 program on one 8MB disk.

    tools/demodisk.py [--build] [--cpu 8080|z80|8085 ...] [--verbose]

Each --cpu (default: both 8080 and z80) is one demo machine, a directory of
the gitignored demodisk/ at the top of the repo, made again from scratch on
every run:
  demodisk/8080/  (z80/, 8085/)
    CZ8080.DSK          pristine's CP/M 2.2 (62K) system disk (CP/M, DDT, PIP,
                        STAT, the dev tools, R/W) plus every program the CPU
                        runs and a README.TXT listing them
    cadzilla.toml       the machine that boots it: 1024x768, that CPU
    cadzilla-real.toml  the same at the hardware's speed, drawing in real time
    README.md           what the machine is, what's on the disk, how to run it
                        in altairsim or serve a copy to the real Altair (FDC+)
    CZ8080.LOG          the CP/M session that made the disk
  demodisk/README.md    the index of every demo machine (also written by
                        tools/gsxdemodisk.py and tools/demodisk86.py)

A directory is self-contained: copy it anywhere and run altairsim in it.

    cd demodisk/8080 && altairsim cadzilla.toml

What goes on the disk:
  - From every project under software/<toolchain>/ that runs on a machine
    (one with a machine.toml), except the hello examples (*hello) and the
    x86 toolchain (software/x86/: CP/M-86 programs, for pascal100;
    tools/demodisk86.py makes their machines, demodisk/x86/ and gsx86/):
    - its build/*.COM and *.PRL;
    - the directories its cpmbuild.conf `put`s (dxfview's drawings);
    - its EXTRAS below.
    The libraries (czgfx, cz88gfx) have no machine.toml, so their
    link-check programs are left off.
  - A project is left off when the machine can't run it: its CPU (a Z80 or
    an 8085 also runs 8080 code) or its cad0 mode (the machine is strapped
    1024x768). The 8080 disk leaves off the Z80 programs, as it should; a
    mode mismatch is a warning.
  - With the GSX driver (software/rmac/ddcz) come GSX-80 and its test
    programs, PIP'd from the tracked GSX disk,
    tools/altairsim/pristine/GSX80.DSK (install_gsx.py). The GSX clients
    (GSX_CLIENTS) are GENGRAF'd on the disk. tools/gsxdemodisk.py makes the
    GSX-80 demo machine, demodisk/gsx80/, with all of the GSX disk.

A project is first built with tools/build.sh if build/ has no program, or a
file in its src/ or include/ is newer than that program. --build rebuilds
every one.

Don't run this while an altairsim has a demodisk/ disk loaded (an
assistant's MCP server, say): the new disk replaces the one it has mounted.

Exit status: 0 made, 1 a build or the CP/M session failed, 2 usage or setup.
"""
import argparse
import fcntl
import fnmatch
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "tools" / "altairsim" / "scripts"
PRISTINE = REPO / "tools" / "altairsim" / "pristine"
OUT = REPO / "demodisk"
MODE = "1024x768"
# The hardware's speed, for each machine's -real.toml
REAL_HZ = {"8080": 2000000, "8085": 3000000, "z80": 4000000}

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(SCRIPTS))
import cpmsession                                   # noqa: E402
from cpmsession import BuildError, Session, SetupError   # noqa: E402
import install_gsx                                  # noqa: E402

# Which CPUs' code each machine CPU runs
RUNS = {"z80": {"z80", "8080"}, "8085": {"8085", "8080"}, "8080": {"8080"}}

# Files a project's program needs beside it, relative to the project
EXTRAS = {
    "m80/czbasic": ["src/CZDEMO.BAS", "demos/*.BAS"],
    "rmac/ddcz": ["src/ASSIGN.SYS"],
}
# Projects whose program is a GSX client, to GENGRAF on the disk. The GSX
# demo disk (tools/gsxdemodisk.py) takes its clients from here too.
GSX_CLIENTS = {"zcc/cgsxdemo"}
# What the GSX driver brings from the GSX disk (install_gsx.GSXDISK)
GSX_RUNTIME = ["GSX.SYS", "GENGRAF.COM", "GSXTEST.COM", "DEMOGRAF.COM"]

# README.TXT's line for each file; anything else is listed by name alone
DESCRIBE = {
    "FIRSTDRW.COM": "first light: palette, border and a test pattern",
    "DRAWDEMO.COM": "every ACRTC drawing command, a screen each",
    "GFXDEMO.COM": "the czgfx library demo, ten screens",
    "TESTPAT.COM": "board bring-up test patterns, from a menu",
    "CZDIAG.COM": "board diagnostics, PASS/FAIL: CZDIAG ALL (destructive)",
    "CZPTEST.COM": "cz88gfx 1.3 PAINT-seed and ELPS-limit check",
    "CZFLICK.COM": "display-flicker test matrix: drawing x host bus activity",
    "ARCTEST.COM": "the real-board AARC hang test: which arcs never end",
    "CZBASIC.COM": "MBASIC 5.21 compatible BASIC with CZ graphics",
    "CZDEMO.BAS": "CZBASIC CZDEMO: a tour of the CZ statements",
    "STARBRST.BAS": "CZBASIC STARBRST: lines from the centre",
    "XORBAND.BAS": "CZBASIC XORBAND: XOR drawing",
    "SHAPES.BAS": "CZBASIC SHAPES: polygon, PAINT, FLOOD, CZPOINT",
    "PALANIM.BAS": "CZBASIC PALANIM: palette animation",
    "DDCZ1K.PRL": "GSX driver, 1024x768 (ASSIGN.SYS workstation 01)",
    "DDCZ800.PRL": "GSX driver, 800x600 (workstation 02)",
    "DDCZ640.PRL": "GSX driver, 640x480 (workstation 03)",
    "ASSIGN.SYS": "GSX workstation numbers to drivers",
    "Z88DEMO.COM": "cz88gfx demo, a menu: ten screens, CADzilla attacks, windows",
    "AUTODEMO.COM": "free-running demo, seven screens (any key pauses): AUTODEMO [640|800|1024]",
    "ROCKFALL.COM": "space rock shooter: W thrust, A/D turn, space fire, Q",
    "CGFXDEMO.COM": "GFXDEMO in C, pixel-identical",
    "CGSXDEMO.COM": "a GSX-80 client in C, through DDCZ1K",
    "DXFVIEW.COM": "DXF viewer: DXFVIEW SHUTTLE; +- zoom, WASD pan, Q",
    "SHUTTLE.DXF": "the Shuttle stack on the pad, 3D",
    "COLUMBIA.DXF": "the orbiter Columbia, 2D",
    "TEST.DXF": "every entity DXFVIEW handles",
    "GSX.SYS": "GSX-80 1.0 GDOS (DRI)",
    "GENGRAF.COM": "attaches the GSX loader: GENGRAF NAME (DRI)",
    "GSXTEST.COM": "GSX test, a screen per function (John Elliott)",
    "DEMOGRAF.COM": "GSX business-graphics demo (DRI)",
}


# The 16-bit toolchain: its .CMDs run on pascal100's CP/M-86, not here.
X86_TOOLCHAINS = ("x86",)


def board(toml, id_):
    """The [[board]] table with this id in a machine.toml, or {}."""
    with open(toml, "rb") as f:
        boards = tomllib.load(f).get("board", [])
    return next((b for b in boards if b.get("id") == id_), {})


class Project:
    def __init__(self, path):
        self.path = path
        self.key = f"{path.parent.name}/{path.name}"
        machine = path / "machine.toml"
        self.cpu = board(machine, "cpu0").get("type", "8080").lower()
        self.mode = board(machine, "cad0").get("mode", MODE)
        conf = cpmsession.read_conf(path / "cpmbuild.conf")
        self.puts = conf.get("put", "").split()

    def programs(self):
        build = self.path / "build"
        if not build.is_dir():
            return []
        return sorted(f for f in build.iterdir()
                      if f.is_file() and f.suffix in (".COM", ".PRL"))

    def stale(self):
        progs = self.programs()
        if not progs:
            return True
        built = min(f.stat().st_mtime for f in progs)
        for d in ("src", "include"):
            for f in (self.path / d).rglob("*"):
                if f.is_file() and f.stat().st_mtime > built:
                    return True
        return False

    def files(self):
        """Everything of this project's that goes on the disk."""
        out = self.programs()
        for d in self.puts:
            out += sorted(f for f in (self.path / d).iterdir() if f.is_file())
        for pat in EXTRAS.get(self.key, []):
            out += sorted(self.path.glob(pat))
        return out


def find_projects():
    found = []
    for p in sorted((REPO / "software").glob("*/*")):
        if p.parent.name in X86_TOOLCHAINS:
            continue                      # CP/M-86 programs: not for this 8-bit disk
        if (p / "machine.toml").is_file() and not p.name.endswith("hello"):
            found.append(Project(p))
    return found


def build_projects(projects, rebuild_all):
    for p in projects:
        if rebuild_all or p.stale():
            r = subprocess.run([str(REPO / "tools" / "build.sh"), str(p.path)])
            if r.returncode != 0:
                raise BuildError(f"tools/build.sh software/{p.key} failed")
            if not p.programs():
                raise BuildError(f"software/{p.key}: still no .COM or .PRL in build/")


def stage(projects, cpu, stagedir):
    """Copy the disk's files into stagedir; returns (sections, gengraf,
    warnings, leftoff): leftoff is the projects the CPU can't run."""
    warnings, sections, gengraf, seen, leftoff = [], [], [], {}, []
    has_driver = any(p.key == "rmac/ddcz" for p in projects)
    gsx = has_driver and install_gsx.GSXDISK.is_file()
    if has_driver and not gsx:
        warnings.append(f"no {install_gsx.GSXDISK.relative_to(REPO)}: "
                        "GSX clients left off")

    def add(section, f):
        name = f.name.upper()
        if name in seen:
            raise SetupError(f"{name} comes from both {seen[name]} and {f}")
        seen[name] = f
        shutil.copyfile(f, stagedir / name)
        section[1].append(name)

    for p in projects:
        if p.cpu not in RUNS[cpu]:
            leftoff.append(f"software/{p.key} ({p.cpu.upper()})")
            continue
        if p.mode != MODE:
            warnings.append(f"software/{p.key} left off: it draws at {p.mode}, "
                            f"the machine is strapped {MODE}")
            continue
        if p.key in GSX_CLIENTS:
            if not gsx:
                continue
            gengraf += [f.stem for f in p.programs()]
        section = (f"software/{p.key}" + ("" if p.cpu == "8080" else f" ({p.cpu.upper()})"), [])
        for f in p.files():
            add(section, f)
        sections.append(section)
    if gsx:
        # PIP'd from the GSX disk in make_disk, not staged
        for name in GSX_RUNTIME:
            if name in seen:
                raise SetupError(f"{name} comes from both {seen[name]} and the GSX disk")
        sections.append(("GSX-80 runtime (tools/altairsim/pristine/GSX80.DSK)",
                         list(GSX_RUNTIME)))
    return sections, gengraf, warnings, leftoff


def readme(sections, cpu, gengraf):
    title = f"CADzilla {cpu.upper()} demo disk"
    lines = [
        title,
        "=" * len(title),
        "",
        f"Made {time.strftime('%Y-%m-%d')} by tools/demodisk.py. Every CADzilla",
        f"program an {cpu.upper()} runs, on the CP/M 2.2 system disk (DDT, PIP, STAT,",
        "the assemblers and R/W are here too). Its machine is "
        + ("an " if cpu.startswith("8") else "a ") + f"{cpu.upper()} at {MODE}:",
        f"    cd demodisk/{cpu} && altairsim cadzilla.toml",
        f"    cd demodisk/{cpu} && altairsim cadzilla-real.toml   "
        f"({mhz(cpu)} MHz, real speed)",
        "",
        "The demos step through screens: a key for the next, ESC or ^C quits.",
    ]
    if gengraf:
        lines.append("GENGRAF has been run on " + ", ".join(gengraf) + ".")
    for title, names in sections:
        lines += ["", title]
        for n in names:
            lines.append(f"  {n:<14}{DESCRIBE.get(n, '')}".rstrip())
    text = "\r\n".join(lines) + "\r\n"
    data = text.encode("ascii")
    return data + b"\x1a" * (-len(data) % 128 or 128)


MACHINE = """\
# The CADzilla {title} demo machine, written by tools/{script} (edit that,
# not this). It boots CP/M 2.2 (62K) from {disk} on the CADzilla board at
# {mode}, on {an} {cpu_name}, flat out. It is altairsim's built-in cadzilla
# machine with this disk alone in drive 0, the CPU replaced:
#
#     altairsim cadzilla.toml         (flat out)
#     altairsim cadzilla-real.toml    ({mhz} MHz, real drawing speed)
#
# The disk is found beside this file, so the directory can be copied anywhere.

[machine]
name = "{name}"
base = "cadzilla"
startup = ["RUN FF00"]

[console]
bsdel = "bs"

[[board]]
id   = "cad0"
mode = "{mode}"

[[board]]
type     = "{cpu}"
id       = "cpu0"
clock_hz = 0

[[board]]
id = "dsk0"

  [[board.drive]]
  unit  = 0
  mount = "{disk}"

[[board]]
type = "memory"
id   = "mem0"
fill = "random"

  [[board.region]]
  type = "ram"
  at   = 0000
  size = "62K"

  [[board.region]]
  type  = "rom"
  at    = FF00
  mount = "builtin:dbl"
"""

REAL = """\
# The CADzilla {title} demo machine at the hardware's speed, written by
# tools/{script} (edit that, not this). It is cadzilla.toml, beside it, with
# two straps changed:
#   - cpu0 clock_hz = {hz}: {an} {cpu_name} at {mhz} MHz, held to wall-clock time;
#   - cad0 draw_rate = "real": each ACRTC command takes its HD63484 data-sheet
#     time, as on the board.
#
#     altairsim cadzilla-real.toml
#
# It needs an altairsim with cad0's draw_rate strap.

[machine]
name = "{name}-real"
base = "cadzilla.toml"

[[board]]
id       = "cpu0"
clock_hz = {hz}

[[board]]
id        = "cad0"
draw_rate = "real"
"""


def mhz(cpu):
    return f"{REAL_HZ[cpu] / 1e6:g}"


def write_machine(d, cpu, disk, title, script, name):
    """cadzilla.toml and cadzilla-real.toml into d."""
    fields = dict(title=title, script=script, disk=disk, mode=MODE, cpu=cpu,
                  cpu_name=cpu.upper(), an="an" if cpu.startswith("8") else "a",
                  mhz=mhz(cpu), hz=REAL_HZ[cpu], name=name)
    (d / "cadzilla.toml").write_text(MACHINE.format(**fields))
    (d / "cadzilla-real.toml").write_text(REAL.format(**fields))


# ---- the host-side README.md of a demo machine, and demodisk/README.md

def md_files(sections, describe, quiet=()):
    """The disk's contents as Markdown, a table per section."""
    out = []
    for title, names in sections:
        out += ["", f"### {title}", "", "| File | What |", "|---|---|"]
        for n in names:
            if n not in quiet:
                out.append(f"| `{n}` | {describe.get(n, '')} |")
    return out


def readme_8bit(d, *, title, script, remake, disk, cpu, intro, sections, describe,
                quiet=(), notes=(), leftoff=()):
    """README.md for an altairsim demo machine (8-bit CP/M 2.2)."""
    an = "an" if cpu.startswith("8") else "a"
    lines = [
        f"# CADzilla {title} demo machine",
        "",
        *intro,
        "",
        f"Made {time.strftime('%Y-%m-%d')} by `tools/{script}` in the CADzilla repo.",
        "Everything in this directory is generated, and made again from scratch",
        f"by `{remake}`.",
        "",
        "## Run it",
        "",
        "```",
        "altairsim cadzilla.toml         # flat out",
        f"altairsim cadzilla-real.toml    # {mhz(cpu)} MHz, drawing at the board's real speed",
        "```",
        "",
        "It boots by itself to CP/M's `A0>` prompt. `TYPE README.TXT` lists what is on",
        "the disk; the demos step through screens, a key for the next, ESC or ^C",
        "quits. `^E` returns to altairsim's monitor, and `QUIT` there ends it.",
        "",
        "The machine files find the disk beside them, so run altairsim here or give",
        "the path. They need an altairsim with the CADzilla board (its built-in",
        "`cadzilla` machine); `cadzilla-real.toml` also needs cad0's `draw_rate` strap.",
        "",
        "## The machine",
        "",
        "| Part | What |",
        "|---|---|",
        f"| CPU | {an} {cpu.upper()} (`cpu0`), flat out; {mhz(cpu)} MHz in `cadzilla-real.toml` |",
        "| Memory | 62K RAM, the DBL boot ROM at FF00 |",
        "| System | CP/M 2.2 (62K), from drive 0 |",
        f"| Graphics | the CADzilla board (`cad0`) at {MODE} |",
        f"| Drive 0 (A:) | `{disk}`, an 8MB Altair hard-disk image |",
        "",
        "## Files",
        "",
        "| File | What |",
        "|---|---|",
        f"| `{disk}` | the bootable disk: CP/M 2.2 with DDT, PIP, STAT, the assemblers and R/W, plus the programs below and a `README.TXT` |",
        "| `cadzilla.toml` | the machine that boots it, flat out |",
        f"| `cadzilla-real.toml` | the same at {mhz(cpu)} MHz, drawing in real time |",
        f"| `{Path(disk).stem}.LOG` | the CP/M session that made the disk |",
        "| `README.md` | this file |",
        "",
        "## What's on the disk",
        *md_files(sections, describe, quiet),
    ]
    if leftoff:
        lines += ["", f"Left off, because {an} {cpu.upper()} can't run them: "
                  + ", ".join(leftoff) + "."]
    lines += [""] + list(notes) + [
        "## On a real Altair (FDC+ serial disk server)",
        "",
        f"`{disk}` is an 8MB Altair hard-disk image, so an FDC+ can boot it through",
        "its serial disk server, `fdcsds`. Serve a copy, never the image itself: the",
        "server writes to the image whenever CP/M writes.",
        "",
        "```",
        f"cp {disk} ALTAIR.DSK",
        "fdcsds -v -b 460800 -p /dev/ttyUSB1 -0 ALTAIR.DSK",
        "```",
        "",
        "`-p` is the host's serial port wired to the FDC+'s serial data line. Then boot",
        "the Altair. With an 8MB A:, B: (`-1`) may only be 8MB too.",
        "`ALTAIR.DSK` is temporary: delete it when the server is stopped, after saving",
        "anything wanted that was written on the Altair.",
    ]
    if cpu != "8080":
        lines += ["", f"The {cpu.upper()} builds on it need {an} {cpu.upper()} CPU card; on an 8080 Altair",
                  "serve the 8080 demo machine's disk instead."]
    lines += [
        "",
        "## Copying it",
        "",
        "The directory is self-contained: copy it anywhere and run altairsim in it,",
        "or serve its disk. Running programs writes to the image, as on any CP/M",
        "disk; to start clean, copy it again or remake it.",
    ]
    (d / "README.md").write_text("\n".join(lines) + "\n")


# Every demo machine: directory -> (what it is, its disks, how to run it, the script)
DEMOS = {
    "8080": ("an 8080 under CP/M 2.2: every 8080 program", "`CZ8080.DSK`",
             "`altairsim cadzilla.toml`", "tools/demodisk.py"),
    "z80": ("a Z80 under CP/M 2.2: every program, the Z80 builds too", "`CZZ80.DSK`",
            "`altairsim cadzilla.toml`", "tools/demodisk.py"),
    "gsx80": ("an 8080 under CP/M 2.2 with GSX-80: GSXTEST, DEMOGRAF, DR Graph, the ddcz drivers",
              "`CZGSX80.DSK`", "`altairsim cadzilla.toml`", "tools/gsxdemodisk.py"),
    "x86": ("an 8086, 80286 or 8088 under CP/M-86 (CP/M 8-16): every x86 program",
            "`CZ86.DSK` (A:, the 8088's B:), `CZ86B.DSK`, `CPM816FD.DSK`",
            "`pascal100 cadzilla86.toml`", "tools/demodisk86.py"),
    "gsx86": ("an 8086 or 80286 under CP/M-86 with GSX-86: GSXTEST, DR Graph, DR Draw, "
              "the ddcz86 drivers and the serial mouse",
              "`CZGSX86A.DSK` (A:), `CZGSX86B.DSK` (B:)", "`pascal100 cadzilla86.toml`",
              "tools/demodisk86.py"),
}


def write_index():
    """demodisk/README.md: every demo machine, made or not, and anything else here."""
    lines = [
        "# CADzilla demo machines",
        "",
        "Each directory is one demo machine: its disk images, the machine files that",
        "boot them, and a `README.md` saying what is on them and how to run them.",
        "Copy a directory anywhere and run it there. This directory is gitignored and",
        "made by the scripts below; `tools/demodisks.sh` makes every machine.",
        "No disk image belongs at this level, only in a machine's directory.",
        "",
        "| Directory | Machine | Disks | Run it | Made |",
        "|---|---|---|---|---|",
    ]
    for name, (what, disks, run, script) in DEMOS.items():
        readme = OUT / name / "README.md"
        made = (time.strftime("%Y-%m-%d", time.localtime(readme.stat().st_mtime))
                + f" by `{script}`") if readme.is_file() else f"not yet: `{script}`"
        lines.append(f"| [`{name}/`]({name}/README.md) | {what} | {disks} | {run} | {made} |")
    lines += [
        "",
        "The 8-bit machines (8080, z80, gsx80) run in altairsim, and their 8MB disks",
        "boot a real Altair through an FDC+ serial disk server (`fdcsds`; serve a copy).",
        "The x86 machines (x86, gsx86) run in pascal100; their disks are CompuPro",
        "Disk 1 8-inch floppy images, which the FDC+ can't serve.",
    ]
    others = sorted(p.name + ("/" if p.is_dir() else "") for p in OUT.iterdir()
                    if not p.name.startswith(".") and p.name not in DEMOS
                    and p.name != "README.md")
    if others:
        lines += ["", "Also here, not made by these scripts (left as they are): "
                  + ", ".join(f"`{n}`" for n in others) + "."]
    (OUT / "README.md").write_text("\n".join(lines) + "\n")


def remove_legacy(names):
    """The files an older script wrote at the top of demodisk/."""
    for n in names:
        p = OUT / n
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()


def close(session, gsx):
    """cpmsession's close, for drive 0 (and the GSX disk in drive 1)."""
    for _ in range(10):
        out, stopped = session.run(5000)
        if stopped == "idle" and not out:
            break
    session.monitor("UNMOUNT dsk0:drive0")
    if gsx:
        session.monitor("UNMOUNT dsk0:drive1")


def make_disk(builddir, disk, stagedir, gengraf, gsx, log, verbose):
    """The CP/M session: R everything onto a copy of the system disk."""
    shutil.copyfile(PRISTINE / "CPM22SYS.DSK", builddir / disk)
    (builddir / disk).chmod(0o644)
    session = Session(builddir / "cadzilla.toml", log, verbose)
    try:
        session.boot()
        mounts = session.monitor("SHOW MOUNTS")
        if "pristine" in mounts or "write-protected" in mounts:
            raise SetupError("drive 0 isn't the new writable demo disk:\n" + mounts)
        session.hostdir(stagedir)
        session.cmd("R *.*", 600)
        if gsx:
            install_gsx.gsx_session(session, install_gsx.local_copy(builddir),
                                    GSX_RUNTIME)
        for name in gengraf:
            session.cmd(f"GENGRAF {name}")
        session.cmd("DIR")
        close(session, gsx)
    finally:
        session.proc.stdin.close()
        try:
            session.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            session.proc.kill()
    errors = cpmsession.scan(session.transcript, errors=install_gsx.ERRORS)
    if errors:
        raise BuildError("\n".join(errors))
    r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk.py"), str(builddir / disk)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise BuildError("the new disk has bad sectors:\n" + r.stdout + r.stderr)


# What demodisk.py wrote at the top of demodisk/ before the demo machines
LEGACY = ["CADZILLA.DSK", "CADZILLA.LOG", "cadzilla.toml", "cadzilla-real.toml", ".build"]


def make_machine(projects, cpu, verbose):
    """One demo machine, demodisk/<cpu>/; returns what main prints."""
    d = OUT / cpu
    disk = f"CZ{cpu.upper()}.DSK"
    builddir = OUT / f".build-{cpu}"
    log = d / f"CZ{cpu.upper()}.LOG"
    shutil.rmtree(builddir, ignore_errors=True)
    stagedir = builddir / "stage"
    stagedir.mkdir(parents=True)
    d.mkdir(exist_ok=True)
    sections, gengraf, warnings, leftoff = stage(projects, cpu, stagedir)
    (stagedir / "README.TXT").write_bytes(readme(sections, cpu, gengraf))
    title, name = cpu.upper(), f"cadzilla-demo-{cpu}"
    write_machine(builddir, cpu, disk, title, "demodisk.py", name)
    log.write_text(f"tools/demodisk.py  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")
    print(f"== demodisk/{cpu}/{disk}: {sum(len(n) for _, n in sections) + 1} files")
    gsx = any(t.startswith("GSX-80 runtime") for t, _ in sections)
    make_disk(builddir, disk, stagedir, gengraf, gsx, log, verbose)
    (builddir / disk).replace(d / disk)
    write_machine(d, cpu, disk, title, "demodisk.py", name)
    an = "an" if cpu.startswith("8") else "a"
    intro = [
        f"{an.capitalize()} {cpu.upper()} with the CADzilla board at {MODE}, booting CP/M 2.2 from one",
        f"8MB disk that holds every CADzilla program {an} {cpu.upper()} runs: the drawing demos,",
        "the board diagnostics and test patterns, CZBASIC and its demos, the games, the DXF",
        "viewer and its drawings, and the GSX-80 drivers with GSXTEST and DEMOGRAF.",
    ]
    notes = []
    if gengraf:
        notes += [f"GENGRAF has been run on {', '.join(gengraf)}: GSX-80 is attached to "
                  + ("it" if len(gengraf) == 1 else "them") + ". GSX programs use",
                  "workstation 01 of `ASSIGN.SYS`, `DDCZ1K` (1024x768). The `gsx80` demo machine",
                  "has the whole GSX disk, DR Graph included.", ""]
    readme_8bit(d, title=title, script="demodisk.py", remake=f"tools/demodisk.py --cpu {cpu}",
                disk=disk, cpu=cpu, intro=intro, sections=sections, describe=DESCRIBE,
                notes=notes, leftoff=leftoff)
    shutil.rmtree(builddir)
    return sections, warnings, leftoff


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true", help="rebuild every project first")
    ap.add_argument("--cpu", choices=sorted(RUNS), action="append",
                    help="a machine's CPU; repeat for more (default: 8080 and z80)")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M transcript")
    args = ap.parse_args()
    cpus = list(dict.fromkeys(args.cpu or ["8080", "z80"]))

    OUT.mkdir(exist_ok=True)
    lock = open(OUT / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("error: another demo disk script is running", file=sys.stderr)
        return 2
    done = []
    try:
        projects = find_projects()
        build_projects(projects, args.build)
        remove_legacy(LEGACY)
        for cpu in cpus:
            try:
                done.append((cpu, *make_machine(projects, cpu, args.verbose)))
            except BuildError as e:
                print(f"error: {e}", file=sys.stderr)
                print(f"  transcript: demodisk/{cpu}/CZ{cpu.upper()}.LOG", file=sys.stderr)
                return 1
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    finally:
        write_index()
        lock.close()
    for cpu, sections, warnings, leftoff in done:
        print(f"-- demodisk/{cpu}/:")
        for title, names in sections:
            print(f"  {title}: {' '.join(names)}")
        if leftoff:
            print(f"  left off ({cpu.upper()} can't run them): {', '.join(leftoff)}")
        for w in warnings:
            print(f"  warning: {w}")
        print(f"  boot it: cd demodisk/{cpu} && altairsim cadzilla.toml   ({cpu}, {MODE})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
