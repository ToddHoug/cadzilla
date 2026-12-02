/*
 * SPDX-License-Identifier: GPL-3.0-or-later
 * Copyright (C) 2026 Todd Houg
 *
 * arctest.c -- ARCTEST, which AARCs never end on the real HD63484?
 *
 * On the real board an AARC sometimes never ends: CED stays clear and the
 * chip goes round a full circle for ever (memory acrtc-aarc-never-ends,
 * dxfview's README "Arcs"). altairsim models none of it. ARCTEST draws a
 * battery of small AARCs, one per 24-pixel cell of a 1024x768 screen, and
 * after each waits for the command to end, for at most about 50 ms
 * (aw_wait, ARCIO.Z88). An arc that hasn't ended by then is aborted (ABT),
 * marked with a red dot at its centre, and reported on the console:
 *
 *   H r2 sx sy ex ey d sr
 *
 * r2 = sx^2 + sy^2, S = (sx,sy) the start (the CP) and E = (ex,ey) the end,
 * both relative to the centre, y up; d = L (counter-clockwise, CZ_DIR_CCW)
 * or R (clockwise); sr = the status register at the timeout, in hex.
 *
 *   ARCTEST K [ox oy]       the known cases (below), each at the four
 *                           centre parities from ox,oy, twice; a line for
 *                           every arc, "ok" or "HUNG"
 *   ARCTEST G r ...         the radius mode, for each r (3..190): bigger
 *                           arcs round the screen's centre, E far inside
 *                           and outside the circle too (radius())
 *   ARCTEST S lo hi [ox oy] the sweep: every lattice S with lo <= r2 <= hi
 *                           (2..100), every lattice E within a pixel of
 *                           S's circle (| |E| - |S| | <= 1, E = S too),
 *                           both directions; an H line per hang and a
 *                           summary line per r2
 *
 * ox,oy (0..3) move every centre by that much, to try the other pixel
 * parities. Any key stops the sweep at the end of an r2.
 *
 * The board's port rules: every ACRTC access is cz88gfx's (CZPORT) but the
 * status read, whose IN picks a safe copy of itself (ARCIO.Z88); build.sh
 * runs tools/chkio.py on the linked program. The BIOS's own console
 * IN/OUTs can upset the ACRTC's address register, so every line printed
 * is followed by cz_abort(), which leaves AR = 0 again (the chip is idle
 * then anyway).
 */
#include <stdio.h>
#include <stdlib.h>
#include <cpm.h>
#include <cz88gfx.h>

#define TMO     820             /* aw_wait passes: about 50 ms at 2 MHz */
#define CELL    24              /* a cell per arc; radius <= 11 fits */
#define ORGX    16
#define ORGY    16
#define COLS    41              /* 16 + 41 * 24 = 1000 */
#define ROWS    31              /* 16 + 31 * 24 = 760 */

#define ARCCOL  (CZ_WHITE + CZ_BRIGHT)
#define HUNGCOL (CZ_RED + CZ_BRIGHT)

extern unsigned char aw_sr(void);
extern unsigned int aw_wait(unsigned int n) __z88dk_fastcall;

static int ox, oy;              /* the centre offset */
static int col, row;            /* the next cell */
static unsigned int narcs, nhung, nerr;
static unsigned char lastsr;

/* The known cases: sx, sy, ex, ey, dir. The first two hung in DXFVIEW on
 * board B; the third is the arc the second was cut from (it drew). Each is
 * also run backwards: from E round to S the other way. */
static int known[][5] = {
    {  7, -4, -5, -7, CZ_DIR_CCW },     /* r2 65, 264 deg, E 0.5 px out */
    {  2,  4, -2,  4, CZ_DIR_CCW },     /* r2 20, 53 deg, E on the circle */
    {  4,  1, -2,  4, CZ_DIR_CCW },     /* r2 17, 103 deg: drew */
};
#define NKNOWN  (sizeof(known) / sizeof(known[0]))

/* After anything printed: the BIOS's IN/OUTs may have moved AR */
static void fixar(void)
{
    cz_abort();
}

static void nextcell(void)
{
    if (++col == COLS) {
        col = 0;
        if (++row == ROWS) {
            row = 0;
            cz_cls(0);
        }
    }
}

/* Draw one arc in the next cell: 0 = it ended, 1 = it hung (aborted),
 * 2 = it ended with a command error. Stops the program if an abort
 * doesn't bring the chip back. */
