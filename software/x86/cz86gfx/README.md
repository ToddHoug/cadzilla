# cz86gfx — the x86 graphics library

czgfx ported to the 8086 for DRI's RASM86 + LINK86, for programs on the board's
16-bit side (CP/M-86 on pascal100). It is independent of czgfx and cz88gfx (no
shared files), keeps czgfx's routine names, and tracks its versions (`CZ86VER`
in `src/CZ86GFX.INC`, now 1.7).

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
```

and `LINK86 PROG,CZ86GFX.L86[S]` in the `.SUB`. Pin the library in
`software/x86/<project>/cz86gfx.version` (`1.7` or `dev`). `software/x86/demo86`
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

Each release is in `releases/<ver>/` (`CZ86GFX.L86`, `CZ86GFX.INC`). It is never edited: raise `CZ86VER` for the next one.

## Releases

| Version | Changes |
|---|---|
| 1.6 | the first release: czgfx 1.6's routines for the 8086, without its revision A board workarounds |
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

## Status

Built, and `demo86` draws and reads a pixel back correctly on pascal100.
Not run on a real board. Open: the 8080 libraries keep the opcode after an ACRTC
`IN`/`OUT` on the right side of A1; whether the 8086's prefetch needs the same
is untested. pascal100 models none of the real chip's hangs.
