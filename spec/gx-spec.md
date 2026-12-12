# Sun GX (cg6) Graphics Architecture — Programming & Compatibility Specification

Status: draft, reconstructed from primary sources (see §12). Every statement
is tagged where useful with its source; statements marked **[inferred]** are
deductions, **[conflict]** marks disagreements between sources, and
**[unknown]** marks gaps that no examined source resolves.

The machine-readable companion is `spec/gx-registers.yaml` (validated and
expanded by `tools/gxreg.py` into `generated/gx_regs.h`,
`generated/registers.md`, `generated/gx-registers.json`).

---

## 1. Overview

The GX ("cg6", internal code name **Lego**) is an 8-bit pseudo-colour frame
buffer with a 2D rendering accelerator, designed by Curtis Priem at Sun
(manuals v3.0, January 1988; "Lego" = Low End Graphics Option). Products:
GX (SBus and P4 variants),
GXplus (more VRAM: double-buffer capable / larger resolutions), TurboGX and
TurboGXplus (faster revisions). All share the `cgsix` software interface.

Functional units:

| Unit | Chip | Page | Role |
|---|---|---|---|
| FBC | Frame Buffer Controller | user | Rendering engine: DRAW (pattern → fb), FONT (CPU ↔ fb), BLIT (fb → fb); clip window; raster ops; masks; double-buffer control. |
| FHC | (inside FBC) | system | FBC hardware configuration: ID, revision, cache disables, reset, screen width, host byte order. |
| TEC | Transform Engine & Cursor | user | Optional fixed/floating-point 2D/3D coordinate transform and clip check, auto-loading the FBC. |
| THC | (inside TEC) | system | Video timing generator, video enable, vertical-blank interrupt, 32×32×2 hardware cursor. |
| DAC | Brooktree Bt458, or register-compatible Bt467 | system | 256-entry colour LUT + 3 overlay (cursor) colours, read/blink masks. |
| VRAM | | user | 8 bits/pixel frame buffer ("dumb frame buffer", DFB), directly CPU-addressable. |

All register accesses MUST be 32-bit, 32-bit aligned (FBC manual ch.2).

### 1.0 Implementation and performance (original board)

From Priem's papers and the June 1989 Hot Chips deck (§14). Useful for
modelling timing; software does not depend on these numbers.

* FBC: 43,000 gates, 223-pin PGA. 12 state machines, no microcode, 128-bit
  (16-pixel) data path. TEC: 25,500 gates, 95-pin PGA, 64-entry register
  file, 32-bit multiply/accumulate, about 50 MFLOPS.
* VRAM: 32 chips of 64K×4 (1 MiB). PLANEMASK uses the VRAMs' write-per-bit
  feature, so it costs no time.
* FBC clock period: 43 ns. This equals 4 pixels at 92.9405 MHz (43.04 ns), so
  the FBC clock is probably the DAC load clock on that board **[inferred]**.
* 16 pixels per 3 clocks (129 ns) when the destination is not read; 7 clocks
  (301 ns) for read-modify-write raster ops. Clearing 1152×900 thus takes
  about 8.4 ms; Sun quotes 8 ms.
* Object set-up: 2 clocks, 56 comparisons of the four vertices with each
  other, the clip window and the test window, giving 44 status bits.
* Host access to the accelerator: 350–500 ns per cycle on 1989 machines, so
  the CPU is normally the bottleneck.

### 1.1 Conventions: endianness, bit and byte numbering

Hosts: the GX was attached only to big-endian CPUs — MC68020/68030 Sun-3
(3/60, 3/80, 3/470 via P4) and SPARC (sun4 via P4; sun4c/sun4m via SBus). The FBC
nevertheless has an "80386" mode (FHC.CONFIG LITTLE_ENDIAN and CPU fields)
that no shipped Sun software selects.

* **Bit numbering**: bit 31 is the most significant bit of a 32-bit
  register (mask 0x80000000), bit 0 the least significant. This is the
  numbering of the Sun manuals' figures (31 drawn on the left), of every
  explicit hex mask in Sun's headers, and of this document and the YAML.
* **C bitfields**: Sun's headers describe registers as bitfield structs.
  The 68k and SPARC compilers allocate bitfields from the **MSB down**, so
  the first member declared occupies the top bits. `tools/check_bitfields.py`
  lays out all 16 Sun structs under this rule and checks the result against
  the YAML and the hex masks: 137/137 agree. A little-endian compiler
  (e.g. GCC on x86, or for an FPGA soft-core host) allocates bitfields LSB
  first, so **do not reuse Sun's struct definitions on a little-endian
  host**; use the shift/mask macros in `generated/gx_regs.h`. (The 1988
  `lego-thc-reg.h` HCMISC struct sums to 33 bits and is malformed; ignore it.)
* **Byte lanes**: on these big-endian buses, bits 31:24 of a word are the
  byte at the lowest address (word offset +0). Hence:
  * DAC data "in bits 31:24" = the Bt458 sits on byte lane 0; a byte
    access at offset +0 of each DAC port reaches it (Sun uses 32-bit stores
    of `v << 24`). Early boards used the low byte, which is why the 1988
    header says to replicate the byte.
  * VRAM is byte-addressed, one byte per pixel; pixel (x, y) is at
    `0x800000 + y·pitch + x`. A 32-bit load returns pixel x in bits 31:24
    and x+3 in bits 7:0. The dumb frame buffer accepts 8-, 16- and 32-bit
    accesses (sundiag `lego.h` read/write_lego_dfb_{1,2,4}).
  * FONT in COLOR8 uses the same order (bits 31:24 = leftmost pixel X0),
    so an aligned 32-bit word copied from VRAM can be fed to FONT as-is.
* **1-bit data** (FONT COLOR1/HRMONO, PIXELMASK, PATTERN half-words, cursor
  rows) is MSB-first: bit 31 (or bit 15 of a pattern half-word) is the
  leftmost pixel. This matches the Sun memory-pixrect and Sun-3/SPARC
  bitmap convention, so glyph rows can be written without bit reversal.
* In 80386 mode (never used), both the 1-bit order (bit 0 = leftmost) and
  the COLOR8 byte order (bits 7:0 = leftmost) are mirrored (FBC manual
  Figs. 7-4, 7-6, 7-8, 9-7, 9-9).
* The FHC CPU field (10:9) "selects the correct decoding of the size and
  address pins during the Dumb Frame Buffer Emulation" (FBC manual ch.11).
  Every Sun driver writes **CPU=68020 (1) even on SPARC** hosts. Both are
  big-endian, so the difference is presumably only how sub-word transfer
  size is signalled on the P4/SBus interface logic **[inferred; the
  difference between CPU=0 and CPU=1 is undocumented]**.

## 2. Address map

See §8 for the full card map and bus specifics. Within the
FBC/TEC 8 KB region: FBC at +0x0000, TEC at +0x1000. Within the FHC/THC
8 KB region: FHC at +0x0000, THC at +0x1000.

## 3. Rendering model

### 3.1 Coordinates and the vertex registers

The FBC holds four vertices (X0..X3, Y0..Y3; Z0..Z3 carry only clip state)
as 32-bit signed integers at `0x080 + 0x10·n` (X), `+4` (Y), `+8` (Z) — plus
an undocumented COLORn word at `+0xC` **[unknown]**. Their meaning depends on
the command:

| Command | X0,Y0 | X1,Y1 | X2,Y2 | X3,Y3 |
|---|---|---|---|---|
| DRAW | vertex 0 | vertex 1 | vertex 2 | vertex 3 (quad) |
| BLIT | source upper-left | source lower-right | dest upper-left | dest lower-right |
| FONT | left pixel of span (X0), row (Y0) | right pixel of span (X1) | (clip-check only) | (clip-check only) |

All rectangle corners are **inclusive**. Hardware-drawable coordinates must
lie in [-2^14, 2^14-1]; otherwise the object is classified SOFTWARE.

Coordinates are pixels in COLOR8/COLOR1 modes, and subpixels (4×4 per pixel)
in HRMONO mode.

### 3.2 Indexed (chained) vertex entry

Writing an indexed port both computes and stores a vertex and may advance a
2-bit vertex INDEX (readable/settable in MISC bits 5:4, MISC.INDEX_MOD).

* **ABS** ports: stored value = written value + RASTEROFFX/RASTEROFFY.
* **REL** ports: stored value = written value + previous vertex
  (X[INDEX-1], Y[INDEX-1]).
* Always write **Y before X**: the X write is what advances INDEX (for
  RECT, both the X and the Y write advance INDEX).

Registers loaded for INDEX = i (vertex numbers mod 4) — FBC manual Table 3‑1:

| Port pair | X/Y write loads | INDEX++ on X | INDEX++ on Y |
|---|---|---|---|
| IPOINT{ABS,REL}{X,Y} | i, i+1, i+2, i+3 (all four) | yes | no |
| ILINE… | i, i+1, i+2 | yes | no |
| ITRI…  | i, i+1 | yes | no |
| IQUAD… | i | yes | no |
| IRECT… | i, i+1 | yes | yes |

Consequences (this is the "chaining" trick): writing one point to IPOINT
makes all four vertices equal (a point); ILINE replicates the new vertex into
the next two so that the four vertices describe a degenerate quad = the
line from the previous vertex; ITRI similarly for a triangle strip; a
quad takes four IQUAD vertices. Because the vertex file is a ring, no
"reset" is ever needed: Sun draws an n-gon as IPOINT(p0) followed by
IQUAD/ITRI writes, and a polyline as IPOINT(p0) then ILINE(p1), ILINE(p2)…
with a DRAWSTATUS read after each.

IRECT is the clever case: both the Y and the X write advance INDEX, and
each loads two vertices. Writing (Y=y0, X=x0, Y=y1, X=x1) starting at
INDEX 0:

| Write | Loads | INDEX after |
|---|---|---|
| IRECTABSY y0 | Y0 = Y1 = y0 | 1 |
| IRECTABSX x0 | X1 = X2 = x0 | 2 |
| IRECTABSY y1 | Y2 = Y3 = y1 | 3 |
| IRECTABSX x1 | X3 = X0 = x1 | 0 |

giving the quad (x1,y0) (x0,y0) (x0,y1) (x1,y1) — all four corners from two
points — with INDEX back where it started (true for any start INDEX). The
second corner is often written through IRECTREL (width−1, height−1). The Z ports load the clip-Z bits of the same vertices as the
Y port (the manual's table prints "Y" in the Z rows — evidently a typo
**[inferred]**).

