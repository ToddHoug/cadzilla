# CLAUDE.md — CADzilla

Working notes for AI assistance on this project.

## What this project is

CADzilla is an S100 bus board based on the Hitachi HD63484 ACRTC combined with the Brooktree Bt453 video DAC. It contains about 2.2 MBytes of video memory in total:
- a 2 MByte frame buffer, U11-U18. It supports only 8 bits per pixel
  displays, up to 1024x768 display resolution.
- a 256 KByte 1bpp overlay, U19 (128K x16), mapped 1:1 onto frame-buffer
  pixels and shown in the Bt453's overlay color.
  - It is used for text, cursors, grids and annotations, and is drawn or
    cleared without touching the picture underneath.
  - It is drawn through an ACRTC screen with CHR set in its Memory Width
    register. That screen must never be displayed.
  - MODE register bits: OLEN shows or hides the overlay; OLSEL picks
    which 64K-word half a CHR screen addresses; ~DISPEN (bit 5, revision
    B, active low) blanks the frame buffer only, never the overlay.
  - README.md, "MODE register", has the details.
  - `docs/design/video-memory-map.md` maps how the libraries and programs
    use the frame, overlay and the four ACRTC screens.
Includes: KiCAD schematics/PCB Layout, GAL PLD logic equations and programming files for the board's glue logic, and one or more software projects (assembly source) that target the
board and can be assembled/run on real S100/Altair bus hardware or altairsim emulator.

## Layout

