#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make tools/pascal100/pristine/CDOS1FD.DSK, Concurrent DOS 8-16 on an 8" floppy for a Disk 1.

    make_cdos1fd.py [--host cdos|dos] [--source-disk DSK] [--out DSK] [--keep] [--verbose]

The cadzilla286cd run machine (pristine/cadzilla286cd.toml: CPU 286, Disk 1, Interfacer 4,
System Support 1, CADzilla, host bridge, 1 MB) boots CompuPro Concurrent DOS 8-16 4.1 from
this floppy through the Disk 1 boot ROM. The only Concurrent DOS there was is the cdos86
build machine's Q540 hard disk, which boots through a Disk 1A and a DISK 3. This script
builds a system for the Disk 1 machine from that disk's own XIOS 4.1D kit (D:) and GENCCPM,
and writes it to a floppy behind a boot loader of ours (tools/pascal100/cdos1fd/CDOS1LDR.A86).

What it does, on copies in a temporary folder:
  1. check pinned SHA-256s: pristine/CDOS816.DSK, pristine/EMPTY.DSK, and each kit file it
     changes, as W reads it off D:;
  2. boot a copy of the cdos86 build machine; W the whole kit off D: and FLOPPY_FILES off A:;
  3. change the kit for this machine (KIT_PATCHES: 8" floppies only, as A:-D:; no DISK 3,
     PC Video or SPUZ; one console, on Interfacer 4 user 7; the Disk 1 named as such);
  4. build XIOS.CON, by --host:
       cdos (the default): R the changed files onto D: and SUBMIT XIOS there: the kit's own
            27 RASM86 1.2 runs and LINK86, as CompuPro built it. RASM86 1.2 is slow under
            Concurrent DOS on pascal100 (TICK.A86, 386 lines, takes 49 s): SUBMIT XIOS
            takes about 35 minutes, the whole run about 42.
       dos: the same .SUB lines with DRI's DOS RASM86 1.4a + LINKCMD 2.02 in DOSBox
            (tools/dos86/dosrun.py), about 15 s; the whole run about 5 minutes. RASM86 1.4
            knows the 186/286 and 8087 instructions that 1.2 needed code macros and an
            include for, so three more changes (TOOL_PATCHES) are needed, and the XIOS is
            not byte-identical to 1.2's: the unchanged kit linked this way is the size of
            D:'s XIOS.CON, but its code moves by a few bytes. For trying things; the
            pristine floppy is a cdos build;
     then R XIOS.CON onto D: and run GENCCPM <XIOS.IN there ("gensys" at its menu): CCPM.SYS;
  5. assemble and link the loader (cdos: RASM86 1.4 + LINK86 2.02 on C:; dos: in DOSBox);
  6. on the host, make the floppy from pristine/EMPTY.DSK: the loader's code on track 0,
     then CCPM.SYS and FLOPPY_FILES (the commands with the SYS attribute, so they run from
     any drive);
  7. boot it on a copy of pristine/cadzilla286cd.toml (B: a copy of pristine/CPM86SYS.DSK)
     to 0A>, check the XIOS sign-on, SDIR, DIR B:, and both images (check_dsk86.py);
  8. only then write --out (by default the pristine CDOS1FD.DSK), read-only.

Two runs of one host give the same image (checked for --host dos). Pristine CDOS1FD.DSK is
the --host cdos build of 2026-12-03, SHA-256 08552ab1...674dbc1.

