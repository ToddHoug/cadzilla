---
name: cadzilla-demo-disk
description: Gathers every CADzilla program -- the drawing demos and examples from all the software projects (firstdraw, drawdemo, gfxdemo, testpat, czbasic and its .BAS demos, the ddcz GSX drivers with the GSX-80 runtime, z88demo, cgfxdemo, cgsxdemo, dxfview and its drawings), but not the hello examples or the libraries' link checks -- onto one bootable 8MB CP/M 2.2 disk image, demodisk/CADZILLA.DSK, with a machine that boots it (Z80 by default, 1024x768), by running tools/demodisk.py, which first rebuilds any project whose program is missing or out of date. The image is gitignored and made again from scratch every run. Use this whenever the user wants a demo disk, a debug disk, all the programs on one disk, to show off or try every program, to refresh/regather/rebuild the demo disk, or to boot or run something from it. It also covers the GSX demo disk, demodisk/GSXDEMO.DSK, made by tools/gsxdemodisk.py: a bootable disk with the GSX software from GSX80.DSK (GSXTEST, DEMOGRAF, DR Graph), the ddcz drivers, ASSIGN.SYS and the GENGRAF'd GSX clients, on an 8080 machine -- use it whenever the user wants a GSX disk, a disk to run DR Graph or the GSX driver on (in altairsim or on the real Altair). It also covers the x86 demo disk, demodisk/CADZ86.DSK, made by tools/demodisk86.py: the CP/M-86 system disk plus every software/x86 program (DEMO86, AUTODM86, CZPTST86, ROCKFL86, CZDIAG86), with pascal100 machines for the 8086, 80286 and 8088 -- use it whenever the user wants an x86, CP/M-86 or 16-bit demo disk, or to run the x86 programs together. To build or debug one project on its own work/ disk, use that project's cadzilla-build-* skill instead.
---

# The CADzilla demo disk

`tools/demodisk.py` puts every CADzilla program on one bootable 8MB CP/M
disk, so they can all be run, shown or debugged from one machine. It writes
`demodisk/` at the top of the repo. The directory is gitignored, and the disk
is made again from scratch on every run, so it is never edited by hand.

| File | What |
|---|---|
| `CADZILLA.DSK` | pristine's 62K CP/M 2.2 system disk (DDT, PIP, STAT, the assemblers, R/W), plus every program and a `README.TXT` listing them |
| `cadzilla.toml` | the machine that boots it: drive 0 alone, 1024x768, the `--cpu` CPU (Z80 by default), flat out |
| `cadzilla-real.toml` | the same at 2 MHz, drawing at the board's real speed: for watching the demos |
| `CADZILLA.LOG` | the CP/M session that made the disk |

## What goes on it

The script finds this itself; nothing needs to be listed by hand when a
project is added.
- **Included:** every `software/<toolchain>/<name>/` with a `machine.toml`.
  It brings:
  - its `build/*.COM` and `*.PRL`;
  - what its `cpmbuild.conf` `put`s (dxfview's `dxf/`);
  - its `EXTRAS` in the script (czbasic's `.BAS` demos, ddcz's `ASSIGN.SYS`).
- **Left off:**
  - the hello examples (`*hello`);
  - the libraries (czgfx, cz88gfx), which have no `machine.toml`, so their
    link-check programs too;
  - a project the machine can't run, with a warning: its `cpu0` (a Z80 or
    8085 machine also runs 8080 code) or its cad0 `mode` (the disk's machine
    is 1024x768).
- **GSX:**
  - With ddcz come `GSX.SYS`, `GENGRAF.COM`, `GSXTEST.COM` and
    `DEMOGRAF.COM`, PIP'd from the tracked GSX disk
    `tools/altairsim/pristine/GSX80.DSK`, mounted as B: during the session
    (`install_gsx.py`). No download is needed.
  - The GSX clients (`GSX_CLIENTS`: cgsxdemo) are `GENGRAF`'d on the disk.

