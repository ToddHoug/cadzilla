# ddcz86 — the CADzilla GSX-86 screen driver

`ddcz86` is a GSX-86 GIOS: a device driver for DRI's Graphics System
eXtension to CP/M-86 (GDOS 1.3, `GRAPHICS.CMD`). It makes the CADzilla frame
buffer a GSX workstation on the board's 16-bit side, so unmodified GSX-86
programs draw on it.

It is `software/rmac/ddcz` (the GSX-80 driver) ported module for module to
8086 RASM86. It has the same opcodes, the same three modes and the same
limits, and draws the same pictures. It is an x86 toolchain project
(`cadzilla-build-x86`), linked with the cz86gfx release pinned in
`cz86gfx.version` (1.8). `docs/design/gsx86-driver.md` has the source review
of the GSX-86 material, the GDOS 1.3 calling convention and the load rules.

## The drivers

One source builds three drivers, one for each display mode:

| Driver | Mode | cz86gfx descriptor | Workstation (`ASSIGN.SYS`) |
|---|---|---|---|
| `DDCZ1K.SYS` | 1024x768 | `CZM1K` | 01 |
| `DDCZ800.SYS` | 800x600 | `CZM800` | 02 |
| `DDCZ640.SYS` | 640x480 | `CZM640` | 03 |

- **The mode strap must match.** The machine's cad0 `mode` must match the
  driver that opens. The board doesn't refuse a mismatch; the picture just
  lands in the wrong place.
- **The first driver listed is opened by default.** GSX programs normally
  open workstation 1, so put the driver matching the strap first in
  `ASSIGN.SYS`.
- **GDOS reserves room for the first driver listed.** All three are the
  same size: a 23680-byte `.SYS`, which `GRAPHICS` reports as 23344 bytes.
  - Most of that is the driver's own copies of intin and ptsin (below).
- **ASSIGN.SYS's format.** Entries look like `01 DDCZ1K`, with `.SYS`
  assumed and `@` meaning the default drive.
  - Use spaces only, never tabs: GDOS 1.3 tests for tab as 08h.
  - The file ends in ^Z.

## Building

```bash
software/x86/ddcz86/build.sh            # dos (DOSBox), about 15 s
software/x86/ddcz86/build.sh --verify   # dos and cdos, compared byte for byte
```

`src/DDCZ86.SUB` assembles the nine modules and the three mode modules,
then links each driver:

```
LINK86 DDCZ1K=DDCZ,DDATTR,DDPRIM,DDFILL,DDCOL,DDESC,DDINP,DDMOUS,DDMATH,DM1K,CZ86GFX.L86[S]
```

- `DDCZ` comes first, because GDOS calls the code group's offset 0.
- A GSX-86 driver is a `.CMD` renamed `.SYS`. `cpmbuild.conf`'s `sys` key has
  the build copy each `DDCZ*.CMD` to a `.SYS` in `build/` and put the `.SYS`
  on `A:`. `--verify` compares the `.SYS` files.

## Running GSX programs

After `./build.sh`, the project's `work/` has everything below, with no
download.
- **Its A: (`CPM86SYS.DSK`)** gets:
  - the three drivers;
  - `src/ASSIGN.SYS`;
  - `GRAPHICS.CMD`, the GDOS (GSX-86 1.3), copied by
    `tools/pascal100/scripts/install_gsx86.py`.

  The project's `gsx86-runtime` marker tells `tools/build.sh` to run it.
  This happens again whenever the pristine GSX-86 disks or `ASSIGN.SYS`
  change.
- **`work/GSX86.DSK` and `work/GSX86TST.DSK`** are copies of the tracked
  `tools/pascal100/pristine/` disks, made by
  `tools/pascal100/scripts/make_gsx86disk.py` (sources and checksums are in
  `tools/pascal100/upstream/README.md`).
  - Mount `GSX86.DSK` as B: for GSXTEST 2, DR Graph (TI Professional
    CP/M-86: `RUN GRAPH`, chart `SAMPLE.DAT`) and DR Draw (`DRAW`), all in
    user 0.
  - Mount `GSX86TST.DSK` as B: for DRI's test suite: `RUN`, TESTGIOS,
    MODETEST, RUBAND and the SCRN screens (`GSXTESTS.SUB` runs them all;
    `TSTSUITE.DOC`, in WordStar format, says what each should show). Run
    each as `RUN <name>` from B:. The SCRN screens wait for SPACE.

