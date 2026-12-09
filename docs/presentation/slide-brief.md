<!--
SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Todd Houg
-->

# CADzilla Rev B — slide brief

Source material for a CADzilla project slide deck: one section per proposed
slide, in deck order. Each section gives the slide title, key points, the
exact figures, the diagram or image to use, and speaker notes.

**Scope: the Rev B board only.** Rev B's design is complete and committed,
but it has not been sent for fabrication.

Every figure carries a tag saying where it comes from:

| Tag | Meaning |
|---|---|
| **[design]** | the Rev B schematic, PLD equations or the software's register tables |
| **[datasheet]** | the manufacturer's datasheet |
| **[measured]** | measured on the earlier-revision boards. The ACRTC, the clocking and the timing registers are the same on Rev B, so the figure carries over, but it has not been re-measured on Rev B |
| **[derived]** | worked out here from the sources named |

The pixel clock for 1024x768 is **64 MHz**, not the VESA 65 MHz:
64 MHz oscillators are the ones available. Older notes that say 65 MHz are
out of date.

---

## Slide 1 — Title

- **CADzilla**: an S-100 bus graphics board built around the Hitachi
  HD63484 ACRTC and the Brooktree Bt453 RAMDAC.
- Subtitle: *1024x768, 256 colours, 2.2 MB of video memory, on a bus from
  1975.*
- Image: `docs/images/cadzilla.png` (logo, 1254x1254).

**Speaker notes.** CADzilla is built to enjoy designing a graphics board the
way it was done forty years ago.

---

## Slide 2 — Why CADzilla: design philosophy

- The circuit architecture, schematic and PCB layout were all done by hand,
  with **no AI assistance in the hardware**.
- **Era-correct parts.** Every component except the frame-buffer SRAM was
  available in 1984, when the HD63484 was released and the S-100 bus was
  still current.
- **A first.** As far as the author could find, no one had built an
  HD63484-based S-100 board before.
- AI's role was in the software: a complete CP/M development environment
  and toolchain for the board, plus emulators to run it.

Source: `README.md` "Design philosophy".

---

## Slide 3 — Board summary specifications

| Item | Value | Tag |
|---|---|---|
| Bus | S-100, IEEE 696. 8-bit (8080/8085/Z80) or 16-bit (8086) hosts | design |
| Graphics controller | Hitachi HD63484-8 ACRTC, 2CLK 8 MHz max (U1, 64-pin DIP) | design / datasheet |
| RAMDAC | Brooktree Bt453, 66 MHz grade, 256 x 24-bit palette, 3 overlay colours, triple 8-bit DACs (U47) | datasheet |
| Frame buffer | 2 MB: 8 x CY62136ESL-45, 128K x 16 SRAM (U11–U18). 8 bpp only | design |
| Overlay | 256 KB, 1 bpp: 1 x CY62136ESL-45 (U19). Mapped 1:1 onto frame pixels | design |
| Total video memory | ≈ 2.25 MB of static RAM, so no refresh cycles | design |
| Display modes | 1024x768 (64 MHz), 800x600 (40 MHz), 640x480 (25.175 MHz). 8 bpp, 256 of 16.7 M colours, plus the overlay colour | design |
| Pixel clock | Socketed oscillator Y1, one per mode | design |
| Video output | Analog RGB with separate H/V sync, each polarity programmable, on a 2x8 header (J2) for a VGA cable | design |
| Host I/O | One 8-byte block of I/O ports, base set by DIP switch (default 70H) | design |
| Interrupts | ACRTC IRQ to the S-100 bus, enabled by SW1-8 | design |
| Glue logic | 12 GAL16V8 PLDs: three -7, two -10, seven -15 | design |
| ICs | 58 (U1–U61, with U42–U44 not used on Rev B) | design |
| Capacitors | 85 x 0.1 µF bypass, plus 2 x 10 µF bulk | design |
| Power | +8 V bus to an LM1084-5.0 regulator (U59). About 3.80 A typical, 4.79 A maximum at +5 V (19 / 24 W) | derived |
| Licence | Hardware CERN-OHL-P-2.0. Software GPL-3.0-or-later | |

**Power note.** The figures are from `docs/design/power-estimate.md`, the
Rev B datasheet estimate at 1024x768.
- The current breaks down as:
  - the 21 74F245 buffers: 47%;
  - the 12 GALs: 24%;
  - the 74F676 shifters: 17%.
- U59 dissipates 11–14 W at 8 V in, and 15–19 W at 9 V, so it needs a large
  heatsink.
- The 4.79 A maximum is 96% of U59's 5 A rating, so the current should be
  measured on the first board.

