#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Build one CADzilla software project, with no assistant and no typing at
# CP/M: its work/ machine and disks, its program, and the program on its disk.
#
#     tools/build.sh [--clean] [--verbose] [--host dos|cdos] [--verify] <project-dir>
#
# <project-dir> is software/<toolchain>/<name>, or any path inside it (".", or
# its work/). Every project also has a build.sh of its own that runs this on
# itself, so `software/asm/hello/build.sh` works too.
#
# 1. The work/ machine (tools/altairsim/README.md, "Working on a project"):
#    - no work/ yet: sync_pristine.sh makes it -- the machine with the
#      project's machine.toml overlay, its own CP/M disk, a scratch disk;
#    - work/ already there: its disks are kept (they hold what was built on
#      them). Only the machine files are refreshed, with
#      sync_pristine.sh --machine-only, when machine.toml or pristine's
#      machine is newer than work/cadzilla.toml;
#    - a project pinning czgfx (czgfx.version) gets its pinned release as B:
#      from attach_libdisk.sh; czgfx itself gets its writable build disk;
#    - a project with a tracked gsx-runtime file (software/rmac/ddcz) gets
#      the GSX disk's user 0 (GSX-80, GSXTEST, DEMOGRAF, DR Graph) copied
#      onto its A: by install_gsx.py, from the tracked
#      tools/altairsim/pristine/GSX80.DSK, with no download;
#    - --clean re-syncs work/ from pristine first. That throws away
#      everything on the project's disks, so it is never the default.
# 2. z88dk and zcc projects are built on the host: tools/z88dk/z88build.sh or
#    zccbuild.sh. software/z88dk/cz88gfx, a host-built library with no disk,
#    runs its own tools/build.sh and stops there.
# 3. The CP/M side, by tools/altairsim/scripts/cpmsession.py, which drives
#    altairsim headlessly: ASM/M80/RMAC projects are assembled and linked in
#    CP/M on the project's disk and their outputs pulled back into build/; a
#    z88dk/zcc .COM is put on the disk. Either way the program ends up on A:,
#    so after a build
#        cd software/<toolchain>/<name>/work && altairsim cadzilla.toml
#    boots to A0> with it ready to run.
#
# The x86 toolchain (software/x86/) runs on pascal100 instead of altairsim
# (tools/pascal100/README.md). Its work/ holds the run machines (CP/M-86 1.1:
# cadzilla86 on an 8086, cadzilla286 on an 80286, sharing one A: disk;
# cadzilla286cd, Concurrent DOS 8-16 from CDOS1FD.DSK, with that disk as B:;
# sync_pristine.sh of tools/pascal100). The project's src/<NAME>.SUB runs on
# one of two build hosts, to a byte-identical .CMD:
#    --host dos   (default, about 15 s) DRI's DOS RASM86 + LINKCMD in a headless
#                 DOSBox on the host: tools/dos86/dosbuild.py;
#    --host cdos  (about 50 s) RASM86 1.4 + LINK86 2.02 inside Concurrent DOS
#                 8-16 on the cdos86 build machine, which sync_pristine.sh
#                 --cdos adds to work/: p100session.py build --host cdos;
#    --verify     both, and fails unless the two .CMDs (and any .SYSs) match.
# p100session.py build then puts the .CMD on the shared A: (or, for a
# cpmbuild.conf 'sys' project, its GSX-86 drivers as .SYS), so
#        cd software/<toolchain>/<name>/work && pascal100 cadzilla86.toml
# (or cadzilla286.toml) boots to A> with it ready to run. A project with a
# tracked gsx86-runtime file (software/x86/ddcz86) also gets GSX-86's
# GRAPHICS.CMD on A: and copies of tools/pascal100/pristine/GSX86.DSK and
# GSX86TST.DSK in work/, to mount as B: (install_gsx86.py), with no download.
#
# CP/M sources (.ASM .MAC .INC .SUB in src/) with LF-only lines get CP/M's
# CR/LF first (crlf.sh): an LF-only source assembles to nothing, silently.
#
# Don't build a project whose work/ is loaded in another altairsim -- an
# assistant's MCP server, say. Both would write the same disk image.
#
# Exit status: 0 built, 1 failed, 2 usage or setup error.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SCRIPTS="$REPO_ROOT/tools/altairsim/scripts"

