# czdbwin86 — double buffering and the window screen, tried out (8086)

CZDBWN86 tries out what cz86gfx 1.9 adds (`docs/design/double-buffer-window.md`;
*Double buffering* and *The window screen* in
`software/z88dk/cz88gfx/REFERENCE.md`, and *Double buffering and the window* in
`software/x86/cz86gfx/README.md`). It is a CP/M-86 program at 1024x768, the
port of `software/z88dk/czdbwin` (the same screens and commands). It pins
cz86gfx `dev` until 1.9 is released.

```bash
software/x86/czdbwin86/build.sh
```

Then `A>CZDBWN86` on the project's `work/` cadzilla86 machine (pascal100), or
`A>B:CZDBWN86` on cadzilla88 (the 8088; `SET cad0 host_bus=8` and a bus reset first).

## What it draws

- **Buffer 0** (frame word 0): a white frame, `BUFFER 0`, a red box at the
  lower left, and `OVERLAY 0` on its overlay.
- **A panel** in buffer 0's free rasters, below the picture (Y −1 to
  −256): green, with a frame, `WINDOW PANEL`, and `PANEL OVERLAY` on the
  overlay.
- **Buffer 1** (frame word 80000H): a white frame, `BUFFER 1`, a blue box
  at the lower right, and `OVERLAY 1` on its own overlay.

It shows buffer 0 with the overlay on, and puts the window (512 x 256 at
256,320) on the panel. It reads back one pixel of each buffer (`CZRDOT`) and
prints `Read-back: ok`. It also says whether the raster counter runs; it
doesn't in altairsim or pascal100.

## Commands

One key each:

| Key | Does |
|---|---|
| `0` / `1` | show buffer 0 / 1 (`CZSHWB`) |
| `W` | window on / off |
| `R` / `U` | move the window right 64 / up 32, wrapping. It keeps showing buffer 0's panel |
| `A` | 64 flips: each frame erases the box this buffer showed two frames ago, draws it 8 px on, and `CZFLIP`s |
| `Q` | quit, with the board as `CZINIT` leaves it |

## On pascal100 (2026-12-21)

All of it works, on both host buses, and matches the 8-bit programs:
- `Read-back: ok`, on cadzilla86 (8086, word I/O) and cadzilla88 (8088,
  byte I/O, the new `CZRREG` byte body);
- the frame, palette and overlay after the drawing, and after `1`, `R`,
  `U`, `A`, are byte-identical to `dbwin`'s on altairsim (snapshots
  compared), and so is the ACRTC register file the snapshot saves;
- `Q` leaves DCR 4000H, VWW 1 and HWR, VWS and SAR3 cleared.

The monitor's `I 72` reads only a register's low byte with the board in
16-bit mode, so the register checks came from the snapshots.

## On the board

Not yet on a 16-bit board. The 8-bit `czdbwin` on board B (2026-12-21)
found the flip landing after the chip's once-a-frame SAR1 load, which
tore the animation; cz86gfx 1.9's `CZSHWB` has the same fix as cz88gfx's.
The panel's overlay is cleared now, since the real SRAM powers up random.
What a board run should show:
- whether the flips are clean;
- where the window lands and how wide it is (HWS/HWW);
- whether the base screen is right to the right of the window.

cz86gfx has no board workarounds yet; whether the 8086 needs the 8080's
next-fetch rule after an ACRTC IN/OUT is untested (cz86gfx README, *Status*).