**Speaker notes.** The 74F245 buffers draw 85 mA each even when their
outputs are disabled.

---

## Slide 4 — System architecture (block diagram)

Diagram: `diagrams/system-block.mmd`. There is one block per schematic
sheet, with the major parts inside each:

| Sheet | Parts | Role |
|---|---|---|
| S100 Interface | P1 edge connector, SW1 DIP, U38–U40 74F245, U41 74LS273, U45/U46/U60/U61 GAL16V8, J1 RDY jumper | Host bus buffers, I/O decode latch, ACRTC and Bt453 strobes, MODE register, wait states |
| ACRTC (top sheet) | U1 HD63484P | Drawing engine, display timing, address generation |
| Memory Interface | U49/U50 74ALS573, U51 74LS244, U52–U54 GAL (overlay mux), U55–U58 GAL (memory cycle control) | Address latch, chip, output and buffer enables, overlay addressing |
| Memory | U11–U18 frame-buffer SRAM, U19 overlay SRAM | 2 MB + 256 KB video RAM |
| Data Buffers | U20–U37 74F245 (18) | SRAM data ↔ ACRTC MAD bus, drawing cycles only |
| Shifters | U2–U10 74F676 (9) | 16-bit parallel-in/serial-out pixel shifters: 8 for the frame buffer, 1 (U6) for the overlay |
| Video Out | U47 Bt453, U48 GAL (clock divider, fetch decode, loads, ~BLANK), Y1 oscillator, J2 output header, D1 LM385 1.2 V reference | Pixel clock, blanking, palette lookup, DACs |
| Power | U59 LM1084-5.0, FB1, bulk and bypass capacitors | +8 V → +5 V |

Key buses:
- S-100 data DO/DI → HD0–15 (host data), through U38–U40.
- ACRTC MAD0–15 (multiplexed address/data) → MA0–15 (latched).
- MA16–19 (unlatched, through U51).
- Frame-buffer pixel data PD → 74F676s.
- Pixel and overlay serial data P0–P7 and OL1 → Bt453.

---

## Slide 5 — Data flow

Diagram: `diagrams/data-flow.mmd`. There are three paths.

1. **Host → ACRTC.** The CPU writes commands and parameters through the
   ACRTC's FIFO with I/O instructions (OUT 72H). It never touches video
   memory directly. The ACRTC runs the commands (LINE, CIRCLE, PAINT,
   COPY…) on its own.
2. **Drawing cycles: ACRTC ↔ memory.** The ACRTC puts out an address on MAD.
   ALE latches it into MA, and MA0–2 pick one of 8 frame-buffer banks, or
   the overlay when the ACRTC's CHR output is high. Data moves over MAD
   through that bank's pair of 74F245s. Each cycle reads or writes one
   16-bit word: 2 pixels, or 16 overlay bits.
3. **Display fetch: memory → screen.** One fetch reads all 8 frame-buffer
   banks and the overlay at once.
   - That is 128 bits = 16 pixels x 8 bits, plus 16 overlay bits.
   - The words go straight into the 74F676 shifters; the data buffers stay
     off.
   - The shifters clock them into the Bt453 at the pixel clock.
   - The Bt453 looks each 8-bit pixel up in its palette and drives R, G, B.
   - Wherever an overlay bit is set and the overlay is enabled (OLEN), the
     Bt453 shows overlay colour 2 instead.

Display rate at 1024x768: one 16-pixel fetch every 250 ns, so 64 MHz x 8 bits
= **512 Mbit/s** out of RAM that cycles at only 4 MHz. **[derived]**

---

## Slide 6 — Host interface

**I/O map.** The base is set by SW1-1..5 = address bits A7–A3; the default is
70H. **[design]**

| Port | Offset | Register | Access |
|---|---|---|---|
| 70H | +0 | ACRTC Address Register (write) / Status Register (read), RS = 0 | R/W |
| 71H | +1 | MODE register (board options) | Write only |
| 72H | +2 | ACRTC FIFO / control register data, RS = 1. 16-bit transfers go here | R/W |
| 73H | +3 | Reserved; used only as the high byte of a 16-bit transfer | — |
| 74H | +4 | Bt453 address register (C1C0 = 00) | R/W |
| 75H | +5 | Bt453 colour palette RAM (C1C0 = 01) | R/W |
| 76H | +6 | Bt453 address register (C1C0 = 10) | R/W |
| 77H | +7 | Bt453 overlay colour registers (C1C0 = 11) | R/W |

**SW1 configuration switch.** **[design]**

