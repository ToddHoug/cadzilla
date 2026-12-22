# CADzilla video memory and screen usage

This note covers how the graphics libraries (czgfx, cz88gfx, cz86gfx) and
the programs built on them use:
- the board's video memory;
- the HD63484's four screens.

It describes the state of the code, not a proposal. Why it is laid out this
way, and the board tests still open, are in `docs/design/double-buffer-window.md`.

**Status (2026-12-21):**
- Everything below holds in czgfx 1.7, cz88gfx 1.7 and cz86gfx 1.8, the
  released versions, except where a section says it comes from **dev**.
- **dev** means double buffering and the window screen, added in czgfx 1.8,
  cz88gfx 1.8 and cz86gfx 1.9. They are not released, and they have run only
  on altairsim and pascal100, not on a real board yet.
- All three libraries use the same tables and send the ACRTC the same words.
  The examples below are from cz88gfx (`software/z88dk/cz88gfx/src/CZINIT.Z88`).

## The memories

| Memory | Parts | Size | Addressed as | Shown as |
|---|---|---|---|---|
| Frame buffer | U11-U18, 128K x 16 each | 1M words = 2 MB | 20-bit word address; bits 2-0 pick the chip (bank) | 8 bpp: a word holds 2 pixels, a fetch reads all 8 banks = 16 pixels |
| Overlay | U19, 128K x 16 | 128K words = 256 KB | two halves of 64K words; MODE OLSEL is A16 | 1 bpp in the Bt453's overlay colour, one bit per frame pixel |
| Pattern RAM | inside the ACRTC | 16 words | WPTN | never shown; text and fill patterns |

**Each display fetch reads both memories.** A fetch of frame word A also
loads overlay word A >> 3, so its 16 bits line up with the 16 frame pixels of
that fetch. U19's display address is MA3-MA19, so frame bit 19 is overlay A16.
So:
- frame words `00000-7FFFF` show overlay half 0;
- frame words `80000-FFFFF` show overlay half 1.

OLSEL plays no part in display. It only picks which half a CHR drawing screen
reaches, because a CHR screen has a 16-bit address. README.md, "MODE
register", has the bits (OLEN, OLSEL, ~DISPEN).

## The four ACRTC screens

| Screen | DN | Register setup (`CZINIT`) | Displayed | Use |
|---|---|---|---|---|
| Upper | 0 | SP0 = 0; MWR0 = CHR + MW/8 (640: 8028H, 800: 8032H, 1K: 8040H); SE0 = 00 | never | **The overlay's drawing screen.** With CHR set, its words go to U19. A CHR screen must never be displayed, so SE0 is always 00 |
| Base | 1 | SP1 = height; MWR1 = MW (320, 400 or 512 words); RAR1 = 0; SAR1 = 0; SE1 = 11 | yes | **The picture**, from frame word 0. **dev:** SAR1's high word picks the buffer shown (below) |
| Lower | 2 | SP2 = 0; SE2 = 00; MWR2/SAR2 never written | no | unused |
| Window | 3 | HWR = 0, VWS = 0, SE3 = 00 (VWW = 1 on dev) | **dev:** on request | Unused before dev. **dev:** a movable rectangle showing any 16-pixel-aligned part of frame memory, with its overlay. MWR3 = MWR1, RAR3 = 0, SAR3 = 0 until `CZWIN` places it |

DCR (r06) is 4000H: only the base screen is shown. **dev:** it is 4300H while
the window is on (`CZWON`), and back to 4000H after `CZWOFF`.

The base screen fills the display. So the window is the only other screen
that can be shown, because SP0 = SP2 = 0 gives the upper and lower screens no
rasters.

## Drawing origin and coordinates

Both drawing screens put the ORG on the **bottom-left pixel, with Y up**:

| Mode | MW (words/raster) | Frame ORG (DN 1) = (H-1) x MW | Overlay ORG (DN 0) = (H-1) x MW/8 |
|---|---|---|---|
| 640x480 | 320 | `256C0` | `4AD8` |
| 800x600 | 400 | `3A7F0` | `74FE` |
| 1024x768 | 512 | `5FE00` | `BFC0` |

