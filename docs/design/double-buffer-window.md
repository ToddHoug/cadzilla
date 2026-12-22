# Double buffering and the window screen: a design for the graphics libraries

This note looks at two ways for czgfx, cz88gfx and cz86gfx to use the frame
memory that no library touches today:
- **double buffering** on the base screen: draw into a hidden buffer, then
  switch the display to it in one register write;
- **the ACRTC window screen** (DN 3): a rectangle of the display, at a
  programmable place and size, that shows another part of memory, with its
  own overlay.

**Status (2026-12-21):** built in cz88gfx 1.8, czgfx 1.8 and cz86gfx
1.9, all dev and not released yet. It runs on altairsim in
`software/z88dk/czdbwin` and `software/m80/dbwin`, and on pascal100 in
`software/x86/czdbwin86` (word and byte I/O); all three draw the same
frame memory and leave the same ACRTC registers. The design was written from the HD63484 manual
(`docs/datasheets/HD63484_User_Manual.md`), the board's U48 equations
(`pld/src/u48b.pld`) and altairsim's model (`src/boards/cadzilla.cpp`,
`src/chips/hd63484.cpp`). The points marked **board test** need the real
chip, because neither emulator can answer them.

## Where the libraries were before this design

This section is the starting point, before czgfx/cz88gfx 1.8 and cz86gfx
1.9. The memory and screen use as built now, with the other programs that
store data in video memory, is in `docs/design/video-memory-map.md`.

All three libraries set the chip up the same way (`CZINIT`):

| Screen | DN | Setup | Use |
|---|---|---|---|
| Upper | 0 | SP0 = 0, SE0 off, MWR0 = CHR + MW1/8 | the overlay's drawing screen, never displayed |
| Base | 1 | SP1 = height, SE1 on, MWR1 = MW, SAR1 = 0 | the picture, frame word 0 on |
| Lower | 2 | SP2 = 0, SE2 off, MWR2/SAR2 not written | unused |
| Window | 3 | HWR/VWS/VWW = 0, SE3 off, MWR3/SAR3 not written | unused |

Every frame fetch of word A also loads overlay word A/8. U19's display
address is MA3-MA19, so its A16 is frame address bit 19. Both ORGs sit on the
bottom-left pixel, with Y up: frame (H-1) × MW on DN 1, overlay (H-1) × MW/8
on DN 0. OLSEL stays 0. No font or other data is cached in video memory.

## The memory picture: two halves

Frame word bit 19 and the overlay's A16 split the memory into two matching
halves:

| Half | Frame words | Overlay words | Drawn with |
|---|---|---|---|
| 0 | `00000-7FFFF` (1 MB) | `00000-0FFFF`, OLSEL = 0 | DN 1 ORG + 0, overlay with OLSEL 0 |
| 1 | `80000-FFFFF` (1 MB) | `10000-1FFFF`, OLSEL = 1 | DN 1 ORG + 80000H, overlay with OLSEL 1 |

Every picture fits in one half, even 1024x768 (60000H words). So:
- **buffer b starts at frame word b × 80000H**, and its overlay is OLSEL
  half b, at the same CHR-screen addresses the libraries already use. Each
  buffer gets its own overlay for free, with no change to MWR0 or the
  overlay ORG;
- **below each picture is free memory** with a matching free overlay, R
  rasters of it at the picture's own width:

| Mode | Words/raster | Picture | Free rasters below it, R | Drawing Y |
|---|---|---|---|---|
| 640x480 | 320 | `00000-257FF` | 1158 | -1 to -1158 |
| 800x600 | 400 | `00000-3A97F` | 710 | -1 to -710 |
| 1024x768 | 512 | `00000-5FFFF` | 256 | -1 to -256 |

  (The same again below buffer 1.) In drawing coordinates this memory is just
  Y < 0. The frame and overlay ORGs already put it there, so every drawing
  call, GCOPY included, can reach it without any new addressing code.
- **dxfview's display list** (frame words `60000H` and up, about 32 KB) is in
  half 0's free rasters at 1024x768. It stays compatible with double
  buffering as long as it stays under 256 KB (`60000-7FFFF`).

There is one rule for any buffer placed somewhere else. It must start on a
multiple of 8 words, because a fetch reads all eight banks at `addr >> 3` and
MA2-0 pick no bank. Its overlay, from start/8 to end/8, must also not cross
the 64K-word boundary, because a CHR screen addresses only 16 bits. The b ×
80000H layout meets both in every mode. At 640x480 and 800x600 more buffers
would fit, but only two have overlays that don't straddle.

