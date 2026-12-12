# cg6 / GX ("Lego") — operational semantics from Sun userland (libpixrect + sundiag)

Source tree root: `/home/dolbeau3/GX_Analysis/Inputs/OS/SunOS-4.1.4/`
Abbreviations used in citations:

* `LP/` = `usr.lib/libpixrect/cg6/` (production pixrect library, SCCS 1.1 94/10/31)
* `PR/` = `usr.lib/libpixrect/pr/` (generic pixrect dispatch)
* `DG/` = `diagnostics/sundiag/tests/cg6/` (sundiag `cg6test`, incl. Curtis Priem's 1988 "wings" TEC demo)

Note: `DG/cg6var.h` is an **older** copy (SCCS 1.12 89/03/30) of `LP/cg6var.h` with a different
`cg6_setregs`. That difference is useful evidence and is covered in §2.4.

All register accesses are 32-bit word accesses. Bit-field structs are big-endian MSB-first
(SPARC/68k), so the first declared field is in the most significant bits. "Codename" Lego = cg6 = GX.

---------------------------------------------------------------------------------------------------

## 0. Address map as used by software

mmap offsets of `/dev/cgsixN` (virtual, `DG/cg6reg.h:62-74`, identical to `sundev/cg6reg.h` used by `LP/cg6.c`):

| object | mmap offset | contents |
|---|---|---|
| FBC | 0x70000000 | FBC regs, 8 KB page (`CG6_FBCTEC_SZ`) |
| TEC | 0x70001000 | TEC = FBC page + 0x1000 (`CG6_TEC_POFF`; `DG/cg6var.h:59` `cg6_tec_from_fbc = fbc+4096`) |
| CMAP | 0x70002000 | Brooktree DAC |
| FHC | 0x70004000 | FHC config |
| THC | 0x70005000 | FHC page + 0x1000 |
| ROM | 0x70006000 | 64 KB |
| COLOR (DFB) | 0x70016000 (= ROM + 64 KB) | 8-bit dumb frame buffer |

Physical SBus offsets (`DG/cg6reg.h:21-29`): ROM 0, CMAP 0x200000, FHC 0x300000, THC 0x301000,
FBC 0x700000, TEC 0x701000, COLOR 0x800000. P4 (non-sun4c) adds P4REG 0x300000, ROM 0x380000,
"OVERLAY 0x400000 /* FAKE */", ENABLE 0x600000 (`DG/cg6reg.h:31-41`). `DG/map.c:34-57`
`map_lego_alt()` maps physical offset 0x280000 (unknown purpose; never called).
`DG/map.c` uses the virtual offsets when the device name begins `/dev/cgsix`, physical otherwise.

DFB: 1 byte/pixel, linear, `md_linebytes = mpr_linebytes(width, 8)` (width rounded to 16-bit
multiple) (`LP/cg6.c:26,38-39`). The pixrect's `md_image` points at the DFB and every software
fallback (`mem_rop`, `mem_vector`, ...) writes it directly.

---------------------------------------------------------------------------------------------------

## 1. Waiting: idle, FIFO-full, and when waits are used

### 1.1 Primitives

* **Idle wait**: poll `STATUS` (FBC+0x010) until bit 28 `L_FBC_BUSY` (0x10000000) is clear.
  * `LP/cg6var.h:66-67` `cg6_waitidle(fbc): do {} while (fbc->l_fbc_status & L_FBC_BUSY)`
  * `DG/macros.h:19-20` `busy()`; `DG/render_main.c:117,138,146,213,367` (`BUSY` = 0x10000000, `DG/render_main.h:23`)
* **Draw start + flow control**: *reading* `DRAWSTATUS` (FBC+0x014) starts the queued draw
  ("now read DRAW_STATUS register to effect the DRAW op", `LP/cg6_rop.c:210`). The value is
  re-read while **bit 31 (exception) AND bit 29 `L_FBC_FULL` (0x20000000)** are both set:
  `LP/cg6var.h:81-84`

  ```c
  #define cg6_draw_done(fbc, r) \
      do (r) = (int)(fbc)->l_fbc_drawstatus; \
      while ((int)(r) < 0 && (r & L_FBC_FULL))
  ```

  After the loop, `r < 0` (bit 31 = `L_FBC_DRAW_EXCEPTION`) means "hardware refused, do it in
  software" (`fbc_exception(s) ((int)(s) < 0)`, `LP/cg6var.h:64`).
  `DG/render_main.c:255-260,373-377` does the same: `if ((ds = DRAWSTATUS) < 0) { while (ds & FULL) ds = DRAWSTATUS; if (ds < 0) error }`.
  `DG/macros.h:13-14` `draw()` is simpler and just loops `while (DRAWSTATUS & FULL)`.
* **Blit start**: the same protocol on `BLITSTATUS` (FBC+0x018), `LP/cg6_rop.c:246-248`;
  `DG/macros.h:16-17` `blitwait()`.
* So FULL is reported *together with* bit 31. "Exception without FULL" means a real (software
  fallback) exception. "Exception with FULL" means the command was not accepted, so re-read
  (re-issue) the status register. Re-reading a status register is how a command is retried.

### 1.2 Where idle waits are placed

* `cg6_setregs` (`LP/cg6var.h:103-118`), the common attribute-setup macro, writes:
  1. `RASTEROFFX`, `RASTEROFFY`, `FCOLOR`: **before** the idle wait
  2. `cg6_waitidle()`
  3. `STATUS = 0`, `RASTEROP = ...`, `PLANEMASK = ...`, `CLIPCHECK = 0` ("can set this before idle in FBC1", `:116`)

  So rasteroffset/fcolor are written while a previous primitive may still be running. This
  implies those are pipelined/latched per-primitive, or it's a latent race. RASTEROP/PLANEMASK
  and STATUS are written only when idle.
* The diagnostics change `FCOLOR` between queued quads **without any idle wait**. They only
  check DRAWSTATUS/FULL (`DG/render_main.c:243,261,307,325`). That is strong evidence that FCOLOR
  is pipelined with the primitive stream.
* `cg6_reset_uregs`: "Wait at the beginning here, before reading/setting any of the registers.
  An application could get a bus error here if the waitidle was not at the beginning."
  (`LP/cg6.c:90-93`). **Register access while busy can bus-error** (at least the
  read-modify-write of MISC/RASTEROP done there).
* MISC writes (`cg6_color_mode`), AUTOINC, X0/X1/Y0, CLIPMIN/MAX and PIXELMASK are written
  without any wait, but always after a `cg6_setregs`, which waited (e.g. `LP/cg6_rop.c:142-187,298,343`).
* **FONT register writes are never flow-controlled in software.** There is no FULL poll in any
  FONT loop (`LP/cg6_rop.c:344-347`, `LP/cg6_stencil.c:303-310`, `LP/cg6_batch.c:168-170`). Batchrop
  also rewrites X0/X1/Y0/AUTOINC for the next glyph while the previous glyph may still be
  rendering (`LP/cg6_batch.c:168-170`). The hardware must therefore stall the bus (or process
  synchronously) on FONT/X0/X1/Y0/AUTOINC/PIXELMASK writes. A compatible device must not drop
  such writes.
* The diags wait for idle before every macro primitive (`DG/macros.h:2,9,29,39,47,53,67`),
  before MISC/FHC changes (`DG/dbuf.c:191,203,216,229,241,255,267,292`), and before writing
  PLANEMASK (`DG/render_main.c:146-150`).

### 1.3 Dumb-framebuffer (DFB) access while the accelerator is active

* `cg6_get`/`cg6_put` call `cg6_waitidle` then `mem_get`/`mem_put` (`LP/cg6_getput.c:25,37`).
* Reading the screen into another pixrect (Case 1, cg6 as source) calls `cg6_waitidle` on the source FBC, then treats the
  DFB as a memory pixrect (`LP/cg6_rop.c:66-80`).
* Stencil punt to `mem_stencil` waits for idle first (`LP/cg6_stencil.c:38-44`).
* There is **no** idle wait before the software fallbacks that run after a DRAW/BLIT exception (`LP/cg6_rop.c:213-217,250-256`,
  `LP/cg6_vec.c:51-52`, `LP/cg6_polypoint.c:64-66`) and, notably, in `cg6_polyline` (`LP/cg6_polyline.c:93-100,110-117,123-130`),
  where `mem_vector` writes the DFB while earlier, accepted line segments may still be in flight.
  Either the DFB port is coherent/serialized with the FBC on hardware, or this is a latent bug (see open questions).

---------------------------------------------------------------------------------------------------

## 2. RASTEROP (FBC+0x108) and the per-op setup

### 2.1 Field layout (from `LP/cg6fbc.h:105-118`, bit numbers derived)

| bits | field | encodings (0 is always IGNORE = leave unchanged) |
|---|---|---|
| 31:30 | plane | 0 ign, 1 ZEROES, 2 ONES, 3 MASK (use PLANEMASK reg) |
| 29:28 | pixel | 0 ign, 1 ZEROES, 2 ONES, 3 MASK (use PIXELMASK reg) |
| 27:26 | patt | 0 ign, 1 ZEROES, 2 ONES, 3 MASK (use PATTERN regs) |
| 25:24 | polyg | 0 ign, 1 OVERLAP, 2 NONOVERLAP, 3 illegal |
| 23:22 | attr | 0 ign, 1 UNSUPP, 2 SUPP, 3 illegal |
| 21:18 | unused | |
| 17 | rast | 0 BOOL, 1 LINEAR |
| 16 | plot | 0 PLOT, 1 UNPLOT |
| 15:12 | rop11 | "rasterop for f==1, b==1" |
| 11:8 | rop10 | f==1, b==0 |
| 7:4 | rop01 | f==0, b==1 |
| 3:0 | rop00 | f==0, b==0 |

The "2-bit field, 0 = ignore" convention is used deliberately. `cg6_setregs` writes plane=0 and
pixel=0 (`LP/cg6var.h:109-114`), so the plane/pixel selections made once in `cg6_reset_uregs`
(plane=MASK, pixel=MASK, `LP/cg6.c:111-112`) persist across all later RASTEROP writes.

### 2.2 The library's RASTEROP formula (production, `LP/cg6var.h:109-114` + `LP/cg6_util.c:8-24`)

```
RASTEROP = (patt & 3) << 26 | (polyg & 3) << 24 | ATTR_SUPP(2) << 22 | RAST_BOOL(0) << 17
         | cg6_rop_table[PIXOP_OP(op)]          /* plane=0(ign), pixel=0(ign), plot=0 */

cg6_rop_table[r] = r<<12 | r<<8 | ((r&3)*5)<<4 | ((r&3)*5)      /* r = 4-bit pixrect op */
  = 0x0000,0x1155,0x22AA,0x33FF,0x4400,0x5555,0x66AA,0x77FF,
    0x8800,0x9955,0xAAAA,0xBBFF,0xCC00,0xDD55,0xEEAA,0xFFFF
```

The pixrect op encoding is `PIX_SRC = 0xC<<1`, `PIX_DST = 0xA<<1`, `PIX_NOT(op) = op ^ 0x1E`,
`PIX_COLOR(c) = c<<5`, `PIXOP_OP(op) = op>>1 & 15`, `PIX_OPCOLOR(op) = op>>5`,
`PIX_DONTCLIP = 1` (`PR/pixrect.h:208-228`, `PR/pr_impl_util.h:172-176`). In the 4-bit op `r`,
bit index = `S*2 + D`.

Concrete words with `patt=ONES(2)`, `polyg=OVERLAP(1)` (rect fill, blit, font, lines, points). The
high half is `0x0980`:

| pixrect op | r | RASTEROP |
|---|---|---|
| PIX_CLR | 0x0 | 0x09800000 |
| PIX_SRC | 0xC | 0x0980CC00 |
| PIX_DST | 0xA | 0x0980AAAA |
| PIX_NOT(PIX_DST) | 0x5 | 0x09805555 |
| PIX_NOT(PIX_SRC) | 0x3 | 0x098033FF |
| PIX_SRC ^ PIX_DST | 0x6 | 0x098066AA |
| PIX_SRC \| PIX_DST | 0xE | 0x0980EEAA |
| PIX_SRC & PIX_DST | 0x8 | 0x09808800 |
| PIX_SET | 0xF | 0x0980FFFF |

Other high halves: polygon NONOVERLAP + patt ONES gives `0x0A80`; replrop/polygon with pattern
MASK gives `0x0D80` (overlap) and `0x0E80` (nonoverlap). Stencil additionally ORs in
`PIXEL_MASK<<28 = 0x30000000` by read-modify-write of RASTEROP (`LP/cg6_stencil.c:207-209`), which
shows that RASTEROP reads back its full current state.

### 2.3 Derived semantic model of the 16-bit ROP field

The low 16 bits behave as a **4-input truth table per bit-plane**:

```
result_bit = ROP16[ (F<<3) | (B<<2) | (M<<1) | D ]
  F = fcolor bit of that plane, B = bcolor bit, D = destination bit,
  M = "source/mask" bit: 1 for solid draws with PATTERN_ONES, the expanded FONT bit in COLOR1
      mode, the source-pixel bit in a blit or COLOR8 font write, the pattern bit with PATTERN_MASK.
```

With the library table, F=1 gives nibble = r and F=0 gives nibble = r(S=0,D) replicated. B is a
don't-care. So the library computes `dst = r(S = F AND M, D)`:

* solid fill: `S = fcolor` (M=1)
* blit / COLOR8: `fcolor = ~0`, so `S = source pixel`
* COLOR1 glyph: `S = fcolor` where the glyph bit is 1, 0 where it is 0 (opaque with an implicit
  background of 0)

This is why the table comment says "When fcolor == 1 we always use the passed in rop" (`LP/cg6_util.c:4-6`).

The model is consistent with every value used in the corpus:

* the table;
* the old formula in §2.4;
* `0xe980cc00` / `0xa980cc00` used by the diags with fcolor=0x55, bcolor=0xaa (rop11=rop10=0xC, rop01=rop00=0): result = F where M=1;
* the default `0x6666` (XOR, `LP/cg6.c:116-119`).

The identity of M (font bit AND pattern bit? source pixel?) is inferred from the usage, not stated in the code.

### 2.4 Older formula (diag copy, `DG/cg6var.h:102-123`) and the REVERSEVIDEO path

```
RASTEROP = PLANE_MASK<<30 | PIXEL_ONES<<28 | patt<<26 | polyg<<24 | ATTR_SUPP<<22 | RAST_BOOL<<17
         | (r&15)<<8 /*rop10*/ | (r&3)<<2 | (r&3)       /*rop00*/      (rop11 = rop01 = 0)
```

The old version also wrote `BCOLOR = 0` in every setregs (`DG/cg6var.h:107`) and called
`cg6_fix_tec()` (clear TEC CLIPCHECK bit 31 if set, `DG/cg6var.h:61-65,120`). Because B was forced
to 0, rop11/rop01 were never selected. The production library dropped the per-call `BCOLOR=0`
(it is set once in reset, `LP/cg6.c:100`) and filled rop11/rop01 so the result no longer depends on B.

`LP/cg6_rop.c:395-404` still uses the **old** layout for a reverse-video 1-bit source:
`RASTEROP = (RASTEROP & ~0xffff) | op<<8 | (op&3)<<2 | (op&3)` with `op = PIX_OP_REVERSESRC(op)`
(`= (op&3)<<2 | (op>>2)&3`). It only works because BCOLOR stays 0.

### 2.5 Color selection rules (fcolor)

* `cg6_rop`, needs a source (`LP/cg6_rop.c:104-139`):
  * 1x1 source pixrect is "weird fill": `color = pr_get(src,0,0)`; for a 1-bit source with value 1, use `PIX_OPCOLOR(op)` or `~0` if that is 0; then treat as no-source fill.
  * 8-bit source, or op color 0: `color = ~0`. Otherwise `color = PIX_OPCOLOR(op)`.
* No source needed (e.g. `PIX_NOT(PIX_DST)`): `spr = 0`. `color` is left **uninitialised** in `cg6_rop` (`LP/cg6_rop.c:99,138-139`); harmless because F is don't-care for such ops in the table.
* `cg6_batchrop`, `cg6_replrop`: `color = PIX_OPCOLOR(op)`, 0 becomes `~0` (`LP/cg6_batch.c:42-44`, `LP/cg6_replrop.c:64-67`).
* `cg6_vector`: `PIX_OPCOLOR(op)` if nonzero, else the `color` argument (`LP/cg6_vec.c:31`).
* `cg6_line`, `cg6_polyline`, `cg6_polypoint`, `cg6_polygon_2`: `PIXOP_COLOR(op)` (polygon with source: `~0` if 8-bit or 0).
* PLANEMASK = `mprp.planes` (from `pr_putattributes`, default 255, `LP/cg6.c:44`) on every setregs.
* BCOLOR = 0 (reset). PIXELMASK = ~0 except during stencil.

### 2.6 Diagnostic raw values

* `DG/render_main.c:54-58`: FCOLOR 0x55, BCOLOR 0xaa, **RASTEROP 0xe980cc00** (plane MASK, pixel ONES, patt ONES, polyg OVERLAP, attr SUPP, rop 0xCC00), PLANEMASK 0xff, PIXELMASK 0xffffffff.
* `DG/dbuf.c:160-182` (`setup()`): RASTEROFF 0, AUTOINC 0, CLIPMIN 0,0, **CLIPMAX = width,height (not -1)**, CLIPCHECK 0, FCOLOR 0xff, BCOLOR 0, **RASTEROP 0xa980cc00** (plane ONES, so the plane mask is ignored), PLANEMASK 0xff, PIXELMASK ~0, PATTALIGN 0, PATTERN0-7 = 0xffffffff.

---------------------------------------------------------------------------------------------------

## 3. Reset / initial state written by the library (`LP/cg6.c:79-132`, called from `cg6_make`, `:56-57`)

1. `cg6_waitidle`
2. RASTEROFFX = RASTEROFFY = 0; BCOLOR = 0
3. MISC read-modify-write: blit=NOSRC(1), data=COLOR1(2), draw=RENDER(1); the other fields are kept as read
4. RASTEROP read-modify-write: pixel=MASK, plane=MASK, polyg=NONOVERLAP, attr=SUPP, rast=BOOL, rop11..00 = 6 (XOR, `0x6666`)
5. CLIPCHECK = 0 ("(one-time) clear Z (and others too) bits in FBC CLIP CHECK")
6. PIXELMASK = ~0, PLANEMASK = ~0
7. TEC CLIPCHECK (TEC+0x004) = 0 (`bzero(&tec->l_tec_clip, 4)`)
8. CLIP = (0, 0, w-1, h-1) (inclusive max)

`render_main` init (`DG/render_main.c:44-58,75-77`): **STATUS = 0**, RASTEROFF 0, AUTOINC 0, CLIPCHECK 0,
clip = window, then the attributes in §2.6, then TEC MV_MATRIX = CLIPCHECK = VDC_MATRIX = 0. A commented-out
block (`:59-72`) would set PATTALIGN 0, PATTERN alternating 0x55555555/0xaaaaaaaa, and MISC **0x0004aac0**
(blit=ign, data=COLOR1, draw=RENDER, bwrite0=EN, bwrite1=EN, bread=0, bdisp=0, index_mod=1, index=0 per the header layout).

STATUS writes: `cg6_setregs` writes `STATUS = 0` before each primitive (`LP/cg6var.h:108`). The header
says bit 31 written = `L_FBC_ACC_CLEAR` (`LP/cg6fbc.h:437`). Writing 0 therefore does not clear the
accumulator. Its effect is unknown (perhaps it clears sticky DRAW/BLIT status bits).

---------------------------------------------------------------------------------------------------

## 4. Solid rectangle fill (no source) — `LP/cg6_rop.c:96-219`

```
cg6_setregs(rasteroff=0,0; op; planemask; fcolor=color; patt=ONES; polyg=OVERLAP)
CLIPMINX/Y/MAXX/Y = dx, dy, dx+dw-1, dy+dh-1     (absolute screen coords incl. region offset)
IRECTABSY = y ; IRECTABSX = x                    (vertex 0; Y first, X write advances vertex)
IRECTABSY = y+dh-1 ; IRECTABSX = x+dw-1          (vertex 1; inclusive corner)
r = DRAWSTATUS (retry while exc && FULL)
if r<0: mem_rop(...) software fill of same rectangle
```

* The coordinates are inclusive on both corners. The clip window equals the rectangle.
* If `PIX_DONTCLIP` is set, the library clamps dx/dy/dw/dh to the screen itself (`LP/cg6_rop.c:156-185`) rather than trusting the hardware.
* Diags: `rectangle(x1,y1,x2,y2)` uses the same order Y,X,Y,X then `draw()` (`DG/macros.h:52-58`); `clear_window` (`DG/render_main.c:360-378`) fills `(SKY<<4)|SKY`.
* `cg6test` compares hardware rects/XOR fills bit-exactly against `mem_rop` (`DG/cg6test.c:376-392,457-547`), so IRECT must cover exactly `[x0..x1]x[y0..y1]`.

---------------------------------------------------------------------------------------------------

## 5. BLIT (screen to screen) — `LP/cg6_rop.c:225-260`

Setup as in §4 (patt=ONES, polyg=OVERLAP, fcolor=`~0` because the source is 8-bit, clip = destination rect `dx..dx+dw-1, dy..dy+dh-1`). MISC is not
touched. It holds whatever the last `cg6_color_mode` left (blit=NOSRC, draw=RENDER, data COLOR1/COLOR8).

```
X0 = sx      ; Y0 = sy           (source top-left, absolute incl. region offset)
X1 = sx + dw ; Y1 = sy + dh      (source bottom-right; NOTE: +dw, not +dw-1)
X2 = dx      ; Y2 = dy           (dest top-left)
X3 = dx + dw ; Y3 = dy + dh      (dest bottom-right, same +dw convention)
do r = BLITSTATUS; while (r<0 && (r & FULL))
if r<0: mem_rop(dst, ..., src treated as memory pixrect)   /* software copy */
```

* If X1/Y1/X3/Y3 are inclusive in hardware, the library copies one extra column and row and
  relies on the clip window to suppress them. If they are exclusive, everything is exact. The
  diag macro `blit()` (`DG/macros.h:66-76`) just passes 8 caller values. Its only user would be
  the never-called macro.
* **No overlap/direction handling in software.** Overlapping screen-to-screen copies are issued
  as-is, so the hardware must choose the copy direction or the result is undefined. The diags only
  test non-overlapping copies (`DG/cg6test.c:511-514,564-565`).
* Comment `LP/cg6_rop.c:25-30`: "The CG6 spec states that blit coordinates must be 'correct',
  implying that it will not do basic blit clipping. [ XXX WRONG -- it clips to the dst but not the source ]".
  The hardware clips the destination against the clip window but not the source, and software
  `pr_clip` pre-clips both. MISC.blit = NOSRC ("blit src check") is consistent with "don't check source".
* No source rasteroffset: RASTEROFF is set to 0 before the blit.

---------------------------------------------------------------------------------------------------

## 6. FONT / stencil / memory-to-screen

### 6.1 Common mechanism

* `cg6_color_mode(fbc, mode)` writes `MISC = NOSRC<<20 | mode<<17 | RENDER<<15`
  (`LP/cg6var.h:95-99`): blit 21:20 = 1, data 18:17 = mode, draw 16:15 = 1, all buffer fields 0 = ignore.
  * COLOR1: `MISC = 0x00148000`
  * COLOR8: `MISC = 0x00128000`
* `cg6_setfontxy(x0, x1, y)`: `X0 = x0; X1 = x1; Y0 = y` (`LP/cg6var.h:69-72`).
* `cg6_setinx(ix, iy)`: `AUTOINCX = ix; AUTOINCY = iy` (`LP/cg6var.h:74-76`).
* Each write to `FONT` (FBC+0x01C) renders pixels `X0..X1` on row `Y0`, then advances X0 and X1
  by AUTOINCX and Y0 by AUTOINCY. Data is **left-justified, MSB = leftmost pixel**. Sub-word data
  is shifted up (`*s << 16`).
* Partial words are handled by over-drawing to the left/right and relying on the **clip window**
  set to the exact destination rectangle (comment `LP/cg6_stencil.c:211-216`: "analogous to the left/right masks used on the CG2").

### 6.2 COLOR1 (1-bit memory pixrect to screen) — `LP/cg6_rop.c:385-498`

* `cg6_color_mode(COLOR1)`. Source skew `sx & 15` (and further 4-byte alignment) is absorbed by moving `rdx` left and widening `dw`.
* linebytes % 4 == 0:
  * width ≥ 32: `setinx(32,0)`; per row `setfontxy(rdx, rdx+31, y++)`, then `w` FONT writes of 32-bit words.
  * width < 32: `setinx(0,1)`, `setfontxy(rdx, rdx+31, dy)` once, then one FONT write per row (Y auto-increments).
* Otherwise 16-bit words: `setinx(16,0)` with `x1 = rdx+15`, or `setinx(0,1)` for a single word. Data is `*s << 16`.
* Pixel value = `r(S = fcolor & bit, D)` per §2.3. With the default `bcolor = 0`, zero bits write
  0 for PIX_SRC (opaque). No transparent mode is used by the library.

### 6.3 COLOR8 (8-bit memory pixrect to screen) — `LP/cg6_rop.c:291-383`

* `cg6_color_mode(COLOR8)`. Source is aligned to 2, then 4 bytes; `rdx` moves left by the misalignment and `dw` grows.
* 4 pixels per FONT write: `setinx(4,0)`, per row `setfontxy(rdx, rdx+3, y++)`, then `ceil(dw/4)` writes. Byte 31:24 = leftmost pixel.
* linebytes not a multiple of 4: 2 pixels per write, `x1 = rdx+1`, `setinx(2,0)`, data `*s<<16`; for a 1-2 px wide source, `setinx(0,1)`.
* `fcolor = ~0` (`LP/cg6_rop.c:126-127`) so the ROP sees the data bytes as S.

### 6.4 Batch text (glyphs) — `LP/cg6_batch.c:31-171`

```
cg6_setregs(...PIX_OPCOLOR or ~0, ONES, OVERLAP)
clip = dest pixrect bounds (or full screen if DONTCLIP)
cg6_color_mode(COLOR1)
for each glyph (1-bit, linebytes==2, offset.x==0, not reverse video; else pr_gen_batchrop):
    setinx(0, 1)
    setfontxy(dx, dx+dw-1, cdy)            /* dw already decremented: --dw */
    repeat dh times: FONT = *s++ << 16      /* one 16-bit glyph row per write, Y auto-inc */
```

Partly left-clipped glyphs go through `pr_rop` ("we happen to know that it won't screw up the
frame buffer state", `LP/cg6_batch.c:128-142`). Top clip advances `s`. Right/bottom clip shrinks dw/dh, and the
hardware clip also applies.

### 6.5 Stencil (PIXELMASK as per-pixel write enable) — `LP/cg6_stencil.c`

* The stencil must be a 1-bit memory pixrect with linebytes%4==0 and no reverse video. Otherwise `waitidle` then `mem_stencil` (`:28-45`).
* `cg6_setregs(... patt ONES, OVERLAP)`, then `RASTEROP |= PIXEL_MASK<<28` (`:207-209`). Clip = destination rect.
* The **PIXELMASK is screen-aligned modulo 32**: "Stencil longword is placed in the pixelmask such
  that pixelmask[dx & 31] == first bit of stencil. This is done by rotating the stencil word:
  `(stw>>rshift)|(stw<<lshift)`", with `rshift = dx & 31` (`:296-302`). Pixel at screen x is
  enabled by PIXELMASK bit `31 - (x & 31)`. The mask is not relative to X0.
* No source (fill through stencil): COLOR1, `setinx(32,0)`, per row `setfontxy(dx, dx+31, dy++)`, then per 32-px word `PIXELMASK = rot(stencil); FONT = ~0` (`:258-311`).
* 1-bit source: same, with `FONT = *s++` and the PIXELMASK updated before each FONT write (`:454-538`).
* 8-bit source: COLOR8, `setinx(4,0)`, `x1 = dx+3`. **One PIXELMASK write per 8 FONT writes** (32 pixels), interleaved without waits (`:334-452`).
* PIXELMASK is written mid-stream between FONT writes, so it must be pipelined in order with FONT data.
* At the end `PIXELMASK = ~0` (`:546-547`). The RASTEROP pixel field stays MASK (as after reset).

---------------------------------------------------------------------------------------------------

## 7. Indexed-vertex primitives (points, lines, tris, quads, rects)

### 7.1 Protocol

* Indexed registers: `IxxxABSX/Y/Z` at FBC+0x800 + 0x40*type (`POINT` 0x800, `LINE` 0x840, `TRI` 0x880,
  `QUAD` 0x8C0, `RECT` 0x900), plus `REL` at +0x10 and `COL{R,G,B,A}` at +0x30. Only ABS X/Y are ever used. REL, Z and COL are never written.
* **Write Y first, then X. The X write stores the vertex and advances the vertex index**: "write y
  first, CG6 autoincrements after x reg" (`LP/cg6_vec.c:44`). Used consistently in lines, rects,
  quads and tris (`LP/cg6_line.c:16-45`, `DG/macros.h:28-58`, `DG/render_main.c:233-251`).
* Reading DRAWSTATUS executes the primitive (§1.1).
* **Strip continuation** (inferred from use):
  * Lines: after a line is drawn, the next single ILINEABS vertex draws from the previous end point.
    `cg6_polyline` writes 2 points, reads DRAWSTATUS, then 1 point per segment, and closes by
    re-sending the first point (`LP/cg6_polyline.c:81-130`).
  * Quads: `render_main` writes 2 IQUADABS vertices, then for each quad 2 more vertices +
    DRAWSTATUS. The vertex order `s0[i], s1[i], s1[i+1], s0[i+1]`, then `s0[i+2], s1[i+2]` implies that after a quad, vertices 2,3 become 0,1 (a quad strip) (`DG/render_main.c:231-278`).
* **IPOINTABS write restarts the vertex sequence**: `cg6_polygon_2` writes vertex 0 to
  `IPOINTABSY/X`, then the remaining 1-3 vertices to `IQUADABSY/X`, then DRAWSTATUS. So n=2/3/4 point
  "polygons" are drawn as degenerate/triangle/quad quads (`LP/cg6_polygon2.c:203-224`).
* Points: `cg6_polypoint` writes **IPOINTABSX first, then IPOINTABSY**, then DRAWSTATUS
  (`LP/cg6_polypoint.c:62-64`). This is the reverse of the diag `point()` macro (Y then X,
  `DG/macros.h:46-50`) and of the documented "X autoincrements" rule. Either IPOINT does not
  autoincrement, or this is a library bug (open question).

### 7.2 Raster offset and clipping

* Primitives that take pixrect-relative coordinates set `RASTEROFFX/Y` = region offset (+dx,dy).
  The clip window is in **absolute** screen coordinates (`md_offset .. md_offset+size-1`):
  `cg6_vector` (`LP/cg6_vec.c:27-42`), `cg6_line` (`LP/cg6_line.c:70-91`), `cg6_polyline`
  (`LP/cg6_polyline.c:39-57`), `cg6_polypoint` (`LP/cg6_polypoint.c:38-56`), `cg6_polygon_2`
  (`LP/cg6_polygon2.c:73-92`). Hardware therefore computes `screen = vertex + rasteroff`, then clips against CLIPMIN/MAX.
* rect/blit/font paths set rasteroff = 0 and use absolute coordinates. Whether rasteroff applies to X0..Y3/FONT is not exercised.
* `PIX_DONTCLIP`: clip = full screen `0,0,w-1,h-1`.

### 7.3 Lines

* Thin vector: `ILINEABS` y0,x0,y1,x1 + DRAWSTATUS. On exception, `mem_vector` (`LP/cg6_vec.c:44-55`).
* `cg6_line` (`LP/cg6_line.c:50-170`) is called by `pr_line` first (`PR/pr_line.c:58-63`). It rejects textured lines and width-2 brushes.
  * width ≤ 1: `CG6_VEC`.
  * vertical or horizontal fat line: `IRECTABS` box `x0-(w>>1) .. x0+((w-1)>>1)` (or the y equivalent).
  * otherwise: compute the perpendicular offset with `pr_fat_sqrt`, round in quarter-pixel units, and draw a 4-vertex `IQUADABS` quad.
  * All use polyg=OVERLAP. Comment "XXX Are odd widths handled properly?" (`:14`).
* `cg6_polyline` (`LP/cg6_polyline.c`) rejects width>1 and textures. Exceptions per segment fall back to `mem_vector` for that segment only, and the hardware continues.
* "pixel imperfection": the diag's all-slopes line test is disabled: "does not work due to pixel
  imperfection" (`DG/cg6_lines.c:111-114`). Only 45° lattice lines are compared bit-exactly
  with `mem_vector` (`:118-146`). **HW line rasterization is not bit-identical to the pixrect software Bresenham for general slopes.**

### 7.4 Polygons

* `cg6_polygon_2` handles only 1 boundary with ≤ 4 points (`LP/cg6_polygon2.c:29-36`). Otherwise `PIX_ERR`, and `pr_polygon_2` does it in software (`PR/pr_polygon2.c:91-93`).
* **polyg = NONOVERLAP** (`:81`), unlike everything else (OVERLAP). This is presumably the "don't draw shared edges twice" fill rule for polygon meshes.
* `cg6test` draws a self-intersecting "hour glass" quad (0,0),(100,0),(0,100),(100,100) through the hardware and requires a bit-exact match with `mem` software polygon fill (`DG/cg6_polygons.c:141-162`). The quad rasterizer must fill bow-ties the same way as pixrect's scanline fill.
* Triangle macro: `ITRIABS` Y,X ×3 then `draw()` (`DG/macros.h:28-36`; used `DG/dbuf.c:89`).

### 7.5 Exceptions for indexed draws

All library paths treat `DRAWSTATUS < 0` (after the FULL retry loop) as "nothing drawn" and fall back:
`mem_rop`, `mem_vector`, `mem_polypoint`, or return `PIX_ERR` to a generic software path
(`cg6_line`, `cg6_polygon_2`, `cg6_replrop`). The exception bits (`DRAW_SOFTWARE` 0x8,
`DRAW_HARDWARE` 0x10, `DRAW_HIDDEN/INTERSECT/VISIBLE` 0x4/0x2/0x1, `LP/cg6fbc.h:458-462`) are never decoded,
except STATUS `DRAW_INTERSECT` in the FBC0 workaround (§11.1).

---------------------------------------------------------------------------------------------------

## 8. Pattern registers and PATTALIGN — `LP/cg6_replrop.c`, `LP/cg6_polygon2.c:94-200`

* Used for `pr_replrop` with a 16-pixel-wide, 1-bit memory pattern of height 16/8/4/2/1, with
  `(dx-sx) >= 0`, `(dy-sy) >= 0` and `offset.x % 16 == 0` (`LP/cg6_replrop.c:27-51`). Called from `PR/pr_replrop.c:111-112`.
* RASTEROP patt = **MASK** (3), fcolor = `PIX_OPCOLOR` or `~0`, polyg OVERLAP (replrop) or NONOVERLAP (polygon).
* `PATTERN0..7` (FBC+0x120..0x13C) hold 16 rows of 16 bits. Each register = **two rows: bits 31:16 =
  row 2k, bits 15:0 = row 2k+1** (`sp[0]<<16 | sp[1]`, `:100-117`). Shorter patterns are replicated:
  * h=8/4: the `h/2` words repeat `16/h` times
  * h=2: `row0<<16|row1` in all 8 registers
  * h=1: `row0 | row0<<16` in all 8 registers
* PATTALIGN (FBC+0x11C): `PATTALIGN = (16 - ((dx-sx) & 15)) << 16 | (16 - ((dy-sy) & 15))`
  (`LP/cg6_replrop.c:180`, `LP/cg6_polygon2.c:197-199`). Comment: "**XXX pattalign usage is different
  from FBC Ref Manual v 3.0. pattalign x and y are added to framebuffer x and y instead of subtracted
  as described in manual.** Correct usage requires computing 16 - pattalign x,y" (`LP/cg6_replrop.c:175-178`).
  The effective rule is pattern column = `(X + alignx) & 15` (MSB = column 0) and row = `(Y + aligny) & 15`.
  * Values range 1..16. 16 (=0x10) overflows the 4-bit field: `DG/lego-fbc-reg.h:236-241` puts alignx at bits 19:16 and aligny at 3:0, so 16 sets bit 20 / bit 4. The hardware presumably ignores those bits (or masks to 4 bits).
* Fill uses `IRECTABS` (§4). On exception it returns `PIX_ERR` (generic software fallback). The clip is `dx,dy,dx+dw,dy+dh`, **inclusive max one pixel too large** (`LP/cg6_replrop.c:81`, a library off-by-one).

---------------------------------------------------------------------------------------------------

## 9. TEC (transform engine) usage — `DG/transform.c`, `DG/render_main.c`

Only the diagnostics touch the TEC beyond clearing CLIPCHECK. Register layouts below are from `DG/lego-tec-reg.h`, bit numbers derived.

### 9.1 Register formats

* `MV_MATRIX` (TEC+0x000) (`:297-308`): 31:16 unused, 15 div, 14 autoload, 13 h, 12 z, 11 unused, 10 i (0=3 rows,1=4 rows), 9:8 j (columns-1), 7:6 unused, 5:0 data index.
  * Commented read-back test: writing 0xaaaa reads back **0xa22a** (`DG/cg6test.c:1121-1131`), so bits 11 and 7 are not implemented (matches the unused fields).
* `CLIPCHECK` (TEC+0x004) (`:360-394`): 31 exception, 30 hidden, 29 intersect, 28 visible, 24 enable, then z/y/x groups (8 bits each: acc_backside, acc_lt, acc_inside, acc_gt, lt, gt, enable-lo, enable-hi).
* `VDC_MATRIX` (TEC+0x008) (`:415-423`): 15:13 type (0 INT, 1 FIXED, 2 FLOAT, 4/5 internal), 12 mul enable, 8 k (0=2D, 1=3D), 5:0 data index.
* `COMMAND1..4` (TEC+0x010..0x01C) (`:441-454`): 31:30 m (A cols-1), 29:28 n (B cols-1), 27..24 i11,i22,i33,i44 (identity diagonal signs), 21:16 A index, 13:8 B index, 5:0 C index.
* `DATA00..63` at TEC+0x100..0x1FC. Index usage per `l_tec_coord_t` (`DG/lego-tec-reg.h:248-253`): 0-3 = written x,y,z,w; 4-7 = MV results; 8-10 = VDC results; 11 scratch.
* Vertex inputs: `I` (int) TEC+0x800.., `B` (fraction/fixed) +0xA00.., `F` (float) +0xC00.., with POINT/LINE/TRI/QUAD/RECT at +0x40 steps and ABS/REL at +0x10 (`:99-236`). Type enum `INT=0, FRAC=1, FLOAT=2` (`:256-258`) matches 0x800/0xA00/0xC00.

### 9.2 Matrix build (`DG/transform.c:21-196`)

* Floats are IEEE single, written as raw bit patterns (`*(int*)&f`). Negation is `^ 0x80000000`.
* `CLIPCHECK = 0`; **`VDC_MATRIX = 0x00004000`** (type=FLOAT, mul off, 2D, index 0) before loading data. Hypothesis: the VDC "type" selects the host conversion for DATA register accesses (raw float here).
* Translation (row-major 4x4 at DATA48..63): `[[1,0,0,-px],[0,1,0,-py],[0,0,h,-pz*h/2],[0,0,0,1]]` (`:45-60`).
* Rx at DATA32..47: `[[1,0,0,0],[0,c,s,0],[0,-s,c,0],[0,0,0,1]]` (`:71-86`).
* Concatenate: 4 back-to-back writes to **COMMAND4** with no waits (the DELAYLOOP is empty):

  ```
  0xf0302010  0xf0312011  0xf0322012  0xf0332013
  ```

  m=4, n=4, signs 0, A = 48+k, B = 32, C = 16+k (k=0..3). Interpretation consistent with the data
  layout: each command computes one **column** k: `C[:,k] = B · A[:,k]` (stride 4), i.e. `DATA16 = Rx·T`.
* Ry into DATA32..47, then `0xf0102030, 0xf0112031, 0xf0122032, 0xf0132033` (A=16+k, B=32, C=48+k): `DATA48 = Ry·(Rx·T)`.
* Rz into DATA32..47, then the first command set again: `DATA16 = Rz·Ry·Rx·T` (`:139-172`).
* New data is written into DATA32..47 immediately after the previous COMMAND4 writes. The TEC must
  serialize data writes behind pending commands (or execute commands synchronously).
* VDC 2D matrix at DATA12..15 = `{scalex=0.1, tranx=(minx+maxx)/2, scaley=-0.1, trany=(miny+maxy)/2}` (`:177-185`).
* Read `CLIPCHECK`; if < 0, report "TEC_EXCEPTION" (`:189-194`).

### 9.3 Per-frame use (`DG/render_main.c:160-208`)

* `VDC_MATRIX = 0x4000` (FLOAT), then read DATA24, 25, 26 (third row of M) as raw floats, negated with `^0x80000000`. These give the view direction, used to choose back-to-front drawing order.
* **`MV_MATRIX = 0x00000710`**: i=1 (4 rows), j=3 (4 cols), index 16, div=0, autoload=0, h=0, z=0.
* `CLIPCHECK = 0`.
* **`VDC_MATRIX = 0x0000100c`**: type=INT, mul=1, 2D, index 12.
* For each grid point: write `IPOINTABSZ` (int z), `IPOINTABSY`, `IPOINTABSX`. **The X write triggers the transform.**
  Then read `DATA08`, `DATA09` → integer screen x, y. No status polling between the write and the read, so the
  TEC must stall reads until the result is ready. The X/Y_VDC slot = 8/9. `x_vdc = scalex*x_mv + tranx` (2D), returned as INT because of VDC type 0.
* **Autoload (MV bit 14) is never enabled**. The host takes the TEC results and writes them to FBC `IQUADABSY/X` itself (`:231-278`).
* Read TEC CLIPCHECK afterwards; `< 0` is an exception.
* FBC STATUS bit 30 `L_FBC_TEC_EXCEPTION` and bits 18:16 TEC hidden/intersect/visible exist in the
  FBC status word (`LP/cg6fbc.h:440,447-449`). The old library cleared TEC CLIPCHECK bit 31 before every FBC primitive
  (`DG/cg6var.h:61-65,120`), suggesting a set TEC exception affects FBC operation.

---------------------------------------------------------------------------------------------------

## 10. MISC register, VBLANK, double buffering, FHC, THC, DAC

### 10.1 MISC (FBC+0x004) per `LP/cg6fbc.h:54-67`

| bits | field | enc |
|---|---|---|
| 31:22 | unused (but see dbuf) | |
| 21:20 | blit | 0 ign, 1 NOSRC, 2 SRC |
| 19 | vblank | 1 = VBLANK has occurred |
| 18:17 | data | 0 ign, 1 COLOR8, 2 COLOR1, 3 HRMONO |
| 16:15 | draw | 0 ign, 1 RENDER, 2 PICK |
| 14:13 | bwrite0 | 0 ign, 1 EN, 2 DIS |
| 12:11 | bwrite1 | 0 ign, 1 EN, 2 DIS |
| 10:9 | bread | 0 ign, 1 buf0, 2 buf1 |
| 8:7 | bdisp | 0 ign, 1 buf0, 2 buf1 |
| 6 | index_mod | |
| 5:4 | index | |
| 3:0 | unused | |

The library only ever writes blit/data/draw. All buffer fields are written as 0 = ignore, so a
double-buffer selection made by someone else survives pixrect operations (`LP/cg6var.h:95-99`).
That is why `cg6test` can run the whole pixrect test suite against "buffer 1" (`DG/dbuf.c:106-117`).

### 10.2 VBLANK wait (`DG/render_main.c:116-127,137-146`)

```
while (STATUS & BUSY);
MISC = 0x00080000;                          /* write 1 to bit 19: clear "vblank occurred" (other fields 0=ignore) */
while (MISC & 0x00080000) MISC = 0x00080000;    /* "clear VBLANK for LegoB" – keep clearing */
while (!(MISC & 0x00080000));               /* wait for the next VBLANK */
```

Bit 19 is write-1-to-clear (otherwise the middle loop could not terminate). "LegoB" (a chip revision) apparently needs repeated clears.

### 10.3 4+4-bit "double buffering" by planemask (`DG/render_main.c:133-150`, `DG/color_map.c`)

The 8 planes are split: buffer 0 draws with PLANEMASK 0xf0 and buffer 1 with 0x0f (written after an idle wait).
The colormap is rebuilt so that one nibble is displayed (`color_map_element`, `DG/color_map.c:40-58`), and it is
swapped via `pr_putcolormap` (ioctl) after the vblank wait (`:66-82`).

### 10.4 Hardware double buffering ("Quadro family Lego"), `DG/dbuf.c`

Only run when `FBIOGXINFO` reports `vmsize==4 && hdb_capable` (`DG/cg6test.c:143-155,196-199`). It uses bits that
**do not match the `l_fbc_misc` layout above**:

* THC HCMISC (THC+0x818) bits 21:20: set to `01` = "DB1 mode" (`:63-67`); cleared at the end (`:119-122`).
* FBC MISC bits 23:22: set to `01` = "Set Double Buffered Window" (`:69-73`); cleared at the end (`:124-129`).
* FHC CONFIG `|= 0x11bb` (1280), `0xbbb` (1152), `0x1bb` (1024). Other widths are unsupported (`:148-156`). The resolution bits match `FHC_CONFIG_1152 (1<<11)` / `1280 (2<<11)`. The low `0x1bb` sets TEST (bit 8) and TESTX=TESTY=0xb, and 1152 also sets bit 9.
* Write enable, MISC bits 11:8 (RMW after `busy()`): `0x5` = both buffers, `0x6` = buffer 0 only, `0x9` = buffer 1 only (`:186-222`). This reads as bits 11:10 = bwrite0 (01 en / 10 dis) and 9:8 = bwrite1.
* Read select, MISC bits 13:12: `01` = buffer 0, `10` = buffer 1 (`:224-246`).
* Display select: **FHC CONFIG bit 9 (0x200)**: 0 = buffer 0, 1 = buffer 1 (`:248-271`). MISC.bdisp is not used.
* Flip: `MISC |= 0x02000000` (bit 25), then spin while `MISC & 0x01000000` (bit 24) (`:287-313`). This looks like "swap at vblank request / pending".
  * Bug: `if ((tmp & 0x200) == 1)` is never true, and both arms call `pr_getcolormap`.
* Restore: `FHC CONFIG = original & ~0x200` (`:130`).

Contradiction: header MISC has bwrite0 14:13, bwrite1 12:11, bread 10:9, bdisp 8:7. dbuf uses read at 13:12, writes at 11:8, and new bits 22-25.
Either the double-buffered FBC revision reorganized MISC, or one of the two sources is wrong. Treat it as revision-specific.

### 10.5 FBC revision register at FBC+0x000

* `fbc_rev0(fbc)`: `((char*)fbc)[1] & 0xf0) == 0`, i.e. bits 23:20 of the word at **FBC offset 0** (`LP/cg6var.h:126`). `cg6test` reads `fbc_rev = *fbc_base & 0x0f00000` (`DG/cg6test.c:142`).
* The FBC struct declares this word only as `fil0[4]` (`LP/cg6fbc.h:137`). Its bit 23:20 position matches the FHC CONFIG REV field (`FHC_CONFIG_REV_SHIFT 20`, `LP/cg6fbc.h:469`).
* A commented diag wrote 0x5555aaaa there expecting read-back (`DG/cg6test.c:1145-1155`; the message says "address 0x80").

### 10.6 THC

The library does not touch the THC. The kernel handles video and cursor. Header macros: `thc_set_video` (HCMISC bit 10 0x400), INTEN 0x20, INT 0x10, `THC_HCMISC_INIT 0x009f`,
REV at bits 19:16 (`DG/cg6thc.h:22-39`).

Contradiction: `DG/lego-thc-reg.h:162-169` (1988) puts rev at bits 31:28 and reset/vid/intr/cycles in bits 12:0. `cg6thc.h` (1989) has REV 19:16, RESET 0x1000, VIDEO 0x400, SYNC 0x200, VSYNC 0x100, SYNCEN 0x80, CURSOR_RES 0x40, INTEN 0x20, INT 0x10. `LP/cg6thc.h` additionally has `THC_HCMISC_CLEAR_VBLANK_IRQ 0x008f`.

### 10.7 DAC (Brooktree) at CMAP (+0x200000)

* Library: colormap via ioctl `FBIOPUTCMAP`/`FBIOGETCMAP` only (`LP/cg6_colormap.c:30,45`). The kernel does the DAC.
* Diags: `set_color(i,r,g,b)` macro: `DAC[0] = i<<24; DAC[1] = r<<24; DAC[1] = g<<24; DAC[1] = b<<24` (`DG/macros.h:60-64`; unused).
  The commented block `DG/color_map.c:83-97` writes `DAC[0]=0`, then 256×3 writes of `(c<<24)|c` to `DAC[1]`.
* `DG/lego-dac-reg.h:15-20`: "we write a word ... with the value to be written replicated in the high and low bytes ... An early h/w version used the low byte but future use is the high byte".
* Registers: 0x0 index (address), 0x4 palette (r,g,b sequence; blue auto-increments the index), 0x8 chip register (indices 4 READMASK, 5 BLINKMASK, 6 CMD, 7 TEST, 0-3 overlay), 0xC overlay palette (`DG/lego-dac-reg.h:26-69`). `struct cg6_cmap {addr, cmap, ctrl, omap}` (`DG/cg6reg.h:108-113`).

---------------------------------------------------------------------------------------------------

## 11. Hardware-bug workarounds, revisions, XXX comments

1. **FBC rev 0 line bug** (`LP/cg6var.h:120-137`, `LP/cg6_vec0.c`, `LP/cg6_polyline0.c`, `LP/cg6.c:50-54`):
   * When `fbc_rev0`, `cg6_make` replaces `pro_vector` with `cg6_vector0`, and `cg6_polyline` dispatches to `cg6_polyline0`.
   * After the vertices are written, it reads **STATUS** (not DRAWSTATUS). If `STATUS & L_FBC_DRAW_INTERSECT (0x2)` and either endpoint x < 0, the line is forced to software (`r = L_FBC_DRAW_EXCEPTION`) **without ever reading DRAWSTATUS**, so the queued line is never started.
   * `cg6_polyline0` tests x with the raster offset added (`ddx`). `cg6_vector0` tests the raw pixrect-relative x0/x1 (inconsistent).
   * So: FBC0 mis-renders clipped lines whose screen x is negative, and STATUS reflects the intersect status of the pending vertices before the draw is started.
   * Note `fbc_rev0` is only called on the FBC pointer inside the macros. `CG6_VEC` in `cg6_line.c` also checks it (`LP/cg6_line.c:21-24`).
2. PATTALIGN sign is opposite to FBC Ref Manual v3.0 (§8).
3. Blit clips destination only, not source ("XXX WRONG", `LP/cg6_rop.c:25-30`).
4. Bus error if registers are accessed before idle (`LP/cg6.c:90-92`).
5. "can set this [CLIPCHECK] before idle in FBC1" (`LP/cg6var.h:116`). Implies FBC0 needed idle for CLIPCHECK writes.
6. Old library cleared the TEC CLIPCHECK exception bit before every primitive (`DG/cg6var.h:61-65,120`). The production library clears TEC CLIPCHECK once in reset.
7. "clear VBLANK for LegoB" repeated clear (`DG/render_main.c:121-123`).
8. DAC data byte position changed between hw versions; replicate in both bytes (`DG/lego-dac-reg.h:15-20`).
9. HW lines are not pixel-identical to software for arbitrary slopes ("pixel imperfection", `DG/cg6_lines.c:111`).
10. `LP/cg6_line.c:14` "XXX Are odd widths handled properly?"; `LP/cg6_stencil.c:47` "XXX use hardware for dst clipping"; `:518` "XXX is this right?"; `LP/cg6_rop.c:394` "XXX yuck" (reverse video, old ROP layout); `LP/cg6var.h:61` "XXX should not be used" (`write_cg6_fbc`); `LP/cg6_batch.c:136` "XXX" (partial-left clip via pr_rop); `LP/cg6var.h:20` "XXX needed for Sun-3/Sun-4 kernel".
11. Library bugs relevant to compatibility testing:
    * replrop clip max off by one (`LP/cg6_replrop.c:81`)
    * polypoint X-then-Y order (`LP/cg6_polypoint.c:62-63`)
    * dbuf flip test `(tmp & 0x200) == 1` (`DG/dbuf.c:295`)
    * `rotaboutx` calls `set_rotzmat` (`DG/cg6_polygons.c:67`, unused)
    * diag CLIPMAX = width/height (not -1) (`DG/dbuf.c:166-167`)
    * `set_lego_clip` macro subtracts 1 (`DG/macros.h:1-6`)

---------------------------------------------------------------------------------------------------

## 12. Register names used by code (for cross-check against the 1988 manuals)

* FBC names as used in code (`LP/cg6fbc.h`, `DG/lego-fbc-reg.h`):
  * `MISC` (0x004), `CLIPCHECK` (0x008)
  * `STATUS` (0x010), `DRAWSTATUS` (0x014), `BLITSTATUS` (0x018), `FONT` (0x01C)
  * `X0,Y0,Z0,COLOR0 .. X3,Y3,Z3,COLOR3` (0x080-0x0BC)
  * `RASTEROFFX/Y` (0x0C0/4), `AUTOINCX/Y` (0x0D0/4)
  * `CLIPMINX/Y` (0x0E0/4), `CLIPMAXX/Y` (0x0F0/4)
  * `FCOLOR` 0x100, `BCOLOR` 0x104, `RASTEROP` 0x108, `PLANEMASK` 0x10C, `PIXELMASK` 0x110
  * `PATTALIGN` 0x11C, `PATTERN0-7` 0x120-0x13C
  * `I{POINT,LINE,TRI,QUAD,RECT}{ABS,REL}{X,Y,Z}` and `...COL{R,G,B,A}` 0x800-0x93C
  * The word at 0x000 is unnamed (`fil0`) but read for the revision (§10.5).
* Offsets **agree** with the 1988 manual values quoted in the task (STATUS 0x10, DRAWSTATUS 0x14, BLITSTATUS 0x18, FONT 0x1C, MISC 0x4, RASTEROP 0x108). No conflicts were found in the code.
* Field names: MISC {blit, vblank, data, draw, bwrite0, bwrite1, bread, bdisp, index_mod, index}; RASTEROP {plane, pixel, patt, polyg, attr, rast, plot, rop11, rop10, rop01, rop00}.
* STATUS/DRAWSTATUS/BLITSTATUS bit names (`LP/cg6fbc.h:437-462`):
  * ACC_CLEAR (write b31), DRAW/BLIT_EXCEPTION b31, TEC_EXCEPTION b30, FULL b29, BUSY b28
  * UNSUPPORTED_ATTR b25, HRMONO b24, ACC_OVERFLOW b21, ACC_PICK b20
  * TEC_HIDDEN/INTERSECT/VISIBLE b18-16
  * BLIT_HARDWARE b15, BLIT_SOFTWARE b14, BLIT_SRC_HID/INT/VIS b13-11, BLIT_DST_HID/INT/VIS b10-8
  * DRAW_HARDWARE b4, DRAW_SOFTWARE b3, DRAW_HIDDEN/INTERSECT/VISIBLE b2-0
* CLIPCHECK layout: 2 bits per vertex, X at bits 0+2n, Y at 8+2n, Z at 16+2n; codes IN 0, LT 1, GT 2, BACK 3 (`LP/cg6fbc.h:424-432`). "writing a z-register just sets the corresponding z clip status bits" (`:178`).
* Names in the task such as `ALU`, `MODE`, `fbc_s`, `fbc_font`, `offx/offy`, `incx/incy` do **not** occur in Sun's code. They are later third-party (BSD/Linux/X11) names. Assumed mapping: MODE ≈ MISC(0x004), CLIP ≈ CLIPCHECK(0x008), S ≈ STATUS(0x010), DRAW ≈ DRAWSTATUS, BLIT ≈ BLITSTATUS, FONT, ALU ≈ RASTEROP(0x108), OFFX/OFFY ≈ RASTEROFFX/Y, INCX/INCY ≈ AUTOINCX/Y. This mapping comes from outside this corpus; verify it.

---------------------------------------------------------------------------------------------------

## 13. Open questions

1. Exact semantics of the 16-bit ROP index. Is M = font/source bit AND pattern bit? What is F/B in blit mode? §2.3 is a model consistent with all values, not a statement in the code.
2. Are blit corner coordinates X1/Y1/X3/Y3 inclusive (the library then over-copies by one and relies on the clip) or exclusive?
3. How does the hardware handle overlapping blits (direction)? Software never checks.
4. Does IPOINTABS autoincrement on X (polypoint writes X then Y)? Does an IPOINT write reset the vertex counter, as `cg6_polygon_2` implies?
5. Exact strip/continuation rules: line strips (v1 becomes v0) and quad strips (v2,v3 become v0,v1) are inferred from usage. What happens on a DRAWSTATUS read with fewer vertices than the primitive needs (polygon n=2/3 through IQUAD)?
6. Which registers are pipelined (safe while BUSY)? Evidence: FCOLOR, RASTEROFF, X0/X1/Y0, AUTOINC, PIXELMASK and FONT are written without idle. RASTEROP, PLANEMASK and STATUS are written after idle. MISC/RASTEROP read-modify-write before idle can bus-error. Is CLIPMIN/MAX pipelined?
7. Effect of writing STATUS = 0 (only bit 31 = ACC_CLEAR is documented for writes).
8. Is the DFB coherent with in-flight FBC operations (polyline software fallback without idle wait)?
9. Does RASTEROFF apply to FONT X0/X1/Y0 and to blit X0..Y3?
10. NONOVERLAP vs OVERLAP precise edge rules. NONOVERLAP must reproduce `mem` polygon fill bit-exactly for the hour-glass test.
11. PATTALIGN value 16 overflowing the 4-bit fields. Pattern/AND/font interaction.
12. TEC COMMAND semantics: column-wise `C[:,k] = B·A[:,k]` vs a transposed variant. What do COMMAND1..3 do (presumably 1..3 rows/columns)? Does the VDC_MATRIX "type" field govern host DATA-register conversions (FLOAT 0x4000 vs INT 0x100c)?
13. FBC+0x000 register: revision in bits 23:20 (same as FHC CONFIG). Is it an FHC alias or an FBC ID register? Is it writable?
14. Double-buffer-capable revision: MISC bits 25/24 (flip/pending), 23:22 ("double buffered window"), the 13:12 / 11:8 read/write selects, THC HCMISC 21:20, FHC bit 9 as display select. Reconcile with the `l_fbc_misc` layout (bwrite0 14:13, bwrite1 12:11, bread 10:9, bdisp 8:7).
15. THC HCMISC layout conflict between `lego-thc-reg.h` (1988) and `cg6thc.h` (1989).
16. Meaning of the `HRMONO` data mode, `PICK` draw mode, `ATTR_UNSUPP`, `RAST_LINEAR` and `PLOT_UNPLOT`. None are used by any code here.
