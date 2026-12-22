# czgfx — CADzilla graphics primitive library

czgfx is the shared 8080 graphics library for CADzilla programs built with
Microsoft **M80/L80** under CP/M. It contains the board setup (MODE
register, HD63484 ACRTC control registers, Bt453 palette, ACRTC drawing
parameters) and the drawing primitives. Before czgfx, every program carried
its own copy of this code (`software/asm/firstdraw`, `software/asm/drawdemo`). It
comes in two parts:

- **`CZGFX.INC`**, the header a program `INCLUDE`s: board equates and the
  `G...` macros.
- **`CZGFX.REL`**, a LIB80 library of fourteen relocatable modules
  (`CZPOLY`, `CZCURV`, `CZFILL`, `CZTXL`, `CZTXT`, `CZPAT`, `CZMODE`,
  `CZOVL`, `CZDRAW`, `CZINIT`, `CZFNT8`, `CZFN11`, `CZPAL`, `CZCORE`). L80's `/S` search links in only the modules a program uses. A
  program that draws only boxes, for example, gets no polygon or curve
  code.

`software/m80/gfxdemo/` is the worked example. The user guide,
`docs/czgfx-guide.pdf`, covers the library chapter by chapter with gfxdemo's
screens; regenerate it with `python3 software/m80/czgfx/tools/mkguide.py`.

## How it's delivered: versioned library disks

The library lives on a CP/M disk of its own, released in numbered versions.
A program builds against the release it pins in its own `work/`, so czgfx
can change without moving any program onto the new library, or making it
rebuild, until that program chooses to.

| Where | What |
|---|---|
| `software/m80/czgfx/src/` | sources: `CZGFX.INC`, `CZ*.MAC`, `CZBUILD.SUB`, `CZLINK.SUB`, `CZCHK.MAC` |
| `software/m80/czgfx/libdisk/CZGFXLIB.DSK` | **the build disk**: the library as last built from `src/` -- `CZGFX.INC`, `CZGFX.REL` and `CZLINK.SUB` (gitignored) |
| `software/m80/czgfx/releases/CZGFXLIB-<version>.DSK` | **the releases**: snapshots of the build disk, one per version, tracked and never changed |
| `software/m80/czgfx/build/` | `CZGFX.REL`, the module `.REL`s and the `.PRN` listings, pulled back to the host for reading (gitignored) |
| `software/m80/czgfx/work/` | czgfx's own altairsim machine: drive 0 is its CP/M disk, drive 1 the build disk, **writable** |

A program that uses czgfx:
- pins a release in its tracked `software/<toolchain>/<project>/czgfx.version`, a
  single line such as `1.1`;
- has its own copy of that release in `work/`, `CZGFXLIB-1.1.DSK`, which
  it mounts as **`B:`, read-only**.

`tools/altairsim/scripts/attach_libdisk.sh <work-dir>` makes the copy and
the mount. `new_project.sh --toolchain m80` pins the newest release and runs
it for you.

To move a program to another release:
1. edit its `czgfx.version`;
2. run `attach_libdisk.sh` on its `work/` again;
3. rebuild and relink it.

A pin of `dev` instead copies the current build disk, refreshed on every
attach. That is for trying an unreleased library in a program.

### Versions and releases

`CZGFX.INC` carries the version: `CZVERS EQU 0106H` (1.6), the major number in the
high byte and the minor in the low one, so a program can check it at
assembly time. To release:
1. raise `CZVERS`;
2. rebuild the library (below);
3. run `software/m80/czgfx/tools/release.sh`.

`release.sh` copies the build disk to `releases/CZGFXLIB-<major>.<minor>.DSK`
and makes it read-only. It refuses to overwrite an existing release, or to
release a build disk older than its sources. `git add` the new release.

