# z88demo — cz88gfx's demo, from a menu

Z88DEMO shows what the cz88gfx library does, on the 8080 at 1024x768. It has
gfxdemo's ten still screens, and two interactive ones for what cz88gfx 1.8
added: double buffering and the window screen. It pins cz88gfx 1.8.

```bash
software/z88dk/z88demo/build.sh
```

Then `A0>Z88DEMO` on the project's `work/` machine. The menu is on both the
monitor and the console. So is each interactive screen's key help.

## The menu

| Key | Screen |
|---|---|
| `1`-`9`, `0` | gfxdemo's ten screens, pixel for pixel. Any key goes back. `9` draws screen 8, waits for a key, then turns its overlay off |
| `A` | CADzilla attacks: double buffered |
| `B` | Window workbench: one buffer, a window of any size |
| `T` | Tour: the ten screens in order |
| `Q`, ESC, ^C | quit |

Every screen starts from `GINIT`, and so does the return to CP/M: the window
is off and buffer 0 is shown.

## The interactive screens

**A, CADzilla attacks.** The monster walks to and fro behind a city, and
breathes lines, circles and polygons. A building they hit disappears;
once half the city is gone, it is rebuilt at the next turn. Each frame is drawn in
the hidden buffer and shown with `GFLIP`. A small window floats over it, with
a scrolling 80x25 text or a sketch panel.

**B, window workbench.** A still picture fills buffer 0, and all of buffer 1
is the window's to show. `Z` goes through five sizes of the 80x25 text:

| Text cell | Window |
|---|---|
| 8x8 | 672 x 200 (screen A's size) |
| 9x11 | 752 x 275 |
| 8x16 | 672 x 400 |
| 9x22 | 752 x 550 |
| 12x30 | 1024 x 750 |

Each is exactly 25 lines high, so no part of a 26th shows.

`B` sets AUTODEMO's bouncing vectors going: over the still picture in the frame
buffer, then inside the window, in the window buffer, then off. They are drawn
in `OMEOR`, so what is under them comes back. All the other keys work
meanwhile. Clearing, resizing or a long scroll of the picture they are on
starts their trail again.

| Key | Does | Screen |
|---|---|---|
| Space, `.` | run or stop, one step | A |
| `F`, `R` | breathe, turn round | A |
| `+` `-` | faster or slower | both |
| `B` | tracking box on the overlay (A); bouncing vectors in the frame buffer, in the window buffer, off (B) | both |
| `V`, `W` `A` `S` `D` | window on or off, move it | both |
| `T` | window text or sketch (A), its text on or off (B) | both |
| `N` `U`, `>` `<` | scroll a line, a page (not with the text off) | both |
| `M` | scroll smoothly, a raster at a time, or by lines | both |
| `I` `J` `K` `L`, `0`-`7` | move the pen, its color | both |
| `P`, `X` | draw a polygon, clear the drawing | both |
| `O`, `G`, `H` | overlay, grid, on-screen help on or off | both |
| `Z`, `C` | window size, what is drawn on: the window's picture or overlay, or the base's | B |
| `Q`, ESC, ^C | the menu | both |

## Video memory

| Region | Screen A | Screen B |
|---|---|---|
| Buffer 0's picture | an animation frame | the still picture |
| Buffer 0's free rasters | the text and sketch panels | unused |
| Buffer 1's picture | the other frame | the window's source |
| Buffer 1's free rasters | the monster's five poses | more of the source |

Each region has the overlay memory that belongs to it.

- **The monster.** One `GCOPY` a frame puts a pose on the picture. Its margin
  of sky also erases the pose this buffer held two frames ago. `CPMIRX` turns
  it to the left.
- **The scrolling.** `CZWIN` moves the window's source; no pixel moves. A line
  is drawn when it is first needed. When the panel is full, the lines still
  wanted are copied to its other end.

## Source files

| File | What it has |
|---|---|
| `src/Z88DEMO.Z88` | the menu, the console, the ten screens |
| `src/ZDMONST.Z88` | screen A |
| `src/ZDWORK.Z88` | screen B |
| `src/ZDVEC.Z88` | screen B's bouncing vectors |
| `src/ZDWIN.Z88` | the window, its text and the drawing keys, for both |
| `src/ZDTEXT.Z88` | the 57 lines of text |
| `src/ZILLA.INC` | the monster's poses, written by `tools/mkzilla.py` (`--preview FILE.png` makes a picture) |

`build.sh` ends with `tools/chkio.py`, which checks the linked port accesses
against revision A's rules. If it fails after a change, set the
`REVA-HAZARD` pad in `Z88DEMO.Z88` to a size that `chkio.py --pads` gives.

## Checked on altairsim (2026-12-22)

- The ten screens' frame, palette and overlay are identical to those of the
  Z80 build on cz88gfx 1.6, from the menu and in the tour.
- Screen A: no stray pixel in either buffer or overlay after hundreds of
  frames, both ways, breathing.
- The text is right at both ends and between, at all five sizes. Drawing on
  one of screen B's four targets leaves the other three alone.
- Bouncing vectors: after some 100 other keys with them running in either
  buffer, turning them off leaves both pictures and overlays identical to a
  run without them. About 30 steps a second at 2 MHz.
- At real speed (`work/cadzilla-real.toml`, 2 MHz) screen A takes about 17
  seconds to draw, then runs at about 5 frames a second. `+` can't make that
  faster; it shortens a wait that is already zero there.

altairsim has no raster counter, so it can't show tearing, and it shows a
window 16 pixels narrower than asked.

## Checked on the board

Board B, on the 8080 Altair at 1024x768, 2026-12-22, watched on the monitor:

- the title page and the ten screens in the tour;
- screen A: the walk in both directions, stepping, breathing, turning, the
  tracking box, the grid, and the window's moves, scrolling and sketch panel;
- screen B: all five window sizes, scrolling at full screen, and all four
  drawing targets;
- `Q` back to the menu and to CP/M.

All of it looked right but the tracking box's cross, which had no vertical
line. That was a bug in `TBOX`; the fixed build was checked on the board too.

In that build the buildings hit by the breath turned to wireframe. They
now disappear, which was checked on the board the same day.

Screen B's bouncing vectors were added after that. They ran on board B the same
day, and looked right.

The keys are read once a frame, and the console port holds one unread
character: two keys sent within a frame can lose one. A script that types at
the program must leave a pause between keys.
