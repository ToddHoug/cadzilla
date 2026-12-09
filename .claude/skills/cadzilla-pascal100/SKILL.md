---
name: cadzilla-pascal100
description: Runs and debugs CADzilla software on pascal100, the IEEE 696 (16-bit S-100) sibling of altairsim -- an 8086 CompuPro CPU 86/87 booting CompuPro CP/M-86 1.1 with the CADzilla board in 16-bit mode (host_bus SW1-6, io_decode SW1-7, word OUT DX,AX to the ACRTC at 72H), an 80286 under CP/M-86 or Concurrent DOS, or an 8088 (CPU 8085/88) under CP/M 8-16 whose 8-bit bus splits a word OUT into two byte cycles -- on a project's own work/ copy of the tracked pristine machines (cadzilla86, cadzilla286, cadzilla286cd, cadzilla88), driven through the pascal100 MCP server (mcp__pascal100__* tools) or headlessly with tools/pascal100/scripts/p100session.py. Use this whenever the user mentions pascal100, IEEE 696, the 16-bit bus, 16-bit I/O, the 8086/8088/80286, the CPU 8085/88, CP/M-86, CP/M 8-16, ASM86, GENCMD, DDT86, .CMD or .A86 files, the cadzilla86/cadzilla286/cadzilla286cd/cadzilla88 machines, host_bus or io_decode, 8-bit versus 16-bit host bus detection, or wants to run, test or debug something "on the 16-bit machine" or "under CP/M-86", or to run a program built by the x86 toolchain (software/x86/: cadzilla-build-x86 builds on this skill). For 8-bit CP/M 2.2 work on altairsim use the cadzilla-build-* skills (asm, m80, rmac, z88dk, zcc) instead.
---

# CADzilla on pascal100 (CP/M-86, 16-bit bus)

pascal100 runs the CADzilla on a 16-bit IEEE 696 bus. Use it the same way as
altairsim: a tracked, read-only pristine machine; each project's own `work/`
copy; the MCP server for running and debugging; a headless driver for scripted
runs. `tools/pascal100/README.md` has the background. This file is the working
procedure.

## 0. Before touching the emulator

