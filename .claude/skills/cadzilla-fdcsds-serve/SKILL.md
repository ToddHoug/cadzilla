---
name: cadzilla-fdcsds-serve
description: Mounts a CP/M disk image on a locally run FDC+ serial disk server (the `fdcsds` command, on /dev/ttyUSB1 at 460800 baud) so the real Altair 8800c can boot from it -- by default a copy of a demo machine's disk (demodisk/8080/CZ8080.DSK), or a project's work/ disk, or any 8MB/330K/75K image. Use this whenever the user wants to boot, run or test something on the real Altair from a local disk image, mount or remount a disk for the FDC+, refresh the Altair's disk after a rebuild, or start/stop/check the local fdcsds server. It replaces the old routine of copying the image to an fdcsds server on another machine.
---

# Serving a disk to the real Altair with fdcsds

`fdcsds` (`/usr/local/bin/fdcsds`, FDC+ Serial Drive Server v1.2) is a
curses program: it needs a real terminal and shows live drive status. Run it
in a Terminal panel tab (`run_in_terminal`), never with Bash. It stays running
until stopped. The Altair's FDC+ serial data port is on `/dev/ttyUSB1`; its
console is on `/dev/ttyUSB0` (the serial MCP).

Required switches: `-v -b 460800 -p <tty> -0 <image>`. Optional: `-1/-2/-3
<image>` for more drives, `-r <n>` read-only on drive n. Image sizes: 330K
8-inch, 75K minidisk, 8MB.

**Which drive takes which size:**
- **8MB disks** mount only as drives A: and B: (`-0`, `-1`).
- **If A: is 8MB**, B: may only be 8MB as well.
- **C: and D:** (`-2`, `-3`) take only 330K images.

So an 8MB data disk goes on B:, never C: or D:. `pristine/GSX80.DSK`
boots CP/M 2.2 (62K), so it can also be A: on its own. altairsim's CP/M has the same limit: an 8MB image mounted as C:
reads wrong (`tools/altairsim/REFERENCE.md`, "GSX graphics").

## Procedure

1. **Confirm with the owner** that the Altair is connected and which board is
   in (CLAUDE.md, real-board sessions). Check `pgrep -a fdcsds`; only one
   server may own the port. Stop an old one with `stop_terminal_tab`.
2. **Choose the image and serve a copy.** The server writes to the image
   whenever CP/M writes, so never mount a master (`demodisk/8080/CZ8080.DSK`,
   a project's `work/` disk, a release `.DSK`). Copy it first:

   ```bash
   cp demodisk/8080/CZ8080.DSK demodisk/8080/ALTAIR.DSK
   ```

   The copy is a temporary file, always named `ALTAIR.DSK`, in the directory
   of the image it was copied from (`demodisk/8080/`, `demodisk/gsx80/`, a
   project's `work/`), never in `demodisk/` itself. **If one is already
   there**, an earlier session left it. Don't pick another name:
   - check that no `fdcsds` is serving it;
   - look for files on it that the image it was copied from doesn't have, or
     that were changed on the Altair. A difference that only comes from a
     rebuild of the image is not one;
   - if there are none, overwrite it. If there are, ask the owner first.

   `demodisk/` is gitignored. Make the image first with
   `tools/demodisk.py` (skill `cadzilla-demo-disk`) if it is missing or old.
   For GSX programs (the ddcz drivers, DR Graph, GSXTEST, cgsxdemo), serve a
   copy of `demodisk/gsx80/CZGSX80.DSK` instead, made by `tools/gsxdemodisk.py`.
   Each demo machine's `README.md` gives the same steps for its disk.
   A project's `work/CPM22SYS.DSK` also boots, if it is built.
3. **Start it** in a Terminal tab (title `fdcsds`, cwd the repo root):

   ```bash
   fdcsds -v -b 460800 -p /dev/ttyUSB1 -0 demodisk/8080/ALTAIR.DSK
   ```

4. **Check** with `read_terminal` on that tab: the header shows
   `PORT: ttyUSB1  BAUD RATE: 460800`, Disk 0 shows the image and
   `Disk Enable *`. Once the Altair boots, the COMMAND field cycles through
   STAT/READ/WRITE and the track number moves.
5. **Boot the Altair** (owner, or via the serial MCP: confirm first, paced
   keystrokes). Watch the console for the CP/M banner; a banner is not a pass
   for a drawing program, so ask the owner what the screen showed
   (memory `board-run-pass-needs-screen`).

## Port assignment can swap

The two USB serial adapters are named `ttyUSB0`/`ttyUSB1` in the order the
laptop sees them plugged in, so after a replug or reboot they may be swapped.
Never assume; check before starting the server or opening the console:

```bash
ls -l /dev/serial/by-id/
```

Each FTDI adapter has a fixed serial number in its by-id name. As of
2026-11-16:

| Role | Device | by-id name |
|---|---|---|
| Console (serial MCP, 9600 8N1) | ttyUSB0 | `usb-FTDI_USB_Serial_Converter_FTEQZ11O-if00-port0` |
| FDC+ serial data (`fdcsds`) | ttyUSB1 | `usb-FTDI_USB_Serial_Converter_FTE0RHQJ-if00-port0` |

Prefer the by-id path for `-p` (`-p /dev/serial/by-id/usb-FTDI_..._FTE0RHQJ-if00-port0`);
if `fdcsds` rejects it, resolve it with `readlink -f` and pass the ttyUSB
name. A server shown with no STAT traffic, or console output that is binary
garbage, usually means the ports are swapped. If the table is wrong after an
adapter is replaced, tell the owner and update it.

## Notes and traps

- **Remounting:** the server reads the image file as it goes, so to change
  disks stop it (`stop_terminal_tab`, or `Q` in the tab), copy the new image,
  and start it again, then reboot the Altair. A local rebuild of a `work/`
  disk reaches the Altair only by this copy-and-restart.
- **Never run it while altairsim has the same image mounted**; both would
  write it.
- **The Altair is an 8080.** Z80 builds (cgfxdemo) fail on
  it, so serve the 8080 demo machine's disk (`demodisk/8080/CZ8080.DSK`, which
  leaves it off), not the Z80 one (memory `real-altair-is-8080`).
- Copy the image back (`cp demodisk/8080/ALTAIR.DSK ...`) only if files written
  on the Altair are wanted.
- A hang shows as the server's track/command freezing with no console output
  (~45 s); tell the owner at once. After a hang, stop and reboot without a bus
  reset.
- `-h` prints usage but still opens the curses screen; use it only in a
  Terminal tab.
- **When finished**, stop the server with `stop_terminal_tab` (close the tab),
  then delete the `ALTAIR.DSK` it served. If files were saved on it from the
  Altair, ask the owner what to keep first. Do this in the same session: a
  copy left behind is what makes the next session invent another name.