A new program needing more than its `.COM` on the disk gets an `EXTRAS`
entry. A new GSX client gets a `GSX_CLIENTS` entry. A `DESCRIBE` line gives
it a description in `README.TXT`.

## Make it

1. **Check nothing has the disks loaded.** The script may rebuild projects,
   which writes their `work/` disks, and it replaces `demodisk/CADZILLA.DSK`.
   Run `monitor {command: "SHOW MOUNTS"}`. If a project's `work/` or
   `demodisk/` is mounted, close that session out first (below).
2. Run:

   ```bash
   tools/demodisk.py              # rebuild only what's out of date
   tools/demodisk.py --build      # rebuild every project first
   tools/demodisk.py --cpu 8080   # an 8080 machine (Z80 programs left off)
   ```

   - A project is rebuilt with `tools/build.sh` if `build/` has no program,
     or a file in its `src/` or `include/` is newer than it.
   - The whole run takes about two minutes with six rebuilds, and seconds
     without.
   - `--verbose` echoes the CP/M session.
3. Read what it prints:
   - each project and the files it put on the disk;
   - any **warnings**, about a project left off or a missing GSX cache.
     Pass these on to the user.
   - Exit 0 means the disk was made and its sectors checked.
   - Exit 1 means a build or the CP/M session failed. The error lines
     follow; the session is in `demodisk/CADZILLA.LOG`, a project build's
     in its `build/<NAME>.LOG`. The old disk is kept: the new one is made in
     `demodisk/.build/` and moved into place only when it is good.
   - Exit 2 is a setup error.

## Boot it

A person runs:

```
cd demodisk && altairsim cadzilla.toml         # or cadzilla-real.toml
A0>TYPE README.TXT
```

Over MCP:
- `monitor {command: "CONFIG LOAD <repo>/demodisk/cadzilla.toml"}`
- `run {from: 0xFF00, until: "A0>"}`
- type the program, e.g. `run {input: "DXFVIEW TEST\r", timeout_ms: 60000}`.

To check a picture, `snapshot` it and render it with
`tools/altairsim/scripts/cadzilla_png.py <snap> <out.png>`.

Running programs writes to the image, as on any CP/M disk. That's fine: the
next `tools/demodisk.py` makes it again.

## The GSX demo disk

`tools/gsxdemodisk.py` makes `demodisk/GSXDEMO.DSK`, a bootable disk for
GSX-80 programs, beside `CADZILLA.DSK`:

| File | What |
|---|---|
| `GSXDEMO.DSK` | the 62K CP/M 2.2 system disk, plus the GSX software, the drivers, the clients and a `README.TXT` |
| `gsxdemo.toml` | its machine: drive 0 alone, 1024x768, the `--cpu` CPU (8080 by default, like the real Altair) |
| `gsxdemo-real.toml` | the same at 2 MHz, drawing at the board's real speed |
| `GSXDEMO.LOG` | the CP/M session that made the disk |

What goes on it:
- **The GSX software:** all of user 0 of `tools/altairsim/pristine/GSX80.DSK`,
  PIP'd from it in B: (`install_gsx.gsx_session`). That's GSX-80 1.0, GENGRAF,
  GSXTEST, DEMOGRAF, DR Graph with its charts, and the sources and notes.
  The GSX disk's `README.TXT` becomes `GSX80.TXT`. DR Draw is left off,
  because it needs CP/M Plus.
- **The driver:** `software/rmac/ddcz`'s `DDCZ*.PRL` and `ASSIGN.SYS`.
- **The clients:** every project in demodisk.py's `GSX_CLIENTS`, GENGRAF'd,
  if the machine's CPU runs it. A new client added there goes on both disks.

```bash
tools/gsxdemodisk.py              # rebuild ddcz/the clients only if out of date
tools/gsxdemodisk.py --build      # rebuild them first
tools/gsxdemodisk.py --cpu z80    # a Z80 machine
cd demodisk && altairsim gsxdemo.toml
```