- **The tools must be loaded.** Check for `mcp__pascal100__run`. If it is
  missing, point the user at the README's "One-time setup" (`claude mcp add
  pascal100 -- …/pascal100 -n --mcp`, then a new session). Don't guess at setup.
  For a scripted run without MCP, use `p100session.py` (below).
- **Pick the `work/`.** For a project that is `software/<tc>/<name>/work/`;
  for a throwaway run, a directory in the scratchpad.
- **Make or refresh it** with `tools/pascal100/scripts/sync_pristine.sh <work>`.
  `--machine-only` keeps the disks. A full sync resets the disks to pristine and
  discards everything built there, so ask first if the `work/` already exists.
  cadzilla88 also needs `--88`, which copies its two CP/M 8-16 disks from the
  pascal100 checkout (`$CPM816_DIR`, default
  `~/Projects/Open_Source/pascal100/examples/cpm8-16`); with `--machine-only` only
  when they are missing or older.
- **Never** `CONFIG LOAD`, `MOUNT` or boot anything under
  `tools/pascal100/pristine/`. If `SHOW MOUNTS` names pristine, stop and reload
  the work machine. A write-protect error means you are on the wrong path:
  never fix it with `chmod`.
- **One writer per disk.** Never run `p100session.py` on a `work/` that the MCP
  server has loaded. Close the MCP session first (step 4).

## 1. Load the work machine and boot

A `work/` has four run machines. Two are CompuPro CP/M-86 1.1 on the same
`CPM86SYS.DSK` (A:) and `SCRATCH.DSK` (B:); the third is Concurrent DOS 8-16 4.1
from `CDOS1FD.DSK` (A:), with that same `CPM86SYS.DSK` as B:; the fourth is CP/M 8-16
1.1PD on an 8088, from a Q540 hard disk (`CPM816HD.DSK`, A:-E:) and its boot floppy
(`CPM816FD.DSK`, F:), with `CPM86SYS.DSK` as G:. So a program a build put on
`CPM86SYS.DSK` runs on all four (`B:<NAME>` under Concurrent DOS, `G:<NAME>` under
CP/M 8-16):

| Machine | System, CPU | Console | CADzilla | Boot | Prompt |
|---|---|---|---|---|---|
| `cadzilla86.toml` (default) | CP/M-86 1.1, CPU 86/87 (8086) | Interfacer 1 | `io_decode = "8"` | `run {from: 1048560, until: "A>"}` | `A>` |
| `cadzilla286.toml` | CP/M-86 1.1, CPU 286 (80286) | Interfacer 4, user 7 (Disk 1 routine 3) | `io_decode = "16"` | `run {until: "A>"}` (no `from`) | `A>` |
| `cadzilla286cd.toml` | Concurrent DOS 8-16 4.1, CPU 286 | Interfacer 4, user 7 (console 0) | `io_decode = "16"` | `run {until: "0A>", timeout_ms: 30000}` (no `from`) | `0A>` |
| `cadzilla88.toml` | CP/M 8-16 1.1PD, CPU 8085/88 (8088) | Interfacer 1 (Disk 1 routine 4) | `io_decode = "8"` | `run {until: "A>", timeout_ms: 30000}` (no `from`) | `A>` |

**cadzilla286cd never goes idle** (the Concurrent DOS dispatcher always runs):
close it with `run {timeout_ms: 2000}`, then the unmounts (step 4). Its programs are
`B:<NAME>`; the commands (`DIR`, `SDIR`, `PIP`, `STAT`, `R`, `W`, `HDIR`, `ED`,
`DDT86`, ...) are on A: with the SYS attribute and run from any drive.

**cadzilla88** is the 8-bit-bus case: the 8088 never asserts sXTRQ*, so a word
`OUT DX,AX` to 72H is a byte cycle at 72H (low byte) then one at 73H (high byte),
which the board doesn't decode. With the base `host_bus = "16"` the ACRTC takes the
first as the word FF*nn* (CER is set), so a program that must draw on it needs a
`host_bus = "8"` overlay and byte I/O at 72H, high byte first. Its programs are
`G:<NAME>` (no `R` needed); A: holds CP/M 8-16's commands (`R`, `W`, `HDIR`,
`DDT86`, `PIP`, `STAT`, ...), and B:-E: are empty hard disk drives. The 8085 starts
it: `CONFIG LOAD` sets its PC to 0000 and the Disk 1 boot ROM hands the bus to the
8088.

```
monitor {command: "SHOW MOUNTS"}
monitor {command: "CONFIG LOAD <abs>/work/cadzilla86.toml"}
run {from: 1048560, until: "A>", timeout_ms: 15000}
```

- Load `<machine>.toml`: the pristine machine with the project's
  `machine.toml` merged in (the lines it set end with `# overlay`). A
  `<machine>-base.toml` is from the old layout; the next sync removes it.
- `from` is decimal: 1048560 = FFFF0, the 8086 reset address. `--mcp` doesn't
  run the machine's `startup`; `CONFIG LOAD` only sets the PC there. On
  cadzilla286 `CONFIG LOAD` leaves the 80286 at its own reset state (first
  fetch 0FFFF0), so plain `run` boots it.
- The prompt is **`A>`**, not altairsim's `A0>`. The boot ends at
  `Total Memory: 1 MEGABYTE` and then `A>`.
- **A server from an earlier session** may still hold a booted guest whose disks
  were unmounted. Check `SHOW MOUNTS` and `regs`. If `fd0:drive0` isn't this
  `work/`'s `CPM86SYS.DSK`, `CONFIG LOAD` again and boot clean. Never `MOUNT` a
  disk under a running CP/M.
- For real-time pacing, `CONFIG LOAD <abs>/work/cadzilla86-real.toml` (or
  `cadzilla286-real.toml`, `cadzilla286cd-real.toml`, `cadzilla88-real.toml`) instead:
  an 8 MHz CPU (cadzilla88: 8 MHz 8088, 6 MHz 8085) and `draw_rate = "real"`. Use it
  for running, not for assembling.