static int arcat(int xc, int yc, int sx, int sy, int ex, int ey,
                 unsigned char dir)
{
    unsigned int r;

    cz_move(xc + sx, yc + sy);
    cz_wait();
    cz_arc(xc, yc, xc + ex, yc + ey, dir);
    r = aw_wait(TMO);
    lastsr = r & 0xFF;
    ++narcs;
    if (r & 0x100) {
        ++nhung;
        cz_abort();
        r = aw_wait(TMO);
        if (r & 0x100) {
            cz_abort();
            r = aw_wait(TMO);
            if (r & 0x100) {
                printf("ABT didn't end it: SR %02X; stopping\n", r & 0xFF);
                exit(1);
            }
        }
        cz_color(HUNGCOL);
        cz_dot(xc, yc);
        cz_color(ARCCOL);
        return 1;
    }
    if (r & CZ_SR_CER) {
        ++nerr;
        cz_abort();
        return 2;
    }
    return 0;
}

/* The same in the next cell of the grid */
static int arc(int sx, int sy, int ex, int ey, unsigned char dir)
{
    int xc, yc;

    xc = ORGX + CELL / 2 + col * CELL + ox;
    yc = ORGY + CELL / 2 + row * CELL + oy;
    nextcell();
    return arcat(xc, yc, sx, sy, ex, ey, dir);
}

static char dirch(unsigned char dir)
{
    return dir == CZ_DIR_CW ? 'R' : 'L';
}

static void knowncases(void)
{
    int i, p, rep, sx, sy, ex, ey, res;
    unsigned char dir;
    int ox0, oy0;

    ox0 = ox;
    oy0 = oy;
    for (i = 0; i < NKNOWN; ++i) {
        for (rep = 0; rep < 2; ++rep) {     /* forwards, backwards */
            if (rep == 0) {
                sx = known[i][0]; sy = known[i][1];
                ex = known[i][2]; ey = known[i][3];
                dir = known[i][4];
            } else {
                sx = known[i][2]; sy = known[i][3];
                ex = known[i][0]; ey = known[i][1];
                dir = known[i][4] ^ 1;
            }
            for (p = 0; p < 8; ++p) {       /* 4 parities, twice */
                ox = ox0 + (p & 1);
                oy = oy0 + ((p >> 1) & 1);
                res = arc(sx, sy, ex, ey, dir);
                printf("K %d %d %d %d %c at %d,%d: %s %02X\n",
                       sx, sy, ex, ey, dirch(dir), ox, oy,
                       res == 1 ? "HUNG" : res == 2 ? "CER" : "ok", lastsr);
                fixar();
            }
        }
    }
    ox = ox0;
    oy = oy0;
}

static int rsqrt(int n)
{
    int r;

    r = 0;
    while ((r + 1) * (r + 1) <= n)
        ++r;
    return r;
}

/* Is |E| within a pixel of r = sqrt(s2)?  (r-1)^2 <= e2 <= (r+1)^2, i.e.
 * e2 - s2 - 1 <= 2r and s2 + 1 - e2 <= 2r, squared when positive. */
static int within(int s2, int e2)
{
    int d;
    unsigned int dd, lim;

    lim = 4 * s2;
    d = e2 - s2 - 1;
    if (d > 0) {
        dd = d;
        if (dd * dd > lim)
            return 0;
    }
    d = s2 + 1 - e2;
    if (d > 0) {
        dd = d;
        if (dd * dd > lim)
            return 0;
    }
    return 1;
}

static int sweep(int lo, int hi)
{
    int s2, sx, sy, ex, ey, e2, m, res;
    unsigned char dir;
    unsigned int a0, h0;

    for (s2 = lo; s2 <= hi; ++s2) {
        a0 = narcs;
        h0 = nhung;
        m = rsqrt(s2) + 2;
        for (sy = -10; sy <= 10; ++sy)
            for (sx = -10; sx <= 10; ++sx) {
                if (sx * sx + sy * sy != s2)
                    continue;
                for (ey = -m; ey <= m; ++ey)
                    for (ex = -m; ex <= m; ++ex) {
                        e2 = ex * ex + ey * ey;
                        if (!within(s2, e2))
                            continue;
                        for (dir = 0; dir < 2; ++dir) {
                            res = arc(sx, sy, ex, ey, dir);
                            if (res) {
                                printf("%c %d %d %d %d %d %c %02X\n",
                                       res == 1 ? 'H' : 'E', s2, sx, sy,
                                       ex, ey, dirch(dir), lastsr);
                                fixar();
                            }
                        }
                    }
            }
        if (narcs != a0) {
            printf("R2 %d: %u arcs, %u hung\n", s2, narcs - a0, nhung - h0);
            fixar();
        }
        if (bdos(CPM_ICON, 0)) {    /* a key: stop here */
            bdos(CPM_RCON, 0);
            fixar();
            printf("stopped after r2 %d\n", s2);
            fixar();
            return s2;
        }
        fixar();
    }
    return hi;
}

