#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make a bootable 8MB CP/M disk for running GSX-80 programs on the CADzilla.

    tools/gsxdemodisk.py [--build] [--cpu 8080|8085|z80] [--verbose]

It writes into demodisk/ at the top of the repo, beside tools/demodisk.py's
CADZILLA.DSK. That directory is gitignored, and this disk is made again from
scratch on every run:
  GSXDEMO.DSK        pristine's CP/M 2.2 (62K) system disk (CP/M, DDT, PIP,
                     STAT, the dev tools, R/W) plus the GSX software below
                     and a README.TXT listing it
  gsxdemo.toml       a machine that boots it: 1024x768, the --cpu CPU (8080
                     by default, like the real Altair)
  gsxdemo-real.toml  the same at 2 MHz, drawing at the board's real speed
  GSXDEMO.LOG        the CP/M session that made the disk

    cd demodisk && altairsim gsxdemo.toml

What goes on the disk:
  - The GSX software: everything in user 0 of the tracked GSX disk,
    tools/altairsim/pristine/GSX80.DSK, PIP'd from it in B: as demodisk.py
    and install_gsx.py do: GSX-80 1.0 (GSX.SYS, GENGRAF.COM), GSXTEST,
    DEMOGRAF, DR Graph and its charts, and the sources and notes. The GSX
    disk's own README.TXT becomes GSX80.TXT. DR Draw (user 1) is left off:
    it needs CP/M Plus.
  - The CADzilla GSX driver, software/rmac/ddcz: DDCZ1K/800/640.PRL and
    ASSIGN.SYS.
  - Every GSX client project in demodisk.GSX_CLIENTS (zcc/cgsxdemo), each
    GENGRAF'd on the disk, if the machine's CPU runs it. A new GSX client
    goes on both disks once it is added there.

A project is first built with tools/build.sh if build/ has no program, or a
file in its src/ or include/ is newer than it. --build rebuilds every one.

To boot it on the real Altair, serve a copy with fdcsds (skill
cadzilla-fdcsds-serve), never GSXDEMO.DSK itself.

Don't run this while an altairsim has demodisk/GSXDEMO.DSK loaded. It shares
demodisk.py's lock, so the two never run at once.

Exit status: 0 made, 1 a build or the CP/M session failed, 2 usage or setup.
"""
import argparse
import fcntl
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True                      # no __pycache__ in tools/
import demodisk                                     # noqa: E402  (tools/demodisk.py)
from demodisk import REPO, SCRIPTS, PRISTINE, OUT, RUNS   # noqa: E402
import cpmsession                                   # noqa: E402
from cpmsession import BuildError, Session, SetupError   # noqa: E402
import install_gsx                                  # noqa: E402
import make_gsxdisk                                 # noqa: E402

DISK = "GSXDEMO.DSK"
TOML = "gsxdemo.toml"
MODE = demodisk.MODE                                # DDCZ1K, ASSIGN.SYS workstation 01
DRIVER = "rmac/ddcz"

# The GSX disk's user 0, by the list that made it (its README.TXT aside)
GSX_FILES = [f for _, files in make_gsxdisk.USER0 for f in files]

DESCRIBE = dict(demodisk.DESCRIBE)
DESCRIBE.update({
    "GSXTEST.TXT": "what each GSXTEST screen should look like",
    "GSXTEST.ASM": "GSXTEST's RMAC source, with SINES.ASM",
    "GSXTEST.LIC": "GSXTEST's licence (zlib)",
    "XTEK.MAC": "Udo Munk's xterm Tektronix GSX driver, with DDXTEK.FOR",
    "GRAPH.COM": "DR Graph 1.0 (DRI): GRAPH, then 2 RECALL SAMPLE1, 9 display",
    "SAMPLE1": "DR Graph charts: SAMPLE1, SAMPLE2, MULTIP1, PRUEBA, PRUVIC, VICTOR",
    "GSX80.TXT": "the GSX disk's own README",
})
# Listed under another file's line
QUIET = {"SINES.ASM", "DDXTEK.FOR", "SAMPLE2", "MULTIP1", "PRUEBA", "PRUVIC", "VICTOR",
         "GRAPHY.MNU", "GRAPHZ.TBL"} | {f"GRAPH{c}.OVL" for c in "123456789ABCD"}

MACHINE_HEAD = """\
# The CADzilla GSX demo disk's machine, written by tools/gsxdemodisk.py (edit
# that, not this). It boots CP/M 2.2 (62K) from {disk} on the CADzilla board
# at {mode}, on a {cpu_name}. It is the pristine machine with this disk alone
# in drive 0, the CPU replaced:
#
#     cd demodisk && altairsim gsxdemo.toml         (flat out)
#     cd demodisk && altairsim gsxdemo-real.toml    (2 MHz, real drawing speed)

