# ddcz — the CADzilla GSX-80 screen driver

`ddcz` is a GSX-80 GIOS, a device driver for DRI's Graphics System eXtension
to CP/M (BDOS function 115). It makes the CADzilla frame buffer a GSX
workstation, so unmodified GSX programs draw on the board. Tested with:
- John Elliott's GSXTEST;
- DRI's DEMOGRAF;
- DRI's DR Graph;
- z88dk C programs that use `<cpm.h>`'s `gios_*`, for example
  `software/zcc/cgsxdemo`.

It is an RMAC + LINK-80 project (`cadzilla-build-rmac`). A GSX driver has
to be a `.PRL`, and only DRI LINK writes those. The driver is linked
against the czgfx library release pinned in `czgfx.version`, which the
project's machine mounts read-only as `B:`.

## The drivers

One source builds three drivers, one for each display mode the board drives:

| Driver | Mode | czgfx descriptor | Workstation (`ASSIGN.SYS`) |
|---|---|---|---|
| `DDCZ1K.PRL` | 1024x768 | `CZM1K` | 01 |
| `DDCZ800.PRL` | 800x600 | `CZM800` | 02 |
| `DDCZ640.PRL` | 640x480 | `CZM640` | 03 |

The machine's cad0 `mode` strap must match the driver that opens. The
board doesn't refuse a mismatch; the picture just lands in the wrong
place. GSX programs normally open workstation 1, so list the driver
matching the strap first in `ASSIGN.SYS`. GDOS reserves room for the
first driver listed, but all three are the same size (11.3 KB, 2C39H).

## Building

```
monitor: CONFIG LOAD <repo>/software/rmac/ddcz/work/cadzilla.toml, boot
monitor: SET hb0 HOSTDIR=<repo>/software/rmac/ddcz/src
A0>R *.*
A0>SUBMIT DDCZ          (RMAC each module, then LINK the three drivers)
```

`DDCZ.SUB` assembles the eight modules and three mode modules, then links
each driver:

```
LINK DDCZ1K=DDCZ,DM1K,DDATTR,DDPRIM,DDFILL,DDCOL,DDESC,DDINP,DDMATH,B:CZGFX[S,OP]
```

- `DDCZ` must come first, because its first byte is the driver's entry.
- `[S]` searches the czgfx library.
- `[OP]` writes a `.PRL`.

`W DDCZ*.PRL` (binary) brings the drivers back to `build/`.

## Running GSX programs

A program needs the GSX runtime on its disk. After `./build.sh`, this
project's `work/` `A:` has everything below, with no download:
- **The build** puts the drivers and `ASSIGN.SYS` there.
- **The GSX software** comes from the tracked GSX disk,
  `tools/altairsim/pristine/GSX80.DSK`. The project's `gsx-runtime` file has
  `tools/build.sh` copy that disk's user 0 onto `A:`
  (`tools/altairsim/scripts/install_gsx.py`). It does this once for each
  version of the disk, and again after `--clean`.
