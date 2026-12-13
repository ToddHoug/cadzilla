#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Fill tools/pascal100/upstream/, the local cache of the GSX-86 software that
# the two tracked GSX-86 disks are made from (make_gsx86disk.py runs this
# first):
#   pristine/GSX86.DSK     GSX-86 1.3's GRAPHICS.CMD, John Elliott's GSXTEST 2,
#                          DR Graph and DR Draw for CP/M-86
#   pristine/GSX86TST.DSK  DRI's GSX-86 test suite (TESTGIOS, MODETEST, SCRN*)
#
# upstream/ is gitignored apart from its README.md, which gives each archive's
# source, what is wrong with some of them, and the licences. Every archive and
# every file taken from one is checked against a pinned SHA-256, and any
# mismatch is an error. Files already present and correct are kept, so
# re-running is cheap.
#
#   upstream/<archive>     the archives, as downloaded
#   upstream/GSX86/        the files for GSX86.DSK
#   upstream/GSX86TST/     the files for GSX86TST.DSK
#
# The five Unofficial CP/M Web Site zips and seasip's GSXTEST download on
# their own. winworldpc.com's DR Graph and DR Draw archives have no stable
# download URL, so they come only from a local collection laid out like the
# owner's (GSX-86/, GSX-86-V1.3/, DR_Graph/, DR_Draw/), given with --from.
# With --from, every archive is copied from there, and nothing is downloaded.
#
# Needs curl, unzip and 7z (p7zip).
#
# Usage: fetch_upstream.sh [--from <collection-dir>]
set -euo pipefail

FROM=""
case "${1:-}" in
  "") ;;
  --from) FROM="${2:?--from needs a directory}"; [ $# -eq 2 ] || { echo "Usage: $0 [--from DIR]" >&2; exit 1; } ;;
  *) echo "Usage: $0 [--from DIR]" >&2; exit 1 ;;
esac

REPO_ROOT="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"
UP="$REPO_ROOT/tools/pascal100/upstream"
mkdir -p "$UP"

# The archives: cache name, path under --from, URL ("-" = local only), SHA-256.
# The cpm.z80.de URLs are the Unofficial CP/M Web Site's "download/" links
# (retroarchive.org mirrors the same files, over http only). All were checked
# against the local collection by size on 2026-12-12 (HEAD requests).
archives=(
  "gsx8613b.zip|GSX-86/gsx8613b.zip|http://www.cpm.z80.de/download/gsx8613b.zip|6409f775a3a2fae99062f10f4eb9e507eee44c4e1378ca52364aa943a8cb5ecb"
  "gsx-tst.zip|GSX-86/gsx-tst.zip|http://www.cpm.z80.de/download/gsx-tst.zip|617c585a2f765d31046824e013836e587452fd13c45bfa86374fcd33c911252b"
  "test_v1.zip|GSX-86-V1.3/test_v1.zip|http://www.cpm.z80.de/download/test_v1.zip|91ef0dad635a0df0dd12e407b0c4ca65056b2d54649595a3e31c2c3afa74ae7b"
  "screen.zip|GSX-86-V1.3/screen.zip|http://www.cpm.z80.de/download/screen.zip|4e1bc36820849d800971a8790508c5fc6e6ccf61265ed389b866307bf3f1cc83"
  # John Elliott updates GSXTEST now and then; a new upload fails this pin.
  # It is the same file as tools/altairsim/upstream/gsxtest.zip (GSX-80 side).
  "gsxtest.zip|GSX-86/gsxtest.zip|https://seasip.info/Cpm/software/GSXTEST.ZIP|012c9f154a62c30d6e7e65c6c6c3c6ab716f9fa3564110a0e574ed586e4e9760"
  "drgraph-ti.7z|DR_Graph/DR-Graph 1.0 [TI Professional Computer] (5.25-320K).7z|-|131158effdf461d87681b594dd6c3c0ee4f9a3023ca4bf907d10287f8d703ce4"
  "drdraw-ncr.7z|DR_Draw/DR-Draw for CPM-86 [NCR Decision Mate V] (5.25-320k).7z|-|0cfd8a7614f9758a4357701fa64ea008aa55a7bbabe5f62cc03ec63a9143ce17"
)

