# Revision A board workarounds: the removal list

Software that exists only because of timing or decode hazards of the
**revision A** board, not because of the HD63484. Each is to be re-tested,
and dropped if it is no longer needed, once revision B boards exist (rev B
was released for fab on 2026-12-09, tag `board-rev-b`; none built yet).

Chip rules are **not** on this list and stay on any board: the ELPS/EARC
parameter limit, PAINT seed overflow and the CMPRAM PAINT, the stop-mode RPR
lock, the AARC end point, `CZINIT`'s closing `CZWAIT`, the measured display
timing (front porch, HDW), and the SAR1 load point that sets where
`CZSHWB` flips (`docs/design/double-buffer-window.md`, *Board results*).

Where the source carries a workaround, it is tagged `REVA-HAZARD:`, so

```bash
grep -rn REVA-HAZARD software --include=*.Z88 --include=*.MAC --include=*.c --include=*.py --include=*.sh
```

finds it. The older program-level ones (dxfview, arctest, rockfall) predate
the tag; they are listed here by file.

## The hazards

| Hazard | What it does on rev A | Rev B change meant to fix it |
|---|---|---|
| **H1. A1 after an ACRTC access.** U45 rev 03 makes RS from the address bus while CS is held into the next cycle. | The opcode fetch after an IN/OUT to 70H or 72H can be decoded as a second, spurious ACRTC access, with RS from the fetch's A1. | CS races fixed (memory `revb-bus-hazard-review`, `acrtc-rs-hold-race`) |
| **H2. Next fetch at xx70H-77H.** Stale I/O status: an IN or OUT (any port, the BIOS's too) whose next opcode fetch has a low address byte of 70H-77H. | A spurious access to the board: ACRTC (AR or FIFO) at 70H-73H, a Bt453 select at 74H-77H (16-px black bars, `flicker-16px-bars`). | Qualified decode (U45B/U46B, cb28ff5); not yet proven |
| **H3. Bt453 writes move AR.** An OUT to 74H-77H. | The ACRTC's AR is left off r00; the next FIFO words go to a control register (OHMS hang, cz88gfx 1.6 `cz_init` hang). | as H2 |
| **H4. MODE writes move AR.** An OUT to 71H (found 2026-12-21). | As H3: `czdbwin`'s animation lost the ORG after the flip's OLSEL write a few times in 64 flips, leaving unerased strips. | as H2 |

## The workarounds

### Libraries

| Where | Workaround | Hazard | Tag |
|---|---|---|---|
| cz88gfx `CZPORT.Z88` (1.5) | `ALIGN 4`, NOPs and dead `DEFS` before every port routine, so the fetch after 70H has A1 = 0 and after 72H A1 = 1; `tools/chkalign.py` and the `PAD0`-`PAD3` links in `tools/build.sh` check it | H1 | yes |
| cz88gfx `CZAR0` (1.7) | AR = r00 after every Bt453 write: `CZPALD`, `CZPALS`, `CZOPAL`, `CZINIT` | H3 | yes |
| cz88gfx `CZDRWB`, `CZOVON`/`CZOVOF` (1.8) | `CZAR0` after every MODE write | H4 | yes |
| czgfx `CZPAL`, `CZOVL`, `CZINIT` (1.6) | `XRA A` / `OUT ACRSR` (AR = r00) after every Bt453 address write | H3 | yes |
| czgfx `CZDRWB`, `CZOVON`/`CZOVOF` (1.8) | the same after every MODE write | H4 | yes |
| cz86gfx | none, by design: it has no revision A workarounds (its README) | – | – |

The re-test recipe for each library item is in cz88gfx's README,
*Revision A board workarounds*, and czgfx's README, *Board workarounds to
revisit after revision B*.

### Programs

| Program | Workaround | Hazard | Tag |
|---|---|---|---|
| czdbwin (`CZDBWIN.Z88`) | a 56-byte link pad before the stack, keeping cz88gfx's `CZOPAL` and `CZRREG` next fetches off xx70H-77H | H2 | yes |
| dbwin (`DBWIN.MAC`) | a 60-byte link pad before the stack, for czgfx's `CZRREG` and `CZDRWB` | H2 | yes |
| z88demo (`Z88DEMO.Z88`, `tools/chkio.py`) | a 24-byte link pad before the stack, for cz88gfx's `CZAR0`; `CZWAIT` before and `CZABT` after console I/O; `chkio.py` run by `build.sh` on every link | H2 | yes |
| dxfview (`src/dlist.c`, `src/DLRUN.Z88`, `tools/chkio.py`) | `cz_abort()` before each DWT and after BIOS I/O (the 62K BIOS's disk and console loops have INs with next fetches at xx70H-77H); four copies of each port routine, the first call picking one whose next fetch keeps H1 and H2; `chkio.py` run by `build.sh` on every link | H1, H2 | no |
| arctest (`src/ARCIO.Z88`, `src/arctest.c`, `tools/chkio.py`) | as dxfview: four-copy port routines, `cz_abort()` after console I/O, an 8-byte library pad and a 64-byte link pad, `chkio.py` on every link | H1, H2 | no |
| rockfall (`ROCKFALL.Z88`, "the ACRTC ports (FSEND's own)") | its own FIFO sender, aligned as cz88gfx's `CZPORT` | H1 | no |
| any 8-bit program run on the board | scanning the linked `.COM` for IN/OUTs whose next fetch is at xx70H-77H before a board run (`chkio.py`, `chkalign.py`, the README checklists) | H2 | – |

Third-party programs patched by DDT for board B runs (FROGGER, CZLADDER;
memory `zip-games-board-b-patches`) are not in the repo.

## How to retire them on rev B

1. Bring the rev B board up with `czdiag` 30/30.
2. For each library item, follow its README re-test recipe; make the
   workaround a no-op (`CZAR0` a bare `RET`, the `XRA A`/`OUT ACRSR` lines
   out, `CZPORT` without its alignment) and run the programs that showed
   the fault: ARCTEST, AUTODEMO, OHMS-style palette loops, and `czdbwin`/
   `dbwin`'s `A` (H4: no unerased strips in 128 flips).
3. For H2, link test programs at several pads on purpose so that IN/OUTs
   do have next fetches at xx70H-77H, and run them.
4. Drop what passes, from both 8-bit libraries in step, and take the
   program pads and aborts out with it. Note it here and in the library
   READMEs.
