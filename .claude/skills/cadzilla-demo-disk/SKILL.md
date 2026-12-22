---
name: cadzilla-demo-disk
description: Makes, boots and explains the CADzilla demo machines in the gitignored demodisk/ -- five self-contained directories, each with its disk images, the machine files that boot them and a README.md, copyable anywhere -- 8080/ and z80/ (tools/demodisk.py: every CP/M 2.2 program the CPU runs -- firstdraw, drawdemo, gfxdemo, testpat, czbasic and its .BAS demos, the ddcz GSX drivers with the GSX-80 runtime, z88demo, cgfxdemo, cgsxdemo, dxfview and its drawings, the games and diagnostics -- on one bootable 8MB disk), gsx80/ (tools/gsxdemodisk.py: GSX-80 with GSXTEST, DEMOGRAF, DR Graph, the ddcz drivers and the GENGRAF'd clients, on an 8080), x86/ (tools/demodisk86.py: every software/x86 CP/M-86 program -- DEMO86, AUTODM86, CZPTST86, ROCKFL86, CZDIAG86 -- with pascal100 machines for the 8086, 80286 and 8088) and gsx86/ (tools/demodisk86.py: GSX-86 with GSXTEST, DR Graph, DR Draw, the ddcz86 drivers and the serial mouse; A: a system disk, B: the GSX-86 disk); tools/demodisks.sh makes all five. Use this whenever the user wants a demo disk or demo machine, a GSX disk, an x86/CP/M-86/16-bit demo disk, all the programs on one disk, to show off or try every program, to refresh/regather/rebuild a demo disk, to boot or run something from one, or a disk to serve to the real Altair (with cadzilla-fdcsds-serve). To build or debug one project on its own work/ disk, use that project's cadzilla-build-* skill instead.
---

# The CADzilla demo machines

`demodisk/` at the top of the repo is gitignored. Each of its directories is
one **demo machine**: the disk images, the machine files that boot them, a
`README.md` (what it is, what's on the disks, how to run it, how to serve it)
and the log of the session that made it. A directory is self-contained:
copy it anywhere and run altairsim or pascal100 in it. Everything is made
again from scratch by the scripts, never edited by hand. `demodisk/README.md`
is the index; each script rewrites it.

| Directory | Machine | Disks | Script |
|---|---|---|---|
| `8080/` | an 8080, CP/M 2.2, every 8080 program | `CZ8080.DSK` (8MB) | `tools/demodisk.py` |
| `z80/` | a Z80, CP/M 2.2, every program (the Z80 builds too) | `CZZ80.DSK` (8MB) | `tools/demodisk.py` |
| `gsx80/` | an 8080, CP/M 2.2, GSX-80 + DR Graph + the ddcz drivers | `CZGSX80.DSK` (8MB) | `tools/gsxdemodisk.py` |
| `x86/` | the 8086, 80286 and 8088 (pascal100), every x86 program | `CZ86.DSK`, `CZ86B.DSK` (empty B:), `CPM816FD.DSK` (the 8088's A:) | `tools/demodisk86.py` |
| `gsx86/` | the 8086 and 80286 (pascal100), GSX-86 + DR Graph + DR Draw + the ddcz86 drivers + the mouse | `CZGSX86A.DSK` (A:, system), `CZGSX86B.DSK` (B:, GSX-86) | `tools/demodisk86.py` |

The 8-bit machines have `cadzilla.toml` (flat out) and `cadzilla-real.toml`
(the hardware's speed: 2 MHz 8080, 4 MHz Z80, `draw_rate = "real"`), based on
altairsim's built-in `cadzilla`. The x86 machines are the pristine
`tools/pascal100/pristine/` machines with the directory's disks mounted
(`cadzilla88` with `host_bus = "8"`), plus their `-real` twins; they carry
the SS-1 serial mouse with `capture=on`, so they need pascal100 52092de or
later.

**No disk image goes in `demodisk/` itself.** Each belongs in its machine's
directory, mounted by that directory's `.toml` files. A copy to serve to the
real Altair goes there too (`demodisk/8080/ALTAIR.DSK`), and is deleted
afterwards. The scripts leave other directories (`games/`) alone and list them
at the end of the index.

## What goes on the disks

The scripts find this themselves; nothing needs listing when a project is
added.
- **8-bit:** every `software/<toolchain>/<name>/` with a `machine.toml`,
  except `software/x86/` and the hello examples (`*hello`). It brings its
  `build/*.COM` and `*.PRL`, what its `cpmbuild.conf` `put`s (dxfview's
  `dxf/`), and its `EXTRAS` in demodisk.py (czbasic's `.BAS` demos, ddcz's
  `ASSIGN.SYS`). A project whose `cpu0` the machine can't run is left off
  (the 8080 disk drops cgfxdemo); a cad0 `mode` other than
  1024x768 is a warning. The libraries have no `machine.toml`.
- **GSX-80:** with ddcz, the 8080/z80 disks get `GSX.SYS`, `GENGRAF.COM`,
  `GSXTEST.COM`, `DEMOGRAF.COM` from `tools/altairsim/pristine/GSX80.DSK`
  (`install_gsx.py`); `gsx80/` gets all of its user 0 (DR Graph too; its
  README.TXT as `GSX80.TXT`; DR Draw is left off, it needs CP/M Plus). The
  GSX clients (`GSX_CLIENTS`: cgsxdemo) are GENGRAF'd.
- **x86:** `build/*.CMD` of every `software/x86/` project with a
  `machine.toml` but hello86 go on `CZ86.DSK` (about 16K free: a new program
  may need something left off). A GSX-86 driver project (a `gsx86-runtime`
  file: ddcz86) gives its `.SYS` and `ASSIGN.SYS`, which go on
  `CZGSX86B.DSK`, a copy of `tools/pascal100/pristine/GSX86.DSK` (about 146K
  free). With none, `gsx86/` isn't made.

A new program needing more than its `.COM` gets an `EXTRAS` entry; a new GSX
client a `GSX_CLIENTS` entry; a `DESCRIBE` line describes it in the READMEs.

## Make them

1. **Check nothing has the disks loaded.** A script may rebuild projects
   (writing their `work/` disks) and replaces the demo disks. Run
   `monitor {command: "SHOW MOUNTS"}` on the altairsim and pascal100 MCP
   servers, and `ps` for a pascal100 or altairsim the owner runs in a
   terminal. Close out any session on a `work/` or `demodisk/` disk.
2. Run one or all:

   ```bash
   tools/demodisks.sh                 # all five (about 3.5 min without rebuilds)
   tools/demodisk.py                  # 8080/ and z80/ (seconds)
   tools/demodisk.py --cpu 8080       # one of them (--cpu repeats; 8085 also works)
   tools/gsxdemodisk.py [--cpu z80]   # gsx80/ (8080 by default)
   tools/demodisk86.py [--only x86|gsx86]   # x86/ and gsx86/ (about 3 min)
   ```

   - `--build` rebuilds every project first; otherwise only a project whose
     `build/` has no program, or whose `src/`/`include/` (x86: `src/` or
     `cz86gfx.version`) is newer, is rebuilt.
   - `--verbose` echoes the CP/M session.
   - The scripts share `demodisk/.lock`; only one runs at a time. Each makes
     its disks in `demodisk/.build-<name>/` and moves them into place only
     after the session and the disk check pass, so a failure keeps the old
     machine.
   - The first run after the change from the old flat layout deletes the
     old top-level files (`CADZILLA.DSK`, `GSXDEMO.DSK`, `CADZ86*.DSK`, their
     tomls and logs); hand-made files there are kept.
3. Read what it prints: each section's files, any `left off` and `warning`
   lines (pass these on), and `boot it:` lines. Exit 0 made, 1 a build or
   session failed (the error lines, then the transcript `demodisk/<dir>/<NAME>.LOG`
   or a project's `build/<NAME>.LOG`), 2 a setup error.

## Boot them

A person runs, in the directory (or a copy of it):

```
altairsim cadzilla.toml              # 8080/, z80/, gsx80/  -> A0>
pascal100 cadzilla86.toml            # x86/, gsx86/         -> A>
```

On gsx86: `B:`, `GRAPHICS`, then `GSXTEST`, `GRAPH` or `DRAW`, all at B:
(`B:DRAW` from A: can't find DR Draw's overlays). On x86's `cadzilla88` the
programs are on B:.

Over MCP:
- altairsim: `monitor {command: "CONFIG LOAD <repo>/demodisk/8080/cadzilla.toml"}`,
  `run {from: 0xFF00, until: "A0>"}`, then e.g.
  `run {input: "DXFVIEW TEST\r", timeout_ms: 60000}`.
- pascal100: as `cadzilla-pascal100` says, cadzilla86 with
  `run {from: 1048560, until: "A>"}`, cadzilla286 and cadzilla88 with
  `run {until: "A>"}`. The MCP server must run a pascal100 with mouse capture,
  or CONFIG LOAD fails with `unknown option 'capture'`.

To check a picture, `snapshot` it and render it with
`tools/altairsim/scripts/cadzilla_png.py <snap> <out.png>`.

Running programs writes to the images, as on any CP/M disk; the next run of
the script makes them again.

**Close the session out** when done: back at the prompt, `run` with no input
until idle, UNMOUNT every drive (`dsk0:drive0`; pascal100 `fd0:drive0`,
`fd0:drive1`), then `DISPLAY CLOSE`. Unmounting while the BIOS is still
flushing leaves a bad sector; `tools/altairsim/scripts/check_dsk.py` (8-bit)
or `tools/pascal100/scripts/check_dsk86.py` finds one.

## The real hardware

The 8-bit disks are 8MB Altair images: the real Altair boots a **copy** of
one through the FDC+ serial disk server (skill `cadzilla-fdcsds-serve`). The
real Altair is an 8080, so serve `8080/` or `gsx80/`, not `z80/`. The x86
disks are CompuPro Disk 1 8-inch floppy images for pascal100; the FDC+ can't
serve them.