| Release | Changes |
|---|---|
| 1.0 | the first release: drawing, curves, modes, pattern RAM, PAINT and copy, the overlay, text |
| 1.1 | WPTN's count is in words, as the real HD63484 takes it, even on the 8-bit bus. The manual's WPTN-1 says bytes; 1.0 sent byte counts, which made `GINIT` swallow its own setup words on the real board. `GINIT`, `GLDPAT`, `GLSTYL` and text are fixed. Needs an altairsim that counts words too (fork master from 2026-10-27); an older altairsim draws 1.1 wrongly |
| 1.2 | ellipses and elliptical arcs keep to the HD63484's ELPS parameter limit (see *Ellipses and the ELPS limit*), which 1.0 and 1.1 broke for all but small ellipses: the real board hangs (CED never sets), and altairsim doesn't check it. `GELLIP` uses ELPS only where it fits to within a pixel, and otherwise draws a polygon of 64-256 sides. `GEARC`/`GREARC` coarsen the rx:ry ratio to fit the arc's size, and refuse one too big for the chip (carry set, nothing drawn). New equate `OPRPLG` |
| 1.3 | `GPAINT`/`GFLOOD` (`CZPANT`/`CZFLOD`) finish the fill on the real chip. The chip keeps four pending seeds and hands any more to the host through the read FIFO, then stalls until they are read; 1.2 and earlier never read them, so a complex fill hung the board. They now drain the seeds and re-PAINT from each, return when the fill is done (CP back at the start point, the pattern pointer as it was), and return carry set if more than 32 seeds were pending at once. New public `CZRDW` (read a word from the read FIFO) |
| 1.4 | After an AREA stop mode (`AMSTOP`, `AMSTPI`) cuts a command short, the real HD63484 answers no RPR or RD until it is aborted, so in 1.3 `GGETCP`, `GRDOT`, `GPAINT`/`GFLOOD` and `GEARC`/`GREARC` (which read the CP) could hang the board (gfxdemo screen 7 did). The chip in fact drops every command after a stop until it is aborted, so after any command drawn in a stop mode czgfx aborts before sending the next one (`CZSTA`), and every read-back goes through `CZRDY`, which waits and always aborts (the real chip sets no ARD for a stop); the abort keeps the CP and the drawing parameters. `GINIT` now waits for its own screen and overlay clears before returning: on the real chip, commands queued behind them ended in a command error and a stalled FIFO whenever another program had run since the last hardware reset. `GABORT`/`CZABT` now keep the pixel depth too: they used to put the chip back to 8 bpp even while drawing on the overlay. `GPAINT`/`GFLOOD` refuse any color mode but `CMSEL` (carry set, nothing painted), because on the real chip a PAINT whose pixels aren't CL0 or CL1 never ends (gfxdemo screen 7's CMPRAM wedge hung the board), and give up with carry set at 4096 seeds. New public `CZRDY`, `CZPUTC` (send a command word), `CZSTA`, `CZSTM` and data `CZCCR`, `CZSTF` |
| 1.5 | Display timing as measured on the real HD63484 (`docs/design/video-timing-test.md`): every mode's front porch is now at least 5 memory cycles (the chip stretched the old 1–2 cycle porches, so every line was too long), and HDW is the visible fetches − 2 (the chip makes HDW+2 fetches, so the old value showed one extra word, the next line's first). 1024x768 assumes a 64 MHz oscillator. `CZM640` now uses interleaved access, for drawing speed: MODE `07H` (AMODE=1) and OMR ACM=10, and `CZINIT` sets OMR's ACM from the descriptor's MODE AMODE bit; it needs the 25.175 MHz oscillator. New equate `MDAMOD`. altairsim still models the manual's rules, so its picture may sit 16 px off |
| 1.6 | Every Bt453 address write (`OUT DACADR`) is followed by `XRA A`/`OUT ACRSR`, putting the ACRTC's AR back to r00, in `CZPALS` (`GPAL`), `CZPALD`, `CZOPAL` (`GOVPAL`) and `GINIT`. On the real board, per-entry `GPAL`s corrupted the ACRTC: the next commands went astray (lost text, PAINT floods without outlines, a command error in `GINIT`'s wait). OHMS on board B failed within 2 runs with `GPAL`s, and ran 4/4 without them or with `GABORT` after them. The suspected cause is that the DAC address write disturbs AR, which `CZWREG` and the abort both reset. This is a board workaround, not yet proven on its own: an OHMS build on 1.6 without the `GABORT`s is the test. *Board timing workaround: revisit after board revision B.* |
| 1.7 | `CZARC` (`GARC`, `GRARC`): an AARC/RARC whose end point lies outside the circle through CP can never end on the real HD63484 (`docs/design/aarc-hang-test.md`). The end point is now moved onto or inside the circle along its ray before the command is sent, and an arc whose end point is the centre is refused (carry set). End points already on or inside are sent as given, so gfxdemo's pictures are unchanged. Costs about 2 ms of 8080 time per arc in the usual case, and `GARC` now waits for the drawing queued before it (it reads CP back); see *Circular arcs and the end point* in REFERENCE.md. The code is cz88gfx 1.7's, board-tested there. A chip rule, not a board workaround. The 1.6 AR resets are now tagged `REVA-HAZARD:` in the source |
| 1.8 (**dev, not released**) | cz88gfx 1.8 ported: **double buffering** (new module `CZDBUF`: `GDBUF`, `GDRAWB`, `GSHOWB`, `GFLIP`, `GVBL`): buffer 0 at frame word 0, buffer 1 at 80000H, each with its own overlay half (OLSEL). The flip is one SAR1 write in vertical blanking, found by polling RCR (new `CZRREG` in `CZCORE`). **The window screen** (new module `CZWIN`: `GWIN`, `GWINON`, `GWINOFF`), showing any 16-pixel-aligned rectangle of memory, picture and overlay, over the base screen. `CZFRM`/`CZOVL` now send their ORG through new public `CZORG`; `CZCLS`, `CZOCLS` and `CZRDOT` follow the buffer drawn on. `CZINIT` defines the window screen (MWR3, SAR3, RAR3) and leaves it off. A mode descriptor has 4 more bytes (the RCR count of the first displayed raster, HDS, VDS). With neither feature used, a program sends the ACRTC the same FIFO words as on 1.7 (by reading the code; gfxdemo has not been rerun on it). Tested on altairsim with `software/m80/dbwin`, whose frame, overlay and ACRTC registers match the z88dk `czdbwin`'s byte for byte; the board measurements are still to do (`docs/design/double-buffer-window.md`). Board B (2026-12-21) showed the chip takes a new SAR1 once a frame, near its start, and the first flip (at the blanking's start) came a frame late and tore; `CZSHWB` now writes SAR1 in the picture's last 24 rasters and returns once the next frame shows it, and `CZVB0` is VDS + 1. The flip's MODE write (OLSEL) also moved AR on the revision A board, losing the next ORG; an AR reset now follows every MODE write. With both, `dbwin` passed on board B: 128 flips clean |