- `schematics/` — KiCAD project files, libraries, fab outputs
- `pld/src/` — GAL16V8 source (equations), `pld/jed/` — assembled fuse maps
- `software/<toolchain>/<project>/` — independent software projects targeting
  the board, grouped by toolchain. The `<toolchain>` directory names are the
  `--toolchain` values of new-cadzilla-project:
  - `asm/`: hello, firstdraw, drawdemo
  - `m80/`: czgfx, gfxdemo, czbasic, testpat, dbwin (czgfx 1.8's double
    buffering and window screen, tried out; the port of czdbwin; pins 1.8)
  - `rmac/`: rhello, ddcz
  - `z88dk/`: cz88gfx, zhello, z88demo (a menu: gfxdemo's ten screens, and
    two interactive ones for double buffering, the window screen and the
    overlay; 8080, pins 1.8), autodemo (a free-running attract
    demo: seven animated screens, any key pauses), czdiag (the standalone board
    diagnostic: Bt453, ACRTC registers/FIFOs, clocks, video memory),
    czptest (cz88gfx 1.3's PAINT-seed and ELPS-limit check for a real board),
    rockfall (a vector space rock shooter for the 8080: XOR-drawn RPLG
    shapes, HUD on the overlay, its own FIFO-load ACRTC sender), czflick
    (the display-flicker test matrix: drawing x host bus activity), czdbwin
    (cz88gfx 1.8's double buffering and window screen, tried out; pins 1.8)
  - `zcc/`: chello, cgfxdemo, cgsxdemo, dxfview, arctest (the real-board
    AARC hang test: which arcs never end; `docs/design/aarc-hang-test.md`)
  - `x86/`: hello86, demo86, cz86gfx (8086 CP/M-86 programs for the board's
    16-bit side, run on pascal100, and the cz86gfx library; see "Software
    toolchains"), and the ports of the z88dk programs, named with a 86
    suffix because a project name is unique across the toolchain directories:
    autodemo86 (autodemo, CP/M name AUTODM86), czptest86 (CZPTST86),
    rockfall86 (ROCKFL86), czdbwin86 (CZDBWN86: cz86gfx 1.9's double buffering
    and window screen, tried out; pins 1.9) and czdiag86. The first four link
    cz86gfx; czdiag86
    is standalone, like czdiag, and its HW.A86 is the board's 16-bit word access.
    ddcz86 is the GSX-86 screen driver, ddcz ported (`DDCZ1K`/`DDCZ800`/
    `DDCZ640.SYS`, cz86gfx 1.8; README, `docs/design/gsx86-driver.md`); it
    also reads the run machines' serial mouse for the locator and valuator

  Each shared library lives with the toolchain that builds it. `rmac/ddcz`
  links czgfx, and the zcc projects use cz88gfx. A project name is unique
  across all the toolchain directories. Each project has its own `src/`,
  `include/`, `build/`, and `work/` (its own, gitignored altairsim CP/M disk — see `tools/altairsim/README.md`). A
  project that draws also has a tracked `machine.toml` overlay pinning its
  display resolution (cad0 `mode`: 640x480, 800x600 or 1024x768, default
  1024x768); the code's timing (`GINIT CZM...` or its own register table)
  must match it. A z88dk or zcc project's `machine.toml` also pins its CPU (a
  `cpu0` block: 8080, 8085 or z80), which the build and the emulator both
  follow.
  - Every project has a tracked `build.sh`, which runs `tools/build.sh` on
    itself. It builds the project's `work/` machine and disks, then its
    program, and puts the program on `A:`, with no assistant (below).
  - A project that the default recipe doesn't fit has a tracked
    `cpmbuild.conf`: czbasic, czgfx and dxfview.
- `software/m80/czgfx/` — the shared czgfx graphics-primitive library (M80
  macros + relocatable modules). It is deliberately built only with period
  tools (M80/LIB80/L80 inside CP/M), as the all-vintage example; the z88dk
  flow has its own port, cz88gfx (below).
  - It builds onto its gitignored build disk
    `software/m80/czgfx/libdisk/CZGFXLIB.DSK`.
  - `tools/release.sh` snapshots that disk as a tracked, never-changed
    release, `software/m80/czgfx/releases/CZGFXLIB-<version>.DSK` (version:
    `CZVERS` in `CZGFX.INC`).
  - An M80 consumer project (e.g. `software/m80/gfxdemo/`) pins a release in
    its tracked `czgfx.version`, and mounts its own copy of it from
    `work/` read-only as CP/M `B:`. So `work/` is self-contained, and a
    czgfx change reaches a project only when its pin moves.

  See `software/m80/czgfx/README.md`.
- `software/x86/cz86gfx/` — cz86gfx, czgfx ported to 8086 for RASM86 + LINK86:
  the same routine names, but called directly (RASM86 has no macros, so there
  is no `G...` layer) with X in BX, Y in CX, colour in AL, tables at DS:SI.
  All port access is in `CZPORT.A86`. From 1.8 the ACRTC FIFO and registers
  take a word `OUT DX,AX` in 16-bit MPU mode, or bytes, high first, in 8-bit
  mode (SW1-6). `CZINIT` checks which works (`CZBUS`) and patches the byte
  bodies in once, and returns CY (`CZEBUS`, message `CZMBUS`) when neither
  works. It has none of czgfx's revision A board workarounds (the AR
  reset after Bt453 writes); the chip workarounds are all in.
  - `build.sh` builds it on the host in DOSBox into the gitignored
    `build/CZ86GFX.L86` and links the check `CZ86CHK`; `tools/release.sh`
    snapshots `CZ86GFX.L86` + `CZ86GFX.INC` into `releases/<ver>/`
    (`CZ86VER` in `CZ86GFX.INC`). Releases 1.6, 1.7, 1.8 and 1.9
    (double buffering, the window screen) exist.
  - An x86 project pins a release (or `dev`) in its tracked `cz86gfx.version`;
    `dosbuild.py` and the cdos build put its two files beside the sources.
    The `.SUB` links `CZ86GFX.L86[S]` and the `.A86` has `INCLUDE CZ86GFX.INC`.
  - RASM86 rules it taught: an INCLUDE file must end in Ctrl-Z, and an EXTRN
    of data must sit inside a `DSEG` block (else the assembler addresses it
    through CS).
  - `software/x86/demo86/` is the example consumer.
- `software/z88dk/cz88gfx/` — cz88gfx, czgfx ported to z88dk's z80asm: the same
  8080 routines, names and macros, but independent of czgfx (no shared
  files). From 1.1 it also has C bindings for zcc: `cz88gfx.h` and the
  `CZC*.Z88` stub modules, which jump into the same routines.
  - `tools/build.sh` builds it on the host into the gitignored
    `build/CZ88GFX.LIB`. It links the check programs `CZ88CHK` (assembly)
    and `czcchk.c` (C) for all three CPUs.
  - `tools/release.sh` snapshots that library, `CZ88GFX.INC` and
    `cz88gfx.h` into the tracked, read-only `releases/<version>/`. The
    version is `CZ88VER` in `CZ88GFX.INC`, matched by `CZ88GFX_VERSION` in
    `cz88gfx.h`.
  - A z88dk or zcc project pins a release (or `dev`) in its tracked
    `cz88gfx.version`. `tools/z88dk/z88build.sh` or `zccbuild.sh` then adds
    the include path and links the library; C needs 1.1 or later.
  - `software/z88dk/z88demo/` is gfxdemo ported to it, plus two interactive
    screens. `software/zcc/cgfxdemo/` is the ten gfxdemo screens in C,
    pixel-identical.

  See `software/z88dk/cz88gfx/README.md`.
- `tools/altairsim/pristine/` — master CP/M machine + disk images
  (`CPM22SYS.DSK`, `EMPTY.DSK`, and `GSX80.DSK`, the GSX software).
  **Never boot, `CONFIG LOAD` or `MOUNT` anything from here**; always use a
  project's own `work/`. Kept read-only on the host; its git status must
  stay clean.
- `tools/pascal100/` — the 16-bit side: pascal100, altairsim's IEEE 696
  sibling (`~/Projects/Open_Source/pascal100`), runs the board on an 8086
  under CompuPro CP/M-86 with `host_bus`/`io_decode` (SW1-6/7). Its own
  read-only `pristine/` (`cadzilla86.toml`, `CPM86SYS.DSK`) follows the same
  never-touch rule; `scripts/sync_pristine.sh` makes a `work/` whose
  `cadzilla86.toml` is it with the project's overlay merged in
  (`scripts/merge_machine.py`, one file); `scripts/p100session.py` is
  the headless driver. Prompt `A>`, boot `run {from: 1048560}`. Skill
  `cadzilla-pascal100`; see `tools/pascal100/README.md`.
  - Every run machine's SS-1 serial (`ss1:serial`, 5CH-5FH) is a Microsoft
    serial mouse with `capture=on` (a click in cad0 grabs the pointer,
    Ctrl+Alt lets go), or moved by `MOUSE ss1:serial MOVE|CLICK` (MCP
    `mouse`); it needs a pascal100 with mouse capture (2026-12-16).
  - Its pristine also holds `cdos86.toml` + `CDOS816.DSK`: Concurrent DOS
    8-16 on an 80286, the x86 toolchain's `--host cdos` **build** machine (prompt `0A>`,
    never idle). `sync_pristine.sh --cdos` copies it into a work/;
    `make_cdos86.py` remakes the disk.
  - A second run machine, `cadzilla286.toml`: CP/M-86 1.1 on a CPU 286 from a
    Disk 1 (routine 3: Interfacer 4 console, user 7), the board with
    `io_decode = "16"`, on the same work/ disks. Boot `run {until: "A>"}`
    (no `from`); `p100session.py smoke|exec --machine cadzilla286`.
  - A third, `cadzilla286cd.toml`: cadzilla286's boards running CompuPro
    Concurrent DOS 8-16 4.1 from the Disk 1, off `CDOS1FD.DSK` (A:; our
    loader `cdos1fd/CDOS1LDR.A86` on track 0, CCPM.SYS built from the Q540's
    XIOS 4.1D kit by `scripts/make_cdos1fd.py`), with the work/'s
    `CPM86SYS.DSK` as B: (`B:<NAME>` runs a build). Prompt `0A>`, boot
    `run {until: "0A>"}`, never idle; `--machine cadzilla286cd`.
  - A fourth, `cadzilla88.toml`: CP/M 8-16 1.1R on a CPU 8085/88, whose 8088
    has an 8-bit bus (no SIXTN*, so a word OUT is two byte cycles). Floppies
    only, no Disk 3: pristine's `CPM816FD.DSK` (A:), with the work/'s
    `CPM86SYS.DSK` as B: (`B:<NAME>` runs a build). Boot `run {until: "A>"}`
    (no `from`); `--machine cadzilla88`.
