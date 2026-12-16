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

Skill: `cadzilla-pascal100`. The x86 toolchain (`software/x86/`, skill
`cadzilla-build-x86`) builds on it, from a project's `src/<NAME>.SUB`, on one
of two build hosts:
- **dos** (the default): DRI's DOS-hosted RASM86 + LINKCMD in DOSBox on the
  host (`tools/dos86/README.md`);
- **cdos** (`build.sh --host cdos`): DRI RASM86 + LINK86 inside Concurrent DOS
  8-16 on the cdos86 build machine (below).

Either way the `.CMD` is byte-identical, and it runs on every run machine:
cadzilla86 (an 8086) or cadzilla286 (an 80286), which share their disks,
cadzilla286cd (cadzilla286's boards under Concurrent DOS 8-16, with that disk as B:),
and cadzilla88 (an 8088 under CP/M 8-16, with that disk as B:).

## Layout

```
tools/pascal100/
  pristine/                  read-only masters -- never boot, CONFIG LOAD or MOUNT here
    cadzilla86.toml          the whole machine (adapted from pascal100's examples/cadzilla86)
    cadzilla86-real.toml     delta: 8 MHz wall-clock 8086, cad0 draw_rate = "real"
    cadzilla286.toml         the second run machine: CP/M-86 1.1 on a CPU 286, Disk 1,
                             Interfacer 4 console, cad0 io_decode = "16"
    cadzilla286-real.toml    delta: 8 MHz wall-clock 80286, cad0 draw_rate = "real"
    cadzilla286cd.toml       the third run machine: Concurrent DOS 8-16 4.1 on cadzilla286's
                             boards (Disk 1 and Interfacer 4 interrupts jumpered)
    cadzilla286cd-real.toml  delta: 8 MHz wall-clock 80286, cad0 draw_rate = "real"
    CDOS1FD.DSK              its A:: Concurrent DOS on an 8" floppy for the Disk 1
    cadzilla88.toml          the fourth run machine: CP/M 8-16 1.1R on a CPU 8085/88 (8088,
                             8-bit bus), floppies only
    cadzilla88-real.toml     delta: 6 MHz 8085 + 8 MHz 8088, wall-clock, cad0 draw_rate = "real"
    CPM816FD.DSK             its A:: the CP/M 8-16 1.1R System Master + R/W/HDIR.CMD
    CPM86SYS.DSK             A: CompuPro CP/M-86 1.1 + ASM86, GENCMD, DDT86, PIP, ED,
                             SUBMIT, R/W/HDIR.CMD
    EMPTY.DSK                B: blank (all E5), copied as SCRATCH.DSK
    cdos86.toml              the cdos BUILD machine: Concurrent DOS 8-16 4.1, 80286
    CDOS816.DSK              its 36 MB Q540 hard disk; DRI's CPM86PR2.ZIP tools on C:
    GSX86.DSK                GSX-86 1.3 (GRAPHICS.CMD), GSXTEST 2, DR Graph, DR Draw
    GSX86TST.DSK             DRI's GSX-86 test suite (RUN, TESTGIOS, MODETEST, SCRNxx)
  scripts/
    sync_pristine.sh         pristine -> a work/ dir: every run machine (+ the project's
                             machine.toml) and one set of disks;
                             --cdos adds the build machine
    merge_machine.py         merges a project's machine.toml into a run machine (one file)
    p100session.py           headless driver: smoke, exec (--machine), build (on cpmsession.py)
    check_dsk86.py           directory sanity check of the 8" images
    make_cdos86.py           remakes CDOS816.DSK from pascal100's disk + CPM86PR2.ZIP
    make_cdos1fd.py          makes CDOS1FD.DSK: the XIOS kit on CDOS816.DSK, rebuilt for
                             the Disk 1 machine, + our loader
    fetch_upstream.sh        fills and checks upstream/ (the GSX-86 archives, pinned SHA-256s)
    make_gsx86disk.py        makes GSX86.DSK and GSX86TST.DSK from upstream/
    install_gsx86.py         a gsx86-runtime project's work/: GRAPHICS.CMD + ASSIGN.SYS on
                             A:, copies of the GSX-86 disks (run by tools/build.sh)
    gsxshots.py              every GSXTEST screen as a PNG (ddcz86 here, or ddcz on
                             altairsim), and a pixel compare of two sets
  upstream/                  gitignored cache of the GSX-86 archives; README.md lists them
  cdos1fd/
    CDOS1LDR.A86             CDOS1FD.DSK's boot loader (track 0), RASM86 source
```

## The machines

Four run machines. Every work/ has all four machine files. cadzilla86 and cadzilla286 run
CompuPro CP/M-86 1.1 on the same disks; cadzilla286cd runs Concurrent DOS 8-16 4.1 on
cadzilla286's boards, with their system disk as its B:; cadzilla88 runs CP/M 8-16 on an 8088,
from its own floppy (`CPM816FD.DSK`), with that disk as its B:.

**The mouse.** In all four, the System Support 1's serial port (`ss1:serial`, a 2651 at
5C-5F) is a Microsoft serial mouse, `connect = "mouse?window=cad0&capture=on"`: the ddcz86 GSX-86
driver reads it (`software/x86/ddcz86/README.md`, "The mouse"). Nothing else uses the port.
- The cad0 window moves it, in picture pixels, while it has focus and the pointer is inside it.
- The monitor moves it too: `MOUSE ss1:serial MOVE 40 -20` (+dy is down), `CLICK L`,
  `CLICK R`, and `MOUSE ss1:serial` shows its power, frame and motion not yet read. Over MCP
  it is the `mouse` tool.