## 2. Move files, run, check the board

```
monitor {command: "SET hb0 HOSTDIR=<abs dir>"}
run {input: "R FOO.A86\r", until: "A>"}          # host -> A:  (R *.A86, R x B:X also work)
run {input: "FOO\r", until: "A>", timeout_ms: 20000}
run {input: "W FOO.CMD\r", until: "A>"}          # binary by extension; add T or B to force
board_get {id: "cad0"}
```

- `R`, `W` and `HDIR` are `.CMD` programs on A:. They use the same host bridge
  as altairsim's `.COM` versions, with the same 8.3 and uppercase rules. Use
  absolute `HOSTDIR` paths.
- On the CP/M-86 disk you have `ASM86`, `GENCMD`, `DDT86`, `PIP`, `ED`, `STAT`,
  `SUBMIT` and `HELP`. A program is a `.CMD`.
- **Check the drawing** with `board_get cad0`:
  - `wiring` should say `ok` (8 bpp, GAI +8). Anything else names the wrong
    register.
  - `picture` gives the programmed size and position in the monitor's frame.
    pascal100 places it the way the HD63484 manual says (HDW+1 fetches,
    starting at HDS+1). The library tables are tuned to the real chip instead,
    which fetches one word more (HDW = words-2, from scope measurements on
    board B). So pascal100 reports them one 16-pixel word narrower and 16
    pixels to the left: at 1024x768, `1008x768 at (-16,0)` is correct. A
    different size or position means a timing table changed.
  - `video` should be on.
  - `status` is the ACRTC SR, and CER must be clear.
  - `snapshot` saves the cad0 frame and overlay too, as altairsim's does
    (snapshot format 6). The cad0 block is 2360563 bytes, with the frame at
    0x1A3: 8 bpp, row 0 at the top. To prove two runs drew the same (word
    against byte host-bus I/O, say), diff the cad0 blocks of two snapshots.
    Only about 18 register and host-interface bytes outside the frame and
    overlay should differ.
- **16-bit I/O.** With `host_bus = "16"` (the pristine default), write the
  ACRTC address at 70 with a byte `OUT`. Use word `OUT DX,AX` / `IN AX,DX` with
  `DX = 72H` for register and FIFO data. A byte OUT to 72 puts `FF` in the high
  byte. The Bt453 at 74-77 takes byte I/O. A project that wants 8-bit transfers
  sets `host_bus = "8"` in its `machine.toml`, which takes effect at the ACRTC's
  next reset.
- **Control keys** don't get through `run {input}`. Use
  `monitor {command: "TYPE \"\\^C\""}` (`\\^Z`, `\xHH` too). End lines with
  `\r`. A one-key answer takes no `\r`.

## 3. Debugging

- `regs`; `disasm {address: …, segment: …}`, where `segment` is the 8086
  seg:off; `step`; `mem_dump` takes 24-bit addresses.
- `breakpoints` on ports compare all 16 bits above `0xFF`. `bus_io` and
  `bus_trace` show the actual 8- or 16-bit cycles, which is the way to confirm a
  SIXTN* word transfer at 72. Each cycle has `xtrq` (the master asked for 16 bits)
  and `responder` (null: no board decoded it).
- **Checking a few instructions' bus cycles:** `DDT86 <G:>FOO.CMD` gives a code
  segment in the TPA (DDT86 alone defaults to segment 0000, which is the system on
  CP/M 8-16: don't assemble there). `A<seg>:0`, type the instructions, then `.`;
  `run {input: "G<seg>:0\r", stop_at: <linear address after them>}` and
  `bus_trace {count: 12}`. To leave DDT86 without a control key, assemble
  `MOV CX,0 / MOV DX,0 / INT E0` and `G` it (BDOS 0, back to `A>`).
- `SHOW cad0` at the monitor lists the board's settings and live values
  (`acrtc_bus`, `amode`, `olen`, `olsel`, `status`).
- If a `run` times out, call `run` again with no input. Never `reset` while the
  disk is busy.
- pascal100, like altairsim, models none of the real chip's hangs (ELPS limit,
  PAINT seeds, the stop-mode dead state). Passing here is not a pass on the
  board.

