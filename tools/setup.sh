#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Set up a fresh clone of CADzilla: check what the software needs, then build
# every project under software/ -- its work/ machine and disks, and its
# program -- with tools/build.sh.
#
#     tools/setup.sh [--check] [--clean] [--fetch-upstream] [--verbose]
#
#   --check     check the dependencies only; build nothing
#   --clean     re-sync every work/ from pristine first, throwing away what
#               was built on the project disks (tools/build.sh --clean)
#   --fetch-upstream  (or --with-gsx) also download the third-party upstream
#               archives into their gitignored caches: tools/altairsim/upstream/
#               and tools/dos86/upstream/ (each dir's fetch_upstream.sh).
#               Nothing needs them to build or run: what came from them is
#               tracked on the disk images and in tools/dos86/bin/. They are
#               only for re-creating those (make_gsxdisk.py, make_bin.sh,
#               make_cdos86.py)
#   --verbose   echo every CP/M session
#
# Nothing is installed: a missing dependency is reported with how to get it.
# Without z88dk, the z88dk and zcc projects are skipped and the rest built.
# Without pascal100 or DOSBox (the default x86 build host), so are the x86
# projects.
# Running it again is safe and quick to reason about: a work/ that exists
# keeps its disks, and each program is rebuilt onto them.
#
# Afterwards, any project runs by hand from its work/:
#     cd software/asm/hello/work && altairsim cadzilla.toml
#
# Exit status: 0 all good, 1 a build failed, 2 a required dependency is missing.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$REPO_ROOT"

CHECK_ONLY=0
GSX=0
PASS=()
for a in "$@"; do
  case "$a" in
    --check) CHECK_ONLY=1 ;;
    --clean) PASS+=(--clean) ;;
    --verbose) PASS+=(--verbose) ;;
    --fetch-upstream|--with-gsx) GSX=1 ;;
    -h|--help) sed -n '5,31p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Usage: $0 [--check] [--clean] [--fetch-upstream] [--verbose]" >&2; exit 2 ;;
  esac
done

# ---- dependencies --------------------------------------------------------------

MISSING=0
ok()   { printf '  %-10s ok       %s\n' "$1" "$2"; }
miss() { printf '  %-10s MISSING  %s\n' "$1" "$2"; MISSING=1; }
opt()  { printf '  %-10s optional %s\n' "$1" "$2"; }

echo "Checking dependencies"

if [ "${BASH_VERSINFO[0]}" -gt 4 ] || { [ "${BASH_VERSINFO[0]}" -eq 4 ] && [ "${BASH_VERSINFO[1]}" -ge 4 ]; }; then
  ok bash "$BASH_VERSION"
else
  miss bash "$BASH_VERSION is too old: 4.4 or later"
fi

if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
  ok python3 "$(python3 -c 'import platform; print(platform.python_version())')"
else
  miss python3 "3.8 or later, e.g. sudo apt install python3"
fi

if realpath --relative-to=/ / >/dev/null 2>&1; then
  ok coreutils "GNU realpath"
else
  miss coreutils "GNU coreutils (realpath --relative-to)"
fi

# altairsim: the same search as cpmsession.py
ALTAIRSIM_BIN="${ALTAIRSIM:-}"
[ -n "$ALTAIRSIM_BIN" ] || ALTAIRSIM_BIN="$(command -v altairsim || true)"
[ -n "$ALTAIRSIM_BIN" ] || ALTAIRSIM_BIN="$HOME/altairsim/build/altairsim"
if [ -x "$ALTAIRSIM_BIN" ]; then
  # cadzilla-real.toml needs cad0's draw_rate strap; an older binary lacks it.
  if "$ALTAIRSIM_BIN" -m cadzilla --set "cad0 draw_rate=real" -x QUIT >/dev/null 2>&1; then
    ok altairsim "$("$ALTAIRSIM_BIN" --version | head -n1)  ($ALTAIRSIM_BIN)"
  else
    miss altairsim "$ALTAIRSIM_BIN is too old (no cadzilla board with draw_rate): rebuild it"
  fi
  # The CADzilla video window needs an altairsim built with SDL3 and a real
  # windowing backend (X11/Wayland). Without one it builds headless: every
  # build here still works, but a program's graphics are never shown.
  # SHOW VERSION's video row says which (altairsim's docs/devguide/building.md).
  video="$("$ALTAIRSIM_BIN" -n -x 'SHOW VERSION' 2>/dev/null | sed -n 's/^[[:space:]]*video[[:space:]]*//p')"
  case "$video" in
    *windowed*)
      ok video "$video"
      if [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
        opt video "no DISPLAY or WAYLAND_DISPLAY here (ssh?): the window opens only in a desktop session"
      fi
      ;;
    *)
      printf '  %-10s warning  %s\n' video "${video:-unknown} -- builds work, but no graphics window. Build SDL3 with altairsim's tools/build-sdl3-static.sh (needs the X11/Wayland dev packages in its docs/building-linux.md), then rebuild altairsim with -DCMAKE_PREFIX_PATH=\$HOME/opt/sdl3-static; README.md, \"Getting started\", has the steps"
      ;;
  esac
else
  miss altairsim "not found: build it at ~/altairsim/build/altairsim, put it on PATH, or set \$ALTAIRSIM"
fi

# z88dk: the same lookups the z88dk build scripts use
Z88DK=1
# shellcheck source=z88dk/z88common.sh
if ( . tools/z88dk/z88common.sh; find_z80asm; find_zcc; check_snap_path "$REPO_ROOT" ) 2>/dev/null; then
  ok z88dk "$( . tools/z88dk/z88common.sh; find_z80asm; command -v "$Z80ASM")"