- A pixel's word is ORG − Y x MW + X/2. The top raster is word 0 of the
  buffer.
- **Y < 0 is the memory below the picture**, the free rasters in the next
  section. Every drawing call can reach it, `GCOPY` included, with no extra
  addressing code.
- **Y > YMAX lands at the end of memory.** The address wraps in 20 bits, so
  in buffer 0 it lands in buffer 1's free rasters.
- An area-checking mode (ADR YMIN = 0) clips both.

`CZFRM` and `CZOVL` switch drawing between the frame and the overlay. Each
resends its screen's ORG from the mode's drawing parameter block (`CZDPB`
+8 and +14). On dev, both go through `CZORG`.

## Frame memory map

### One buffer (the default)

| Mode | Picture | Free (never displayed) | Free rasters at Y < 0 |
|---|---|---|---|
| 640x480 | `00000-257FF` | `25800-FFFFF` | 1158 in half 0, and all of half 1 |
| 800x600 | `00000-3A97F` | `3A980-FFFFF` | 710 in half 0, and all of half 1 |
| 1024x768 | `00000-5FFFF` | `60000-FFFFF` (1.25 MB) | 256 in half 0, and all of half 1 |

`CZINIT` and `CZCLS` clear only the picture. The free words keep whatever was
left there.

### Two buffers (dev)

Frame bit 19 splits memory into two matching halves of 1 MB. Each half has its
own overlay half:

| Buffer | Frame words | Overlay | Drawn through |
|---|---|---|---|
| 0 | `00000-7FFFF` | U19 `00000-0FFFF`, OLSEL = 0 | the ORGs above |
| 1 | `80000-FFFFF` | U19 `10000-1FFFF`, OLSEL = 1 | the frame ORG + 80000H; the same overlay ORG, with OLSEL = 1 |

The library keeps two state bytes, `CZDRB` (the buffer drawn on) and `CZSHB`
(the buffer shown). Each is 00H or 80H: frame address bits 19-12.
- **Drawing:** `CZORG` ORs `CZDRB` into the low byte of the frame ORG's
  second word (405FH becomes 40DFH at 1024x768). `CZCLS` does the same to
  the CLR's RWP (4000H | `CZDRB`), and so does `CZRDOT`. `CZDRWB` also sets
  OLSEL, so the overlay calls draw and clear that buffer's half, once the
  ACRTC is idle.
- **Showing:** `CZSHWB` writes SAR1's high word (rCC) with SAH = 0 or 8 in
  vertical blanking, which `CZVBL` finds by polling RCR (r80). SAR1's low
  word stays 0.

Each buffer keeps the free rasters below its picture: 1158, 710 or 256, as in
the table above. Buffer 1's are at `80000H` + the picture's size.

## Overlay memory map

The overlay is a scaled copy of the frame layout: each overlay word is 8
frame words.

| Mode | Overlay words/raster | Picture's overlay (each half) | Free overlay (each half) |
|---|---|---|---|
| 640x480 | 40 | `0000-4AFF` | `4B00-FFFF` |
| 800x600 | 50 | `0000-752F` | `7530-FFFF` |
| 1024x768 | 64 | `0000-BFFF` | `C000-FFFF` |

- `CZOCLS` clears the picture's part of the half that OLSEL picks.
- OLEN in MODE shows or hides the whole overlay. Hiding it keeps its contents.
- The free overlay words are the free frame rasters' overlay. A panel drawn
  at Y < 0, on the frame and on the overlay, keeps both together. That is
  how the window shows a panel complete with its overlay.
- Nothing clears the free overlay words, and on the real board the overlay
  SRAM powers up random: a panel there shows white speckle until its user
  clears it (a filled box in `OVCLR` over the panel, as `czdbwin`, `dbwin`
  and `czdbwin86` do). The emulators power up 0, so they hide this.

## The window screen (dev)

`CZWIN` takes x, y, w, h, sx and sy: the window's bottom-left corner on screen
and its size, then the bottom-left of its source in the buffer drawn on.
sy < 0 reaches the free rasters. From these it writes:

