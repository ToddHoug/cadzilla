# tools/altairsim/upstream/ — where pristine's third-party software came from

This directory is a local cache, gitignored apart from this README. It holds
the upstream archives and disk images that the third-party software on two
tracked disk images was taken from:
- `tools/altairsim/pristine/CPM22SYS.DSK`: the DRI RMAC/LINK tools and
  Microsoft MACRO-80;
- `tools/altairsim/pristine/GSX80.DSK`: the GSX-80 software.

The software is tracked only on those disk images, so a fresh clone builds
and runs everything with no download. This cache, and this README's record
of where each file came from, are for re-creating or re-checking the disks.

`tools/altairsim/scripts/fetch_upstream.sh` recreates the cache:
- it downloads each file;
- it checks each one against the SHA-256s below and fails on any mismatch;
- it extracts the tools, uppercased, into `DRI/` (RMAC/LINK), `MSFT/`
  (MACRO-80) and the GSX directories below.

Re-running it is cheap: files that are already present and correct are
kept.

## Files

| File | From | SHA-256 |
|---|---|---|
| `yazecpm3.zip` | <https://cpm.retropc.se/cpm/download/yazecpm3.zip>: YAZE-AG's CP/M 3 set, on the mirror of www.cpm.z80.de (the "Unofficial CP/M Web Site"), whose own certificate is self-signed | `0aca05ba29c7d7df3ca108fcd0809fb80d1bde1a28cf3695f968d1ef0887ecd4` |
| `Z80PACK-CPM3-2.DSK` | z80pack's `cpmsim/disks/library/cpm3-2.dsk` at commit `2ab004f8e578` (<https://github.com/udo-munk/z80pack>): CP/M 3 disk 2, an 8" IBM 3740 image (`cpmls -f ibm-3740`). Kept for reference only | `45164c4403d70fc2fd17e3184386014e35f61107a2fbf591cd106d3a5234f33e` |

Both were retrieved on 2026-10-08.

## DRI RMAC/LINK package (on the pristine disk since 2026-10-08)

All four tools come from `yazecpm3.zip` (`yaze-cpm3/*.com`):

| Tool | Version | Size | SHA-256 |
|---|---|---|---|
| `RMAC.COM` | RMAC 1.1 (patched; see below) | 13568 | `d3132c8e356d0c8e71b53757445e7ef89e55dfda9dbda11c48cf7ede6c2c40f3` |
| `LINK.COM` | LINK-80 1.31 | 15744 | `714115910168df0900a41698551d518c921fe8329dae78378756f2445a4dc175` |
| `LIB.COM` | LIB 1.1 | 7168 | `2a7d7214b675396abaabc42b653d14bb07be409d9639a2e890ed08b9ad3edac5` |
| `XREF.COM` | XREF 1.3 | 15488 | `75bb1b8cb9aa6474583b02befe6d31fb476c11109ee034a34f8eb737e13ced7a` |

`LINK.COM` is byte-identical on the z80pack disk. That disk has no
`LIB.COM` or `XREF.COM`.

**The two RMACs differ.** The z80pack disk's `RMAC.COM`
(`c83f1cac01c5c1ca1af6c61a3fd156c8a49a46f290bd1a9f176c36946bb0435a`) is the
unpatched release. The YAZE copy, the one used here, differs in 38 bytes:
- At 08DDH, `CPI 40H / CNZ 15E7H` becomes `ANI 0FCH / CALL 0128H`, and a
  jump near 08FBH is redirected to 012EH.
- New code sits in the formerly zeroed bytes at 0128H. It does
  `CPI 40H / CNZ 15E7H / RET`, then
  `LDA 350AH / ANI 3 / ORI 40H / CALL 2516H / JMP 1002H`.

  So the patch masks off two low bits before the 40H test, and adds a
  path that merges a 2-bit value from 350AH into an item type. That looks
  like a DRI fix to how RMAC classifies relocatable items. Its origin is
  not documented.
- The serial-number field (01A2H) is filled in as `654321`.
- A few trailing bytes that look like uninitialized buffer space also
  differ.

`MAC.COM` also differs between the two sets (10 bytes, including the
serial field). It is not taken from here, because the pristine disk
already has its own `MAC.COM`.

