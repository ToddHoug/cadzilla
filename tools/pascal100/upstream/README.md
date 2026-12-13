# tools/pascal100/upstream/: where the GSX-86 disks' software came from

This directory is a local cache, gitignored apart from this README. It holds
the archives that the third-party software on two tracked disk images was
taken from:
- `tools/pascal100/pristine/GSX86.DSK`: GSX-86 1.3's `GRAPHICS.CMD`, GSXTEST 2,
  DR Graph and DR Draw for CP/M-86;
- `tools/pascal100/pristine/GSX86TST.DSK`: DRI's GSX-86 test suite.

The software is tracked only on those disks, so a fresh clone runs GSX-86
programs with no download. This cache, and this README's record of where each
file came from, are for re-creating or re-checking the disks
(`tools/pascal100/scripts/make_gsx86disk.py`).

`tools/pascal100/scripts/fetch_upstream.sh [--from DIR]` fills the cache:
- **Archives:** each is downloaded, or with `--from` copied from a local
  collection. Each is checked against its pinned SHA-256.
- **Files:** each file the disks take is extracted into `GSX86/` or
  `GSX86TST/` and checked against its own pin.
- **Stray files:** any file in those two directories that isn't on the list is
  an error.

The winworldpc.com archives have no stable download URL, so they come only
with `--from`. They are the owner's collection, laid out as
`GSX-86/`, `GSX-86-V1.3/`, `DR_Graph/` and `DR_Draw/`.

## Archives

All were checked on 2026-12-12. Each local copy is the same size as the file
on its source site (HEAD requests).

| Cache name | Source | SHA-256 |
|---|---|---|
| `gsx8613b.zip` | <http://www.cpm.z80.de/download/gsx8613b.zip>, "GSX-86 v1.3 BINARY" on the Unofficial CP/M Web Site's binary page | `6409f775a3a2fae99062f10f4eb9e507eee44c4e1378ca52364aa943a8cb5ecb` |
| `gsx-tst.zip` | <http://www.cpm.z80.de/download/gsx-tst.zip>, "GSX TEST suite" | `617c585a2f765d31046824e013836e587452fd13c45bfa86374fcd33c911252b` |
| `test_v1.zip` | <http://www.cpm.z80.de/download/test_v1.zip>, "Test Suite Vol 1", disk 12 of 14 of the 17-disk GSX-86 1.3 set | `91ef0dad635a0df0dd12e407b0c4ca65056b2d54649595a3e31c2c3afa74ae7b` |
| `screen.zip` | <http://www.cpm.z80.de/download/screen.zip>, "Screen Driver Documentation", disk 7 of 14 | `4e1bc36820849d800971a8790508c5fc6e6ccf61265ed389b866307bf3f1cc83` |
| `gsxtest.zip` | <https://seasip.info/Cpm/software/GSXTEST.ZIP>, John Elliott's GSXTEST 2 (2026-04-29). The same file as `tools/altairsim/upstream/gsxtest.zip`, so the GSX-80 and GSX-86 runs use the same test version | `012c9f154a62c30d6e7e65c6c6c3c6ab716f9fa3564110a0e574ed586e4e9760` |
| `drgraph-ti.7z` | <https://winworldpc.com/product/dr-graph/1x>, "DR-Graph 1.0 [TI Professional Computer] (5.25-320K)". `Files/disk02/` is the CP/M-86 disk | `131158effdf461d87681b594dd6c3c0ee4f9a3023ca4bf907d10287f8d703ce4` |
| `drdraw-ncr.7z` | <https://winworldpc.com/product/dr-draw/1x>, "DR-Draw for CPM-86 [NCR Decision Mate V] (5.25-320k)". `Files/drdraw.zip` holds the files. Its IBM-configured zip has the same program files, differing only in drivers and `ASSIGN.SYS` | `0cfd8a7614f9758a4357701fa64ea008aa55a7bbabe5f62cc03ec63a9143ce17` |

retroarchive.org mirrors the Unofficial CP/M Web Site
(`/cpm/archive/unofficial/`). It refused HTTPS on 2026-12-12, and plain HTTP
works. The owner's `GSX-86/ReadMe` names seasip.info as the source of that
whole folder, but `gsx8612b.zip`, `gsx8613b.zip` and `gsx-tst.zip` are the
Unofficial CP/M Web Site's.

The files taken from each archive, with their SHA-256s, are listed in
`fetch_upstream.sh`.

## What is wrong with some of them

- **The 1.3 set's Test Suite Vol 2 (`test_v2.zip`, disk 13) is damaged.**
  - Its `TEST2.SUB` is 256 bytes of 8086 code.
  - It has none of the SCRN11-29, SCRNX0 and SCRNX1 programs that `GSXTESTS.SUB`
    runs.
  - `GSX86TST.DSK` therefore takes those, and a good `TEST2.SUB`, from
    `gsx-tst.zip`.
  - That zip is a different build of the same suite: its SCRN01-10 differ
    from the 1.3 set's, which the disk uses.
- **The 1.3 set's Test Suite Vol 3 (`test_v3.zip`, disk 14,
  <http://www.cpm.z80.de/download/test_v3.zip>) is damaged as well.**
  - Every file in it is scrambled: `READ.ME`, `TEST3.SUB` and `RUBAND.DOC`
    are binary junk, and there is a zero-length `########.###`.
  - TESTGIOS and MODETEST start with zeros and RUBAND with code from the
    middle of a program, so none has a CMD header. They are the same sizes
    as `gsx-tst.zip`'s.
  - Through RUN-86 1.1 on CP/M-86 1.1 they stop with `Bdos Err On F:
    Select`. Through DR Graph's RUN-86 1.0 they print their own code as text.
  - So TESTGIOS, MODETEST, RUBAND and RUBAND.DOC come from `gsx-tst.zip`
    too, and `fetch_upstream.sh` no longer fetches `test_v3.zip`. Its
    SHA-256 was
    `f2ba7c8a2f7869b4690b9feef03925d7ba0f1dc8539aee6b05d07b090b314f66`.
  - `gsx-tst.zip` also has SCRN20A, SCRN20B and SCRN21-23, which no 1.3
    disk has. `GSXTESTS.SUB` doesn't run them; its `TEST3.SUB` does. They
    are not on `GSX86TST.DSK`: with them the suite needs 656K, and the
    disk holds 596K.
  - `gsx-tst.zip` also holds GSX-86 1.2's `GRAPHICS.CMD` and a third-party
    `MPBBC284.SYS`. Neither is used.
- **The 1.3 binaries come in serialized copies.** `GRAPHICS.CMD`, `GINSTALL.CMD`
  and three `DC3*.SYS` printer drivers from Master A/B (`master1.zip`,
  `master2.zip`) differ from `gsx8613b.zip`'s in 3 bytes only: the serial number
  `188` against `000`. DR Graph TI's `GRAPHICS.CMD` has a third serial. The disk
  takes `gsx8613b.zip`'s unserialized copy.
- **The page's sizes are slightly off.** It lists Epson Vol 1 as 58K and Vol 2
  as 81K, but the files are 81,953 and 58,065 bytes. Master B is listed as 37K
  and is 34,789 bytes. These are cosmetic.

## Licence

- Digital Research's software (GSX-86, DR Graph, DR Draw and the test suite)
  is treated as public domain here, as on `GSX80.DSK` and `CPM22SYS.DSK`
  (`LICENSE`).
- The GDOS source in the same collection (not used on the disks) still carries
  its 1984 "proprietary" notice.
- GSXTEST is under the zlib licence. Its text is on the disk as `GSXTEST.LIC`.
