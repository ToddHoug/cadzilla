# czdiag86

The 8086 CP/M-86 port of [`software/z88dk/czdiag`](../../z88dk/czdiag/) for the
board's 16-bit side (RASM86 + LINK86, run on pascal100's cadzilla86 machine).
Standalone: it links no graphics library, like czdiag, so a library bug can't hide a hardware fault.

```
software/x86/czdiag86/build.sh          # builds build/*.CMD onto work/'s A:
A>CZDIAG86 [ALL] [DAC MODE ACRTC FIFO CLOCK FRAME OVL] [FULL] [GO] [MHZ=n] [RES=640|800|1024]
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

## How it was ported

czdiag's 8080 source was converted to RASM86 with a one-shot register-map
translator (A=AL, BC=CX, DE=DX, HL=BX, PSW=AX with LAHF/SAHF), then edited by
hand where the 16-bit bus or the CPU matters:

- `HW.A86`: WREG, RREG, PUTW, GETW, GETB and DRAIN use word transfers (GETB
  returns the low byte of a word).
- `TACR.A86`: the AR auto-increment test (TAUTO) steps by words.
- `TCLK.A86`: CPU type (8086 or 80186+), RCR read as a word, and the frame
  timing loop's cycle count (`CYC86`). The CPU clock is assumed 8 MHz.
- `CONIO.A86` / `REPORT.A86`: PMSG and PINFO read their inline string from the
  code segment (`CS:`).

On pascal100 `CZDIAG86 ALL` gives 28 passed, 1 failed: the RCR check, which no
emulator models (the same as czdiag on altairsim).
