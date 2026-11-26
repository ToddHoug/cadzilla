# pascal100: CADzilla on a 16-bit IEEE 696 bus (CP/M-86)

altairsim (`tools/altairsim/`) models the 8-bit Altair: an 8080/8085/Z80 with
8-bit I/O, running CP/M 2.2. It can't exercise the CADzilla's 16-bit side:
SW1-6 (`host_bus`, the ACRTC's 16-bit MPU mode) and SW1-7 (`io_decode`, 16-bit
I/O address decode).

**pascal100** is altairsim's IEEE 696 sibling. It has 24-bit memory, 16-bit I/O
addresses, 16-bit transfers (SIXTN*), and 8086 and 80286 CPU boards. Its
`cadzilla` board model has both straps. Its `--mcp` server has the same 37 tools
as altairsim's, so the session flow is the one you know, with a different
machine. Use it for 8086 / CP/M-86 / 16-bit work. All 8-bit CP/M 2.2 work stays
on altairsim.

Skill: `cadzilla-pascal100`.

## Layout

```
tools/pascal100/
  pristine/                  read-only masters -- never boot, CONFIG LOAD or MOUNT here
    cadzilla86.toml          the whole machine (adapted from pascal100's examples/cadzilla86)
    cadzilla86-real.toml     delta: 8 MHz wall-clock 8086, cad0 draw_rate = "real"
    CPM86SYS.DSK             A: CompuPro CP/M-86 1.1 + ASM86, GENCMD, DDT86, PIP, ED,
                             SUBMIT, R/W/HDIR.CMD
    EMPTY.DSK                B: blank (all E5), copied as SCRATCH.DSK
  scripts/
    sync_pristine.sh         pristine -> a work/ dir (+ the project's machine.toml)
    p100session.py           headless driver: smoke, exec (built on cpmsession.py)
    check_dsk86.py           directory sanity check of the 8" images
```

## The machine

| Board | id | Where | What |
|---|---|---|---|
| CompuPro CPU 86/87 | `cpu` | | 8086, no 8087, flat out (`clock_hz = 0`) |
| Interfacer 1 | `if1` | 00-01 | console (channel A) |
| Disk 1 | `fd0` | C0 | `drive0` = A:, `drive1` = B:; boot routine 0 |
| System Support 1 | `ss1` | 50-5F | clock (`CLOCK`, `TOD`) |
| CADzilla | `cad0` | 70-77 | `host_bus = "16"`, `io_decode = "8"`, `mode = "1024x768"` |
| host bridge | `hb0` | B0 | `R.CMD`, `W.CMD`, `HDIR.CMD` |
| memory | `mem0` | | 1 MB RAM |

**Disks.** The disks are CompuPro 8" double density, 625,920 bytes each: track 0
is 26×128, tracks 1-76 are 8×1024, with 2K blocks and 128 directory entries. They
are raw sector images with no checksums, and cpmtools/libdsk can't read them.
`check_dsk86.py` checks the directory.

## One-time setup

The binary is `~/Projects/Open_Source/pascal100/build/pascal100`. Scripts find
it as `$PASCAL100`, then on `PATH`, then at that path. Register the MCP server
from the repo root, in local scope like altairsim, because the path is
machine-specific:

```bash
claude mcp add pascal100 -- /home/thoug/Projects/Open_Source/pascal100/build/pascal100 -n --mcp
```

- `-n` starts on an empty backplane: no disks, nothing to write. The first step
  of every session is `CONFIG LOAD` of a work machine.
- The tools are `mcp__pascal100__*`. They appear only in a session started
  after registering.
- Load only the servers a task needs: altairsim and pascal100 both cost context.

## A work/ directory

A project gets its own `work/`, exactly as with altairsim (gitignored under
`software/*/*/work/`):

```bash
tools/pascal100/scripts/sync_pristine.sh software/<toolchain>/<name>/work
tools/pascal100/scripts/sync_pristine.sh --machine-only software/<toolchain>/<name>/work
```

The second form keeps the disks and refreshes only the machine files.

| work/ file | What it is |
|---|---|
| `cadzilla86-base.toml` | a copy of the pristine machine |
| `cadzilla86.toml` | **the one to load**: `base = "cadzilla86-base.toml"` plus the project's `machine.toml` overlay |
| `cadzilla86-real.toml` | the real-time delta on top of `cadzilla86.toml` |
| `CPM86SYS.DSK`, `SCRATCH.DSK` | the A: and B: disks |

**Why `base`.** pascal100 refuses a board id used twice in one file, so the
overlay can't be appended to the machine as altairsim's is. It sits in a file
whose `base` is the copy. The overlay is `[[board]]` tables only, e.g.:

