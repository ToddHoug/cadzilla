#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Drive a pascal100 work/ machine (CP/M-86 or Concurrent DOS, 8086 or 80286) headlessly.

The pascal100 twin of tools/altairsim/scripts/cpmsession.py, and built on
it: P100Session is cpmsession's Session with the pascal100 specifics -- the
binary, the A> prompt, the 8086 boot address FFFF0, and the Disk 1's drives.
It starts `pascal100 <work>/cadzilla86.toml --mcp` as a child process, speaks
its line-delimited JSON-RPC on stdio, and types one CP/M-86 line per `run`.

The run machines (sync_pristine.sh puts each in work/; --machine picks one for
smoke and exec, default cadzilla86): cadzilla86 (CPU 86/87, Interfacer 1
console) and cadzilla286 (CPU 286, Disk 1 routine 3, Interfacer 4 console,
io_decode 16), which both mount CPM86SYS.DSK and SCRATCH.DSK; and cadzilla286cd,
Concurrent DOS 8-16 4.1 on cadzilla286's boards, from CDOS1FD.DSK (A:) with
CPM86SYS.DSK as B: (prompt 0A>, never idle; run a build as B:<NAME>); and
cadzilla88, CP/M 8-16 1.1R on a CPU 8085/88 (the 8088's 8-bit bus: a word OUT
is two byte cycles), from CPM816FD.DSK (A:) with CPM86SYS.DSK as B: (run a
build as B:<NAME>).

