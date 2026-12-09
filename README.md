# CADzilla

![CADzilla](docs/images/cadzilla.png)

CADzilla is an S-100 bus board built around the Hitachi HD63484 Advanced CRT
Controller (ACRTC) paired with a Brooktree Bt453 video DAC. The board
carries about 2.2 MBytes of video memory in total:
- a 2 MByte frame buffer for 8-bit-per-pixel display modes at resolutions
  up to 1024x768;
- a 256 KByte, 1-bit-per-pixel overlay layer, mapped pixel for pixel onto
  the frame buffer and shown on top of it in the Bt453's overlay color. It
  can be drawn, shown and hidden without disturbing the picture underneath,
  which suits text, cursors, grids and annotations.

Board design project: KiCAD schematics/PCB, GAL16V8 PLD logic, and supporting
software projects that run on it (assembled and tested on an emulator).

For the full board reference, see the
[CADzilla User Reference Manual](docs/cadzilla-manual.pdf).

## Design philosophy

CADzilla exists for one reason: to enjoy the graphics board design process
the way I did it forty years ago. The circuit architecture, schematic
design, and PCB layout were all done by hand, with no AI assistance — the
way boards like this were designed back then.

Every component on the board, aside from the modern SRAM used for the
frame buffer, is a part that would have been available in 1984, when the
Hitachi HD63484 was released and the S-100 bus was still a going concern.
As far as I could find, no one had ever built an HD63484-based S-100
board — so I built one.

AI did play a role, but not in the hardware: it made it possible to build
a CP/M software development environment and toolchain for the board that I
could never have put together on my own.

## Layout

- `schematics/` — KiCAD project (schematic, PCB, libraries, fab outputs)
- `pld/` — GAL16V8 PLD source (`src/`) and assembled fuse maps (`jed/`)
- `software/` — software projects targeting the board, grouped by toolchain
  - `asm/` — Digital Research ASM + LOAD: hello, firstdraw, drawdemo
  - `m80/` — Microsoft M80 + L80: the czgfx graphics library, gfxdemo,
    czbasic, testpat
  - `rmac/` — Digital Research RMAC + LINK: rhello, ddcz (GSX-80 driver)
  - `z88dk/` — z88dk z80asm (host cross-assembler): the cz88gfx graphics
    library, zhello, z88demo, autodemo
  - `zcc/` — z88dk zcc (C): chello, cgfxdemo, cgsxdemo, dxfview
- `docs/` — design notes and reference datasheets
  - `docs/cadzilla-manual.pdf` — user reference manual
  - `docs/images/` — logo and other documentation images
- `tools/` — build/assemble/program scripts
- `tests/` — emulator test programs and expected output

## Getting started with the software

The software runs under CP/M 2.2 on altairsim, an Altair/S-100 simulator
with a CADzilla board. Requirements:
- altairsim, built at `~/altairsim/build/altairsim`, on `PATH`, or named
  by `$ALTAIRSIM`.
  - **To see the graphics, altairsim must be built with SDL3**, with an X11
    or Wayland backend.
  - Without SDL3 it builds headless: everything here still builds and runs,
    but no video window ever opens.
  - `altairsim -n -x 'SHOW VERSION'` says which build you have. Its `video`
    row should read `SDL3 -- windowed (...)`, not
    `none -- headless (null display)`.
  - To fix it, build SDL3 with altairsim's own script and link it in
    statically. The headers are listed in altairsim's
    `docs/building-linux.md`; `libxtst-dev` is required, and without the
    X11/Wayland ones SDL3 gets no window backend:
    ```bash
    sudo apt-get install -y build-essential cmake git ninja-build pkg-config \
      libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxi-dev libxfixes-dev \
      libxss-dev libxtst-dev libwayland-dev libxkbcommon-dev wayland-protocols \
      libdecor-0-dev libasound2-dev libpulse-dev
    cd ~/altairsim
    tools/build-sdl3-static.sh           # SDL3, pinned version, into ~/opt/sdl3-static
    cmake -S . -B build -DCMAKE_PREFIX_PATH=$HOME/opt/sdl3-static
    cmake --build build
    ```
    The configure step should report
    `SDL3 found -- video boards enabled (windowed)`;
- a desktop session, for the window: it can't open over plain ssh;
- bash 4.4 or later, python3 and GNU coreutils;
- z88dk, for the z88dk and zcc projects only:
  `sudo snap install z88dk --edge`. The snap only sees paths under `$HOME`,
  so the clone has to be there too.

After cloning, run:

```bash
tools/setup.sh
```

It checks the requirements, then builds every project. Each project gets
its own altairsim machine and CP/M disks in `work/`, and its program on that
disk. Nothing is installed. Without z88dk, the projects that need it are
skipped. `tools/setup.sh --check` runs only the check.

To run a program, start altairsim from the project's `work/`:

```bash
cd software/asm/hello/work
altairsim cadzilla.toml
A0>HELLO
```

- Ctrl-E stops the machine and gives you the `altairsim>` monitor, `RUN`
  carries on, and `QUIT` leaves.
- Wait a moment at `A0>` before stopping: the BIOS writes its last disk
  track to the image only then.

Each project has its own `build.sh`, which rebuilds it onto its disk, e.g.
`software/m80/gfxdemo/build.sh`.
- `--clean` resets the project's disks from the pristine images first.
- A failed build exits non-zero, shows the error lines, and leaves the full
  CP/M transcript in `build/<NAME>.LOG`.

`tools/altairsim/README.md` has the details, and how an AI assistant drives
the same machines.

## Board specification