- With `capture=on`, a click in the cad0 window grabs the host pointer while the guest has the
  mouse powered (a GSX program running); Ctrl+Alt or losing focus lets go, and a banner, a
  terminal line and a `[Ctrl+Alt releases mouse]` title prefix say so.
- It needs a pascal100 with the `mouse` endpoint and its `capture` option (pascal100's serial
  mouse scaling and capture change, 2026-12-16, or later). An older one refuses these machine
  files.

### cadzilla86 (the default)

| Board | id | Where | What |
|---|---|---|---|
| CompuPro CPU 86/87 | `cpu` | | 8086, no 8087, flat out (`clock_hz = 0`) |
| Interfacer 1 | `if1` | 00-01 | console (channel A) |
| Disk 1 | `fd0` | C0 | `drive0` = A:, `drive1` = B:; boot routine 0 |
| System Support 1 | `ss1` | 50-5F | clock (`CLOCK`, `TOD`); serial (5C-5F) = a mouse |
| CADzilla | `cad0` | 70-77 | `host_bus = "16"`, `io_decode = "8"`, `mode = "1024x768"` |
| host bridge | `hb0` | B0 | `R.CMD`, `W.CMD`, `HDIR.CMD` |
| memory | `mem0` | | 1 MB RAM |

### cadzilla286

The boards of pascal100's `examples/cdos8-16` machine, with a Disk 1 for the
floppies. cadzilla286cd (below) is the same boards under Concurrent DOS.

| Board | id | Where | What |
|---|---|---|---|
| CompuPro CPU 286 | `cpu` | | 80286, real mode, no 80287, J3-J6 as shipped, flat out |
| Interfacer 4 | `if4` | 10-17 | users 4-7; user 7 is the console, LST: (4) and UL1: (5) not connected |
| Disk 1 | `fd0` | C0 | **routine 3**; `drive0` = A:, `drive1` = B: (the same files as cadzilla86) |
| System Support 1 | `ss1` | 50-5F | interrupt controllers, clock; serial (5C-5F) = a mouse |
| CADzilla | `cad0` | 70-77 | `host_bus = "16"`, **`io_decode = "16"`**, `mode = "1024x768"` |
| host bridge | `hb0` | B0 | `R.CMD`, `W.CMD`, `HDIR.CMD` |
| memory | `mem0` | | 1 MB RAM |

- **The console.** The 8086 code of each `builtin:DISK1` routine 0-3 ends
  `MOV CL,n`, n the routine number. The CP/M-86 1.1 BIOS keeps that as its
  option byte (`OPT_SW`), and 3 selects its Interfacer 3 code (`GBCBIOV3.A86`
  on the CP/M-86 master: the UART block at 10H, user 7 from its `bauds`
  table). The Interfacer 4 has the Interfacer 3's register map. The CPM.SYS
  on `CPM86SYS.DSK` is unchanged.
- **The boot.** `CONFIG LOAD` leaves the 80286 at its reset state; its first
  fetch is at 0FFFF0, where the Disk 1 ROM answers. Boot with
  `run {until: "A>"}`, no `from`.
