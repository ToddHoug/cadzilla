REM SPDX-License-Identifier: GPL-3.0-or-later
REM Copyright (C) 2026 Todd Houg
REM The dos86 build: tools/dos86/dosbuild.py runs each line in DOSBox.
RASM86 PRINT
RASM86 DHELLO86
LINKCMD DHELLO86,PRINT