Port offsets (FBC): IPOINT 0x800, ILINE 0x840, ITRI 0x880, IQUAD 0x8C0,
IRECT 0x900; ABS +0x00 / REL +0x10; X +0, Y +4, Z +8. The `…COL{R,G,B,A}`
registers at +0x30..0x3C of each group appear in every Sun header but are
undocumented and unused **[unknown]** (probably reserved for a later colour
/ shading variant).

### 3.3 Command issue and status

There are no "go" bits. A command is issued by **reading** a status port:

1. Load attributes (only while the FBC is idle — STATUS.BUSY=0).
2. Load vertices (direct X/Y registers or indexed ports).
3. Read **DRAWSTATUS** (0x014) to DRAW, or **BLITSTATUS** (0x018) to BLIT.
   If bit 31 (EXCEPTION) of the value read is 0, the FBC has accepted and
   started the operation; if 1, **nothing happens** and software must
   either retry (FULL), fall back to software (SOFTWARE), or skip
   (HIDDEN).
4. FONT transfers are issued by accesses to the FONT register (0x01C).

The STATUS register (0x010) contains the same information but reading it
has no side effect. The status bits are recomputed on every write to an
address or clip register.

DRAW_EXCEPTION = DRAW_SOFTWARE | FULL | TEC_EXCEPTION | UNSUPPORTED_ATTR |
ACC_OVERFLOW | TEC_INTERSECT.

BLIT_EXCEPTION = BLIT_SOFTWARE | FULL | UNSUPPORTED_ATTR | ACC_OVERFLOW |
HRMONO.

**FULL** means the internal vertex/command queue cannot accept another
command; **BUSY** means rendering is in progress. Software must wait for
BUSY=0 before (a) writing attribute registers (FCOLOR, BCOLOR, RASTEROP,
PLANEMASK, PIXELMASK, PATTALIGN, PATTERNn — FBC manual ch.9), (b) accessing
the frame buffer memory directly, (c) context switching.

### 3.4 DRAW classification (FBC manual §5.1)

An object is **DRAW_HARDWARE** if it is DRAW_HIDDEN, or it surrounds the clip
window, or all of:
1. not DRAW_HIDDEN;
2. it has only two active edges, i.e. every scan line crosses exactly one
   span. Self-intersecting quads qualify if this holds: the "hourglass"
   (0,0) (100,0) (0,100) (100,100) has two horizontal edges and two crossing
   diagonals, and is drawn by the hardware;
3. all vertices in [-2^14, 2^14-1];
4. one of: (a) all vertices inside the *test window*; (b) it is a line and
   one end point is inside the test window; (c) all X inside the test window
   and the top or bottom vertex inside it; (d) it is an aligned rectangle
   (including horizontal/vertical lines).

Otherwise DRAW_SOFTWARE (software must render, possibly using the FBC for
horizontal spans/rectangles).

**Test window.** A rectangle surrounding the clip window, extended beyond its
edges by programmable distances in x and y (TESTX/TESTY in FHC.CONFIG). Its
purpose is a performance trade-off (Priem, IEEE Micro 1990): walking a long
clipped edge produces no visible pixels, and beyond some distance the host
does better by clipping in software. The size is therefore tunable per host;
a compatible device that clips cheaply could accept more objects, but must
then draw them correctly.

* Encoding: 4-bit codes. The TurboGX+ PROM programs 15 (§12.1). Elsewhere Sun
  programs 11, which the drivers describe
  as "test window = 1K x 1K"; 0 on FBC0 disables the margin. A power-of-two
  encoding is likely **[inferred; FBC manual ch.4 is missing]**.

**Scan order.** The engine can draw top-to-bottom or bottom-to-top. If only
the top vertex is outside the test window it starts at the bottom and stops
at the clip edge, which is why condition 4(c) needs just one of the two
vertical extremes inside.

**Algorithm.** Two Bresenham engines run in parallel, one per active edge.
Each scan line's two x values are sorted into left and right, clipped, and
the span is filled from the pattern. Because of the sort, crossing edges need
no special case. Points and lines run both engines on the same edge.

DRAW_VISIBLE / DRAW_INTERSECT / DRAW_HIDDEN report the object's relation to
the clip window (fully inside / crossing / fully outside). Hidden objects
are "drawn" as a no-op without exception.

### 3.5 Polygon rasterisation rules

Selected by RASTEROP.POLYG:

* **OVERLAP**: union of the balanced (Bresenham-style) lines joining the
  vertices and all pixels inside them. Adjacent overlapping polygons share
  their common edge line. Lines and points are drawn (they have the
  thickness of a balanced line).
* **NONOVERLAP**: all points on or within the ideal edges except the
  right-most pixels and the bottom line of each trapezoid section. Adjacent
  polygons share no pixel. Lines and points draw nothing.
* Tie-breaking: an edge falling exactly midway between pixel centres rounds
  to the right (horizontal) / down (vertical), w.r.t. the screen.

A quad = 4 distinct vertices; triangle = 2 equal vertices or 3 via ITRI;
line = 3 equal or 2 pairs equal or 2 via ILINE; point = 4 equal or 1 via
IPOINT.

### 3.6 BLIT

Copies the source rectangle (X0,Y0)-(X1,Y1) to (X2,Y2)-(X3,Y3); both must be
the same size (X2-X0 = X3-X1, Y2-Y0 = Y3-Y1) and inside the screen
(0..width-1, 0..height-1). Overlap in any direction and unaligned
source/destination are handled by hardware. COLOR8 or COLOR1 mode only
(HRMONO → exception). Raster op applies with the source pixel as `s`.

BLIT_HARDWARE if: destination hidden; or (source hidden and
MISC.BLIT_SRC_CHK=INCLUDE); or (source visible, INCLUDE, destination not
hidden, both rectangles in range); or (BLIT_SRC_CHK=EXCLUDE, destination not
hidden, both in range). If the source is checked (INCLUDE) and hidden, the
blit is a no-op without exception.

### 3.7 FONT (CPU → frame buffer, and readback)

| Mode | Source data | Pixels per access | Direction |
|---|---|---|---|
| HRMONO | 32 subpixel bits | ≤ 32 subpixels | write |
| COLOR1 | 32 bits, expanded through FCOLOR/BCOLOR+RASTEROP | ≤ 32 pixels | write |
| COLOR8 | 4 × 8-bit pixels | ≤ 4 pixels | write; **read** for save-under |

Procedure: (1) optionally clip-check the whole glyph/image by loading its
bounding box with IRECTABS and checking STATUS for exceptions,
DRAW_INTERSECT or DRAW_HIDDEN; (2) load X0 (left), X1 (right, X1-X0 ≤ 31 or
≤ 3), Y0; (3) set AUTOINCX/AUTOINCY; (4) write successive rows/words to FONT.
After each access the FBC adds AUTOINCX to X0 and X1 and AUTOINCY to Y0.
Only pixels X0..X1 are touched; that mask is ANDed with the clip window.

Bit order (SPARC/68020): bit 31 = pixel X0, bit 30 = X0+1, …; COLOR8 byte
31:24 = pixel X0 … byte 7:0 = X0+3. 80386 mode mirrors both.

Example from the manual: COLOR1 glyph, AUTOINCX=0, AUTOINCY=−1 as printed
(all software uses AUTOINCY=+1 for top-to-bottom glyphs; the manual's
example may draw bottom-up **[unclear]**), X1=X0+10, one 32-bit word per
glyph row, left-justified.

Observed software practice (pixrect, NetBSD, Linux, X): FONT, X0/X1/Y0,
AUTOINC and PIXELMASK writes are never flow-controlled; the board stalls
the bus while busy. A span wider than 32 pixels (X1−X0 > 31) repeats the
32-bit word across the span (X driver comment), so software uses the clip
window to trim partial words.
COLOR8 image: AUTOINCX=4, AUTOINCY=0, X1=X0+3: successive writes walk right.

### 3.8 Data modes (MISC.DATA)

| Command | Source | Destination | COLOR8 | COLOR1 | HRMONO |
|---|---|---|---|---|---|
| DRAW | PATTERN | fb | expand, pixel | expand, pixel | filter, subpixel |
| FONT | CPU | fb | normal, pixel | expand, pixel | filter, subpixel |
| BLIT | fb | fb | normal, pixel | normal, pixel | illegal (exception) |

*expand*: a 1-bit source is replicated over all 8 planes, i.e. per plane p
the ROP nibble chosen by (FCOLOR[p], BCOLOR[p]) is applied with s = source
bit. *filter*: HRMONO subpixels are summed over a flat 4×4 box filter to a
linear grey level (see §3.10).

### 3.9 Raster operations, masks, pattern

RASTEROP (0x108) holds four 4-bit boolean functions. For each plane p of
each pixel, the function used is ROP[FCOLOR[p]][BCOLOR[p]], and the result
bit is `(rop >> (2*s + d)) & 1` where s = source bit, d = destination bit
(table: SOURCE = 1100b, DEST = 1010b):

| Code | Result | Pixrect | CTX name |
|---|---|---|---|
| 0 | 0 | PIX_CLR | CLEAR |
| 1 | ~(d\|s) | | NOR |
| 2 | d & ~s | | ERASE |
| 3 | ~s | | DRAW_INVERTED |
| 4 | ~d & s | | ERASED_REVERSED |
| 5 | ~d | | INVERT |
| 6 | d ^ s | | XOR |
| 7 | ~(d & s) | | NAND |
| 8 | d & s | | AND |
| 9 | d ^ ~s | | EQUIVALENT |
| A | d | PIX_DST | NOP |
| B | d \| ~s | | PAINT_INVERTED |
| C | s | PIX_SRC | DRAW |
| D | ~d \| s | | PAINT_REVERSED |
| E | d \| s | | PAINT |
| F | 1 | PIX_SET | SET |

Note the code is the pixrect `PIX_OP` value shifted right by 1 (pixrect
uses SRC=0xC<<1, DST=0xA<<1).

**How colours combine with the source.** The colour registers do not
supply data directly: per plane they *select* which boolean function of
(s, d) is applied. Consequences, all verified against the constants used
by Sun and open-source software (§9):

* Copy (BLIT): FCOLOR=0xFF, BCOLOR=0 → every plane uses ROP10; ROP10=0xC
  copies the source. Sun/NetBSD write all four nibbles = 0xC (`…CCCC`).
* Solid fill in colour c with PATT=ONES (s=1): ROP1x=0xF (set), ROP0x=0x0
  (clear) → each plane receives bit p of FCOLOR: `…FF00`.