- **16-bit decode.** The board answers only ports 0070-0077 (A8-A15 = 00).
  Checked in DDT86: `IN AL,DX` with DX = 0170H reads FF, with 0070H the status.
- **Board ids** are cadzilla86's, so a project's `machine.toml` (only `cad0`
  today) applies to both machines.
- **Concurrent DOS** on these boards is cadzilla286cd (below), from its own
  floppy: the Q540 image boots only through a Disk 1A and a DISK 3.

**Tested on cadzilla286** (2026-12-03, every program built with the dos host):

| Program | Result |
|---|---|
| `HELLO86` | prints, ACRTC status 23H |
| `DEMO86` | draws; `pixel at 150,150: 05H`, as on cadzilla86; `wiring ok` |
| `CZDIAG86 ALL` | 28 passed, 1 failed (RCR, which no emulator models): the same as cadzilla86 |
| `CZPTST86` | the documented pascal100 output (`PAINT . 00`, `ELPS . 00`, `EARC . C`, `CAP ... . 000 .`) |
| `AUTODM86` | all seven screens and back to 1; `Q` quits |
| `ROCKFL86` | runs, takes keys, `Q` quits |

### cadzilla286cd

cadzilla286's boards under CompuPro **Concurrent DOS 8-16 4.1**, booted by the
Disk 1 from an 8" floppy. Only jumpers differ from cadzilla286: CompuPro's XIOS
is interrupt driven, where CP/M-86 1.1's BIOS polls.

| Board | id | Where | What |
|---|---|---|---|
| CompuPro CPU 286 | `cpu` | | as cadzilla286 |
| Interfacer 4 | `if4` | 10-17 | users 4-7; **user 7 is console 0**; receive interrupts on VI2, transmit on VI3 |
| Disk 1 | `fd0` | C0 | routine 3, **765 INT on VI4**; `drive0` = A: `CDOS1FD.DSK`, `drive1` = B: `CPM86SYS.DSK` |
| System Support 1 | `ss1` | 50-5F | the 8259As, the tick (timer 0, slave IR1), clock; serial (5C-5F) = a mouse |
| CADzilla | `cad0` | 70-77 | as cadzilla286 (`io_decode = "16"`) |
| host bridge | `hb0` | B0 | `R`, `W`, `HDIR` (on A:, SYS) |
| memory | `mem0` | | 1 MB RAM |

- **Boot:** `CONFIG LOAD <work>/cadzilla286cd.toml`, then `run {until: "0A>",
  timeout_ms: 30000}` (no `from`; about 6 s). The prompt is `0A>`.
- **It never goes idle** (the dispatcher always runs): close with
  `run {timeout_ms: 2000}`, then `UNMOUNT fd0:drive0` and `fd0:drive1`.
- **Running a build:** B: is the work/'s `CPM86SYS.DSK`, where the x86
  build puts its `.CMD`; Concurrent DOS reads it as its 8" type 6 (the same
  DPB and skew). So `B:HELLO86` runs a fresh build with no copying. The
  commands on A: have the SYS attribute and run from any drive.
- **Headless:** `p100session.py smoke|exec <work> --machine cadzilla286cd`
  (`Cpu286CdSession`).

```
CompuPro XIOS Ver 4.1D
 Total Memory: 1 Megabyte
Disk 1 Controller present:
            8 inch Drives as      A: B:     C: D:
Concurrent DOS 4.1
    CompuPro CDOS V4.1 (Wotan's Eye)
0A>
```

**How it boots.** The Disk 1 ROM's routine 3 reads track 0, sectors 1-4 to
0000:0100. That is the start of our loader, `cdos1fd/CDOS1LDR.A86` (RASM86, 1.2K):
it moves itself to 9000:0000, reads the rest of track 0, sets up the Interfacer 4's
user 7 as the XIOS does, finds `CCPM.SYS` in the directory, loads it at its code
base (0060:0000) and jumps there with DS = its data base, as CompuPro's own
loader (LDCCPM) does. CompuPro's prebuilt loaders on the Q540's A:
(`LCCPM*.86`) don't fit: the serial-console one (`LCCPMP18.86`) never
initializes the UART it writes to, so its first character waits forever.