"""
REAL = """\
# The GSX demo disk's machine at the real Altair's 2 MHz, drawing at the
# board's real speed. Written by tools/gsxdemodisk.py.

[machine]
name = "cadzilla-gsxdemo-real"
base = "gsxdemo.toml"

[[board]]
id       = "cpu0"
clock_hz = 2000000

[[board]]
id        = "cad0"
draw_rate = "real"
"""


def write_machine(d, cpu):
    body = demodisk.MACHINE.split("[machine]", 1)[1].replace(
        'name = "cadzilla-demo"', 'name = "cadzilla-gsxdemo"', 1)
    text = MACHINE_HEAD + "[machine]" + body
    (d / TOML).write_text(text.format(disk=DISK, mode=MODE, cpu=cpu,
                                      cpu_name=cpu.upper()))
    (d / "gsxdemo-real.toml").write_text(REAL)


def projects(cpu):
    """(the driver project, the clients the CPU runs, warnings)."""
    want = {DRIVER} | demodisk.GSX_CLIENTS
    found = {p.key: p for p in demodisk.find_projects() if p.key in want}
    if DRIVER not in found:
        raise SetupError(f"software/{DRIVER} not found")
    clients, warnings = [], []
    for key in sorted(demodisk.GSX_CLIENTS):
        p = found.get(key)
        if p is None:
            warnings.append(f"software/{key} not found: left off")
        elif p.cpu not in RUNS[cpu]:
            warnings.append(f"software/{key} left off: it needs a {p.cpu}, "
                            f"the machine is a {cpu}")
        elif p.mode != MODE:
            warnings.append(f"software/{key} left off: it draws at {p.mode}, "
                            f"the machine is strapped {MODE}")
        else:
            clients.append(p)
    return found[DRIVER], clients, warnings


def stage(driver, clients, stagedir):
    """Copy the R'd files into stagedir; returns (sections, gengraf)."""
    seen = {n: "the GSX disk" for n in GSX_FILES + ["GSX80.TXT"]}
    sections, gengraf = [], []
    for p in [driver] + clients:
        names = []
        for f in p.files():
            name = f.name.upper()
            if name in seen:
                raise SetupError(f"{name} comes from both {seen[name]} and {f}")
            seen[name] = f
            shutil.copyfile(f, stagedir / name)
            names.append(name)
        if p is not driver:
            gengraf += [f.stem.upper() for f in p.programs()]
        sections.append((f"software/{p.key}", names))
    sections.append(("GSX software (user 0 of tools/altairsim/pristine/GSX80.DSK)",
                     GSX_FILES + ["GSX80.TXT"]))
    return sections, gengraf


