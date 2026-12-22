# cz86gfx — the x86 graphics library

czgfx ported to the 8086 for DRI's RASM86 + LINK86, for programs on the board's
16-bit side (CP/M-86 on pascal100). It is independent of czgfx and cz88gfx (no
shared files), keeps czgfx's routine names, and tracks its versions (`CZ86VER`
in `src/CZ86GFX.INC`: 1.9 is the newest release).

## Differences from czgfx

- **No macros.** RASM86 has none, so there are no `G...` wrappers: call the
  routines (`CALL CZLINE`). `CZ86GFX.INC` holds equates only.
- **Registers.** X in BX, Y in CX, colour and command bytes in AL, a 16-bit
  value in AX, a table at DS:SI. Routines preserve BX, CX, SI, DI, BP unless
  their entry says otherwise; AX, DX and the flags are clobbered. Palette:
  `CZPALS` takes AL = index, BL/BH/CL = R/G/B.
- **Either host bus (1.8).** All port access is in `CZPORT.A86`, and
  `CZINIT` finds out which way it must go (*Host bus* below): one word
  `OUT DX,AX` / `IN AX,DX` per register or FIFO word in 16-bit MPU mode, or
  two bytes, high first, in 8-bit mode. Ports 70H, 71H and 74H-77H are always
  byte.
- **Data lives in the data group.** Fonts, mode descriptors (`CZM640`,
  `CZM800`, `CZM1K`) and point tables are DS offsets.
- **No revision A workarounds.** czgfx 1.6's AR reset after Bt453 address
  writes is not here. The chip's own workarounds are (WPTN in words, the ELPS
  limit, PAINT seed draining, stop-mode aborts, the timing tables, and from
  1.7 the circular arc end point).
- Curves use the 8086's `MUL`, not czgfx's 8-bit shift-and-add helpers.

## Using it

```
        INCLUDE CZ86GFX.INC
        EXTRN   CZINIT:NEAR, CZCOL:NEAR, CZMOVE:NEAR, CZLINE:NEAR
        DSEG
        EXTRN   CZM1K:BYTE                ;data EXTRNs go inside DSEG
        CSEG
START:  MOV     SI,OFFSET CZM1K
        CALL    CZINIT
        JC      NOBUS                     ;no host bus works (1.8)
```

On CY, print `CZMBUS` (a `$`-ended DSEG string: `EXTRN CZMBUS:BYTE`, BDOS
function 9) and exit. `software/x86/demo86` does.

and `LINK86 PROG,CZ86GFX.L86[S]` in the `.SUB`. Pin the library in
`software/x86/<project>/cz86gfx.version` (`1.9`, an older release, or `dev`;
double buffering and the window need 1.9). `software/x86/demo86`
is a complete example.

## Host bus

SW1-6 puts the ACRTC in 16- or 8-bit MPU mode. The board decodes the data
port only at 72H, and it answers SIXTN\* whatever SW1-6 says, so:

| SW1-6 | CPU card | Word `OUT DX,AX` to 72H | What works |
|---|---|---|---|
| Off (16-bit) | 8086/286 with 16-bit I/O | one cycle, the whole word | word I/O |
| On (8-bit) | 8086/286 with 16-bit I/O | one cycle; the chip takes AL, AH is lost | byte I/O |
| On (8-bit) | 8088, or no sXTRQ\* | AL to 72H, AH to 73H (not decoded) | byte I/O |
| Off (16-bit) | 8088, or no sXTRQ\* | the chip gets FF:AL | nothing: set SW1-6 On |

Byte I/O works as cz88gfx does on the 8080:
- **Control register:** AR = reg, then the high byte; AR = reg+1, then the low byte.
- **FIFO:** the high byte, then the low byte.
- **Reads:** high, then low, polling RFR before each FIFO byte.

Every transfer is an `OUT DX,AL` / `IN AL,DX`, which is an 8-bit cycle on any x86.

**`CZBUS`** (called first by `CZINIT`) writes and reads back HDR (r82), which
`CZINIT` sets again afterwards:
1. A word and its complement with word I/O. If both match, it uses word I/O.
2. Two bytes and their complements with byte I/O. If they match, it uses byte I/O.
3. If neither matches, it returns CY, `AL = CZEBUS`, and `CZINIT` does nothing
   else.

The word test goes first, so a correctly set 16-bit system never sees a byte
transfer to the data port. `CZHBUS` (DSEG byte) holds the result: `CZHB8` or
`CZHB16`. A program can set it before `CZINIT` to skip the test.