- `docs/` — design notes, decisions, datasheets
- `tools/` — build/assemble/program scripts; `tools/z88dk/` is the z88dk host
  toolchain (`z88build.sh`, README); `tools/dos86/` is the x86 toolchain's
  default build host (DRI's DOS x86 tools in `bin/`, `dosrun.py` runs them in
  headless DOSBox). `bin/` and `CDOS816.DSK`'s `C:` come from the Unofficial
  CP/M Web Site's `tools86.zip`, which is not tracked: `fetch_upstream.sh`
  caches it in the gitignored `upstream/`, and `make_bin.sh` re-creates
  `bin/` from it
  - `tools/setup.sh` is the fresh-clone setup. It checks the dependencies,
    then builds every project with `tools/build.sh`.
  - `tools/build.sh <project>` builds one project: it syncs `work/`, does
    the host build for z88dk/zcc, then the CP/M side.
  - The CP/M side is `tools/altairsim/scripts/cpmsession.py`. It drives
    `altairsim --mcp` headlessly, typing the same commands the skills do.
    Its transcript goes to `build/<NAME>.LOG`.
  - Never run it on a `work/` that the MCP server has loaded: both would
    write the same disk image.
  - The gitignored `demodisk/` holds five demo machines, each a directory
    with its disks, the machine files that boot them and a `README.md`;
    a directory can be copied anywhere and run there (skill
    `cadzilla-demo-disk`; `demodisk/README.md` lists them;
    `tools/demodisks.sh` makes all five). No disk image goes in `demodisk/`
    itself, only in a machine's directory, mounted by its `.toml`:
    - `8080/` and `z80/` (`tools/demodisk.py`): every program but the hello
      examples that the CPU runs, on one 8MB disk (`CZ8080.DSK`,
      `CZZ80.DSK`);
    - `gsx80/` (`tools/gsxdemodisk.py`): `CZGSX80.DSK`, the GSX software
      PIP'd from `GSX80.DSK`, the ddcz drivers and `ASSIGN.SYS`, and the
      GSX clients GENGRAF'd, on an 8080;
    - `x86/` (`tools/demodisk86.py`): `CZ86.DSK`, the CP/M-86 system disk
      plus every x86 program but hello86, with `cadzilla86.toml`,
      `cadzilla286.toml` and `cadzilla88.toml` (`host_bus = "8"`);
    - `gsx86/` (`tools/demodisk86.py`): A: `CZGSX86A.DSK`, the system disk;
      B: `CZGSX86B.DSK`, the GSX-86 disk with the ddcz86 drivers; on
      cadzilla86 and cadzilla286.
    The 8-bit disks boot a real Altair through fdcsds (serve a copy).
