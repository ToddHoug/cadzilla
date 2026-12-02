# AARC hang test: which arcs never end on the real HD63484

On the real board an AARC sometimes never ends. The status reads 00H (write
FIFO full, CED clear) once more commands are queued behind it, and the chip
goes round a full small circle where the arc should be, for ever.
altairsim models none of this. DXFVIEW hit it twice (its README, "Arcs") and
now draws arcs as lines. This note records the board test that found the
rule, and what `cz_arc` (cz88gfx) and `GARC` (czgfx) should do about it.

Test program: `software/zcc/arctest` (ARCTEST, zcc, 8080). The hangs were
measured with cz88gfx 1.6 on board B, 2026-12-01; the same day ARCTEST
confirmed the fix in cz88gfx 1.7 on the same board (below). It now pins 1.7.

## How ARCTEST tests an arc

Each arc gets a 24-pixel cell of the 1024x768 screen: `cz_move` to the start
point S, `cz_wait`, `cz_arc` to the end point E, then `aw_wait` polls the
status register until WFE and CED are both set, for at most about 50 ms
(820 passes of a 123-cycle loop at 2 MHz). An arc still running then is
aborted (`cz_abort`), marked with a red dot at its centre, and reported:

```
H r2 sx sy ex ey d sr
```

S and E are relative to the centre C, y up; r2 = |S|²; d is L
(counter-clockwise) or R (clockwise). Every abort brought the chip back
(the status was idle again within the next poll).

- `ARCTEST K` runs the two DXFVIEW cases and the arc the second was cut
  from, forwards and backwards, at the four centre parities, twice.
- `ARCTEST S lo hi` sweeps every lattice S with lo <= r2 <= hi, every
  lattice E within a pixel of S's circle (E's distance from C within 1 of
  S's, E = S included), both directions.
- `ARCTEST G r ...` draws bigger arcs round the screen's centre: S at radius
  r every 30°, E every 10° at r/2, r-2, r-1, r, r+1, r+2 and 2r.

## Results

All runs were on board B. The console logs are not in the repo.

**The near-circle sweep, `S 2 100`** (r² 2-100, radius 1.4-10):
56,288 arcs, 2,091 hung, no command errors.

| E | arcs | hung |
|---|---|---|
| on or inside the circle (E's squared distance from C at most S's) | 28,704 | **0** |
| outside, the arc heading away from the nearest axis at E | 12,992 | 0 |
| outside, heading toward the nearest axis | 10,901 + 2,091 | 2,091 |
| outside, E exactly on a diagonal | 1,600 | 0 |

- A hang is decided by r², E and the direction alone. For each of them it
  was all or nothing across every start point S (one exception: a single
  r² = 2 case), and the known case hung the same at all four centre
  parities and on every repeat. It is the chip's geometry, not noise, the
  start point or the pixel's place in memory.
- Every hung E is 0.40-1.00 pixel outside the circle.

**The known cases, `K`:**

| Arc (about the centre) | Result |
|---|---|
| S(7,-4) to E(-5,-7) CCW, r² 65 | hung, 8 of 8 |
| the same arc backwards, S(-5,-7) to E(7,-4) CW | ended |
| S(2,4) to E(-2,4) CCW, r² 20 | ended, 8 of 8 |
| S(4,1) to E(-2,4) CCW, r² 17 | ended |

The 53° DXFVIEW hang did not repeat: by the rule below that arc can't hang
(it heads away from the y axis at E). The arc DXFVIEW actually sent was
probably not quite the one worked out afterwards.

**The radius mode, `G 12 25 50 100 180`:** 30,240 arcs, 2,560 hung, no
command errors.

| r | E on or inside (r/2 .. r) | E up to 1 px out | E 1-2 px out | E at 2r |
|---|---|---|---|---|
| 12 | 0 / 2,880 | 64 / 864 | 96 / 736 | 640 / 1,568 |
| 25 | 0 / 3,328 | 32 / 800 | 64 / 928 | 480 / 992 |
| 50 | 0 / 3,136 | 0 / 416 | 0 / 992 | 416 / 1,504 |
| 100 | 0 / 3,328 | 0 / 736 | 0 / 1,056 | 384 / 928 |
| 180 | 0 / 3,328 | 0 / 736 | 0 / 736 | 384 / 1,248 |

(hung / arcs; "out" is |E| - |S|.) The E at 2r hung equally often in
either direction: 1,152 of 3,120 each way. At r 50 and up, E is
every 10°, and none of those landed on the few near-circle rows that hang
(below). That is chance, not safety.

## The rule

**An AARC whose end point is on or inside the circle through its start
point always ends** (`(Xe-Xc)² + (Ye-Yc)² <= (CPx-Xc)² + (CPy-Yc)²`). This
held for every one of the 44,704 such arcs tested, at radii from 1.4 to
180, from E just inside down to E at half the radius.

With E outside the circle it can hang. Near the circle (within a pixel or
so) the hangs follow a pattern:

- the arc must be heading toward the nearest axis when it reaches E's angle,
  that is, in the half of an octant that it enters from the 45° diagonal;
- and E must be on the row (or, in the octants beside the y axis, the
  column) of the first circle pixel that the arc draws in that octant,
  outside that pixel.

The chip steps one coordinate every pixel (y in the octants beside the
x axis, x in those beside the y axis) and seems to test that coordinate
against E's only from the second pixel of an octant on. An E on the row of
the octant's first pixel, but not that pixel, is passed without being seen,
and the arc goes round for ever. Any E that is not that pixel itself is
outside the circle, which is why an inside E always ends. In the first
quadrant the hung end points were:

