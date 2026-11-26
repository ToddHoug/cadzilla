#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Release the cz86gfx library: snapshot the built library and its header,
# software/x86/cz86gfx/build/CZ86GFX.L86 and src/CZ86GFX.INC, as the
# immutable, tracked
#
#     software/x86/cz86gfx/releases/<major>.<minor>/CZ86GFX.L86
#     software/x86/cz86gfx/releases/<major>.<minor>/CZ86GFX.INC
#
# named by the version in src/CZ86GFX.INC (CZ86VER EQU 0MMNNH: major MM,
# minor NN, both decimal in the name -- 0100H is 1.0, 010AH is 1.10).
#
# Projects pin a release in their software/x86/<project>/cz86gfx.version,
# and tools/dos86/dosbuild.py (or the cdos build) puts that release's two
# files beside the sources, so a release is never changed once made: to
# release again, raise CZ86VER in CZ86GFX.INC, rebuild (build.sh), then
# run this.
#
# It refuses to:
#   - overwrite an existing release
#   - release a library older than any of its sources (rebuild first)
#
# The release is made read-only on the host. Add it to git yourself:
#     git add software/x86/cz86gfx/releases/<version>
#
# Usage: release.sh
set -euo pipefail

REPO_ROOT="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
LIBDIR="$REPO_ROOT/software/x86/cz86gfx"
INC="$LIBDIR/src/CZ86GFX.INC"
LIB="$LIBDIR/build/CZ86GFX.L86"
RELDIR="$LIBDIR/releases"

if [ $# -ne 0 ]; then
  echo "Usage: $0" >&2
  exit 1
fi

# CZ86VER EQU     0MMNNH  ->  MM.NN, decimal
hex="$(sed -nE 's/^CZ86VER[[:space:]]+EQU[[:space:]]+0?([0-9A-Fa-f]{1,4})H.*/\1/p' "$INC" | head -n1)"
if [ -z "$hex" ]; then
  echo "error: no 'CZ86VER EQU ...H' line in $INC" >&2
  exit 1
fi
v=$((16#$hex))
VERSION="$((v >> 8)).$((v & 255))"
RELEASE="$RELDIR/$VERSION"

if [ ! -f "$LIB" ]; then
  echo "error: $LIB not found -- build the library first (build.sh)" >&2
  exit 1
fi
newer="$(find "$LIBDIR/src" -type f -newer "$LIB" | head -n1)"
if [ -n "$newer" ]; then
  echo "error: $newer is newer than the library -- rebuild it first (build.sh)" >&2
  exit 1
fi
if [ -e "$RELEASE" ]; then
  echo "error: release $VERSION already exists ($RELEASE) -- raise CZ86VER in CZ86GFX.INC" >&2
  exit 1
fi

mkdir -p "$RELEASE"
cp "$LIB" "$INC" "$RELEASE/"
chmod a-w "$RELEASE/CZ86GFX.L86" "$RELEASE/CZ86GFX.INC" "$RELEASE"
REL="$(realpath --relative-to="$REPO_ROOT" "$RELEASE")"
echo "Released cz86gfx $VERSION as $REL/"
echo "  git add $REL"