- **A bootable disk with all of it** is `tools/gsxdemodisk.py`, which makes
  the GSX-80 demo machine, the gitignored `demodisk/gsx80/`: `CZGSX80.DSK`
  holds the GSX disk's user 0, the drivers, `ASSIGN.SYS` and the GSX clients
  (cgsxdemo, GENGRAF'd), booted by an 8080 machine, `cadzilla.toml`, beside
  it with a `README.md`. Serve a copy of the disk to the real
  Altair with fdcsds (skill `cadzilla-fdcsds-serve`).
- **Re-creating the GSX disk** from its upstream archives is
  `tools/altairsim/scripts/make_gsxdisk.py`
  (`tools/altairsim/upstream/README.md` gives each file's source).

| File | Is |
|---|---|
| `GSX.SYS` | the GDOS, GSX-80 1.0 |
| `GENGRAF.COM` | attaches the GSX loader to a program: `GENGRAF NAME` |
| `ASSIGN.SYS` | workstation numbers to drivers (`src/ASSIGN.SYS`) |
| `DDCZ*.PRL` | the drivers |
| `GSXTEST.COM`, `DEMOGRAF.COM` | test programs, already GENGRAF'd |
| `GRAPH.COM` + `GRAPH*.OVL`, `GRAPHY.MNU`, `GRAPHZ.TBL` | DR Graph; its sample charts are `SAMPLE1`, `SAMPLE2` |

On the GSX disk, user 0 also holds `GSXTEST.TXT`, GSXTEST's sources and
licence, and Udo Munk's driver sources (`XTEK.MAC`, `DDXTEK.FOR`). User 1
holds DR Draw.

**Memory.** GDOS loads the driver below itself, out of the program's TPA.
On the old 56K CP/M that cost too much: DR Graph needs the driver to be
6.2 KB or less there, and DEMOGRAF about 8 KB. So the pristine system disk
became a 62K CP/M on 2026-10-08 (`tools/altairsim/README.md`, "Disk
images"). With 62K, both run with this driver. A `work/` disk synced
before then is still 56K, so re-sync it.

DR Graph is the tightest fit. The 62K system gives it room for a driver of
roughly 12 KB, and its larger overlays (`GRAPHC.OVL`) failed with a 12.4 KB
build of this driver. Check DR Graph again after any change that grows the
driver.

DR Graph's checks, all in altairsim with the czgfx 1.7 build (2C39H):
- **2026-12-02:** RECALL and EDIT of `SAMPLE1`, its chart displayed, and
  MULTIPLE graphs (format 1) showing `SAMPLE1`'s bars beside `SAMPLE2`'s
  pie. Everything drew, with no errors.
- **2026-12-04:** rechecked with DR Graph copied onto `A:` from the tracked
  GSX disk, `GSX80.DSK`, by `tools/build.sh`. Every file was there,
  including the overlays over 16 KB. RECALL of `SAMPLE1` displayed its full
  chart, and MULTIPLE format 1 again showed `SAMPLE1` beside `SAMPLE2`'s
  pie. Exiting without saving left the disk clean (`check_dsk.py`).

On the real board, with the same build:
- **2026-12-04, board B:** the first ddcz run on hardware.
  - The Altair booted a copy of `GSX80.DSK`, served by fdcsds from
    `demodisk/` (skill `cadzilla-fdcsds-serve`).
  - That copy had `ASSIGN.SYS` and the three drivers added to `A:`.
  - `GRAPH` loaded GSX-80 1.0 and `DDCZ1K` (1024x768, workstation 01).
  - RECALL `SAMPLE1`, then `9` (Display Graph), drew the chart correctly,
    as the owner saw on the screen.
  - RETURN, `0` and `0` exited to `A0>` with nothing saved.
  - MULTIPLE was not tried.

**GSXTEST on board B (2026-12-04, suspended part way).** Run from a copy of
`demodisk/GSXDEMO.DSK` (`tools/gsxdemodisk.py`, 8080), served by fdcsds,
with `DDCZ1K` (device 1), the same build as above. The owner checked each
screen against `GSXTEST.TXT`.

| Group | Result |
|---|---|
| X background | pass |
| L line 1-6 | pass (5-6: every width drawn 1 pixel, as expected) |
| F fill 1-5 | pass (5: 14 octagons, hollow, solid, halftone 1-6, hatch 1-6) |
| M marker 1-4 | pass |
| T text 1-6 | pass after a reset; see the hang below |
| G general 1-4 | pass (3: an 8x8 grid, colours 0-63; 4: arcs, no AARC hang) |
| G general 5-A | **not run yet**: arc pattern and width, pie slices, circles |
| C colour, A cell array, E escape, I input, W workstation info | **not run yet** |

- **One hang, not reproduced.** The first time, text test 2 hung with a
  blank screen (no background), and RETURN got no answer. That run was
  about 17 tests into one GSXTEST session, straight after text test 1.
  - The same test draws correctly in altairsim.
  - After a bus reset, text test 2 alone, then test 1 followed by test 2,
    both passed.
  - Suspected, not shown: the 62K BIOS's console `OUT` at E06E is followed
    by a fetch at E070. On rev A, that writes each character into the
    ACRTC's AR, and ddcz never resets AR. Text test 1 is the first test that
    prints while the workstation is open.
  - `DDCZ1K.PRL` itself has no `IN`/`OUT` whose next fetch is at xx70-77H.
    The PRL keeps each address's low byte, so this scan holds wherever GDOS
    loads it.
  - If it happens again, cold boot **without** a bus reset and read the
    ACRTC status first (`IN 70H` in DDT). CCH means a command error.
- **To continue:** boot the GSXDEMO copy, run `GSXTEST`, and go to `G` test 5
  onward, then `C`, `A`, `E`, `I` and `W`.

**DR Draw doesn't run yet.** It was tried on 2026-10-09 on a CP/M 3 for this
machine (`cpm3-fdcplus-8mb`, a non-banked CP/M 3 for the FDC+ 8MB drives,
47K TPA). It needs three things:
- **CP/M Plus.** Its `README.TXT` says so. On CP/M 2.2 its GSX loader returns
  through the `RET` at 0103H at once.
- **A Z80.** It uses Z80 instructions (`LDIR` at 464EH). On the 8080, `ED`
  acts as a `CALL`, and DR Draw jumps into the BDOS and exits.
- **About 61K of TPA.** Its variables are at fixed addresses up to B8A2H,
  with its heap growing up from there and its stack growing down from the
  top of the TPA. GDOS loads GSX-80 and the driver below the BDOS, so the TPA
  ends at 8D00H on that system. It doesn't detect running out: its variables
  overwrite the driver, a pointer goes to 0000, and it dumps memory to the
  console. Even with no driver, a non-banked CP/M 3 here leaves too little.

So DR Draw needs a banked CP/M 3 with a TPA near 61K. Even then there are
only about 0.6K to spare with this 11.3K driver. DR Draw was built for a
driver of about 7K, like its own `DDXTEK`. To run it, this driver would also
have to shrink to about 7K, or keep most of its code in another bank behind a
small resident stub.

DR Draw's own runtime is GSX-80 1.1 (1 Oct 83). Its GSX loader is 1.1's, so
use the `GSX.SYS` in user 1 of the GSX disk, beside DR Draw, not GSX-80 1.0
from user 0.

## What the driver does

Every function GSX requires of a CRT is implemented, input included.

| Opcode | Function | Notes |
|---|---|---|
| 1 | Open workstation | czgfx `CZINIT`, GSX's default palette (0 black … 7+ white), the overlay cleared and shown; returns intout(1)-(45), ptsout(1)-(6) |
| 2, 3 | Close, clear workstation | the screen to color 0, and the graphic cursor removed |
| 4 | Update workstation | waits for the ACRTC to finish |
| 5 | Escape | 1-15 go to the CP/M console as ANSI/VT100 (24x80, cursor tracked by the driver); 2 and 3 do nothing (the graphics screen is separate); 16: no tablet; 18 and 19: an XOR crosshair on the overlay plane |
| 6 | Polyline | 5 linetypes from GSX's masks; width 1 only; every vertex drawn once |
| 7 | Polymarker | dot, plus, asterisk, circle, cross; heights 5-49 |
| 8 | Text | font 1 = czgfx CZF8 (5x7), font 2 = CZF11 (7x10, descenders); scale 1-16; positioned by the baseline; up vector to the nearest 45 degrees; opaque cells in replace mode |
| 9 | Filled area | a software scan-line fill (even-odd, up to 48 vertices); hollow, solid, halftone 1-6, hatch 1-6, the patterns lined up on a 16x16 screen grid; the perimeter drawn except in XOR mode |
| 10 | Cell array | each cell a filled rectangle, in the array's own writing mode |
| 11 | GDP | bar, arc (the ACRTC's), pie slice (a polygon, 10 degree steps), circle; ruling characters: nothing |
| 12, 13, 15-25 | attributes | each returns the value selected |
| 14, 26 | color representation | all 256 indexes are Bt453 palette entries; "as set" and "as realized" both returned |
| 27 | Inquire cell array | not available (intout(39) = 0), to keep the driver small; returns nothing |
| 28 | Input locator | request: the graphic cursor (the overlay crosshair) from ptsin, moved by the keys until a terminator key, which is returned; sample: a move returns the new point, a key returns it |
| 29 | Input valuator | from intin(2); up/down arrows change it by 10, `^E`/`^X` by 1 |
| 30 | Input choice | the keys 1-9 |
| 31 | Input string | up to intin(2) keys, to RETURN; echoed on the screen at ptsin in the text attributes if intin(3) (request mode) |
| 32 | Writing mode | replace, transparent, XOR, erase (ACRTC OPM and color modes) |
| 33 | Input mode | request or sample, for each of the four classes |

**Writing modes.** All four follow GSX's definitions:
- **Replace** draws a pattern's 0 bits in color 0.
- **Transparent** leaves them alone.
- **XOR** XORs the palette index.
- **Erase** draws color 0 where the pattern is 1.

**Open workstation** reports:
- the mode's size;
- square pixels;
- 16 character heights and 2 fonts;
- 5 linetypes and 1 line width;
- 5 markers in 8 sizes;
- 6 patterns and 6 hatches;
- 256 colors shown at once, from more than 32767;
- 4 GDPs;
- color, text rotation and fill available, but no cell-array read-back;
- one each of locator, valuator, choice and string devices, all on the
  keyboard, so an input/output workstation.

**Keys.** All input comes from the CP/M console through the BIOS:
- **ANSI arrows** (`ESC [ A`-`D`) move the locator 8 pixels, or the
  valuator by 10.
- **`^E ^X ^S ^D`** (up, down, left, right) move it by 1.
- **Any other key** ends a request and is returned as the terminator.
- **ESC:** an ESC that isn't an arrow takes the next key with it, so press
  ESC twice.

## Source

| Module | Is |
|---|---|
| `DDCZ.ASM` | entry (on its own 192-byte stack), dispatch, opcodes 1-4 and 32, the shared state and helpers |
| `DDATTR.ASM` | the attribute setters; `USEPAT`, which keeps the ACRTC pattern RAM (shared by lines, fills and text) holding what each primitive needs |
| `DDPRIM.ASM` | polyline, polymarker, text (and the string echo), cell array, GDPs |
| `DDFILL.ASM` | filled area: the edge table (16.16 fixed point), the spans, filled circles, outlines |
| `DDCOL.ASM` | the color table: one byte a channel, what was asked for |
| `DDESC.ASM` | escapes: the console (BIOS CONOUT) and the overlay crosshair |
| `DDINP.ASM` | input: locator, valuator, choice, string (BIOS CONST/CONIN), input mode |
| `DDMATH.ASM` | multiply, 32/16 divide, signed compare, a degree sine |
| `DM1K/DM800/DM640.ASM` | the mode modules: `DMDESC`, the czgfx mode descriptor |

GDOS calls the driver's first byte with DE = the parameter block (the
addresses of contrl, intin, ptsin, intout and ptsout). GDOS has already
scaled coordinates to device units, with the origin at the bottom left,
which is czgfx's own orientation. The driver always sets contrl(3) and
contrl(5) before it returns.

## Testing

GSXTEST (`GSXTEST.TXT` on the GSX disk describes each screen) is the main
check. `GSXTEST 2` and `GSXTEST 3` open the 800x600 and 640x480 drivers.
`SET cad0 mode=...` restraps the board to match, and `SET cad0
mode=1024x768` puts it back.

The screen is checked from a `snapshot`, rendered with
`tools/altairsim/scripts/cadzilla_png.py --size WxH`.

GSXTEST has two input quirks:
- **Its workstation-info screen shows intout(44) as the "workstation
  type".** Its copy of intout has no slot for string devices, so a 1
  there is our one string device.
- **Its string-input test (I 7) never finishes.** Its copy loop ends
  `DCX B / JNZ`, and on the 8080 `DCX` doesn't set the flags, so it copies
  until it overwrites itself. The driver's side is fine: the string is
  returned and echoed. Warm-boot out with `run {from: 0}`.

Driving it:
- **Wait for a menu to finish printing before typing.** GSXTEST prints
  with BDOS 9 and polls with BDOS 6, and drops a key typed in between.
- **Send control keys through the monitor**, for example `TYPE "\^["` for
  ESC (which exits) or `TYPE "\r"`.

## Known limits

- **Line widths:** one only.
- **Inquire cell array:** not available.
- **Text:** rotation is in 45-degree steps.
- **Pie slices:** filled as 10-degree polygons.
- **Polygons:** at most 48 vertices are filled.
- **Input:** keyboard only, with no mouse or tablet.
- **DR Draw** needs a banked CP/M Plus, a Z80, and a driver of about 7K
  (above).
- **Alpha text** goes to the console. The overlay plane could carry a text
  screen instead (a later phase).
- **z88dk on the 8080:** `gios_1pm`, `gios_1px` and `gios_2px` (and the
  `gios_draw`, `gios_t_size` … macros built on them) return to the wrong
  address on an 8080. They keep their return address in AF, and the
  8080's flags byte can't hold every value. Fill `gios_ptsin` and
  `gios_intin` and call `gios()` instead, as `software/zcc/cgsxdemo` does.
