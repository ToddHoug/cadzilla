# czptest86

The 8086 CP/M-86 port of [`software/z88dk/czptest`](../../z88dk/czptest/) for the
board's 16-bit side (RASM86 + LINK86, run on pascal100's cadzilla86 machine).
Links cz86gfx 1.6 (pinned in `cz86gfx.version`).

```
software/x86/czptest86/build.sh          # builds build/*.CMD onto work/'s A:
A>CZPTST86 [N]
```

See the original's README or source header for what it does; this port keeps
its behaviour and output. What differs on the 16-bit side:

- All ACRTC register and FIFO traffic is word `OUT DX,AX` / `IN AX,DX`; the
  Bt453 and MODE stay byte.
- Console and keys go through the CP/M-86 BDOS (`INT 224`); the BDOS returns
  with its own `ES`, so the string moves reset it.
- The program runs on its own stack in the data group.
- Delay loops are scaled for an 8 MHz 8086 (`DLSC`) from the 8080's 2 MHz
  timing: retune on a real board.

On pascal100 it prints `PAINT . 00`, `FLOOD . 00`, `ELPS . 00`, `EARC . C`,
`BOX . 830,550 9F 9F FF 9F 00` and `CAP ... . 000 .` for all five, as
documented in its header. pascal100 models none of the real chip's hangs, so
the real board is the test.
