#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Fetch the upstream archive that the x86 toolchain's DRI tools were taken
# from, into tools/dos86/upstream/, and extract it there.
#
# upstream/ is a local, gitignored cache: only its README.md (provenance,
# hashes, licence) is tracked. The tools themselves are tracked only as
# extracted:
#   - tools/dos86/bin/ holds DOS86PR2.ZIP's files (make_bin.sh re-creates it);
#   - C: of tools/pascal100/pristine/CDOS816.DSK holds CPM86PR2.ZIP's files
#     (tools/pascal100/scripts/make_cdos86.py re-creates it).
# Nothing needs this cache to build or run. It is for re-creating or
# re-checking those.
#
# Every download and every extracted file is checked against a pinned
# SHA-256; any mismatch is an error. Already-present files that match are
# kept, so re-running is cheap.
#
#   upstream/tools86.zip     the Unofficial CP/M Web Site's "MISC. UTILITIES:
#                            some more CP/M-86 programmers utilities", as
#                            downloaded: it holds the two zips below
#   upstream/DOS86PR2.ZIP    DRI's CP/M-86 programmer tools, DOS versions
#                            (RASM86 1.4a, LINKCMD 2.02, ...)
#   upstream/CPM86PR2.ZIP    the same tools for CP/M-86 Plus / Concurrent DOS
#                            (RASM86 1.4, LINK86 2.02, ...)
#   upstream/DOS86PR2/, upstream/CPM86PR2/
#                            every file of each, uppercased
#
# Usage: fetch_upstream.sh
set -euo pipefail

if [ $# -ne 0 ]; then
  echo "Usage: $0" >&2
  exit 1
fi

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
UP="$REPO_ROOT/tools/dos86/upstream"

# The Unofficial CP/M Web Site (www.cpm.z80.de) and its mirror
# cpm.retropc.se serve the same file; the mirror is tried first, as for
# tools/altairsim's yazecpm3.zip. Both checked 2026-12-04.
TOOLS86_URLS=(
  "https://cpm.retropc.se/cpm/download/tools86.zip"
  "http://www.cpm.z80.de/download/tools86.zip"
)
TOOLS86_SHA="f5331fe96248758fe6ba2eca294a5a4758adeb955d6390cf7d4401f255c9efd3"

# The two zips in tools86.zip: name, SHA-256
zips=(
  "DOS86PR2.ZIP ab8041de806c0d68bf3ba96fbd95cfc91a6485eff47aa18b85f9a6a33baf72f5"
  "CPM86PR2.ZIP 9afc67da8ad55c76f9b9abdfa07add13a345eb4c2cedd0b9007c70fe451bfece"
)
# Their files: zip, name, SHA-256 (tools/dos86/README.md and
# tools/pascal100/README.md list the same pins)
files=(
  "DOS86PR2 RASM86.EXE  6e389c46234d7a085f1a0cb60605a6be9158ed385c60319b75a982adf2fcb382"
  "DOS86PR2 LINKCMD.EXE b82033961f1329921aa1bfe3362ff724c20c588ba13972549bb5b5a68f9941c6"
  "DOS86PR2 LINKEXE.EXE 419ce77a1e0ab58d18da1a612165b195ad549894718c4301eb5a6cb9e3f19641"
  "DOS86PR2 LIB86.EXE   56c9045111ebe5f970ef984e71f6242f568a4e8cf6a54f4c51c64632d2e407a5"
  "DOS86PR2 XREF86.EXE  9c24ece869e94047547e4b11a81f97fcb99a472389f97cbdb0c6de324e26eec5"
  "DOS86PR2 SID86.EXE   0cf01a97970a67cd99d106dd0c730bca36cb103712e42469c496c8f485a9e450"
  "DOS86PR2 INDEXER.EXE abeaf7de9cf0c5fe3c471fc551c3144b6aa8bc1bcdb4fe52418cc276448b3cad"
  "DOS86PR2 READ.ME     8b6be396b72c8e2aa69adeb59ee4293c6912b9de9560a47098a180d860e9eded"
  "CPM86PR2 RASM86.CMD  f804b187e87025e322c010b4b1a652f700ad71a0b6e61010a1f29216ac04d8be"
  "CPM86PR2 LINK86.CMD  ce751ad09c09db8a835372d2de658c15d361e87051766883e8a3a7c2299d1166"
  "CPM86PR2 LIB86.CMD   f000150df1155ff89f70fe1e32653ccfd8b64b7af716e093e82559a6b00220b0"
  "CPM86PR2 XREF86.CMD  663e8b41dc16d9ce1787213b32734af48cecddc45394b936a9133414dcd61fd7"
  "CPM86PR2 LU.CMD      37c113c7bc325c928d8c9aa076dafbe5a46c6ecf7bfa7c7dea7a0ce0a0db2c39"
  "CPM86PR2 ASM86.CMD   81d433825956d150b6a6bca1b3e2284dde5f81f66c78ad57c942a8920473541c"
  "CPM86PR2 INDEXER.CMD a86e3a209b5ce5733ad7ce58e40c5e2a625efb5cb157a700a1439bf913c07dfc"
  "CPM86PR2 READ.ME     fe36b5000488c8adb7ab57116cecc7bb8defa209f149c515e4d31551b8102fc0"
)

sha() { sha256sum "$1" | cut -d' ' -f1; }

# check <file> <sha256> <what>: move <file>.part into place if it's right
check() {
  local dest="$1" want="$2" what="$3"
  if [ "$(sha "$dest.part")" != "$want" ]; then
    echo "error: $what: SHA-256 $(sha "$dest.part"), expected $want" >&2
    rm -f "$dest.part"
    exit 1
  fi
  mv -f "$dest.part" "$dest"
}

mkdir -p "$UP"
echo "Upstream cache $UP:"
dest="$UP/tools86.zip"
if [ -f "$dest" ] && [ "$(sha "$dest")" = "$TOOLS86_SHA" ]; then
  echo "  ok      tools86.zip"
else
  got=0
  for url in "${TOOLS86_URLS[@]}"; do
    if curl -sSfL -o "$dest.part" "$url"; then
      if [ "$(sha "$dest.part")" = "$TOOLS86_SHA" ]; then
        mv -f "$dest.part" "$dest"
        echo "  fetched tools86.zip ($url)"
        got=1
        break
      fi
      echo "  warning: $url: SHA-256 $(sha "$dest.part"), expected $TOOLS86_SHA" >&2
    fi
    rm -f "$dest.part"
  done
  if [ "$got" -ne 1 ]; then
    echo "error: no source gave the pinned tools86.zip" >&2
    exit 1
  fi
fi

for z in "${zips[@]}"; do
  read -r name want <<<"$z"
  unzip -p "$UP/tools86.zip" "$name" > "$UP/$name.part"
  check "$UP/$name" "$want" "$name in tools86.zip"
  echo "  ok      $name"
done

for f in "${files[@]}"; do
  read -r zip name want <<<"$f"
  mkdir -p "$UP/$zip"
  unzip -p "$UP/$zip.ZIP" "$name" > "$UP/$zip/$name.part"
  check "$UP/$zip/$name" "$want" "$name in $zip.ZIP"
  echo "  ok      $zip/$name"
done
