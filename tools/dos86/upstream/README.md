# tools/dos86/upstream/ — where the x86 toolchain's DRI tools came from

This directory is a local cache, gitignored apart from this README. It holds
the upstream archive that the x86 toolchain's Digital Research tools were
taken from.

The tools are tracked only as extracted, so a fresh clone builds and runs
everything with no download:
- **`tools/dos86/bin/`** holds `DOS86PR2.ZIP`'s files: RASM86 1.4a, LINKCMD
  2.02 and the rest, for DOSBox.
- **`C:` of `tools/pascal100/pristine/CDOS816.DSK`** holds `CPM86PR2.ZIP`'s
  files: RASM86 1.4, LINK86 2.02 and the rest, for Concurrent DOS.

This cache, and this README's record of where each file came from, are for
re-creating or re-checking those. The scripts:
- **`tools/dos86/fetch_upstream.sh`** (re)creates the cache:
  - it downloads `tools86.zip`, from the mirror first, then the original site;
  - it checks it against a pinned SHA-256;
  - it extracts the two zips and their files, each checked against its pin.
  Files already present and right are kept.
- **`tools/dos86/make_bin.sh`** re-creates `bin/` from the cache. On a clean
  checkout it changes nothing.
- **`tools/pascal100/scripts/make_cdos86.py`**, given no zip, re-creates
  `CDOS816.DSK` from the cache's `CPM86PR2.ZIP`
  (`tools/pascal100/README.md`).

## The archive

| File | From | Bytes | SHA-256 |
|---|---|---|---|
| `tools86.zip` | <https://cpm.retropc.se/cpm/download/tools86.zip>, the mirror of <http://www.cpm.z80.de/download/tools86.zip>. On the Unofficial CP/M Web Site's "Digital Research Binary Files" page it is "MISC. UTILITIES: Some more CP/M-86 programmers utilities". Both URLs serve the same bytes | 196276 | `f5331fe96248758fe6ba2eca294a5a4758adeb955d6390cf7d4401f255c9efd3` |

- **Retrieved:** 2026-12-04.
- **The owner's copy** (Onyx_D, `Retro Computing/Software/CPM_86/`) is the
  same file. So are the two zips taken from it earlier, which `bin/` and
  `CDOS816.DSK` were made from.

It holds just two zips. Each is dated 1997-09-25, and each has a `READ.ME`
signed "97/9/24 GS" that calls the tools "newer Version of the following
CP/M-86 Programmer Tools".

| Zip | Bytes | SHA-256 | Its files go to |
|---|---|---|---|
| `DOS86PR2.ZIP` | 103645 | `ab8041de806c0d68bf3ba96fbd95cfc91a6485eff47aa18b85f9a6a33baf72f5` | `tools/dos86/bin/`: the "DOS Cross-Platform Versions" |
| `CPM86PR2.ZIP` | 92733 | `9afc67da8ad55c76f9b9abdfa07add13a345eb4c2cedd0b9007c70fe451bfece` | `C:` of `tools/pascal100/pristine/CDOS816.DSK` |

Each file's version and SHA-256 are listed in `tools/dos86/README.md`
(DOS86PR2) and `tools/pascal100/README.md` (CPM86PR2). The same pins are
in `fetch_upstream.sh`.

## Licence

The tools are Digital Research's, and public domain.