**Cost.**
- **Speed:** the word bodies are the routines' own code. In 8-bit mode
  `CZBUS` writes a near `JMP` to the byte body over the first 3 bytes of
  `CZWREG`, `CZPUTW` and `CZRDW`, once. So 16-bit mode pays nothing per call,
  and 8-bit mode one JMP beside its second `OUT`.
- **Size:** `CZPORT` grew from 75 to 320 bytes. `CZPUTN`, a block send (wait
  for an empty FIFO, then 8 words without polling; it tests `CZHBUS` once per
  call), and the `CZMBUS` message (about 180 bytes) are modules of their own,
  linked only by programs that use them.
- **The consumers' `.CMD`s grew by 384-512 bytes:** demo86 5504 → 6016,
  czptest86 5504 → 5888, autodemo86 21248 → 21632, rockfall86 12032 → 12544.

**Tests.**
- **Checked on pascal100 (2026-12-09):**
  - **The 8086 (cadzilla86) in both modes.** demo86's frame buffer and
    overlay are byte-identical between word and byte I/O, and czptest86's
    results match. autodemo86 (all 7 screens) and rockfall86 run with no
    command error.
  - **The 8088 (cadzilla88).** With `host_bus = "8"`, demo86's frame and
    overlay are byte-identical to the 8086 word-mode run, and czptest86's
    results match. With `"16"`, demo86 prints `CZMBUS` and exits.
- **Not yet checked:** any real board on a 16-bit S-100 system. In
  particular, the probe's byte writes to a chip in 16-bit mode (only when
  SW1-6 is wrongly set) are unverified on silicon.

## Modules

`CZPORT` (ports, `CZBUS`), `CZPUTN` (block send), `CZMBUS` (message), `CZCORE` (commands, stop modes, abort), `CZINIT` (modes,
clear), `CZPAL`, `CZDRAW`, `CZPOLY`, `CZCURV`, `CZFILL` (PAINT, copy),
`CZMODE` (drawing mode, area, CP and pixel read-back), `CZPAT`, `CZOVL`
(overlay; `CZORG`, 1.9), `CZDBUF` (double buffering, 1.9), `CZWIN` (the window
screen, 1.9), `CZTXT`/`CZTXL` (text), `CZFNT8`/`CZFN11` (fonts, written by
`tools/mkfont.py`). `CZ86CHK` references every entry point.

## Building and releasing

```bash
software/x86/cz86gfx/build.sh           # DOSBox: build/CZ86GFX.L86, and links CZ86CHK
software/x86/cz86gfx/tools/release.sh   # snapshot into releases/<ver>/ (read-only)
```

Each release is in `releases/<ver>/` (`CZ86GFX.L86`, `CZ86GFX.INC`). It is never edited: raise `CZ86VER` for the next one.

`CZ86GFX.SUB` builds the library in two `LIB86` steps (`CZPART.L86`, then
`CZ86GFX.L86` from it and the rest): one line naming every module is over
DOS's 127-character command line, and LIB86 then gets a name cut short
(`OBJECT FILE ERROR`, `CZFN.OBJ`).

## Releases

