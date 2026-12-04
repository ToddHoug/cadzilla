#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
"""Make tools/pascal100/pristine/CDOS816.DSK, the cdos86 build machine's hard disk.

    make_cdos86.py [<CPM86PR2.ZIP>] [--source-disk DSK] [--out DSK]

The disk is pascal100's examples/cdos8-16/cdos816.dsk (Concurrent DOS 8-16 4.1, at
pascal100 commit 8bd69fc) with every file of DRI's CPM86PR2.ZIP (RASM86 1.4, LINK86
2.02, LIB86 1.3, XREF86 1.1, LU86 1.3, ASM86 1.1, INDEXER 3.0 and READ.ME) on C:, the
x86 toolchain's --host cdos build drive, and without A:AUTO.BAT. That file starts the SPUZ
manager and the print manager at every boot (SPZ, PRINTMGR START 0 1 2), which a
build needs neither of; without it the machine boots in about 9.5 s, not 12.8. Why Concurrent DOS: those tools need CP/M-86 Plus BDOS
calls that the cadzilla86 machine's CP/M-86 1.1 lacks (tools/pascal100/README.md).

It works the way pascal100's tools/update-hostbridge-disk.py does, on copies in a
temporary folder:
  1. check the zip, the source disk and every extracted file against pinned SHA-256s;
  2. boot the pristine cdos86.toml on a copy of the source disk, R each file onto C:
     (binary), W each one back and compare it with the original; ERA A:AUTO.BAT;
  3. only if every file came back intact (and the session closed idle and unmounted),
     write the disk to --out, by default the pristine CDOS816.DSK, read-only.

The zip defaults to tools/dos86/upstream/CPM86PR2.ZIP. When it is left out,
tools/dos86/fetch_upstream.sh runs first, and downloads the zip (inside the
Unofficial CP/M Web Site's tools86.zip) if the cache lacks it.
--source-disk defaults to ~/Projects/Open_Source/pascal100/examples/cdos8-16/cdos816.dsk.
Re-running it rebuilds the same image from the same inputs (the CDOS directory has no
time stamps on these drives).

Exit status: 0 written, 1 a check failed, 2 couldn't run.
"""
import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from p100session import CdosSession, SetupError  # noqa: E402

PRISTINE = SCRIPTS.parent / "pristine"
DOS86 = SCRIPTS.parent.parent / "dos86"
DEFAULT_ZIP = DOS86 / "upstream" / "CPM86PR2.ZIP"
DEFAULT_SOURCE = (Path.home() / "Projects" / "Open_Source" / "pascal100" / "examples"
                  / "cdos8-16" / "cdos816.dsk")