## Microsoft MACRO-80 (on the pristine disk since 2026-09-24)

| File | From | Bytes | SHA-256 |
|---|---|---|---|
| `MASM-80.ZIP` | <http://www.retroarchive.org/cpm/lang/MASM-80.ZIP>, on retroarchive.org's "CP/M Programming Languages and Tools" page ("Microsoft M80 package, straight from the 8 inch distribution"). The same file is at <https://www.cantrell.org.uk/mirrors/cpm/commercial-software/programming/MASM-80.ZIP> and <http://cpmarchives.classiccmp.org/cpm/mirrors/www.retroarchive.org/cpm/lang/MASM-80.ZIP>; `fetch_upstream.sh` tries them in that order | 27421 | `1069e78d84f95d62ee743ba5c5d070ac6954be4ad4c7423249bc467ef2906897` |

Retrieved 2026-12-04. The project first took LIB80 and CREF80 from a
`MASM-80.ZIP` on 2026-09-24 (`REFERENCE.md`, "The M80/L80 toolchain"), but
that copy's URL wasn't recorded. This one's four tools are byte-identical to
the copies on `CPM22SYS.DSK`. They were checked against files `W`'d off a
copy of the disk.

Extracted into `MSFT/`:

| Tool | Version | Size | SHA-256 |
|---|---|---|---|
| `M80.COM` | MACRO-80 3.44 | 20096 | `8729b411cb76a0d3bddf84926a2d4245838d39de0bf85e7ca48c4a2d8ba8c663` |
| `L80.COM` | LINK-80 3.44 | 10752 | `7407f61e7788660550ea0a12ba44794f9786235c0a58aafb6d6c4bc3329d2831` |
| `LIB80.COM` | LIB-80 | 4736 | `28f5af4a73e5317af265abde3d58658df13090bd28a59dafeb5a061f4623aaba` |
| `CREF80.COM` | CREF-80 | 3968 | `2e616ed60957d3179aca7a1acf0dfcf9e11cc4fbcddb7aacb216cdd8eff72218` |

The zip also holds `TEN.MAC`, a sample source, which was never on the disk
and is left in the zip.

