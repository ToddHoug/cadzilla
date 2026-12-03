# CADzilla +5V power estimate

An estimate of the board's +5V supply current, worked out from datasheet
figures, and of the heat that current puts into the regulator, U59
(LM1084-5.0). U59 drops the S-100 bus's unregulated +8V to +5V.

This estimate is for the **revision B** board. The analysis date is
2026-12-03.
- The parts list is from the revision B schematic (11/30/26) and BOM
  (`schematics/cadzilla_revB.ods`).
- The GAL speed grades are from `pld/README.md`.
- The first version of this estimate (2026-10-23) covered revision A. It is
  in git history.

## Method and sources

- Each part's supply current comes from its datasheet in `docs/datasheets/`.
  The three exceptions are marked in the tables:
  - the 74LS273, which uses TI's published figures;
  - Y1, which uses an assumed value;
  - the HD63484, whose only figure is a maximum.
- The typical column uses each datasheet's typical figure, at VCC = 5.0 V and
  25 °C.
  - When a part has different currents for outputs high, low and disabled,
    the estimate uses the state the part is in most of the time.
  - When a datasheet gives only a maximum, that maximum is used in both
    columns. This makes the typical total slightly pessimistic.
- The maximum column uses datasheet maximums, which are specified at
  VCC = 5.5 V (5.25 V for the Bt453). At 5.0 V the real worst case will be
  somewhat lower.
- The video mode assumed is 1024x768: a 64 MHz pixel clock and 2CLK = 8 MHz.
  This is the highest-current mode, since every clocked part runs fastest
  in it.
- Output load currents into the S-100 bus and into the monitor's 75 Ω
  terminations are not counted separately. The Bt453's supply-current spec
  already includes its DAC output current.

## Supply current by part

| Ref | Part | Qty | Typ each | Max each | Typ total | Max total | Notes |
|---|---|---|---|---|---|---|---|
| U20–U40 | 74F245 | 21 | 85 | 110 / 120 | 1785 | 2330 | Outputs are disabled most of the time: 85 typical, 110 max. The max total assumes 19 disabled plus one enabled pair with outputs low (120 each) |
| U45, U46, U48, U52–U58, U60, U61 | GAL16V8, L suffix | 12 | 75 | 115 / 90 | 900 | 1205 | Max is 115 for the five -7 and -10 parts (U48, U60, U61 at -7; U55, U57 at -10) and 90 for the seven -15s. Specified at a 15 MHz toggle rate; U48 and U60 toggle at 64 MHz |
| U2–U10 | 74F676 | 9 | — | 72 | 648 | 648 | Fairchild gives only a maximum |
| U47 | Bt453, 66 MHz grade | 1 | 220 | 275 | 220 | 275 | VAA supply current at the maximum clock, including the DAC outputs |
| U1 | HD63484-8 | 1 | — | 100 | 100 | 100 | From `HD63484_datasheet_1.md`. The electrical specification lists Icc as "T.B.D" |
| U11–U19 | CY62136ESL-45 | 9 | 5 | 7 | 45 | 63 | Interpolated between 2/2.5 mA at 1 MHz and 15/20 mA at 22 MHz, for a 4 MHz cycle rate. Raised slightly because the inputs see TTL, not CMOS, levels |
| U49, U50 | 74ALS573 | 2 | 12.5 | 24 | 25 | 48 | Average of outputs high and low; ~OE is tied to GND |
| U51 | 74LS244 | 1 | 22 | 46 | 22 | 46 | Average of outputs high and low; max is with outputs low |
| Y1 | ACO-series oscillator, 64 MHz | 1 | 30 | 45 | 30 | 45 | **Assumed**: the BOM gives no part number |
| U41 | 74LS273 | 1 | 17 | 27 | 17 | 27 | TI figures; no datasheet in the repo |
| R1, RN1, D1 | Pull-ups, 1.2 V reference | | | | 5 | 5 | Allowance |
| **Total** | | | | | **≈ 3800 mA** | **≈ 4790 mA** | |

All currents are in mA. The exact sums are 3797 mA typical and 4792 mA
maximum.

| | Typical | Maximum |
|---|---|---|
| +5V current | 3.80 A | 4.79 A |
| +5V power | 19.0 W | 24.0 W |

### Where the current goes

| Group | Typical | Share |
|---|---|---|
| 74F245 data buffers (21) | 1.79 A | 47% |
| GAL16V8s (12) | 0.90 A | 24% |
| 74F676 shift registers (9) | 0.65 A | 17% |
| Bt453 | 0.22 A | 6% |
| Everything else | 0.24 A | 6% |

The 74F245s draw 85 mA each even with their outputs disabled, which is the
state most of them are in nearly all the time:
- the 18 frame-buffer and overlay buffers turn on only for one bank during
  a drawing cycle;
- the three S-100 buffers turn on only during a board I/O cycle.