## Double buffering

### The flip

The base screen's start address is SAR1, at rCC-rCF:
- **rCC**: SDA (bits 11-8; the board has no dot-shift hardware, so 0) and
  SAH (bits 3-0, address bits 19-16);
- **rCE**: SAL, address bits 15-0.

Buffers at 00000H and 80000H differ only in SAH. A flip is therefore **one
word write to rCC**: 0000H shows buffer 0, 0008H shows buffer 1. The chip
can't catch a half-written start address, whenever it samples SAR.

To flip:
1. **Wait for the ACRTC to go idle** (`CZWAIT`). Commands still in the FIFO
   carry the old ORG, so they would land in the buffer that is about to be
   shown.
2. **Wait for vertical blanking** (below), so the switch doesn't tear.
3. **Write rCC** with SAH = the buffer to show, then put AR back on r00, as
   every library register write does.
4. **Retarget drawing at the other buffer**, if the call swaps the two
   buffers (below).

### Waiting for vertical blanking

The ACRTC has no vertical-sync flag in SR and no vsync interrupt. The board
puts no sync signal on a readable port, and MODE is write-only. The only
source is the **raster counter RCR (r80)**. It is read-only, counts the raster
being scanned, needs HSW ≥ 3 (all three modes have 6 or more), and "should
only be read when HSYNC is high".
- czdiag and czdiag86 already read it (`RCRRD`: high, low, high again,
  retried if the two high bytes differ), and it passes on board B (czdiag
  30/30).
- AR steps by itself above r80, on reads too. So set AR to r80 before each
  read and back to r00 after, exactly as `RCRRD` does.
- A read during HSYNC can return garbage. Requiring two reads in a row to
  agree filters that out.
- The blanking interval is the rasters outside VDS+1 to VDS+H. **Board
  test:** where RCR's 0 sits relative to VSYNC isn't stated in the manual.
  Measure it once per mode (a czdiag-style stage: sample RCR against the
  known VDS), and keep the range in the mode descriptor.
- **Emulators:** altairsim and pascal100 always read RCR as 0
  (`docs/design/altairsim-updates.md` already lists this). So the wait needs
  a bound: give up after a frame's worth of reads, and flip anyway. Otherwise
  every flip hangs in the emulator. czdiag's "RCR is no use" check is the
  same test.
- The polling loop does an IN to the ACRTC on every pass. It must obey the
  next-fetch rule (no IN/OUT whose next fetch is at xx70-77; memories
  `flicker-16px-bars`, `autodemo-real-board-hangs`), checked with
  `software/z88dk/cz88gfx/tools/chkalign.py`.

**Board test:** whether the chip takes a new SAR1 at the next frame, or at
the next raster (which would tear a flip made mid-frame), isn't stated.
Writing it in blanking is safe either way. A test that flips mid-frame on
purpose would show which. (Answered on board B: *Board results* below.
Writing it at the start of the blanking was **not** safe.)

### What follows the draw buffer

Selecting the draw buffer b changes four things in the library. They are all
values it already keeps:
- **The frame ORG.** The second ORG word holds address bits 19-12 in its low
  byte: 405FH becomes 40DFH for buffer 1 at 1024x768. `CZFRM` sends the
  descriptor's ORG with bit 7 of that word set to b. (In `CZDPB` the frame's
  ORG is at +8.)
- **The CLR's RWP** in `CZCLS`: 4000H becomes 4080H. `CZCLS` clears the draw
  buffer.
- **OLSEL** = b in `CZMREG`. `CZOVL` and `CZOCLS` then draw and clear buffer
  b's overlay with the ORG and RWP they already send. Change OLSEL only once
  the ACRTC is idle, as czdiag's overlay test does: a CHR command still
  running would continue in the other half.
- **Read-backs** (`CZRDOT`, `GGETCP`, PAINT) go through the ORG, so they
  follow it with no change.

### Proposed calls

Following each library's naming (czgfx macro / routine; cz88gfx the same plus
`cz_` C bindings; cz86gfx routines):