- `tests/` — emulator test programs and expected output

## Conventions
The project name CADzilla should be used for all documentation and textual references.
However, lower case cadzilla should be used for all filename, directory or command line references.

Files that pass through the CP/M toolchain — assembly source and the build
artifacts it produces, i.e. everything under `software/<toolchain>/<project>/src/` and
`software/<toolchain>/<project>/build/` (`.ASM`, `.MAC`, `.Z88`, `.INC`, `.SUB`, `.REL`, `.COM`,
`.HEX`, `.PRN`, `.LIS`, `.MAP`, `.SYM`, etc.), plus CP/M disk images (`.DSK`) — are the
one exception to the lowercase rule above: they are UPPERCASE on **both**
the host and the CP/M side (8.3 names as they exist on the emulated CP/M
disk, e.g. `HELLO.ASM`), so the same name is used consistently everywhere.
Directory names (`software/asm/hello/`, `src/`, `build/`) still follow the
normal lowercase rule — only the files themselves are uppercase. See
`tools/altairsim/README.md` for the CP/M-side mechanics this also
sidesteps: CP/M uppercases everything typed at its console anyway, so a
mixed-case CP/M-side name could never be created from the command line in
the first place.

The one exception to *that*: a zcc project's C sources (`src/*.c`,
`include/*.h`) are lowercase. They never reach a CP/M disk, and zcc only
recognises a lowercase `.c`. The main module's name, uppercased, is still the
CP/M program name (`chello.c` → `CHELLO.COM`). Its `.Z88` modules and every
build output stay uppercase.

Licensing (`LICENSE` has the full map; the texts are in `LICENSES/`):
- The hardware is CERN-OHL-P-2.0: `schematics/`, `pld/`, and the board
  manual. The software is GPL-3.0-or-later: `software/`, `tools/`, `tests/`
  and `.claude/`. Datasheets and the third-party CP/M tools on the `.DSK`
  images keep their owners' terms.
- A new source file starts with an SPDX header in its own comment style,
  e.g. `; SPDX-License-Identifier: GPL-3.0-or-later` then
  `; Copyright (C) <year> Todd Houg` (`/* ... */` in `.pld`/`.c`, `#` in
  scripts; after `.XLIST` in an M80 `.INC`). `new_project.sh` and both
  `mkfont.py`s already emit it. `.SUB` and `.BAS` files carry none:
  SUBMIT has no comment syntax, and a `REM` would need a line number.