| Switch | Function |
|---|---|
| SW1-1..5 | I/O base address bits A7–A3. On = 0 |
| SW1-6 | ACRTC host bus width. On = 8-bit; off = 16-bit |
| SW1-7 | 16-bit I/O address decode. On = A15–A8 must be 00H. Must be **off** for an 8080/Z80, which copy the port number onto A15–A8 |
| SW1-8 | Interrupt enable: ACRTC IRQ connected to the S-100 bus |

**Decode and handshake logic** (diagram `diagrams/host-io-decode.mmd`)
**[design]**:
- **U61** compares A7–A3 with SW1-1..5, qualified with sINP/sOUT, giving
  IODEC8. It also sets the HSYNC polarity.
- **U60** adds A15–A8 = 00H when SW1-7 is on, and *latches* the result as
  IODEC with pSYNC and p~STVAL, as IEEE 696 recommends. It also sets the
  VSYNC polarity and makes the Bt453 clock.
- **U45** makes the ACRTC ~CS and R/~W, the Bt453 ~CS/~RD/~WR, the RDY wait
  request and the ~SIXTN 16-bit acknowledge.
  - ACRTC ~CS is active only inside pDBIN or p~WR. So RS, R/~W and the write
    data are stable and outlast CS by the bus hold time.
- **Wait states.** RDY is pulled low (open collector) as soon as IODEC
  rises, and held until the ACRTC answers with ~DTACK. Jumper J1 routes it
  to pRDY or XRDY.
- **U46** sets the host data buffer enables and direction (U38 low byte, U39
  high byte, U40 read path). It also writes the MODE register (U41 74LS273)
  at +1, buffers A0/A1 as the ACRTC RS and the Bt453 C0/C1, and buffers
  ~RESET.
- **16-bit transfers.** sXTRQ at port +2 turns on the high-byte buffer, and
  the board answers with ~SIXTN. An 8086 then moves a whole ACRTC FIFO word
  with one `OUT DX,AX`.

Timing diagrams: `timing/host-io-write.json` and `timing/host-io-read.json`.
Both are qualitative and not to scale.

**Speaker notes.**
- Latching the decode (U60) means IODEC cannot glitch when the address and
  status change at the end of a cycle.
- U45's DONE state bit stops RDY from being pulled again while the latched
  decode outlives its cycle into the next opcode fetch.

---

## Slide 7 — MODE register (port 71H, write only)

| Bit | Name | Function |
|---|---|---|
| 0 | HSPOL | Horizontal sync polarity: 0 = positive, 1 = negative pulse |
| 1 | VSPOL | Vertical sync polarity: 0 = positive, 1 = negative pulse |
| 2 | AMODE | Board access mode: 0 = single (2CLK = PCLK/8), 1 = interleaved (2CLK = PCLK/4). Must match the ACRTC OMR ACM field |
| 3 | OLEN | Overlay enable: 1 = show the overlay. 0 = U6 loads zeros, so it is hidden, though its contents are kept |
| 4 | OLSEL | Selects which 64K-word half of the overlay SRAM a CHR (drawing) screen addresses |
| 5 | ~DISPEN | Frame-buffer display enable, active low: 0 = frame buffer shown, 1 = frame buffer blanked (its shifters load zeros, so it shows palette entry 0). The overlay stays visible (OLEN controls it), and sync keeps running so the monitor stays locked |
| 6–7 | — | Reserved, write 0 |

- All bits are cleared by reset.
- Because the register is write-only, the libraries keep a shadow copy
  (`CZMREG`).
- Mode values used by the libraries: 1024x768 = 03H, 800x600 = 00H,
  640x480 = 07H. **[design]**

---

## Slide 8 — Video memory map

**The frame buffer as the ACRTC sees it.** **[design]**
- 2 MB = **1,048,576 16-bit words**, with a 20-bit word address on MA0–MA19.
- **Bank select:** MA0–MA2 pick one of 8 SRAMs. Each SRAM's A0–A16 =
  MA3–MA19.
- Bank *n* holds pixels 2n (low byte) and 2n+1 (high byte) of every
  16-pixel group.

| Bank | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| SRAM | U11 | U13 | U15 | U17 | U12 | U14 | U16 | U18 |
| Pixels | 0,1 | 2,3 | 4,5 | 6,7 | 8,9 | 10,11 | 12,13 | 14,15 |

- **Display:** Graphics Address Increment (GAI) = 8, so each fetch takes
  word *a* from all eight banks: 8 words = 16 pixels.
- **Drawing:** the ACRTC addresses one word, so one bank, at a time.

**Frame-buffer use per mode** (words per raster = width / 2). **[design]**