| czgfx macro | Routine | C | Does |
|---|---|---|---|
| `GDBUF` | `CZDBUF` | `cz_dbuf()` | Start double buffering: clear buffer 1 and its overlay, then draw on 1 while 0 is shown |
| `GDRAWB n` | `CZDRWB` | `cz_drawbuf(n)` | Draw on buffer n (frame and overlay) |
| `GSHOWB n` | `CZSHWB` | `cz_showbuf(n)` | Wait idle and blanking, then show buffer n |
| `GFLIP` | `CZFLIP` | `cz_flip()` | Show the draw buffer and draw on the other one |
| `GVBL` | `CZVBL` | `cz_vbl()` | Wait for vertical blanking (bounded) |

`CZINIT` stays as it is: it draws on buffer 0, shows buffer 0 and clears only
buffer 0. A program that never calls these sees no change. The cost is the
four state bytes above and a few hundred bytes of code. It belongs in its own
module, so a program that doesn't double-buffer doesn't link it.

### Overlay behaviour to document

Because each buffer has its own overlay half, **the overlay flips with the
picture**.
- That suits animation, where the HUD is redrawn every frame.
- A static overlay (a grid, labels) has to be drawn into both halves once.
- An XOR cursor drawn on the shown buffer has to move with the flips.

A `GOVSEL n` that picks the overlay half apart from the draw buffer would let
a program draw a fixed overlay into the shown half. Leave it out until a
program needs it.

## The window screen

### What the hardware gives

The window is the ACRTC's fourth screen, DN 3. In single and interleaved
access it has priority over the background wherever they overlap. It is set
by:
- **HWR (r92):** HWS (start, from the HSYNC rise) and HWW (width), in memory
  cycles, like HDR;
- **VWS (r94) and VWW (r96):** start and height in rasters. VWS must be ≥ VDS,
  and VWW can't be 0;
