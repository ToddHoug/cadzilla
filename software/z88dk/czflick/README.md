# czflick — display flicker test matrix

`CZFLICK.COM` is an 8080 diagnostic for the real board. It was written to find
the cause of the dark bars, about 16 px wide, that flicker across the picture
during heavy drawing (CZPTEST's fills, the clears between screens) and during
AUTODEMO's palette cycling. It shows a static picture, then runs one drawing
source and one kind of host bus activity at a time, so that the screen shows
which combination makes the bars.

It uses the z88dk toolchain and cz88gfx 1.6 (`cz88gfx.version`), at 1024x768
(`machine.toml`, `GINIT CZM1K`, 64 MHz). Build it with `./build.sh` (skill
`cadzilla-build-z88dk`).

## The picture

- The visible screen is bright white (index 0FFH).
- A red tick marks every 16 px, at x = 16k. That is one display fetch, so the
  width of a bar and whether it lines up with a fetch can be read off the
  ticks.
- The overlay is off.
- **Colour 0 is bright magenta** (key `M` toggles it back to black). No pixel
  on the screen uses colour 0. So:
  - a **magenta** bar means the 74F676s loaded zeros;
  - a **black** bar means the Bt453 put out its black level. That happens
    either through ~BLANK (U48 saw no fetch) or through the Bt453's own ~CS:
    the datasheet says the video is forced to black whenever CS\* is low.

## The matrix

A test is two keys, a drawing source and then a host activity, e.g. `1Q`.

| Key | Drawing |
|---|---|
| `0` | none |
| `1` | CLR of the off-screen frame words 60000H–FFFFFH (writes only) |
| `2` | SCLR OR 0 of the same words (read-modify-write, no change) |
| `3` | SCLR OR 0 of the visible screen (read-modify-write, no change) |

| Key | Host activity | Bus cycles |
|---|---|---|
| `Q` | delay loop | memory only, no I/O |
| `N` | `IN 10H` | I/O that isn't this board's |
| `S` | ACRTC status reads (CZRSR) | ACRTC reads |
| `F` | WPR MASK = 0FFFFH (its value already); only with drawing `0` | ACRTC writes |
| `A` | Bt453 address-register writes (+4) | Bt453 selected, no RAM write |
| `P` | palette entry 0F0H re-written with the same RGB (+4, then +5 ×3) | Bt453 selected, palette RAM writes |
| `O` | MODE register re-written with its shadowed value (+1) | board I/O that doesn't select the Bt453 |

Each test runs for about 10–16 s and does no console I/O, then prints
`run done`.

The drawing is refilled between slices of the loop, every 0.2–0.5 s. Each
refill is one status read and, if the write FIFO is empty, 8 words: RWP, then
the CLR or SCLR. So in a `Q` test the bus is quiet apart from those short
refills.

After any Bt453 or MODE write, the program re-writes the DCR before it uses
the ACRTC again, which sets the AR back to r00 (the czgfx 1.6 workaround). Every
ACRTC access goes through cz88gfx's aligned CZPORT routines. No IN or OUT is
followed by an opcode fetch at xx70–77H (scanned before every board run).

Other keys:
- `M`: colour 0 magenta/black;
- `D`: 10 off-screen CLRs, each waited for, between the console lines
  `D start` and `D end`;
- `X`: GINIT and back to CP/M.

`D` checks OMR's ACP bit by timing. Each CLR is 512 × 1280 words. With
display priority (ACP=0, as CZINIT sets it), the chip draws only in the
retraces, about 1M words/s at 1024x768, so the ten clears take several
seconds. With drawing priority (ACP=1), they take about a quarter of that.

## Suggested order on the board

1. `0Q`: baseline.
2. `0N`, `0S`, `0F`, `0A`, `0P`, `0O`: host activity alone.
3. `1Q`, `2Q`, `3Q`: drawing alone.
4. `1S`, `2S`, `1N`, `1A`, `1P`: drawing and host activity together.
5. `D`.

For each one, note whether there are bars, whether they are black or
magenta, and how many ticks wide they are.

## Scope recipe (4 channels)

**Capture C, Bt453 select.** Run a test that never addresses the Bt453
(`0S`, `1S`, `0O`) and trigger on ch1 = ~DAC_CS (U47 pin 26), falling edge.
Any trigger is a spurious select. The other channels:
- ch2: ~DAC_WR (U47 pin 28)
- ch3: ~CRT_CS (U1 pin 4)
- ch4: ~BLANK (U47 pin 21)

The same capture in `0P` gives the width of a legitimate select, to compare
with the bars on the screen.

**Capture A, dropped fetch** (when ~BLANK pulses inside the line). Trigger on
ch1 = ~BLANK (U48 pin 13), low pulse shorter than 500 ns. One lost fetch is
250 ns; horizontal blanking is about 5 µs. The other channels:
- ch2: ~AS (U48 pin 8)
- ch3: ~DRAW (U48 pin 9)
- ch4: PLOAD (U48 pin 19)

Then repeat with ch3 = ~HSYNC (U48 pin 4) and ch4 = MCYC (U48 pin 5).

| Seen | Meaning |
|---|---|
| ~DAC_CS low under the bar, ~BLANK high | Bt453 select: legitimate in `A`/`P`, a glitch anywhere else |
| ~BLANK pulse, no ~AS | the chip skipped the fetch |
| ~BLANK pulse, ~AS with ~DRAW low | the chip drew during display (ACP, or a spurious OMR write) |
| ~BLANK pulse, ~AS, a ~HSYNC or ~AS glitch at U48 | U48 cleared or missed FETCH on noise |
| magenta bars, neither of the above | zeros loaded: look at ~MCE0 (U56), ~MOE0 (U57) and an SRAM data bit at a 74F676, triggered on PLOAD |

## Background

U45 (rev 03) selects the Bt453 from status and address alone:
`DAC_CS = IODEC & (sINP # sOUT) & SA2`. So every legitimate Bt453 access
blacks the picture for its whole I/O machine cycle, and any glitch on
~DAC_CS does the same for its own length. The ~BLANK logic in U48 rev 05
blanks every memory cycle that has no PLOAD, so the 74F676 serial-in zeros
never reach the screen on their own. See `pld/src/u45.pld`,
`pld/src/u48.pld` and `docs/datasheets/Bt453_datasheet.md`.

In altairsim every test runs and the picture is checked exactly:
- the visible screen is unchanged after each off-screen draw;
- the off-screen draws land only on words 60000H–FFFFFH;
- drawing `3` covers exactly the visible screen.

altairsim models none of the board's video timing, so the bars can only be
seen on real hardware. (Its idle detector also stops `run` at every `IN 10H`,
so `N` tests can't be run through to the end there.)

## Results

Board B, 2026-11-23, 64 MHz, 1024x768, colour 0 magenta. The whole matrix
ran twice with no hang.

| Test | Screen |
|---|---|
| `0Q` `0N` `0S` `0F` `0O` | clean |
| `1Q` `2Q` `3Q` | clean |
| `1S` `2S` `1N` | clean |
| `0A` `0P` `1A` `1P` | **black** bars, about 16–32 px or more, too close together and scrolling to measure |
| `D` | 10 CLRs in about 6.2 s (about 1.06M words/s): ACP=0, so no drawing during display |

What this shows:
- Every Bt453 select blacks the picture, as the datasheet says a low CS\*
  does. Nothing else in the matrix flickers: drawing cycles,
  read-modify-write, ACRTC status polling during drawing, non-board I/O and
  MODE writes are all clean.
- The bars are black, not magenta, so the shift registers aren't loading
  zeros.
- This explains the flicker during the clears between screens (GINIT
  rewrites all 256 palette entries and the overlay colour) and during
  AUTODEMO's palette cycling.
- The flicker during CZPTEST's PAINT fills is a **spurious** Bt453 select.
  Scope-confirmed during `CZPTEST N`:
  - ~DAC_CS fell many times, each pulse about 20 ns wide, at the moment
    ~CRT_CS rose;
  - in that build, the status read CZRSR (`IN 70H`) is at 1472H, so the
    next opcode fetch is at 1474H;
  - U45 keeps the I/O status into that fetch's T1, and the new address
    (low byte 74H) decodes as the Bt453;
  - PAINT's loop calls CZRSR continuously.

  In CZFLICK the same routine has no 7xH next fetch, which is why `1S` and
  `2S` were clean. Any board IN or OUT followed by a fetch at xx74–77 does
  this on a rev A board. Rev B's U45B (`DAC_CS = IODEC & SA2`, with IODEC
  latched into the next cycle) would do it for any next fetch with A2 = 1.
- The flicker is cosmetic on rev A, so the libraries get no workaround for
  it; the fix belongs in rev B's U45B.