| r² | CCW (toward the y axis) | CW (toward the x axis) |
|---|---|---|
| 5 | (1,3) | (3,1) |
| 8 | -- | (3,2) |
| 10 | (1,4) | (3,2) |
| 13 | (2,4) | (4,2) |
| 20 | (2,5) | (4,3) |
| 25 | (3,5) | (5,3) |
| 50 | (4,7) | (6,5) |
| 65 | (5,7) | (7,5) |
| 85 | (6,8) | (8,6) |
| 100 | (6,9) | (8,7) |

The other quadrants mirror this about the x axis, with the direction
reversed. A circle pixel that lies on the diagonal itself (r² 8, 10, 20,
50, 100) counts in the octant beside the x axis when x > 0, and beside the
y axis when x < 0. That is why r² 8 has one hang per quadrant, not two.
Computed with round(sqrt(r² - m²)) circle pixels, this model predicts all
2,091 hangs of the sweep, plus 61 arcs that ended, all at r² 2, 16 and 29,
where the chip's pixel at the diagonal must differ from the rounded one.
It is a description of what the chip does, not its documented algorithm.

Far outside the circle the stepped coordinate can lie beyond any pixel of
E's octant, so the arc never reaches it whichever way it goes: with E at
twice the radius, 2,304 of 6,240 arcs hung (37%), as many one way as the
other.

The manual says the same thing in passing. Its "Use of Arc and Ellipse Arc
Command" appendix works the end point out as `Xe = Xc + [R cos θ2 ↓]`,
`Ye = Yc + [R sin θ2 ↓]`, each component truncated toward zero. That point is
never outside the circle. The chip was only meant to be given such an end
point.

## The fix: CZARC moves the end point (cz88gfx and czgfx 1.7)

Keep AARC, but never send it an end point outside the circle. Up to 1.6,
cz88gfx's `cz_arc`/`CZARC` and czgfx's `GARC`/`CZARC` sent E as given. Their
contract ("to the ray through xe,ye") invites a far-off E, and that is the
case that hangs most. From 1.7 (cz88gfx 926c0cb, czgfx f5ade0c, the same
CZCURV code byte for byte), CZARC moves E onto or inside the circle, along
its own ray, before it sends the command. The algorithm, in integers
(u, v = E - C; r² = |CP - C|²):

1. If u = v = 0, refuse the arc (no ray). CZARC returns CY;
   `cz_arc`/`cz_rarc` return 1.
2. While u² + v² > 4r², halve u and v (toward zero). E stays outside
   the circle, now at most twice the radius out.
3. If u² + v² > r², walk from E toward the centre along the line E→C, one
   Bresenham step at a time (the major axis every step, the minor one on
   the error), until u² + v² <= r².

Tested in Python on 200,000 random arcs (radius 1.5-600, E from 0.3 to
10 radii out), the corrected E was always on or inside the circle and at
most 1.2 pixels off the requested ray. Step 3 takes one or two steps when E
is already near the circle, as DXFVIEW's and most callers' are, and at most
about r steps when E is far out. The squares need 32 bits: CZCURV already
has a 16 x 16 multiply. CZARC's corrected end points matched the Python
reference on 11,500 cases. It costs about 1.8-4 ms of 8080 time per arc in
the usual case (cz88gfx's REFERENCE.md, "Curves and the ELPS limit").

**Board check of 1.7** (board B, 2026-12-01, ARCTEST on cz88gfx 1.7 before
its release, without PALFIX): `K`, `S 2 40`, `G 12 25 50 100 180` and
`S 41 100`, 86,576 arcs: **0 hung**, no command errors, no red dots on the
screen. The same runs on 1.6 hung 4,659 times. ARCTEST asks for E outside
the circle on purpose, so this run is the test of the correction itself.

An elliptical arc (AEARC/REARC) was not tested. The same correction, on the
ellipse's own equation (`b·u² + a·v² <= b·u0² + a·v0²`), is the natural
guess, but it needs its own board run first.

So **DXFVIEW can go back to AARC** on cz88gfx 1.7; it still draws arcs as
lines until it is moved. CRCL never needed an end point and was never seen
to hang.

## Two board traps met on the way

- **cz88gfx 1.6's `cz_init` can hang on the real board.** `CZINIT` loads the
  Bt453 palette (`CZPALD`: OUT 74H, then OUT 75H) and goes straight on to
  send its drawing parameters through the FIFO, taking AR = r00 for granted.
  A Bt453 address write can leave the ACRTC's AR elsewhere (memory
  `ohms-real-board-hang`), and czgfx 1.6 resets AR after it; cz88gfx 1.6
  doesn't. ARCTEST hung in `cz_init` twice on board B, after the banner and
  before drawing anything, the screen showing repeating garbage bands. For
  the 1.6 runs it linked its own `CZPALD` (the same palette load, then
  `CZABT`), which the linker took instead of cz88gfx's CZPAL module, and it
  did not hang again. cz88gfx 1.7 fixes it in the library: every Bt453
  write now ends with `CZAR0` (AR = r00), a revision A workaround tagged
  `REVA-HAZARD:` (cz88gfx README). On 1.7, without its own `CZPALD`,
  ARCTEST's `cz_init` started cleanly 4 times on board B, and ARCTEST no
  longer carries the override.
- **Every board-port IN/OUT, not only CZPORT's, must keep its next fetch out
  of xx70H-77H.** A rebuild put CZPALD's OUT 74H at 386FH (next fetch
  3871H). ARCTEST's `tools/chkio.py` (adapted from DXFVIEW's) now checks the
  library modules too, and `src/ARCIO.Z88` has two pads to move them.
