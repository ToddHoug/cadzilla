#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Copy the pristine pascal100 run machines (CP/M-86 with a CADzilla) and their
# disk images into a work directory, creating it if needed.
# The pascal100 twin of tools/altairsim/scripts/sync_pristine.sh.
#
# The run machines (RUN_MACHINES below):
#   cadzilla86             CP/M-86 1.1 on a CPU 86/87 (8086), Interfacer 1 console
#   cadzilla286            CP/M-86 1.1 on a CPU 286 (80286), Disk 1 routine 3,
#                          Interfacer 4 console, the CADzilla with io_decode = "16"
#   cadzilla286cd          Concurrent DOS 8-16 4.1 on cadzilla286's boards, from
#                          CDOS1FD.DSK (A:); B: is CPM86SYS.DSK
#   cadzilla88             CP/M 8-16 1.1R on a CPU 8085/88 (8088, 8-bit bus) from
#                          CPM816FD.DSK (A:); B: is CPM86SYS.DSK
#
# What lands in <dest-dir>, for each run machine <m>:
#   <m>.toml               generated: pristine/<m>.toml, the whole machine, with
#                          the project's machine.toml overlay merged into it
#                          (merge_machine.py). THIS is the file to CONFIG LOAD.
#   <m>-real.toml          pristine's real-time delta (base = "<m>.toml", so it
#                          inherits the overlay)
# and once, shared by every run machine:
#   CPM86SYS.DSK           the A: disk: CompuPro CP/M-86 1.1 + ASM86, GENCMD,
#                          DDT86, R/W/HDIR.CMD (cadzilla286cd's B:)
#   SCRATCH.DSK            the B: disk, from pristine/EMPTY.DSK (blank)
#   CDOS1FD.DSK            cadzilla286cd's A:: the Concurrent DOS floppy
#                          (make_cdos1fd.py). With --machine-only it is copied
#                          when missing or older than pristine's.
#   CPM816FD.DSK           cadzilla88's A:: the CP/M 8-16 1.1R system floppy, with
#                          R/W/HDIR.CMD. --machine-only copies it as CDOS1FD.DSK.
# A CPM816HD.DSK left in <dest-dir> by an older sync (cadzilla88's 37 MB Q540,
# from when it had a Disk 3) is deleted.
#
# Why a merge and not an appended overlay (as altairsim does): pascal100
# refuses a board id used twice in one file. merge_machine.py puts each overlay
# key in its board's table instead, as text, so the comments stay; the lines it
# set end with `# overlay`. A work/ made before this held <m>-base.toml and a
# <m>.toml with `base` on it; a sync removes the old base file.
#
# Project overlay: if the directory above <dest-dir> holds a machine.toml
# (software/<toolchain>/<project>/machine.toml, tracked), its [[board]] blocks
# go into every <m>.toml -- e.g. cad0's `mode` or `host_bus`. It may contain
# only [[board]] tables and their [board.<sub>] tables, for board ids that
# every run machine has (cpu, fd0, cad0, hb0, mem0); a [[board]] with a new id
# and a type adds a board.
#
# --machine-only rewrites just the machine files and leaves the disks (and
# everything built on them) alone. Without it the disks are reset to pristine,
# which discards everything built there.
#
# --cdos also copies the cdos86 BUILD machine, which the x86 toolchain's --host cdos needs
# (RASM86/LINK86 need CP/M-86 Plus calls that CP/M-86 1.1 doesn't have):
#   cdos86.toml            Concurrent DOS 8-16 4.1 on an 80286 (CONFIG LOAD this)
#   CDOS816.DSK            its 36 MB Q540 hard disk: the tools on C:, the build drive
# The machine takes no overlay: it only assembles and links. With
# --machine-only, cdos86.toml is rewritten, and CDOS816.DSK copied when it is
# missing or older than pristine's (it is only a build disk).
#
# --88 is accepted and ignored: it copied cadzilla88's disks from pascal100
# before they were pristine's.
#
# Usage: sync_pristine.sh [--machine-only] [--cdos] <dest-dir>
set -euo pipefail

MACHINE_ONLY=0
CDOS=0
CDOS_REFRESHED=0
while [ $# -gt 0 ]; do
  case "$1" in
    --machine-only) MACHINE_ONLY=1; shift ;;
    --cdos) CDOS=1; shift ;;
    --88) shift ;;                         # obsolete: CPM816FD.DSK is pristine now
    *) break ;;
  esac