## 4. Close the session: always, unasked

```
run {timeout_ms: 5000}                    # repeat until stopped: "idle" and no output
monitor {command: "UNMOUNT fd0:drive0"}
monitor {command: "UNMOUNT fd0:drive1"}
monitor {command: "UNMOUNT hd0:drive0"}       # cadzilla88 only: its Q540
monitor {command: "DISPLAY CLOSE"}            # the video window: the server outlives the work
```

```bash
tools/pascal100/scripts/check_dsk86.py <work>/*.DSK       # every image: ok
git status --short tools/pascal100/pristine               # must be empty
```

A match on `A>` is not idle: the BIOS can still be holding a written sector.
Unmount only after an idle `run`. **On cadzilla286cd** there is no idle: wait at
`0A>` with `run {timeout_ms: 2000}` (a closed file is already on the disk), then
unmount. Close out before any other `CONFIG LOAD`, and
before handing the `work/` to `p100session.py`.

## Headless: p100session.py

```bash
tools/pascal100/scripts/p100session.py smoke <work>               # boot, A:/B:, R/W round trip
tools/pascal100/scripts/p100session.py exec <work> "DIR" "STAT B:" --hostdir <dir>
tools/pascal100/scripts/p100session.py smoke <work> --machine cadzilla286   # the 80286 machine
tools/pascal100/scripts/p100session.py exec <work> --machine cadzilla286cd "B:HELLO86"  # Concurrent DOS
tools/pascal100/scripts/p100session.py exec <work> --machine cadzilla88 "G:HELLO86"      # the 8088
```

- `P100Session` (in `p100session.py`) is `tools/altairsim/scripts/cpmsession.py`'s
  `Session` with the pascal100 binary, `A>`, `0xFFFF0` and the `fd0` drives.
  `Cpu286Session` boots cadzilla286 from its reset state; `Cpu286CdSession`
  (a `CdosSession`: `0A>`, no idle, a 2 s close) boots cadzilla286cd.
  `Cpu88Session` boots cadzilla88 from 0000, unmounts `hd0:drive0` too, and its
  smoke also lists G:; it refuses a `work/` without `CPM816FD.DSK` and
  `CPM816HD.DSK` (`sync_pristine.sh --machine-only --88`).
  `--machine` (smoke, exec) picks one from `RUN_MACHINES`; the default is
  cadzilla86.
- It takes `work/.lock`, refuses pristine mounts, always closes idle and
  unmounted, and runs `check_dsk86.py` afterwards.
- Transcripts go to `<work>/SMOKE.LOG` and `<work>/EXEC.LOG`.
- A toolchain's `build` command belongs in this script, next to `smoke` and
  `exec`.

## The x86 toolchain

The x86 toolchain (`cadzilla-build-x86`, `software/x86/`) builds CP/M-86
programs for this machine from a project's `src/<NAME>.SUB`, and puts the
`.CMD` on `A:` of the project's cadzilla86 `work/`. It has two build hosts,
which give a byte-identical `.CMD`:
- **dos** (the default): DRI's DOS-hosted RASM86 + LINKCMD, run on the host in
  DOSBox (`tools/dos86/`).
- **cdos** (`build.sh --host cdos`): DRI RASM86 1.4 + LINK86 2.02, run inside
  Concurrent DOS 8-16 on the **cdos86** build machine (`work/cdos86.toml`, made
  by `sync_pristine.sh --cdos`). Those tools need CP/M-86 Plus calls, so
  **never run them on this machine's CP/M-86 1.1**: RASM86 reads 128 bytes of
  each 1K and then halts the CPU.

`p100session.py build` is the pascal100 side of both. `tools/build.sh`,
`new_project.sh` (`--toolchain x86`) and `tools/setup.sh` know the
toolchain. CP/M-86 1.1's own `ASM86` + `GENCMD` on `A:` still work for an
absolute program typed in by hand.