* Pixrect-style "op(colour AND source, dest)": Sun's library uses nibble
  value `ROP1x = op`, `ROP0x = op(s=0, d)` replicated, i.e.
  `r<<12 | r<<8 | ((r&3)*5)<<4 | (r&3)*5` where r = pixrect op ≫ 1.
  Examples: PIX_SRC 0xCC00, XOR 0x66AA, PIX_NOT(PIX_DST) 0x5555.
* Opaque 1-bit expansion (FONT, COLOR1) with s ? FCOLOR : BCOLOR:
  ROP11=0xF, ROP10=0xC, ROP01=0x3, ROP00=0x0 → `…FC30` (Linux).
* Transparent expansion (result = s ? f : d): planes with f=1 need
  0xE (d|s), planes with f=0 need 0x2 (d&~s), independent of b →
  `…EE22`. X11/Xsun call this family `ROP_STIP`.
* The TurboGX FCode PROM uses a single value with low half 0x6C60
  (ROP11=XOR, ROP10=COPY, ROP01=XOR, ROP00=CLEAR) for copy, fill and
  invert, choosing behaviour purely through FCOLOR/BCOLOR **[inferred]**.

* **PLANEMASK** (bits 7:0): write enable per plane (implemented in the VRAM
  write-mask). RASTEROP.PLANE can force all-0/all-1 or select the register.
* **PIXELMASK** (32 bits): write enable per pixel, period 32, bit 31 = x%32
  == 0 (SPARC order). RASTEROP.PIXEL can override.
