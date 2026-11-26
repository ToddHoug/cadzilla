---
name: cadzilla-build-cpm86
description: Builds, runs and debugs a CADzilla 16-bit (x86) software project with the cpm86 toolchain -- Digital Research's CP/M-86 RASM86 1.4 + LINK86 2.02 (plus LIB86, XREF86, LU86) from CPM86PR2.ZIP, run inside Concurrent DOS 8-16 on pascal100's cdos86 build machine, because those tools need CP/M-86 Plus BDOS calls that CP/M-86 1.1 lacks -- relocatable 8086 .A86 modules (CSEG/DSEG, PUBLIC/EXTRN) linked into a CP/M-86 .CMD by the project's tracked <NAME>.SUB, built by its build.sh (headless pascal100) and then run and debugged on the cadzilla86 machine (CP/M-86 1.1 on an 8086, the CADzilla in 16-bit mode) through the pascal100 MCP server. Use this whenever the user wants to build, rebuild, run, test or debug a project under software/cpm86/ (software/cpm86/hello86, anything scaffolded with --toolchain cpm86), write 8086 assembly for the board under CP/M-86, use RASM86/LINK86/LIB86/XREF86 inside CP/M-86 or Concurrent DOS, or asks about the cdos86 build machine. The same sources built on the host in DOSBox are the dos86 toolchain (cadzilla-build-dos86); the machine and session rules are cadzilla-pascal100's; 8-bit CP/M 2.2 projects use the cadzilla-build-* skills for asm, m80, rmac, z88dk and zcc.
---

# Build a CADzilla x86 project with RASM86 + LINK86 (cpm86)

These projects are relocatable 8086 `.A86` modules in
`software/cpm86/<name>/src/`. They become one CP/M-86 `.CMD`. The project's
tracked `src/<NAME>.SUB` lists the build: one `RASM86` line per module, then
`LINK86`.

- **Two pascal100 machines, both in the project's `work/`:**
  - **cdos86** builds. It is Concurrent DOS 8-16 4.1 on an 80286, with DRI's
    tools on `C:`.
  - **cadzilla86** runs. It is CP/M-86 1.1 on an 8086, with the CADzilla in
    16-bit mode.
- **Why the build machine:** RASM86 1.4 and LINK86 2.02 need BDOS functions 44
  (multi-sector count) and 143 (terminate). CP/M-86 1.1 doesn't have them:
  RASM86 then reads only 128 bytes of each 1K of source and halts the CPU.
  Never run these tools on cadzilla86.
- **Reference project:** `software/cpm86/hello86`. `HELLO86.A86` calls
  `PRINT`/`PHEX` in `PRINT.A86` and prints the ACRTC status (`IN AL,70H`).
- **The machine, the MCP session rules and the 16-bit I/O** are in the
  `cadzilla-pascal100` skill. Read it before driving pascal100 by hand.
  `tools/pascal100/README.md` ("The cdos86 build machine") has the
  background.

## 0. Before building

- **Find the names.** The directory is lowercase. The program is `<NAME>`
  (uppercase, at most 8 characters), and the build script is
  `src/<NAME>.SUB`. Read the `.SUB`; don't guess it.
- **Keep `src/` clean.** `R *.*` copies every file there onto `C:`, cut to
  8.3. A stray `FOO.A86.orig` lands as `FOO.A86`, on top of the real source.
- **CR/LF:** `build.sh` gives LF-only `.A86`/`.INC`/`.SUB` files CR/LF itself.
- **One writer per disk.** Make sure no pascal100 MCP server has this
  project's `work/` loaded (`monitor {command: "SHOW MOUNTS"}`). If one has,
  close that session out first.

## Build: the project's `build.sh`

```bash
software/cpm86/<name>/build.sh            # about 50 s
```

1. It makes or refreshes `work/` with `tools/pascal100/scripts/sync_pristine.sh
   --cdos`: the cadzilla86 machine and disks, plus `cdos86.toml` and a 36 MB
   copy of `CDOS816.DSK`. `--clean` resets them all from pristine.
2. `p100session.py build`, on cdos86:
   - boot (about 9.5 s) and go to `C:`;
   - ERA the modules' `.OBJ`/`.LST`/`.SYM` and the program, so nothing stale
     is linked;
   - `R *.*` from `src/`;
   - type each `.SUB` line, one at a time (no SUBMIT);
   - `W` the `.CMD` and `*.LST`, `*.SYM` and `*.MAP` into `build/`.
3. On cadzilla86: `R` the `.CMD` onto `A:`.

**Exit 1** means the build failed. It prints RASM86's `** ERROR NO:` lines and
error count, LINK86's `NO FILE` or its `Undefined ... Referenced in` table, or
an unknown command. No program is pulled back. A program from an earlier
build may still be on cadzilla86's `A:`. The whole session is in
`build/<NAME>.LOG`.

## Run and debug on cadzilla86

Headless:
```bash
tools/pascal100/scripts/p100session.py exec software/cpm86/<name>/work "<NAME>"
```

Over MCP (`cadzilla-pascal100` skill, steps 1-4):
```
monitor {command: "CONFIG LOAD <abs>/software/cpm86/<name>/work/cadzilla86.toml"}
run {from: 1048560, until: "A>", timeout_ms: 15000}
run {input: "<NAME>\r", until: "A>", timeout_ms: 20000}
board_get {id: "cad0"}
```

- **DDT86 is on `A:`.** Use `DDT86 <NAME>.CMD`, or the MCP `regs`,
  `disasm {segment: …}`, `step` and `breakpoints`. `build/*.SYM` and
  `build/*.LST` give the offsets.
- **Close out every session** (idle `run`, `UNMOUNT fd0:drive0`/`drive1`).
- **Building by hand over MCP on cdos86** is in `tools/pascal100/README.md`
  ("By hand over MCP"). That machine never goes idle: wait 2 s, then
  `UNMOUNT hd0:drive0`.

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
    output. Link options go in brackets, e.g. `[MAP]`.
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