done
if [ $# -ne 1 ]; then
  echo "Usage: $0 [--machine-only] [--cdos] <dest-dir>" >&2
  exit 1
fi

DEST="$1"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
PRISTINE="$REPO_ROOT/tools/pascal100/pristine"
RUN_MACHINES=(cadzilla86 cadzilla286 cadzilla286cd cadzilla88)
SYSDSK="$PRISTINE/CPM86SYS.DSK"
EMPTYDSK="$PRISTINE/EMPTY.DSK"
CDOSFD="$PRISTINE/CDOS1FD.DSK"
CDOSFD_REFRESHED=0
CDOSTOML="$PRISTINE/cdos86.toml"
CDOSDSK="$PRISTINE/CDOS816.DSK"
CPM816FD="$PRISTINE/CPM816FD.DSK"
CPM816FD_REFRESHED=0
MACHINE_FILES=()
for m in "${RUN_MACHINES[@]}"; do
  MACHINE_FILES+=("$PRISTINE/$m.toml" "$PRISTINE/$m-real.toml")
done
for t in "${MACHINE_FILES[@]}" "$SYSDSK" "$EMPTYDSK" "$CDOSFD" "$CPM816FD" "$CDOSTOML" "$CDOSDSK"; do
  if [ ! -f "$t" ]; then
    echo "error: $t not found" >&2
    exit 1
  fi
done

mkdir -p "$DEST"
if [ "$(cd "$DEST" && pwd -P)" = "$PRISTINE" ]; then
  echo "error: $DEST is the pristine directory itself -- pick a work/ directory" >&2
  exit 1
fi

# Pristine is never written. Git doesn't track write permission, so re-assert
# it on every sync: something pointed at pristine by mistake then fails to write.
chmod a-w "${MACHINE_FILES[@]}" "$SYSDSK" "$EMPTYDSK" "$CDOSFD" "$CPM816FD" "$CDOSTOML" "$CDOSDSK"

OVERLAY="$(cd "$DEST/.." && pwd -P)/machine.toml"
if [ -f "$OVERLAY" ]; then
  first="$(grep -vE '^[[:space:]]*(#|$)' "$OVERLAY" | head -n1 || true)"
  if [ -n "$first" ] && ! printf '%s\n' "$first" | grep -qE '^[[:space:]]*\[\[board\]\][[:space:]]*(#.*)?$'; then
    echo "error: $OVERLAY must start with a [[board]] table (found: $first)" >&2
    exit 1
  fi
  bad="$(grep -E '^[[:space:]]*\[' "$OVERLAY" \
         | grep -vE '^[[:space:]]*(\[\[board\]\]|\[board\.[A-Za-z0-9_.]+\])[[:space:]]*(#.*)?$' \
         | head -n1 || true)"
  if [ -n "$bad" ]; then
    echo "error: $OVERLAY may only contain [[board]] tables and their [board.<sub>] tables (found: $bad)" >&2
    exit 1
  fi
fi

DEST_ABS="$(cd "$DEST" && pwd -P)"
OVERLAY_REL=()
if [ -f "$OVERLAY" ]; then
  case "$OVERLAY" in
    "$REPO_ROOT"/*) OVERLAY_REL=("${OVERLAY#"$REPO_ROOT"/}") ;;
    *) OVERLAY_REL=("$OVERLAY") ;;           # a work/ outside the repo: absolute
  esac
fi
for m in "${RUN_MACHINES[@]}"; do
  # Merge into a temp file first: a refused overlay leaves the old machine alone.
  (cd "$REPO_ROOT" && python3 tools/pascal100/scripts/merge_machine.py \
      "tools/pascal100/pristine/$m.toml" "${OVERLAY_REL[@]}" -o "$DEST_ABS/$m.toml.new")
  mv -f "$DEST_ABS/$m.toml.new" "$DEST_ABS/$m.toml"
  rm -f "$DEST_ABS/$m-base.toml"          # the layout before the merge
  # cp carries the read-only mode over; the work copy is meant to be written.
  cp -f "$PRISTINE/$m-real.toml" "$DEST/$m-real.toml"
  chmod u+w "$DEST/$m-real.toml"
done

say_machine() {
  for m in "${RUN_MACHINES[@]}"; do
    printf '  %s.toml' "$m"
    [ -f "$OVERLAY" ] && printf ' (+ overlay %s merged in)' "$(realpath --relative-to="$REPO_ROOT" "$OVERLAY")"
    printf '\n  %s-real.toml\n' "$m"
  done
}

if [ "$CDOS" -eq 1 ]; then
  cp -f "$CDOSTOML" "$DEST/cdos86.toml"
  chmod u+w "$DEST/cdos86.toml"
  # --machine-only keeps the disks, but the build disk is refreshed when it is
  # missing or older than pristine's: it holds nothing a build doesn't put back
  # (src/ is R'd onto C: and the outputs W'd off it every time).
  if [ "$MACHINE_ONLY" -eq 1 ] && { [ ! -f "$DEST/CDOS816.DSK" ] || [ "$CDOSDSK" -nt "$DEST/CDOS816.DSK" ]; }; then
    cp -f --sparse=always "$CDOSDSK" "$DEST/CDOS816.DSK"
    chmod u+w "$DEST/CDOS816.DSK"
    CDOS_REFRESHED=1
  fi
fi

# cadzilla286cd's system floppy: refreshed by --machine-only when missing or older
# than pristine's (it holds the system; a build's .CMD goes on CPM86SYS.DSK).
if [ "$MACHINE_ONLY" -eq 1 ] && { [ ! -f "$DEST/CDOS1FD.DSK" ] || [ "$CDOSFD" -nt "$DEST/CDOS1FD.DSK" ]; }; then
  cp -f "$CDOSFD" "$DEST/CDOS1FD.DSK"
  chmod u+w "$DEST/CDOS1FD.DSK"
  CDOSFD_REFRESHED=1
fi

# cadzilla88's Q540 from when it had a Disk 3: 37 MB that nothing mounts now.
# Its CPM816FD.DSK is then the old 1.1PD floppy, which needs the Disk 3, so it
# is replaced whatever its date.
OLD_HD=0
if [ -f "$DEST/CPM816HD.DSK" ]; then
  rm -f "$DEST/CPM816HD.DSK"
  OLD_HD=1
fi

# cadzilla88's system floppy: the same rule as CDOS1FD.DSK.
if [ "$MACHINE_ONLY" -eq 1 ] && { [ "$OLD_HD" -eq 1 ] || [ ! -f "$DEST/CPM816FD.DSK" ] || [ "$CPM816FD" -nt "$DEST/CPM816FD.DSK" ]; }; then
  cp -f "$CPM816FD" "$DEST/CPM816FD.DSK"
  chmod u+w "$DEST/CPM816FD.DSK"
  CPM816FD_REFRESHED=1
fi
say_old_hd() {
  [ "$OLD_HD" -eq 1 ] && printf '  (deleted CPM816HD.DSK: cadzilla88 has no Disk 3 now)\n'
  return 0
}

if [ "$MACHINE_ONLY" -eq 1 ]; then
  echo "Synced pristine pascal100 machines (CP/M-86 disks untouched) into $DEST:"
  say_machine
  [ "$CDOSFD_REFRESHED" -eq 1 ] && printf '  CDOS1FD.DSK (cadzilla286cd'"'"'s A:: missing or older than pristine'"'"'s)\n'
  [ "$CDOS" -eq 1 ] && printf '  cdos86.toml (the cdos build machine)\n'
  [ "$CDOS_REFRESHED" -eq 1 ] && printf '  CDOS816.DSK (its build disk: missing or older than pristine'"'"'s)\n'
  [ "$CPM816FD_REFRESHED" -eq 1 ] && printf '  CPM816FD.DSK (cadzilla88'"'"'s A:: missing or older than pristine'"'"'s)\n'
  say_old_hd
  exit 0
fi

cp -f "$SYSDSK" "$DEST/CPM86SYS.DSK"
cp -f "$EMPTYDSK" "$DEST/SCRATCH.DSK"
cp -f "$CDOSFD" "$DEST/CDOS1FD.DSK"
cp -f "$CPM816FD" "$DEST/CPM816FD.DSK"
chmod u+w "$DEST/CPM86SYS.DSK" "$DEST/SCRATCH.DSK" "$DEST/CDOS1FD.DSK" "$DEST/CPM816FD.DSK"

echo "Synced pristine pascal100 machines + disks into $DEST:"
say_machine
printf '  CPM86SYS.DSK\n  SCRATCH.DSK (from EMPTY.DSK)\n  CDOS1FD.DSK (cadzilla286cd'"'"'s A:)\n  CPM816FD.DSK (cadzilla88'"'"'s A:)\n'
if [ "$CDOS" -eq 1 ]; then
  cp -f --sparse=always "$CDOSDSK" "$DEST/CDOS816.DSK"
  chmod u+w "$DEST/CDOS816.DSK"
  printf '  cdos86.toml + CDOS816.DSK (the cdos build machine)\n'
fi
say_old_hd