* **PATTERN0..7** + **PATTALIGN**: 16×16 one-bit pattern used as the DRAW
  source. Row r of the pattern is PATTERN[r/2] bits 31:16 (even r) or 15:0
  (odd r); column c is MSB-first within the half-word. The manual says
  r = (y − ALIGNY) mod 16, c = (x − ALIGNX) mod 16, but Sun's library
  (`cg6_replrop.c:175-180`, "XXX pattalign usage is different from FBC Ref
  Manual v 3.0 … added … instead of subtracted") programs
  `ALIGN = 16 − offset`, i.e. the hardware computes r = (y + ALIGNY) mod 16
  **[conflict: trust the library; a compatible device should add]**. The
  library also writes the value 16 into the 4-bit fields (bits 20 / 4),
  which must be ignored (masked to 4 bits). Patterns of period other than a power of two ≤ 16 must be done in
  software. RASTEROP.PATT = ZEROES/ONES substitutes a constant source without
  disturbing the pattern registers. In HRMONO the pattern is per subpixel
  (repeats every 4 pixels).

### 3.10 LINEAR (anti-aliased) raster ops and HRMONO

RASTEROP.RAST = LINEAR treats each pixel as a linear grey level. In HRMONO
mode each source bit is one of 16 subpixels of a pixel; subpixels may be
altered to s, −s, 0 or 1, masked against the clip window, then summed
(flat 4×4 filter, weight 1 each) giving the linear source `s` (0..16). The
LINEAR ops per code (PLOT / UNPLOT):

| Code | PLOT | UNPLOT |
|---|---|---|
| 0 | d = sat(d − 1) | d = sat(d − 1) |
| 2 | d = sat(d − s) | d = sat(d − s) |
| 5 | d = d + 1 | d = d − 1 |
| 6 | d = d + s | d = d − s |
| 8 | d = sat(d − ~s) | d = sat(d − ~s) |
| 9 | d = d + ~s | d = d − ~s |
| A | d = d | d = d |
| B | d = sat(d + ~s) | d = sat(d + ~s) |
| E | d = sat(d + s) | d = sat(d + s) |
| F | d = sat(d + 1) | d = sat(d + 1) |
| 1,3,4,7,C,D | n/a | n/a |

Bit 7 of the frame buffer acts as a direction bit (carry out) so that a
complemented destination can be restored by UNPLOT. Only plane 0's colour
bits (FCOLOR[0], BCOLOR[0]) select the nibble. The 6 unsupported ops need a
two-step process (prepare background, then merge). This feature targets the
grey-scale monitors; no Sun or open-source software examined uses it,
so it is untested by any known code.

### 3.11 Pick mode, accumulated status

MISC.DRAW = PICK: objects are clipped but not rendered; STATUS.ACC_PICK
accumulates "some part fell inside the clip window". ACC_OVERFLOW
accumulates coordinate overflow. Clear by writing STATUS with ACC_CLEAR=1
and the flag bits to clear set; writing without ACC_CLEAR loads them
(context restore).

### 3.12 Double buffering

MISC.BWRITE0/BWRITE1 select which buffer(s) receive writes (both may be
enabled), BREAD selects the read buffer (for BLIT source and FONT reads),
BDISP the displayed buffer. Requires a board populated with enough VRAM for
two buffers (`vmsize` ≥ 2 MiB, PROM `dblbuf`=1; see §12 — the
"Quadro" double-buffered boards use a different register layout). MISC.VBLANK_OCCURRED (bit
19, write-1-to-clear) allows polling for the vertical blank to swap without
tearing.

## 4. FHC — FBC hardware configuration

CONFIG (FHC+0x000, read-only alias at FBC+0x000):

| Bits | Field | Notes |
|---|---|---|
| 31:24 | FBID | ID pins; 0x60 = CG6 |
| 23:20 | REV | FBC chip version |
| 19 | FROP_DISABLE | disable "fast ROPs" |
| 18 | ROW_DISABLE | disable row cache |
| 17 | SRC_DISABLE | disable source cache (not in 1988 header) |
| 16 | DST_DISABLE | disable destination cache |
| 15 | RESET | reset FBC state machines except CPU interface |
| 13 | LITTLE_ENDIAN | 0 = 68020/SPARC, 1 = 80386 bit/byte order |
| 12:11 | RES | scanline width: 0=1024, 1=1152, 2=1280, 3=1600 |
| 10:9 | CPU | 0 = SPARC, 1 = 68020, 2 = 80386 (FONT COLOR8 byte order and DFB emulation decoding) |
| 8 | TEST | 1 = update TESTX/TESTY from this write (test window: §3.4) |
| 7:4 | TESTY (manual, 1988 header) / TESTX (Solaris header) **[conflict]** | test-window offset |
| 3:0 | TESTX (manual, 1988 header) / TESTY (Solaris header) **[conflict]** | test-window offset |

Height is not stored anywhere in the FBC: "any vertical resolution can be
obtained by programming the TEC" (THC timing). All VRAMs must be populated
for the supported resolutions.

## 5. TEC — transform engine

Optional geometry front end. Writing an X/Y/Z/W coordinate to a TEC indexed
port (integer at 0x800, 16.16 fixed at 0xA00, IEEE single at 0xC00; same
object/ABS/REL sub-layout as the FBC) routes it to DATA00..03; the **X write
triggers** the pipeline:

World coord → MV matrix → (optional) clip check → (optional) perspective
divide → (optional) VDC matrix → screen coord → (optional) FBC autoload
into the *corresponding* FBC indexed port.

* 64 data registers DATA00–63 (0x100–0x1FC), internal 36-bit format, host
  view selected by VDC_MATRIX.TYPE (INT, FIXED 16.16, FLOAT, INTERNAL0/1 for
  context save). Results are not bit-exact IEEE.
* Point size (2D xy01, 3D xyz1, 2H xy0w, 3H xyzw) tracked automatically from
  whether Z / W were written since the last X; X must always be written,
  last.
* MV_MATRIX (0x000): DIV(15) AUTOLOAD(14) H(13) Z(12) I(10: 3 or 4 rows)
  J(9:8: 1–4 columns) INDEX(5:0). Matrix elements are consecutive DATA
  registers in column order (A,B,C… down the first column). MV output →
  DATA04–07. Relative points use the previous MV output instead of the
  translation row.
* CLIPCHECK (0x004): per-axis enables, current and accumulated
  less-than / greater-than / inside / backside bits; HIDDEN/INTERSECT/
  VISIBLE summary; EXCEPTION (sticky arithmetic error). Tests are against
  the unit perspective pyramid: −w ≤ x ≤ w, −w ≤ y ≤ w, 0 ≤ z ≤ w (reversed
  for w < 0; ±1 for non-homogeneous). These summaries feed FBC STATUS
  TEC_HIDDEN/INTERSECT/VISIBLE/EXCEPTION and the FBC CLIPCHECK register.
* VDC_MATRIX (0x008): TYPE(15:13) VDC_EN(12) K(8: 2D/3D) INDEX(5:0); scale +
  translate only (A,B,C,D[,E,F]); output → DATA08–10.
* Autoload writes Z (if 3D), then Y, then X to the FBC — the same "Y before
  X" order the FBC requires.
* COMMAND1–4 (0x010–0x01C): general C[1×n] = A[1×m]·diag(±1)·B[m×n]; A and C
  have element stride 1–4 (COMMAND1..4), B is column-major. Field layout in
  the YAML.

No Sun driver uses the TEC for 2D work (see §9); it exists for 3D/XGL.

## 6. THC — video timing, interrupts, cursor

### 6.1 Timing registers

This section describes the original two-chip GX. PROMs for the single-chip
parts use different registers (§12.1).

Horizontal values are in units of 16 pixels (32 pixels in 1600-wide
8-pixel-multiplex mode), vertical in lines. Each value = (counter state at
which the signal changes) − 1, wrapped positive modulo the line/frame
total. Origin 0 is the start of the horizontal/vertical sync period region
shown in TEC Fig. 7-1 (order: HSS, HSE, HDS … HSEDVS, HDE).

| Register | Off | Fields |
|---|---|---|
| HCHS | 0x800 | HSS 22:16, HSE 6:0 |
| HCHSDVS | 0x804 | HFSEDVS 29:24 (half-line serration), HSEDVS 22:16, CVLINE 10:0 (current line, read) |
| HCHD | 0x808 | HDS 22:16, HDE 6:0 |
| HCVS | 0x80C | VSS 26:16, VSE 10:0 |
| HCVD | 0x810 | VDS 26:16, VDE 10:0 |
| HCREFRESH | 0x814 | REFRESH 10:0 (period/CLK − 1) |
| HCMISC | 0x818 | see below |

Reference values (TEC manual Table 7-1/7-2, Sun monitors):

| Mode | Pixel clock | H total (px) | V total | Refresh | HCHS | HCHSDVS | HCHD | HCVS | HCVD |
|---|---|---|---|---|---|---|---|---|---|
| 1024×768 | 70.4 MHz | 1312 | 813 | 66.0 Hz | 0x00510007 | 0x00490000 | 0x00110051 | 0x032c0005 | 0x002c032c |
| 1024×1024 | 92.9405 MHz | 1424 | 1063 | 61.4 Hz | 0x00010009 | 0x00520000 | 0x00180058 | 0x00010005 | 0x00260426 |
| 1152×900 | 92.9405 MHz | 1504 | 937 | 66.0 Hz | 0x00010009 | 0x00570000 | 0x0015005d | 0x00010005 | 0x002403a8 |
| 1152×870 | 100.0 MHz | 1456 | 915 | 75.1 Hz | 0x00010009 | 0x00540000 | 0x0012005a | 0x00020005 | 0x002c0392 |
| 1600×1280 | 200.0 MHz | 2240 | 1333 | 67.0 Hz | 0x00450007 | 0x003d0000 | 0x00130045 | 0x05340009 | 0x00340534 |

(Manual Table 7-1 prints 66.950 Hz for 1152×900, which is inconsistent with
its own totals: 92.9405e6/(1504·937) = 65.95 Hz **[conflict, typo]**.)

### 6.2 HCMISC (0x818)

| Bits | Field | Access | Meaning |
|---|---|---|---|
| 19:16 | REV | RO | TEC chip revision |
| 12 | RESET | WO | reset TEC state machines except CPU interface |
| 10 | VIDEO | RW | 1 = display enabled, 0 = blanked (cleared on reset) |
| 9 | SYNC_ | RO | composite sync pin state |
| 8 | VSYNC_ | RO | vertical sync pin state |
| 7 | SYNCEN | RW | enable composite sync output (cleared on reset) |
| 6 | CURSOR_RES | RW | 0 = 4-pixel mux (≤1152), 1 = 8-pixel mux (1600) |
| 5 | INTEN | RW | enable vertical-blank interrupt |
| 4 | INT | W1C | vertical-blank interrupt pending; write 1 to clear |
| 3:0 | CYCLES | RW | video load cycles before VRAM transfer; TRANS low for (CYCLES+2) LD_CLK |

Sun constants: `THC_HCMISC_INIT = 0x009f` (SYNCEN, INT=1 i.e. ack, CYCLES
= 15), `THC_HCMISC_CLEAR_VBLANK_IRQ = 0x008f` (despite the name it does *not*
contain INT; writing it disables the interrupt and blanks video). The FCode
PROM writes 0x148f (RESET|VIDEO|SYNCEN|15) then 0x48f; video off = 0x8f.
Acknowledge: `hcmisc = (hcmisc & ~(RESET|INTEN)) | INT`; arm:
`hcmisc = (hcmisc & ~RESET) | INTEN`. Beware that any read-modify-write of
HCMISC while INT is pending writes INT=1 back and acknowledges it.

### 6.3 Hardware cursor

32×32, two planes. CURSORA00–31 (0x900–0x97C) and CURSORB00–31
(0x980–0x9FC), one row per word, bit 31 = leftmost pixel. Plane bits (A,B):
00 → transparent (frame-buffer pixel through the LUT), A=1,B=0 → overlay
colour 1, A=0,B=1 → overlay colour 2, A=1,B=1 → overlay colour 3; i.e.
plane A drives Bt458 OL0 and plane B drives OL1. Sun drivers load plane A
= mask, plane B = mask & image, and write the cursor background into
overlay colour 1 and foreground into overlay colour 3 (colour 2 unused).
The Bt458 command register must have OL0/OL1 display enabled (CR1:0 = 11).
**[conflict]** TEC manual Fig. 6-1 lists (A,B) = (0,1) → overlay 1 and
(1,0) → overlay 2, i.e. plane A as the *high* bit. All Sun drivers (and
NetBSD, X, MAME) treat the 0x900 plane as the low bit (OL0). The Bt458
data sheet (p. 1-3) fixes the DAC half of this: overlay colour 1 is OL0 = 1
and colour 2 is OL1 = 1. The only open point is which TEC plane drives which
pin, and the manual's table has the same column order as the data sheet's
OL1/OL0 table, so "A"/"B" may be a labelling slip **[inferred]**. With the
manual's mapping the SunOS cursor background would display the never-
loaded overlay colour 2. A compatible device should follow the software:
**0x900 plane → OL0, 0x980 plane → OL1.** Position register at 0x8FC: X in 31:16, Y in 15:0 (signed),
upper-left corner; latched at the start of vertical blank. Off-screen:
0xFFE0FFE0 (−32,−32). No cross-hair support.

## 7. DAC

Brooktree Bt458 RAMDAC: 256×24 palette, 4×24 overlay palette, three 8-bit
DACs. This chapter follows the Bt457/Bt458 data sheet (`Inputs/doc/BT458.pdf`;
"DS" below, with printed page numbers) plus what Sun's software does with it.

### 7.1 Ports

The chip has an 8-bit bus and two select pins, wired C0 = A2, C1 = A3:

| Offset | C1,C0 | Port | Selected by ADDR |
|---|---|---|---|
| 0x0 | 00 | address register (ADDR) | — |
| 0x4 | 01 | colour palette RAM | 0x00–0xFF |
| 0x8 | 10 | control registers | 4 read mask, 5 blink mask, 6 command, 7 test |
| 0xC | 11 | overlay palette | 0–3 |

Chip data D7:0 is on bus bits 31:24. Bits 23:0 must be ignored on writes:
Sun's palette loop stores a packed word, then the same word shifted left by
8, 16 and 24, leaving unrelated bytes in the low bits. (The 1988 diag header
says to replicate the byte in bits 31:24 and 7:0 for early boards.)

### 7.2 Access sequencing (DS 1-6 to 1-8)

* Palette and overlay entries take three accesses, R, G, B. A write is
  **committed as 24 bits on the blue cycle**; an incomplete triplet changes
  nothing.
* ADDR increments after blue. It wraps 0xFF → 0x00 for the palette, and goes
  3 → 4 for the overlays.
* **Any access to ADDR, read or write, resets the R/G/B counter to red.**
  The counter itself is not readable.
* Control-register accesses do not change ADDR, so read-modify-write works
  (drivers rely on it for `command |= 3`).
* ADDR followed by data is not atomic: serialise all users. SunOS 4.1.4
  unmaps the page from user processes while it loads the palette.
* The RAM is dual-ported and may be written at any time, but a write can
  disturb pixels that use the same entry at that moment. Loading during
  vertical blank avoids this.
* Minimum bus timing: CE* low 50 ns, high 25 ns; read data valid 75 ns after
  CE* falls (all speed grades).

The SunOS P4 attach code stores 0x43 to the palette port after writing the
command register. By the rules above this is harmless: it supplies only a red
byte, and the next ADDR write discards it.

### 7.3 Control registers (DS 2-1 to 2-4)

None is initialised at power-up; the PROM or driver must write all four.

| ADDR | Register | Sun value | Function |
|---|---|---|---|
| 4 | read mask | 0xFF | ANDed with P7:0 before lookup; bit n = plane n |
| 5 | blink mask | 0x00 | bit n = 1 blinks plane n (read-mask bit must be 1) |
| 6 | command | 0x73, 0x43 or 0x40 | below |
| 7 | test | 0x00 | reads back DAC inputs: 7:4 data, 3 low nibble, 2/1/0 enable B/G/R |

Command register:

| Bit | Function |
|---|---|
| 7 | input multiplex: 0 = 4:1, 1 = 5:1 |
| 6 | source when OL1:0 = 00: 1 = palette RAM, 0 = overlay colour 0 |
| 5:4 | blink on/off, in vertical retraces: 00 = 16/48, 01 = 16/16, 10 = 32/32, 11 = 64/64 |
| 3, 2 | blink OL1, OL0 |
| 1, 0 | display enable OL1, OL0 (0 forces the input to 0) |

0x73 and 0x43 differ only in blink rate, which has no effect while all
blinking is off. 0x40 (FCode sample) is the same with the overlays disabled,
so the hardware cursor is invisible until a driver sets bits 1:0.

### 7.4 Pixel path (DS 1-3, 1-9)

```
ol  = {OL1 & CR1, OL0 & CR0}          (blinking ignored)
rgb = ol != 0 ? overlay[ol]
    : CR6     ? palette[P & read_mask]
    :           overlay[0]
```

The read mask does not apply to the overlays, so the cursor is unaffected by
it. P0 is the least significant bit. Pixel {A} is shown first, so it is the
leftmost (lowest-addressed) of each group of four. SYNC* and BLANK* are
sampled once per group, and sync appears on the green output only.

### 7.5 Speed limits and which modes a Bt458 can drive

The fastest grade in this 1999 data sheet is 165 MHz (others: 135, 125, 110,
80), with 4:1 or 5:1 input multiplexing only. Against the modes in §6.1:

| Mode | Pixel clock | Slowest sufficient grade |
|---|---|---|
| 1024×768 | 70.4 MHz | 80 |
| 1024×1024, 1152×900 | 92.94 MHz | 110 |
| 1152×870 | 100 MHz | 110 |
| 1600×1280 | 200 MHz | none; needs a Bt467-220 (§7.6) |

The 1600×1280 mode also uses an 8-pixel multiplex, which the Bt458 lacks.

### 7.6 Bt467

The Bt467 (`Inputs/doc/BT467.pdf`, Rev. D, 1994) is the 8:1-multiplexed,
Bt458-register-compatible part, offered at 170 and 220 MHz and aimed at
1600×1280. It fits the GX's 1600-wide mode exactly: 8 pixels per load, 200
MHz pixel clock. At least some TurboGX+ boards carry it: the project owner
has one, and MAME models the board that way. Whether Sun fitted another
RAMDAC on other TurboGX+ boards is **[unknown]**, so probe the ID register
rather than inferring the part from the board name.

§7.1–7.4 apply unchanged, except:

| Topic | Bt458 | Bt467 |
|---|---|---|
| Input multiplex | 4:1 or 5:1 (CR7) | always 8:1; CR7 is ignored |
| SYNC*/BLANK* resolution | 4 or 5 pixels | 8 pixels |
| Sync on green | built in | separate PLL/SYNC pin, off unless enabled in command register 2 |
| Black/blank pedestal | 7.5 IRE | 0 IRE, or 7.5 via command register 2 bit 6 |
| Control index 0 (ID) | invalid address | 0x80 |
| Control index 1 (revision) | invalid address | high nibble = revision letter (0xB2 for Rev. B) |
| Read data valid after CE* | 75 ns | 45 ns |

To identify the part, write 0 to ADDR and read CONTROL: 0x80 means Bt467.
Treat any other value as Bt458. The Bt467 sheet says a Bt458 returns 0x00,
but the Bt458 sheet only promises "invalid data" **[conflict]**.

Control indices 8–0x0E (command registers 1 and 2, test register 1,
signatures; see the YAML) respond only when the CEXT pin is high. The
TurboGX+ PROM writes command register 2 = 0x06, so CEXT is presumably high
there **[inferred]**. That register is uninitialised at power-up. Kernel
drivers use only indices 4–7, so a compatible device can ignore the rest.

---

## 8. Card address map, bus attachment, software ABI

### 8.1 Physical map (offsets from card base)

| Offset | Block | Size | Notes |
|---|---|---|---|
| 0x000000 | ROM (SBus FCode PROM) | 64 KiB window | SBus only |
| 0x200000 | DAC (Bt458; Bt467 on at least some TurboGX+) | 8 KiB page | 4 ports at +0,+4,+8,+C, data in bits 31:24 |
| 0x240000 | DHC | 8 KiB | mapped by SBus drivers, contents **[unknown]** |
| 0x280000 | ALT | 8 KiB | External device. Pixel-clock synthesizer on the TurboGX+ and LX (§12.1); unused on the GX; sun4m PMC driver treats 0x280008 as a frame-buffer power-management register |
| 0x300000 | FHC CONFIG (also P4 ID register) | 4 KiB page | |
| 0x301000 | THC | 4 KiB page | registers at +0x800..+0x9FC |
| 0x380000 | ROM (P4 card) | 64 KiB | P4 only |
| 0x400000 | "OVERLAY" | — | defined as FAKE in cg6reg.h, unused |
| 0x600000 | "ENABLE" | — | defined, unused |
| 0x700000 | FBC | 4 KiB page | |
| 0x701000 | TEC | 4 KiB page | |
| 0x800000 | VRAM | vmsize MiB | linear, 1 byte/pixel, pitch = FHC RES width |

Within the FBC page only 0x000–0x13C and 0x800–0x93C are defined; within
the THC page only 0x800–0x818 and 0x8FC–0x9FC. Everything else is
**[unknown]** (read as 0 in emulators).

Bus specifics:
* **SBus** (sun4c/sun4m, GX/GX+/TurboGX/TurboGX+): 32-bit slave; interrupt
  from the PROM `intr`/`interrupts` property (SBus level 5 in Sun's FCode
  example). Up to 16 MiB decoded per slot (0x800000 + 8 MiB).
* **P4** (sun4 and sun3/60, 3/80): card base 0xFB000000 (sun4 obio),
  0xFF000000 (3/60), 0x50000000 (3/80). The P4 ID register is the FHC
  CONFIG word: bits 31:24 = 0x6x (`P4_ID_FASTCOLOR`), read-only (the
  generic P4 probe verifies the ID byte cannot be written). Vertical
  interrupt reaches the CPU via the sun4 interrupt register `IR_ENA_VID8`
  → SPARC level 8 (config "priority 4"). The generic P4 control bits are
  *not* used by cg6: video and interrupts are in the THC.

### 8.2 OS mmap ABI (`/dev/cgsix*`)

`CG6_VBASE` = 0x70000000, 8 KiB units: FBC 0x70000000, TEC 0x70001000,
CMAP 0x70002000, FHC 0x70004000, THC 0x70005000, ROM 0x70006000 (64 KiB),
COLOR 0x70016000; DHC 0x78000000, ALT 0x78002000. The vertical-retrace
counter page: 0x70116000 (SunOS SBus) / 0x78006000 (Solaris). Offsets below
0x70000000 provide cg4/cg3 emulation (VRAM at 0 or at `CG3_MMAP_OFFSET`
0x04000000). Device type `FBTYPE_SUNFAST_COLOR` = 12; `FBIOGTYPE` reports
cg4 (8) for old binaries. `FBIOGXINFO` (F,39) returns `struct cg6_info`
{accessible_width, accessible_height, line_bytes, hdb_capable, vmsize,
boardrev, slot}; `FBIOMONINFO` (F,40) returns monitor timing; `FBIOVERTICAL`
(F,9) sleeps until vblank.

### 8.3 PROM properties (SBus `cgsix` / `SUNW,cgsix` node)

`width`, `height`, `linebytes`, `depth` (8), `vmsize` (MiB of VRAM: 1 or
4), `dblbuf` (hardware double-buffer capable), `awidth` (accessible width;
accessible height = vmsize·1 MiB / awidth), `boardrev`, `montype`,
`pixfreq`, `hfreq`, `vfreq`, `hfporch`, `vfporch`, `hbporch`, `vbporch`,
`hsync`, `vsync`, `address` (PROM's VRAM mapping), `emulation`, `model`
(e.g. `SUNW,501-2325`), `reg`, `intr`. No property carries the chip
revision: it is read from FHC.CONFIG.REV.

`boardrev` bits (defined in Solaris, unused): 0x01 SETRES (set-resolution
capable), 0x78 type (0x00 GX, 0x08 LSC, 0x10 DUPLO, 0x18 LEGOHR, 0x20
QUADRO), 0x80 HIRES ("hires dacs, junior vs. senior").

## 9. Initialisation

Normally done by the boot PROM; the OS performs only a reset fix-up. A
compatible device should come out of the PROM sequence in this state.

### 9.1 Full hardware init (SunOS `cg6_init`, OpenBSD hard reset, P4 attach, FCode sample)

1. **DAC** (address `n<<24` to +0, value `v<<24` to +8): read mask (4) =
   0xFF, blink mask (5) = 0x00, command (6) = 0x73 (4:1 mux, RAM enable,
   blink 64/64, OL1/OL0 display enable) — P4 attach uses 0x43, FCode 0x40
   (overlays off) — test (7) = 0x00 (P4 attach omits it). See §7.3. Then load the palette (index 0 white,
   others black in Sun's default; FCode loads the Sun logo blue at 1).
2. **THC**: `HCMISC = RESET|0x9F` then `0x9F`; write HCHS, HCHSDVS, HCHD,
   HCVS, HCVD, HCREFRESH (§6.1; HCREFRESH = 0x16B in all Sun code); again
   `HCMISC = RESET|0x9F`, `0x9F`; finally set VIDEO (0x48F/0x49F). FCode
   order: HCVD, HCVS, HCHD, HCHSDVS, HCHS, FHC, refresh, misc 0x148F.
3. **FHC CONFIG** = RES | CPU_68020 | TEST | TESTX=11 | TESTY=11 (FCode:
   0xBBB for 1152, 0x3BB for 1024, 0x1BBB for 1600; RES = 1, 0, 3). Revision
   quirks: REV 0 → add FROP_DISABLE|DST_DISABLE, TESTX/Y = 0 (P4: 0x090B00);
   REV 1 → add DST_DISABLE (0x10BBB). CPU is set to "68020" on every
   SPARC system by the kernel drivers **[unexplained]**; the TurboGX+ PROM
   uses 0 (§12.1).
4. **TEC**: MV_MATRIX = CLIPCHECK = VDC_MATRIX = 0 ("turn off frobs in
   transform engine").
5. **Cursor**: THC CURSOR_XY = 0xFFE0FFE0 (off-screen).
6. **FBC defaults** (driver/console): wait !BUSY; MISC read-modify-write
   `(misc & ~0x0037FF80) | 0x0022B280` = BLIT_SRC_CHK=INCLUDE, DATA=COLOR8,
   DRAW=RENDER, BWRITE0=EN, BWRITE1=DIS, BREAD=0, BDISP=0; CLIPCHECK=0;
   RASTEROFFX/Y=0; CLIPMIN=(0,0), CLIPMAX=(w−1,h−1); PLANEMASK=0xFF;
   PIXELMASK=0xFFFFFFFF; STATUS=0; TEC CLIPCHECK=0. pixrect's own reset
   sets RASTEROP = 0xF2806666 (PLANE=MASK, PIXEL=MASK, POLYG=NONOVERLAP,
   ATTR=SUPP, XOR) and MISC data=COLOR1/blit=NOSRC.

### 9.2 OS reset fix-up (SunOS SBus / Solaris `cg6_reset`, also NetBSD/Linux)

Cursor off; TEC MV/CLIP/VDC = 0; **only if REV ≤ 4** rewrite FHC keeping
RES (CPU=68020, TEST, test window 11/11, rev-0/1 cache disables — "the PROM
knows how to deal with LSC and above"); DAC command |= 0x03 (overlay enable
for the cursor).

## 10. Programming recipes

Notation: `fbc->REG = v` is a 32-bit store; `wait_idle()` = `while
(STATUS & 0x10000000);`.

### 10.1 Issuing and retrying

```c
#define BUSY 0x10000000
#define FULL 0x20000000
static int issue(volatile uint32_t *port)      /* &DRAWSTATUS or &BLITSTATUS */
{
    int32_t r;
    do r = *port; while (r < 0 && (r & FULL));   /* re-read = retry */
    return r;   /* r < 0 : refused (SOFTWARE/OVERFLOW/UNSUPP/TEC) -> draw in software */
}
```

Robust practice: `wait_idle()` before *every* command — NetBSD and the X
driver found that relying on FULL alone hangs the SPARCstation LX on-board
GX. Always `wait_idle()` before writing RASTEROP, PLANEMASK, STATUS, MISC
(read-modify-write), PATTERN/PATTALIGN, and before touching VRAM directly
(bus timeouts otherwise; FBC rev 5 "LSC" is known-buggy here).

### 10.2 Solid rectangle fill (inclusive corners)

```c
wait_idle();
fbc->ALU(RASTEROP) = 0xA980FF00;   /* PLANE/PIXEL/PATT=ONES, POLYG=OVERLAP, ATTR=SUPP, f?SET:CLR */
fbc->FCOLOR = colour;
fbc->IRECTABSY = y0;  fbc->IRECTABSX = x0;
fbc->IRECTABSY = y1;  fbc->IRECTABSX = x1;     /* inclusive with POLYG=OVERLAP */
issue(&fbc->DRAWSTATUS);
```
With POLYG=NONOVERLAP the far edges are excluded (Linux writes x+w, y+h
with 0xEA80FF00). Sun pixrect: RASTEROP 0x0980CC00 (masks "IGNORE" =
keep reset setting MASK), clip window set to the rectangle.

### 10.3 Screen-to-screen copy (BLIT)

```c
wait_idle();
fbc->RASTEROP = 0xA980CCCC;  fbc->FCOLOR = 0xFF; fbc->BCOLOR = 0x00;
fbc->MISC = BLIT_SRC_CHK(INCLUDE=0x00200000) | DATA_COLOR8(0x00020000);
fbc->X0 = sx;      fbc->Y0 = sy;       fbc->X1 = sx+w-1; fbc->Y1 = sy+h-1;
fbc->X2 = dx;      fbc->Y2 = dy;       fbc->X3 = dx+w-1; fbc->Y3 = dy+h-1;
issue(&fbc->BLITSTATUS);
```
Overlap in any direction is handled by the hardware (manual §6; no
software splits single blits). Only the destination is clipped; Sun's
library writes `sx+w`/`dx+w` and restricts the clip window to the exact
destination — compatible devices must therefore honour the clip window for
BLIT.

### 10.4 1-bit expansion through FONT (text, stipples, bitmaps)

```c
wait_idle();
fbc->MISC = 0x00140000;                 /* BLIT_SRC_CHK=EXCLUDE, DATA=COLOR1 */
fbc->RASTEROP = 0xA980FC30;             /* opaque: s?FCOLOR:BCOLOR  (0xA980EE22 transparent) */
fbc->FCOLOR = fg; fbc->BCOLOR = bg;
fbc->AUTOINCX = 0; fbc->AUTOINCY = 1;
fbc->X0 = x; fbc->X1 = x + w - 1; fbc->Y0 = y;   /* w <= 32 */
for (row = 0; row < h; row++) fbc->FONT = bits[row];   /* MSB = leftmost */
```
For wider bitmaps use AUTOINCX=32, AUTOINCY=0 and per-row X0/X1/Y0, with
the clip window trimming the last word. pixrect writes 16-bit glyph rows as
`word << 16`. Sun's stencil code writes PIXELMASK (aligned to x mod 32)
between FONT writes to stencil.

### 10.5 8-bit upload (and readback) through FONT

MISC DATA=COLOR8 (`0x00120000` incl. EXCLUDE), RASTEROP copy, AUTOINCX=4,
AUTOINCY=0, per row X0=x, X1=x+3, Y0=y, then ⌈w/4⌉ writes of four packed
pixels (bits 31:24 leftmost). Reading FONT in COLOR8 returns 4 pixels
(save-unders), advancing likewise.

### 10.6 Lines, polylines, points

RASTEROP POLYG=OVERLAP. Line: `ILINEABSY=y0; ILINEABSX=x0; ILINEABSY=y1;
ILINEABSX=x1; issue(DRAW)`. Polyline: IPOINT(p0), then per vertex
ILINE{ABS,REL}(pi) + issue. Lines always include both end points (no
"cap not last"). Point: IPOINT + issue. Hardware lines are "balanced"
(Bresenham-like) but not guaranteed bit-identical to pixrect for all
slopes (sundiag tolerates this). Wide, dashed and textured lines are done
in software; patterned lines may use PATTERN.

### 10.7 Triangles, quads, convex polygons

RASTEROP POLYG=NONOVERLAP for area fills (Sun, Xsun). Triangle:
IPOINT(p0), ITRI(p1), ITRI(p2), issue. Quad: IPOINT(p0), IQUAD(p1..p3),
issue. Convex n-gon: fan of quads/triangles re-issuing IPOINT(p0). A quad
that has more than two active edges on some scan line is flagged
DRAW_SOFTWARE. Self-intersection alone is not a reason for refusal: the
hardware draws the hourglass of §3.4, and sundiag requires the result to be
bit-identical to pixrect's scan-line fill.

### 10.8 Pattern / tile fill

Load PATTERN0..7 (two 16-pixel rows per word), PATTALIGN (see §3.9 sign
caveat), RASTEROP PATT=MASK with the desired (f,b) nibbles (opaque or
transparent stipple), then IRECT + issue. Only power-of-two periods ≤ 16.

### 10.9 Vertical-blank synchronisation

Polling: `MISC = 0x00080000` (clear), then `while (!(MISC & 0x00080000));`
(sundiag loops the clear for "LegoB"). Interrupt: THC HCMISC INTEN, ack by
writing INT=1; colour-map loads are deferred to this interrupt by all Sun
drivers.

### 10.10 Colour map

```c
dac->addr = index << 24;
for each entry: dac->cmap = r << 24; dac->cmap = g << 24; dac->cmap = b << 24;  /* auto-increment */
cursor colours: dac->addr = 1<<24 -> omap R,G,B (background); dac->addr = 3<<24 -> omap R,G,B (foreground)
```

### 10.11 TEC transform (sundiag usage; no OS or X server uses the TEC)

MV_MATRIX = 0x710 (4×4 at DATA16), VDC_MATRIX = 0x100C (VDC enabled, 2D,
at DATA12), data written as float after VDC TYPE=FLOAT (0x4000); matrix
products with COMMAND4 (e.g. 0xF0302010 = m=4,n=4, A@48,B@32,C@16); points
written IPOINTABS Z,Y,X; results read from DATA08/09; autoload not used.

## 11. Context switching and concurrency

Saved/restored per graphics context (all Sun drivers):

* FBC: STATUS, CLIPCHECK, MISC, X0,Y0..X3,Y3, RASTEROFFX/Y, AUTOINCX/Y,
  CLIPMINX/Y, CLIPMAXX/Y, FCOLOR, BCOLOR, RASTEROP, PLANEMASK, PIXELMASK,
  PATTALIGN, PATTERN0–7 (read individually — DRAWSTATUS/BLITSTATUS reads
  have side effects, never block-copy the register page).
* TEC: MV, CLIPCHECK, VDC, and DATA00–63 **twice**: with VDC=0x8000
  (INTERNAL0) and VDC=0xA000 (INTERNAL1) — the two 32-bit windows onto the
  36-bit internal registers.
* Restore order: TEC DATA (both halves), TEC MV/CLIP/VDC, FBC vertices,
  offsets, clip, attributes, CLIPCHECK, MISC, **STATUS last** (restoring the
  accumulated flags).
* Always wait !BUSY first (0.5 s timeout in SBus/Solaris drivers).
* FBC rev 5 (LSC rev 2): the VRAM mapping is part of the context, because
  touching VRAM while the FBC is busy fails.

Registers written by Sun software without waiting for idle (so a device
must accept/stall them while busy): FCOLOR, RASTEROFFX/Y, X0/X1/Y0,
AUTOINCX/Y, CLIPMIN/MAX, PIXELMASK, FONT, indexed vertex ports. Written
only when idle: RASTEROP, PLANEMASK, STATUS, MISC RMW, PATTERN. The manual
nominally requires idle for all attribute registers (ch.9).

## 12. Variants and revisions

| FHC REV | Name | Notes |
|---|---|---|
| 0 | FBC0 | not shipped to customers; FROP_DISABLE, DST_DISABLE, test window 0; clipped lines with negative x mis-render → pixrect forces software |
| 1 | FBC1 | DST_DISABLE |
| 2 | FBC2 | |
| 3 | Toshiba | never built |
| 4 | Standard cell | not built |
| 5 | LSC rev 2 | "buggy": no VRAM access while busy |
| 6 | LSC rev 3 | SPARCstation IPX |
| 7 | not named | known to the PROMs; presumably LSC |
| 8 | not named | LSC, on the 501-1672 GX |
| 11 | TGX (STP3010) | TurboGX and TurboGX+ (NetBSD boot messages; TME agrees) |

* GX vs GX+: `vmsize` 1 vs 4 MiB. GX+ (and TurboGX+) can hold two
  1152×900 buffers (`dblbuf`).
* **Chips**: REV 1 and 2 are separate FBC and TEC chips. REV 5 to 8 are the
  **LSC**, the single-chip "SunGX" (LSI L1B5837 and others, also sold by LSI
  as the L64845). REV 11 is the **TGX** (LSI L1A7625, Sun STP3010). See
  `gx-chips.md` for parts, boards and data sheets.
* The single-chip parts change the timing registers, add STRAP and use
  another MISC double-buffer layout. See §12.1.
* Low-cost double buffering on any GX: split planes 4+4 with PLANEMASK
  0xF0/0x0F and swap colour maps at vblank (sundiag `render_main`).
* DAC: Bt458 (GX, TurboGX); Bt467 (TurboGX+, SPARCstation LX), the only one
  of the two able to drive 1600×1280 (§7.5, §7.6). PROMs of both Bt467 boards
  set the `HIRES` boardrev bit ("hires dacs").
* Resolutions: FHC RES sets pitch 1024/1152/1280/1600; height and timing
  are entirely THC-programmed. The original GX driver never programs a pixel
  clock; the LSC selects one of two
  oscillators, and TurboGX-generation boards and the LX program a synthesizer
  through the ALT block (§12.1).
* TEC/THC revision: HCMISC 19:16 (Sun debug prints call it "TEC rev").

### 12.1 Single-chip GX: LSC, TGX and the TurboGX+

Sources: three Sun boot PROMs (SPARCstation IPX and LX, both LSC; TurboGX+,
TGX), LSI's L64845 "SGX" manual (1992) for the LSC, and Sun's STP3010 data
sheet (1997) for the TGX. Neither manual has register tables. Details and
links: `work/notes/tgxplus.md`, `gx-chips.md`.

**What applies where.** Names starting with "Q_" in the YAML are ours.

| Feature | LSC | TGX |
|---|---|---|
| Timing registers THC 0x0A0–0x0CC | yes (IPX, LX) | yes |
| STRAP, THC 0x094 | yes | yes, with more bits |
| THC 0x090 "delay-value" | not written | written |
| Sense Bus Register, THC 0x080 | not mentioned | yes |
| MISC written as 0x00229540 | yes (IPX, LX) | yes |
| Initial CONFIG | 0x03BB (IPX), 0x01BB (LX): window codes 11/11 | 0x01FF: 15/15 |
| Monitor sense in CONFIG 27:24 | yes | yes |
| Width field in CONFIG 12:10 | yes | yes |

Values below are the TurboGX+'s unless stated. The plain TurboGX carries the
same TGX chip and the same synthesizer, so its registers should match
**[inferred]**; its PROM has not been examined.

| Property | LSC (as L64845) | TGX (STP3010) |
|---|---|---|
| MAIN_OSC | 92.9405 MHz | 100 MHz maximum |
| Core clock | 46.47 MHz memory cycles; performance quoted at 23.24 MHz | 46.48 MHz nominal, 50 maximum |
| SBus | 16.67–25 MHz, 32-bit, 24 address bits | same |
| Interrupt | SBus level 5, vertical blank | same |
| VRAM | 1 MB as documented; 2 and 4 MB boards exist | 1, 2 or 4 MB |
| DAC | Bt458, 4 pixels per load clock (Bt467 on the LX) | Bt458 or Bt467, 4 or 8 pixels |
| Pixel clock source | MAIN_OSC or ALT_OSC (117 MHz maximum) | same |
| Claimed fill rate | 120 Mpixel/s horizontal | 1600 Mpixel/s, VRAM block mode |

The STP3010 also claims two vectors per command, an 8×16 font FIFO and
off-screen rendering, without saying how software uses them. Nothing in the
examined drivers depends on them.

A single-chip GX does not need special VRAM: a SPARCstation IPX carries Toshiba
TC528126AJ parts, and the data sheet of that family (TC528126B) has no DSF pin,
block write or flash write. It does have write-per-bit. The TurboGX boards use
parts that add block write (TC528128B, HM538123B). See `gx-chips.md`.

**SBus behaviour** [L64845 ch. 4–7], for anyone building a compatible device:

| Access | SBus clocks | Acknowledge |
|---|---|---|
| Register write | 3 (writes are buffered) | 32-bit |
| Register read | 5 to 7 when idle | 32-bit |
| DAC read or write | 4 | 32-bit, but only bits 31:24 connect |
| ALT read or write | 5 | 32-bit |
| PROM read | 8 | 8-bit; writes are acknowledged and ignored |
| Burst | – | error |

A slave has at most 255 clocks to respond.

**The TurboGX+ board** adds a Bt467KG220, an ICS1562A programmable
pixel-clock synthesizer, and 4 MiB of VRAM. Modes above 117 MHz exceed
ALT_OSC's limit. The synthesizer's LOAD output runs at a quarter of the pixel
clock (register 5 = 1), which would stay within it **[inferred]**.

**Identity.** The PROM publishes `boardrev` = 0xA1 = HIRES | QUADRO | SETRES
(§8.3). So "Quadro" in Sun's sources is the 4 MB board type. The LX
reports 0x89 (HIRES | LSC | SETRES), or 0x91 (DUPLO) with its second megabyte;
the IPX reports 0x08 (LSC).

**FHC CONFIG.**

* Bits 27:24 carry the monitor sense lines (pins ID[2:0], from the 13W3
  connector [STP3010:p5]), inverted: sense = 7 − FBID[3:0].
  The PROM picks the default mode from them:

| Sense | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---|---|---|---|---|---|---|---|
| Mode | 1152×900@66 | 1152×900@76 | 1024×768@60 | 1152×900@76 | 1152×900@66 | 1280×1024@76 | 1600×1280@76 | 1024×768@77 |

* The width field grows to bits 12:10, taking over the old CPU field's top
  bit: 000 = 1024, 010 = 1152, 100 = 1280, 110 = 1600, 001 = 1920,
  101 = 2048. Bit 9 selects the displayed buffer.
* Initial value: RESET (0x8000), then 0x01FF, then DST_DISABLE (0x10000) is
  set on every chip revision. This gives test-window codes **15/15**, where
  other Sun code uses 11/11 or 0/0, and CPU = 0, as on the LX. The kernel drivers leave it alone for
  REV ≥ 5.

**Video timing** uses new registers in the THC page. None of the three PROMs
writes the 1988 registers at 0x800–0x814. The IPX PROM computes 0x0A0, 0x0A4
and 0x0AC one higher than shown here.

| THC offset | Value | Meaning |
|---|---|---|
| 0x080 | not written | Sense Bus Register. SENSE_EN = 1: the VSYNC_TXD pin outputs vertical sync; 0: it sends serial data on the sense bus [STP3010:p8]. Bit positions **[unknown]** |
| 0x090 | 0x00017300 | "delay-value"; purpose unknown |
| 0x094 | 0x000D327E initially | STRAP, see below |
| 0x0A0 | hfp/8 − 1 | hsync start |
| 0x0A4 | [0A0] + hsync/8 | hsync end |
| 0x0A8 | [0A4] + hbp/8 | active start |
| 0x0AC | [0B0] − (hsync − hfp)/8 | hsync end during vsync **[inferred]** |
| 0x0B0 | [0A8] + width/8 | active end = line total − 1 |
| 0x0C0 | vfp − 1 | vsync start |
| 0x0C4 | [0C0] + vsync | vsync end |
| 0x0C8 | [0C4] + vbp | active start |
| 0x0CC | [0C8] + height | active end = frame total − 1 |

hfp/hbp/vfp/vbp are the front and back porches. Horizontal values are in load
clocks of 8 pixels (4 if strap bit 3 is clear).

STRAP (0x094) is a software-written register despite its name:

| Bit | TurboGX+ | Meaning | Source |
|---|---|---|---|
| 25 | by mode | two buffers fit (2·w·h ≤ 4 MiB) | PROM |
| 23 | by mode | width below 1024; CONFIG is then programmed for twice the width | PROM |
| 18 | 1 | VRAM DSF pin mode: 0 = compatible with LSC/LAF boards, 1 = one DSF pin per bank | data sheet |
| 7 | by mode | monitor flag `0OFFSET`, probably no blanking pedestal **[inferred]** | PROM |
| 11 | not used | LSC: set this around a CONFIG write that changes DST_DISABLE | IPX, LX PROMs |
| 6 | 1 | dot clock: 1 = ALT_OSC, 0 = MAIN_OSC (the IPX PROM clears it only for 92.9405 MHz) | PROMs |
| 5 | 1 | core clock: 1 = MAIN_OSC, 0 = MAIN_OSC / 2 | data sheet |
| 3 | 1 | DAC_MUX: 1 = 8 pixels per load clock, 0 = 4 | both |
| 0 | 0 | second VRAM bank fitted (set by the LX PROM when it finds 2 MB) | LX PROM |

The data sheet also puts the VRAM type and EXT_TRANSFER (take VRAM transfer
requests from an external pin) in STRAP, without bit numbers. The LX's value is
0x00001238. Bits 19, 16, 13, 12, 9, 4, 2 and 1 are also set on the TurboGX+. A
wrong bit 5 would overclock the core or halve its speed, so copy the board's
own value rather than inventing one.

HCMISC.CYCLES = ceil(pixel clock / (8 × 1.76056 MHz)) − 4, at most 15: a fixed
568 ns expressed in load clocks, less 4.

Built-in modes (porches and sync in pixels/lines):

| Mode | Pixel clock | hfp, hsync, hbp | vfp, vsync, vbp |
|---|---|---|---|
| 1024×768@60 | 64.125 MHz | 16, 128, 160 | 2, 6, 29 |
| 1024×768@70 | 74.25 | 16, 136, 136 | 2, 6, 32 |
| 1024×768@76 | 81 | 40, 128, 136 | 2, 4, 31 |
| 1024×768@77 | 84.375 | 32, 128, 176 | 2, 4, 31 |
| 1024×800@72 | 81 | 40, 128, 136 | 2, 4, 31 |
| 1024×800@74 | 84.375 | 32, 128, 176 | 2, 4, 31 |
| 1024×800@85 | 94.5 | 16, 128, 152 | 2, 4, 31 |
| 1152×900@66 | 94.5 | 40, 128, 208 | 2, 4, 31 |
| 1152×900@76 | 108 | 32, 128, 192 | 2, 4, 31 |
| 1280×1024@67 | 117 | 16, 112, 224 | 2, 8, 33 |
| 1280×1024@76 | 135 | 32, 64, 288 | 2, 8, 32 |
| 1600×1280@76 | 216 | 24, 216, 280 | 2, 8, 50 |

**Pixel clock.** The ALT block (0x280000) is the ICS1562A's programming port:
a write to ALT+0 drives the data nibble on bits 31:28 and the strobe on bit
27. One synthesizer register is loaded with four writes:

```
alt[0] = reg  << 28 | 1 << 27;   alt[0] = reg  << 28;             /* falling strobe: address */
alt[0] = data << 28;             alt[0] = data << 28 | 1 << 27;   /* rising strobe: data */
```

Sequence: register 13 = 0; registers 0–12 from the table; register 15 = 0;
register 13 = 0 thirty-two times; set THC+0x094 bit 6; wait 1 ms.

| Clock (MHz) | Registers 0 … 12 |
|---|---|
| 47.25 | 5 0 0 2 8 1 f f c a 0 1 0 |
| 54 | 4 0 2 2 8 1 f f c a 0 1 0 |
| 64.125 | 3 0 1 2 8 1 f f c a 0 1 0 |
| 74.25 | 5 0 3 4 8 1 f f d a 0 1 0 |
| 81 | 6 0 0 5 8 1 f f d a 0 1 0 |
| 84.375 | 3 0 1 3 8 1 f f d a 0 1 0 |
| 94.5 | 2 0 0 2 8 1 f f d a 0 1 0 |
| 108 | 3 0 2 4 8 1 f f d a 0 1 0 |
| 117 | 2 0 2 3 8 1 f f d a 0 1 0 |
| 135 | 3 0 4 5 8 1 f f e a 0 1 0 |
| 189 | 2 0 0 2 8 1 f f d a 0 0 0 |
| 216 | 3 0 2 4 8 1 f f d a 0 0 0 |

The table follows this formula (decoded in the SunTurboGX project; it
reproduces all twelve entries exactly), which gives values for other clocks:

```
N = (A == 0) ? 7·(M+1) : 6·(M+1) + A          with A ≤ M
f = 27 MHz × N / ((R+1) × 2^S)                 i.e. 2 × 13.5 MHz reference
```

| Register | Contents |
|---|---|
| 0, 1 | R[3:0], R[6:4] |
| 2 | A |
| 3, 4 | M[3:0]; M[5:4] in bits 1:0 of register 4. Register 4 bit 3 = 1 doubles the prescaler (the factor 2 in the formula) |
| 5 | N1: LOAD output divider; 1 = divide by 4 |
| 6, 7 | N2: divider for an output the board may not use (FF on the TurboGX+, 00 on the LX) |
| 8 | N2[8] in bit 3; VCO gain in bits 2:0. The data sheet allows 4 up to 120 MHz, 5 up to 200, 6 up to 260. The PROM uses 4 for f × 2^S of 94.5–128 MHz, 5 for 148–234, 6 for 270 |
| 9, 10, 12 | phase detector, output control and test: A, 0, 0 in every known setting |
| 11 | S, the post-divider |

Field names are from the ICS1562B data sheet, the successor part. The LX PROM
labels the 117 MHz setting 118.125 MHz, but the registers give 117.

**Other modes on real boards.** The two projects report these working:
800×600@72, 1280×1024@60, 1600×1200@60 and @75, 1920×1080@55 and
1920×1200@60, plus 2048×1152@60 (marked "unsupported but works"). Failures
at other 1920-wide settings were mostly "out of range" or a monitor that
misidentified the mode, so they say more about the monitor than the board.

**Double buffering.** Sundiag's `dbuf.c` ("Quadro family") gives the MISC
layout below; other MISC bits are as in §3. All three PROMs write 0x00229540,
which means "read buffer 0, write both" here but is nonsense in the 1988
layout. So the layout belongs to the single-chip parts in general, even on
one-buffer boards such as the IPX **[inferred]**.

| Where | Bits | Function |
|---|---|---|
| FBC MISC | 25 | request a flip at vertical blank |
| | 24 | flip pending (poll until 0) |
| | 23:22 | 01 = double-buffered window |
| | 13:12 | read buffer: 01 = 0, 10 = 1 |
| | 11:10 | write buffer 0: 01 enable, 10 disable |
| | 9:8 | write buffer 1: 01 enable, 10 disable |
| THC HCMISC | 21:20 | 01 = "DB1 mode" |
| FHC CONFIG | 9 | displayed buffer |
| THC 0x094 | 25 | two buffers available |

The flip bits, DB1 mode and CONFIG bit 9 rest on `dbuf.c` alone. The value the
OS drivers write to MISC (0x0022B280, §9.1) uses the 1988 layout; here it
reads as "buffer 0 unchanged, buffer 1 writes off", harmless for
single-buffered use.

**DAC.** The PROM writes index 6 = 0x43 and index 9 = 0x06 (0 IRE pedestal,
SYNC output on), the Bt467 data sheet's own example. Sun therefore expected
the extended registers to be reachable, i.e. CEXT high **[inferred]**. The LX
PROM does the same.

## 13. Implementer's checklist (what software actually exercises)

Minimum for SunOS/Solaris/NetBSD/Linux/X11 compatibility:

1. FHC CONFIG readable (FBID 0x6x, REV, RES) and writable; FBC+0 alias.
2. THC timing registers (for sizing), HCMISC (VIDEO, INTEN, INT W1C,
   REV), cursor XY + 2×32 rows, overlay via DAC OL0/OL1.
3. Bt458-compatible 4-port DAC on data bits 31:24 (§7): commit on blue, ADDR access
   resets the R/G/B counter, ADDR wraps at 0xFF, control registers readable
   and not auto-incremented.
4. FBC: MISC with 2-bit "0 = unchanged" fields; RASTEROP full (f,b,s,d)
   model incl. PLANE/PIXEL/PATT overrides; FCOLOR/BCOLOR; PLANEMASK;
   PIXELMASK (bit 31 = x%32==0); clip window (inclusive); RASTEROFF on
   ABS indexed ports only; indexed-vertex ring semantics (Table 3‑1) for
   POINT/LINE/TRI/QUAD/RECT ABS/REL; DRAWSTATUS/BLITSTATUS read-to-issue
   with exception bit 31 and FULL/BUSY; FONT in COLOR1 and COLOR8 with
   auto-increment of X0, X1 and Y0; BLIT with arbitrary overlap; pattern
   fill with PATTALIGN (additive); OVERLAP vs NONOVERLAP edge rules; STATUS
   write semantics; MISC VBLANK W1C.
5. TEC: MV/CLIP/VDC must accept writes of 0; DATA via INTERNAL0/1 for
   context switches; full transform pipeline only for sundiag/XGL.
6. Draw every quad with two active edges per scan line, including
   self-intersecting ones, with edges sorted on each line (§3.4). Report
   DRAW_SOFTWARE when a scan line crosses four edges.

Known emulator gaps (for comparison): MAME implements only IRECT ABS,
FONT and BLIT (exclusive-end bug, fixed 1152 stride, status always 0, MODE
overwrite instead of field-preserve, FHC aliased to FBC); TME implements
only copy/fill/invert and COLOR1 FONT with clip disabled.

## 14. Sources and confidence

Primary (Sun):
* `Inputs/doc/Sun_GX_FBC_Jan1988.pdf` — FBC Reference Manual v3.0
  (C. Priem, 21 Jan 1988). Scan lacks the IPOINT/ILINE register-summary
  page and chapter 4 (window/clip/pick/test windows).
* `Inputs/doc/Sun_GX_TEC_Jan1988.pdf` — TEC & Cursor Reference Manual v3.0.
  Scan lacks chapter 1 and the first register-summary page.
* `Inputs/doc/BT458.pdf` — Bt457/Bt458 data sheet, Conexant L45801 Rev. N,
  2 September 1999 (not a Sun document; a later revision than the chips on
  1988-era boards).
* `Inputs/doc/BT467.pdf` — Bt467 data sheet, Brooktree L467001 Rev. D, 1994
  (scan; read through OCR).
* `Inputs/doc/priem1990.pdf` — C. Priem, "Developing the GX Graphics
  Accelerator Architecture", IEEE Micro, February 1990, pp. 44–54. Best
  source for the test window, the rasteriser and memory timing.
* `Inputs/doc/software-in-silicon-*.pdf` — C. Priem, "Software in Silicon",
  Compcon Spring '90, pp. 195–197. Shorter version of the above.
* `Inputs/doc/HC1.8.2.pdf` — Sun GX Series slides, Hot Chips 1, June 1989.
  Feature list, block diagram, board layout, launch models.
* `Inputs/doc/Sun Technology Journal 1 …1989.05.pdf` — SPARCstation 1
  article, May 1989. One paragraph on the GX; no programming information.

Cited by Priem but not available here: C. Malachowsky and C. Priem, "The GX
Graphics Accelerator Architecture", SunTech Journal 2(4), Autumn 1989, pp.
85–93; C. Malachowsky, "Designing a Low-Cost Scalable Graphics
Accelerator", High Performance Systems X(5), May 1989, pp. 68–78. Priem also
mentions 15 patent applications on the FBC and 6 on the TEC.
* SunOS 4.1.3/4.1.4: `sys/sundev/cgsix.c` (P4), `sys/sbusdev/cgsix.c`,
  `sys/sundev/cg6reg.h`, `usr.lib/libpixrect/cg6/*`,
  `diagnostics/sundiag/tests/cg6/*` (incl. 1988 `lego-*-reg.h`).
* Solaris 2.5: `uts/sun/io/cgsix.c`, `uts/sun/sys/cg6{reg,var,fbc,tec,thc}.h`,
  `uts/common/io/winlockio.c`, `uts/sun4m/sys/pmc*.h`.
* SunOS 3.4 and NeWS 1.1: checked, no cg6 support (pre-date the GX; NeWS
  1.1 has cg2/gp1/memory back-ends only).

Secondary (open source; see `work/notes/opensource.md` for URLs): NetBSD
`sys/dev/sun/cgsix*`, OpenBSD `sys/dev/sbus/cgsix*`, Linux
`drivers/video/fbdev/cg6.c`, Xsun `sunGX.c`, xf86-video-suncg6, MAME
`bus/sbus/cgsix.cpp`, TME `sun-cgsix.c`, Sun "Writing FCode Programs" cg6
sample.

Single-chip GX: LSI L64845 SGX technical manual, 1992, and Sun STP3010 data
sheet, July 1997 (both in `Inputs/doc/`); IPX PROM annotated by Peter Maydell;
LX PROM detokenized by Malte Dehling. Links are in `gx-chips.md`.

TurboGX+: https://github.com/mdehling/tgx-plus-vesa-mod (Sun's PROM,
detokenized by Malte Dehling, and the board photo) and
https://github.com/MelkhiorVintageComputing/SunTurboGX (Romain Dolbeau:
ICS1562 register decoding, and modes tested on hardware).

Analysis notes with file:line citations: `work/notes/tgxplus.md`,
`work/notes/drivers.md`,
`work/notes/userland.md`, `work/notes/opensource.md`.

### 14.1 Conflict register

| # | Topic | Sources disagree | Resolution used here |
|---|---|---|---|
| 1 | RASTEROP RAST/PLOT bits | manual + Sun headers 17/16; NetBSD/Xsun 18/17 | 17/16 (Sun) |
| 2 | FHC TESTX/TESTY nibble order | manual + 1988 header: TESTY 7:4; Solaris/NetBSD: TESTX 7:4 | open; software always writes equal codes (11/11, 15/15, 0/0) |
| 3 | PATTALIGN sign | manual subtract; pixrect "adds" | add (pixrect) |
| 4 | Cursor plane → overlay | manual A=MSB (OL1); all software A(0x900)=OL0; Bt458 data sheet confirms colour 1 = OL0 | software |
| 5 | Cursor position origin | manual/NetBSD/X: top-left; OpenBSD +32 | top-left (manual) |
| 6 | Blit end corners | drivers inclusive; MAME exclusive; pixrect +w with clip | inclusive |
| 7 | MISC write semantics | all drivers rely on 0 = unchanged; MAME overwrites | 0 = unchanged (manual) |
| 8 | THC HCMISC layout | 1988 lego header (malformed 33-bit struct) vs 1989+ headers & manual | manual |
| 9 | Timing 1152×900 refresh | manual 66.950 Hz vs its own totals 65.95 Hz | 65.95 Hz |
| 10 | FCode timings 1024×1024 / 1152×870 HCHD | FCode doc 0x…54 vs manual 0x…58/0x…5A | manual (consistent widths) |
| 11 | FHC RES=3 label | 1600×1200 (BSD/Linux) vs 1600×1280 (manual, TME, FCode) | 1600 wide; height from THC |
| 12 | TurboGX revision ids | TME REV 0xB/THC 4 vs MAME VERSION 1/THC 1 | REV 11: real boards report it (NetBSD boot messages) |
| 13 | Manual Table 3-1 Z rows | prints Y registers | assume Z (typo) |
| 14 | P4 resolution decode | cgsix.c table vs p4reg.h codes | cg6 P4 shipped 1152×900 only |
| 15 | Bt458 read at control index 0/1 | Bt467 sheet: 0x00/0x01; Bt458 sheet: invalid data | only test for 0x80 (= Bt467) |
| 16 | FBC set-up time (2 clocks) | Micro: 86 ns; Compcon: 80 ns | 86 ns (matches the 43 ns clock) |

### 14.2 Open questions

FBC 0x020–0x07C and 0x140–0x7FC; COLORn and I*COL{R,G,B,A} registers;
DHC block; THC 0x090, the remaining STRAP bits and the Sense Bus Register
layout; the plain TurboGX's STRAP value;
TESTX/TESTY encoding; cache
disable bits' function; why CPU=68020 on SPARC;
HRMONO/LINEAR/PICK in practice; exact OVERLAP/NONOVERLAP edge rules for
non-rectangular objects; FONT queue depth; how software uses the STP3010's
two-vector commands and font FIFO.