- Never edit a frozen release (`releases/`) or a KiCad file just to add a
  header.

Software toolchains (`tools/altairsim/README.md`):
- The first three run inside CP/M 2.2 (62K) on altairsim.
- Every toolchain builds with the project's `build.sh`, which drives
  altairsim headlessly. The MCP server is for running and debugging, and
  for a build step done by hand.
- **DRI `ASM.COM` + `LOAD.COM`** — the original flow: one self-contained
  `.ASM` per program, no INCLUDE/macros/linker (`hello`, `firstdraw`,
  `drawdemo`; skill `cadzilla-build-asm`).
- **Microsoft `M80` + `L80`** (3.44) — for new work and anything that draws:
  relocatable `.MAC` sources, macros, and the shared czgfx library linked
  from the project's pinned czgfx release on `B:` (`czgfx`, `gfxdemo`,
  `czbasic`; skill `cadzilla-build-m80`).
- **DRI `RMAC` + `LINK` 1.31** (plus `LIB`, `XREF`) — relocatable `.ASM`
  modules (`CSEG`/`DSEG`, `EXTRN`/`PUBLIC`, no `ORG`), built by the
  project's tracked `src/<NAME>.SUB` (`SUBMIT <NAME>`). `LINK [OP]` writes
  the `.PRL` files a GSX-80 driver needs, which L80 can't (`rhello`; skill
  `cadzilla-build-rmac`; "The DRI RMAC/LINK toolchain" in
  `tools/altairsim/REFERENCE.md`).
  `software/rmac/ddcz` is the CADzilla GSX-80 screen driver built this way
  (`DDCZ1K`/`DDCZ800`/`DDCZ640.PRL`, linked with czgfx); `software/zcc/cgsxdemo`
  is a zcc GSX client. The GSX software (GSX-80, GSXTEST, DEMOGRAF, DR Graph,
  DR Draw) is on the tracked `tools/altairsim/pristine/GSX80.DSK`;
  `tools/build.sh` copies its runtime onto ddcz's `work/` A:
  (`install_gsx.py`), and `make_gsxdisk.py` re-creates the disk from upstream.
  See `software/rmac/ddcz/README.md`.
- **z88dk `z80asm`** (snap) — a host cross-assembler for the 8080, 8085 or
  Z80, taking Intel and/or Zilog mnemonics: `src/*.Z88` built on the host by
  `tools/z88dk/z88build.sh` into `build/<NAME>.COM`, which altairsim only
  `R`s onto the project's disk and runs. The CPU is the `cpu0` block in the
  project's `machine.toml`, which sets both z80asm's `-m` and the emulated
  CPU. Draws with cz88gfx, pinned in `cz88gfx.version` (`zhello`,
  `z88demo`; skill `cadzilla-build-z88dk`; `tools/z88dk/README.md`).
- **z88dk `zcc`** (snap) — **C** for the 8080, 8085 or Z80, compiled on the
  host by `tools/z88dk/zccbuild.sh`:
  - lowercase `src/*.c`, plus any `.Z88` assembly modules, become
    `build/<NAME>.COM`;
  - the compiler is sccz80, and the program links the classic CP/M C library;
  - the CPU comes from the same `cpu0` block, which picks zcc's C library;
  - `#include <cadzilla.h>` gives the board's ports as inline `IN`/`OUT`
    `__sfr`s. It lives in `tools/z88dk/include/` and is independent of
    czgfx;
  - draws with cz88gfx's C bindings, `#include <cz88gfx.h>`, pinned in
    `cz88gfx.version` (1.1 or later).

  Projects `chello`, `cgfxdemo` (draws) and `dxfview` (an AutoCAD R10 DXF
  viewer; its drawings are in `dxf/`, converted from DWG by its
  `tools/dwg2dxf.sh`). Skill `cadzilla-build-zcc`; see
  "C with zcc" in `tools/z88dk/README.md`.