**The system.** `CCPM.SYS` is built from the Q540's XIOS 4.1D kit (D:) with
GENCCPM, changed for these boards: 8" floppies only (A:-D:); no DISK 3, PC
Video or SPUZ; one console (console 0 = usart 8 = Interfacer 4 user 7, the
VANILLA terminal table); two printers (users 4, 5) and one auxiliary device
(user 6); and the Disk 1 taken as a Disk 1. Its own test can't tell: it waits
for board status bit 0 to read 0, which pascal100's Disk 1 does at once. The
floppy driver needs nothing else for a Disk 1: drive ready comes from the
765, not the Disk 1A's status bits, and a Disk 1A-only OUT to C0 is not decoded.
`make_cdos1fd.py`'s `KIT_PATCHES` list each change and why.

**Tested on cadzilla286cd** (2026-12-03, the pristine floppy; programs built by
`tools/build.sh` with the dos host, run from B: with `p100session.py exec
--machine cadzilla286cd`; `cadzilla286cd-real.toml` boots in 6.8 s and runs
`HELLO86`):

| Program | Result |
|---|---|
| `HELLO86` | prints, ACRTC status 23H |
| `DEMO86` | `pixel at 150,150: 05H`, as on cadzilla86; `wiring ok` |
| `CZDIAG86 ALL` | 28 passed, 1 failed (RCR): the same as CP/M-86 |
| `AUTODM86` | 1024x768; all seven screens and back to 1 in 45 s; `Q` quits (`AUTODM86 done.`) |
| `ROCKFL86` | runs, takes keys, `Q` quits (`ROCKFL86 over.`) |
| `DIR`, `SDIR`, `SHOW`, `R`, `W`, `HDIR` | work; `DIR B:` lists the CP/M-86 disk |

**Disks.** The disks are CompuPro 8" double density, 625,920 bytes each: track 0
is 26×128, tracks 1-76 are 8×1024, with 2K blocks and 128 directory entries. They
are raw sector images with no checksums, and cpmtools/libdsk can't read them.
`check_dsk86.py` checks the directory.

### cadzilla88

The 8-bit-bus case. pascal100's `examples/cpm8-16` machine with its Disk 3 and Q540 taken
out, booting CompuPro CP/M 8-16 1.1R from a floppy, with cadzilla86's `cad0`. Like
cadzilla86, it has two floppies and no hard disk. The 8088 never asserts sXTRQ*, so the
board never answers SIXTN*: a word `OUT DX,AX` to 72H is two byte cycles, 72H then 73H.

| Board | id | Where | What |
|---|---|---|---|
| CompuPro CPU 8085/88 | `cpu` | FD | the 8085 starts; the boot hands the bus to the 8088. Flat out |
| Interfacer 1 | `if1` | 00-01 | console (channel A, `rs232_inputs = "open"`) |
| Disk 1 | `fd0` | C0 | **routine 4**; `drive0` = A: `CPM816FD.DSK`, `drive1` = B: the work/'s `CPM86SYS.DSK` |
| System Support 1 | `ss1` | 50-5F | clock; serial (5C-5F) = a mouse |
| CADzilla | `cad0` | 70-77 | as cadzilla86: `host_bus = "16"`, `io_decode = "8"`, `mode = "1024x768"` |
| host bridge | `hb0` | B0 | `R`, `W`, `HDIR` (on A: and B:) |
| memory | `mem0` | | 1 MB RAM |