```
monitor: CONFIG LOAD <repo>/software/x86/ddcz86/work/cadzilla86.toml
monitor: UNMOUNT fd0:drive1
monitor: MOUNT fd0:drive1 "<repo>/software/x86/ddcz86/work/GSX86.DSK"
run {from: 1048560, until: "A>"}
A>GRAPHICS                (GSX-86 installed / DDCZ1K .SYS is 23344 bytes long at ...)
A>B:GSXTEST               (workstation 1; B:GSXTEST 2 and B:GSXTEST 3 open the others)
```

`GRAPHICS NO` removes GSX-86 again.

## What the driver does

It does everything ddcz does, with the same opcode behaviour (ddcz's README,
"What the driver does", has the full table). In short:

| Opcode | Function |
|---|---|
| 1-4 | open (cz86gfx `CZINIT`, GSX's default palette), close, clear, update |
| 5 | escapes 1-19: the console as VT100 through BDOS 6; 18/19 the XOR crosshair on the overlay |
| 6-11 | polyline, polymarker, text (CZF8/CZF11, 45-degree rotation), filled area (255 vertices, 6 patterns, 6 hatches), cell array, GDPs (bar, arc, pie, circle) |
| 12-26, 32 | attributes, color representation (all 256 Bt453 entries), writing mode |
| 27 | inquire cell array: not available |
| 28-31, 33 | locator, valuator, choice, string input from the keyboard; the locator and valuator also from a serial mouse; input mode |

Where it differs from ddcz:
- **Console I/O** goes through BDOS 6 (direct console I/O) instead of the
  BIOS. GDOS takes INT 224 only for function 115 and passes the rest to the
  BDOS, so a driver may call it.
  - Keys are read with `DL = 0FFH` into a one-key lookahead. BDOS 11 is not
    used, because it would take `^S` as a pause.
- **On the 8088** (cadzilla88, `host_bus = "8"`), cz86gfx's `CZINIT` patches
  in byte I/O for the ACRTC.
  - When neither word nor byte I/O works, Open prints cz86gfx's `CZMBUS`
    message and returns nothing, and every later opcode does nothing.
- **For DR Draw** (all found by running it; see "DR Draw" below):
  - A filled area takes up to 255 vertices, not 48. DR Draw fills its
    circles as 69-point polygons.
  - A circle GDP takes its radius from ptsin(7) when it has 4 or more
    points and point 3 is point 2 again. That is DR Draw's layout: centre,
    start, end, radius, as for arc and pie. Otherwise the radius is
    ptsin(5), as the guide says. GSXTEST 2 also sends 4 points, with the
    radius in ptsin(5) and a different third point.
  - A sample-mode locator keeps the crosshair up at the point, since DR Draw
    draws no cursor of its own. Setting the locator's input mode takes it
    down.
  - A sample-mode locator writes 0 to the program's intout(1) when no key
    is pressed, as DRI's IBM driver does. DR Draw reads intout(1) after
    every call, and a stale 20H looks like PICK still held.
- **A serial mouse** (below). ddcz is keyboard only.

## The mouse

The pascal100 run machines (cadzilla86, cadzilla286, cadzilla286cd,
cadzilla88) have a Microsoft serial mouse on the System Support 1's serial
port, a 2651 at 5CH-5FH: `connect = "mouse?window=cad0&capture=on"` on `ss1:serial` in
`tools/pascal100/pristine/`. `src/DDMOUS.A86` reads it by polling.

- **Open finds it.** It programs the 2651 for 1200 baud 7N1, powers the
  mouse (DTR and RTS on, RTS off and on again) and waits for its ident,
  `M`. With no `M`, the driver is keyboard only, as before.
  - Escape 16 (inquire tablet status) returns 1 when Open found a mouse,
    else 0. GSXTEST's E3 ("Query mouse") shows it.
  - Close workstation turns the mouse off (DTR and RTS off).
- **The locator:** motion moves the crosshair, one pixel a count. A button
  ends a request as its terminator: 20H for the left button, 21H for the
  right. In DR Draw these are PICK and DONE.
- **The valuator:** up and down motion change the value, one step a count.
  A button ends a request the same way.
- **Sample mode:** a call returns the motion first (the new point, or the
  new value), and a button on a later call, alone, as a key. The driver
  reads no more packets until it has given the button back, so a click is
  never reported ahead of the motion before it. A button held down is
  reported once.
- **The keyboard still works** for every class, mixed with the mouse.
  Choice and string input are keys only.
- **Moving it in pascal100:**
  - The machines connect it with `capture=on`. Once a GSX program has
    opened the workstation (the driver has powered the mouse), a click in
    the cad0 window grabs the host pointer: it hides, and the guest's
    crosshair follows the mouse to every edge. A banner, a line in the
    terminal and a `[Ctrl+Alt releases mouse]` title prefix say so.
    Ctrl+Alt, or the window losing focus, lets go; so does the program
    closing the workstation. Before a program is running, a click only
    focuses the window.
  - The window's motion is in picture pixels, whatever the window's size.
  - Or from the monitor: `MOUSE ss1:serial MOVE 40 -20` (+dx right, +dy
    down), `MOUSE ss1:serial CLICK L` (or `R`), `MOUSE ss1:serial` to show
    it. The MCP server's `mouse` tool does the same.
  - Let a move be read before clicking: give the move, run the guest, then
    the click. pascal100's mouse sends a button change as its next packet,
    with at most 127 counts of the motion still waiting, and the rest after
    it. So a click given with a move of over 127 counts lands part way.
  - The machines need a pascal100 with the `mouse` endpoint and its
    `capture` option (`tools/pascal100/README.md`).
  - DR Draw's menus follow the highlight, not the pointer: TAB and BS move
    it, the left button (or space) runs the highlighted item, and Enter is
    not PICK. The mouse picks points in the drawing.
- **Scale:** `MSSCAL` in `DDMOUS.A86` is the pixels per count, as a shift
  (0: one pixel).

## Source

| Module | Is |
|---|---|
| `DDCZ.A86` | entry, the copies of the arrays, dispatch, opcodes 1-4 and 32, the shared state and helpers |
| `DDATTR.A86` | the attribute setters; `USEPAT` (the ACRTC pattern RAM) |
| `DDPRIM.A86` | polyline, polymarker, text (and the string echo), cell array, GDPs |
| `DDFILL.A86` | filled area: the edge table (16.16 fixed point), spans, filled circles, outlines |
| `DDCOL.A86` | the color table |
| `DDESC.A86` | escapes: the console (BDOS 6) and the overlay crosshair |
| `DDINP.A86` | input: locator, valuator, choice, string, input mode |
| `DDMOUS.A86` | the serial mouse: the 2651, the ident, the packets |
| `DDMATH.A86` | 32/16 divide, a degree sine, a Q15 multiply |
| `DM1K/DM800/DM640.A86` | the mode modules: `DMDESC`, the cz86gfx mode descriptor |

**How GDOS 1.3 calls a driver.** The program calls INT 224 with
CX = 0473H and DS:DX = the parameter block (five far pointers: contrl,
intin, ptsin, intout, ptsout). GDOS scales ptsin to device units on its own
stack and CALLFs the driver at code group:0000 with the caller's registers;
the driver returns with RETF.

**The entry** saves BP, DS and ES and gets its data group with
`MOV AX,SEG STKTOP`.
- That segment fixup is required, not just convenient. GDOS 1.3's loader
  always reads a fixup record after the groups, and a `.SYS` with none
  fails with `GIOS load error on Id 0000h`.
- It then copies the five pointers, switches to its own 384-word stack and
  copies the arrays into its own DSEG:
  - contrl, 12 words;
  - ptsin, contrl(2) points (at least 4, at most 1024);
  - intin, contrl(4) words (at least 16, at most 1024).
- So every module runs with DS = ES = SS = the data group, as ddcz's
  modules run with HL and the 8080's flat memory.
- On the way out it copies back contrl(3) and contrl(5), intout (at most
  128 words) and ptsout (at most 8 points). It also restores the caller's
  stack.

## Testing

GSXTEST 2 is the main check. `tools/pascal100/scripts/gsxshots.py` runs
every GSXTEST screen headlessly (all but the input tests, which wait for
keys), saves each as a PNG, and compares two sets pixel for pixel. It works
with this driver on pascal100 and with ddcz on altairsim:

```bash
tools/pascal100/scripts/gsxshots.py shoot gsx86 software/x86/ddcz86/work /tmp/s86
tools/pascal100/scripts/gsxshots.py shoot gsx80 software/rmac/ddcz/work /tmp/s80
tools/pascal100/scripts/gsxshots.py compare /tmp/s80 /tmp/s86 --diff /tmp/sdiff
```

Results are in "Verified" below.

Driving GSXTEST by hand:
- **Wait for a menu to finish printing before typing.** It drops a key typed
  while it prints.
- **Send ESC through the monitor:** `TYPE "\^["`.
- **Give the first screen time.** GSXTEST opens the workstation on the
  first test, and cz86gfx's `CZINIT` clearing the frame takes about 5 s of
  emulated time. A snapshot before that shows black, with a black palette.

### Verified

**GSXTEST 2 against ddcz, 1024x768 (2026-12-12).** All 38 screens, on
cadzilla86 (8086, 16-bit host bus) and on altairsim (ddcz, czgfx 1.7). Pixel
for pixel the same: 27, which are X, A1, C5, E5, F1-F5, G1-G9, L1-L6 and T2,
T4 and T5. The other 11 differ only for these two reasons:

- **GSX-86 rounds ptsout up** (C1-C4, M1-M4, T3, T6). GDOS 1.3 scales ptsout
  back to NDC as `((v·65536 + 2N−1) / N) >> 1`, so an 8-pixel character cell
  comes back as 342, not GSX-80's 341.
  - GSXTEST places its captions and text rows from that cell height, which
    puts them one raster row lower. compare reports C1-C4 as "each a 1-pixel
    shift (+0, +1)".
  - On M1-M4 the caption moves under a marker that stays where it was.
  - On T3 and T6 the requested sizes and the steps between rows and columns
    are NDC values worked out from the returned sizes, so they come out
    different: T3 prints 3404 where GSX-80 gives 3420.
  - The glyphs themselves are identical.
- **ddcz's cell array writes intout(1)** (A2, one 8x6 cell). ddcz's opcode
  10 sets its writing mode through SWRMOD, which stores the mode, 1, in the
  caller's intout(1).
  - GSXTEST's A2 draws its read-back array from intout, so on GSX-80 the
    first cell turns red.
  - This driver copies intin before it draws, so the cell stays as GSXTEST
    left it: -1, "could not read", drawn white. That is the right picture
    for a driver with no cell read-back.

**The other modes and machines (2026-12-12):**
- **800x600 and 640x480** (`--device 2` and `3`, against ddcz on
  altairsim).
  - At 800x600, 35 of 38 screens are the same.
  - At 640x480, 33 of 38 are the same.
  - The rest are the same two causes, plus C5 at 640x480. There every
    colour strip sits one pixel right, from how the two GDOSes scale ptsin X
    in that mode.
- **cadzilla286** (80286): 10 screens, all the same as on cadzilla86.
- **cadzilla88** (8088, `host_bus = "8"`, so cz86gfx's byte I/O): 7 screens,
  all the same.
  - Its CP/M 8-16 has no C:, and the work/ disk has 14K free after the three
    drivers. So `gsxshots.py` puts GSXTEST on its A: and erases it after.
- **The build:** `build.sh --verify` gives byte-identical `.CMD` and `.SYS`
  files from DOSBox and cdos86.
- **The GSX-86 demo machine:** `tools/demodisk86.py` puts the drivers and
  `ASSIGN.SYS` on its B:, a copy of `GSX86.DSK` (`demodisk/gsx86/`). `B:`,
  `GRAPHICS`, `GSXTEST` there draws the same X and G2 as above.

**DR Graph (2026-12-12, cadzilla86, `DDCZ1K`):** the TI Professional
CP/M-86 release, on `GSX86.DSK`.
- **How it runs:**
  - Type `A>GRAPHICS`, then `B:`, then `RUN GRAPH`.
  - Its `GRAPH.CMD` is a large-model program, so `RUN.CMD` (RUN-86 1.0, from
    the same DR Graph disk) loads it.
  - Typed as plain `GRAPH`, CP/M-86 loads it wrong and it crashes before its
    first GSX call.
- **What it does:**
  - It draws its menus as text through escape 5. ddcz86 passes that text on
    to the console as ANSI.
  - RECALL (2) of `SAMPLE.DAT`, then Display (9), draws the SGM chart.
    - The chart has three curves: two hatched bar series and a line.
    - It also shows the legend, the axes in stroke text, and the titles in
      two text sizes.
    - "Press <RETURN> to continue" sits on the bottom row.
  - MULTIPLE (7), format 1, with `SAMPLE.DAT` as both a and b, draws the
    two charts side by side, each scaled into its half of the page.
    - It takes about 2.5 minutes in pascal100. DR Graph does its arithmetic
      in its own 8087 emulator (INT 34h-3Fh), and pascal100 has no 8087.
  - After each one, RETURN goes back to its menu. `0` `0` exits to `B>`.
- **The name:** RECALL needs the whole name, `SAMPLE.DAT`. Typing `SAMPLE`
  gives "Cannot open file", because DR Graph adds no type.
- **Two runs:** they gave identical pictures.

**DRI's test suite (2026-12-12, cadzilla86, `DDCZ1K`):** on
`GSX86TST.DSK`, each program run as `RUN <name>` from B: with the suite's own
RUN-86 1.1.
- **The damaged disk:** the GSX-86 1.3 set's Test Suite Vol 3 is damaged.
  - Its TESTGIOS, MODETEST and RUBAND have no CMD header, and that alone
    caused the `Bdos Err On F: Select` seen earlier.
  - The disk now takes them from `gsx-tst.zip`
    (`tools/pascal100/upstream/README.md`).
  - RUN-86 1.1 works on CP/M-86 1.1. DR Graph's RUN-86 1.0 isn't needed for
    the suite.
- **TESTGIOS:** all 17 frames run, and it exits to `B>`.
  - Frames 1 and 3-10 draw as `TSTSUITE.DOC` describes. Frame 3's mode 3
    line vanishes, as the doc says it should.
  - Frame 2's escapes go to the console as ANSI, so the graphics screen
    stays blank.
  - Frame 8 (cell inquiry) and frame 9 (line widths) show this driver's
    limits: no read-back, and one width only.
  - Frames 11-13 (color representation) look alike. That is correct:
    frames 12 and 13 inquire index 1 and set it back to the same value.
  - Frame 14 draws a polygon through 5 locator points. Frame 15 shows
    `KEY=2` for a choice. Frame 16 shows the string typed with echo off.
  - Frame 17 asks for echo (intin(3) = 1) but passes no echo point
    (contrl(2) = 0). This driver, like ddcz, echoes only at a given point,
    so nothing shows while typing. The string comes back right.
- **MODETEST:** its one screen draws every primitive in the four writing
  modes, over a red and a black background.
- **SCRN01-26, SCRNX0, SCRNX1:** 80 screens, all run.
  - SCRN01's Open Workstation table matches this driver's answers, except
    "Min/Max Line Widths 0/0". The driver returns 1 pixel; why the test
    shows 0 is not yet known.
  - The suite spaces its rows by the smallest character height, which is 7
    pixels here. So most screens are small, in the top part of the screen.
  - **SCRN12** (zero-length primitives) shows two red ellipses. They are its
    "neg. vertices" fill areas (76 and 75 points), and neither is a driver
    fault.
    - The one with x >= 0 is drawn against the left edge.
    - The one with negative x lands at the right edge, because GDOS 1.3
      scales NDC to pixels with `SHL AX,1` then an unsigned `MUL`. That drops
      the sign, so x = -6584 reaches the driver as 818.
    - Its pie, arc and circle calls all pass their points; they draw
      nothing visible.
    - Since the fill takes 255 vertices (for DR Draw), all 76 and 75
      points are filled, not the first 48. The wrapped points then cut
      triangular notches in both shapes. SCRN09-11 are unchanged.
  - SCRN24-26 are timing tests that clear the screen at the end, so their
    pictures are blank.
  - SCRN27's text never settled into one picture for `gsxshots.py`, and
    SCRN28 and 29 were not run.
- **SCRN20A-23 are not on the disk.** These are the locator, choice, string
  and valuator tests, from `gsx-tst.zip`. With them the suite needs 656K,
  and the disk holds 596K.

**The mouse (2026-12-15, cadzilla86 and cadzilla286, `DDCZ1K`):** moved
with the MCP `mouse` tool, read from snapshots.
- **GSXTEST E3** ("Query mouse") shows 1; with `ss1:serial` connected to
  `null` it shows 0.
- **I1, locator request:** a move of +100, -50 (up 50) and a left click give
  19584, 18518 (NDC: 100 pixels right and 50 up from the middle) and
  terminator 32. On cadzilla286, -64, +32 and a right click give 14336,
  15019 and 33.
- **I2, locator sample:** the coordinates follow each move; a right click
  shows terminator 33.
- **I3, valuator request:** 30 counts up from 100 gives 130; a left click
  ends it with 32. **I4, valuator sample:** follows the mouse.
- **Keys** still work with the mouse in place, and with no mouse: two right
  arrows and an up arrow, then `A`, give +16, +8 pixels and terminator 65.
- **DR Draw:** the left button is PICK (Create, Add, Lines, each point) and
  the right is DONE. The points land where the crosshair is (snapped to
  DR Draw's grid).
- **No change otherwise:** GSXTEST 2's 38 screens are the same, pixel for
  pixel, as before the mouse, and `build.sh --verify` gives byte-identical
  drivers from both hosts.
- **By hand (2026-12-16, cadzilla86, DR Draw, `capture=on`):** no grab
  before DR Draw opened the workstation; after it, a click grabbed the
  pointer, the banner, the terminal line and the title prefix showed, the
  crosshair reached every edge and realigned against them, Ctrl+Alt let
  go, and the pointer came back by itself when DR Draw closed. (Without
  capture, an earlier try showed the crosshair drifting from the pointer
  and unable to reach the edges; pascal100 now scales window motion to
  picture pixels and has capture.)
- cadzilla88 and cadzilla286cd have not been tried with the mouse.

**Not yet run:**
- `GRAPHICS NO` after a run.

## DR Draw (2026-12-12, cadzilla86, DDCZ1K)

DR Draw 1.0 for CP/M-86 (the IBM PC set on `GSX86.DSK`, `DRAW` from B:)
runs on ddcz86 after the four driver changes above.
- **Title and menus:** the title picture draws as it should. The menu bar,
  the prompt line and the grid draw cleanly.
- **Keys:** the menus are keyboard-driven.
  - TAB and BS move the highlight; space (20H) is PICK, and `!`
    (21H) is DONE.
  - DR Draw reads a key by sampling the locator until a call returns a key
    with no point. That is why a sample terminator returns the key alone.
  - The arrows move the crosshair, 8 pixels a press (^E ^X ^S ^D: 1).
- **Checked:**
  - Recall the sample `T1` (a Santa face).
  - Add a filled circle: Add, Circle, PICK the centre and the radius, Filled.
  - DONE back to the main menu.
  - Save as `T2`, then Recall `T2` in a new session: the picture comes back
    with the circle.
  - Directory asks "On which drive?".
  - On 2026-12-15, a new drawing `T3` (Create) with one of each:
    - **Lines:** PICK each point, then DONE. The rubber band follows each
      pick.
    - **Bar:** PICK two corners; it is filled in the fill color.
    - **Arc:** PICK the centre, the radius/start and the end, then Open (an
      arc) or Filled (a pie). Both go counterclockwise from start to end.
    - **Text:** PICK the start, type, RETURN, then DONE. It echoes with an
      underscore cursor as it is typed. Here space is a character, not PICK.
  - Save `T3`, then Recall it in a new session: every element comes back.
    The grid is redrawn after the elements, so its dots show on the fills.
  - The Add submenu's highlight goes back to Text each time.
- **Not tried:** polygons, markers, Change/Move/Copy/Delete, View and
  Output.
- **After the changes:** GSXTEST 2 is 38 of 38 the same as before them, and
  `build.sh --verify` gives byte-identical drivers from both hosts.

## Known limits

- **ddcz's limits:**
  - line width 1 only;
  - no inquire cell array;
  - text rotation in 45-degree steps;
  - pie slices filled as 10-degree polygons;
  - polygons filled up to 255 vertices (ddcz: 48).
- **Input:** the keyboard, and a Microsoft serial mouse on the SS-1 at
  5CH for the locator and valuator. No tablet; the port is fixed.
- **Array caps:** at most 1024 ptsin points and 1024 intin words are taken,
  and at most 128 intout words and 8 ptsout points are given back.
- **No real-board run yet.** There is no 16-bit S-100 host for the board,
  so the driver has run only on pascal100.
