---
name: cadzilla-build-x86
description: Builds, runs and debugs a CADzilla 16-bit (x86) software project with the x86 toolchain -- relocatable 8086 .A86 modules (CSEG/DSEG, PUBLIC/EXTRN) linked into a CP/M-86 .CMD by Digital Research's RASM86 + LINK86, from the project's tracked <NAME>.SUB, on either of two build hosts that give a byte-identical .CMD -- by default DRI's DOS-hosted RASM86 1.4a + LINKCMD 2.02 (DOS86PR2.ZIP) in a headless DOSBox on the HOST (tools/dos86/dosbuild.py, about 15 s), or with --host cdos the period CP/M-86 RASM86 1.4 + LINK86 2.02 (CPM86PR2.ZIP) inside Concurrent DOS 8-16 on pascal100's cdos86 build machine (about 50 s; --verify builds both and compares) -- by the project's build.sh, then runs and debugs it on the cadzilla86 machine (CP/M-86 1.1 on an 8086, the CADzilla in 16-bit mode) through the pascal100 MCP server. Use this whenever the user wants to build, rebuild, run, test or debug a project under software/x86/ (software/x86/hello86, anything scaffolded with --toolchain x86), write 8086 assembly for the board under CP/M-86, use RASM86/LINK86/LINKCMD/LIB86/XREF86 in DOSBox, CP/M-86 or Concurrent DOS, run a DOS command-line tool in DOSBox (tools/dos86/dosrun.py), or asks about the cdos86 build machine. The machine and session rules are cadzilla-pascal100's; 8-bit CP/M 2.2 projects use the cadzilla-build-* skills for asm, m80, rmac, z88dk and zcc.
---

# Build a CADzilla x86 project with RASM86 + LINK86

These projects are relocatable 8086 `.A86` modules in
`software/x86/<name>/src/`. They become one CP/M-86 `.CMD`. The project's
tracked `src/<NAME>.SUB` lists the build: one `RASM86` line per module, then
`LINK86`.

- **One source, two build hosts**, to a byte-identical `.CMD`:

  | `--host` | Tools | Where | Time |
  |---|---|---|---|
  | `dos` (default) | DRI's DOS RASM86 1.4a + LINKCMD 2.02 | headless DOSBox on the host (`tools/dos86/`) | about 15 s |
  | `cdos` | RASM86 1.4 + LINK86 2.02 for CP/M-86 | Concurrent DOS 8-16 on pascal100's **cdos86** machine | about 50 s |

  `dos` is the everyday build. `cdos` is the all-period build, the x86
  counterpart of czgfx's M80-only rule. `--verify` builds both ways and fails
  unless the `.CMD`s match.
- **The program runs on cadzilla86**, CP/M-86 1.1 on an 8086 with the
  CADzilla in 16-bit mode, from the project's `work/`, or on **cadzilla286**,
  the same system on an 80286 with an Interfacer 4 console and the board's
  16-bit I/O decode. Both mount the same A:. **cadzilla286cd** is those boards
  under Concurrent DOS 8-16 (from `CDOS1FD.DSK`), with that A: as its B:.
- **Why cdos86 and not cadzilla86 for `cdos`:** RASM86 1.4 and LINK86 2.02
  need BDOS functions 44 (multi-sector count) and 143 (terminate). CP/M-86 1.1
  doesn't have them: RASM86 then reads only 128 bytes of each 1K of source and
  halts the CPU. Never run these tools on cadzilla86.
- **Reference project:** `software/x86/hello86`. `HELLO86.A86` calls
  `PRINT`/`PHEX` in `PRINT.A86` and prints the ACRTC status (`IN AL,70H`).
- **The machine, the MCP session rules and the 16-bit I/O** are in the
  `cadzilla-pascal100` skill. Read it before driving pascal100 by hand.
  `tools/pascal100/README.md` ("The cdos86 build machine") and
  `tools/dos86/README.md` have the background and the tools' provenance.

## 0. Before building

- **Find the names.** The directory is lowercase. The program is `<NAME>`
  (uppercase, at most 8 characters), and the build script is
  `src/<NAME>.SUB`. Read the `.SUB`; don't guess it.
- **The `.SUB`:** one tool per line, no header (SUBMIT has no comment syntax).
  It is never run as a batch file on either host: each line is typed or
  passed on its own, so no `SUBMIT` parameters, `IF` or `GOTO`. On `dos`,
  `LINK86` runs as `LINKCMD`, the same linker for DOS with the same command
  line.
- **Keep `src/` clean.** Every file there is copied to the build drive, cut
  to 8.3. A stray `FOO.A86.orig` lands as `FOO.A86`, on top of the real
  source.
- **CR/LF:** `build.sh` gives LF-only `.A86`/`.INC`/`.SUB` files CR/LF itself.
- **One writer per disk.** Make sure no pascal100 MCP server has this
  project's `work/` loaded (`monitor {command: "SHOW MOUNTS"}`). If one has,
  close that session out first.