- **The system disk.** `CPM816FD.DSK` (8" double sided, 1,256,704 bytes) is tracked in
  `pristine/` and synced like `CDOS1FD.DSK`. It is the CompuPro CP/M 8-16 1.1R System
  Master from pascal100's `tests/media/compupro/CPM816.DSK` (DRI and CompuPro files only),
  with `R.CMD`, `W.CMD` and `HDIR.CMD` PIP'd onto it from `CPM86SYS.DSK`. Its `CPM.SYS` is
  CompuPro's floppy-only system. pascal100's example boots 1.1PD (`CPM340.SYS`) instead, which
  needs the Disk 3 and stops at `NO DISK3 BOARD RESPONDING!!` without one. A work/ synced
  before the change also holds the old 37 MB `CPM816HD.DSK`: the next `sync_pristine.sh`
  deletes it and replaces the 1.1PD `CPM816FD.DSK`. `p100session.py` refuses cadzilla88
  without `CPM816FD.DSK`.
- **A build runs from B:, as it is.** CP/M 8-16's BIOS reads and writes the work/'s CP/M-86
  disk in the second floppy drive with no help: `DIR B:` lists it and `B:HELLO86` runs. So
  no `R` is needed: the `.CMD` a build puts on `CPM86SYS.DSK` is already on B:.
- **Boot:** `CONFIG LOAD <work>/cadzilla88.toml` (its `startup` sets PC 0000 for the 8085),
  then `run {until: "A>", timeout_ms: 30000}` (no `from`; well under a second). The prompt is `A>`.
- **Close** as cadzilla86: an idle `run`, then `UNMOUNT fd0:drive0` and `fd0:drive1`.
- **Headless:** `p100session.py smoke|exec <work> --machine cadzilla88` (`Cpu88Session`).
- **host_bus.** The base is cadzilla86's `"16"`, which an 8088 can't drive: the byte at 72H
  reaches the chip as the word FF*nn*, and the byte at 73H isn't decoded. A driver that
  works on this CPU needs a `host_bus = "8"` overlay and byte I/O at 72H, high byte first.
  cz86gfx 1.8 and later pick byte I/O by themselves (`CZBUS`), and with `"16"` print
  `CZMBUS` and exit. To try 8 over MCP: `CONFIG LOAD`, `SET cad0 host_bus=8`,
  `reset {kind: "bus"}`, then boot. A SET alone waits for the ACRTC's next reset.

**Checked** (2026-12-09, `software/x86/hello86/work`, on the 1.1R floppy): smoke passes;
`exec B:HELLO86` prints `ACRTC status: 23H`; on the demo disk (`host_bus = "8"`),
`B:CZPTST86` prints its documented results. Earlier, with the Disk 3:
`cadzilla88-real.toml` boots and runs HELLO86, and a word OUT, in DDT86:

```
MOV DX,72 / MOV AX,1234 / OUT DX,AX         -> bus_trace:
iowrite 0072 data 34  xtrq false  responder cad0
iowrite 0073 data 12  xtrq false  responder (none)
```

and the ACRTC status became A3H (CER): with `host_bus = "16"` it took FF34H as a command.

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
| `cadzilla86.toml` | **the one to load**: the pristine machine with the project's `machine.toml` overlay merged in, one file |
| `cadzilla86-real.toml` | the real-time delta on top of `cadzilla86.toml` |
| `cadzilla286.toml`, `cadzilla286-real.toml` | the same two for cadzilla286 |
| `cadzilla286cd.toml`, `cadzilla286cd-real.toml` | the same two for cadzilla286cd |
| `CPM86SYS.DSK`, `SCRATCH.DSK` | the A: and B: disks (`CPM86SYS.DSK` is cadzilla286cd's B:) |
| `CDOS1FD.DSK` | cadzilla286cd's A:, the Concurrent DOS floppy; `--machine-only` copies it when missing or older than pristine's |
| `cadzilla88.toml`, `cadzilla88-real.toml` | the same two for cadzilla88 |
| `CPM816FD.DSK` | cadzilla88's A:, the CP/M 8-16 floppy; `--machine-only` copies it when missing or older than pristine's |

**The merge.** pascal100 refuses a board id used twice in one file, so the
overlay can't be appended to the machine as altairsim's is.
`scripts/merge_machine.py` merges it, as text, so the comments and
pascal100's bare-hex values (`port = C0`) stay:
- each overlay key replaces that key in the board with the same `id`, or is
  added to the board;
- a `[board.<sub>]` table does the same in that sub-table, or adds it;
- a `[[board]]` with an id the machine lacks, and a `type`, adds a board;
- `[[board.<sub>]]` (e.g. `[[board.drive]]`) is refused.

Every line it set ends with `# overlay`. (Work dirs made before the merge had a
`<m>-base.toml` that `<m>.toml` named in `base`; a sync removes it.) The
overlay is `[[board]]` tables only, e.g.:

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

The ASM86/GENCMD lines are only an illustration: they are CP/M-86 1.1's own
absolute assembler. The x86 toolchain builds relocatable code
with RASM86 + LINK86 instead. See below and its skill.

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

## The cdos86 build machine (`--host cdos`)

DRI's newer CP/M-86 tools in `CPM86PR2.ZIP` are RASM86 1.4, LINK86 2.02,
LIB86 1.3, XREF86 1.1 and LU86 1.3. They were built for CP/M-86 Plus and
Concurrent DOS, and **they do not work on the cadzilla86 machine's CP/M-86
1.1**:
- RASM86 reads its source 8 records at a time with BDOS function 44
  (multi-sector count), which 1.1 doesn't have. On 1.1 it gets only the first
  128 bytes of each 1K, so a source over 128 bytes loses symbols.
- RASM86 ends with function 143 (terminate). That call returns on 1.1, and
  the program falls into its `HLT`, which stops the CPU.
- LINK86 says `NO FILE` for an `.OBJ` that is on the disk.

They build on **cdos86**: pascal100's Concurrent DOS 8-16 4.1 example (CPU
286, Disk 3 + Quantum Q540, Interfacer 4s, SPUZ, PC Video), whose BDOS has
those calls. The `.CMD` they write runs on cadzilla86 and is byte-identical to
the DOSBox build's (`build.sh --verify` checks it).

| | cadzilla86 (runs) | cdos86 (builds) |
|---|---|---|
| machine | `work/cadzilla86.toml` | `work/cdos86.toml` (no overlay) |
| system | CompuPro CP/M-86 1.1, 8086 | CompuPro Concurrent DOS 8-16 4.1, 80286 |
| boot | `run {from: 1048560, until: "A>"}` | `run {until: "0A>", timeout_ms: 60000}` (about 9.5 s), then `\r` |
| prompt | `A>` | `0A>` (user 0); `0C>` on the build drive |
| disks | `fd0:drive0/1` | `hd0:drive0` = `A:`-`E:` |
| console | Interfacer 1 channel A | tty1 (Interfacer 4, user 7) |
| close | idle `run`, then unmount | **never idle** (its dispatcher always runs): wait 2 s, unmount |

The drives on `CDOS816.DSK`:
- `A:` the system. R, W and HDIR are among its SYS commands, which run from any
  drive. Its own RASM86 1.2 and LINK86 are older; use `C:`'s.
- `B:` the example's demos.
- `C:` the build drive: the zip's eight files (`RASM86`, `LINK86`, `LIB86`,
  `XREF86`, `LU`, `ASM86`, `INDEXER`, `READ.ME`). A build puts the project's
  files there too, about 10 MB free.