usage() {
  echo "Usage: $0 [--clean] [--verbose] [--host dos|cdos] [--verify] <project-dir>" >&2
  exit 2
}

CLEAN=0
HOST=dos
VERIFY=0
HOST_SET=0
VERBOSE=()
ARG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --clean) CLEAN=1 ;;
    --verbose) VERBOSE=(--verbose) ;;
    --host) [ $# -ge 2 ] || usage; HOST="$2"; HOST_SET=1; shift
            case "$HOST" in dos|cdos) ;; *) usage ;; esac ;;
    --verify) VERIFY=1; HOST_SET=1 ;;
    -h|--help) sed -n '5,61p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) usage ;;
    *) [ -z "$ARG" ] || usage; ARG="$1" ;;
  esac
  shift
done
[ -n "$ARG" ] || usage

# The project: software/<toolchain>/<name>, found from any path inside it.
dir="$(cd "$ARG" 2>/dev/null && pwd -P)" || { echo "error: no directory $ARG" >&2; exit 2; }
PROJ=""
while [ "$dir" != "/" ]; do
  if [ "$(dirname "$(dirname "$dir")")" = "$REPO_ROOT/software" ]; then
    PROJ="$dir"
    break
  fi
  dir="$(dirname "$dir")"
done
if [ -z "$PROJ" ]; then
  echo "error: $ARG is not inside a project, software/<toolchain>/<name>/" >&2
  exit 2
fi
TC="$(basename "$(dirname "$PROJ")")"
REL="${PROJ#"$REPO_ROOT"/}"
case "$TC" in
  asm|m80|rmac|z88dk|zcc|x86) ;;
  *) echo "error: $REL: unknown toolchain directory '$TC'" >&2; exit 2 ;;
esac

if [ "$HOST_SET" -eq 1 ] && [ "$TC" != x86 ]; then
  echo "error: --host and --verify are for software/x86/ projects" >&2
  exit 2
fi

# sync_pristine.sh and attach_libdisk.sh find the repo from the current directory.
cd "$REPO_ROOT"
echo "== $REL"

# cz88gfx: a host-built library, no CP/M disk of its own.
if [ "$REL" = "software/z88dk/cz88gfx" ]; then
  exec software/z88dk/cz88gfx/tools/build.sh
fi

# cz86gfx: a host-built library (DOSBox only), no pascal100 machine of its own.
if [ "$REL" = "software/x86/cz86gfx" ]; then
  exec tools/dos86/dosbuild.py software/x86/cz86gfx
fi