else
  Z88DK=0
  why="$( ( . tools/z88dk/z88common.sh; find_z80asm; find_zcc; check_snap_path "$REPO_ROOT" ) 2>&1 | head -n1 || true)"
  printf '  %-10s skipped  %s\n' z88dk "${why#error: } -- sudo snap install z88dk --edge; the z88dk and zcc projects won't be built"
fi

# pascal100: optional, the 16-bit IEEE 696 / CP/M-86 machine (tools/pascal100/);
# the same search as p100session.py
P100_BIN="${PASCAL100:-}"
[ -n "$P100_BIN" ] || P100_BIN="$(command -v pascal100 || true)"
[ -n "$P100_BIN" ] || P100_BIN="$HOME/Projects/Open_Source/pascal100/build/pascal100"
P100=1
# (HELP MOUSE with CAPTURE: the serial mouse and its capture option, which the pristine run
# machines' ss1 uses)
if [ -x "$P100_BIN" ] && "$P100_BIN" -n -x "SHOW BOARD cadzilla" -x QUIT >/dev/null 2>&1 &&
   "$P100_BIN" -n -x "HELP MOUSE" -x QUIT 2>&1 | grep -q CAPTURE; then
  ok pascal100 "$("$P100_BIN" --version | head -n1)  ($P100_BIN)"
else
  P100=0
  opt pascal100 "only for 16-bit/CP/M-86 work (tools/pascal100/README.md): a pascal100 with the cadzilla board and the serial mouse with capture, on PATH or \$PASCAL100; the x86 projects won't be built"
fi

# DOSBox: optional, runs DRI's DOS-hosted x86 tools, the x86 projects' default build host
HAVE_DOSBOX=1
if DOSBOX_BIN="${DOSBOX:-$(command -v dosbox || true)}" && [ -n "$DOSBOX_BIN" ] && [ -x "$DOSBOX_BIN" ]; then
  ok dosbox "$("$DOSBOX_BIN" --version 2>/dev/null | grep -m1 -i version | sed 's/,.*//')  ($DOSBOX_BIN)"
else
  HAVE_DOSBOX=0
  opt dosbox "only for the x86 projects (tools/dos86/README.md): apt install dosbox, or \$DOSBOX"
fi

if [ -f tools/altairsim/pristine/GSX80.DSK ]; then
  ok gsx "tools/altairsim/pristine/GSX80.DSK (tracked; ddcz's build copies it onto A:)"
else
  miss gsx "tools/altairsim/pristine/GSX80.DSK is tracked: git checkout -- tools/altairsim/pristine"
fi
if [ -e "$HOME/Applications/ODAFileConverter.AppImage" ]; then
  ok oda "ODA File Converter (dxfview's tools/dwg2dxf.sh)"
else
  opt oda "ODA File Converter, only for converting new DWGs for dxfview"
fi

if [ "$MISSING" -ne 0 ]; then
  echo "Install what is MISSING above, then run $0 again." >&2
  exit 2
fi
[ "$CHECK_ONLY" -eq 1 ] && exit 0

if [ "$GSX" -eq 1 ]; then
  echo
  tools/altairsim/scripts/fetch_upstream.sh
  tools/dos86/fetch_upstream.sh
fi

# ---- build -------------------------------------------------------------------

# The libraries first: cz88gfx, cz86gfx, then czgfx (whose build disk only czgfx's own
# work/ and a `dev` pin use -- the other projects build against releases).
PROJECTS=()
[ -d software/z88dk/cz88gfx ] && PROJECTS+=(software/z88dk/cz88gfx)
[ -d software/x86/cz86gfx ] && PROJECTS+=(software/x86/cz86gfx)
[ -d software/m80/czgfx ] && PROJECTS+=(software/m80/czgfx)
for p in software/*/*/; do
  p="${p%/}"
  case "$p" in software/z88dk/cz88gfx|software/x86/cz86gfx|software/m80/czgfx) continue ;; esac
  [ -d "$p/src" ] && PROJECTS+=("$p")
done

RESULTS=()
FAILED=0
for p in "${PROJECTS[@]}"; do
  echo
  case "$p" in
    software/z88dk/*|software/zcc/*)
      if [ "$Z88DK" -eq 0 ]; then
        echo "== $p: skipped (no z88dk)"
        RESULTS+=("skipped  $p")
        continue
      fi
      ;;
    software/x86/cz86gfx)
      if [ "$HAVE_DOSBOX" -eq 0 ]; then
        echo "== $p: skipped (no DOSBox)"
        RESULTS+=("skipped  $p")
        continue
      fi
      ;;
    software/x86/*)
      if [ "$P100" -eq 0 ] || [ "$HAVE_DOSBOX" -eq 0 ]; then
        echo "== $p: skipped (no pascal100 or DOSBox)"
        RESULTS+=("skipped  $p")
        continue
      fi
      ;;
  esac
  start=$SECONDS
  if tools/build.sh "${PASS[@]}" "$p"; then
    RESULTS+=("built    $p  ($((SECONDS - start))s)")
  else
    RESULTS+=("FAILED   $p  (see $p/build/*.LOG)")
    FAILED=1
  fi
done

echo
echo "Summary"
printf '  %s\n' "${RESULTS[@]}"
echo
cat <<'EOF'
Each project's program is on its own CP/M disk. To run one by hand:
    cd software/asm/hello/work && altairsim cadzilla.toml
    A0>HELLO
Ctrl-E stops the machine and gives you the altairsim> monitor (RUN carries
on); QUIT leaves. Wait at A0> a moment before Ctrl-E: the BIOS writes its
last disk track only then. Rebuild one project with its own build.sh, e.g.
software/m80/gfxdemo/build.sh.
EOF
exit "$FAILED"
