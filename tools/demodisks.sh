#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Todd Houg
#
# Make every CADzilla demo machine in the gitignored demodisk/: the 8080 and
# Z80 machines (tools/demodisk.py), the GSX-80 machine (tools/gsxdemodisk.py),
# and the x86 and GSX-86 machines (tools/demodisk86.py). demodisk/README.md
# lists them. Arguments (--build, --verbose) go to all three scripts.
#
#     tools/demodisks.sh [--build] [--verbose]
#
# Stops at the first script that fails, with its exit status.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
"$here/demodisk.py" "$@"
"$here/gsxdemodisk.py" "$@"
"$here/demodisk86.py" "$@"