# The x86 toolchain: pascal100's machines, the build on its host, then
# p100session.py for the pascal100 side.
if [ "$TC" = x86 ]; then
  P100="$REPO_ROOT/tools/pascal100"
  WORK="$PROJ/work"
  TOML="$WORK/cadzilla86.toml"
  # cdos86 goes into work/ only for a cdos build: it is a 36 MB disk.
  CDOS=()
  [ "$HOST" = cdos ] || [ "$VERIFY" -eq 1 ] && CDOS=(--cdos)
  # A run machine that is missing or older than pristine's (or the overlay)
  # refreshes the machine files of all of them.
  stale_machine() {
    local f m
    for f in "$P100"/pristine/*.toml; do
      m="$(basename "$f" .toml)"
      case "$m" in cdos86) continue ;; esac   # the build machine: below
      if [ "${m%-real}" != "$m" ]; then
        [ "$f" -nt "$WORK/$m.toml" ] && return 0
        continue
      fi
      [ ! -f "$WORK/$m.toml" ] || [ "$f" -nt "$WORK/$m.toml" ] \
        || [ "$PROJ/machine.toml" -nt "$WORK/$m.toml" ] && return 0
    done
    return 1
  }
  if [ "$CLEAN" -eq 1 ] || [ ! -f "$TOML" ]; then
    "$P100/scripts/sync_pristine.sh" "${CDOS[@]}" "$WORK" | sed 's/^/  /'
    rm -f "$WORK/.gsx86-runtime"         # a fresh A: has no GRAPHICS.CMD yet
  elif stale_machine \
       || [ ! -f "$WORK/CDOS1FD.DSK" ] || [ "$P100/pristine/CDOS1FD.DSK" -nt "$WORK/CDOS1FD.DSK" ] \
       || { [ ${#CDOS[@]} -gt 0 ] && { [ ! -f "$WORK/CDOS816.DSK" ] \
              || [ "$P100/pristine/cdos86.toml" -nt "$WORK/cdos86.toml" ] \
              || [ "$P100/pristine/CDOS816.DSK" -nt "$WORK/CDOS816.DSK" ]; }; }; then
    "$P100/scripts/sync_pristine.sh" --machine-only "${CDOS[@]}" "$WORK" | sed 's/^/  /'
  fi
  # A project with a gsx86-runtime file (software/x86/ddcz86) gets GSX-86's
  # GRAPHICS.CMD and its own src/ASSIGN.SYS on its A:, and copies of the GSX-86
  # disks in work/, to mount as B: (install_gsx86.py), again whenever the two
  # pristine disks or ASSIGN.SYS change.
  if [ -f "$PROJ/gsx86-runtime" ]; then
    want="$(cat "$P100/pristine/GSX86.DSK" "$P100/pristine/GSX86TST.DSK" \
            "$PROJ/src/ASSIGN.SYS" 2>/dev/null | sha256sum | cut -d' ' -f1)"
    if [ "$(cat "$WORK/.gsx86-runtime" 2>/dev/null)" != "$want" ]; then
      python3 "$P100/scripts/install_gsx86.py" "$WORK" "${VERBOSE[@]}" | sed 's/^/  /'
      [ "${PIPESTATUS[0]}" -eq 0 ] || exit 1
      echo "$want" > "$WORK/.gsx86-runtime"
    fi
  fi
  shopt -s nullglob
  for f in "$PROJ"/src/*.A86 "$PROJ"/src/*.INC "$PROJ"/src/*.SUB; do
    if grep -qv $'\r$' "$f"; then
      "$SCRIPTS/crlf.sh" "$f"
      echo "  gave ${f#"$REPO_ROOT"/} CR/LF line endings"
    fi
  done
  shopt -u nullglob
  # dos: DRI's DOS RASM86/LINKCMD in DOSBox on the host, then the .CMD (or a
  # cpmbuild.conf sys project's .SYSs) onto A:. p100session.py finds the program
  # name from the project as dosbuild.py does: a .SUB that links several programs
  # need not be named after the first.
  dos_build() {
    local out
    out="$(python3 "$REPO_ROOT/tools/dos86/dosbuild.py" "$PROJ" 2>&1)" \
      || { printf '%s\n' "$out" >&2; return 1; }
    printf '%s\n' "$out" | sed 's/^/  /'
    if ! printf '%s\n' "$out" | grep -q '^  build/[A-Z0-9$_-]*\.\(CMD\|SYS\) '; then
      echo "error: dosbuild.py didn't say which .CMD it built" >&2
      return 1
    fi
    python3 "$P100/scripts/p100session.py" build "$PROJ" --host dos "${VERBOSE[@]}"
  }
  # cdos: RASM86/LINK86 inside Concurrent DOS on cdos86, then the .CMD onto A:.
  cdos_build() {
    python3 "$P100/scripts/p100session.py" build "$PROJ" --host cdos "${VERBOSE[@]}"
  }
  if [ "$VERIFY" -eq 0 ]; then
    "${HOST}_build"
    exit $?
  fi
  # --verify: both hosts, and their .CMDs (and any sys .SYSs) must match byte for byte.
  dos_build || exit 1
  SAVED="$(mktemp -d)"
  trap 'rm -rf "$SAVED"' EXIT
  shopt -s nullglob
  cp "$PROJ"/build/*.CMD "$PROJ"/build/*.SYS "$SAVED"/
  echo "  -- and again on cdos86"
  cdos_build || exit 1
  status=0
  for f in "$SAVED"/*.CMD "$SAVED"/*.SYS; do
    if cmp -s "$f" "$PROJ/build/$(basename "$f")"; then
      echo "  verify: build/$(basename "$f") is byte-identical from DOSBox and cdos86"
    else
      echo "error: build/$(basename "$f") differs between DOSBox and cdos86" >&2
      status=1
    fi
  done
  exit $status
fi

# 1. The work/ machine and its disks.
WORK="$PROJ/work"
TOML="$WORK/cadzilla.toml"
PRISTINE="$REPO_ROOT/tools/altairsim/pristine"
if [ "$CLEAN" -eq 1 ] || [ ! -f "$TOML" ]; then
  "$SCRIPTS/sync_pristine.sh" "$WORK" | sed 's/^/  /'
  rm -f "$WORK/.gsx-runtime"            # a fresh A: has no GSX runtime yet
elif [ "$PROJ/machine.toml" -nt "$TOML" ] || [ "$PRISTINE/cadzilla.toml" -nt "$TOML" ] \
     || [ "$PRISTINE/cadzilla-real.toml" -nt "$WORK/cadzilla-real.toml" ]; then
  "$SCRIPTS/sync_pristine.sh" --machine-only "$WORK" | sed 's/^/  /'
fi
if [ "$REL" = "software/m80/czgfx" ]; then
  "$SCRIPTS/attach_libdisk.sh" --writable "$WORK" | sed 's/^/  /'
elif [ -f "$PROJ/czgfx.version" ]; then
  "$SCRIPTS/attach_libdisk.sh" "$WORK" | sed 's/^/  /'
fi
# A project with a gsx-runtime file gets the GSX disk's user 0 on its A:, once
# for each version of tools/altairsim/pristine/GSX80.DSK (work/.gsx-runtime).
if [ -f "$PROJ/gsx-runtime" ]; then
  want="$(sha256sum "$PRISTINE/GSX80.DSK" | cut -d' ' -f1)"
  if [ "$(cat "$WORK/.gsx-runtime" 2>/dev/null)" != "$want" ]; then
    python3 "$SCRIPTS/install_gsx.py" "$WORK" "${VERBOSE[@]}" | sed 's/^/  /'
    echo "$want" > "$WORK/.gsx-runtime"
  fi
fi

# 2. The host build (z88dk, zcc), which names the .COM to put on the disk.
NAME=()
case "$TC" in
  z88dk|zcc)
    script="$REPO_ROOT/tools/z88dk/z88build.sh"
    [ "$TC" = zcc ] && script="$REPO_ROOT/tools/z88dk/zccbuild.sh"
    out="$("$script" "$PROJ" 2>&1)" || { printf '%s\n' "$out" >&2; exit 1; }
    printf '%s\n' "$out" | sed 's/^/  /'
    com="$(printf '%s\n' "$out" | sed -n 's|^  build/\([A-Z0-9]*\)\.COM .*|\1|p' | head -n1)"
    if [ -z "$com" ]; then
      echo "error: $(basename "$script") didn't say which .COM it built" >&2
      exit 1
    fi
    NAME=(--name "$com")
    ;;
  *)
    shopt -s nullglob
    for f in "$PROJ"/src/*.ASM "$PROJ"/src/*.MAC "$PROJ"/src/*.INC "$PROJ"/src/*.SUB; do
      if grep -qv $'\r$' "$f"; then
        "$SCRIPTS/crlf.sh" "$f"
        echo "  gave ${f#"$REPO_ROOT"/} CR/LF line endings"
      fi
    done
    shopt -u nullglob
    ;;
esac

# 3. The CP/M side.
python3 "$SCRIPTS/cpmsession.py" build "$PROJ" "${NAME[@]}" "${VERBOSE[@]}"