```toml
[[board]]
id       = "cad0"
mode     = "640x480"
host_bus = "8"
```

## A session over MCP

```
monitor {command: "SHOW MOUNTS"}                         # nothing from pristine/
monitor {command: "CONFIG LOAD <repo>/software/<tc>/<name>/work/cadzilla86.toml"}
run {from: 1048560, until: "A>", timeout_ms: 15000}      # FFFF0; `from` is decimal
monitor {command: "SET hb0 HOSTDIR=<repo>/software/<tc>/<name>/src"}
run {input: "R FOO.A86\r", until: "A>"}
run {input: "ASM86 FOO\r", until: "A>", timeout_ms: 60000}
run {input: "GENCMD FOO\r", until: "A>"}
run {input: "FOO\r", until: "A>", timeout_ms: 20000}
board_get {id: "cad0"}                                   # wiring ok? picture? status?
monitor {command: "SET hb0 HOSTDIR=<repo>/software/<tc>/<name>/build"}
run {input: "W FOO.CMD\r", until: "A>"}
run {input: "W FOO.LST T\r", until: "A>"}
```

The ASM86/GENCMD lines are only an illustration. The x86 toolchain's own skill
will define the build.

**R and W** work like altairsim's: the same host bridge protocol and the same
8.3 rules. A drive prefix works on the CP/M side (`R FOO.BIN B:FOO.BIN`,
`W B:FOO.BIN`). `B` or `T` forces binary or text. `HDIR` lists the host folder.

**Ending a session** is the same as on altairsim, and is never optional:

```
run {timeout_ms: 5000}                 # repeat until stopped: "idle" with no output
monitor {command: "UNMOUNT fd0:drive0"}
monitor {command: "UNMOUNT fd0:drive1"}
```

Then run `tools/pascal100/scripts/check_dsk86.py <work>/*.DSK`. It should print
`ok` for every image. `git status tools/pascal100/pristine` must stay clean.

## Headless

```bash
tools/pascal100/scripts/p100session.py smoke <work-dir>
tools/pascal100/scripts/p100session.py exec <work-dir> "DIR" "STAT B:" [--hostdir DIR]
```

- `smoke` boots, lists both drives, round-trips a file through `R`/`W`, and
  closes.
- `exec` types the given commands and prints the transcript. Transcripts go to
  `<work>/SMOKE.LOG` and `<work>/EXEC.LOG`.
- `P100Session` is cpmsession's `Session` with pascal100's binary, prompt, boot
  address and drives. A toolchain build adds a `build` command here.
- **Never run it on a `work/` that the MCP server has loaded.**

## The CADzilla in 16-bit mode

| Port | Access |
|---|---|
| `70` | ACRTC address (OUT) / status (IN): **byte** I/O |
| `71` | MODE register, OUT only |
| `72` | ACRTC data and FIFOs: **word** I/O, `OUT DX,AX` / `IN AX,DX` with `DX = 72H`, one SIXTN* cycle, AL at 72 |
| `74`-`77` | Bt453, byte I/O |

```
        MOV     DX,70H
        MOV     AL,84H          ; HDR
        OUT     DX,AL
        MOV     DL,72H
        MOV     AX,093FH
        OUT     DX,AX
```

- With `host_bus = "16"`, a **byte** OUT to 72 puts `FF` in the register's high
  byte.
- The monitor's `OUT` is byte I/O, so a recipe typed at the monitor needs a
  `host_bus = "8"` overlay.
- `host_bus` takes effect at the ACRTC's next reset.
- `io_decode = "16"` makes the board ignore any port whose A8-A15 aren't 00.

## Differences from altairsim

| | altairsim | pascal100 |
|---|---|---|
| work machine | `work/cadzilla.toml` (pristine + appended overlay) | `work/cadzilla86.toml` (`base` + overlay) |
| boot | `run {from: 65280, until: "A0>"}` (FF00) | `run {from: 1048560, until: "A>"}` (FFFF0) |
| prompt | `A0>` | `A>` |
| drives | `dsk0:drive0/1` | `fd0:drive0/1` |
| programs | `.COM` | `.CMD` (GENCMD); `R`/`W`/`HDIR` are `.CMD` |
| disk check | `check_dsk.py` (88-DCDD checksums) | `check_dsk86.py` (directory) |
| CPU id | `cpu0` | `cpu` |
| addresses | `who.addr` 0-FFFF, 8-bit ports | 0-FFFFFF; 16-bit ports; `disasm` takes `segment` |
| display | `snapshot` holds the frame | `snapshot` is machine state only: check `board_get cad0` |
