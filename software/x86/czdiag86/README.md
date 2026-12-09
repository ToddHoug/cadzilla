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

- It works in both ACRTC host-bus modes (SW1-6) and finds which at start
  (`HBPROB` in `HW.A86`, into `HBUS`): a word written to r82 with `OUT DX,AX`
  that reads back with `IN AX,DX` is 16-bit mode; bytes written to r82 and
  r83 that read back are 8-bit mode. The report's second line names it:
  `host interface: 16-bit (word I/O)` or `8-bit (byte I/O)`.
  - 16-bit: all ACRTC register and FIFO traffic is word `OUT DX,AX` /
    `IN AX,DX`.
  - 8-bit: the 8080 czdiag's byte protocol at Base+2 (register: AR = reg,
    high byte; AR = reg+1, low byte; FIFO: high byte then low, RFR polled
    before each byte read).
  - Neither: SW1-6 is at 16-bit but the CPU or CPU board makes no 16-bit I/O
    cycles (an 8088, or no sXTRQ\*), or there is no board. The board answers
    SIXTN\* at Base+2 whatever SW1-6 says, so only the even byte would reach
    the chip. czdiag86 says to set SW1-6 On (8-bit) and stops.
  - The Bt453 and MODE are byte in both.
- Console and keys go through the CP/M-86 BDOS (`INT 224`); the BDOS returns
  with its own `ES`, so the string moves reset it.
- The program runs on its own stack in the data group.
- Delay loops are scaled for an 8 MHz 8086 (`DLSC`) from the 8080's 2 MHz
  timing: retune on a real board.

## How it was ported

czdiag's 8080 source was converted to RASM86 with a one-shot register-map
translator (A=AL, BC=CX, DE=DX, HL=BX, PSW=AX with LAHF/SAHF), then edited by
hand where the 16-bit bus or the CPU matters:

- `HW.A86`: WREG, RREG, PUTW, GETW, GETB and DRAIN test `HBUS`: word
  transfers in 16-bit mode (GETB returns the low byte of a word), bytes in
  8-bit mode.
- `TACR.A86`: the AR auto-increment test (TAUTO) steps by words in 16-bit
  mode, and by bytes (+1 above r80) in 8-bit mode (`TAUTOB`, the 8080 test).
- `TCLK.A86`: CPU type (8086 or 80186+), RCR read as a word or as two bytes,
  and the frame timing loop's cycle count (`CYC86`, or `CYC86B` for the
  8-bit loop `FRLPB`). The CPU clock is assumed 8 MHz.
- `CONIO.A86` / `REPORT.A86`: PMSG and PINFO read their inline string from the
  code segment (`CS:`).

On pascal100 `CZDIAG86 ALL` gives 28 passed, 1 failed: the RCR check, which no
emulator models (the same as czdiag on altairsim). It does so with `host_bus` 8
and 16 on cadzilla86 (8086) and cadzilla286 (80286), and with `host_bus` 8 on
cadzilla88 (8088). cadzilla88 with `host_bus` 16 reports the SW1-6 error and
stops. As RCR doesn't count there, the frame timing (`FRLOOP`/`FRLPB`) never
runs in the emulator: `CYC86B` is a hand count, to check on a real board.