M80 and L80 were on the pristine disk before LIB80 and CREF80 came. The
owner's s100computers.com "Assembler Collection" copy, `Microsoft M80 &
L80.zip` (`l80.com`, `m80.com`), holds the same two files.

## The GSX disk, pristine/GSX80.DSK (since 2026-12-04)

These files are on `tools/altairsim/pristine/GSX80.DSK`, an 8MB CP/M disk
that boots CP/M 2.2 (62K). `tools/altairsim/scripts/make_gsxdisk.py` makes
it:
1. It runs `fetch_upstream.sh`.
2. It `R`s every file onto a copy of `EMPTY.DSK`, in two user areas:
   - **user 0:** `GSX/` and `DRGRAPH/`, plus a `README.TXT` listing them;
   - **user 1:** `DRDRAW/`, so that its `GSX.SYS` (1.1) can sit beside 1.0's.
3. It `W`s every file back and compares it.
4. It copies the two system tracks (boot loader, CCP, BDOS, BIOS) from the
   pristine `CPM22SYS.DSK`, as SYSGEN would (since 2026-12-04).

The same inputs give the same image, SHA-256
`473a70829752b3b25c0756eb90257de910a46ba2dd0c06cd9391f192c1967910`.

How the disk is used:
- **ddcz:** `tools/build.sh` copies user 0 onto the driver project's `work/`
  `A:` (`install_gsx.py`).
- **The demo disk:** `tools/demodisk.py` takes the runtime from it.

| File | From | SHA-256 |
|---|---|---|
| `gsx80-1.0.tgz` | <https://www.icl1900.co.uk/unix4fun/z80pack/ftp/gsx80-1.0.tgz>, Udo Munk's z80pack: GSX-80 1.0 on a CP/M 2.2 disk, with his xterm Tektronix driver | `4d928ff9873d9f3d79209fcfded321fc7dc80de0a0c0ab4b8fd9453b057f4e3d` |
| `GSX80-1.0.DSK` | the disk image in that archive (`disks/library/gsx80-1.0.dsk`), an 8" IBM 3740 image | (extracted) |
| `gsxtest.zip` | <https://seasip.info/Cpm/software/GSXTEST.ZIP>: John Elliott's GSXTEST 2, a GSX driver test program, built with RMAC + LINK-80 | `012c9f154a62c30d6e7e65c6c6c3c6ab716f9fa3564110a0e574ed586e4e9760` |

| `drgraph.tgz` | <https://www.icl1900.co.uk/unix4fun/z80pack/ftp/drgraph.tgz>, z80pack: DRI's DR Graph 1.0 (19 May 83), a GSX chart program, on a CP/M disk | `17c84b5b5c38d20f95ee2b2e8cbc1d54d09cc8aecf7b2f39635d2a9014c43627` |
| `DRGRAPH.DSK` | the disk image in that archive (`disks/library/drgraph.dsk`), an 8" IBM 3740 image | `be6b6056b4f39b81566a0f828790b11f6713583ac4832a63ef71f17b5b989595` |

| `drdraw.tgz` | <https://www.icl1900.co.uk/unix4fun/z80pack/ftp/drdraw.tgz>, z80pack: DRI's DR Draw, a GSX drawing program, on a CP/M disk. It needs **CP/M Plus, a Z80 and about 61K of TPA**, so it doesn't run here yet (`software/rmac/ddcz/README.md`) | `68f7960e43343437c7be27dfd9ffa459b019cba3e260a616648e630542a2f345` |
| `DRDRAW.DSK` | the disk image in that archive (`disks/library/drdraw.dsk`) | `5a0553599c8ec2e04d92837a01e73988acb4cbe06725518f9f38d97234d250de` |

All six were retrieved on 2026-10-08.
- `DRGRAPH/` holds DR Graph's files, uppercased: `GRAPH.COM`, its overlays,
  `GRAPHY.MNU`, `GRAPHZ.TBL` and the sample charts (`SAMPLE1`, ...: no file
  type, so `R` them one by one). Its own `GSX.SYS` (GSX-80 1.1), `ASSIGN.SYS`
  and drivers are left out. DR Graph is run with GSX-80 1.0 from `GSX/`.
- `DRDRAW/` holds DR Draw's files the same way, without its `ASSIGN.SYS` and
  `DDXTEK.PRL`. It keeps its `GSX.SYS`: "GSX-80 1.1 01 Oct 83", SHA-256
  `07ea53b6db5aac4938d845c050ae0cf3d63d6eb04023e69aef44cf6ed0bf68fd`.
  DR Draw's GSX loader is 1.1's, so use this one with it.

John Elliott updates GSXTEST from time to time. A new upload fails its pin.
To take it:
1. check what changed;
2. move the pins in `fetch_upstream.sh`;
3. re-create the disk with `make_gsxdisk.py`;
4. record the new image's SHA-256 above.

Extracted into `GSX/`:
- **From the GSX disk:**
  - `GSX.SYS`: "GSX-80 1.0 15 Nov 82", the GDOS;
  - `GENGRAF.COM`, which attaches the GSX loader to a program;
  - `DEMOGRAF.COM`, a GENGRAF'd CBASIC demo;
  - `DDXTEK.FOR` and `XTEK.MAC`, Munk's driver source: a FORTRAN-80 body
    and an RMAC entry module. It is the reference for the CP/M-80 driver
    entry convention.
- **From gsxtest.zip:**
  - `GSXTEST.COM`, already GENGRAF'd;
  - its RMAC source `GSXTEST.ASM` and `SINES.ASM`;
  - its documentation `GSXTEST.TXT` (what each test screen should look
    like);
  - its licence, `GSXTEST.LIC`.

**Licences.**
- **GSX-80** (`GSX.SYS`, `GENGRAF.COM`), **DEMOGRAF**, **DR Graph** and
  **DR Draw** are Digital Research's, and public domain.
- **Munk's driver source** says "All Rights Granted".
- **GSXTEST** is under the zlib licence (`GSXTEST.LIC`).

## Licence

Microsoft MACRO-80 (M80, L80, LIB80, CREF80) is public domain.

The Digital Research software here is public domain:
- RMAC, LINK, LIB and XREF, from the CP/M 3 (CP/M Plus) distribution;
- GSX-80 1.0 and 1.1, DEMOGRAF, DR Graph and DR Draw.

The other licences are listed under each section above.
