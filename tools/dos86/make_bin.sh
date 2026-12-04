#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Re-create tools/dos86/bin/, DRI's DOS-hosted x86 tools, from upstream.
#
# bin/ is tracked, so a clone never needs this. It runs fetch_upstream.sh,
# which downloads tools86.zip if the cache lacks it and checks every file
# against its pin, then makes bin/ exactly DOS86PR2.ZIP's eight files,
# read-only:
#   - a file already identical is left alone;
#   - a different or missing one is written, and reported;
#   - anything else in bin/ is reported, not removed.
# On a clean checkout it should change nothing.
#
# Usage: make_bin.sh
set -euo pipefail

if [ $# -ne 0 ]; then
  echo "Usage: $0" >&2
  exit 1
fi

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SRC="$DIR/upstream/DOS86PR2"
BIN="$DIR/bin"

"$DIR/fetch_upstream.sh"

echo "Making $BIN from $SRC:"
mkdir -p "$BIN"
changed=0
for f in "$SRC"/*; do
  name="$(basename "$f")"
  if cmp -s "$f" "$BIN/$name"; then
    echo "  same    bin/$name"
    continue
  fi
  [ -e "$BIN/$name" ] && chmod u+w "$BIN/$name"
  cp -f "$f" "$BIN/$name"
  chmod a-w "$BIN/$name"
  echo "  wrote   bin/$name"
  changed=1
done
for f in "$BIN"/*; do
  [ -e "$SRC/$(basename "$f")" ] || echo "  note: bin/$(basename "$f") is not in DOS86PR2.ZIP (left alone)"
done
if [ "$changed" -eq 0 ]; then
  echo "  bin/ already matches DOS86PR2.ZIP"
fi
