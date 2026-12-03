# CADzilla GAL logic

The board's glue logic is twelve GAL16V8s on revision B boards (eight on
revision A). `src/` holds the WinCUPL sources (`.pld`) and their CSIM test
vectors (`.si`). `jed/` holds the fuse maps that get programmed.

A source written for revision B only has a `b` suffix (`u45b.pld`). A part
with no `b` version runs the same file on both revisions.

## Which fuse map goes where

| Socket | Revision A   | Revision B   | Speed grade      | Sheet            | Function |
|--------|--------------|--------------|------------------|------------------|----------|
| U45    | `u45.jed` 03 | `u45b.jed` 03 | -15 or faster   | S100 Interface   | ACRTC chip select, RDY, Bt453 strobes |
| U46    | `u46.jed` 05 | `u46b.jed` 02 | -15 or faster   | S100 Interface   | host data buffer enables, reset, MODE register write |
| U48    | `u48.jed` 05 | `u48b.jed` 02 | **-7**          | Video Out        | dot clock divider, fetch decode, shift loads, ~BLANK; rev B: MODE bit 5 ~DISPEN blanks the frame buffer |
| U52    | 74ALS857     | `u52b.jed` 01 | -15 or faster   | Memory Interface | overlay address mux OA0-OA5 |
| U53    | 74ALS857     | `u53b.jed` 01 | -15 or faster   | Memory Interface | overlay address mux OA6-OA11 |
| U54    | 74ALS857     | `u54b.jed` 01 | -15 or faster   | Memory Interface | overlay address mux OA12-OA16, OLSEL |
| U55    | `u55.jed` 04 | `u55.jed` 04  | **-10** or faster | Memory Interface | memory cycle: ALE, ~MWE, data direction, overlay strobes |
| U56    | `u56.jed` 03 | `u56.jed` 03  | -15 or faster   | Memory Interface | frame-buffer SRAM ~CE |
| U57    | `u57.jed` 03 | `u57.jed` 03  | **-10** or faster | Memory Interface | frame-buffer SRAM ~OE |
| U58    | `u58.jed` 03 | `u58.jed` 03  | -15 or faster   | Memory Interface | frame-buffer data buffer enables |
| U60    | `u60.jed` 02 | `u60b.jed` 01 | **-7** (rev A: -15) | S100 Interface | rev A: I/O decode, sync polarity. rev B: latched I/O decode, VSYNC polarity, Bt453 clock |
| U61    | —            | `u61b.jed` 01 | **-7**          | S100 Interface   | low-byte I/O decode (SW1-1..5), HSYNC polarity; replaces rev A's U44 74LS85 |

The number after each file is the `Revision` in its source header, which
CUPL also writes into the `.jed`. The speed grade is the one the source's
header requires. On revision B that is three -7s (U48, U60, U61), two -10s
(U55, U57) and seven -15s; a faster part always fits.

## Building

CUPL 5.0a runs headless under wine. Work in a scratch copy, because CUPL
writes its `.abs/.doc/.sim/.so/.wo` beside the source:

    WINEDEBUG=-all wine ~/.wine/drive_c/Wincupl/Shared/cupl.exe -m0 -jxf -u 'C:\Wincupl\Shared\cupl.dl' u45b.pld

- `-jxf` gives the `.jed` without test vectors, the form kept in `jed/`.
  CUPL names it in uppercase (`U45B.JED`); `jed/` keeps it lowercase.
- `-jxfs` also runs CSIM against the `.si`. Errors show in `<name>.so`.
- Every part builds with `-m0` (no minimization) except revision A's
  **U48 (`u48.pld`), which is built with `-m1`**. Several sources rely on
  `-m0` to keep redundant product terms that cover hazards (see their
  headers). U48's outputs are all registered, and `-m0` and `-m1` give the
  same logic in different fuses; `jed/u48.jed` is the `-m1` build.
  `u48b.pld` is built with `-m0` like the rest.
- Only the `Created` date line and the transmission checksum at the end of
  a rebuilt `.jed` change. The fuse checksum (`*C....`) must match the
  tracked file.

## Revision B notes

- U52-U54 replace revision A's 74ALS857 muxes. `u55.pld` still describes
  OADISP as driving "74ALS857 U52-U54 S0"; on revision B it drives pin 11
  of the three GALs instead.
- U48 has its own revision B source, `u48b.pld`. Pin 3 is the new MODE
  register bit 5, ~DISPEN (net ~{DISPEN}, U41 Q5), where revision A had the
  ACRTC's unused ~DISP1. ~DISPEN is the frame-buffer display enable and
  is active low: 0 shows the frame buffer, 1 blanks it. It blanks only
  the frame buffer, never the overlay: it holds off PLOAD, so the
  frame-buffer 74F676s shift in zeros (pixel value 0, palette entry 0),
  while OLPLOAD, FETCH and ~BLANK run as before and the overlay stays in
  its overlay color. Sync keeps running. It is 0 after reset, so software
  that never writes it keeps its picture. When it clears, the frame
  buffer comes back at the next loaded word. Its PCLK (pin 12) no longer
  clocks the Bt453: U60's DACPCLK does, through R13.