| Version | Changes |
|---|---|
| 1.6 | the first release: czgfx 1.6's routines for the 8086, without its revision A board workarounds |
| 1.8 | **either host bus**: `CZINIT` calls the new `CZBUS`, which picks word or byte I/O for the data port and returns CY (`CZEBUS`) when neither works; new `CZPUTN` (block send, from rockfall86) and `CZMBUS` (message). See *Host bus* |
| 1.9 | cz88gfx 1.8's **double buffering** and **window screen**, ported (`docs/design/double-buffer-window.md`; *Double buffering and the window* below). New modules `CZDBUF` (`CZDBUF`, `CZDRWB`, `CZSHWB`, `CZFLIP`, `CZVBL`) and `CZWIN` (`CZWIN`, `CZWON`, `CZWOFF`, data `CZWINF`); `CZRREG` in `CZPORT` reads a control register, with a word body and a byte body like `CZWREG`. `CZFRM`/`CZOVL` send their ORG through the new `CZORG`; `CZCLS`, `CZOCLS` and `CZRDOT` follow the buffer drawn on. `CZINIT` defines the window screen and leaves it off; a mode descriptor has 4 more bytes (the RCR count of the first displayed raster, HDS, VDS). Tested on pascal100 with `software/x86/czdbwin86`, in word I/O (cadzilla86) and byte I/O (cadzilla88, the 8088): frame, palette, overlay and the saved ACRTC registers match the 8-bit `czdbwin`'s byte for byte. Board B (2026-12-21) showed the chip takes a new SAR1 once a frame, near its start, and the first flip (at the blanking's start) came a frame late and tore; `CZSHWB` now writes SAR1 in the picture's last 24 rasters and returns once the next frame shows it, and `CZVB0` is VDS + 1 (the 8-bit libraries' version passed on board B; no 16-bit board run yet). Released 2026-12-21 on pascal100 testing only, as 1.6-1.8 were |
| 1.7 | **circular arcs** (a chip rule, not a board workaround): on the real HD63484 an AARC/RARC whose end point E lies outside the circle through CP can never end; one with E on or inside always ended (`docs/design/aarc-hang-test.md`). `CZARC` now moves such an E onto or inside the circle along its ray before sending the command, as cz88gfx 1.7 and czgfx 1.7 do (*Circular arcs* below), and refuses (CF, nothing drawn, CP unchanged) an arc whose E is the centre or would move onto it. E already on or inside is sent as given, so pictures that only used such end points are unchanged. An absolute arc (`OPAARC`) now reads CP back with `CZGCP`, so it waits for the drawing queued before it. Elliptical arcs are unchanged |

### Circular arcs

For `OPAARC`/`OPRARC`, `CZARC` works out r^2 = |CP - C|^2 (CP read back for
an absolute arc; -(dXc,dYc) from a relative one's table) and u,v = E - C.
If u^2 + v^2 > r^2 it halves u and v (toward 0) while u^2 + v^2 > 4r^2, then
walks from E toward C one Bresenham step at a time (the longer axis every
step, the other on the error) until u^2 + v^2 <= r^2, and sends that end
point in place of the table's; the table is never written. The new E is on
or inside the circle, within about a pixel of the ray. An arc whose E is
the centre, or would land on it (radius 0, or radius 1 with E on a
diagonal), is refused. The squares are 32-bit `IMUL` results in DX:AX.
Checked on pascal100 against the reference model cz88gfx 1.7 matched
(400 cases, 308 of them with E outside, up to 10r; AARC and RARC): every
end point sent was the reference's. pascal100 doesn't model the hang, and
1.7 has not run on a real board.

### Double buffering and the window

The same as cz88gfx 1.8's (its REFERENCE has *Double buffering* and *The
window screen*); the routines take this library's registers:

| Routine | Does |
|---|---|
| `CZDBUF` | start: draw on buffer 1 (frame word 80000H), clear it and its overlay; buffer 0 stays on the screen |
| `CZDRWB` | AL = the buffer to draw on (0, else 1), frame and overlay; waits for the ACRTC; CP = 0,0 |
| `CZSHWB` | AL = the buffer to show; waits for the ACRTC, writes SAR1's high word in the picture's last 24 rasters, and returns once the next frame shows it |
| `CZFLIP` | show the buffer drawn on, draw on the other; CP = 0,0 |
| `CZVBL` | wait for the start of the next vertical blanking (RCR polled with `CZRREG`); CF if the raster counter isn't running, as in pascal100: then at once |
| `CZWIN` | DS:SI = six words x, y, w, h, sx, sy: the screen rectangle x,y w x h shows the one at sx,sy of the buffer drawn on (sy < 0: the free rasters below the picture). x, w, sx rounded down to 16; cut to the screen; CF if under 32 x 1 is left, or x, y, w, h or sx < 0 |
| `CZWON` / `CZWOFF` | show / take away the window (DCR 4300H / 4000H), in vertical blanking; `CZWINF` says which |

All clobber AX and DX only. Data: `CZDRB`, `CZSHB` (the buffers drawn on and
shown, 00H or 80H), `CZVB0`, `CZHDS`, `CZVDS` (from the mode descriptor).
`CZRDOT` reads only Y 0 to `CZYMAX`.

Board B (the 8-bit libraries, 2026-12-21) settled two of the open points:
- RCR reads cleanly, 0 to VC−1, RCR 0 being the raster after VSYNC, so
  `CZVB0` is VDS + 1.
- The chip takes a new SAR1 only once a frame, near the frame's start. A
  flip written just after the blanking began showed a frame late, and
  drawing on the "hidden" buffer was seen. So `CZSHWB` writes it in the
  picture's last rasters, then waits for the next frame.

Board B also showed a MODE write (OLSEL, on each flip) moving the ACRTC's
AR, as a Bt453 write does; the 8-bit libraries reset AR after it. That is a
revision A board workaround, so, like the others, cz86gfx doesn't have it.

The window's horizontal rule (HWS/HWW) is still to be measured, and nothing
has run on a 16-bit board.

## Status

Built, and `demo86` draws and reads a pixel back correctly on pascal100.
Not run on a real board. Open: the 8080 libraries keep the opcode after an ACRTC
`IN`/`OUT` on the right side of A1; whether the 8086's prefetch needs the same
is untested. pascal100 models none of the real chip's hangs.
