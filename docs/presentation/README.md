<!--
SPDX-License-Identifier: GPL-3.0-or-later
Copyright (C) 2026 Todd Houg
-->

# CADzilla presentation pack (Rev B)

Source material for a CADzilla project slide deck, to be handed to Claude
Design. It covers the **Rev B board only**.

## What to upload

1. `slide-brief.md`: the deck. It has 17 slides in order, each with key
   points, exact figures, tables, diagram references and speaker notes.
2. `diagrams/*.mmd`: Mermaid sources for the block and flow diagrams.
3. `timing/*.json`: WaveDrom sources for the timing diagrams.
4. The images listed in `images.md`, from `docs/images/`.

Suggested prompt: *"Build a technical slide deck from slide-brief.md. Draw
each diagram from the Mermaid/WaveDrom source named on its slide, keeping
every signal name and number exactly as given."*

## Diagrams

| File | Slide | Shows |
|---|---|---|
| `diagrams/system-block.mmd` | 4 | Every schematic sheet as a block, with its parts and buses |
| `diagrams/data-flow.mmd` | 5 | Host commands, drawing cycles and display fetches |
| `diagrams/host-io-decode.mmd` | 6 | U61 → U60 latch → U45/U46 decode and the RDY handshake |
| `diagrams/overlay-addressing.mmd` | 9 | The U52–U54 overlay address mux for drawing and for display |
| `diagrams/software-stack.mmd` | 15 | Programs, libraries, operating systems, hosts and emulators |
| `timing/memory-display.json` | 10 | Display fetch, 1 tick = 1 PCLK at 64 MHz |
| `timing/memory-draw-write.json` | 10 | Drawing write cycle |
| `timing/memory-draw-read.json` | 10 | Drawing read cycle, the board's critical path |
| `timing/host-io-write.json` | 6 | S-100 I/O write to the ACRTC with wait states (qualitative) |
| `timing/host-io-read.json` | 6 | S-100 I/O read from the ACRTC (qualitative) |
| `timing/video-horizontal-1024.json` | 11 | One 1024x768 line in memory cycles, to scale |
| `timing/video-vertical-1024.json` | 11 | One 1024x768 frame by phase, not to scale |

## Where each fact comes from

| Topic | Source |
|---|---|
| I/O map, MODE register, SW1 | `README.md`, `tools/mkmanual.py`, `pld/src/u46b.pld`, `u48b.pld` |
| Parts per sheet | Parsed from the Rev B `schematics/*.kicad_sch`, read only |
| Host decode, RDY, 16-bit bus | `pld/src/u45b.pld`, `u46b.pld`, `u60b.pld`, `u61b.pld` |
| Overlay mux and CHR addressing | `pld/src/u52b.pld`–`u54b.pld`, `u55.pld`; `software/m80/czgfx/src/CZOVL.MAC`, `CZINIT.MAC` |
| Memory banks and cycle control | `pld/src/u55.pld`–`u58.pld`, `u48b.pld` |
| Memory-cycle timing budget | `docs/design/memory-timing.md` (8 MHz column = 64 MHz pixel clock) |
| Video mode registers | `software/m80/czgfx/src/CZINIT.MAC` (R640, R800, R1K, D1K) |
| Real-chip video timing rules | `docs/design/video-timing-test.md`, plus measurements on earlier boards |
| ACRTC | `docs/datasheets/HD63484_datasheet_1.md`, `HD63484_User_Manual.md` §2.2.1 |
| Bt453 | `docs/datasheets/Bt453_datasheet.md` |
| Power | `docs/design/power-estimate.md`, adjusted for the Rev B parts list |
| Libraries | `software/m80/czgfx/README.md`, `software/z88dk/cz88gfx/README.md`, `software/x86/cz86gfx/README.md`, `cz88gfx.h` |
| Software ecosystem | `CLAUDE.md`, `tools/altairsim/README.md` |

## Points to check before the deck goes out

- **Rev B has not been fabricated.** The figures tagged [measured] come from
  the earlier boards. The ACRTC, the clocking and the timing registers are
  unchanged on Rev B. Slide 16 says the board is pre-fabrication; reword it
  if that changes.
- **The power figures are derived.** `power-estimate.md` describes the
  earlier parts list. The Rev B figures (≈ 3.8 A typical, 4.8 A maximum)
  come from substituting the parts, not from a new analysis.
- **The 640x480 horizontal porch split** isn't stated as a single number in
  the sources. The brief gives the sync width and the total only.
- The code snippets on slide 14 are illustrations written to the library
  signatures, not programs from the repo.
- The Mermaid and WaveDrom sources were not rendered: there is no CLI here.
  The JSON was checked to parse, and every WaveDrom row has the same length.