- `D:` the XIOS kit. `E:` is empty.

**Where it came from.** `make_cdos86.py [<CPM86PR2.ZIP>]` makes
`pristine/CDOS816.DSK`:
1. It checks pinned SHA-256s of the zip, pascal100's
   `examples/cdos8-16/cdos816.dsk` (commit `8bd69fc`, 2026-11-21, SHA-256
   `6657a3c6...81eb77`) and every file.
2. It boots `cdos86.toml` on a copy and `R`s the files onto `C:`, then `W`s
   them back and compares them.
3. It erases `A:AUTO.BAT`. That file ran `SPZ` (the SPUZ manager) and
   `PRINTMGR START 0 1 2` on console 0 at every boot. A build needs neither,
   and dropping it cuts the boot from 12.8 s to about 9.5 s. Assembly speed is
   the same with or without them. The rest of the boot is the loader (about
   3.7 s), reading `CCPM.SYS` (3 s) and system start-up (2.5 s).
4. Only then does it write the disk.

Two runs give the same image (SHA-256 `97e735e2...898096`). It takes about
60 s. `cdos86.toml` is pascal100's `cdos816-console.toml` with the printers
disconnected (pascal100 is MIT licensed).

| `CPM86PR2.ZIP` file | Version | SHA-256 |
|---|---|---|
| `RASM86.CMD` | 1.4 (04-Feb-87) | `f804b187e87025e322c010b4b1a652f700ad71a0b6e61010a1f29216ac04d8be` |
| `LINK86.CMD` | 2.02 | `ce751ad09c09db8a835372d2de658c15d361e87051766883e8a3a7c2299d1166` |
| `LIB86.CMD` | 1.3 | `f000150df1155ff89f70fe1e32653ccfd8b64b7af716e093e82559a6b00220b0` |
| `XREF86.CMD` | 1.1 | `663e8b41dc16d9ce1787213b32734af48cecddc45394b936a9133414dcd61fd7` |
| `LU.CMD` | LU86 1.3 | `37c113c7bc325c928d8c9aa076dafbe5a46c6ecf7bfa7c7dea7a0ce0a0db2c39` |
| `ASM86.CMD` | 1.1 | `81d433825956d150b6a6bca1b3e2284dde5f81f66c78ad57c942a8920473541c` |
| `INDEXER.CMD` | 3.0 | `a86e3a209b5ce5733ad7ce58e40c5e2a625efb5cb157a700a1439bf913c07dfc` |
| `READ.ME` | | `fe36b5000488c8adb7ab57116cecc7bb8defa209f149c515e4d31551b8102fc0` |

