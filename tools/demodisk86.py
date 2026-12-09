#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make the CADzilla x86 demo disk: every CP/M-86 program on one bootable disk.

The 16-bit twin of tools/demodisk.py. It writes, beside CADZILLA.DSK in the
gitignored demodisk/ (made again from scratch every run):

  CADZ86.DSK          pascal100's CP/M-86 1.1 system disk (tools/pascal100/
                      pristine/CPM86SYS.DSK: ASM86, GENCMD, DDT86, PIP, R/W ...)
                      plus every x86 program and a README.TXT listing them
  CADZ86B.DSK         an empty B: for the CP/M-86 machines
  cadzilla86.toml     CP/M-86 on the CPU 86/87 (8086), SW1-6 16-bit (word I/O)
  cadzilla286.toml    CP/M-86 on the CPU 286 (80286), SW1-6 16-bit (word I/O)
  cadzilla88.toml     CP/M 8-16 on the CPU 8085/88 (8088), SW1-6 8-bit (byte
                      I/O): CADZ86.DSK is its G:. Needs CPM816FD.DSK and
                      CPM816HD.DSK, copied from pascal100's examples/cpm8-16
                      ($CPM816_DIR) when there; else left off, with a warning
  <machine>-real.toml each at the hardware's speed, drawing in real time
  CADZ86.LOG          the CP/M-86 session that made the disk

    cd demodisk && pascal100 cadzilla86.toml

The machines are the pristine ones (tools/pascal100/pristine/) with these
disks mounted. cz86gfx 1.8 and czdiag86 1.1 find the host bus themselves, so
the same .CMDs run on all three.