The twelve GALs are the second-largest load. Revision B moved the I/O decode
and the overlay address mux into GALs. Those four extra GALs (U52–U54, U61)
replaced a 74LS85, 74LS86, 74LS04 and three 74ALS857s, which drew less.

## Regulator dissipation (U59, LM1084-5.0)

U59 is a linear regulator, so it dissipates (Vin − 5 V) × I. Its input is the
S-100 +8V line. That line is unregulated, and in practice it often runs
above 8 V.

| +8V line actually at | Typical (3.80 A) | Maximum (4.79 A) |
|---|---|---|
| 7.0 V | 7.6 W | 9.6 W |
| 8.0 V | 11.4 W | 14.4 W |
| 9.0 V | 15.2 W | 19.2 W |
| 10.0 V | 19.0 W | 24.0 W |

- **Heatsink.** U59 needs a substantial heatsink at any realistic input
  voltage. Size it from the maximum current and the highest voltage your
  backplane's +8V line delivers under load.
- **Current headroom.** The 4.79 A maximum is **96% of the LM1084's 5 A
  rating**, which leaves very little margin. The maximum column is
  pessimistic: it uses 5.5 V supply figures and maximum-only parts in both
  columns. Still, the board's real current should be measured before it
  runs unattended in a warm enclosure.
- **Dropout.** The LM1084's dropout at 4–5 A is about 1.3–1.5 V, so U59 needs
  at least about 6.5 V at its input. A heavily loaded or sagging +8V supply
  near 7 V leaves little margin.
- **Bus contacts.** The whole board current comes in through the S-100 +8V
  contacts, P1 pins 1 and 51, about 2.4 A per contact at the maximum. Check
  that against the edge connector's contact rating.

## Ways to reduce the load

These are noted for reference only; nothing here is a planned change.

### Replacing the 74F245s

The 21 74F245s draw half the board's current, because a bipolar F245 draws
85 mA even with its outputs disabled.

**Timing limits for the memory buffers (U20–U37).** A replacement must keep
the drawing read inside the budget in `memory-timing.md`. Use that file's
8 MHz figures, which are the 1024x768 case at 64 MHz.

- **Data delay (max) ≤ 13 ns.** The data path starts with ~MOE/~OLOE at
  175 ns, then adds SRAM tDOE (22 ns) and the buffer's delay. The data must
  arrive by 210 ns.
- **Enable time (max) ≤ 30 ns.** ~MDEN asserts at 180 ns (U58, GAL16V8-15).
  U36/U37 are enabled by ~OLDEN at 175 ns (U55, -10), so they can take
  35 ns.

Write setup is much looser: a delay up to 33 ns and an enable time up to
48 ns both still pass. The write-data hold margin equals the buffer's
minimum delay (+1.7 ns for the F245).

**Drive requirement for U38–U40.** These buffers face the S-100 bus, which
needs 24 mA of drive. They aren't timing-critical, because bus I/O cycles
are stretched by RDY wait states.

Read margin is 210 − max(197 + delay, 180 + enable time):

| Part | Max delay | Max enable | Min delay | Read margin, 8 MHz | Disabled ICC typ / max | Drive (IOL) | I/O capacitance | Available by 1984 |
|---|---|---|---|---|---|---|---|---|
| 74F245 (current) | 7 | 9 | 1.7 | +6.0 | 85 / 110 mA | 24 mA A side, 64 mA B side | | yes |
| 74ALS245A | 10 | 20 | 3 | +3.0 | 38 / 58 mA | 24 mA (48 mA for -1) | | yes |
| 74AS245 | 7.5 | 9 | 2 | +5.5 | 95 / 143 mA (outputs low) | 64 mA | | yes |
| 74LS245 | 12 | 40 | | **−10** (limited by enable time) | 62 / 90 mA | 24 mA | | yes |
| 74HCT245 | 28 | 58 | | **−28** | µA | 6 mA | | yes (datasheet dated March 1984) |
| 74BCT245 | 7 | 11.6 | 1 | +6.0 | 10 / 15 mA | 64 mA | | no (BiCMOS, late 1980s) |
| 74ABT245B | 3.9 | 6.2 | 1 | +9.1 | 0.001 / 0.25 mA | 64 mA | 8 pF | no (1991) |
| 74ACT245 | 9 | 12 | 1 | +4.0 | µA, plus 1.5 mA per input at TTL levels | 24 mA | 15 pF | no (mid-1980s) |
| 74AHCT245 | 9.5 | 16 | 1 | +3.5 | µA | 8 mA | 4 pF | no (1995) |

- Times are in ns. They are SN74 maximums over temperature at CL = 50 pF,
  from TI's current datasheets.
- A blank I/O-capacitance cell means the datasheet gives no figure.
- Every part listed is still active in PDIP.
- All the datasheets are in `docs/datasheets/`:
  - `sn74als245a.pdf`, which also covers the 74AS245;
  - `sn74ls245.pdf`;
  - `sn74hct245.pdf`;
  - `sn74bct245.pdf`;
  - `sn74abt245b.pdf`;
  - `sn74act245.pdf`;
  - `sn74ahct245.pdf`.