# The files: disk dir, archive, name in the archive, CP/M name, SHA-256.
# drgraph-ti's are in "Files/disk02/" (the CP/M-86 disk); drdraw-ncr's in
# "Files/drdraw.zip", a zip inside the 7z (its IBM-configured copy has the
# same program files). Names are uppercased on the disk.
files=(
  "GSX86|gsx8613b.zip|GRAPHICS.CMD|GRAPHICS.CMD|5dd0d65e5a6edb4354d08819cc7afb7a000f86ccfc23e28f9eae069f1e14c16f"
  "GSX86|gsxtest.zip|gsxtest.cmd|GSXTEST.CMD|82e81c61fff2c67776db9c846165680c6c7e8519a0b6dbcfa5e6525aed87ec39"
  "GSX86|gsxtest.zip|gsxtest.txt|GSXTEST.TXT|d1be58b47f1d9718526f9b34d884799aa8632744a7d425bbdab73fa78b6c936f"
  "GSX86|gsxtest.zip|COPYING|GSXTEST.LIC|2744c3723a324431a306621ee323b94dce746b07d273cb9c1f3ca97b0e7c0de6"
  "GSX86|drgraph-ti.7z|GRAPH.CMD|GRAPH.CMD|1c12b6457da32837e8d85e6b9cbd74a4a9839573f1363b4c9dfae640e545aa77"
  "GSX86|drgraph-ti.7z|GRAPHY.MNU|GRAPHY.MNU|5bbcc45e4c5cf3c09e10fcc4bd8fa08e00fc95f2a0dc27d6b7dca42f19514766"
  "GSX86|drgraph-ti.7z|GRAPHZ.TBL|GRAPHZ.TBL|d4448baeae4eed3654aea3c5e7ee0b4907227cdac71b264b2615fe4a2e3923e2"
  "GSX86|drgraph-ti.7z|SAMPLE.DAT|SAMPLE.DAT|c3db7d7d3c811ac2e3818b0bc44e98a0d1958ec32e56fc2668ce302dec1ac069"
  "GSX86|drgraph-ti.7z|RUN.CMD|RUN.CMD|71af4120ecefc5b8d2292a138da470973b020d2d3b72137e6156bb9a0c618bc9"
  "GSX86|drdraw-ncr.7z|DRAW.CMD|DRAW.CMD|aac4c8c5b7ad5792bc14b911a59e656e9243a8337e37ca039245547602678bf3"
  "GSX86|drdraw-ncr.7z|DRAW.001|DRAW.001|c6644b77e077752bc6ae316e8148d62a082b18a41fd33c6fc636cd7925ad8e5c"
  "GSX86|drdraw-ncr.7z|DRAW.002|DRAW.002|4ffe57b11aee9955df22df45bd386ab4d5ca030771a8cbe4070efc1435f151e3"
  "GSX86|drdraw-ncr.7z|DRAW.003|DRAW.003|c329e85f9a102cff4b9266c079dc0d1434fe60a903f2a7c09e92cc0b20ee864d"
  "GSX86|drdraw-ncr.7z|DRAW.004|DRAW.004|113f0c1c425c131db19cd8ef01d8dddf8a7dd37c323f95040ffe5771a5cb14a0"
  "GSX86|drdraw-ncr.7z|DRAW.005|DRAW.005|6ce9bdd87c4f53ff0f398a464ac67d8717316bf6a2471dfa6cc698475b015e95"
  "GSX86|drdraw-ncr.7z|DRAW.006|DRAW.006|5063b5ac14aa1c5dc7016a295e92134b4fd9aee55a23ee282992962eacb66a2b"
  "GSX86|drdraw-ncr.7z|DRAW.007|DRAW.007|7e92827a66eddb94c6c92987da24411392be5208a1fbc24fd1b900b1437401ac"
  "GSX86|drdraw-ncr.7z|DRAW.008|DRAW.008|d959277b8ff0e44bc5d6ae56579fffb7532b2eb2cfb0bf9c7e6b1aad908ac714"
  "GSX86|drdraw-ncr.7z|DRAW.BIN|DRAW.BIN|fe1ea715dabbb79ed8c6609f4ce1b6d113bfd1ccff3b90e01ef4df3d62ce9a53"
  "GSX86|drdraw-ncr.7z|FONTB.BIN|FONTB.BIN|ff8a1f5a43c8081d098fe2bb7670593cad590f0b907132952049a3fb40fdd5c2"
  "GSX86|drdraw-ncr.7z|FONTC.BIN|FONTC.BIN|053c8fb09ee4f6edf31e8486ad469b70fe853d5703fabec99b6be740643de84d"
  "GSX86|drdraw-ncr.7z|DRMSG40.TXT|DRMSG40.TXT|31b147fbcb52250c9ba73ba984fea167069b59810c38523c5a8ce3110598c64d"
  "GSX86|drdraw-ncr.7z|DRMSG80.TXT|DRMSG80.TXT|14e9af1196512081755ea45f98a1b950cded8aecc28006fe0ab8d7b078929e8d"
  "GSX86|drdraw-ncr.7z|T1.PIX|T1.PIX|6255f1c674458c907de6f146f86bdabb79cdbc126a8b647af4e6126d2eba473a"
  "GSX86|drdraw-ncr.7z|TEST1.PIX|TEST1.PIX|1287fc26bac6b6f35e1038ff15a1ce721fa3e13b0b512a73609b1a0894044523"
  # The test suite. SCRN01-10 come from the 1.3 set's Test Suite Vol 1. Vol 2
  # (test_v2.zip) is broken -- its TEST2.SUB is 256 bytes of 8086 code and it
  # has no SCRN files -- so SCRN11-29, X0, X1 and a good TEST2.SUB come from
  # gsx-tst.zip, a different build of the same suite. Vol 3 (test_v3.zip) is
  # damaged too: every file in it, TESTGIOS, MODETEST and RUBAND included, is
  # scrambled, with no CMD header. So those and RUBAND.DOC also come from
  # gsx-tst.zip. Its SCRN20A, 20B and 21-23 (and the TEST3.SUB that runs
  # them) would not fit on the disk with the rest, so they are left out.
  "GSX86TST|test_v1.zip|GSXTESTS.SUB|GSXTESTS.SUB|738c8f0d629f28482cedea0311a9d8217b133c646069b7ffdd39bf0394648905"
  "GSX86TST|test_v1.zip|RUN.CMD|RUN.CMD|c482b5bce24a1ab9666d43087b64ca8e0616c42dfdc761db3938e7ddce2c8c20"
  "GSX86TST|test_v1.zip|SCRN01.CMD|SCRN01.CMD|8697355b481336438cc254b8a59daf6715d325fb4b635eb8d6b392ddfc73c665"
  "GSX86TST|test_v1.zip|SCRN02.CMD|SCRN02.CMD|73b293b6dc7f530837e90111dc37710502dc9c0573944929a936c6b1a3293bd7"
  "GSX86TST|test_v1.zip|SCRN03.CMD|SCRN03.CMD|c87631f59b40047afec7fdaeba7c85366bed8f2aff490bd1c02b6e30982f2381"
  "GSX86TST|test_v1.zip|SCRN04.CMD|SCRN04.CMD|2c426db6149c76c8b20ba11a44b7bbfb75367bc3e5b512678e3a183aa0c24846"
  "GSX86TST|test_v1.zip|SCRN05.CMD|SCRN05.CMD|4ae2aee13738292c5673715cc25dd691794d1733ac64ca4214583d8fac09bead"
  "GSX86TST|test_v1.zip|SCRN07.CMD|SCRN07.CMD|fab4b0b7ea20a768ef098152e1f1f5cf2c0526dab4c61d1347baf5da43aee7b5"
  "GSX86TST|test_v1.zip|SCRN08.CMD|SCRN08.CMD|a7afb9b33ee7017fefe25aa0d3d195cc41e0e1bf170996624b1f44b83d30b8d1"
  "GSX86TST|test_v1.zip|SCRN09.CMD|SCRN09.CMD|5c079104ba339885d6544f0751f4229d77257dcb8fef8e425b1c4ec495374593"
  "GSX86TST|test_v1.zip|SCRN10.CMD|SCRN10.CMD|96a61df848aa122c1ffe924c8e72aa737a13159a39428b244985a0722d39f81e"
  "GSX86TST|test_v1.zip|TEST1.SUB|TEST1.SUB|fed996ec21d1f203fdec44a25808a4897a47166ee13e383b5a36663d3cbb720d"
  "GSX86TST|gsx-tst.zip|TESTGIOS.CMD|TESTGIOS.CMD|d2f9c6f8a9d4a12b11124d2b63bc0f6730b119fa64d94d6e69c5f3a4f0e4db6a"
  "GSX86TST|gsx-tst.zip|MODETEST.CMD|MODETEST.CMD|031bdd4f5c03ee359cda53f8db53d3a55a41b1ee38b8ac131be85259186bed41"
  "GSX86TST|gsx-tst.zip|RUBAND.CMD|RUBAND.CMD|e235a61f12a94ac2ddebc07e75ecfaf264727be5dc8514e052131e6a1222bc85"
  "GSX86TST|gsx-tst.zip|RUBAND.DOC|RUBAND.DOC|99a3a4cdce3378a89a60590099604431dcee5e359f5dac089888466b191bd558"
  "GSX86TST|gsx-tst.zip|SCRN11.CMD|SCRN11.CMD|c8f256bb2528f9b9d5a295a3aa653938c95871f87d79d72dd8533b4bafb772b7"
  "GSX86TST|gsx-tst.zip|SCRN12.CMD|SCRN12.CMD|fe5b9458226bed594fd485efe8a895be697d9df81b2ffad72726fe980496220d"
  "GSX86TST|gsx-tst.zip|SCRN13.CMD|SCRN13.CMD|1678d379ba067cdc8e0d444aa882290181f1e202e817903860fb897b11fa54ea"
  "GSX86TST|gsx-tst.zip|SCRN14.CMD|SCRN14.CMD|a47554e6188861d5318468e4e36a7a8b2b352265dd947db026055d273c83c8ab"
  "GSX86TST|gsx-tst.zip|SCRN15.CMD|SCRN15.CMD|ce9ec95640b30c9b236a782a4309ae5da30a313371b26d4258a2d6b2f2f55258"
  "GSX86TST|gsx-tst.zip|SCRN19.CMD|SCRN19.CMD|15497277647fb240d488ca373adcc904e565b5666f376d76d5ec24465f077899"
  "GSX86TST|gsx-tst.zip|SCRNX0.CMD|SCRNX0.CMD|d992dc1718036cd75522f0844adb18c6178881ab0a2ef1fe82b8b6f6afa8b319"
  "GSX86TST|gsx-tst.zip|SCRNX1.CMD|SCRNX1.CMD|57e27cfbf37e3111d7c034fe12548f1e7d6471cae70ecaa30282aaf33de66d07"
  "GSX86TST|gsx-tst.zip|SCRN24.CMD|SCRN24.CMD|ac8105568067bbef348317c5325a353aa001605e87f813b6deb83c422f09fbe0"
  "GSX86TST|gsx-tst.zip|SCRN25.CMD|SCRN25.CMD|34dbf757c0477eb03198e45fa403b549b9337c935bfe33b2389d7369fcb1e531"
  "GSX86TST|gsx-tst.zip|SCRN26.CMD|SCRN26.CMD|f2937558d582ef91793200c3c1101c9e9fae699b8895affffc056e5474f5915b"
  "GSX86TST|gsx-tst.zip|SCRN27.CMD|SCRN27.CMD|b0d0c6832e6b07f7a5ea15fcf6e9514718419f8712a14ddcafad70e49644d2c5"
  "GSX86TST|gsx-tst.zip|SCRN28.CMD|SCRN28.CMD|22987f5a8bd10bd8eac09fcd97dd3abc4e71aaa9c72e14237a9d6fc52885711b"
  "GSX86TST|gsx-tst.zip|SCRN29.CMD|SCRN29.CMD|156a656ad3f2036bcec523f86a4fc8c7b1c374eccc105c5be878480cab3e1054"
  "GSX86TST|gsx-tst.zip|TEST2.SUB|TEST2.SUB|0b6dcc86c3785d2764f706b18daf1d84d5cc02bd9c1cf0aa2cc3b1e21e8f8525"
  "GSX86TST|screen.zip|TSTSUITE.DOC|TSTSUITE.DOC|afe52acee889f9f12746fbfa9a797c69a80dedc23ed6d2981da06bc64b34a7c0"
)

