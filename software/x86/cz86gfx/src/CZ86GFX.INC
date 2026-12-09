; SPDX-License-Identifier: GPL-3.0-or-later
; Copyright (C) 2026 Todd Houg
;
; CZ86GFX.INC -- cz86gfx, the x86 CADzilla graphics library: equates
;
; INCLUDE it from a RASM86 module (RASM86 has no macros, so unlike czgfx
; this header holds only equates; the library is called directly).
; The file ends in a Ctrl-Z, which RASM86 needs to stop reading an
; INCLUDE file. Keep it when editing.
;
; Register conventions (the 8086 map of czgfx's):
;   - X arguments go in BX, Y arguments in CX, colors and command
;     bytes in AL, a 16-bit value in AX, a table at DS:SI
;   - every routine preserves BX, CX, SI, DI, BP, DS and ES unless its
;     entry says otherwise; AX, DX and the flags are always clobbered
;   - small model: near CALLs, the library's data in the data group
;   - the ACRTC FIFO and control registers take a word OUT DX,AX in
;     16-bit MPU mode, bytes in 8-bit mode (SW1-6); CZINIT finds out
;     which (CZBUS). Every port access is in CZPORT.A86
;
CZ86VER EQU     0108H           ;1.8
;
; ---- the host bus (CZHBUS, CZBUS) ----
;
CZHB8   EQU     1               ;8-bit MPU mode: byte I/O to the data port
CZHB16  EQU     2               ;16-bit MPU mode: word I/O to the data port
CZEBUS  EQU     1               ;CZINIT/CZBUS error: neither works
;
;
; ---- board I/O map: one 8-port block, base set by SW1-1..SW1-5 ----
;
CZBASE  EQU     70H
ACRSR   EQU     CZBASE+0        ;ACRTC RS=0: address reg (W) / status (R)
MODEREG EQU     CZBASE+1        ;board MODE register (write only)
ACRDAT  EQU     CZBASE+2        ;ACRTC RS=1: control reg data / FIFO
DACADR  EQU     CZBASE+4        ;Bt453 address register
DACPAL  EQU     CZBASE+5        ;Bt453 color palette RAM (R,G,B)
DACOVL  EQU     CZBASE+7        ;Bt453 overlay colors (R,G,B)
;
; ---- MODE register bits (write-only: CZMREG keeps its value) ----
;
MDAMOD  EQU     04H             ;interleaved access (U48 divides by 4)
MDOLEN  EQU     08H             ;overlay shown
MDOLSL  EQU     10H             ;overlay half a CHR screen draws (A16)
;
; ---- ACRTC status register bits ----
;
SRWFE   EQU     01H             ;write FIFO empty
SRWFR   EQU     02H             ;write FIFO ready (not full)
SRRFR   EQU     04H             ;read FIFO ready (holds a byte)
SRCED   EQU     20H             ;command end
SRARD   EQU     40H             ;area detect (AREA modes; RPR/ABT clear)
SRCER   EQU     80H             ;command error
;
; ---- ACRTC command high bytes ----
;
; A drawing command's low byte is the drawing mode, AREA COL OPM
; (below), which the library keeps in CZDM and adds to every drawing
; command it sends. AMOVE/RMOVE take no mode.
;
OPMOVE  EQU     80H             ;AMOVE  X,Y
OPRMOV  EQU     84H             ;RMOVE  dX,dY
OPLINE  EQU     88H             ;ALINE  X,Y (end point not drawn)
OPRLIN  EQU     8CH             ;RLINE  dX,dY (end point not drawn)
OPRECT  EQU     90H             ;ARCT   X,Y (CP unchanged)
OPRRCT  EQU     94H             ;RRCT   dX,dY (CP unchanged)
OPAPLL  EQU     98H             ;APLL   n, X1,Y1 .. Xn,Yn (CP = end)
OPAPLG  EQU     0A0H            ;APLG   n, X1,Y1 .. (closes on CP)
OPRPLG  EQU     0A4H            ;RPLG   n, dX1,dY1 .. (each from the last)
OPCRCL  EQU     0A8H            ;CRCL   r (centre CP)
OPELPS  EQU     0ACH            ;ELPS   a,b,dX (centre CP)
OPAARC  EQU     0B0H            ;AARC   Xc,Yc,Xe,Ye (from CP; CP = Pe)
OPRARC  EQU     0B4H            ;RARC   the same relative to CP
OPAEAR  EQU     0B8H            ;AEARC  a,b,Xc,Yc,Xe,Ye
OPREAR  EQU     0BCH            ;REARC  the same relative to CP
OPFRCT  EQU     0C0H            ;AFRCT  X,Y (CP.Y = one past far edge)
OPRFRC  EQU     0C4H            ;RFRCT  dX,dY (likewise)
OPPANT  EQU     0C8H            ;PAINT  (from CP, bounded by EDG)
OPDOT   EQU     0CCH            ;DOT    (the pixel at CP)
OPPTN   EQU     0D0H            ;PTN    SZ (pattern RAM drawn at CP)
OPAGCP  EQU     0E0H            ;AGCPY  Xs,Ys,DX,DY (to CP)
OPRGCP  EQU     0F0H            ;RGCPY  dXs,dYs,DX,DY
OPRD    EQU     44H             ;RD     (the word at RWP to the read FIFO)
CMDDOT  EQU     0CC00H          ;DOT    (whole word, mode 0)
;
; Direction, added to a curve's high byte (CRCL, ELPS, the arcs):
;
DIRCCW  EQU     0               ;counter-clockwise (the default)
DIRCW   EQU     1               ;clockwise
;
; ---- drawing mode: AREA (bits 7-5) + COL (4-3) + OPM (2-0) ----
;
; Operation mode: how the color C being drawn meets the pixel P
; already there. C is CL1 or CL0 (GCOLOR/GBCOL) as the color mode picks.
;
OMREP   EQU     0               ;P = C (replace)
OMOR    EQU     1               ;P = P OR C
OMAND   EQU     2               ;P = P AND C
OMEOR   EQU     3               ;P = P XOR C (twice restores P)
OMEQ    EQU     4               ;P = C where P = CCMP (GCCMP)
OMNE    EQU     5               ;P = C where P <> CCMP
OMLT    EQU     6               ;P = C where P < C
OMGT    EQU     7               ;P = C where P > C
;
; Color mode: what each pattern RAM bit draws (GLDPAT, GLSTYL).
;
CMSEL   EQU     00H             ;1 = CL1, 0 = CL0 (two colors)
CMCL1   EQU     08H             ;1 = CL1, 0 = left alone (transparent)
CMCL0   EQU     10H             ;0 = CL0, 1 = left alone
CMPRAM  EQU     18H             ;pattern RAM direct: a 4x4 color tile
;
; Area mode: against the area rectangle (GAREA; GINIT sets the screen).
;
AMNONE  EQU     00H             ;no checking
AMSTOP  EQU     20H             ;stop at the first pixel outside
AMCLIP  EQU     40H             ;draw only inside
AMCLPD  EQU     60H             ;draw only inside; ARD if any outside
AMSTPI  EQU     0A0H            ;stop at the first pixel inside
;       (the real chip sets no ARD for a stop: compare GGETCP's CP
;       with the end point; and see GGETCP)
AMHOLE  EQU     0C0H            ;draw only outside
AMHOLD  EQU     0E0H            ;draw only outside; ARD if any inside
;
; ---- GCOPY transforms: how the source lands at the destination ----
;
CPNORM  EQU     0               ;as it is
CPMIRY  EQU     1               ;flipped top to bottom
CPMIRX  EQU     2               ;mirrored left to right
CPR180  EQU     3               ;turned 180 degrees
CPTRAN  EQU     4               ;transposed (mirrored in the diagonal)
CPR270  EQU     5               ;turned 90 degrees clockwise
CPR90   EQU     6               ;turned 90 degrees counter-clockwise
CPATRN  EQU     7               ;mirrored in the other diagonal
;
; ---- GPTN directions: rows run SD*45 degrees CCW from +X ----
;
PTSLNT  EQU     8               ;add to slant the rows 45 (not 90)
;
; ---- default palette: index = hue*32 + level (level 0..31) ----
;
ORANGE  EQU     0
BLUE    EQU     32
GREEN   EQU     64
CYAN    EQU     96
RED     EQU     128
MAGENTA EQU     160
YELLOW  EQU     192
WHITE   EQU     224
BRIGHT  EQU     31              ;full brightness level
; ---- overlay colors for CZCOL (GCOLOR in czgfx): bit on / off ----
;
OVSET   EQU     0FFH            ;CZCOL OVSET: draw overlay bits on
OVCLR   EQU     0               ;CZCOL OVCLR: draw them off
;
; ---- text attribute flags (CZTATR) ----
;
TXOPAQ  EQU     1               ;the cell's 0 bits in CL0
