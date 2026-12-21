# czdbwin — double buffering and the window screen, tried out

CZDBWIN tries out what cz88gfx 1.8 adds (`docs/design/double-buffer-window.md`;
*Double buffering* and *The window screen* in
`software/z88dk/cz88gfx/REFERENCE.md`). It is a z88dk program for the 8080 at
1024x768. It pins cz88gfx `dev` until 1.8 is released.

```bash
software/z88dk/czdbwin/build.sh
```

Then `A0>CZDBWIN` on the project's `work/` machine.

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

All of it works:
- the read-back is right;
- each buffer and its overlay half hold what was drawn, and the panel sits
  in the free rasters (decoded from a snapshot);
- the ACRTC registers read back as computed: DCR 4300H, HWR 181EH, VWS 220,
  VWW 256, SAR3 60000H, MWR3 512, then SAR1 SAH 8 for buffer 1;
- after `A`, each buffer holds exactly one box, at the expected place;
- `Q` leaves DCR 4000H, SAR1 0 and the window registers cleared.

## On the board

Not yet. What it should show is the design note's list of board tests:
- whether the flips are clean (the RCR blanking range);
- where the window lands and how wide it is (HWS/HWW);
- whether the base screen is right to the right of the window.

Before a run, scan the link for IN/OUTs whose next fetch is at xx70H-77H
(*Revision A board workarounds* in the cz88gfx README;
`software/zcc/arctest/tools/chkio.py` is the
model). The program's own console I/O aborts the ACRTC afterwards, as
ARCTEST does.