The zip itself is `9afc67da8ad55c76f9b9abdfa07add13a345eb4c2cedd0b9007c70fe451bfece`.

**Where the zip came from.**
- **Source:** it is inside `tools86.zip`, "MISC. UTILITIES" on the Unofficial
  CP/M Web Site: <http://www.cpm.z80.de/download/tools86.zip>, mirrored at
  <https://cpm.retropc.se/cpm/download/tools86.zip>.
- **Fetching it:** `tools/dos86/fetch_upstream.sh` downloads it into the
  gitignored `tools/dos86/upstream/` and checks every pin. The provenance is
  in `tools/dos86/upstream/README.md`.
- **In the repo:** the zip is not tracked. Its files are on `C:` of the
  tracked `pristine/CDOS816.DSK`, so a clone needs it only to re-make that
  disk. `make_cdos86.py`, given no zip, runs the fetch and uses the
  cache's copy.
- **Licence:** public domain (Digital Research).

**A work/ with it.** `sync_pristine.sh --cdos <work>` copies `cdos86.toml` and
`CDOS816.DSK` beside the cadzilla86 files. `--machine-only --cdos` rewrites
`cdos86.toml`, and copies the disk again when it is missing or older than
pristine's. It is only a build disk: every build `R`s `src/` onto it and `W`s
the outputs off it. `tools/build.sh` does this for a `--host cdos` or `--verify` build. Each work/ holds its own 36 MB copy.

**By hand over MCP** (one machine per server at a time; close one before
`CONFIG LOAD` of the other):

```
monitor {command: "CONFIG LOAD <abs>/work/cdos86.toml"}
run {until: "0A>", timeout_ms: 60000}
run {input: "\r", until: "0A>"}
run {input: "C:\r", until: "0C>"}
monitor {command: "SET hb0 HOSTDIR=<abs>/src"}
run {input: "R *.*\r", until: "0C>"}
run {input: "RASM86 FOO\r", until: "0C>", timeout_ms: 60000}
run {input: "LINK86 FOO\r", until: "0C>", timeout_ms: 60000}
...
run {timeout_ms: 2000}
monitor {command: "UNMOUNT hd0:drive0"}
```

`check_dsk86.py` doesn't know the hard disk's format, so there is no disk check
after a cdos86 session.

## The Concurrent DOS floppy: `make_cdos1fd.py`

```bash
tools/pascal100/scripts/make_cdos1fd.py               # --host cdos: about 42 min
tools/pascal100/scripts/make_cdos1fd.py --host dos --out /tmp/X.DSK   # about 5 min
```

It makes `pristine/CDOS1FD.DSK` (read-only), cadzilla286cd's A:, on copies in a
temporary folder:
1. It checks pinned SHA-256s: `CDOS816.DSK`, `EMPTY.DSK` and each kit file it changes.
2. It boots the cdos86 build machine, `W`s the 75 kit files off D:, and changes
   them (`KIT_PATCHES`).