## Build: the project's `build.sh`

```bash
software/x86/<name>/build.sh                 # dos: DOSBox on the host, about 15 s
software/x86/<name>/build.sh --host cdos     # inside Concurrent DOS, about 50 s
software/x86/<name>/build.sh --verify        # both, and compare the .CMDs
```

1. It makes or refreshes `work/` with `tools/pascal100/scripts/sync_pristine.sh`:
   the cadzilla86 machine and disks. `--host cdos` and `--verify` add `--cdos`,
   which also copies `cdos86.toml` and a 36 MB `CDOS816.DSK`, the first time
   they are needed. `--clean` resets `work/` from pristine.
2. The build, on its host:
   - **dos:** `tools/dos86/dosbuild.py` copies `src/` to a temp folder, runs
     the `.SUB` lines in one headless DOSBox (about 1 s), scans the output for
     errors, and copies `<NAME>.CMD`, `*.LST`, `*.SYM` and `*.MAP` into
     `build/`, with the DOSBox transcript as `build/<NAME>.OUT`.
   - **cdos:** `p100session.py build --host cdos` boots cdos86 (about 9.5 s),
     goes to `C:`, ERAs the modules' `.OBJ`/`.LST`/`.SYM` and the program,
     `R *.*` from `src/`, types each `.SUB` line, and `W`s the `.CMD` and the
     listings into `build/`.
3. On cadzilla86, `p100session.py build` `R`s the `.CMD` onto `A:`. Its
   session goes to `build/<NAME>.LOG`.

**`cpmbuild.conf`** (optional) takes `name`, `submit`, `binary`, `text` and
`put`, as for the CP/M toolchains, and `sys` for GSX-86 drivers:
`sys = DDCZ1K DDCZ800 DDCZ640`. Each `build/<NAME>.CMD` named there is copied
to `<NAME>.SYS`, byte for byte, on both hosts. The `.CMD` stays in `build/`,
but the `.SYS` files are what go onto `A:`. `--verify` compares both
(`tools/dos86/README.md`, "GSX-86 drivers: `sys`").

**Exit 1** means the build failed. It prints RASM86's `** ERROR NO:` lines and
error count, `NO FILE`, the linker's `Undefined ... Referenced in` table, or an
unknown command (DOS's `Illegal command`, CDOS's `Command not found`). No
program is put on `A:`, though one from an earlier build may still be there.
LINKCMD writes a `.CMD` even with undefined symbols, so a failed `dos` build
copies back only the listings.

**`dos` needs DOSBox** (`apt install dosbox`, or `$DOSBOX`; tested with
0.74-3). Running a tool by hand:

```bash
tools/dos86/dosrun.py <dir> "RASM86 FOO" "LINKCMD FOO"
```

`<dir>` is `C:`, and `tools/dos86/bin` is `D:` on the PATH. Files need 8.3
names. `LINKEXE` writes a DOS `.EXE`, which cadzilla86 can't run, and
`SID86.EXE` debugs DOS programs only.

**Building by hand over MCP on cdos86** is in `tools/pascal100/README.md`
("By hand over MCP"). That machine never goes idle: wait 2 s, then
`UNMOUNT hd0:drive0`.

## Run and debug on cadzilla86 (or cadzilla286, cadzilla286cd)

The build puts the `.CMD` on `work/CPM86SYS.DSK`, the A: of the CP/M-86 run
machines: cadzilla86 (8086) and cadzilla286 (80286, Interfacer 4 console, the
board with `io_decode = "16"`). For cadzilla286 load `cadzilla286.toml` and boot
with `run {until: "A>"}` (no `from`), or add `--machine cadzilla286` headless.

The same disk is **B: of cadzilla286cd** (Concurrent DOS 8-16 4.1 on the same
boards, A: = `CDOS1FD.DSK`), so a fresh build runs there as `B:<NAME>` with no
copying. Load `cadzilla286cd.toml`, boot with `run {until: "0A>"}`, prompt `0A>`;
it never goes idle, so close with `run {timeout_ms: 2000}` and the unmounts.

Headless:
```bash
tools/pascal100/scripts/p100session.py exec software/x86/<name>/work "<NAME>"
tools/pascal100/scripts/p100session.py exec --machine cadzilla286 software/x86/<name>/work "<NAME>"
tools/pascal100/scripts/p100session.py exec --machine cadzilla286cd software/x86/<name>/work "B:<NAME>"
```

Over MCP (`cadzilla-pascal100` skill, steps 1-4):
```
monitor {command: "CONFIG LOAD <abs>/software/x86/<name>/work/cadzilla86.toml"}
run {from: 1048560, until: "A>", timeout_ms: 15000}
run {input: "<NAME>\r", until: "A>", timeout_ms: 20000}
board_get {id: "cad0"}
```

- **DDT86 is on `A:`.** Use `DDT86 <NAME>.CMD`, or the MCP `regs`,
  `disasm {segment: …}`, `step` and `breakpoints`. `build/*.SYM` and
  `build/*.LST` give the offsets.