/* cos(5k degrees) * 128, k = 0..71 */
static int cos128[72] = {
    128, 128, 126, 124, 120, 116, 111, 105, 98, 91, 82, 73, 64, 54, 44,
    33, 22, 11, 0, -11, -22, -33, -44, -54, -64, -73, -82, -91, -98, -105,
    -111, -116, -120, -124, -126, -128, -128, -128, -126, -124, -120, -116,
    -111, -105, -98, -91, -82, -73, -64, -54, -44, -33, -22, -11, 0, 11,
    22, 33, 44, 54, 64, 73, 82, 91, 98, 105, 111, 116, 120, 124, 126, 128
};

/* round(r * c / 128), half away from zero, without a signed shift */
static int scale(int r, int c)
{
    long v;

    v = (long)r * c;
    if (v < 0)
        return -(int)((-v + 64) / 128);
    return (int)((v + 64) / 128);
}

/* The radius mode: one big arc at a time round the screen's centre.
 * S at r and every 30 degrees; E every 10 degrees at r/2, r-2, r-1, r,
 * r+1, r+2 and 2r; both directions. r = 3..190. A line per hang: as
 * the sweep's, but "G r sx sy ex ey d sr" (r the nominal radius; R^2 is
 * sx^2 + sy^2). */
static void radius(int r)
{
    int a, b, k, sx, sy, ex, ey, re, res, xc, yc;
    unsigned char dir;
    unsigned int a0, h0;
    int rs[7];

    rs[0] = r / 2; rs[1] = r - 2; rs[2] = r - 1; rs[3] = r;
    rs[4] = r + 1; rs[5] = r + 2; rs[6] = 2 * r;
    a0 = narcs;
    h0 = nhung;
    xc = 512 + ox;
    yc = 384 + oy;
    for (a = 0; a < 72; a += 6) {
        sx = scale(r, cos128[a]);
        sy = scale(r, cos128[(a + 54) % 72]);
        cz_cls(0);
        for (b = 0; b < 72; b += 2)
            for (k = 0; k < 7; ++k) {
                re = rs[k];
                ex = scale(re, cos128[b]);
                ey = scale(re, cos128[(b + 54) % 72]);
                for (dir = 0; dir < 2; ++dir) {
                    res = arcat(xc, yc, sx, sy, ex, ey, dir);
                    if (res) {
                        printf("%c %d %d %d %d %d %c %02X\n",
                               res == 1 ? 'G' : 'E', r, sx, sy, ex, ey,
                               dirch(dir), lastsr);
                        fixar();
                    }
                }
            }
    }
    printf("R %d: %u arcs, %u hung\n", r, narcs - a0, nhung - h0);
    fixar();
}

static void usage(void)
{
    printf("ARCTEST K [ox oy]        the known cases\n");
    printf("ARCTEST S lo hi [ox oy]  sweep r2 lo..hi (2..100)\n");
    printf("ARCTEST G r ...          radii r (3..190), E in and out\n");
}

int main(int argc, char **argv)
{
    int lo, hi, a;
    char mode;

    printf("ARCTEST: which AARCs never end?\n");
    if (argc < 2) {
        usage();
        return 0;
    }
    mode = argv[1][0];
    a = 2;
    if (mode == 'S') {
        if (argc < 4) {
            usage();
            return 0;
        }
        lo = atoi(argv[2]);
        hi = atoi(argv[3]);
        if (lo < 1)
            lo = 1;
        if (hi > 100)
            hi = 100;
        a = 4;
    } else if (mode == 'G') {
        if (argc < 3) {
            usage();
            return 0;
        }
        a = argc;                   /* every argument is a radius */
    } else if (mode != 'K') {
        usage();
        return 0;
    }
    if (argc > a + 1) {
        ox = atoi(argv[a]) & 3;
        oy = atoi(argv[a + 1]) & 3;
    }

    cz_init(CZ_M1K);
    cz_color(ARCCOL);
    col = row = 0;

    if (mode == 'K')
        knowncases();
    else if (mode == 'G') {
        for (a = 2; a < argc; ++a) {
            lo = atoi(argv[a]);
            if (lo >= 3 && lo <= 190)
                radius(lo);
        }
    } else {
        printf("sweep r2 %d..%d, centre +%d,+%d\n", lo, hi, ox, oy);
        fixar();
        sweep(lo, hi);
    }
    printf("Done: %u arcs, %u hung, %u CER\n", narcs, nhung, nerr);
    fixar();
    return 0;
}