3. It builds `XIOS.CON`, by `--host`:
   - **cdos** (the default): the changed files back onto D:, then the kit's own
     `SUBMIT XIOS`, with A:'s RASM86 1.2 and LINK86, as CompuPro built it.
     RASM86 1.2 is slow under Concurrent DOS on pascal100 (49 s for TICK.A86's
     386 lines), so SUBMIT XIOS takes about 35 minutes. It is the build the pristine
     floppy comes from.
   - **dos**: the same `.SUB` lines with RASM86 1.4a and LINKCMD 2.02 in DOSBox,
     in seconds. 1.4 has the 186/286 and 8087 instructions that 1.2 needed code
     macros and `8087DEF.A86` for, so three files change for it (`TOOL_PATCHES`:
     DENTRY's macro names, the include's ST equates, LINK's `HARD8087`). It isn't
     byte-identical to 1.2's: the unchanged kit built this way has the size of D:'s
     `XIOS.CON`, but its code moves by a few bytes. Use it for trying things.
4. It `R`s `XIOS.CON` onto D: and runs `GENCCPM <XIOS.IN` (`gensys` at its menu).
   The system is 121K (code at 0060, end of OS at 1FF5).
5. It assembles the loader: RASM86 1.4 + LINK86 2.02 on C: (cdos) or in DOSBox
   (dos). It `W`s `CCPM.SYS` and the commands (`FLOPPY_FILES`) back.
6. On the host, it writes the floppy from `EMPTY.DSK`: the loader's code on track 0,
   then `CCPM.SYS` and 30 files from the Q540's A:. The commands get SYS.
   About 400K of 600K are used.
7. It boots the floppy on `cadzilla286cd.toml` to `0A>`, checks the sign-on,
   `SDIR` and `DIR B:`, and checks both images (`check_dsk86.py`).
8. Only then does it write the disk. `--keep` keeps `MAKE.LOG`, `VERIFY.LOG`,
   the changed kit and everything `W`'d back.

The pristine floppy is the `--host cdos` build of 2026-12-03 (SHA-256
`08552ab1...674dbc1`, 42 minutes). Two `--host dos` runs give the same image as
each other.

The disk contents keep their owners' terms: Concurrent DOS is Digital
Research's, the XIOS and CompuPro's commands are CompuPro's (Viasyn), and `R`,
`W`, `HDIR` are pascal100's (MIT). The loader is ours (GPL-3.0-or-later).

## Headless

```bash
tools/pascal100/scripts/p100session.py smoke <work-dir>
tools/pascal100/scripts/p100session.py exec <work-dir> "DIR" "STAT B:" [--hostdir DIR]
tools/pascal100/scripts/p100session.py smoke|exec ... --machine cadzilla286
tools/pascal100/scripts/p100session.py smoke|exec ... --machine cadzilla286cd   # "B:<NAME>" runs a build
tools/pascal100/scripts/p100session.py smoke|exec ... --machine cadzilla88      # "B:<NAME>" runs a build
tools/pascal100/scripts/p100session.py build software/x86/<name> [--host dos|cdos] [--name N]
```

`build` is the pascal100 side of an x86 project's build; `tools/build.sh` runs
it.
- **`--host cdos`**: on cdos86's `C:`, ERA the stale `.OBJ`s and outputs, `R`
  `src/*.*`, type each line of `src/<NAME>.SUB`, and `W` the `.CMD` and the
  listings back into `build/`. Then, on cadzilla86, `R` the `.CMD` onto `A:`.
- **`--host dos`** (the default): the `.CMD` is built on the host already
  (`tools/dos86/dosbuild.py`). `R` it onto cadzilla86's `A:`.
- A failed step (RASM86's error lines and count, LINK86's `NO FILE` or
  undefined-symbol table, an unknown command) fails the build, and the program
  isn't pulled back. The transcript goes to `build/<NAME>.LOG`.
- `CdosSession` (Concurrent DOS: `0A>`, boot by running, `drive()`, a 2 s close)
  sits beside `P100Session` in the same script. `Cpu286CdSession` is a
  `CdosSession` that boots cadzilla286cd from the Disk 1.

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
| work machine | `work/cadzilla.toml` (pristine + appended overlay) | `work/cadzilla86.toml` (pristine + merged overlay); for `--host cdos` also `work/cdos86.toml` |
| boot | `run {from: 65280, until: "A0>"}` (FF00) | `run {from: 1048560, until: "A>"}` (FFFF0) |
| prompt | `A0>` | `A>` |
| drives | `dsk0:drive0/1` | `fd0:drive0/1` |
| programs | `.COM` | `.CMD` (GENCMD); `R`/`W`/`HDIR` are `.CMD` |
| disk check | `check_dsk.py` (88-DCDD checksums) | `check_dsk86.py` (directory) |
| CPU id | `cpu0` | `cpu` |
| addresses | `who.addr` 0-FFFF, 8-bit ports | 0-FFFFFF; 16-bit ports; `disasm` takes `segment` |
| display | `snapshot` holds the frame | `snapshot` holds it too (same cad0 block: 2360563 bytes, frame at 0x1A3); `board_get cad0` for a quick check |