sha_of() { sha256sum "$1" | cut -d' ' -f1; }

fail() { echo "fetch_upstream.sh: $*" >&2; exit 1; }

for a in "${archives[@]}"; do
  IFS='|' read -r name rel url want <<<"$a"
  dest="$UP/$name"
  if [ -f "$dest" ] && [ "$(sha_of "$dest")" = "$want" ]; then
    continue
  fi
  rm -f "$dest"
  if [ -n "$FROM" ]; then
    [ -f "$FROM/$rel" ] || fail "$FROM/$rel not found"
    cp "$FROM/$rel" "$dest.part"
  elif [ "$url" = "-" ]; then
    fail "$name has no download URL (winworldpc.com); give the collection with --from DIR"
  else
    echo "  fetching $url"
    curl -fsSL --retry 2 -o "$dest.part" "$url" || fail "download of $url failed"
  fi
  got="$(sha_of "$dest.part")"
  [ "$got" = "$want" ] || { rm -f "$dest.part"; fail "$name: SHA-256 $got, expected $want"; }
  mv "$dest.part" "$dest"
  echo "  $name ok"
done

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Unpack each archive once, into $TMP/<archive>/, flattened to the directory
# its files come from.
unpack() {
  local name="$1" out="$TMP/$1"
  [ -d "$out" ] && return 0
  mkdir -p "$out/x"
  case "$name" in
    *.zip) unzip -q -o "$UP/$name" -d "$out/x" ;;
    drgraph-ti.7z)
      7z x -y -o"$out/x" "$UP/$name" >/dev/null
      cp "$out"/x/*/Files/disk02/* "$out/" ;;
    drdraw-ncr.7z)
      7z x -y -o"$out/x" "$UP/$name" >/dev/null
      unzip -q -o "$out"/x/*/Files/drdraw.zip -d "$out/" ;;
  esac
  if [ "${name##*.}" = "zip" ]; then
    find "$out/x" -type f -exec cp {} "$out/" \;
  fi
}

for f in "${files[@]}"; do
  IFS='|' read -r disk arch inner cpm want <<<"$f"
  dest="$UP/$disk/$cpm"
  mkdir -p "$UP/$disk"
  if [ -f "$dest" ] && [ "$(sha_of "$dest")" = "$want" ]; then
    continue
  fi
  unpack "$arch"
  [ -f "$TMP/$arch/$inner" ] || fail "$inner not in $arch"
  got="$(sha_of "$TMP/$arch/$inner")"
  [ "$got" = "$want" ] || fail "$arch:$inner: SHA-256 $got, expected $want"
  cp "$TMP/$arch/$inner" "$dest"
done

# Nothing else may sit in the disk directories: the disks take every file there.
for disk in GSX86 GSX86TST; do
  for p in "$UP/$disk"/*; do
    n="$(basename "$p")"
    printf '%s\n' "${files[@]}" | grep -q "^$disk|[^|]*|[^|]*|$n|" || fail "stray file $p"
  done
done
echo "  upstream/GSX86 and upstream/GSX86TST checked ($(ls "$UP/GSX86" | wc -l) + $(ls "$UP/GSX86TST" | wc -l) files)"
