# A GSX-86 driver for CADzilla: sources and the driver interface

This note gathers what DRI's GSX-86 material says about writing a device
driver (a GIOS) for GSX-86, where its documents disagree, and what is missing.
It is the groundwork for `software/x86/ddcz86`, the GSX-86 twin of the GSX-80
driver `software/rmac/ddcz`.

The material was reviewed on 2026-12-12, from the owner's collection
(`Retro Computing/software/GSX` on Onyx_D). Each item was checked against the
site its ReadMe names. `tools/pascal100/upstream/README.md` gives the archives
the GSX-86 disks are made from, with their hashes.

## The material

**Manuals (PDF scans):**
- **GSX Programmer's Guide**, 5000-2024, Sep 83. The authority for the VDI
  (Appendix C) and the calling sequence (Appendix B).
- **`gsx-pgr.pdf`**, a Word re-type of the same guide. Use it only for
  searching: OCR damage reaches the code (below).
- **GSX-86 User's Guide for the IBM PC**, Jul 83. Covers `GRAPHICS`, ASSIGN.SYS
  and the error messages.
- **CP/M 2.2 with GSX Graphics (409001)** and the **GSX Handbook** (Glentop):
  GSX-80, or GSX in general.

**GSX-86 software:**
- **The Unofficial CP/M Web Site's 17-disk GSX-86 1.3 set** (`GSX-86-V1.3/`):
  - Master A/B and a serialization disk;
  - 14 numbered disks: GDOS source, printer, plotter and screen skeletons, and a
    3-volume test suite.
- **From the same site:** the 1.2 and 1.3 binaries (`gsx8612b.zip`,
  `gsx8613b.zip`) and another copy of the test suite (`gsx-tst.zip`).
- **From seasip.info (John Elliott):**
  - GDOS 1.1, 1.2 and 1.3 sources (`gdos1.*.zip`); 1.3 is byte-identical to the
    1.3 set's GDOS disk;
  - `gios11.zip`: the 1.1 screen drivers, disassembled and rebuildable;
  - FreeGEM-based GSX drivers (`fgsxb1.zip`, `fgsxs.zip`);
  - GSXTEST 2 (`gsxtest.zip`, an 8080 `.COM` and an 8086 `.CMD`).

**GSX-86 applications (winworldpc.com):**
- DR Graph 1.0 for CP/M-86, in the TI Professional release only;
- DR Draw for CP/M-86, NCR Decision Mate V, with an IBM-configured copy.

## Missing or wrong

- **No manual covers GDOS 1.3** (14 Feb 84). The guides predate it. 1.3's layer
  API is documented only in its source (`GSX.A86`):
  - `CH` = layer×16 + function, where 0 is kill, 1-3 bind, 4 invoke, 5 pass
    through, 6 return a pointer and 7 the highest layer;
  - an RSX for CP/M-86 Plus.
- **The 1.3 set's Test Suite Vol 2 is damaged.**
  - Its `TEST2.SUB` is 8086 code.
  - SCRN11-29, X0 and X1 are on none of the 17 disks.
  - `gsx-tst.zip` has them, but it is a different build (its SCRN01-10
    differ).
- **The 1.3 set's Test Suite Vol 3 is damaged too.** Every file is
  scrambled: TESTGIOS, MODETEST and RUBAND have no CMD header. Their good
  copies come from `gsx-tst.zip`.
  - The damage, not RUN-86 1.1, was why the suite gave `Bdos Err On F:
    Select` on CP/M-86 1.1. RUN-86 1.1 runs the good copies there.
- **There is no CRT driver binary for CP/M-86 in the 1.3 set**: Masters A/B hold
  only printer and plotter drivers. The screen drivers come only as:
  - the skeletons;
  - gios11's disassembly;
  - `DDIBM.SYS` in DR Draw's IBM copy.
- **The DRI screen skeletons assume a memory-mapped bit plane.** They are the
  color, monochrome and IBM skeletons (the CPU writes pixels into a segment).
  - CADzilla's frame buffer sits behind the HD63484's FIFO, so they are reference
    only.
  - The skeleton docs ask for `COLMMOB1.OBJ`/`FONT.OBJ`, which the set ships as
    `.A86`.
  - The nearest model is gios11's `DDCSA1`: a NEC 7220 graphics processor at
    1024x768, with lines and text drawn by the chip.
- **DR Graph for CP/M-86** exists only as the TI release. Its "Files Configured
  for IBM" folder is the DOS build.
  - Its `GRAPH.CMD` is a large-model program. It runs only through the
    `RUN.CMD` on its disk, RUN-86 1.0: `RUN GRAPH`. The test suite's
    RUN-86 1.1 is a different program.