| Mode | Words / raster | Picture occupies | Free beyond the picture |
|---|---|---|---|
| 1024x768 | 512 | 00000–5FFFFH (384K words, 768 KB) | 60000–FFFFFH: 640K words, 1.25 MB |
| 800x600 | 400 | 00000–3A97FH (240,000 words, 469 KB) | ≈ 1.54 MB |
| 640x480 | 320 | 00000–257FFH (153,600 words, 300 KB) | ≈ 1.71 MB |

**Off-screen memory as storage.** The 1.25 MB beyond a 1024x768 picture can
hold data under program control. The host writes it with the ACRTC's DWT
command and reads it back with DRD. The dxfview CAD viewer keeps its
display list there.

**The overlay.** **[design]**
- 128K words in U19 = 2,097,152 one-bit pixels.
- Its display address is the frame address >> 3 (next slide).
- For drawing, each 64K-word half is chosen with MODE.OLSEL.

**The ACRTC's logical screens as CADzilla sets them up.** **[design]**

| ACRTC screen | Use | Memory width (MWR) | Displayed |
|---|---|---|---|
| 1 — Base | The 8 bpp picture | MWR1 = 512 / 400 / 320 words | Yes |
| 0 — Upper | The overlay's **CHR screen**: 1 bpp, same X,Y as the frame | MWR0 = 8040H / 8032H / 8028H (CHR bit 15 set; 64 / 50 / 40 words) | **Never** |
| 2 — Lower, 3 — Window | Unused | — | No |

**Host memory.** CP/M 2.2 on the 8080 has a 62K TPA: the CCP is at C600H
and the BDOS at CE06H. Video memory never appears in the host's address
space; everything goes through the 8 I/O ports.

---

## Slide 9 — Character (CHR) mode: how the overlay works

The ACRTC has two memory spaces:
- a 2 MB graphic frame buffer;
- a 128 KB "character" refresh memory, selected by its **CHR** output pin.

CADzilla uses CHR for its **1 bpp overlay** in U19. **[design]**

**Drawing to the overlay.**
1. The software (CZOVL) waits for the ACRTC to go idle.
2. It switches the chip to 1 bpp (CCR GBM = 000) and sets ORG on screen 0,
   the CHR screen (MWR0 bit 15 = CHR).
3. Every drawing command now raises CHR, so U55 sends the cycle to U19 (~OLCE,
   ~OLOE, ~OLDEN) instead of a frame-buffer bank.
4. The same graphics commands work on the overlay: lines, circles, PAINT,
   patterns, text.
5. CZFRM switches back to 8 bpp on the base screen.

**Overlay address mux** (U52–U54 GAL16V8; diagram
`diagrams/overlay-addressing.mmd`):

| Cycle | OADISP (from U55) | U19 A0–A15 | U19 A16 | Effect |
|---|---|---|---|---|
| Drawing (~DRAW low) | 0 | MA0–MA15 | OLSEL (MODE bit 4) | A CHR screen has only a 64K-word space; OLSEL picks the half |
| Display (~DRAW high) | 1 | MA3–MA18 | MA19 | Frame display address >> 3: one overlay word per 8-word fetch |

**Why the overlay maps 1:1.**
- The frame buffer fetches 8 words (16 px) per cycle with GAI = 8.
- The overlay fetches 1 word (16 bits) in the same cycle at address >> 3.
- So overlay bit *k* of the fetched word lies on frame pixel *k* of the same
  16-pixel group.
- Bit 0 is the leftmost pixel, the ACRTC's own convention.

**Consequences.**
- **The overlay scrolls with the frame:** the display reads the overlay at
  the frame's own address >> 3.
- **Which half is shown:**
  - A frame start address in the lower 1 MB (MA19 = 0) displays overlay
    words 0–FFFFH, the OLSEL = 0 half.
  - A start address in the upper 1 MB (page 2) displays the OLSEL = 1 half.
- **Overlay usage at 1024x768:**
  - 64 words x 768 rows = 48K words, so the visible overlay fits in one
    half.
  - The CHR screen's ORG is at word (768−1) x 64 = BFC0H, the bottom-left
    pixel.
- **Rule: a CHR screen is never displayed.**
  - Overlay display is driven only by the frame buffer's display cycles.
  - CHR is never high on a display cycle.
- **Showing the overlay:**
  - OLEN shows or hides it without touching its contents.
  - The Bt453 shows a set bit as overlay colour 2 (OL1 = 1), which is
    programmable to any 24-bit colour. CZINIT sets it to white.
  - In 640x480 interleaved mode the overlay stays registered pixel for
    pixel. **[measured]**