What goes on the disk: build/*.CMD of every project under software/x86/ that
has a machine.toml, except the hello example (hello86). The library (cz86gfx)
has none, so its link check is left off. A project is first built with
tools/build.sh if build/ has no program, or a file in its src/ is newer than
it; --build rebuilds every one.

Don't run this while a pascal100 has demodisk/ loaded (an assistant's MCP
server, say): the new disk replaces the one it has mounted. It shares
demodisk.py's lock.

Exit status: 0 made, 1 a build or the CP/M session failed, 2 usage or setup.
"""
import argparse
import fcntl
import os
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
DISK = "CADZ86.DSK"
DISKB = "CADZ86B.DSK"
LOGNAME = "CADZ86.LOG"
MODE = "1024x768"
CPM816_DIR = Path(os.environ.get(
    "CPM816_DIR", Path.home() / "Projects" / "Open_Source" / "pascal100" / "examples" / "cpm8-16"))
CPM816 = {"CPM816FD.DSK": "cpm816pd-boot.dsk", "CPM816HD.DSK": "q540.dsk"}

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
sys.path.insert(0, str(P100 / "scripts"))
sys.path.insert(0, str(REPO / "tools" / "altairsim" / "scripts"))
from cpmsession import BuildError, SetupError, scan          # noqa: E402
from p100session import P100Session                          # noqa: E402

# The machines: pristine file -> what it says in README.TXT. Each one's
# disk mounts are renamed to DISK and DISKB; cad0 host_bus is set as given.
MACHINES = {
    "cadzilla86": ("8086, CP/M-86 1.1, SW1-6 16-bit (word I/O)", "16", "A:"),
    "cadzilla286": ("80286, CP/M-86 1.1, SW1-6 16-bit (word I/O)", "16", "A:"),
    "cadzilla88": ("8088, CP/M 8-16 1.1, SW1-6 8-bit (byte I/O)", "8", "G:"),
}
MOUNTS = {'mount = "CPM86SYS.DSK"': f'mount = "{DISK}"',
          'mount = "SCRATCH.DSK"': f'mount = "{DISKB}"'}

# README.TXT's line for each program; anything else is listed by name alone
DESCRIBE = {
    "DEMO86.CMD": "the cz86gfx library demo: shapes, text, overlay, a pixel read back",
    "AUTODM86.CMD": "free-running demo, seven screens (any key pauses): AUTODM86 [640|800|1024]",
    "CZPTST86.CMD": "cz86gfx PAINT-seed, ELPS-limit and AREA-stop check",
    "ROCKFL86.CMD": "space rock shooter: W thrust, A/D turn, space fire, Q",
    "CZDIAG86.CMD": "board diagnostics, PASS/FAIL, from a menu (A runs all; destructive)",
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

    def programs(self):
        build = self.path / "build"
        if not build.is_dir():
            return []
        return sorted(f for f in build.iterdir() if f.is_file() and f.suffix == ".CMD")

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


def stage(projects, stagedir):
    """Copy the programs into stagedir; returns (sections, warnings)."""
    warnings, sections, seen = [], [], {}
    for p in projects:
        if p.mode != MODE:
            warnings.append(f"software/{p.key} left off: it draws at {p.mode}, "
                            f"the machines are strapped {MODE}")
            continue
        names = []
        for f in p.programs():
            if f.name in seen:
                raise SetupError(f"{f.name} comes from both {seen[f.name]} and {f}")
            seen[f.name] = f
            shutil.copyfile(f, stagedir / f.name)
            names.append(f.name)
        sections.append((f"software/{p.key}", names))
    return sections, warnings


def readme(sections, machines):
    lines = [
        "CADzilla x86 demo disk",
        "======================",
        "",
        f"Made {time.strftime('%Y-%m-%d')} by tools/demodisk86.py. Every CADzilla",
        "CP/M-86 program, on the CP/M-86 1.1 system disk (ASM86, GENCMD, DDT86,",
        "PIP, STAT and R/W are here too). It boots on pascal100, the board at",
        f"{MODE}:",
    ]
    for m in machines:
        desc, _, drive = MACHINES[m]
        lines.append(f"    cd demodisk && pascal100 {m}.toml")
        lines.append(f"        {desc}; the programs are on {drive}")
    lines += [
        "    (each also as <machine>-real.toml: the hardware's speed)",
        "",
        "cz86gfx 1.8 and CZDIAG86 find the host bus (SW1-6) themselves: word I/O",
        "in 16-bit mode, bytes in 8-bit mode. An 8088 needs SW1-6 On (8-bit).",
    ]
    for title, names in sections:
        lines += ["", title]
        for n in names:
            lines.append(f"  {n:<14}{DESCRIBE.get(n, '')}".rstrip())
    text = "\r\n".join(lines) + "\r\n"
    data = text.encode("ascii")
    return data + b"\x1a" * (-len(data) % 128 or 128)


HEADER = """\
# The CADzilla x86 demo disk's {name} machine, written by tools/demodisk86.py
# (edit that, not this): tools/pascal100/pristine/{name}.toml with
# {disk} mounted{host}.
#
#     cd demodisk && pascal100 {name}.toml

"""


def write_machines(d, machines):
    """The run machines (and their -real twins) into d."""
    for m in machines:
        _, host_bus, _ = MACHINES[m]
        text = (PRISTINE / f"{m}.toml").read_text()
        for old, new in MOUNTS.items():
            text = text.replace(old, new)
        if f'mount = "{DISK}"' not in text:
            raise SetupError(f"pristine/{m}.toml mounts no CPM86SYS.DSK")
        if host_bus != "16":
            if text.count('host_bus  = "16"') != 1:
                raise SetupError(f"pristine/{m}.toml: no single host_bus line to change")
            text = text.replace('host_bus  = "16"', f'host_bus  = "{host_bus}"')
        host = "" if host_bus == "16" else f", and cad0 host_bus = \"{host_bus}\""
        (d / f"{m}.toml").write_text(HEADER.format(name=m, disk=DISK, host=host) + text)
        real = PRISTINE / f"{m}-real.toml"
        if real.is_file():
            shutil.copyfile(real, d / real.name)
            (d / real.name).chmod(0o644)


def cpm816_disks(warnings):
    """Copy cadzilla88's CP/M 8-16 disks into OUT when missing or older than
    pascal100's. Returns whether cadzilla88 can be written."""
    for name, src in CPM816.items():
        s, t = CPM816_DIR / src, OUT / name
        if not s.is_file():
            if t.is_file():
                continue
            warnings.append(f"no {s}: cadzilla88 left off (set $CPM816_DIR)")
            return False
        if not t.is_file() or t.stat().st_mtime < s.stat().st_mtime:
            shutil.copyfile(s, t)
            t.chmod(0o644)
    return True


def make_disk(builddir, stagedir, log, verbose):
    """The CP/M-86 session: R everything onto a copy of the system disk."""
    for src, name in ((PRISTINE / "CPM86SYS.DSK", DISK), (PRISTINE / "EMPTY.DSK", DISKB)):
        shutil.copyfile(src, builddir / name)
        (builddir / name).chmod(0o644)
    session = P100Session(builddir / "cadzilla86.toml", log, verbose)
    try:
        session.boot()
        mounts = session.monitor("SHOW MOUNTS")
        if "pristine" in mounts or "write-protect" in mounts:
            raise SetupError("drive 0 isn't the new writable demo disk:\n" + mounts)
        session.hostdir(stagedir)
        session.cmd("R *.*", 600)
        session.cmd("DIR")
        session.cmd("STAT A:")
        session.close()
    finally:
        if session.proc.poll() is None:
            session.proc.stdin.close()
            try:
                session.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                session.proc.kill()
    errors = scan(session.transcript, prompts=(P100Session.PROMPT,))
    if errors:
        raise BuildError("\n".join(errors))
    r = subprocess.run([sys.executable, str(P100 / "scripts" / "check_dsk86.py"),
                        str(builddir / DISK), str(builddir / DISKB)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise BuildError("the new disk's directory is damaged:\n" + r.stdout + r.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true", help="rebuild every project first")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M-86 transcript")
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    lock = open(OUT / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("error: another demodisk.py or demodisk86.py is running", file=sys.stderr)
        return 2
    builddir = OUT / ".build86"
    log = OUT / LOGNAME
    try:
        projects = find_projects()
        build_projects(projects, args.build)
        shutil.rmtree(builddir, ignore_errors=True)
        stagedir = builddir / "stage"
        stagedir.mkdir(parents=True)
        sections, warnings = stage(projects, stagedir)
        machines = ["cadzilla86", "cadzilla286"]
        if cpm816_disks(warnings):
            machines.append("cadzilla88")
        (stagedir / "README.TXT").write_bytes(readme(sections, machines))
        write_machines(builddir, ["cadzilla86"])
        log.write_text(f"tools/demodisk86.py  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")
        print(f"== demodisk/{DISK}: {sum(len(n) for _, n in sections) + 1} files")
        make_disk(builddir, stagedir, log, args.verbose)
        for name in (DISK, DISKB):
            (builddir / name).replace(OUT / name)
        write_machines(OUT, machines)
        shutil.rmtree(builddir)
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        if log.exists():
            print(f"  transcript: {log.relative_to(REPO)}", file=sys.stderr)
        return 1
    finally:
        lock.close()
    for title, names in sections:
        print(f"  {title}: {' '.join(names)}")
    for w in warnings:
        print(f"  warning: {w}")
    print(f"  machines: {', '.join(m + '.toml' for m in machines)}")
    print("  boot it: cd demodisk && pascal100 cadzilla86.toml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