- **Close out every session** (idle `run`, `UNMOUNT fd0:drive0`/`drive1`,
  `DISPLAY CLOSE`).

## RASM86 + LINK86 essentials

- **Segments:** `CSEG` (code), `DSEG` (data), plus `SSEG` and `ESEG`. LINK86
  makes a small-model `.CMD`:
  - a code group and a data group;
  - CP/M-86 sets `DS` and `ES` to the data group, whose first 100H bytes are
    the base page, so `DSEG` data starts at 100H;
  - `SS:SP` is the CCP's small stack unless you give an `SSEG`.
- **Linking names:** `PUBLIC NAME`; `EXTRN NAME:NEAR` for code, `:BYTE` or
  `:WORD` for data.
- **BDOS:** `INT 224`, with the function in `CL`, the parameter in `DX` or
  `DL`, and the result in `AX`/`BX`.
  - 9 prints the `$`-string at `DS:DX`.
  - 2 prints the character in `DL`.
  - Exit with `MOV CL,0` / `MOV DL,0` / `INT 224`.
- **The command lines:**
  - `RASM86 FOO` reads `FOO.A86` and writes `FOO.OBJ`, `FOO.LST` and
    `FOO.SYM`. `$` options route the outputs, e.g. `RASM86 FOO $PZ SZ` makes
    no listing or symbol file.
  - `LINK86 FOO,BAR` writes `FOO.CMD`. Use `LINK86 OUT=FOO,BAR` to name the
    output. Link options go in brackets, e.g. `[MAP]`. A file takes only one
    bracket group, so a library's options go together:
    `LIB.L86[S,DATA[ADD[0C],MAX[FFF]]]`. Or put them on the output name:
    `OUT[DATA[ADD[0C],MAX[FFF]]]=FOO,LIB.L86[S]`. Writing
    `LIB.L86[S] [DATA[...]]` is a `SYNTAX ERROR`, and the build fails.
  - `LIB86` builds `.LIB` libraries.
- **The CPU is an 8086.** Use no 80186/286 instructions, even though cdos86's
  80286 would run them.
- **The board in 16-bit mode** (`host_bus = "16"` in pristine):
  - `70H`: ACRTC address and status, **byte** I/O.
  - `72H`: ACRTC data and FIFO, **word** I/O, `OUT 72H,AX` or `OUT DX,AX`.
    A byte OUT puts `FF` in the high byte.
  - `74H`-`77H`: the Bt453, byte I/O.
- The emulators model none of the real chip's hangs (the `acrtc-*` notes).
  Nothing in this toolchain has run on the real board yet. The real Altair
  is an 8080 machine.

## Drawing: the cz86gfx library

`software/x86/cz86gfx` is czgfx ported to 8086 (README beside it). A project pins
it in `cz86gfx.version` (a release, or `dev` for the library's own `build/`), has
`INCLUDE CZ86GFX.INC` in its `.A86`, and links `CZ86GFX.L86[S]` in its `.SUB`
(`LINK86 PROG,PRINT,CZ86GFX.L86[S]`). `software/x86/demo86` is the example.
- RASM86 has no macros: call the routines directly. X = BX, Y = CX, colour = AL,
  tables at DS:SI.
- An `INCLUDE` file must end in a Ctrl-Z byte or RASM86 hangs.
- `EXTRN name:BYTE/WORD` data must be declared inside a `DSEG` block, or RASM86
  addresses it through CS (a `CS:` prefix in the listing): the symptom is a
  variable that reads back wrong.
- Build the library first (`software/x86/cz86gfx/build.sh`) when a project pins `dev`.

## GSX-86 drivers (`software/x86/ddcz86`)

A GSX-86 driver is a `.CMD` renamed `.SYS` and loaded by GDOS 1.3
(`GRAPHICS.CMD`). `software/x86/ddcz86` builds three (README beside it;
`docs/design/gsx86-driver.md` has the GDOS calling convention).
- **`cpmbuild.conf` `sys = DDCZ1K DDCZ800 DDCZ640`** makes the `.SYS`
  files (the `cpmbuild.conf` paragraph above).
- **A segment fixup is required.** GDOS 1.3's loader always reads a fixup
  record after the groups, so a `.SYS` with none fails with `GIOS load error
  on Id 0000h`. `MOV AX,SEG <data label>` makes one, and also gives the driver
  its data group.
- **The `gsx86-runtime` file** has `tools/build.sh` put `GRAPHICS.CMD` and
  `src/ASSIGN.SYS` on `A:`, and copies of `GSX86.DSK`/`GSX86TST.DSK` in
  `work/` (mount one as `fd0:drive1` for B:).
- **`tools/pascal100/scripts/gsxshots.py`** runs every GSXTEST screen
  headlessly and compares two sets (ddcz86 on pascal100 against ddcz on
  altairsim).