--keep keeps the temporary folder: MAKE.LOG (the build machine's transcript), VERIFY.LOG
(the boot), kit/ (D: as W read it, then changed), back/ (what came off the machine), and
the floppy. Exit status: 0 written, 1 a check failed, 2 couldn't run.
"""
import argparse
import hashlib
import os
import re
import shutil
import stat
import string
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from p100session import CdosSession, Cpu286CdSession, SetupError  # noqa: E402
from cpmsession import BuildError  # noqa: E402

PASCAL100 = SCRIPTS.parent
PRISTINE = PASCAL100 / "pristine"
LOADER_SRC = PASCAL100 / "cdos1fd" / "CDOS1LDR.A86"
sys.path.insert(0, str(PASCAL100.parent / "dos86"))

SOURCE_SHA = "97e735e2626e531d37988ea996d4bb97d21abba58daab2db942291e32d898096"  # CDOS816.DSK
EMPTY_SHA = "884db7f34408d2157f96ac629acde483f2bc14bb534777c8b5eeefadbcb00e16"   # EMPTY.DSK
KIT_FILES = 75                                    # on D: (SDIR: "Files Found = 75")

# The kit files on D: that change, with their SHA-256 as W reads them (whole 128-byte
# records, ^Z after the text).
KIT_SHA = {
    "GLOBAL.EQU": "0f555f055f298caf44970aef7c9edf82050e29b68c6ec750a58249c214550e45",
    "HEADENTR.A86": "b934796847e7bd098422096e5dcb90f86e260ae32ca7afc0b8d724ed7ed00602",
    "FD.A86": "d1535ce1d198ef5144877c69d845ac90cefdb100f66d1a85f9947a23a4de9440",
    # --host dos only:
    "DENTRY.A86": "3c691c462ff8a4a19fd1f50f6a5486e16852acb615ea79073f0bc75d823388ca",
    "8087DEF.A86": "25469913f5b1869bf19b26ad7fd9786da09973b30bfb3e53cd2d8ae5aa6ae9c6",
    "XIOS.INP": "7b8b3292381d11845ec011f0cc6fbf617388ee6414bc2ba31d24aa09b3382d77",
    "XIOS.SUB": "9abcbe716a03e8a126a2d0841bf3933f6fd959e92433c7ef559355866acbac08",
}

# (file, regex, replacement): each regex must match exactly once (re.M, on the text with
# LF line ends). Why each:
KIT_PATCHES = [
    # 8" floppies only: four 8" drives A:-D: (DPBS.TBL, "if not HARD"), no 5.25" ones. The
    # Disk 1 runs 8" drives only.
    ("GLOBAL.EQU", r"^(FLOPPY5\tEQU\t)TRUE", r"\1FALSE"),
    # No DISK 3 (so HARD is FALSE: the floppies are A:-D:, not I:-L:).
    ("GLOBAL.EQU", r"^(DISK3\tEQU\t)TRUE", r"\1FALSE"),
    # One physical console with one virtual console: console 0, a serial terminal.
    ("GLOBAL.EQU", r"^(NPCONS\tEQU\t)4", r"\g<1>1"),
    ("GLOBAL.EQU", r"^(NV0\tEQU\t)4", r"\g<1>1"),
    ("GLOBAL.EQU", r"^(NV1\tEQU\t)1", r"\g<1>0"),
    ("GLOBAL.EQU", r"^(NV2\tEQU\t)1", r"\g<1>0"),
    ("GLOBAL.EQU", r"^(NV3\tEQU\t)1", r"\g<1>0"),
    # Printers 0 and 1 (users 4 and 5); printer 2 was the Interfacer 3's user 8.
    ("GLOBAL.EQU", r"^(NLST\tEQU\t)3", r"\g<1>2"),
    # One auxiliary device (user 6).
    ("GLOBAL.EQU", r"^(NAUX\tEQU\t)3", r"\g<1>1"),
    # No PC Video: console 0 is not the PC board.
    ("GLOBAL.EQU", r"^(PCBRD\t\tEQU\t)TRUE", r"\1FALSE"),
    ("GLOBAL.EQU", r"^(COLOR_PC\tEQU\t)1", r"\g<1>0"),
    # No SPUZ.
    ("GLOBAL.EQU", r"^(SPUZ_HERE\tEQU\t)TRUE", r"\1FALSE"),
    # The floppy controller is a Disk 1 (FD.A86 below).
    ("GLOBAL.EQU", r"^(FLPYORDR EQU\t0\t.*\n)",
     r"\1;CADzilla: the floppy controller is a Disk 1 (FD.A86, FDC_INIT)\n"
     r"DISK1FDC EQU\tTRUE\t\t;True if the controller is a Disk 1, not a Disk 1A\n"),
    # Console 0 = usart 8 = Interfacer 4 user 7 (was usart 0, the System Support's serial
    # port, under the PC Video). The rest of the table is unused with one console.
    ("HEADENTR.A86", r"^(CONTABLE\tDB\t)0,8,", r"\g<1>8,0,"),
    # No printer 2 (usart 9 = Interfacer 3 user 8).
    ("HEADENTR.A86", r"^(LSTABLE\t\tDB\t5,6,)9,", r"\g<1>0,"),
    # Console 0 is a plain serial terminal: VANILLA (no status line, no cursor reads; the
    # table the cdos86 machine's tty consoles use), not ANSI.
    ("HEADENTR.A86", r"^(TERMDEF\tDW\tOffset )ANSIDEF", r"\1GENERIC"),
    # FDC_INIT tells a Disk 1 from a Disk 1A by waiting for status bit 0 to read 0, and a
    # Disk 1 is the board where it never does. pascal100's Disk 1 reads bits 0-6 as 0 (its
    # manual calls them "not significant"), so the test finds a Disk 1A. With DISK1FDC the
    # XIOS takes it as a Disk 1: it signs on so and doesn't write the Disk 1A's Drive Select
    # Register (C0, which a Disk 1 doesn't decode). Nothing else in FD.A86 depends on it:
    # drive ready comes from the 765 (Sense Drive Status), and the 8" data rate is the
    # Disk 1's own.
    ("FD.A86", r"^(\tMOV\tCX,0FFFFh\t\t;Determine controller type\n)",
     r"   if DISK1FDC\t\t\t;CADzilla: a Disk 1, whatever bit 0 reads\n"
     r"\tMOV\tCONTYPE,DC1\n\tMOV\tBX,Offset FLPD1\n\tJMP\tFD_SIGNON\n   endif\n\1"),
]

# --host dos: what RASM86 1.4a and LINKCMD 2.02 need of a kit written for RASM86 1.2.
TOOL_PATCHES = [
    # 1.4 has INSB, OUTSB and INSW as 186 instructions and refuses them without a 186
    # switch; DENTRY's code macros for them (the same bytes) get names of their own.
    ("DENTRY.A86", r"^(CodeMacro\t)INSB$", r"\1XINSB"),
    ("DENTRY.A86", r"^(CodeMacro\t)OUTSB$", r"\1XOUTSB"),
    ("DENTRY.A86", r"^(CodeMacro\t)INSW$", r"\1XINSW"),
    ("DENTRY.A86", r"^(\tREP\t)INSB\b", r"\1XINSB"),
    ("DENTRY.A86", r"^(\tREP\t)OUTSB\b", r"\1XOUTSB"),
    ("DENTRY.A86", r"^(\tREP\t)INSW\b", r"\1XINSW"),
    # 1.4 has the 8087 instructions built in, and ST..ST7 are its register names: the
    # include's equates for them go, and HARD8087 asks for real 8087 code.
    ("8087DEF.A86", r"^st\tequ\t0\n(st[0-7]\tequ\t[0-7]\n){8}", r"HARD8087\n"),
    # ... and LINK86 2.02 links it as such, not with the 8087.SIM emulator library.
    ("XIOS.INP", r"^xios\.con = headentr", r"xios.con[hard8087] = headentr"),
]

# Files from the Q540's A: that go on the floppy as commands (SYS attribute). The rest of A:
# needs the hard disk (DISK3, PARK3, SYSGEN's loaders), the PC Video (WINDOW, WMENU, PCMODE
# tools), the SPUZ (SPZ, SW!*, 8080 .COMs) or the print manager. HELP.HLP is a data file
# (HELP reads it from the current drive).
FLOPPY_FILES = [
    "DIR.CMD", "SDIR.CMD", "TYPE.CMD", "ERA.CMD", "ERAQ.CMD", "REN.EXE", "PIP.CMD",
    "STAT.CMD", "SET.CMD", "SHOW.CMD", "SUBMIT.CMD", "BATCH.CMD", "DATE.CMD", "TIME.EXE",
    "CHSET.CMD", "SETMEM.CMD", "STOP.CMD", "SYSTAT.CMD", "ED.CMD", "DDT86.CMD", "GENCMD.CMD",
    "ASM86.CMD", "FORMAT.CMD", "DISKCOPY.CMD", "FCOPY.CMD", "R.CMD", "W.CMD", "HDIR.CMD",
    "HELP.CMD", "HELP.HLP",
]
DATA_FILES = {"HELP.HLP"}

# The floppy: tools/pascal100/scripts/check_dsk86.py's layout.
TRACK0 = 26 * 128
SECTOR = 1024
XLT = (0, 3, 6, 1, 4, 7, 2, 5)
DSM = 299
DIR_ENTRIES = 128


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(path, want, what):
    got = sha(Path(path).read_bytes())
    if got != want:
        raise SetupError(f"{what} {path}: SHA-256 {got}, expected {want}")


def patch_file(path, patches):
    """Apply the patches for path.name to the file: its text up to the first ^Z, changed,
    then ^Z to the end of its last record (RASM86 needs an INCLUDE file to end in one).
    latin-1 keeps FD.A86's WordStar high-bit bytes as they are."""
    text = path.read_bytes().split(b"\x1a", 1)[0].decode("latin-1").replace("\r\n", "\n")
    for f, pattern, repl in patches:
        if f != path.name:
            continue
        text, n = re.subn(pattern, repl, text, flags=re.M)
        if n != 1:
            raise SetupError(f"{path.name}: {pattern!r} matched {n} times, not once")
    body = text.replace("\n", "\r\n").encode("latin-1") + b"\x1a"
    path.write_bytes(body + b"\x1a" * (-len(body) % 128))


def wait_prompt(s, prompt, timeout_s, step, quiet_ms=5000):
    """Concurrent DOS never idles, and a SUBMIT shows the prompt before each of its lines:
    wait until the output ends with the prompt and nothing more comes for quiet_ms. Each
    chunk goes to the transcript as it comes."""
    out = ""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        more, _ = s.run(quiet_ms)
        if more:
            s._note(step, more)
        out += more
        if not more and out.rstrip().endswith(prompt):
            return out
    raise BuildError(f"{step}: no quiet {prompt} after {timeout_s} s; the end was: "
                     f"{out[-300:]!r} (MAKE.LOG has it all)")


def sub_lines(kit):
    """XIOS.SUB's RASM86 lines, as typed ($$ is SUBMIT's $)."""
    text = (kit / "XIOS.SUB").read_bytes().split(b"\x1a", 1)[0].decode("ascii")
    return [ln.strip().replace("$$", "$") for ln in text.splitlines()
            if ln.strip().lower().startswith("rasm86")]


def dos_xios(tmp, kit):
    """--host dos: the kit's RASM86 lines and its link in DOSBox -> XIOS.CON."""
    from dosrun import run as dosrun
    build = tmp / "dosxios"
    shutil.copytree(kit, build)
    for name in {f for f, _, _ in TOOL_PATCHES}:
        patch_file(build / name, TOOL_PATCHES)
    lines = sub_lines(build)
    out = dosrun(build, [*lines, "LINKCMD XIOS[I]"], 300)
    (tmp / "DOSXIOS.OUT").write_text(out)
    errs = [ln for ln in out.splitlines()
            if re.search(r"\*\* ERROR|Number of errors:\s*[1-9]|NO FILE|MULTIPLE DEFINITION"
                         r"|Undefined", ln)]
    objs = sorted(build.glob("*.OBJ"))
    if errs or len(objs) != len(lines) or any(p.stat().st_size == 0 for p in objs) \
            or not (build / "XIOS.CON").is_file():
        raise BuildError("the DOSBox XIOS build failed (DOSXIOS.OUT):\n" + "\n".join(errs))
    return build / "XIOS.CON"


def dos_loader(tmp):
    from dosrun import run as dosrun
    d = tmp / "dosldr"
    d.mkdir()
    shutil.copy(LOADER_SRC, d / LOADER_SRC.name)
    out = dosrun(d, ["RASM86 CDOS1LDR", "LINKCMD CDOS1LDR"], 120)
    if not re.search(r"Number of errors:\s*0\b", out) or re.search(r"NO FILE|Undefined", out):
        raise BuildError("CDOS1LDR in DOSBox:\n" + out)
    return d / "CDOS1LDR.CMD"


def cdos_build(tmp, source, host, verbose):
    """The cdos86 session: the kit off D:, XIOS.CON (here or in DOSBox), GENCCPM, the
    loader (cdos host), FLOPPY_FILES off A:. Returns back/, with CCPM.SYS and the rest."""
    mach, kit, back = tmp / "build", tmp / "kit", tmp / "back"
    for d in (mach, kit, back):
        d.mkdir()
    shutil.copy(PRISTINE / "cdos86.toml", mach / "cdos86.toml")
    shutil.copy(source, mach / "CDOS816.DSK")
    os.chmod(mach / "CDOS816.DSK", 0o644)
    s = CdosSession(mach / "cdos86.toml", tmp / "MAKE.LOG", verbose)
    try:
        s.boot()
        s.drive("D")
        s.hostdir(kit)
        for c in string.digits + string.ascii_uppercase:
            s.cmd(f"W {c}*.* B", 300)            # W's wildcard takes 64 files at most
        got = sorted(p.name for p in kit.iterdir())
        if len(got) != KIT_FILES:
            raise BuildError(f"W got {len(got)} files off D:, not {KIT_FILES}: {got}")
        for name, want in KIT_SHA.items():
            check(kit / name, want, "the kit file")
            shutil.copy(kit / name, back / (name + ".ORIG"))
        for name in {f for f, _, _ in KIT_PATCHES}:
            patch_file(kit / name, KIT_PATCHES)
        if host == "dos":
            shutil.copy(dos_xios(tmp, kit), back / "XIOS.CON")
            s.hostdir(back)
            s.cmd("R XIOS.CON XIOS.CON B", 120)
        else:
            s.hostdir(kit)
            for name in {f for f, _, _ in KIT_PATCHES}:
                s.cmd(f"R {name} {name} B")
            s.cmd("ERA *.OBJ")
            s.run(1000, input="SUBMIT XIOS\r")
            wait_prompt(s, "0D>", 5400, "SUBMIT XIOS")    # about 35 minutes
            s.hostdir(back)
            for c in string.ascii_uppercase:      # the .OBJs: 27 of them, none empty
                s.cmd(f"W {c}*.OBJ B", 120)
            objs = sorted(back.glob("*.OBJ"))
            empty = [p.name for p in objs if p.stat().st_size == 0]
            if len(objs) != len(sub_lines(kit)) or empty:
                raise BuildError(f"SUBMIT XIOS made {len(objs)} .OBJs, empty: {empty or 'none'}")
            failed = [ln for _, out in s.transcript for ln in out.splitlines()
                      if re.search(r"(?i)number of errors:\s*[1-9]|\*\* ERROR|DISK READ ERROR"
                                   r"|undefined|no file", ln)]
            if failed:
                raise BuildError("SUBMIT XIOS failed:\n" + "\n".join(failed))
            s.cmd("W XIOS.CON XIOS.CON B", 120)
        # GENCCPM reads XIOS.IN up to its menu; "gensys" builds the system.
        out, stopped = s.run(300000, input="GENCCPM <XIOS.IN\r", until="Changes?")
        s._note("GENCCPM <XIOS.IN", out)
        if stopped != "match":
            raise BuildError("GENCCPM never got to 'Changes?'")
        out, stopped = s.run(600000, input="gensys\r", until="0D>")
        s._note("gensys", out)
        if stopped != "match" or "End of OS at" not in out:
            raise BuildError("GENCCPM's gensys didn't finish:\n" + out[-800:])
        s.hostdir(back)
        s.cmd("W CCPM.SYS CCPM.SYS B", 300)
        if host == "cdos":                        # the loader, on C:
            s.drive("C")
            s.cmd("ERA CDOS1LDR.*")
            s.hostdir(LOADER_SRC.parent)
            s.cmd(f"R {LOADER_SRC.name}")
            out = s.cmd("RASM86 CDOS1LDR", 300)
            if not re.search(r"Number of errors:\s*0\b", out):
                raise BuildError("RASM86 CDOS1LDR failed:\n" + out)
            out = s.cmd("LINK86 CDOS1LDR", 300)
            if re.search(r"(?i)no file|undefined", out):
                raise BuildError("LINK86 CDOS1LDR failed:\n" + out)
            s.hostdir(back)
            s.cmd("W CDOS1LDR.CMD CDOS1LDR.CMD B")
            s.cmd("W CDOS1LDR.LST CDOS1LDR.LST T")
        s.drive("A")
        s.hostdir(back)
        for name in FLOPPY_FILES:
            s.cmd(f"W {name} {name} B", 120)
    finally:
        s.close()
    if host == "dos":
        shutil.copy(dos_loader(tmp), back / "CDOS1LDR.CMD")
    missing = [n for n in ["CCPM.SYS", "XIOS.CON", "CDOS1LDR.CMD", *FLOPPY_FILES]
               if not (back / n).is_file()]
    if missing:
        raise BuildError("these didn't come back from the build machine: " + " ".join(missing))
    return back


def loader_image(cmd):
    """The code group of CDOS1LDR.CMD: what goes on track 0."""
    if cmd[0] != 1:
        raise BuildError("CDOS1LDR.CMD: group 1 is not code")
    n = int.from_bytes(cmd[1:3], "little") * 16
    img = cmd[128:128 + n]
    if len(img) != n or n > TRACK0:
        raise BuildError(f"CDOS1LDR.CMD: code group of {n} bytes; track 0 holds {TRACK0}")
    return img


def phys(track, sector):
    """Byte offset of 1K physical sector `sector` (0-7) of `track` (1-76)."""
    return TRACK0 + (track - 1) * 8 * SECTOR + sector * SECTOR


def make_floppy(empty, loader, files):
    """EMPTY.DSK + the loader on track 0 + files [(name, bytes, sys)] in the directory, in
    that order, each in consecutive 2K blocks from block 2 (blocks 0-1 are the directory)."""
    d = bytearray(empty)
    d[0:TRACK0] = loader.ljust(TRACK0, b"\xe5")
    block, slot = 2, 0
    for name, body, sysattr in files:
        base, _, ext = name.partition(".")
        fcb = bytearray(base.ljust(8).encode() + ext.ljust(3).encode())
        if sysattr:
            fcb[9] |= 0x80                      # t2': SYS
        recs = (len(body) + 127) // 128
        body = body.ljust(recs * 128, b"\x1a")
        nblk = (len(body) + 2047) // 2048
        blocks = list(range(block, block + nblk))
        block += nblk
        if block - 1 > DSM:
            raise BuildError("the files don't fit on the floppy")
        for i, b in enumerate(blocks):
            chunk = body[i * 2048:(i + 1) * 2048].ljust(2048, b"\x1a")
            for k in range(2):
                ls = 2 * b + k
                off = phys(2 + ls // 8, XLT[ls % 8])
                d[off:off + SECTOR] = chunk[k * SECTOR:(k + 1) * SECTOR]
        for ext_n in range(max(1, (nblk + 7) // 8)):   # 16K (8 blocks) a directory entry
            if slot >= DIR_ENTRIES:
                raise BuildError("the floppy's directory is full")
            bl = blocks[ext_n * 8:(ext_n + 1) * 8]
            rc = min(128, recs - ext_n * 128)
            e = bytes([0]) + bytes(fcb) + bytes([ext_n % 32, 0, ext_n // 32, rc])
            e += b"".join(x.to_bytes(2, "little") for x in bl).ljust(16, b"\0")
            off = phys(2, XLT[slot // 32]) + (slot % 32) * 32
            d[off:off + 32] = e
            slot += 1
    return bytes(d), block - 2


def verify(tmp, image, verbose):
    """Boot the floppy on cadzilla286cd to 0A>; SDIR A:, DIR B: (a CP/M-86 1.1 disk)."""
    mach = tmp / "verify"
    mach.mkdir()
    shutil.copy(PRISTINE / "cadzilla286cd.toml", mach / "cadzilla286cd.toml")
    (mach / "CDOS1FD.DSK").write_bytes(image)
    shutil.copy(PRISTINE / "CPM86SYS.DSK", mach / "CPM86SYS.DSK")
    for f in mach.glob("*.DSK"):
        os.chmod(f, 0o644)
    s = Cpu286CdSession(mach / "cadzilla286cd.toml", tmp / "VERIFY.LOG", verbose)
    try:
        boot = s.boot()
        for want in ("CompuPro XIOS Ver 4.1D", "Disk 1 Controller present",
                     "A: B:", "Total Memory: 1 Megabyte"):
            if want not in boot:
                raise BuildError(f"the sign-on lacks {want!r}:\n{boot}")
        out = s.cmd("SDIR")
        for name in ("CCPM", "PIP", "HDIR", "HELP"):
            if name not in out:
                raise BuildError(f"SDIR A: doesn't show {name}:\n" + out)
        out = s.cmd("DIR B:")
        if "GENCMD" not in out:
            raise BuildError("DIR B: (CPM86SYS.DSK) failed:\n" + out)
    finally:
        s.close()
    r = subprocess.run([sys.executable, str(SCRIPTS / "check_dsk86.py"),
                        *map(str, sorted(mach.glob("*.DSK")))], capture_output=True, text=True)
    if r.returncode != 0:
        raise BuildError("check_dsk86.py after the boot:\n" + r.stdout + r.stderr)
    if (mach / "CDOS1FD.DSK").read_bytes() != image:
        raise BuildError("the verify boot changed CDOS1FD.DSK")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--host", choices=("cdos", "dos"), default="cdos",
                    help="where XIOS.CON is assembled and linked (default cdos)")
    ap.add_argument("--source-disk", default=str(PRISTINE / "CDOS816.DSK"),
                    help="the cdos86 build machine's hard disk (pristine/CDOS816.DSK)")
    ap.add_argument("--out", default=str(PRISTINE / "CDOS1FD.DSK"))
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    tmp = Path(tempfile.mkdtemp(prefix="make_cdos1fd-"))
    ok = False
    try:
        check(args.source_disk, SOURCE_SHA, "the source disk")
        check(PRISTINE / "EMPTY.DSK", EMPTY_SHA, "the blank disk")
        t0 = time.monotonic()
        back = cdos_build(tmp, Path(args.source_disk), args.host, args.verbose)
        loader = loader_image((back / "CDOS1LDR.CMD").read_bytes())
        files = [("CCPM.SYS", (back / "CCPM.SYS").read_bytes(), True)]
        files += [(n, (back / n).read_bytes(), n not in DATA_FILES) for n in FLOPPY_FILES]
        image, used = make_floppy((PRISTINE / "EMPTY.DSK").read_bytes(), loader, files)
        (tmp / "CDOS1FD.DSK").write_bytes(image)
        verify(tmp, image, args.verbose)
        if out.exists():
            os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
        out.write_bytes(image)
        os.chmod(out, 0o444)
        ok = True
        print(f"  {out}: Concurrent DOS 8-16 4.1 for the Disk 1 (--host {args.host}; "
              f"CCPM.SYS {len(files[0][1])} bytes, loader {len(loader)} bytes, {len(files)} "
              f"files, {used * 2}K of 600K), booted to 0A> (SHA-256 {sha(image)}; "
              f"{time.monotonic() - t0:.0f} s)")
        return 0
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    finally:
        if args.keep or not ok:
            print(f"  the temporary folder: {tmp}", file=sys.stderr)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