def readme(sections, cpu, gengraf):
    lines = [
        "CADzilla GSX demo disk",
        "======================",
        "",
        f"Made {time.strftime('%Y-%m-%d')} by tools/gsxdemodisk.py: GSX-80 with",
        "the CADzilla drivers, on the CP/M 2.2 system disk (DDT, PIP, STAT,",
        "the assemblers and R/W are here too). Its machine is "
        + ("an " if cpu.startswith("8") else "a ") + f"{cpu.upper()}",
        f"at {MODE}:",
        "    cd demodisk && altairsim gsxdemo.toml",
        "    cd demodisk && altairsim gsxdemo-real.toml   (2 MHz, real speed)",
        "",
        "GSX programs use workstation 01 of ASSIGN.SYS, DDCZ1K (1024x768).",
        "Try GSXTEST, DEMOGRAF, or GRAPH (DR Graph: 2 RECALL, SAMPLE1,",
        "9 to display, RETURN back, 0 and 0 to exit).",
    ]
    if gengraf:
        lines.append("GENGRAF has been run on " + ", ".join(gengraf) + ".")
    lines.append("DR Draw is not here: it needs CP/M Plus (GSX80.DSK user 1).")
    for title, names in sections:
        lines += ["", title]
        for n in names:
            if n not in QUIET:
                lines.append(f"  {n:<14}{DESCRIBE.get(n, '')}".rstrip())
    data = ("\r\n".join(lines) + "\r\n").encode("ascii")
    return data + b"\x1a" * (-len(data) % 128 or 128)


def make_disk(builddir, stagedir, gengraf, log, verbose):
    """The CP/M session: PIP the GSX disk, then R the CADzilla files."""
    shutil.copyfile(PRISTINE / "CPM22SYS.DSK", builddir / DISK)
    (builddir / DISK).chmod(0o644)
    session = Session(builddir / TOML, log, verbose)
    try:
        session.boot()
        mounts = session.monitor("SHOW MOUNTS")
        if "pristine" in mounts or "write-protected" in mounts:
            raise SetupError("drive 0 isn't the new writable disk:\n" + mounts)
        install_gsx.gsx_session(session, install_gsx.local_copy(builddir))
        session.cmd("REN GSX80.TXT=README.TXT")
        session.hostdir(stagedir)
        session.cmd("R *.*", 600)
        for name in gengraf:
            session.cmd(f"GENGRAF {name}")
        session.cmd("DIR")
        demodisk.close(session, True)
    finally:
        session.proc.stdin.close()
        try:
            session.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            session.proc.kill()
    errors = cpmsession.scan(session.transcript, errors=install_gsx.ERRORS)
    if errors:
        raise BuildError("\n".join(errors))
    r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk.py"), str(builddir / DISK)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise BuildError("the new disk has bad sectors:\n" + r.stdout + r.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", action="store_true", help="rebuild the projects first")
    ap.add_argument("--cpu", choices=sorted(RUNS), default="8080",
                    help="the machine's CPU (default 8080, like the real Altair)")
    ap.add_argument("--verbose", action="store_true", help="echo the CP/M transcript")
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    lock = open(OUT / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("error: demodisk.py or gsxdemodisk.py is already running", file=sys.stderr)
        return 2
    builddir = OUT / ".gsxbuild"
    log = OUT / "GSXDEMO.LOG"
    try:
        if not install_gsx.GSXDISK.is_file():
            raise SetupError(f"{install_gsx.GSXDISK} not found")
        driver, clients, warnings = projects(args.cpu)
        demodisk.build_projects([driver] + clients, args.build)
        shutil.rmtree(builddir, ignore_errors=True)
        stagedir = builddir / "stage"
        stagedir.mkdir(parents=True)
        sections, gengraf = stage(driver, clients, stagedir)
        (stagedir / "README.TXT").write_bytes(readme(sections, args.cpu, gengraf))
        write_machine(builddir, args.cpu)
        log.write_text(f"tools/gsxdemodisk.py  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")
        print(f"== demodisk/{DISK}: {sum(len(n) for _, n in sections) + 1} files")
        make_disk(builddir, stagedir, gengraf, log, args.verbose)
        (builddir / DISK).replace(OUT / DISK)
        write_machine(OUT, args.cpu)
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
    print(f"  boot it: cd demodisk && altairsim {TOML}   ({args.cpu}, {MODE})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