It shares demodisk.py's lock, makes the disk in `demodisk/.gsxbuild/`, and
moves it into place only when it is good. The exit codes are demodisk.py's.
For the real Altair, serve a copy with fdcsds (skill
`cadzilla-fdcsds-serve`), never `GSXDEMO.DSK` itself.

**Close the session out** when done. Get back to `A0>`, `run` with no input
until it is idle, then `monitor {command: "UNMOUNT dsk0:drive0"}` and
`monitor {command: "DISPLAY CLOSE"}`. Unmounting
while the BIOS is still flushing leaves a bad sector;
`tools/altairsim/scripts/check_dsk.py demodisk/CADZILLA.DSK` finds one.

## The x86 demo disk

`tools/demodisk86.py` makes `demodisk/CADZ86.DSK`, the CP/M-86 twin of
`CADZILLA.DSK`, for pascal100 (skill `cadzilla-pascal100`). The x86 programs
are `.CMD`s, so demodisk.py leaves them off its 8-bit disk.

| File | What |
|---|---|
| `CADZ86.DSK` | pristine `CPM86SYS.DSK` (ASM86, GENCMD, DDT86, PIP, R/W), plus `build/*.CMD` of every `software/x86/` project with a `machine.toml` except hello86, and a `README.TXT` |
| `CADZ86B.DSK` | B: of cadzilla86/286: a copy of `tools/pascal100/pristine/GSX86.DSK` (GSX-86's `GRAPHICS`, GSXTEST, DR Graph, DR Draw) plus ddcz86's `DDCZ*.SYS` and `ASSIGN.SYS`; with no GSX-86 driver project, an empty disk |
| `cadzilla86.toml` | the 8086, CP/M-86 1.1, `host_bus = "16"`; programs on A: |
| `cadzilla286.toml` | the 80286, CP/M-86 1.1, `host_bus = "16"`; programs on A: |
| `cadzilla88.toml` | the 8088, CP/M 8-16, `host_bus = "8"`; `CADZ86.DSK` is B: |
| `<machine>-real.toml` | each at the hardware's speed |
| `CPM816FD.DSK` | cadzilla88's A:, the CP/M 8-16 system floppy, copied from `tools/pascal100/pristine/` when missing or older (an old `CPM816HD.DSK` is deleted) |
| `CADZ86.LOG` | the CP/M-86 session that made the disk |

```bash
tools/demodisk86.py              # rebuild only what's out of date
tools/demodisk86.py --build      # rebuild every x86 project first
cd demodisk && pascal100 cadzilla86.toml
```

- A project is rebuilt with `tools/build.sh` if `build/` has no `.CMD`, or a
  file in its `src/` or its `cz86gfx.version` is newer.
- It takes about 45 s without rebuilds.
- It shares demodisk.py's lock, makes the disk in `demodisk/.build86/`, and
  moves it into place only when `check_dsk86.py` passes. The exit codes are
  demodisk.py's.
- The disk is nearly full (about 16K free): a new x86 program may need
  something left off. The GSX-86 set doesn't fit there, so it goes on B:
  (about 160K free). An `R` that fills a disk now fails the run.
- GSX-86 on the demo disk: `B:`, then `GRAPHICS`, then `GSXTEST` (or `GRAPH`,
  `DRAW`). It isn't on cadzilla88, whose B: is `CADZ86.DSK`.
- cz86gfx 1.8 and czdiag86 1.1 find the host bus themselves, so the same
  `.CMD`s run on all three machines.

Over MCP, boot as `cadzilla-pascal100` says: cadzilla86 with
`run {from: 1048560, until: "A>"}`, cadzilla286 and cadzilla88 with
`run {until: "A>"}`. On cadzilla88 the programs are `B:<NAME>`.
