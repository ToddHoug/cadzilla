---
name: cadzilla-build-dos86
description: Builds, runs and debugs a CADzilla 16-bit (x86) software project with the dos86 toolchain -- Digital Research's DOS-hosted RASM86 1.4a + LINKCMD 2.02 (plus LIB86, XREF86, LINKEXE, SID86) from DOS86PR2.ZIP, run on the HOST in a headless DOSBox by tools/dos86/dosbuild.py -- relocatable 8086 .A86 modules linked into a CP/M-86 .CMD by the project's tracked <NAME>.BAT, which is then R'd onto pascal100's cadzilla86 machine (CP/M-86 1.1 on an 8086, the CADzilla in 16-bit mode) and run and debugged there through the pascal100 MCP server. Use this whenever the user wants to build, rebuild, run, test or debug a project under software/dos86/ (software/dos86/dhello86, anything scaffolded with --toolchain dos86), run DRI's DOS x86 tools or any DOS command-line tool in DOSBox (tools/dos86/dosrun.py), cross-assemble 8086 code for CP/M-86 on the host, or asks about LINKCMD, LINKEXE or the DOS RASM86. Building inside CP/M-86/Concurrent DOS is the cpm86 toolchain (cadzilla-build-cpm86), which also holds the RASM86/LINK86 language notes; the machine and session rules are cadzilla-pascal100's.
---

# Build a CADzilla x86 project on the host (dos86)

These projects are relocatable 8086 `.A86` modules in
`software/dos86/<name>/src/`, the same language as cpm86. DRI's DOS versions of
RASM86 and the linker run on the host in DOSBox and write a CP/M-86 `.CMD`.
pascal100 only receives the finished program. It is the x86 counterpart of the
z88dk flow.

- **Reference project:** `software/dos86/dhello86`, with the same two
  modules as `hello86`. The same source builds a byte-identical `.CMD` both
  ways.
- **The language** (segments, `INT 224`, `EXTRN`/`PUBLIC`, the board's
  16-bit ports) is in `cadzilla-build-cpm86`, "RASM86 + LINK86 essentials".
- **The machine and session rules** are in `cadzilla-pascal100`.
- **The tools and their provenance** are in `tools/dos86/README.md`.

## The build script: `src/<NAME>.BAT`

One tool per line; `REM` lines are skipped:

```
RASM86 PRINT
RASM86 DHELLO86
LINKCMD DHELLO86,PRINT
```

- **`LINKCMD` writes a CP/M-86 `.CMD`.** `LINKEXE` writes a DOS `.EXE`,
  which cadzilla86 can't run.
- Options are as on CP/M-86: `$` options for RASM86, `[...]` for the
  linker, `OUT=` to name the output.
- The lines are passed one by one to `dosrun.py`. The `.BAT` is never run as
  a batch file, so no `IF`, `GOTO` or `%1`.

## Build: the project's `build.sh`

```bash
software/dos86/<name>/build.sh            # about 15 s
```

1. It makes or refreshes `work/`, the cadzilla86 machine and disks
   (`tools/pascal100/scripts/sync_pristine.sh`).
2. `tools/dos86/dosbuild.py`:
   - copies `src/` to a temp folder and runs the `.BAT` lines in one headless
     DOSBox (about 1 s);
   - scans the output for errors;
   - copies `<NAME>.CMD`, `*.LST`, `*.SYM` and `*.MAP` into `build/`, with
     the DOSBox transcript as `build/<NAME>.OUT`.
3. `p100session.py build` puts the `.CMD` on cadzilla86's `A:`. Its session
   goes to `build/<NAME>.LOG`.

**Exit 1** means the build failed. It prints RASM86's `** ERROR NO:` lines and
error count, `No file:`, LINKCMD's `Undefined ... Referenced in` table, or
DOS's `Illegal command`. LINKCMD writes a `.CMD` even with undefined symbols,
so a failed build copies back only the listings.

**Needs DOSBox** (`apt install dosbox`, or `$DOSBOX`; tested with 0.74-3).
Running a tool by hand:

```bash
tools/dos86/dosrun.py <dir> "RASM86 FOO" "LINKCMD FOO"
```

`<dir>` is `C:`, and `tools/dos86/bin` is `D:` on the PATH. Files need 8.3
names.

## Run and debug

The same as cpm86: `p100session.py exec software/dos86/<name>/work "<NAME>"`,
or the pascal100 MCP server on `work/cadzilla86.toml`, with `DDT86` on `A:`.
Close out every session (`cadzilla-pascal100`, step 4). `SID86.EXE` debugs
DOS programs only, so it is no use for a `.CMD`.