- **The x86 toolchain** (DRI RASM86 + LINK86) builds 8086 CP/M-86 `.CMD`s
  from relocatable `.A86` modules (`CSEG`/`DSEG`, `EXTRN`/`PUBLIC`, BDOS
  `INT 224`) by the project's tracked `src/<NAME>.SUB`. The program runs on
  pascal100's cadzilla86 machine (CP/M-86 1.1, board in 16-bit mode), and
  `build.sh` puts it on `A:` there. The `.SUB` runs on either of two build
  hosts, which give byte-identical `.CMD`s (`build.sh --verify` builds both
  and compares them):
  - **dos** (the default): DRI's DOS RASM86 1.4a + LINKCMD 2.02 (LINK86 for
    DOS) on the host in headless DOSBox (`tools/dos86/dosbuild.py`). About
    15 s.
  - **cdos** (`build.sh --host cdos`): RASM86 1.4 + LINK86 2.02 inside
    Concurrent DOS 8-16 on the project's cdos86 build machine, the all-period
    build. These tools need CP/M-86 Plus BDOS calls: never run them on CP/M-86
    1.1, where RASM86 reads 128 bytes per 1K and halts the CPU. About 50 s.

  (`hello86`, `demo86`, `autodemo86`, `czptest86`, `rockfall86`, `czdiag86`,
  `ddcz86`, and the cz86gfx library; skill `cadzilla-build-x86`;
  `tools/dos86/README.md`.)
  - A `cpmbuild.conf` `sys = A B` key copies each `A.CMD` to `A.SYS` (GSX-86
    drivers), and puts the `.SYS` on `A:`.
  - The GSX-86 runtime (GDOS 1.3 `GRAPHICS.CMD`, GSXTEST 2, DR Graph, DR Draw,
    DRI's test suite) is on the tracked `tools/pascal100/pristine/GSX86.DSK`
    and `GSX86TST.DSK` (`make_gsx86disk.py`). A project with a
    `gsx86-runtime` file gets copies in its `work/` (`install_gsx86.py`).
    `tools/pascal100/scripts/gsxshots.py` pictures every GSXTEST screen
    and compares two drivers.
- New projects: skill `new-cadzilla-project`
  (`--toolchain asm|m80|z88dk|zcc|rmac|x86`, `--cpu 8080|8085|z80` for
  z88dk and zcc, `--mode WxH`).

_TBD — fill in as tooling is chosen: KiCAD version, GAL assembler
(e.g. WinCUPL/GALasm), default git branch, commit attribution._

## Working in sessions

Keep sessions short and task-sized: start fresh from git and the memory
notes, finish with a commit (when the owner asks), and end. A long session
re-sends its whole history every turn.

- **Read the quick reference, not the whole README.** Each big library or
  tool README has a short `README.md` and a `REFERENCE.md` beside it holding
  the detail. Read `README.md` first and open a `REFERENCE.md` section only
  for the thing the task changes. Likewise open one `.MAC`/`.Z88` module
  (`CZCORE`, `CZFILL`, `CZCURV`), not all of them, and skip
  `tools/mkguide.py` unless the guide PDF is the task.
- **Stay in your library.** A czgfx/M80 session never edits cz88gfx, and a
  cz88gfx session never edits czgfx. Frozen `releases/` are never edited.
- **Commit explicit paths only** (`git add <path>`, never `-A`/`.`):
  another session may have left files staged. Check `git status` first.
- **Real board sessions** (boards A and B on the Altair, serial MCP): confirm
  with the owner that the Altair is connected and booted before sending
  anything. It boots a copy of the disk from the fdcsds server, so local
  rebuilds don't reach it. After a hang, stop and reboot without a bus
  reset. Send paced keystrokes, and CR as hex 0D.
  - Always reach the Altair through the serial MCP server (`serial.*`,
    `paced.*` tools), never with your own pyserial script or another
    program on the port. A long run goes to a subagent that holds the
    MCP port.
- **altairsim is not the real chip.** It models none of the real-chip hangs
  (ELPS limit, PAINT seeds, stop-mode read-back, second-program hang); see
  the `acrtc-*` memory notes and verify with I/O traces.
- **Only load the MCP servers a task needs**: altairsim for build/run/debug,
  pascal100 for 16-bit/CP/M-86 work, serial for the real board, konnect for
  schematics (read-only). Always idle and unmount altairsim and pascal100
  when done, then `DISPLAY CLOSE`: the MCP server lives as long as the
  Claude session, and so would its video window.
- **Model choice**: a cheaper model for builds, reruns and doc fixes; the
  stronger one for real-chip debugging and timing.

## Git attribution

- Only commit/push when the owner asks.