ZIP_SHA = "9afc67da8ad55c76f9b9abdfa07add13a345eb4c2cedd0b9007c70fe451bfece"
SOURCE_SHA = "6657a3c65fdc01c7728631ae3526559ce359bb415c87c88d934317b03f81eb77"
FILES = {
    "RASM86.CMD": "f804b187e87025e322c010b4b1a652f700ad71a0b6e61010a1f29216ac04d8be",
    "LINK86.CMD": "ce751ad09c09db8a835372d2de658c15d361e87051766883e8a3a7c2299d1166",
    "LIB86.CMD": "f000150df1155ff89f70fe1e32653ccfd8b64b7af716e093e82559a6b00220b0",
    "XREF86.CMD": "663e8b41dc16d9ce1787213b32734af48cecddc45394b936a9133414dcd61fd7",
    "LU.CMD": "37c113c7bc325c928d8c9aa076dafbe5a46c6ecf7bfa7c7dea7a0ce0a0db2c39",
    "ASM86.CMD": "81d433825956d150b6a6bca1b3e2284dde5f81f66c78ad57c942a8920473541c",
    "INDEXER.CMD": "a86e3a209b5ce5733ad7ce58e40c5e2a625efb5cb157a700a1439bf913c07dfc",
    "READ.ME": "fe36b5000488c8adb7ab57116cecc7bb8defa209f149c515e4d31551b8102fc0",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(path, want, what):
    got = sha(path)
    if got != want:
        raise SetupError(f"{what} {path}: SHA-256 {got}, expected {want}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("zip", nargs="?",
                    help="DRI's CPM86PR2.ZIP (default: tools/dos86/upstream/CPM86PR2.ZIP, "
                         "fetched by tools/dos86/fetch_upstream.sh)")
    ap.add_argument("--source-disk", default=str(DEFAULT_SOURCE),
                    help="pascal100's examples/cdos8-16/cdos816.dsk")
    ap.add_argument("--out", default=str(PRISTINE / "CDOS816.DSK"))
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if args.zip is None:
        r = subprocess.run([str(DOS86 / "fetch_upstream.sh")], cwd=DOS86)
        if r.returncode != 0:
            print("error: tools/dos86/fetch_upstream.sh failed", file=sys.stderr)
            return 2
        args.zip = str(DEFAULT_ZIP)
    try:
        check(args.zip, ZIP_SHA, "the zip")
        check(args.source_disk, SOURCE_SHA, "the source disk")
        with tempfile.TemporaryDirectory(prefix="make_cdos86-") as tmp:
            tmp = Path(tmp)
            put, back, mach = tmp / "put", tmp / "back", tmp / "machine"
            for d in (put, back, mach):
                d.mkdir()
            with zipfile.ZipFile(args.zip) as z:
                names = sorted(n for n in z.namelist() if not n.endswith("/"))
                if sorted(n.upper() for n in names) != sorted(FILES):
                    raise SetupError(f"the zip holds {names}, expected {sorted(FILES)}")
                for n in names:
                    (put / n.upper()).write_bytes(z.read(n))
            for name, want in FILES.items():
                check(put / name, want, "extracted")
            shutil.copy(PRISTINE / "cdos86.toml", mach / "cdos86.toml")
            disk = mach / "CDOS816.DSK"
            shutil.copy(args.source_disk, disk)
            os.chmod(disk, 0o644)

            log = tmp / "MAKE.LOG"
            s = CdosSession(mach / "cdos86.toml", log, args.verbose)
            try:
                s.boot()
                s.drive("C")
                s.cmd("DIR")
                s.hostdir(put)
                for name in FILES:
                    s.cmd(f"R {name} {name} B", 300)
                s.cmd("DIR")
                s.hostdir(back)
                for name in FILES:
                    s.cmd(f"W {name} {name} B", 300)
                s.drive("A")
                s.cmd("SET AUTO.BAT [RW]")
                s.cmd("ERA AUTO.BAT")
                if "File not found" not in s.cmd("DIR AUTO.BAT"):
                    raise SetupError("A:AUTO.BAT is still there after ERA")
            finally:
                s.close()
            bad = []
            for name in FILES:
                orig = (put / name).read_bytes()
                got = (back / name).read_bytes() if (back / name).exists() else b""
                # W writes whole 128-byte records: the tail past the file is padding.
                if got[:len(orig)] != orig or len(got) - len(orig) >= 128 \
                        or any(b not in (0, 0x1A) for b in got[len(orig):]):
                    bad.append(name)
            if bad:
                kept = Path(tempfile.mkdtemp(prefix="make_cdos86-failed-"))
                shutil.copytree(tmp, kept, dirs_exist_ok=True)
                print(f"error: these didn't come back intact: {' '.join(bad)} "
                      f"(kept in {kept})", file=sys.stderr)
                return 1
            if out.exists():
                os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
            shutil.copy(disk, out)
            os.chmod(out, 0o444)
        print(f"  {out}: cdos816.dsk + {len(FILES)} files of CPM86PR2.ZIP on C:, "
              f"all round-tripped, no A:AUTO.BAT (SHA-256 {sha(out)})")
        return 0
    except SetupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
