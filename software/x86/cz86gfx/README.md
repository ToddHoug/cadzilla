# cz86gfx — the x86 graphics library

czgfx ported to the 8086 for DRI's RASM86 + LINK86, for programs on the board's
16-bit side (CP/M-86 on pascal100). It is independent of czgfx and cz88gfx (no
shared files), keeps czgfx's routine names, and tracks its versions (`CZ86VER`
in `src/CZ86GFX.INC`, now 1.6).

## Differences from czgfx

- **No macros.** RASM86 has none, so there are no `G...` wrappers: call the
  routines (`CALL CZLINE`). `CZ86GFX.INC` holds equates only.
- **Registers.** X in BX, Y in CX, colour and command bytes in AL, a 16-bit
  value in AX, a table at DS:SI. Routines preserve BX, CX, SI, DI, BP unless
  their entry says otherwise; AX, DX and the flags are clobbered. Palette:
  `CZPALS` takes AL = index, BL/BH/CL = R/G/B.
- **16-bit bus.** All port access is in `CZPORT.A86`. ACRTC registers and the
  FIFO take one word `OUT DX,AX`; reads are one `IN AX,DX`. Ports 70H, 71H and
  74H-77H stay byte. For `host_bus = "8"`, swap that one module.
- **Data lives in the data group.** Fonts, mode descriptors (`CZM640`,
  `CZM800`, `CZM1K`) and point tables are DS offsets.
- **No revision A workarounds.** czgfx 1.6's AR reset after Bt453 address
  writes is not here. The chip's own workarounds are (WPTN in words, the ELPS
  limit, PAINT seed draining, stop-mode aborts, the timing tables).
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
```

and `LINK86 PROG,CZ86GFX.L86[S]` in the `.SUB`. Pin the library in
`software/x86/<project>/cz86gfx.version` (`1.6` or `dev`). `software/x86/demo86`
is a complete example.

## Modules

`CZPORT` (ports), `CZCORE` (commands, stop modes, abort), `CZINIT` (modes,
clear), `CZPAL`, `CZDRAW`, `CZPOLY`, `CZCURV`, `CZFILL` (PAINT, copy),
`CZMODE` (drawing mode, area, CP and pixel read-back), `CZPAT`, `CZOVL`
(overlay), `CZTXT`/`CZTXL` (text), `CZFNT8`/`CZFN11` (fonts, written by
`tools/mkfont.py`). `CZ86CHK` references every entry point.

## Building and releasing

```bash
software/x86/cz86gfx/build.sh           # DOSBox: build/CZ86GFX.L86, and links CZ86CHK
software/x86/cz86gfx/tools/release.sh   # snapshot into releases/<ver>/ (read-only)
```

Release 1.6 is in `releases/1.6/` (`CZ86GFX.L86`, `CZ86GFX.INC`). It is never edited: raise `CZ86VER` for the next one.

## Status

Built, and `demo86` draws and reads a pixel back correctly on pascal100.
Not run on a real board. Open: the 8080 libraries keep the opcode after an ACRTC
`IN`/`OUT` on the right side of A1; whether the 8086's prefetch needs the same
is untested. pascal100 models none of the real chip's hangs.