**Uses:**
- text and status lines in two fonts;
- the crosshair cursor (XOR-drawn);
- grids, rubber-band selection and annotations;
- all drawn and erased without redrawing the picture underneath.
  The ACRTC's own hardware cursor isn't used; a cursor lives in the overlay
  instead.

Images: `docs/images/czgfx/gfxdemo-08.png` (overlay grid, circle and
crosshair over a palette) and `gfxdemo-10.png` (overlay text).

---

## Slide 10 — Memory cycle

**Structure** (HD63484, single access). **[datasheet/design]**
- One memory cycle = **two 2CLK periods = 16 pixel clocks = 250 ns** at
  1024x768, with 2CLK = 64 MHz / 8 = 8 MHz.
- MCYC is low in the address half and high in the data half. Every ACRTC
  memory parameter is measured from a 2CLK falling edge (F1, F2, F3).

| Edge | Time (8 MHz) | Event |
|---|---|---|
| F1, 2CLK ↓ | 0 ns | Address half starts. ~AS pulses, ALE opens U49/U50, MAD carries the address |
| R1, 2CLK ↑ | 62.5 ns | |
| F2, 2CLK ↓ | 125 ns | Data half starts. MCYC ↑ enables ~MOE / buffer enables |
| R2, 2CLK ↑ | 187.5 ns | Drawing write: ~MWE ↓ |
| F3, 2CLK ↓ | 250 ns | Cycle ends. Read data latched by the ACRTC; ~MWE ↑ |

**Three cycle types** (WaveDrom: `timing/memory-display.json`,
`timing/memory-draw-write.json`, `timing/memory-draw-read.json`):
- **Display fetch.**
  - U48 recognises it from ~AS low with ~DRAW and ~HSYNC high, and sets
    FETCH.
  - FETCH enables all 8 ~MCE plus ~OLCE; MCYC enables every ~MOE plus
    ~OLOE. The 74F245s stay off.
  - PLOAD is high for the last pixel clock of the data half. The 74F676s
    load on the falling PCLK edge inside it.
- **Drawing write.**
  - ~MWE = DRAW & !MRD & MCYC & 2CLK, so it is low from R2 to F3 and shared
    by all 9 SRAMs.
  - MA0–2, or CHR, decode one ~MCE / ~MDEN.
- **Drawing read.** One bank's ~MCE, then ~MOE and ~MDEN in the data half.
  The data crosses the 74F245 onto MAD in time for the ACRTC's 40 ns setup.

**Timing budget** (worst-case datasheet figures, `docs/design/memory-timing.md`)
**[derived]**:

| Path | Margin |
|---|---|
| Display fetch: SRAM data → 74F676 setup | **+38 ns** |
| Drawing read: MCYC → GAL → SRAM tDOE → 74F245 → ACRTC setup (40+10+22+7+40 = 119 of 125 ns): the board's critical path | **+6 ns** |
| Drawing write: data setup to ~MWE ↑ | +26 ns |
| Address valid to write end | +105 ns |

- A few hold checks are negative only on paper. They rest on minimums the
  datasheets leave unspecified, or on two signals from the same die.
- 45 ns SRAMs cycle at 4 MHz, so the 74F676s turn one 16-bit access per bank
  into 16 pixels at 64 MHz.

**Clocking.** U48 (a GAL16V8-7) divides the dot clock: 2CLK = PCLK/8 in single
mode and PCLK/4 in interleaved mode. 2CLK at each mode:

| Mode | 2CLK |
|---|---|
| 1024x768 | 8 MHz |
| 800x600 | 5 MHz |
| 640x480 interleaved | 6.29 MHz |

**Access modes.** **[design]**
- **Single access (800x600, 1024x768).** Display priority (OMR ACP = 0):
  drawing happens only outside the display period, so there is no flashing.
- **Interleaved access (640x480).** Display and drawing cycles alternate: one
  16-pixel fetch and one drawing cycle every 16 pixel clocks. That gives
  flashless, full-speed drawing. It needs the 25.175 MHz
  oscillator, because 64 MHz / 4 would overclock 2CLK to 16 MHz.

---

## Slide 11 — Video output timing

**Pipeline.** **[design]**
1. The ACRTC's ~HSYNC/~VSYNC go through U61/U60, which select their polarity.
2. U48 makes ~BLANK from the display fetches, not from ~DISP1:
   - a word that was never fetched shows as black;
   - ~DISPEN high holds off PLOAD alone, so the frame buffer shows
     palette entry 0 while the overlay stays visible.
3. The Bt453 latches P0–P7, OL1 and ~BLANK on the edge that shifts the
   74F676s. Its clock is DACPCLK, an inverted copy of the dot clock from
   U60, separate from the shifters' PCLK.