### I/O address map

The board decodes a single 8-byte-aligned base I/O address, set by SW1
(see below). All board registers are addressed as offsets from that base
address:

| Offset             | Register                                      | Access     |
|---------------------|------------------------------------------------|------------|
| `Base + 0`          | HD63484 Address/Status Register (RS = 0)        | Read/Write |
| `Base + 1`          | MODE register (board configuration, write only) | Write only |
| `Base + 2`          | HD63484 Control/FIFO Register (RS = 1)          | Read/Write |
| `Base + 3`          | Reserved / not decoded                          | —          |
| `Base + 4`–`Base + 7` | Bt453 video DAC registers                     | Read/Write |

### MODE register (`Base + 1`, write only)

| Bit | Name  | Description |
|-----|-------|-------------|
| 0   | HSPOL | Horizontal sync polarity: 0 = positive sync pulse, 1 = negative sync pulse |
| 1   | VSPOL | Vertical sync polarity: 0 = positive sync pulse, 1 = negative sync pulse |
| 2   | AMODE | Address mode: 0 = single access mode, 1 = interleaved access mode |
| 3   | OLEN  | Overlay enable: 0 = overlay plane blanked (shift register loads zeros), 1 = overlay pixels displayed over the frame buffer |
| 4   | OLSEL | Overlay select: 0 = lower half, 1 = upper half of the overlay memory — selects which 64K-word half of the 128K-word overlay SRAM a drawing-mode CHR screen addresses |
| 5   | ~DISPEN | Revision B only. Frame-buffer display enable, active low: 0 = frame buffer displayed, 1 = frame buffer blanked. Blanking stops the frame-buffer shift-register loads, so the frame buffer shows as pixel value 0 (palette entry 0; keep it black for a black screen). The overlay is not affected; OLEN controls it on its own. Sync and ~BLANK timing keep running. Cleared to 0 by reset (frame buffer displayed). Schematic net ~{DISPEN}. Ignored on revision A |
| 6–7 | —     | Reserved |

The overlay (U19, 1 bit per pixel, mapped 1:1 onto frame-buffer pixels) is
drawn by targeting an ACRTC screen with the CHR bit set in its Memory Width
register. A CHR screen only has a 64K-word address space, so OLSEL selects
which 64K-word half of the 128K-word overlay SRAM that screen addresses.
OLSEL is cleared to 0 by reset. A CHR screen must never be displayed —
overlay display is driven by the frame buffer's own display cycles,
independent of OLSEL.

### Configuration DIP switch (SW1)

SW1 is an 8-position DIP switch that sets the board's I/O base address and
host interface options:

| Switch          | Function | On | Off |
|-----------------|----------|----|-----|
| SW1-1 – SW1-5   | I/O base address (address bits 7:3) | — | — |
| SW1-6           | HD63484 host bus width | 8-bit host interface: DACK\* follows RESET\*, so it is low during reset | 16-bit host interface: DACK\* is pulled high |
| SW1-7           | 16-bit address decode enable | Decodes the full 16-bit I/O address (A15–A8 must be 00h) | Decodes only the 8-bit I/O address |
| SW1-8           | Interrupt enable | HD63484 interrupt request connected to the S-100 bus | Interrupt request disconnected from the S-100 bus |

SW1-6 must suit the host CPU card. 16-bit mode (Off) needs a card that runs
an IEEE 696 16-bit I/O cycle (sXTRQ\*/SIXTN\*): an 8086 or 80286 card that
does 16-bit I/O. An 8-bit CPU, an 8088, or any card without 16-bit I/O needs
8-bit mode (On). The board can't join two byte cycles into one ACRTC word. The
x86 library cz86gfx (1.8 and later) and czdiag86 check which mode works when
they start, and report a wrong setting.

### Frame buffer and feature support

- About 2.2 MBytes of video SRAM in total — no refresh cycles required
- 2 MByte frame buffer (U11–U18): 8 bits per pixel only, Graphics Address
  Increment (GAI) = 8
- 256 KByte 1-bit-per-pixel overlay (U19, 128K x 16):
  - mapped 1:1 onto frame-buffer pixels, and read during the frame buffer's
    own display cycles;
  - shown over the picture in the Bt453's programmable overlay color, and
    turned on or off with MODE register bit OLEN;
  - drawn through an ACRTC screen with CHR set, which is never displayed.
    MODE register bit OLSEL selects which half of the overlay it addresses
- The ACRTC's own hardware cursor, superimposed access mode, light pen,
  zooming, video attributes, external sync, and DMA transfers are **not
  supported**. A cursor can be drawn in the overlay instead
- Interrupts are supported, enabled via SW1-8

See the [board manual](docs/cadzilla-manual.pdf) for full details.

## License

Copyright (C) 2026 Todd Houg.

- **Hardware** (the KiCAD schematics and PCB layout in `schematics/`, the
  GAL logic in `pld/`, and the board manual) is licensed under the
  [CERN Open Hardware Licence Version 2 - Permissive](LICENSES/CERN-OHL-P-2.0.txt)
  (CERN-OHL-P-2.0).
- **Software** (everything in `software/`, `tools/` and `tests/`) is
  licensed under the [GNU General Public License](LICENSES/GPL-3.0.txt),
  version 3 or (at your option) any later version (GPL-3.0-or-later).

The manufacturers' datasheets in `docs/datasheets/`, and the
third-party CP/M tools on the disk images, are not covered by either
license. See [LICENSE](LICENSE) for the full breakdown.

See [CLAUDE.md](CLAUDE.md) for AI-assistance working notes.