| Register | Value |
|---|---|
| HWR (r92) | HWS = HDS + k·x/16, HWW = k·w/16 − k − 1 (k = 2 at 640x480, interleaved; 1 otherwise) |
| VWS (r94) | VDS + the rasters above the window |
| VWW (r96) | h |
| SAR3 (rDC/rDE) | the buffer's base + (YMAX+1 − h − sy) × MW + sx/2 |

Rules:
- x, w and sx are rounded down to 16 pixels, because a fetch is 8 words and
  MA2-0 pick no bank.
- The window is clamped to the picture. The board shows every fetch, so a
  window in a porch would drive pixels where the monitor expects blanking.
- It is refused if less than 32 x 1 pixels is left.
- The source stays in the buffer that was drawn on when `CZWIN` was called.
- The HWS/HWW rule follows the base screen's measured habits. **It is still
  to be checked on the board** (`double-buffer-window.md`, *Board tests*).

## Text and fonts: nothing cached in video memory

No library keeps fonts, glyphs or any other data in video memory.
- The fonts (`CZF8`, `CZF11`) are bit-packed tables in host RAM, linked
  only when named.
- To draw a character, `CZTSTR` unpacks its glyph into the ACRTC's 16-word
  pattern RAM (WPTN) and draws the cell with PTN. Pattern zoom scales it and
  PTN's direction turns it.
- After a string, `CZPDEF` puts the pattern RAM back to all ones.
- The GSX drivers (ddcz, ddcz86) and czbasic draw text the same way, through
  the library.

A glyph cache in the free rasters, copied with `GCOPY`, is possible but has
not been tried.

## Other users of video memory

| Program | Memory used | Notes |
|---|---|---|
| dxfview (`software/zcc/dxfview`, 1024x768) | Its **display list**, from frame word `60000H` up, in 256-word chunks: written with DWT, read back with DRD, then ABT (`dlist.c`, `DLRUN.Z88`) | This is half 0's free rasters. The code has no cap of its own: a list past `7FFFF` would run into half 1. dxfview doesn't double-buffer, so that is harmless today. A program that does both must keep its list under 128K words |
| czflick (`software/z88dk/czflick`) | Test 1 clears `60000-FFFFF` with CLR; test 2 does SCLR over the same words | A test program. It wipes buffer 1 and anything stored there |
| czdiag / czdiag86 | `TMEM` writes and reads back every frame word in every bank, and both overlay halves (switching OLSEL) | Destructive. Run it on its own, and `CZINIT` again afterwards |
| firstdraw, drawdemo (`software/asm`) | Their own register tables: one base screen at word 0, ORG at the bottom-left (5FE00H at 1024x768) | The same layout as the libraries, without the library |
| z88demo (`software/z88dk/z88demo`, 1024x768) | Screen A: both buffers; text and sketch panels in half 0's free rasters, the monster's five poses in half 1's. Screen B: all of half 1 is the window's source | Its ten still screens use the library's default |
| Every other program (gfxdemo, cgfxdemo, autodemo, rockfall, czbasic, the GSX drivers…) | The library's default: buffer 0's picture and overlay | Nothing outside the picture |

## Rules for new code

- **Keep free memory per half.** With double buffering, half 0's free rasters
  belong to buffer 0, and half 1's to buffer 1. Data stored at Y < 0 (panels,
  a display list) must stay below its own buffer's picture and inside its
  half.
- **A buffer or stored block somewhere else must start on a multiple of 8
  words.** Its overlay must also not cross the 64K-word boundary, because a
  CHR screen has only 16 bits of address.
- **Change OLSEL only when the ACRTC is idle** (`CZWAIT`). A CHR command
  still running would carry on in the other half.
- **Never display a CHR screen.** SE0 stays 00, and MWR3 is always graphic.
- **Careless drawing overwrites stored data.** Drawing past the picture's
  bottom or top, unclipped, lands in free rasters (the address wraps at the
  top). Clip, or widen ADR (`GAREA`) on purpose to draw a panel.
- **The emulators model all of this** except RCR, which reads 0 there, so
  `CZVBL` gives up and returns CY. altairsim and pascal100 snapshots hold the
  whole frame and both overlay halves
  (memory note `altairsim-snapshot-framebuffer`).
