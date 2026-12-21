# dbwin — double buffering and the window screen, tried out (M80)

DBWIN tries out what czgfx 1.8 adds (`docs/design/double-buffer-window.md`;
*Double buffering* and *The window screen* in
`software/m80/czgfx/REFERENCE.md`). It is an M80 program at 1024x768, the
port of `software/z88dk/czdbwin` (the same screens and commands). It pins
czgfx `dev` until 1.8 is released.

```bash
software/m80/dbwin/build.sh
```

Then `A0>DBWIN` on the project's `work/` machine.

## What it draws

- **Buffer 0** (frame word 0): a white frame, `BUFFER 0`, a red box at the
  lower left, and `OVERLAY 0` on its overlay.
- **A panel** in buffer 0's free rasters, below the picture (Y −1 to
  −256): green, with a frame, `WINDOW PANEL`, and `PANEL OVERLAY` on the
  overlay.
- **Buffer 1** (frame word 80000H): a white frame, `BUFFER 1`, a blue box
  at the lower right, and `OVERLAY 1` on its own overlay.

It shows buffer 0 with the overlay on, and puts the window (512 x 256 at
256,320) on the panel. It reads back one pixel of each buffer (`GRDOT`) and
prints `Read-back: ok`. It also says whether the raster counter runs; it
doesn't in altairsim or pascal100.

## Commands

One key each:

| Key | Does |
|---|---|
| `0` / `1` | show buffer 0 / 1 (`GSHOWB`) |
| `W` | window on / off |
| `R` / `U` | move the window right 64 / up 32, wrapping. It keeps showing buffer 0's panel |
| `A` | 64 flips: each frame erases the box this buffer showed two frames ago, draws it 8 px on, and `GFLIP`s |
| `Q` | quit, with the board as `GINIT` leaves it |

## On altairsim (2026-12-21)

All of it works, and matches the z88dk program:
- `Read-back: ok`;
- the frame, palette and overlay memory after the drawing, and the frame
  after `A`, are byte-identical to `czdbwin`'s (snapshots compared);
- the ACRTC registers read back as `czdbwin`'s do, before and after `1`,
  `R`, `U` (SAR1 SAH 8, HWR 1C1EH, VWS 188);
- after `A`, each buffer holds exactly one box;
- `Q` leaves DCR 4000H, SAR1 0 and the window registers cleared.

## On the board

Not yet. What it should show is the design note's list of board tests:
- whether the flips are clean (the RCR blanking range);
- where the window lands and how wide it is (HWS/HWW);
- whether the base screen is right to the right of the window.

Before a run, scan the link for IN/OUTs whose next fetch is at xx70H-77H
(*Board workarounds to revisit after revision B* in the czgfx README). czgfx keeps its rev A workarounds, but has no
link-time alignment check like cz88gfx's. The program's own console I/O
aborts the ACRTC afterwards, as ARCTEST does.