Commands:
  smoke <work-dir>            boot, DIR A: and B:, R a host file onto B:, W it
                              back, compare; proves the machine, both disks and
                              the host bridge work
  exec <work-dir> CMD...      boot, type each CP/M-86 command, print the
                              transcript (--hostdir sets hb0's folder first)
  build <project-dir>         the pascal100 side of an x86 project's build
                              (tools/build.sh runs it), by build host:
     --host dos   (default) built on the host already (tools/dos86/dosbuild.py):
                  R build/<NAME>.CMD onto the cadzilla86 machine's A:
                  (the disk every run machine shares)
     --host cdos  first on the project's cdos86 build machine (Concurrent DOS
                  8-16, whose CP/M-86 Plus calls RASM86 1.4 and LINK86 2.02
                  need): R src/*.* onto C:, type each line of src/<NAME>.SUB,
                  W the .CMD and listings back into build/; then as dos.
                  A cpmbuild.conf 'sys = A B' copies build/A.CMD to A.SYS
                  (GSX-86 drivers), and the .SYSs go on A: instead.
                  Stale outputs are ERA'd first; a failed build pulls back no
                  program. The transcript goes to build/<NAME>.LOG.

<work-dir> is made by tools/pascal100/scripts/sync_pristine.sh. Never run this
on a work/ that an MCP pascal100 server has loaded: both would write the same
disk images. work/.lock keeps two of these off one disk. Every session closes
as it must: a run with no input until the guest is idle (the BIOS flushes its
buffers), then UNMOUNT both drives; then check_dsk86.py checks the images.

Exit status: 0 ok, 1 a CP/M step failed, 2 couldn't run at all.
"""
import argparse
import fcntl
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS.parent.parent / "altairsim" / "scripts"))
from cpmsession import (ERRORS, BuildError, Session, SetupError,  # noqa: E402
                        read_conf, remove_stale, scan)

DEFAULT_BINARY = Path.home() / "Projects" / "Open_Source" / "pascal100" / "build" / "pascal100"
MACHINE = "cadzilla86.toml"                   # the default run machine; build's
BUILD_MACHINE = "cdos86.toml"
FLOPPIES = ("CPM86SYS.DSK", "SCRATCH.DSK", "CDOS1FD.DSK")  # what check_dsk86.py can check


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
    SMOKE_EXTRA = ()                              # more commands smoke types after DIR B:
    find_binary = staticmethod(find_pascal100)


class Cpu286Session(P100Session):
    """One pascal100 --mcp child process on a cadzilla286 machine: CP/M-86 1.1 on a CPU 286,
    console user 7 of the Interfacer 4, the same Disk 1 drives as cadzilla86."""

    NAME = "pascal100 (cadzilla286)"

    def boot(self):
        """CONFIG LOAD leaves the 80286 at its reset state (first fetch at 0FFFF0, where the
        Disk 1 boot ROM answers): run with no `from`."""
        out, stopped = self.run(15000, until=self.PROMPT)
        self._note("boot", out)
        if stopped != "match":
            raise SetupError(f"CP/M-86 didn't boot to {self.PROMPT} on the 80286 (stopped: {stopped})")


class CdosSession(P100Session):
    """One pascal100 --mcp child process on the cdos86 build machine: Concurrent DOS 8-16
    4.1 on an 80286, console tty1, the Q540 hard disk (A:-E:) on hd0."""

    NAME = "pascal100 (cdos86)"
    PROMPT = "0A>"
    DRIVES = ("hd0:drive0",)

    def boot(self):
        """CONFIG LOAD leaves the PC at the 80286 reset address: just run. The sign-on ends
        at 0A> after about 9.5 s; one Enter then gives a fresh prompt."""
        out, _ = self.run(60000, until=self.PROMPT)
        more, stopped = self.run(20000, input="\r", until=self.PROMPT)
        self._note("boot", out + more)
        if stopped != "match":
            raise SetupError(f"Concurrent DOS didn't boot to {self.PROMPT} (stopped: {stopped})")

    def drive(self, letter):
        """Make <letter>: the current drive; the prompt becomes 0<letter>>."""
        self.PROMPT = f"0{letter.upper()}>"
        self.cmd(f"{letter.upper()}:")

    def close(self):
        """Concurrent DOS never goes idle (its dispatcher always runs), so the
        CP/M-86 close (runs until idle) would wait 50 s for nothing. Here a closed
        file is already on the disk: give the guest 2 s with no input, then unmount."""
        if self.proc.poll() is not None:
            return
        try:
            self.run(2000)
            for drive in self.DRIVES:
                self.monitor(f"UNMOUNT {drive}")
        finally:
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


class Cpu286CdSession(CdosSession):
    """One pascal100 --mcp child process on a cadzilla286cd machine: Concurrent DOS 8-16 4.1
    on a CPU 286, booted by the Disk 1 from A: (CDOS1FD.DSK), console 0 on user 7 of the
    Interfacer 4, B: the work/'s CPM86SYS.DSK. CdosSession's drive() and close() (it never
    goes idle); only the boot differs."""

    NAME = "pascal100 (cadzilla286cd)"
    DRIVES = ("fd0:drive0", "fd0:drive1")

    def boot(self):
        """CONFIG LOAD leaves the 80286 at its reset state: run with no `from`. The loader
        and CCPM.SYS take about 6 s to the 0A> prompt. Returns the sign-on."""
        out, stopped = self.run(60000, until=self.PROMPT)
        self._note("boot", out)
        if stopped != "match":
            raise SetupError(f"Concurrent DOS didn't boot to {self.PROMPT} from the Disk 1 "
                             f"(stopped: {stopped}); the end was: {out.strip()[-300:]!r}")
        return out


class Cpu88Session(P100Session):
    """One pascal100 --mcp child process on a cadzilla88 machine: CompuPro CP/M 8-16 1.1R on a
    CPU 8085/88, console channel A of the Interfacer 1. The 8085 starts at 0000 and the Disk 1
    boot ROM (routine 4) answers it; the boot sector's IN FD hands the bus to the 8088, which
    loads CPM.SYS from the floppy. A: is that floppy (CPM816FD.DSK), B: the work/'s
    CPM86SYS.DSK; no Disk 3. The BIOS polls, so CP/M-86's idle close works."""

    NAME = "pascal100 (cadzilla88)"
    BOOT = 0x0000                                 # the 8085's reset address
    DRIVES = ("fd0:drive0", "fd0:drive1")


# The run machines: <name>.toml in a work/ -> the session that drives it.
RUN_MACHINES = {"cadzilla86": P100Session, "cadzilla286": Cpu286Session,
                "cadzilla286cd": Cpu286CdSession, "cadzilla88": Cpu88Session}


class WorkSession:
    """Lock a work/ dir, boot its machine, guard against pristine; close on exit."""

    def __init__(self, work, log, verbose, machine="cadzilla86"):
        self.work = Path(work).resolve()
        if machine not in RUN_MACHINES:
            raise SetupError(f"no run machine {machine!r} (have: {', '.join(RUN_MACHINES)})")
        self.machine = machine
        if not (self.work / f"{machine}.toml").is_file():
            raise SetupError(f"no {self.work / (machine + '.toml')} -- run "
                             "tools/pascal100/scripts/sync_pristine.sh on it first")
        if machine == "cadzilla88":
            if not (self.work / "CPM816FD.DSK").is_file():
                raise SetupError(f"no CPM816FD.DSK in {self.work} -- run "
                                 "tools/pascal100/scripts/sync_pristine.sh --machine-only on it")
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
            cls = RUN_MACHINES[self.machine]
            self.session = cls(self.work / f"{self.machine}.toml", self.log, self.verbose)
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
        disks = [str(self.work / d) for d in FLOPPIES if (self.work / d).exists()]
        r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk86.py"), *disks],
                           capture_output=True, text=True)
        if r.returncode != 0 and exc[0] is None:
            raise BuildError("a work disk's directory is damaged:\n" + r.stdout + r.stderr)
        return False


# ---- x86 builds (software/x86/) --------------------------------------------------

X86_TOOLCHAINS = ("x86",)
HOSTS = ("dos", "cdos")
LINKERS = {"LINK86": ".CMD", "LINKCMD": ".CMD", "LINKEXE": ".EXE"}
LISTINGS = ["*.LST", "*.SYM", "*.MAP"]

# What a failed x86 step prints, checked against the real tools (RASM86 1.4/1.4a,
# LINK86/LINKCMD 2.02, Concurrent DOS 8-16, DOSBox), then cpmsession's CP/M list.
X86_ERRORS = [
    (r"\*\* ERROR NO:.*", "RASM86"),
    (r"(?i)number of errors:\s*[1-9].*", "RASM86"),
    (r"(?i)^\s*no file\b.*", "RASM86/LINK86: no such file"),
    (r"^Undefined\s+Referenced in.*", "LINK86: undefined symbols"),
    (r"^\s*SYNTAX ERROR\b.*", "LINK86: bad command line or option"),
    (r"Illegal command:.*|Bad command or file name.*", "DOS"),
    (r"(?i)^\s*(command or )?file ?name not recognized.*|^\s*Command not found.*", "CDOS"),
    *ERRORS,
]


def x86_script(path):
    """A .SUB build script (also read by dosbuild.py, which runs it in DOSBox): its command lines, the .OBJs its RASM86 lines
    make, and the programs its linker lines make (LINK86 OUT=A,B[opts] -> OUT.CMD,
    LINK86 A,B -> A.CMD; LINKEXE -> .EXE)."""
    lines, objs, outs = [], [], []
    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()
        if not line or re.match(r"(?i)(@?rem\b|;|::)", line):
            continue
        lines.append(line)
        words = line.split()
        tool = words[0].upper().split(":")[-1]
        if len(words) < 2:
            continue
        if tool == "RASM86":
            objs.append(Path(words[1].split(":")[-1]).stem.upper() + ".OBJ")
        elif tool in LINKERS:
            first = re.split(r"[\s\[]", line.split(None, 1)[1])[0].split(",")[0]
            name = first.split("=")[0] if "=" in first else first
            outs.append(Path(name.split(":")[-1]).stem.upper() + LINKERS[tool])
    return lines, objs, outs


def x86_project(proj, name_arg=None):
    """(toolchain, NAME, script path, conf, script lines, objs, binary, text)."""
    proj = Path(proj).resolve()
    tc = proj.parent.name
    if tc not in X86_TOOLCHAINS:
        raise SetupError(f"{proj} is not under software/x86/")
    conf = read_conf(proj / "cpmbuild.conf", extra=("sys",))
    if name_arg:
        conf["name"] = name_arg
    ext = ".SUB"
    src = proj / "src"
    if conf.get("name"):
        name = conf["name"].upper()
    else:
        names = sorted(p.stem for p in src.glob("*" + ext))
        if len(names) == 1:
            name = names[0]
        elif proj.name.upper() in names:
            name = proj.name.upper()
        else:
            raise SetupError(f"can't tell the program in {src} ({' '.join(names) or 'no ' + ext}):"
                             f" add 'name =' to {proj / 'cpmbuild.conf'}")
    script = src / f"{conf.get('submit', name)}{ext}"
    if not script.is_file():
        raise SetupError(f"no {script}")
    lines, objs, outs = x86_script(script)
    binary = conf["binary"].upper().split() if "binary" in conf else (outs or [f"{name}.CMD"])
    text = conf["text"].upper().split() if "text" in conf else LISTINGS
    for f in x86_sys(conf):
        cmd = f[:-4] + ".CMD"
        if not any(fnmatch.fnmatch(cmd, p) for p in binary):
            raise SetupError(f"{proj / 'cpmbuild.conf'}: sys names {f[:-4]}, but the build "
                             f"makes no {cmd} (binary: {' '.join(binary)})")
    return tc, name, script, conf, lines, objs, binary, text


def x86_sys(conf):
    """The .SYS files a cpmbuild.conf 'sys = A B' asks for: [A.SYS, B.SYS], or []. Each
    is its linked .CMD with another name, as a GSX-86 driver is (GSX Programmer's Guide
    App. B: REN GIOSXX.SYS=GIOSXX.CMD)."""
    names = conf.get("sys", "").upper().split()
    for n in names:
        if not re.fullmatch(r"[A-Z0-9$_-]{1,8}", n):
            raise SetupError(f"cpmbuild.conf: sys = ... wants 8.3 base names, not '{n}'")
    return [f"{n}.SYS" for n in names]


def make_sys(out, sys_files):
    """Copy each build/<X>.CMD to build/<X>.SYS, byte for byte (the .CMD is kept)."""
    for f in sys_files:
        cmd = out / (f[:-4] + ".CMD")
        if not cmd.is_file():
            raise BuildError(f"  no {cmd.name} in build/ to make {f} from")
        shutil.copyfile(cmd, out / f)


def x86_pin(proj):
    """The cz86gfx files a project's cz86gfx.version pins: [CZ86GFX.INC, CZ86GFX.L86],
    or [] if it has no pin. '1.6' is software/x86/cz86gfx/releases/1.6/; 'dev' is the
    library's own src/ and build/ (tools/build.sh software/x86/cz86gfx first)."""
    pin = Path(proj).resolve() / "cz86gfx.version"
    if not pin.is_file():
        return []
    ver = ""
    for raw in pin.read_text().splitlines():
        ver = raw.split("#", 1)[0].strip()
        if ver:
            break
    lib = Path(__file__).resolve().parents[3] / "software" / "x86" / "cz86gfx"
    if ver == "dev":
        files = [lib / "src" / "CZ86GFX.INC", lib / "build" / "CZ86GFX.L86"]
    elif re.fullmatch(r"[0-9]+\.[0-9]+", ver):
        files = [lib / "releases" / ver / "CZ86GFX.INC", lib / "releases" / ver / "CZ86GFX.L86"]
    else:
        raise SetupError(f"{pin}: '{ver}' is not a release number or 'dev'")
    for f in files:
        if not f.is_file():
            have = " ".join(sorted(d.name for d in (lib / "releases").glob("*"))) or "none"
            raise SetupError(f"{pin} pins '{ver}', but there is no {f} (releases: {have}; "
                             "for dev, run software/x86/cz86gfx/build.sh)")
    return files


def x86_errors(transcript, prompts):
    return scan(transcript, prompts=prompts, errors=X86_ERRORS)


def cdos_build(proj, name, conf, lines, objs, binary, text, log, verbose):
    """RASM86/LINK86 on the project's cdos86 machine, on C:; the outputs into build/."""
    work, src, out = proj / "work", proj / "src", proj / "build"
    if not (work / BUILD_MACHINE).is_file():
        raise SetupError(f"no {work / BUILD_MACHINE} -- tools/build.sh makes it "
                         "(sync_pristine.sh --cdos)")
    lock = open(work / ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise SetupError(f"{work} is in use by another p100session.py")
    s = None
    try:
        s = CdosSession(work / BUILD_MACHINE, log, verbose)
        s.boot()
        mounts = s.monitor("SHOW MOUNTS")
        if "pristine" in mounts:
            raise SetupError("hd0 isn't this work/'s CDOS816.DSK:\n" + mounts)
        s.drive("C")
        # Stale outputs: a failed RASM86 must not leave an old .OBJ for LINK86 to use.
        stale = [*objs, *binary]
        for f in objs:
            stale += [f[:-4] + ".LST", f[:-4] + ".SYM"]
        for f in binary:
            stale += [f[:-4] + ".SYM", f[:-4] + ".MAP"]
        for f in dict.fromkeys(stale):
            if "*" not in f and "?" not in f:
                s.cmd(f"ERA {f}")
        remove_stale(out, binary + text + x86_sys(conf))
        s.hostdir(src)
        s.cmd("R *.*", 300)
        for d in conf.get("put", "").split():
            s.hostdir(proj / d)
            s.cmd("R *.*", 300)
        pin = x86_pin(proj)
        if pin:
            with tempfile.TemporaryDirectory(prefix="cz86pin-") as tmp:
                for f in pin:
                    shutil.copyfile(f, Path(tmp) / f.name)
                s.hostdir(Path(tmp))
                s.cmd("R *.*", 300)
        for line in lines:
            s.cmd(line, 600)
        failed = x86_errors(s.transcript, ("0A>", "0C>"))
        s.hostdir(out)
        if not failed:
            for f in binary:
                s.cmd(f"W {f} {f} B")
        for pat in text:
            s.cmd(f"W {pat} T")
        s.cmd("DIR")
    finally:
        if s:
            s.close()
        lock.close()
    return x86_errors(s.transcript, ("0A>", "0C>"))


def put_cmd(proj, name, programs, log, verbose):
    """R each build/<program> onto the cadzilla86 machine's A:, ready to run."""
    work = proj / "work"
    with WorkSession(work, log, verbose) as s:
        s.hostdir(proj / "build")
        start = len(s.transcript)
        for program in programs:
            s.cmd(f"ERA {program}")
            s.cmd(f"R {program}")
        errors = x86_errors(s.transcript[start:], ("A>",))
        for program in programs:
            stem = Path(program).stem
            if errors or stem not in s.cmd(f"DIR {stem}.*"):
                raise BuildError(f"{program} didn't arrive on A:\n" + "\n".join(errors))


def build(proj, name_arg, host, verbose):
    proj = Path(proj).resolve()
    tc, name, script, conf, lines, objs, binary, text = x86_project(proj, name_arg)
    work, out = proj / "work", proj / "build"
    if not (work / MACHINE).is_file():
        raise SetupError(f"no {work / MACHINE} -- tools/build.sh makes it")
    if "pristine" in work.parts:
        raise SetupError("refusing to touch pristine/")
    out.mkdir(exist_ok=True)
    log = out / f"{name}.LOG"
    log.write_text(f"p100session.py build {proj} --host {host}  ({time.strftime('%Y-%m-%d %H:%M:%S')})\n")
    try:
        if host == "cdos":
            errors = cdos_build(proj, name, conf, lines, objs, binary, text, log, verbose)
            if errors:
                raise BuildError("\n".join(errors))
            make_sys(out, x86_sys(conf))
        sys_files = x86_sys(conf)
        missing = [p for p in binary + sys_files if not (out / p).is_file()]
        if missing:
            raise BuildError("  no " + ", ".join(missing) + " in build/")
        # A sys project's drivers go on A: as .SYS (all of them), not as .CMD.
        programs = sys_files or [p for p in binary if p.endswith(".CMD")][:1]
        if programs:
            put_cmd(proj, name, programs, log, verbose)
    except BuildError as e:
        e.log = log
        raise
    return name, log


def smoke(work, verbose, machine="cadzilla86"):
    work = Path(work).resolve()
    log = work / "SMOKE.LOG"
    log.write_text(f"p100session.py smoke {work} --machine {machine}\n")
    payload = os.urandom(2048)
    with tempfile.TemporaryDirectory(dir=work, prefix="smoke-") as tmp:
        tmp = Path(tmp)
        (tmp / "SMOKE.BIN").write_bytes(payload)
        with WorkSession(work, log, verbose, machine) as s:
            s.cmd("DIR A:")
            out = s.cmd("DIR B:")
            for c in s.SMOKE_EXTRA:
                s.cmd(c)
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
    print(f"  smoke: {work} boots {machine}, both drives work, R/W round trip ok "
          f"(transcript {log.name})")


def exec_cmds(work, cmds, hostdir, verbose, machine="cadzilla86"):
    work = Path(work).resolve()
    log = work / "EXEC.LOG"
    log.write_text(f"p100session.py exec {work} --machine {machine}\n")
    with WorkSession(work, log, verbose, machine) as s:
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
    sm.add_argument("--machine", choices=RUN_MACHINES, default="cadzilla86",
                    help="the run machine to boot (default cadzilla86)")
    sm.add_argument("--verbose", action="store_true")
    ex = sub.add_parser("exec", help="boot a work/ machine and type CP/M-86 commands")
    ex.add_argument("work")
    ex.add_argument("commands", nargs="+")
    ex.add_argument("--hostdir", help="hb0's folder for R/W (default: the work dir)")
    ex.add_argument("--machine", choices=RUN_MACHINES, default="cadzilla86",
                    help="the run machine to boot (default cadzilla86)")
    ex.add_argument("--verbose", action="store_true")
    bd = sub.add_parser("build", help="the pascal100 side of an x86 project's build")
    bd.add_argument("project")
    bd.add_argument("--name", help="the program name (default: the one .SUB in src/)")
    bd.add_argument("--host", choices=HOSTS, default="dos",
                    help="where it was built: dos (DOSBox, already done) or cdos (here, on cdos86)")
    bd.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    try:
        if args.cmd == "smoke":
            smoke(args.work, args.verbose, args.machine)
        elif args.cmd == "exec":
            exec_cmds(args.work, args.commands, args.hostdir, args.verbose, args.machine)
        else:
            name, log = build(args.project, args.name, args.host, args.verbose)
            print(f"  {name}: built and on A: of {Path(args.project).resolve() / 'work'} "
                  f"(transcript build/{log.name})")
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        if args.cmd == "build":
            print(f"error: the pascal100 build of {args.project} failed:", file=sys.stderr)
        print(f"error: {e}" if args.cmd != "build" else str(e), file=sys.stderr)
        if getattr(e, "log", None):
            print(f"  transcript: {e.log}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