### Board workarounds to revisit after revision B

Some library code works around timing or decode hazards of the revision A board, not the HD63484 itself. Each is tagged `REVA-HAZARD:` in the source (`grep -n REVA-HAZARD src/*`). Re-test each one on revision B, and drop it if it is no longer needed (the whole repo's list, programs included, is `docs/design/reva-workarounds.md`):

- 1.6: AR reset after every Bt453 address write (`CZPALS`, `CZPALD`, `CZOPAL`, `GINIT`); see the 1.6 row above.
- 1.8: the same AR reset after every MODE register write (`OUT MODEREG`) in `CZDRWB` (`GDRAWB`, `GFLIP`) and `CZOVON`/`CZOVOF` (`GOVON`/`GOVOFF`). On board B, `czdbwin`'s animation lost the ORG after the flip's MODE write (OLSEL) a few times in 64 flips, leaving unerased strips; with the reset, 128 flips were clean (2026-12-21, cz88gfx; czgfx's is the same code).
- The stale-status race (U45 rev 03 RS-before-CS): an `IN`/`OUT` whose next opcode fetch has low byte 70H-77H. czgfx has no alignment fix, so rescan each consumer's `.COM` before a real-board run.

### Building the library

This is done on czgfx's own machine, from a clean `A0>`. The
`cadzilla-build-m80` skill has the full procedure.

```
tools/altairsim/scripts/crlf.sh software/m80/czgfx/src/*          # host: CR/LF
monitor {command: "CONFIG LOAD <repo>/software/m80/czgfx/work/cadzilla.toml"}
run {from: 0xFF00, until: "A0>"}
monitor {command: "SET hb0 HOSTDIR=<repo>/software/m80/czgfx/src"}
run {input: "R *.*\r", until: "A0>"}
run {input: "SUBMIT CZBUILD\r", timeout_ms: 120000}           # stops when idle
```

`CZBUILD.SUB` runs these steps:
1. assembles each module;
2. combines them into `CZGFX.REL` with
   `LIB80 CZGFX=CZPOLY,CZCURV,CZFILL,CZTXL,CZTXT,CZPAT,CZMODE,CZOVL,CZDRAW,CZINIT,CZFNT8,CZFN11,CZPAL,CZCORE/E`,
   in single-pass
   search order: every module comes before the modules it calls;
3. checks the library with `LIB80 CZGFX/U/E`, which lists any unsatisfied
   external requests and prints nothing when the library is
   self-contained;
4. replaces the `.REL` on `B:` with `CZGFX.REL`, then copies `CZGFX.INC`
   and `CZLINK.SUB` there;
5. assembles **`CZCHK.MAC`** against the header *as published on `B:`*
   and links it with `SUBMIT B:CZLINK CZCHK`.

`CZCHK` expands every macro and references every entry point. A broken
macro, a missing `PUBLIC` or a wrong module order therefore fails the
library build rather than the first consumer. The build is good when:
- every assembly prints `No Fatal error(s)`
- `LIB80 /U` prints nothing
- L80 prints no `?Undefined` or `%Mult. Def.` lines

## Using it from a program

```
        INCLUDE B:CZGFX.INC     ;equates and macros
        CSEG                    ;relocatable -- no ORG
START:  ...
        GINIT   CZM1K           ;1024x768, default palette, screen cleared
        GCOLOR  WHITE+BRIGHT
        GBOX    0,0,1023,767
        GFBOX   448,320,576,448,BLUE+BRIGHT
        GWAIT                   ;Z = drawn cleanly, NZ = command error
        ...
        END     START
```

```
A0>M80 NAME,NAME=NAME
A0>SUBMIT B:CZLINK NAME
```

`CZLINK.SUB` is `L80 $1,B:CZGFX/S,$1/N$2/E`. An optional second argument is
passed to L80 as an extra switch. `SUBMIT B:CZLINK NAME /M` prints the link
map, which shows which library modules were loaded. After a map, L80 stops
at its `*` prompt instead of exiting, so type `/E` to finish the link.

### Reference

The rest of the library guide is in [REFERENCE.md](REFERENCE.md); open only
the section the task needs.

- Conventions, display resolution, palette
- Macros and routines
- Ellipses and the ELPS limit, drawing modes, the pattern RAM
- PAINT, the overlay, text
- Not in czgfx yet, changing the library