- **MWR3** (graphic, = MW1, so the source has the picture's layout), **SAR3**
  (the source's top-left word) and RAR3 = 0;
- **DCR:** SE3 = 11 shows it (4300H with the base on). SE3 = 10 blanks it.

The board needs nothing extra. U48 does not use ~DISP1 or ~DISP2: any
memory cycle with ~AS low, ~DRAW high and ~HSYNC high is a display fetch, and
it is shown. The overlay comes along by itself: a window fetch of word A
loads overlay word A/8, as every fetch does. **The window shows its source
rectangle's picture and its overlay**, from either half, which is what this
design asks for. altairsim and pascal100 model it the same way: a window run
per raster, from SAR3 + row × MW3, with the overlay word `addr >> 3`. So it
can be built and seen in the emulator.

### Limits

- **16-pixel steps across.** A single-access memory cycle is one 8-word fetch
  of 16 pixels, so the window's x and width are multiples of 16 at 800x600
  and 1024x768. At 640x480 (interleaved) HWR counts 8-pixel cycles with a
  fetch every second one, so it is 16 pixels in practice too.
- **The source is 16-pixel aligned too.** SAR3 must be a multiple of 8 words,
  because MA2-0 pick no bank on a display cycle. Vertically, both the place
  and the source are free to the raster.
- **Keep it inside the picture.** The board shows every fetch, so a window
  that strays into a porch would drive pixels where the monitor expects
  blanking. The library has to clamp it to the base screen's display area.
- **No zoom.** ZFR is not supported by the board, so a "magnifier" is only
  possible by drawing an enlarged copy into the source.
- **A CHR screen must never be displayed.** MWR3 is always graphic.

### Board tests

The real chip differs from the manual's horizontal rules for the base screen
(`docs/design/video-timing-test.md`). Single access makes HDW+2 fetches a
line, the first one cycle before ~DISP1, and a front porch under 5 cycles
stretches the line. The window probably has the same habits, and the
emulators follow the manual. Measure, at least at 1024x768 and 640x480:
1. **The window's first fetch:** where it lands against HWS, and how many
   fetches HWW gives (HWW+1? HWW+2?). By analogy with HDR, expect
   HWS = HDS + x/16 and HWW = w/16 − 2, but take the formula from the board.
2. **Whether the base screen picks up correctly to the right of the
   window:** does its address skip the cycles the window took, or stall?
   altairsim assumes it skips.
3. **The edges:** whether a window at the picture's left or right edge, or
   one fetch wide, behaves.
4. **Turning SE3 on and off mid-frame:** whether it tears or upsets the line
   timing.

A small z88dk test program in the style of `czflick` can step HWS/HWW and
SAR3 over a test card, with the owner reading the screen.

### What it is good for

- **Pop-up panels at no redraw cost.** Draw a menu, palette or dialog once,
  in colour and with its own overlay, into free rasters (Y < 0). `GWINON`
  shows it over the picture and `GWINOFF` takes it away. The picture under it
  is never touched, so nothing has to be saved or restored, unlike drawing
  the panel into the picture. DR Draw-style menus and dxfview's status bar
  are candidates.
- **Picture in picture:** show part of the other buffer, or a second view
  prepared off screen.
- **A fixed panel over a moving background:** if the base screen is panned by
  SAR1 (a larger MW over a virtual canvas, which is not part of this design),
  the window stays put.

### Proposed calls

| czgfx macro | Routine | C | Does |
|---|---|---|---|
| `GWIN x,y,w,h,sx,sy` | `CZWIN` | `cz_win(x,y,w,h,sx,sy)` | Place the window at x,y (bottom-left, Y up, like everything else), w × h, showing the source rectangle whose bottom-left is sx,sy of the draw buffer (sy < 0 for free rasters). x, w and sx are rounded down to 16; it is clamped to the picture. Returns C if less than 32 × 1 is left (HWW = w/16 − 2 can't go below 0) |
| `GWINON` / `GWINOFF` | `CZWON` / `CZWOFF` | `cz_winon()` / `cz_winoff()` | SE3 = 11 / 00 in DCR, written in blanking (`CZVBL`) |

From these, SAR3 = buffer base + (H − 1 − (sy + h − 1)) × MW + sx/2. VWS is
VDS plus the top raster, and HWS/HWW come from the board-measured formula.
`CZINIT` keeps the window off and now also writes MWR3, SAR3 and RAR3 (0),
so DN 3 is always defined.

## Drawing into free rasters

Both features lean on drawing at Y < 0. That already works in the default
drawing mode, which has no area check. Two things to document:
- **An area mode clips there.** ADR's YMIN is 0, so a program that clips
  (dxfview) must widen ADR (`GAREA`) to draw a panel, and narrow it again.
- **Careless drawing lands there too.** An unclipped shape that runs below
  Y = 0 writes into the free rasters, and would damage a panel or dxfview's
  list. This is true today; the new uses make it matter more.

## As built in cz88gfx 1.8

Where the build differs from the plan above, or settles one of its
questions:
- **Blanking edge.** `CZVBL` waits for RCR to read inside the display,
  then past it, each twice in a row. Polling stops after 32 equal reads (no
  counter: the emulators) or 8192 reads. `CZVB0` was first VSW + VDS + 1;
  board B showed it is VDS + 1, and that the flip must come before the
  blanking (*Board results* below).
- **The descriptor** has 4 more bytes: `CZVB0` (a word), HDS and VDS.
- **The window's source** is the buffer drawn on when `GWIN` is called,
  and stays there. `czdbwin` places it with `GDRAWB 0` round the call.
- **`GRDOT` keeps its contract**: it reads only Y 0 to `CZYMAX`, so the
  free rasters can't be read back with it.
- **`CZINIT` defines the window screen**: MWR3 = MWR1 in each mode's table,
  then RAR3/SAR3 = 0 and VWW = 1, since 0 can't be used.
- **Checked on altairsim** (`czdbwin`):
  - the buffers, their overlay halves and the panel decoded from a
    snapshot;
  - the ACRTC registers read back with monitor `O 70`/`I 72`;
  - one box per buffer after 64 flips;
  - `GINIT` restoring everything.

## Board results (board B, 2026-12-21)

`czdbwin` (cz88gfx 1.8) and `dbwin` (czgfx 1.8), both then dev, on board B, a
revision A board, on the real Altair (an 8080), at 1024x768:
- **Passed:** read-back; "Raster counter: running"; both buffers, their
  overlays and the window placement; the flips by `0`/`1`; the window moves
  (`R`, `U`); `Q` restoring the board.
- **RCR** reads cleanly, by `CZRREG` (AR set per byte) and czdiag's way (AR
  once, then high and low). It counts 0 to 805 (VC = 806) and wraps to 0.
  The only odd values are carries between the bytes, which the high-low-high
  check rejects. Fig 3.14 puts VSYNC at the end of the count, so RCR 0 is the
  raster after VSYNC, and the first displayed raster is **VDS + 1**, not
  VSW + VDS + 1. The descriptors now say 29 at 1024x768, 23 at 800x600 and
  33 at 640x480.
- **The animation tore.** The box split at the same raster every frame:
  the upper half moved smoothly, the lower half flickered; half-erased boxes
  and un-erased strips were left behind. Tests, each a DDT patch:
  - `CZVBL` as a `RET`: whole boxes, random tearing (no wait, as expected);
  - an `ABT` after `CZVBL`: no change, so it isn't a leftover FIFO word;
  - RCR sampled in a loop: clean and monotonic; `CZVBL` returned at about
    RCR 10-25, in the back porch;
  - drawing delayed half a frame after each flip: **clean**;
  - the flip moved to RCR ~780-805 (the descriptor's word 35 → 10), no
    delay: **clean, no tearing anywhere**.

  So the chip takes a new SAR1 **once a frame, near the frame's start**,
  between about RCR 805 and RCR 10. A flip written just after that point
  shows a frame late. Meanwhile the program draws on the buffer it thinks is
  hidden but is still on the screen, and the beam catches it half drawn.
- **The fix** (cz88gfx 1.8 and czgfx 1.8, released; cz86gfx 1.9, dev): `CZSHWB`
  writes SAR1 in the picture's last 24 rasters (`VLATE`), then waits for
  RCR to read past the picture and back inside the next one (`VNEWF`)
  before it returns, so the other buffer is free to draw on at once.
  `CZVBL` itself still returns at the blanking's start.
- **The panel's overlay was speckled** white over its green. Nothing clears
  the overlay under the free rasters (`CZOCLS` clears the picture's part),
  and the real SRAM powers up random. The test programs now clear it with a
  filled box in `OVCLR` before drawing on it.
- **Unerased strips** (16 px wide, random places, a few per 64 flips) stayed
  after the flip fix, wherever drawing started. Cause: the flip's MODE write
  (OLSEL) moves the ACRTC's AR on the revision A board, as a Bt453 write
  does, so the ORG that follows sometimes went to a control register and the
  frame's erase and draw landed in the buffer on the screen. An AR reset
  after every MODE write (`CZAR0` in cz88gfx, `XRA A`/`OUT ACRSR` in czgfx;
  `CZDRWB`, `CZOVON`, `CZOVOF`) cured it. A revision A workaround
  (`docs/design/reva-workarounds.md`, H4); cz86gfx has none.
- **Rerun, both fixes in, no patches:** `czdbwin` and `dbwin` each passed:
  the panel solid green, and 128 flips (two `A`s) with no tearing and no
  strips in either buffer.
- **The link pads.** Both programs had board accesses whose next fetch fell
  at xx70-77H (cz88gfx's `CZOPAL` and `CZRREG`, czgfx's `CZRREG`, later
  czgfx's `OUT MODEREG` in `CZDRWB`). Each has a `REVA-HAZARD` pad before its
  stack, chosen by rescanning the `.COM`.

## Order of work

The libraries are separate (CLAUDE.md: a session works in one library only),
so in turn:
1. **Board tests first:** RCR's blanking range per mode, the SAR1 latch
   point, and the window's horizontal rules (above). They decide the
   formulas. RCR and the SAR1 load point are measured at 1024x768 (*Board
   results*); the other modes and the window's horizontal rules aren't.
2. **cz88gfx 1.8:** double buffering, then the window, with C bindings, a
   check in `CZ88CHK`/`czcchk.c`, and a demo run on altairsim and then on
   board A or B. Built, run on altairsim and on board B (`czdbwin`;
   *Board results*), and released as 1.8 (2026-12-21).
3. **czgfx 1.8** and **cz86gfx 1.9**: the same calls, ported. czgfx's
   rev-A board workarounds stay. czgfx 1.8 is built and run on altairsim
   (`dbwin`: frame, overlay and registers byte-identical to `czdbwin`'s),
   passed on board B and released (2026-12-21).
   cz86gfx took it as 1.9 (1.8 was already released), with `CZRREG`'s word
   and byte bodies in `CZPORT`; `czdbwin86` matches byte for byte on both
   buses; cz86gfx needs the byte and word paths for
   the rCC write and the RCR read (`CZBUS`).
4. **altairsim/pascal100:** model RCR (already on the work list). Then
   `CZVBL` is exercised in the emulator, not just bounded.