## Where the documents disagree

| Topic | One says | The other says | Take |
|---|---|---|---|
| ptsout size (Guide App. B) | "must be greater than the largest possible value of contrl(5)\*2" | contrl(5) is the intout count; contrl(3) is the point count | contrl(3)\*2. The error is DRI's, in the scan and the re-type alike |
| Driver entry sample (App. B) | the scan: `StackBase Dw Seg Top_Stack` | `gsx-pgr.pdf`: `Seg --op-Stack`, `contr 1 (2) 2)` | the scan |
| How a driver finds its data and stack | App. B: `Mov Ss,StackBase` with `Dw Seg Top_Stack`, a segment fixup | the 1.1 drivers (gios11 `CSA10.INC`): GDOS function 6 (`and ch,0F0h / or ch,6 / int 0E0h`), the base page at DS:0, and the stack at the top of the data group, made with `LINKCMD x [data[add[..],max[fff]]]` | App. B's, a fixup: GDOS 1.3's loader always reads a fixup record after the groups and fails at end of file when there is none (tested: "GIOS load error"). Some gios11 drivers (DDCSA1, DDIBM) end with a 128-byte record of zeros after their groups, which satisfies it; others (DDORCH, DDVESA) don't; DRI's own 1.2/1.3 drivers (DDIDSM) have real fixups |
| How many drivers ASSIGN.SYS may name | User's Guide: "up to five" | GDOS 1.3: a 22-entry table (`Assign_Table rb 308`, 14 bytes each), 16 layers | depends on the version; CADzilla uses three |
| ASSIGN.SYS syntax | GSX-80 (`ddcz`): `01 @:DDCZ1K` | GSX-86: `01 DDCZ1K` or `01 B:DDCZ1K`, `.SYS` assumed, `@:` the default drive | GSX-86's |
| Open Workstation load errors (AH) | Guide App. B: 5 driver file empty, 6 absolute segment or not CMD, 7 no room | GDOS 1.3 (`ErrorRoutine3`): 5 for an empty file *and* an absolute group, 6 for no room; 7 never comes back (a relocation error ends the program with a message instead) | 1.3's codes; the table below marks the difference |
| Circle GDP (4) | the Guide: contrl(2) = 3; centre, a point on the circumference, the radius in ptsin(5) | DR Draw 1.0: contrl(2) = 4; centre, start, end, the radius in ptsin(7), as for arc and pie (DRI's IBM driver has no circle, so DR Draw never sends it one) | both: ddcz86 reads ptsin(7) when contrl(2) >= 4 and point 3 = point 2 (DR Draw repeats the start point as the end); GSXTEST 2 sends 4 points with the radius in ptsin(5) and another third point |
| Sample-mode locator, no key | the Guide: contrl(5) = 0, nothing returned | DRI's IBM driver (`CO2IBMOB.A86`) writes 0 to the caller's intout(1) anyway; DR Draw reads intout(1) after every call | write the 0 (ddcz86 `NOKEY`) |
| GRAPHICS.CMD 1.3 | Master A, `gsx8613b.zip` and DR Graph's copy differ | only in 3 serial-number bytes | not versions; `GSX86.DSK` takes the unserialized copy |

## The driver interface (GDOS 1.3 source)

**A program calls GDOS** with `INT 224` (0E0h), `CX = 0473h` and `DS:DX` = the
parameter block.
- `CL = 115` selects GDOS; `CH = 04h` is layer 0, function 4 (invoke the driver).
- The block holds five far pointers: contrl, intin, ptsin, intout and ptsout,
  at +0, +4, +8, +12 and +16.
- All the arrays are 16-bit, and numbered from 1 in the guide.

**GDOS calls the driver** with a `CALLF` to its code group at offset 0000.
- The caller's registers are passed through, so DS:DX is the parameter block,
  and the driver returns with `RETF`.
- The driver's AX, flags and other registers go back to the program.
- The driver must keep SS:SP and BP, run on its own stack, and preserve DS, SS,
  CS, BP and SP.

**Coordinates.** On every call GDOS scales ptsin from normalized device
coordinates (0-32767) to raster ones before the driver sees them:
`raster = (2·ndc·N) >> 16`.
- N is the pixel count from the last Open Workstation: intout(1)+1 for X and
  intout(2)+1 for Y.
- The origin stays at the bottom left, with no Y flip. That is czgfx's own
  orientation, as on GSX-80.
- The scaling is `SHL AX,1` then an unsigned `MUL`, so a negative NDC value
  loses its sign and wraps to the far side: x = -6584 reaches the driver as
  818 on a 1024-pixel screen. The driver can't tell. DRI's SCRN12 shows it.
- The scaled copy is built on the **caller's** stack, so a large polygon uses
  the program's stack, not the driver's.
- On the way out, ptsout is scaled back to NDC, rounding up:
  `ndc = ((raster·65536 + 2N−1) / N) >> 1` (`TransformTo32K` in `GSX.A86`).
  - This is a pixel's worth different from GSX-80. On 1024x768 an 8-pixel
    character cell comes back as 342, not 341.
  - A program that places text from the returned cell size can put it one
    raster row lower than on GSX-80. GSXTEST's colour screens do: it starts
    at `7C00h` minus the cell height.

**Open Workstation** (contrl(1) = 1) loads the driver named for intin(1) in
ASSIGN.SYS into the layer, if it isn't already there. Then GDOS calls it and
reads intout(1)/(2) for the scaling. On a load error AL = 255 and AH says
why:

| AH | Meaning |
|---|---|
| 0 | ASSIGN.SYS not found |
| 1 | syntax error in ASSIGN.SYS |
| 2 | device ID not in ASSIGN.SYS |
| 3 | close error on ASSIGN.SYS |
| 4 | driver file not found |
| 5 | driver file empty |
| 6 | an absolute segment, or not CMD format (GDOS 1.3: no room) |
| 7 | no room (GDOS 1.3: not returned) |

GDOS 1.3 returns 5 for an absolute group too.

## Loading rules (GDOS 1.3 `GSX.A86`)

- **The file:** a driver is a CP/M-86 `.CMD`, renamed `.SYS`.
- **No absolute groups:** every group in the 128-byte header must have base 0.
  An absolute one is error 6.
- **The base page** (48 bytes of group descriptors, as for a CP/M-86 program) is
  built at the start of the **data group**. If the file has no data group, it is
  the 8080 model: code and data share one group, and the entry is at 0100h. A
  driver with a DSEG is entered at its code group:0000.
- **Fixups:** CMD fixup records are applied after the load. LINK86 writes them
  (and sets header byte 127 bit 7) only when the code needs segment fixups.
- **A fixup record is required.** After the groups the loader starts a new
  128-byte record and reads fixups until a 0 byte. At end of file it gives up
  with `GIOS load error on Id 0000h` (the 0000h is the layer, not the device)
  and removes GSX. So a driver with no fixups won't load unless the file has a
  record of zeros after its groups. Seen on pascal100 with the first ddcz86
  stub, which found its data group with GDOS function 6 and had no fixups.
- **Size:** GDOS reserves room for the first driver ASSIGN.SYS names, the one
  `GRAPHICS` loads. A later, larger driver fails with "no room" (AH = 6 from GDOS
  1.3). So list the largest driver first. CADzilla's three
  are the same size.
- **Comments:** a `;` at the start of a line makes it a comment.
- **Tabs:** GDOS 1.3 tests for a tab as **08h**, which is a bug (a tab is 09h),
  so a real tab is a syntax error. Use spaces only.
- **End of file:** the file must end with ^Z.
- **Installing:** `GRAPHICS` loads GSX-86 and the first driver, and prints
  `GSX-86 installed; <driver> is dddd bytes long at XXXX:0000`.
  `GRAPHICS NO` removes it. GDOS takes its memory from the CP/M-86 1.1 BIOS
  memory region table (BIOS function 18, through BDOS 50).

## What the driver will be

`software/x86/ddcz86` is ddcz ported module for module to RASM86. It is
linked with cz86gfx (pinned 1.8) into three drivers, `DDCZ1K.SYS`,
`DDCZ800.SYS` and `DDCZ640.SYS`, each the same size, with ASSIGN.SYS entries
01-03.
- **The entry:** `MOV AX,SEG STKTOP`, a fixup, gives the data group, and the
  driver switches to its own stack there. The fixup is also what makes GDOS 1.3
  load the file (above).
- **The opcodes:** the same table as ddcz's.
- **The console:** BDOS 6, not the BIOS.
- **Input:** the keyboard (BDOS 6), and for the locator and valuator a
  Microsoft serial mouse on the System Support 1's 2651 (5CH-5FH), polled.
  Open finds it by its `M` ident; escape 16 says whether it did. A button is
  the terminator 20H or 21H, which DR Draw takes as PICK and DONE (ddcz86's
  README, "The mouse").

It is verified on pascal100 with:
- GSXTEST 2, screen by screen against ddcz's GSX-80 results (the same test
  version);
- DRI's TESTGIOS, MODETEST and SCRN suite;
- DR Graph and DR Draw;
- the 8086, 8088 and 80286 machines, at all three modes.

The disks it runs from are `GSX86.DSK` and `GSX86TST.DSK`
(`tools/pascal100/scripts/make_gsx86disk.py`).
