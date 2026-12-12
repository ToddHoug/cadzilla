# tools/dos86: DRI's x86 tools for DOS, run on the host in DOSBox

The x86 toolchain's default build host, **dos**, builds CP/M-86 programs for
the CADzilla's 16-bit side on the host. It is the x86 counterpart of the
z88dk flow. DRI's
DOS-hosted RASM86 and LINKCMD run in DOSBox with no window, and they write a
`.CMD`. `p100session.py build` then only `R`s that `.CMD` onto the
pascal100 cadzilla86 machine's `A:`, where it runs under CP/M-86 1.1
(`tools/pascal100/README.md`).

The other build host, **cdos** (`build.sh --host cdos`), runs the CP/M-86
versions of the same tools inside Concurrent DOS 8-16 on pascal100. Both build
byte-identical `.CMD`s from the same `src/<NAME>.SUB`; `build.sh --verify`
builds both and checks it.

Skill: `cadzilla-build-x86`.

## Layout

```
tools/dos86/
  bin/          DRI's DOS tools, as shipped in DOS86PR2.ZIP (read-only, tracked)
  upstream/     gitignored cache of tools86.zip; README.md (tracked) is its provenance
  fetch_upstream.sh  fills upstream/ from tools86.zip, checking every pin
  make_bin.sh   re-creates bin/ from upstream/ (a clone never needs to)
  dosrun.py     run DOS command lines in DOSBox, headless; prints their output
  dosbuild.py   build one x86 project: src/<NAME>.SUB's lines -> build/<NAME>.CMD
```

## The tools (`bin/`)