**Bus loading caveat.** These delays are specified at 50 pF. A MAD line
actually carries:
- the ACRTC's 17 pF;
- one latch;
- eight disabled buffer ports;
- the trace.

That comes to roughly 100–150 pF. The HCT245 datasheet shows its delay
growing by 10 ns between 50 pF and 150 pF, so parts with small margins or
weak drive (ALS245A, AHCT245) lose the most.
- The current F245's +6.0 ns is exposed to this too, because
  `memory-timing.md` doesn't derate for load.
- The ACT245 adds load of its own: its 15 pF ports put about 120 pF on each
  MAD line from the disabled buffers alone.

**Board +5V current with each replacement:**

| Option | +5V typical | +5V maximum | U59 at 8 V in, typ / max |
|---|---|---|---|
| All 74F245 (current) | 3.80 A | 4.79 A | 11.4 / 14.4 W |
| 74ALS245A in U38–U40 only | 3.66 A | 4.64 A | 11.0 / 13.9 W |
| All 74ALS245A | 2.81 A | 3.68 A | 8.4 / 11.0 W |
| All 74BCT245 | 2.23 A | 2.92 A | 6.7 / 8.8 W |
| All 74ABT245B | 2.02 A | 2.52 A | 6.1 / 7.6 W |

The maximum totals assume 19 buffers disabled and one pair enabled with
outputs low. Every replacement in this table also brings the maximum well
below U59's 5 A rating.

**How the options compare:**

1. **74ABT245B.**
   - Advantages:
     - the most timing margin (+9.1 ns);
     - 64 mA drive on both ports;
     - low I/O capacitance;
     - the lowest current, saving about 1.8 A;
     - **substantially cheaper than the 74BCT245**.
   - Drawbacks:
     - it is a 1991 part, so it breaks the board's 1984-parts rule;
     - its fast edges on long MAD traces are worth checking for ringing;
     - its 1 ns minimum delay cuts the write-data hold margin from +1.7 ns
       to +1.0 ns.
2. **74BCT245.** Effectively a drop-in: it has the F245's 7 ns delay, so the
   same +6.0 ns margin, and 64 mA drive. It saves about 1.6 A, but it costs
   more than the ABT245B and is also post-1984.
3. **74ALS245A**, the only period-correct part that meets the budget.
   - It saves about 1 A.
   - Its +3.0 ns paper margin is too small once the real MAD bus load is
     counted. GAL16V8-7s in U57 and U55 would raise it to +5.5 ns, which is
     still less than the F245 has today.
   - In U38–U40 alone it is low risk: those cycles aren't timing-critical,
     it meets the S-100 bus's 24 mA drive, and it saves about 140 mA.
4. **Not viable:**
   - the 74HCT245 and 74LS245 fail the read budget, and the LS245 wouldn't
     save power anyway;
   - the 74AHCT245's 8 mA drive is too weak for the MAD bus and the S-100
     bus;
   - the 74ACT245 meets timing on paper but loads MAD heavily, and it offers
     nothing over the ABT245B;
   - the 74AS245 draws more current than the F245.

### GAL16V8 Q parts

Q parts would fit the seven -15 positions: U45, U46, U52, U53, U54, U56 and
U58. They would save about 210 mA typical and 245 mA maximum. That is the
cheapest period-correct saving that leaves timing alone.

## Gaps and assumptions

| Item | Assumption | Effect |
|---|---|---|
| Y1 has no part number ("ACO-xxxMHz") | 30 mA typical, 45 mA max at 64 MHz | ±20 mA |
| GAL16V8 L or Q suffix not recorded in the BOM | L for all twelve | Q parts in the seven -15 positions would be 210–245 mA lower |
| GAL supply current at 64 MHz | The 15 MHz figure, for U48 and U60 too | Their real current is probably higher; see "To measure on hardware" |
| Bt453 speed grade | 66 MHz grade, needed for the 64 MHz PCLK | The 40 MHz grade draws 30 mA less, but is too slow for 1024x768 |
| HD63484-8 and 74F676 have no typical figure | Maximum used in both columns | The typical total is pessimistic by perhaps 100–200 mA |
| 74LS273 datasheet not in the repo | TI figures (17 typical / 27 max) | Small |
| S-100 +8V voltage under load | 7–10 V shown | Sets U59's dissipation |

## To measure on hardware

On the first revision B board:
1. Measure the +5V current at U59's output, in each of these states:
   - idle with the display on;
   - continuous drawing;
   - each display mode.
2. Compare the readings with 4.79 A: the maximum is close to U59's 5 A
   rating.
3. Measure the +8V voltage at P1 under load, to size U59's heatsink.
4. Measure U59's case temperature once it has stopped rising, in the
   enclosure the board will run in.