4. That gives ~BLANK half a pixel of setup and hold, and the pixels a full
   pixel.

**Mode table** (registers from the libraries' CZINIT tables). **[design]**
Horizontal figures are in memory cycles (M): 16 px single, 8 px interleaved.

| | 1024x768 | 800x600 | 640x480 |
|---|---|---|---|
| Pixel clock (Y1) | 64 MHz | 40 MHz | 25.175 MHz |
| Access mode / MODE | single / 03H | single / 00H | interleaved / 07H |
| 2CLK | 8 MHz | 5 MHz | 6.29 MHz |
| HSR (HC, HSW) | 5306H (83, 6) | 4107H (65, 7) | 630CH (99, 12) |
| HDR (HDS, HDW) | 083EH (8, 62) | 0430H (4, 48) | 034DH (3, 77) |
| VSR (VC) | 0326H (806) | 0274H (628) | 020DH (525) |
| VDR (VDS, VSW) | 1C06H (28, 6) | 1604H (22, 4) | 2002H (32, 2) |
| Line total | 84 M = 1344 px | 66 M = 1056 px | 100 M = 800 px |
| H sync / back porch / active / front porch | 6 / 9 / 64 / 5 M (96 / 144 / 1024 / 80 px) | 7 / 5 / 50 / 4 M (112 / 80 / 800 / 64 px) | 12 M sync (96 px), 640 active, 64 px of porches |
| Line rate | 47.619 kHz | 37.879 kHz | 31.469 kHz |
| V sync / back porch / active / front porch (lines) | 6 / 29 / 768 / 3 | 4 / 23 / 600 / 1 | 2 / 33 / 480 / 10 |
| Frame rate | 59.08 Hz | 60.32 Hz | 59.94 Hz |
| Sync polarity | negative / negative | positive / positive | negative / negative |
| Fetches / line | 64 x 16 px | 50 x 16 px | 40 x 16 px (every 2nd cycle) |

Line and frame rates are **[derived]** as pixel clock ÷ line total and
line rate ÷ VC. The 1024x768 line rate of 47.619 kHz was **[measured]**.
At 64 MHz, 1024x768 runs at 59.08 Hz instead of VESA's 60.00 Hz.

**Rules found on the real chip** (they differ from the HD63484 manual).
**[measured]**
- **Front porch.** It must be at least 5 memory cycles, where the front
  porch is (HC+1) − HSW − (HDS+1) − (HDW+1). With less, the chip stretches
  the line.
- **One extra fetch.** Single access makes HDW+2 fetches per line, the first
  one cycle before ~DISP1. So a visible width of W words needs
  **HDW = W − 2**.
- **Interleaved.** Fetches come every second cycle, starting 2 cycles early,
  so HDW+1 = 2(W − 1).

WaveDrom: `timing/video-horizontal-1024.json` (one line, 1 tick = 1 memory
cycle, to scale) and `timing/video-vertical-1024.json` (phases, not to
scale).

---

## Slide 12 — HD63484 ACRTC at a glance

Figures from the Hitachi datasheet. **[datasheet]**
- A CMOS "Advanced CRT Controller", introduced in 1984: a graphics
  co-processor that turns X-Y drawing commands into frame-buffer addresses.
- **38 commands, 23 of them graphic drawing commands:**
  - lines: DOT, LINE, polyline;
  - shapes: rectangle and filled rectangle, polygon;
  - curves: circle, ellipse, arc, elliptical arc;
  - fills and copies: PAINT (seed fill), pattern, graphic copy.
- Absolute and relative forms of each command.
- **Colour.** 1, 2, 4, 8 or 16 bits per pixel. CADzilla uses 8 bpp for the
  frame and 1 bpp for the overlay.
- **Drawing logic:**
  - 32-byte pattern RAM and 8 colour operations (replace, OR, AND, EOR,
    conditional replaces);
  - hardware clipping and hit detection with an area;
  - a drawing rate of 408 ns/pixel (the datasheet's colour-drawing maximum).
- **Memory.** Up to 2 MB of graphic memory plus 128 KB of character memory
  (the CHR output). Up to 4096x4096 at 1 bpp.
- **Display.** Three split screens plus a window, zoom x1–x16, vertical and
  horizontal scroll, and three access modes (single, interleaved,
  superimposed).
- **Host interface:**
  - an 8- or 16-bit bus with 2 register ports (Address/Status, Control/FIFO);
  - separate 16-byte write (command) and read FIFOs;
  - DMA, interrupts.
- Clock grades 4, 6, 8 and 9.8 MHz. CADzilla uses the **HD63484-8**.

**Used on CADzilla:**
- single and interleaved access;
- base screen + the CHR screen;
- every drawing command;
- interrupts (SW1-8);
- 8- and 16-bit host bus.

**Not used on CADzilla:**
- the hardware cursors;
- superimposed access;
- light pen;
- zoom;
- video attributes;
- external sync;
- DMA.

**Speaker notes: quirks of the real chip** that emulators don't model, all
handled in the libraries:
- ELPS/EARC hang past a parameter bit-width limit.
- PAINT spills seeds into the read FIFO for the host to reissue.
- AARC never ends when its end point lies outside the circle.
- After a stop-mode truncation, the chip answers no RPR until aborted.
- WPTN counts words, not bytes.

---

## Slide 13 — Bt453 RAMDAC at a glance

Figures from the Brooktree datasheet. **[datasheet]**
- A 66 MHz monolithic CMOS RAMDAC (40-pin DIP), made for CAD/CAM and
  high-resolution colour graphics.
- **256 x 24 colour palette RAM:** 256 colours on screen from 16.8 million.
- **Overlay palette:** 3 x 24-bit overlay colours, chosen by OL0/OL1, for 259
  simultaneous colours. CADzilla drives OL1 from the overlay plane, so it
  uses overlay colour 2.
- **DACs:** three 8-bit DACs giving RS-343A outputs into a doubly terminated
  75 Ω load (R8–R10 on the board). FS ADJUST is set by RSET (R7) against an
  LM385 1.2 V reference (D1).
- **MPU interface:** asynchronous to the video.
  1. Write the address register.
  2. Write three R, G, B bytes.
  3. The address increments automatically.
  4. C1/C0 select the address register, the palette or the overlay registers.
- **CS\* low forces the outputs to black.** CADzilla qualifies the Bt453 ~CS
  with the live strobe (Rev B U45) so that no stray select blanks the
  picture.
- **Video inputs:** P0–P7, OL0/OL1, ~SYNC and ~BLANK, latched on CLOCK ↑. On
  CADzilla the clock is DACPCLK, an inverted dot clock from U60.
- Power: typically 1 W.

---

## Slide 14 — Graphics libraries

Three libraries share one API. They have the same routine names and register
conventions, and they draw pixel-identical pictures. **[design]**

| Library | CPU / host | Toolchain | Form | Release |
|---|---|---|---|---|
| **czgfx** | 8080 under CP/M 2.2 | Microsoft M80/L80 (all period tools) | `CZGFX.INC` macros + `CZGFX.REL` (14 modules), on a versioned CP/M library disk | 1.7 |
| **cz88gfx** | 8080 / 8085 / Z80 | z88dk z80asm + zcc C, on the host | `CZ88GFX.INC`, `cz88gfx.h`, `CZ88GFX.LIB` (15 modules + C bindings) | 1.7 |
| **cz86gfx** | 8086 under CP/M-86 | DRI RASM86 + LINK86 | `CZ86GFX.INC`, `CZ86GFX.L86`; 16-bit word I/O to the FIFO | 1.7 |

**Routine families.**

| Family | Routines |
|---|---|
| Set-up | INIT (mode descriptor CZM640/CZM800/CZM1K), CLS, PAL |
| Drawing | MOVE, LINE, RECT, FRECT, BOX, DOT, POLY, PLINE, CIRC, ELLIP, ARC, EARC |
| Fill and copy | PAINT, FLOOD, COPY, PAT, TILE |
| Modes | OPM (operation mode), CCMP, CMODE, AREA (clip) |
| Overlay | OVL / FRAME, OVON / OVOFF, OVPAL, OVCLS |
| Text | FONT (CZF8: 8x8 cell; CZF11: 9x11 cell with descenders), TPOS, TATTR, TEXT, TSTR; scaled 1–16x, turned in 45° steps |
| Control | WAIT, ABORT, GETCP, RDOT (pixel read-back) |

**Delivery.**
- Each library has numbered, never-changed releases.
- A program pins the release it uses (`czgfx.version`, `cz88gfx.version`,
  `cz86gfx.version`), so a library change reaches a program only when its
  pin moves.
- The linker pulls in only the modules a program uses: a "set up and draw a
  line" program is about 1 KB.

**Code — M80 assembly (czgfx).**
```asm
        INCLUDE B:CZGFX.INC
        GINIT   CZM1K           ;1024x768, default palette, cleared
        GCOLOR  WHITE+BRIGHT
        GMOVE   0,0             ;CP to the corner
        GLINE   1023,767        ;line from CP
        GOVL                    ;draw on the overlay from here
        GCIRC   512,384,100
        GFRAME
        GOVON                   ;show it
```

**Code — C (cz88gfx).**
```c
#include <cz88gfx.h>
cz_init(CZ_M1K);
cz_color(CZ_WHITE + CZ_BRIGHT);
cz_move(0, 0);  cz_line(1023, 767);
cz_ovl();  cz_circle(512, 384, 100);  cz_frame();
cz_ovon();
```

**Code — 8086 (cz86gfx).**
```asm
        MOV     SI,OFFSET CZM1K
        CALL    CZINIT
        MOV     BX,0            ;X in BX, Y in CX
        MOV     CX,0
        CALL    CZMOVE
        MOV     BX,1023
        MOV     CX,767
        CALL    CZLINE          ;line from CP to BX,CX
```

Guides: `docs/czgfx-guide.pdf` and `docs/cz88gfx-guide.pdf`.

The snippets follow the macro and prototype signatures in `CZGFX.INC`,
`cz88gfx.h` and `software/x86/demo86`; they are illustrations, not
programs taken from the repo.

---

## Slide 15 — Software ecosystem

- **Six toolchains:**
  1. DRI ASM + LOAD;
  2. Microsoft M80 + L80;
  3. DRI RMAC + LINK (which writes the `.PRL` files GSX-80 drivers need);
  4. z88dk z80asm;
  5. z88dk zcc (C);
  6. DRI RASM86 + LINK86 (8086).

  Each project builds headless with its own `build.sh`.
- **Emulators:**
  - **altairsim**: an Altair 8800 / S-100 system with a CADzilla board
    model, running CP/M 2.2;
  - **pascal100**: its IEEE 696 sibling, an 8086 with CP/M-86 and the board
    in 16-bit mode.
- **Programs:**

  | Category | Programs |
  |---|---|
  | Library demos | gfxdemo, z88demo, cgfxdemo (the same ten screens) |
  | Attract demo | autodemo (seven animated screens) |
  | CAD | **dxfview**, an AutoCAD R10 DXF viewer |
  | Game | **rockfall**, a vector space-rock shooter |
  | BASIC | **czbasic**, BASIC with graphics |
  | GSX-80 | **ddcz**, the screen driver for DR Graph and other GSX-80 programs |
  | Diagnostics | **czdiag** (palette, ACRTC registers and FIFOs, clocks, video memory), testpat, czflick, czptest, arctest |
  | 8086 ports | autodemo86, rockfall86, czptest86, czdiag86 |

- **Demo disk:** every program on one bootable 8 MB CP/M disk.

Images: `docs/images/czgfx/gfxdemo-01.png` … `-10.png` and
`docs/images/cz88gfx/cgfxdemo-*.png` (all 1024x768 captures from altairsim).

---

## Slide 16 — Rev B design highlights

Rev B design features, described as they are, not as a comparison.
**[design]**
- **Latched I/O decode (U60):** the decode is held with pSYNC/p~STVAL, per
  IEEE 696.
- **Wait-state and Bt453 qualification (U45):** RDY and the Bt453 chip
  select are tied to live strobes, so they cannot fire spuriously.
- **All-GAL address decode (U61):** the A7–A3 compare and the sync polarity
  sit in one GAL16V8-7.
- **Overlay address mux in GALs (U52–U54):** hazard-covered product terms
  keep the overlay address steady as OADISP switches.
- **~DISPEN (MODE bit 5):** an active-low frame-buffer enable that blanks
  the frame buffer but not the overlay, with sync still running.
- **Separate Bt453 clock (DACPCLK):** gives clean setup and hold for ~BLANK
  and the pixels at 64 MHz.

**Status.**
- The Rev B schematic, PCB, gerbers and 12 PLD fuse maps are complete.
  Each PLD source has its own CUPL simulation vectors.
- Rev B was released for fabrication on 2026-12-09 (tag `board-rev-b`);
  no board has been built yet.
- **Bring-up plan:**
  1. Scope the latch-close timing at U60.
  2. Run the bus-speed tests and czdiag.
  3. Re-test every software workaround tagged for review after the
     revision change.

---

## Slide 17 — Closing

- Repository layout:
  - `schematics/` (KiCad);
  - `pld/` (GAL sources and fuse maps);
  - `software/<toolchain>/<project>/`;
  - `tools/` (emulators and build drivers);
  - `docs/` (manual, guides, design notes, datasheets).
- Licences: hardware CERN-OHL-P-2.0; software GPL-3.0-or-later.
- Next steps: bring up the Rev B boards (released for fabrication
  2026-12-09) and retire the board-specific software workarounds.