These are from `DOS86PR2.ZIP` (1997-09-24, "newer versions of the CP/M-86
programmer tools, DOS cross-platform versions"). The `READ.ME` is the zip's own.

| File | Tool | Version | SHA-256 |
|---|---|---|---|
| `RASM86.EXE` | relocating assembler | 1.4a (12-Mar-87) | `6e389c46234d7a085f1a0cb60605a6be9158ed385c60319b75a982adf2fcb382` |
| `LINKCMD.EXE` | linker: writes a CP/M-86 `.CMD` | 2.02 | `b82033961f1329921aa1bfe3362ff724c20c588ba13972549bb5b5a68f9941c6` |
| `LINKEXE.EXE` | linker: writes a DOS `.EXE` | 2.02 | `419ce77a1e0ab58d18da1a612165b195ad549894718c4301eb5a6cb9e3f19641` |
| `LIB86.EXE` | librarian | 1.3 | `56c9045111ebe5f970ef984e71f6242f568a4e8cf6a54f4c51c64632d2e407a5` |
| `XREF86.EXE` | cross-reference | 1.1 | `9c24ece869e94047547e4b11a81f97fcb99a472389f97cbdb0c6de324e26eec5` |
| `SID86.EXE` | DR debugger (DOS) | 3.0 | `0cf01a97970a67cd99d106dd0c730bca36cb103712e42469c496c8f485a9e450` |
| `INDEXER.EXE` | Pascal MT+86 indexer | 3.0 | `abeaf7de9cf0c5fe3c471fc551c3144b6aa8bc1bcdb4fe52418cc276448b3cad` |
| `READ.ME` | the zip's note | | `8b6be396b72c8e2aa69adeb59ee4293c6912b9de9560a47098a180d860e9eded` |

The zip's own SHA-256 is
`ab8041de806c0d68bf3ba96fbd95cfc91a6485eff47aa18b85f9a6a33baf72f5`.

**Where the zip came from.**
- **Source:** it is inside `tools86.zip`, "MISC. UTILITIES" on the Unofficial
  CP/M Web Site: <http://www.cpm.z80.de/download/tools86.zip>, mirrored at
  <https://cpm.retropc.se/cpm/download/tools86.zip>. `CPM86PR2.ZIP`, the
  CP/M-86 versions, is beside it.
- **Provenance:** `upstream/README.md` records the hashes and dates.
- **In the repo:** neither zip is tracked; `bin/` holds this one's files,
  byte for byte.
- **Re-making `bin/`:** `fetch_upstream.sh` downloads `tools86.zip` into the
  gitignored `upstream/` and checks every file against its pin.
  `make_bin.sh` (which runs it) then re-creates `bin/` from the cache. On a
  clean checkout it changes nothing.
- **Licence:** public domain (Digital Research).

- `LINKEXE` writes a DOS `.EXE`, and the cadzilla86 machine can't run one. It is
  kept because it came in the zip.
- `SID86` debugs DOS programs, so it is no use for a `.CMD`. Debug a `.CMD`
  with `DDT86` on the cadzilla86 machine.

The tools are Digital Research's, and public domain, as the CP/M
tools on the `.DSK` images are (`LICENSE`).

## Running them: `dosrun.py`

```bash
tools/dos86/dosrun.py <dir> "RASM86 FOO" "LINKCMD FOO"
```

- `<dir>` becomes `C:` and the current drive. `bin/` is `D:` and on the
  PATH.
- Each command's output goes into `<dir>/DOSRUN.OUT` under a
  `===== <command>` header, and the script prints that file.
- DOSBox runs with SDL's dummy video and audio drivers, from a generated
  `dosbox.conf` whose `[autoexec]` ends in `exit`. A run takes about a second.
- DOSBox returns no exit status from inside, so a caller judges the run from
  its output.
- The tools are DOS programs, so files need 8.3 names. DOSBox writes new files
  in UPPERCASE.
- DOSBox comes from the PATH, or from `$DOSBOX`. Tested with DOSBox 0.74-3
  (`apt install dosbox`).

## Building a project: `dosbuild.py`

```bash
tools/dos86/dosbuild.py software/x86/<name>      # -> build/<NAME>.CMD
```

`tools/build.sh` runs it, and then `p100session.py build`. The project's
tracked `src/<NAME>.SUB` holds one tool per line:

```
RASM86 PRINT
RASM86 HELLO86
LINK86 HELLO86,PRINT
```

- `LINK86` runs as `LINKCMD`, the same LINK86 2.02 for DOS, with the same
  command line. So the one `.SUB` also builds inside Concurrent DOS.
- **Link options** go in brackets, and both hosts pass them through as
  typed. A file takes one bracket group, so put several options in it,
  comma-separated, or put them on the output name. Both of these give
  `DDCZ1K.CMD` the same header: the data group gets 0CH more paragraphs,
  with a maximum of FFFH, as DRI's GIOS 1.1 drivers do for their stack.

  ```
  LINK86 DDCZ1K=DDCZ,DM1K,CZ86GFX.L86[S,DATA[ADD[0C],MAX[FFF]]]
  LINK86 DDCZ1K[DATA[ADD[0C],MAX[FFF]]]=DDCZ,DM1K,CZ86GFX.L86[S]
  ```

  A second bracket group after a file, as in `CZ86GFX.L86[S] [DATA[...]]`,
  is a `SYNTAX ERROR` to LINK86, and so is an unknown option. The build
  reports either one as a failed link.

- All the lines run in one DOSBox session, on a fresh copy of `src/`. So
  nothing stale can be linked.
- The output is checked for the tools' error messages: RASM86's
  `** ERROR NO:` lines and error count, `No file:`/`NO FILE`, LINK86's
  `Undefined ... Referenced in` table, and DOS's `Illegal command`.
- **LINKCMD writes a `.CMD` even when symbols are undefined.** A failed build
  copies back only the listings, never the program.
- Into `build/`: `<NAME>.CMD`, `*.LST`, `*.SYM`, `*.MAP`, and `<NAME>.OUT`
  (the DOSBox transcript). Then `<NAME>.LOG` holds the pascal100 session that
  put the `.CMD` on `A:`.
- `cpmbuild.conf` works as for the CP/M toolchains: `name`, `submit` (another
  `.SUB`), `binary`, `text`, `put`. The x86 toolchain has one more key, `sys`.

### GSX-86 drivers: `sys`

A GSX-86 device driver is a CP/M-86 `.CMD` under another name, `.SYS` (the
GSX Programmer's Guide, App. B: `REN GIOSXX.SYS=GIOSXX.CMD`). A project whose
`.SUB` links drivers names them in its `cpmbuild.conf`:

```
sys = DDCZ1K DDCZ800 DDCZ640
```

- The names are 8.3 base names. Each one must be a `.CMD` that the build
  links: a `LINK86` line of the `.SUB`, or `binary` if the conf sets it.
- After a good link, on either host, each `build/<NAME>.CMD` is copied to
  `build/<NAME>.SYS`, byte for byte. The copy is made on the host.
- **The `.CMD` stays in `build/`.** It is what the linker wrote, and it is
  what `build.sh --verify` compares. `--verify` compares the `.SYS` files
  too.
- **The `.SYS` files go onto `A:`, all of them.** The `.CMD`s do not. A
  project without `sys` still gets its first `.CMD` put on `A:`.
- A stale `.SYS` in `build/` is removed before a build, so a failed link
  leaves none behind.
