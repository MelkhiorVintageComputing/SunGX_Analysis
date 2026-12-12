# Sun GX / cgsix (cg6): facts from open-source code

Gathered 2026-12-11. Each section names its source and gives the main facts. Short code fragments are
quoted (BSD, MIT/X, GPL, and MAME BSD-3 licences: fair-use excerpts only). Legend:
**[AGREE]** = all sources that cover it agree; **[CONFLICT]** = sources disagree; **[INFER]** = my
inference from code behaviour, not stated anywhere. Raw downloads (not part of the deliverable) are in
the session scratchpad.

Sources fetched:

| # | Source | URL |
|---|--------|-----|
| S1 | NetBSD kernel driver | https://raw.githubusercontent.com/NetBSD/src/trunk/sys/dev/sun/cgsix.c , cgsixreg.h , cgsixvar.h ; sys/dev/sbus/cgsix_sbus.c ; sys/arch/sparc/dev/cgsix_obio.c ; sys/dev/sun/btreg.h , pfourreg.h |
| S2 | OpenBSD kernel driver | https://raw.githubusercontent.com/openbsd/src/master/sys/dev/sbus/cgsix.c , cgsixreg.h ; sys/dev/ic/bt458reg.h |
| S3 | Linux fbdev | https://raw.githubusercontent.com/torvalds/linux/master/drivers/video/fbdev/cg6.c |
| S4 | Xsun / XFree86 sunGX (Keith Packard, 1991) | https://raw.githubusercontent.com/NetBSD/xsrc/trunk/external/mit/xorg-server.old/dist/hw/sun/sunGX.c and sunGX.h |
| S5 | xf86-video-suncg6 (X.Org upstream and NetBSD xsrc, which adds XAA/EXA acceleration by M. Lorenz) | https://gitlab.freedesktop.org/xorg/driver/xf86-video-suncg6 (src/cg6_regs.h, cg6_cursor.c, cg6_driver.c); https://raw.githubusercontent.com/NetBSD/xsrc/trunk/external/mit/xf86-video-suncg6/dist/src/{cg6_accel.c,cg6_exa.c,cg6_regs.h} |
| S6 | MAME emulator (Ryan Holtz) | https://raw.githubusercontent.com/mamedev/mame/master/src/devices/bus/sbus/cgsix.cpp and cgsix.h |
| S7 | TME, The Machine Emulator (M. Fredette) | https://raw.githubusercontent.com/phabrics/tme/HEAD/machine/sun/sun-cgsix.c , sun-fb.h |
| S8 | Sun "Writing FCode Programs" sample cg6 ("Lego") driver (public Sun/Oracle doc, not open source but freely published) | https://docs.oracle.com/cd/E19957-01/802-3239-10/displydv.html ; properties example: https://docs.oracle.com/cd/E19957-01/801-5123-10/PropDict.html |
| — | QEMU (hw/display) and OpenBIOS (drivers/) | Checked: **neither has a cg6**. They only have cg3 and tcx. |

---------------------------------------------------------------------------------------------------

## 1. Card memory map (offsets within the SBus slot / VME/P4 window)

**[AGREE]** S1, S2, S3, S5, S6, S7 and S8 all give the same map:

| Offset | Block | Notes |
|---|---|---|
| 0x000000 | ROM (FCode PROM) | S1, S2 and S3 map 64 KiB. MAME's ROM images are 32 KiB (0x8000): `sunw,501-2325.bin` (TurboGX) and `sunw,501-2253.bin` (TurboGX+). |
| 0x200000 | Brooktree DAC (Bt458; Bt467 on TGX+ per MAME) | 4 regs: addr +0, cmap +4, ctrl +8, omap (overlay) +0xc. Only D31..D24 matters (see §6). |
| 0x240000 | "DHC" | Function unknown to every source. S1 and S3 allow mmap of 0x40000 at user offset 0x80000000 (CG6_USER_DHC). |
| 0x280000 | "ALT" | Unknown. TME decodes a 0x1000 window and only logs accesses. |
| 0x300000 | FHC (1 × 32-bit config register) | On P4 (sun4 obio) cgsix, this register also serves as the P4 ID register (S1 cgsix_obio: `fb_pfour_id(sc->sc_fhc) == PFOUR_ID_FASTCOLOR` (0x60)). |
| 0x301000 | THC | The interesting registers start at THC+0x800 (= 0x301800). S8's reg property uses thc-offset 0x301800, size 0x20. |
| 0x700000 | FBC | 4 KiB page. |
| 0x701000 | TEC | Only the first 3 words are known (mv, clip, vdc). |
| 0x800000 | VRAM (8-bit linear) | 1 MiB on GX/TGX, 4 MiB on GX+/TGX+. Size comes from the `vmsize` PROM property in MiB (S1, S5). MAME: TGX 0x100000 at 0x800000–0x8fffff; TGX+ 0x400000 at 0x800000–0xbfffff. |

Other memory-map notes:

- MAME decodes 0x0000000–0x1ffffff (32 MiB) per slot. TME's generic Sun framebuffer uses S4 offset 0x800000 for memory and 0x400000 for regs (cg3-style). For cgsix it overrides these with the table above.
- **[CONFLICT]** MAME also maps the FBC handler at 0x300000–0x300fff, aliasing it over FHC. So in MAME, reading FHC returns the FBC CONFIG register. Every other source treats 0x300000 as a separate FHC register (r/w, with ID/rev/res bits). MAME also maps THC_MISC at 0x301818, CURSXY at 0x3018fc and cursor RAM at 0x301900–0x3019ff.
- **mmap ABI offsets** (SunOS-compatible, used by Xsun and the X drivers). S1, S2 and S3 agree:
  - FBC 0x70000000, TEC 0x70001000, BTREGS 0x70002000 (8 KiB mapped "or X server dies"), FHC 0x70004000, THC 0x70005000, ROM 0x70006000 (64 KiB), RAM 0x70016000, DHC 0x80000000.
- **PROM properties.** Each item gives the property, then which source reports it:
  - Node name `cgsix`. S3 also matches `cgthree+`.
  - `model`, e.g. `SUNW,501-xxxx` (S8).
  - `device_type "display"`.
  - `width`, `height`, `depth`=8, `linebytes`.
  - `vmsize` (MiB). Defaults: S1 uses 1; S5 uses 2, then falls back to 1 MiB, then w*h.
  - `dblbuf`. Linux multiplies smem_len by 4 if it is set (odd).
  - `intr 5 0` / `interrupts 5`, and `reg 2 0 0x1000000` (S8 PropDict example: `dblbuf 0`, `vmsize 1`).
  - `address` (virtual FB address, S8).
  - OpenBSD runs a full hardware reset if `width` is missing: "if prom didn't initialize us, do it the hard way".
- **Interrupt.** SBus level 5 (TME sets `TME_BUS_SIGNAL_INT(5)` for 501-2325; S8 example `intr 5`). MAME raises SBus IRQ 4 (index base may differ, so this is probably the same line).

## 2. FBC register map: union of all sources

Offsets are relative to FBC (0x700000). Names: S4/S5 struct name / MAME name.

| Off | Name | Notes |
|---|---|---|
| 0x000 | config (S1 "r/o CONFIG"; S4 `junk0`) | MAME read = `(cfg & 0x000f3fff) \| 0x60000000 \| 0x00100000`. MAME's model is FBID=0x60 at [31:24]? and VERSION=1 at [23:20]. Bits 0x000f3fff are writable in MAME. |
| 0x004 | mode / MISC | See §3. |
| 0x008 | clip (clipcheck) | Every driver writes 0 before drawing. Linux and Xsun do it on every op. TME refuses to emulate if ≠0. |
| 0x00c | (pad) | — |
| 0x010 | s (STATUS) | Drivers write 0 here before ops (`gx->s = 0`), which suggests it clears sticky exception bits [INFER]. Bit 28 = INPROGRESS. |
| 0x014 | draw (DRAW_STATUS) | **Reading it starts the queued draw.** |
| 0x018 | blit (BLIT_STATUS) | **Reading it starts the blit.** |
| 0x01c | font | Write = pixel-transfer ("font") op (§5.4). |
| 0x020–0x07c | (24 words) | **Unknown/unused in all sources.** S4, S3 and S7 pad them; TME logs them as `unknown_0x20[24]`. |
| 0x080/84/88/8c | x0, y0, z0, color0 | Vertex 0. |
| 0x090/94/98/9c | x1, y1, z1, color1 | Vertex 1. |
| 0x0a0/a4/a8/ac | x2, y2, z2, color2 | Vertex 2. |
| 0x0b0/b4/b8/bc | x3, y3, z3, color3 | Vertex 3. |
| 0x0c0/0c4 | offx, offy | Raster offset added to the indexed (apoint/aline/…) coordinates. Xsun sets them to the window origin. |
| 0x0c8/0cc | (pad) | — |
| 0x0d0/0d4 | incx, incy | Auto-increment applied after each font write. |
| 0x0d8/0dc | (pad) | — |
| 0x0e0/0e4 | clipminx, clipminy | — |
| 0x0e8/0ec | (pad) | — |
| 0x0f0/0f4 | clipmaxx, clipmaxy | Inclusive (Xsun: `clipmaxx = x2 - 1`). Drivers' "disable" values: 0x3fff (NetBSD), width-1 (Linux/OpenBSD), 4096 (EXA). |
| 0x0f8/0fc | (pad) | — |
| 0x100 | fg (fcolor) | 8 bits used. |
| 0x104 | bg (bcolor) | — |
| 0x108 | alu (RASTEROP) | See §4. |
| 0x10c | pm (planemask) | — |
| 0x110 | pixelm (pixelmask) | 32 bits, one per pixel of a 32-pixel span. |
| 0x114/118 | (pad) | — |
| 0x11c | patalign | Xsun: `(xalign<<16)\|yalign` with values 1..16 (it writes `16 - rot`, not masked). MAME masks both to 4 bits. |
| 0x120–0x13c | pattern[0..7] | A 16×16 pattern. Each 32-bit word holds two 16-bit rows; MAME: row 2i = word>>16, row 2i+1 = low half. MSB is the left-most pixel. |
| 0x140–0x7fc | — | Linux pads (`xxx8[432]`). Nothing known. |

Indexed vertex registers, 0x800–0x93c (64-byte groups of 16 words). The names come from S2, S3, S4 and S6 and are consistent:

| Group base | Type | +0 / +4 / +8 | +0xc | +0x10 / +0x14 / +0x18 | +0x1c–0x2c | +0x30 / +0x34 / +0x38 / +0x3c |
|---|---|---|---|---|---|---|
| 0x800 | point | abs x / y / z | pad | rel x / y / z | pad | r / g / b / a |
| 0x840 | line | same | | | | |
| 0x880 | tri | same | | | | |
| 0x8c0 | quad | same | | | | |
| 0x900 | rect | same | | | | |

(The r/g/b/a slots are "colour" per vertex. On the 8-bit GX they are presumably unused [INFER].)

Indexed-register notes:

- **[CONFLICT/bug]** OpenBSD cgsixreg.h defines `CG6_FBC_RRECTA 0x938`, duplicating RRECTB. It should be 0x93c (Linux and MAME give 0x93c). It is unused, so harmless. OpenBSD also mislabels the 0x930.. block "RRECTR..", and its header has a `0x980` constant for THC cursbits only.
- Region 0x940–0xffc: no source defines anything there.

## 3. FBC MODE / MISC register (0x004)

**[AGREE]** S1–S6 give the same bit layout:

| Bits | Field | Values (shifted) |
|---|---|---|
| 5:4 | INDEX | `GX_INDEX(n)` = n<<4 (vertex index). INDEX_MOD = 0x40 (bit 6). |
| 8:7 | BDISP (buffer displayed) | 0x80 = buf 0, 0x100 = buf 1 |
| 10:9 | BREAD (read buffer) | 0x200 = 0, 0x400 = 1 |
| 12:11 | BWRITE1 | 0x800 = enable, 0x1000 = disable |
| 14:13 | BWRITE0 | 0x2000 = enable, 0x4000 = disable |
| 16:15 | DRAW | 0x8000 = RENDER, 0x10000 = PICK |
| 18:17 | DATA/MODE | 0x20000 = COLOR8, 0x40000 = COLOR1, 0x60000 = HRMONO |
| 19 | VBLANK | 0x80000 (read-only status? MAME treats it as a 1-bit field) |
| 21:20 | BLIT | 0x100000 = NOSRC, 0x200000 = SRC |

- In every 2-bit field, 0 = IGNORE and 3 = ILLEGAL.
- **[INFER, strong]** "IGNORE" means *the write leaves that field unchanged*: each 2-bit field acts as its own write-enable. Evidence:
  - NetBSD and OpenBSD load the full mode once with read-modify-write (`m &= ~MASK; m |= CG6_MODE`). Afterwards they write only `GX_BLIT_SRC|GX_MODE_COLOR8` or `GX_BLIT_NOSRC|GX_MODE_COLOR1`.
  - Linux imageblit writes `mode = 0x140000` alone.
  - XAA line setup writes `mode = GX_BLIT_NOSRC` alone.
  - These writes would clobber DRAW_RENDER and BWRITE0 if 0 meant "clear".
  - **MAME does NOT implement this.** It uses `COMBINE_DATA` (a plain overwrite).
- Standard init value: `CG6_MODE` = 0x0022b280 = BLIT_SRC | COLOR8 | DRAW_RENDER | BWRITE0_ENABLE | BWRITE1_DISABLE | BREAD_0 | BDISP_0 (S1, S2, S3, S5). The mask is 0x0037ff80.
- Linux (cg6_chip_init) quote: "Bad things appear to happen if we do back to back store/loads on the mode register, so copy it out instead". Linux reads mode, polls `s` until bit 28 clears, then writes mode.

## 4. RASTEROP / ALU register (0x108)

Bit layout. **[AGREE]** for bits 15:0 and 31:22. **[CONFLICT]** for bits 16–17.

| Bits | Field | X/NetBSD constants |
|---|---|---|
| 15:0 | 4 × 4-bit ROP: ROP00 [3:0], ROP01 [7:4], ROP10 [11:8], ROP11 [15:12] | — |
| 16 / 17 | PLOT, RAST | See the conflict below. |
| 23:22 | ATTR | 0x00400000 = UNSUPP, 0x00800000 = SUPP |
| 25:24 | POLYG | 0x01000000 = OVERLAP, 0x02000000 = NONOVERLAP |
| 27:26 | PATTERN | 0x04000000 = ZEROS, 0x08000000 = ONES, 0x0c000000 = MASK (use pattern regs) |
| 29:28 | PIXEL | 0x10000000 = ZEROS, 0x20000000 = ONES, 0x30000000 = MASK (use pixelmask reg) |
| 31:30 | PLANE | 0x40000000 = ZEROS, 0x80000000 = ONES, 0xc0000000 = MASK (use planemask reg) |

**[CONFLICT] PLOT and RAST bits.**

- sunGX.h, NetBSD cgsixreg.h and the NetBSD xsrc cg6_regs.h say `GX_PLOT_UNPLOT 0x00020000` and `GX_RAST_LINEAR 0x00040000`.
- MAME (PLOT_SHIFT 16, RAST_SHIFT 17) and TME (`PLOT_UNPLOT 0x00010000`, `RAST_LINEAR 0x00020000`) put them one bit lower.
- Both values are 0 in every real use, so drivers never exercised them. The Sun manual should settle it. Bits 21:18 are undefined everywhere.

**Meaning of the 4-bit ROP fields.** This is the consistent reading of S1/S3/S4/S6 (MAME implements it explicitly):

- The field index is (fg_bit, bg_bit), taken from the FCOLOR and BCOLOR registers per bit-plane. ROP00 = fg 0, bg 0; ROP01 = fg 0, bg 1; ROP10 = fg 1, bg 0; ROP11 = fg 1, bg 1.
- Each field is a truth table over (src, dst): result bit = field bit [2*s + d].
- So 0xC = S, 0xA = D, 0x3 = ~S, 0x5 = ~D, 0x6 = S^D, 0x0 = clear, 0xF = set. MAME's enum: CLR=0, NOR=1, ~S&D=2, ~S=3, S&~D=4, ~D=5, XOR=6, NAND=7, AND=8, XNOR=9, D=0xA, ~S|D=0xB, S=0xC, S|~D=0xD, OR=0xE, SET=0xF.
- X/NetBSD write the same thing as eight 2-bit sub-fields `GX_ROP_ab_s(op)` at shift `(a*2+b)*4 + s*2`. Each sub-field holds the result for d=0 and d=1 (CLEAR=0, INVERT=1, NOOP=2, SET=3). This is identical to the 4-bit table.
- The "source" depends on the operation:
  - Blit: VRAM source pixel.
  - Fill: pattern (PATTERN_ONES gives s=1 everywhere).
  - Font COLOR1: font bit.

Canonical ALU values seen in the code:

| Value | Use |
|---|---|
| 0xa980cccc (`CG6_ALU_COPY`, S1/S2) | PLANE_ONES \| PIXEL_ONES \| PATTERN_ONES \| POLYG_OVERLAP \| ATTR_SUPP, ROP = S in all four fields. |
| 0xa980ff00 (`CG6_ALU_FILL`) | Result = fg colour bit. With s=1: fg=1 gives SET, fg=0 gives CLEAR. |
| 0xa9805555 (`CG6_ALU_FLIP`) | ~D (cursor invert). |
| Linux fillrect 0xea80ff00 | PLANE_MASK \| PIXEL_ONES \| PATTERN_ONES \| **POLYG_NONOVERLAP** \| ATTR_SUPP. Linux sets pm = ~0. |
| Linux copyarea 0xe880cccc | Plane-mask, POLYG_OVERLAP. fg=0xff, bg=0. |
| Linux imageblit 0xe880fc30 | Opaque expand: 11→SET, 10→S, 01→~S, 00→CLR, i.e. result = s ? fg : bg. |
| PROM 501-2325 (TME comment) 0xa9806c60? | TME reports that "the 0x6c60 used by the SUNW,501-2325 PROM for all of its blits and draws is confusing". With PLANE/PIXEL/PATTERN ONES, POLY_O and ATTR_SUPP the low 16 bits are 0x6c60: ROP11 = 6 (S^D), ROP10 = C (S), ROP01 = 6 (S^D), ROP00 = 0 (CLR). |

**[INFER]** on the PROM value: it is one ROP that does copy, fill and invert depending on fg/bg:

- fg=0xff, bg=0 gives S (copy for blits, colour fill when the source is pattern ones).
- fg=bg=0xff gives S^D = ~D (invert when s=1).
- Fill with fg=colour, bg=0 gives colour bits.

TME does not model this. It treats 0x6c60 as copy (blit) or fill (draw).

**ROP table macros** (S4/S5/S1): `ROP_BLIT(O,I)`, `ROP_FILL(O,I)`, `ROP_STIP(O,I)` (transparent; s=0 gives NOOP), `ROP_OSTP(O,I)` (opaque stipple). Here O is the op applied where the colour bit is 0 and I where it is 1.

- Xsun tables are indexed by X alu GXclear..GXset. For example GXcopy = (O=CLEAR, I=SET).
- `ROP_STANDARD = PLANE_MASK|PIXEL_ONES|ATTR_SUPP|RAST_BOOL|PLOT_PLOT`.
- Xsun ORs in POLY_O for blits, spans and lines, and POLY_N for rectangles and polygons.

**[INFER, strong] POLYG semantics** (edge inclusion). The pattern is consistent in all four drivers that touch it:

- With POLYG_NONOVERLAP, rectangle/polygon far edges are **exclusive**:
  - Xsun FillRectAll writes `arecty=y2; arectx=x2` with X's exclusive x2,y2 and POLY_N.
  - Linux fillrect writes `dy+height`, `dx+width` with POLYG_NONOVERLAP.
- With POLYG_OVERLAP the far edges are **inclusive**:
  - NetBSD rectfill writes `x+wi-1` with POLY_O.
  - Xsun FillSpan writes x2-1 with POLY_O.
- MAME ignores POLYG and always draws inclusive `x0..x1`, `y0..y1`.

## 5. Status registers and acceleration recipes

### 5.1 Status bits

Bits of `s` / `draw` / `blit` (from sunGX-derived NetBSD cgsixreg.h):

| Bit | Name |
|---|---|
| 31 | GX_EXCEPTION |
| 30 | TEC_EXCEPTION |
| 29 | FULL (also called BLT_INPROGRESS in the blit context) |
| 28 | INPROGRESS |
| 25 | UNSUPPORTED_ATTR |
| 24 | HRMONO |
| 21 | OVERFLOW |
| 20 | PICK |
| 18 | TEC_HIDDEN |
| 17 | TEC_INTERSECT |
| 16 | TEC_VISIBLE |
| 15 | BLIT_HARDWARE |
| 14 | BLIT_SOFTWARE |
| 13 | BLIT_SRC_HIDDEN |
| 12 | BLIT_SRC_INTERSECT |
| 11 | BLIT_SRC_VISIBLE |
| 10 | BLIT_DST_HIDDEN |
| 9 | BLIT_DST_INTERSECT |
| 8 | BLIT_DST_VISIBLE |
| 4 | DRAW_HARDWARE |
| 3 | DRAW_SOFTWARE |
| 2 | DRAW_HIDDEN |
| 1 | DRAW_INTERSECT |
| 0 | DRAW_VISIBLE |

OpenBSD names bit 31 "FBC_BLIT_UNKNOWN" / "FBC_DRAW_UNKNOWN".

### 5.2 Wait idioms

All in the sources:

- **Engine idle:** `while (fbc->s & 0x10000000) ;` (GXWait, CG6_DRAIN, Linux cg6_sync: 10000 × 10 µs timeout).
- **Command acceptance (retry)** (Xsun, Linux):
  - `do r = fbc->draw; while (r < 0 && (r & 0x20000000));`
  - The same for `blit`.
  - So if a read of draw/blit returns bit31 | bit29 (exception and full), the command was not accepted and **the read must be repeated, which re-triggers it**.
  - OpenBSD uses the same idea as `CG6_BLIT_WAIT`: loop while `(blit & 0xa0000000) == 0xa0000000`.
- **Hardware workaround** (NetBSD and S5 comments):
  - Waiting for GX_FULL to clear before sending the next command "should be enough", but "some CG6 (LX onboard for example) lock up if we do that while it works fine on others (a 4MB TGX+)".
  - So NetBSD and xf86-video-suncg6 wait for full INPROGRESS idle before every command. Quote: "was GX_FULL, which apparently isn't enough on some (slower) CG6 like the one found on the SPARCstation LX mainboard".
- **Error/fallback:** Xsun quad fill falls back to software if `r < 0` (exception bit set in the draw status) and the shape is not Convex. So the hardware flags non-convex quads with an exception [INFER].

### 5.3 Blit (screen to screen)

S1, S3, S4 and S5:

```
wait idle; fg=0xff; bg=0; pixelm=~0; s=0; clip=0; alu=ROP_BLIT(..)|POLY_O; pm=planemask; mode=BLIT_SRC|COLOR8
x0,y0 = src top-left; x1,y1 = src bottom-right (INCLUSIVE)
x2,y2 = dst top-left; x3,y3 = dst bottom-right (INCLUSIVE)
(void)fbc->blit;   /* read starts the blit; retry while (r<0 && r&0x20000000) */
```

- Xsun comment: "setup GX ( need fg of 0xff for blits )". With fg=0xff and bg=0, every plane uses ROP10.
- Overlap: Xsun orders *multiple* rectangles for overlapping copies. Within one rectangle the hardware handles overlapping direction itself [INFER: no driver splits single blits; TME uses memmove].
- Register write order: Linux writes y before x for each vertex (`y0, x0, y1, x1, …`). NetBSD and Xsun write x first. So order does not matter for blit vertices.
- MAME blit bug: MAME loops `srcx < x1` and `srcy < y1`, i.e. **exclusive**, ignores x3/y3, and assumes a 1152 stride. TME uses inclusive `x1+1-x0` and requires x3-x2 == x1-x0.

### 5.4 Rectangle fill with indexed registers

```
alu=FILL; fg=colour; mode=BLIT_SRC|COLOR8 (DRAW_RENDER already set)
arecty=y0; arectx=x0; arecty=y1; arectx=x1; (void)fbc->draw;
```

- Order is **Y then X**: the X write completes a vertex. This is the same in S1, S2, S3 and S4.
- Variants:
  - The second vertex can be relative: `arecty=y; arectx=x; rrecty=h-1; rrectx=w-1;` (S5 XAA and EXA, with the comment "use the relative coordinate registers - saves two additions").
  - Spans (Xsun sunGXFillSpan): `apointy=y; apointx=x1; arectx=x2; draw`. The first vertex comes from the *point* registers and only X is written for the second vertex, so y is retained.
  - So the vertex list is shared across primitive types. The *last* register group written decides the primitive, and an unwritten coordinate keeps its previous value [INFER from usage].
- Lines (Xsun, XAA): `aliney=y1; alinex=x1; aliney=y2; alinex=x2; draw`.
  - Polylines: `apointy/x` for the first point, then `aliney/x` or relative `rliney/x` for each next point, then draw after each.
  - Xsun comment: "the GX does not allow CapNotLast, so the code fakes it". Lines always include both endpoints; Xsun saves and restores the last pixel.
  - XAA comment: "apparently the hardware can't do dashed lines, only lines with patterns".
- Triangles/quads (Xsun FillPoly1Rect, POLY_N):
  - Triangle: `apointy/x = p0; atriy/x = p1; atriy/x = p2; draw`.
  - Quad: `apoint p0; aquad p1, p2, p3; draw`.
  - Convex polygons are fanned: p0 is rewritten as the point each time, and the quad/tri continue from the previous last vertex.
  - In relative mode (rtri, rquad) each coordinate is relative to the previous vertex.
- Patterns (Xsun GXStippleInit):
  - Writes pattern[0..7], fg, bg, patalign, alu = `ROP_OSTP|PATTERN_MASK` (opaque stipple) or `ROP_STIP|PATTERN_MASK`.
  - Only 16×16 power-of-two stipples or 2-colour tiles are accelerated.

### 5.5 Font register (pixel transfer)

- **COLOR1 expansion** (S1 putchar, S3 imageblit, S4 glyphs and CopyPlane, S5 colour expand):

  ```
  mode = BLIT_NOSRC | COLOR1; alu = ROP_OSTP(..)|PATTERN_ONES (opaque) or ROP_STIP(..)|PATTERN_ONES (transparent)
  fg, bg set; incx/incy set; x0 = left; x1 = right (inclusive, <= x0+31); y0 = row
  fbc->font = 32-bit word, MSB = leftmost pixel
  ```

  - After each font write the hardware adds incx to x0 **and x1**, and incy to y0. MAME also adds incy to y1; TME does not.
  - Typical usages:
    - Glyph column: incx=0, incy=1, one word per row, no re-setup between rows.
    - Wide bitmap: incx=32, incy=0, several words per row; set x1 to the true right edge before the last word.
  - Xsun packs up to 4 narrow glyphs into one word (`*c1 | *c2>>w | …`).
  - There is **no busy-wait between font writes** in any driver. Either the bus stalls or there is a FIFO [INFER].
  - S5 quote: "the GX is WEIRD. if we tell it to draw n pixels it will fill the entire line with whatever we feed into the font register. When we write the next word it draws the entire line AGAIN. So we turn on clipping and pretend to write only 32 pixels..." So a span wider than 32 repeats the 32-bit word, and the clip registers are used to trim edges.
  - S3 (Linux) quirk: for the last partial word it packs only the needed bytes but still left-justifies.
- **COLOR8 host upload** (NetBSD putchar_aa, S5 EXA UploadToScreen):

  ```
  mode = BLIT_NOSRC | COLOR8; alu = COPY; incx = 4; incy = 0
  per row: x0 = x; x1 = x+3; y0 = row; then font = 4 packed 8-bit pixels (big-endian, leftmost in MSB) repeatedly
  clipminx/clipmaxx trim the row; afterwards restore clipmaxx (0x3fff / 4096)
  ```

  So in COLOR8 one font word = 4 pixels.
- MAME font implementation:
  - Width = x1 - x0 (inclusive +1 loop).
  - COLOR8 takes 8 bits per pixel from bit 31 down; COLOR1 takes one bit per pixel.
  - It honours pixel mask and plane mask, then applies the auto-increment.
  - It ignores clip, offx/offy and the repeat-beyond-32 behaviour.
- TME font implementation: COLOR1 only, `pixel = bit ? fg : bg` (no ROP). It requires clip = full screen and offsets = 0.

### 5.6 Initialisation recipes

**NetBSD / OpenBSD / Linux `cg6_reset` / `cg6_chip_init`:**

```
THC cursxy = 0xffe0ffe0           /* (65536-32)<<16 | (65536-32): cursor off-screen */
TEC mv = 0; TEC clip = 0; TEC vdc = 0   /* "turn off frobs in transform engine (makes X11 work)" */
if (FHC rev < 5):  FHC = (FHC & RES_MASK) | CPU_68020 | TEST | (11<<4) | 11  [| DST_DISABLE if rev < 2]
Bt458: addr=6<<24; ctrl |= 3<<24  (enable OV0/OV1 cursor overlay display)
wait !INPROGRESS; mode = (mode & ~0x37ff80) | 0x22b280
clip=0; offx=offy=0; clipmin=0; clipmax = (w-1,h-1) or 0x3fff
THC misc |= VIDEN (0x400)
```

- Comments: "take care of hardware bugs in old revisions" and "Keep current resolution; set CPU to 68020, set test window (size 1Kx1K), and for rev 1, disable dest cache".
- **[INFER]** The Sun FCode sample (S8) uses the same values as its normal configuration: fhc-conf = 0xbbb / 0x3bb / 0x1bbb, i.e. RES | CPU_68020 | TEST | 0xbb. So "68020 + test window 11/11" is the PROM default, not just a bug workaround.
- NetBSD: "We need unaccelerated initial screen clear on old revisions" (rev < 2).
- OpenBSD disables console acceleration entirely for rev < 5: "Old rev. cg6 cards do not like the current acceleration code. Some hints from Sun point out at timing and cache problems".

**OpenBSD `cgsix_hardreset`** (used when the PROM did not init, i.e. no `width` property):

```
Bt: RMR(4)=0xff; BMR(5)=0x00; CR(6)= MPLX_4|RAMENA|BLINK_6464 (=0x70); CTR(7)=0x00
THC misc = RESET|INTR|CYCLS(0xf)  then  INTR|CYCLS
THC hsync1=0x10009 hsync2=0x570000 hsync3=0x15005d vsync1=0x10005 vsync2=0x2403a8 refresh=0x16b
THC misc = RESET|INTR|0xf ; then INTR|0xf
FHC = RES_1152 | CPU_68020 | TEST  [| FROP_DISABLE if rev<1] [| DST_DISABLE if rev<2]
```

Compared with the NetBSD reset, this one adds FROP_DISABLE for rev 0 and does not set the TESTX/TESTY values.

## 6. FHC register (0x300000)

**[AGREE]** across S1, S2, S3, S5 and S7:

| Bits | Field |
|---|---|
| 31:24 | FBID (0x60 family = "FASTCOLOR"; TME 501-2325 uses 0x63) |
| 23:20 | REV |
| 19 | FROP_DISABLE ("disable fast rasterops") |
| 18 | ROW_DISABLE (row cache) |
| 17 | SRC_DISABLE (source cache) |
| 16 | DST_DISABLE (destination cache) |
| 15 | RESET (FBC reset) |
| 14 | unused |
| 13 | LEBO (little-endian byte order) |
| 12:11 | RES: 0 = 1024×768, 1 = 1152×900, 2 = 1280×1024, 3 = 1600×1200 (S1, S2, S3) or 1600×1280 (TME, and S8's table uses 0x1800 for 1600×1280) **[CONFLICT on label]** |
| 10:9 | CPU: 0 = SPARC, 1 = 68020, 2 = 386 |
| 8 | TEST |
| 7:4 | TESTX |
| 3:0 | TESTY |

- RES 0 is used for both 1024×768 and 1024×1024 in S8 (0x3bb for both).
- TME treats ID, REV and RES as read-only.

Revisions and models:

- Linux: FHC rev ≥ 11 means TurboGX: `"TGX"` if VRAM ≤ 1 MiB, else `"TGX+"`; below 11 it is `"GX"` / `"GX+"`.
- TME's 501-2325 (TurboGX) FHC: ID=0x63, REV=0xB; THC misc REV=4.
- MAME's TurboGX model instead reports FBC config VERSION=1 (and that is what is seen at 0x300000 in MAME) **[CONFLICT]**.
- Known driver thresholds: rev 0 needs FROP_DISABLE; rev < 2 needs DST_DISABLE and an unaccelerated clear; rev < 5 needs the CPU/TEST workaround and no accel in OpenBSD. "So far, we have only seen rev 1 & 2" (old 4.4BSD comment).

## 7. THC (0x301000; registers at +0x800)

S1, S2, S3, S7 and S8:

| Off (from THC) | Name |
|---|---|
| 0x000–0x7fc | Unknown (`thc_xxx0[512]`). TME notes THC+0x090 and +0x094 as maintained "unknown" registers (written by the PROM?). |
| 0x800 | hsync1 = Linux `thc_hs` = S8 "hchs" |
| 0x804 | hsync2 = `thc_hsdvs` = S8 "hchsdvb" (hsync during vertical blank) |
| 0x808 | hsync3 = `thc_hd` = S8 "hchd" (horizontal display) |
| 0x80c | vsync1 = `thc_vs` = S8 "hcvs" |
| 0x810 | vsync2 = `thc_vd` = S8 "hcvd" |
| 0x814 | refresh (S8 "THC_HCREFRESH") = 0x16b (VRAM refresh counter) |
| 0x818 | misc (S8 "THC_HCMISC") |
| 0x81c–0x8f8 | Unknown (56 words) |
| 0x8fc | cursxy: x in [31:16], y in [15:0], signed 16-bit. "Off" value 0xffe0ffe0 (−32,−32). |
| 0x900–0x97c | cursmask[32] (plane A) |
| 0x980–0x9fc | cursbits[32] (plane B) |

**THC misc bits** (all sources):

| Bits | Field |
|---|---|
| 31:20 | unused |
| 19:16 | REV (read-only) |
| 15:13 | unused |
| 12 | RESET |
| 11 | unused |
| 10 | VIDEN |
| 9 | SYNC (status) |
| 8 | VSYNC (status) |
| 7 | SYNCEN |
| 6 | CURSRES (cursor resolution) |
| 5 | INTEN (vertical retrace interrupt enable) |
| 4 | INTR (pending, write 1 to ack) |
| 3:0 | "CYCLS" (OpenBSD: "cycles before transfer"), normally 0xf |

- Init constant `CG6_THC_MISC_INIT 0x9f` (S3, S5).
- S8 writes 0x148f at init (RESET | VIDEN | SYNCEN | 0xf), video-off = 0x8f, video-on = 0x48f.
- Blank: clear VIDEN. Also clear SYNCEN for VESA powerdown (OpenBSD).
- Interrupt handling (OpenBSD): load the colormap in the vblank interrupt. Ack with `misc = (misc & ~(RESET|INTEN)) | INTR`. Arm with `misc = (misc & ~RESET) | INTEN`.
- MAME:
  - VSYNC bit 8 follows the screen vblank.
  - If INTEN is set, INTR is set and SBus IRQ 4 is raised.
  - Writing INTR=1 while pending clears it and lowers the IRQ.
  - Write mask 0x14ff; REV reads as 1 (`THC_MISC_REV = 0x00010000`). This **[CONFLICTS]** with TME's REV=4 for the same 501-2325 board.

**Timing tables** (S8, Sun FCode sample). Columns are the write order: hcvd, hcvs, hchd, hchsdvb, hchs, fhc-conf.

| Mode | hcvd (0x810) | hcvs (0x80c) | hchd (0x808) | hchsdvb (0x804) | hchs (0x800) | FHC |
|---|---|---|---|---|---|---|
| 1024×768 | 0x2c032c | 0x32c0005 | 0x110051 | 0x490000 | 0x510007 | 0x3bb |
| 1152×900 | 0x2403a8 | 0x010005 | 0x15005d | 0x570000 | 0x010009 | 0xbbb |
| 1024×1024 | 0x200426 | 0x010005 | 0x180054 | 0x520000 | 0x010009 | 0x3bb |
| 1152×870 | 0x2c0392 | 0x020005 | 0x120054 | 0x540000 | 0x010009 | 0xbbb |
| 1600×1280 | 0x340534 | 0x534009 | 0x130045 | 0x3d0000 | 0x450007 | 0x1bbb |

- Then refresh = 0x16b and misc = 0x148f.
- The 1152×900 values exactly match the OpenBSD hardreset values.
- Monitor sense codes used by S8: 0 = 1152×900, 0x12 = 1024×1024, 0x13 = 1600×1280.

**[INFER] Field decoding** (fits the 1152×900 numbers). Each register is (start<<16 | end). Horizontal units are 16 pixels; vertical units are lines.

- hchs 0x0001/0x0009 = hsync from 1 to 9 (8 × 16 = 128 px).
- hchd 0x0015/0x005d = display from 21 to 93 (72 × 16 = 1152 px) and total ≈ 94 × 16 = 1504 px.
- hchsdvb 0x57 = 87: the end of the hsync pulse used during vblank (serration).
- hcvs 1/5 = vsync on lines 1–5.
- hcvd 0x24/0x3a8 = display from line 36 to 936 (900 lines).
- 1504 × 937 matches Sun 1152×900 @ ~66 Hz with a 92.94 MHz pixel clock.
- The pixel clock itself is not programmed in the THC. No open source programs a clock synthesizer; presumably it is selected by FHC RES or fixed per board [INFER].
- MAME's TurboGX uses 105.561 MHz, htotal 1472, vtotal 943 (76 Hz). This differs from S8's 66 Hz table, which is likely the original GX default.

**Cursor:**

- 32×32, two bit-planes. MAME computes `pix = (bits<<1)|mask` with MSB as the left-most pixel. Pixel 1 or 3 uses DAC overlay colours 1 or 3; 0 is transparent.
- NetBSD loads `cursmask = mask & edgemask` and `cursbits = mask & image`. So the DAC overlay entries are 1 = background (mask only) and 3 = foreground (NetBSD loadomap: addr 1 = bg, addr 3 = fg).
- **[CONFLICT]** OpenBSD writes OV1 ← curs_fg and OV3 ← curs_bg. This is likely a naming difference.
- **[CONFLICT]** Position:
  - NetBSD and the X driver write the top-left (`pos - hot`).
  - OpenBSD writes `pos + 32 - hot` (CG6_MAX_CURSOR). That suggests the THC position may be the bottom-right corner.
  - MAME treats it as top-left.
  - The "off" value of −32 is consistent with top-left hiding the cursor fully. Check against the Sun manual.
- Cursor colours are set through Bt458 overlay registers, with OV0/OV1 display enabled in the CR (`|= 0x03`).

## 8. DAC (Bt458 at 0x200000; Bt467 on TGX+ per MAME)

Registers: +0 address, +4 colour palette, +8 control (indirect via address), +0xc overlay palette.

- **Only data bits 31:24 are used** on cg6. MAME maps the DAC with `umask32(0xff000000)`; TME uses the flag `BT458_BYTE_D24_D31`, not packed.
- Drivers write each byte shifted <<24:
  - NetBSD and OpenBSD keep a packed RGBR/GBRG… shadow and write `v, v<<8, v<<16, v<<24` for each word.
  - Linux writes `regno<<24` to address, then R<<24, G<<24, B<<24 to the colour register.
  - NetBSD btreg.h: "on the cg6, only the top 8 bits of each 32 bit register matter, even though the cg3 takes all the bits from all bytes written to it".
  - The Sun FCode `dac!` replicates the byte into all four lanes (`dup 2dup bljoin`).
- Control registers (address n<<24, then ctrl): 4 = read mask (0xff), 5 = blink mask (0x00), 6 = command, 7 = test (0x00).
  - Command register bits: 0x80 = MPLX 5:1, 0x00 = 4:1, 0x40 = RAMENA, 0x30 = blink rate (0x30 = 64/64), 0x08/0x04 = OV1/OV0 blink, 0x02/0x01 = OV1/OV0 display enable.
- Init values:
  - Linux and NetBSD BT_INIT use command 0x73: 4:1, RAM enable, blink 64/64, both overlays displayed.
  - S8 PROM init uses 0x40 (overlay off), read mask 0xff, blink 0, then overlay colour 0 white, 0xff black, and colour 1 = 0x64,0x41,0xb4 "SUN-blue for logo".
  - Note: S8 `color!` writes address register 0, then the colour register at +4 three times. For index 0 and 0xff in "overlay" its comments may be loose.
- NetBSD BT_BLANK and BT_UNBLANK are legacy cg3 tricks. cg6 blanking uses THC VIDEN instead.
- MAME: TGX uses BT458, TGX+ uses BT467.

## 9. TEC (0x701000)

- Only 3 registers are known: mv (matrix) +0, clip +4, vdc +8. Every OS zeroes them at reset.
- Linux: "The contents are unknown". NetBSD: "Partial description of TEC (needed to get around FHC rev 1 bugs)".
- TME decodes 0x1000 bytes but maintains only these three.
- **None of the open sources use the TEC transform/clip features.**

## 10. Emulator behaviour in detail

### MAME (`sbus_cgsix_device`; TurboGX 501-2325 and TurboGX+ 501-2253; flagged imperfect GRAPHICS)

- Fixed 1152×900 display. The scan-out ignores THC timing, FHC RES and stride; the stride is hard-coded to 1152.
- Reading DRAW_STATUS runs `handle_draw_command`. Reading BLIT_STATUS runs `handle_blit_command`. Writing FONT runs `handle_font_poke`. STATUS, DRAW and BLIT always read back their stored value, which is never set (0): no busy, no exception.
- Vertex handling: only IRECT is implemented. `IRECT_ABSX` writes x to `prim_buf[count]`, then **increments count**. `IRECT_ABSY` writes y to `prim_buf[count]`, i.e. to the *next* slot.
  - With the drivers' Y-then-X order this works: y goes into slot n, then x goes into slot n and the count advances.
  - Draw then consumes vertex pairs (so it can batch several rects), filling inclusive x0..x1, y0..y1. It honours pixel mask, plane mask and pattern (16×16 with patalign) and the full 4-ROP fg/bg model.
  - Not implemented: RREL, point/line/tri/quad (logged "Unsupported prim type"), DRAW_PICK, clipping, offx/offy, POLYG.
  - Comment: "NOTE: This is basically untested, and probably full of bugs!"
- Blit: src (x0,y0)–(x1,y1) exclusive (see §5.3), applies the ROP without plane or pixel mask, ignores x3/y3 and clip.
- Font: see §5.5. In COLOR1, src is 0x00 or 0xff and the fg/bg ROP selects per plane. `perform_rasterop` expands COLOR1 src/dst bit 0 to 0xff.
- FBC CONFIG read = `(cfg & 0x000f3fff) | 0x60000000 | 0x00100000`.
- "IGNORE" (0) in PIXEL/PLANE is treated as "all ones". This is consistent with how drivers use it, but see the §3 note on field-preserve semantics.
- THC: misc at 0x301818 (REV = 1), cursor at 0x3018fc and 0x301900. VBLANK interrupt via IRQ 4.
- Anything else is logged as `unknown_r/w`. Unknown reads return 0.

### TME (`tme_sun_cgsix`, type "501-2325")

- FHC: ID 0x63, REV 0xb. ID, REV and RES are read-only; RES is set from the configured size (1024×768, 1152×900, 1280×1024 or 1600×1280).
- THC misc REV 4. Interrupt level 5.
- FBC: maintains group0 0x700000–0x70013c and group1 0x700900/0x700904 (arect x and y).
  - Comment: "the rectangle absolute coordinate registers seem to be indexed". TME keeps a 2-deep ring for each of x and y.
- Read of `s` returns 0. Read of blit or draw performs the operation and returns 0.
- Supports only:
  - copy blits (ALU = COPY or the PROM's 0x…6c60);
  - fill (FILL or PROM value) and flip (FLIP) draws;
  - COLOR1 font.
- Requires clip = full screen, offsets = 0, clipcheck = 0 and status = 0. Otherwise it logs "unsupported".

## 11. Disagreements summary

1. RASTEROP PLOT/RAST bit positions: X/NetBSD say bits 17/18; MAME and TME say bits 16/17.
2. FHC at 0x300000: separate config register (all OSes, TME) versus an alias of the FBC page with CONFIG at +0 (MAME).
3. TurboGX revision numbers: FHC REV 11 and THC REV 4 (TME; Linux threshold ≥ 11) versus FBC VERSION 1 and THC REV 1 (MAME).
4. FHC RES=3 label: 1600×1200 (NetBSD, OpenBSD, Linux) versus 1600×1280 (TME, Sun FCode sample).
5. Cursor position: top-left (NetBSD, X, MAME) versus +32 offset (OpenBSD).
6. Cursor colour slot naming: OV1 = bg, OV3 = fg (NetBSD) versus the opposite (OpenBSD).
7. Rect/blit inclusivity:
   - Drivers use inclusive x1/y1 for blits.
   - MAME's blit is exclusive.
   - Rect fill inclusivity depends on POLYG (§4); MAME and TME ignore it.
8. Font auto-increment of y1: MAME does it, TME does not. Drivers never rely on y1.
9. Ready-wait: GX_FULL versus INPROGRESS. The FULL-only wait locks up the SPARCstation LX onboard GX (NetBSD and S5 comments).
10. MODE writes: field-preserving "IGNORE" semantics (implied by all drivers) versus plain overwrite (MAME).
11. OpenBSD `CG6_FBC_RRECTA` is 0x938 (a bug); the correct value is 0x93c.
12. Linux `cg6_fillrect` uses exclusive end coordinates with POLYG_NONOVERLAP. This is correct by the §4 inference, not an off-by-one.

## 12. Open questions (not answered by any open source)

- Contents of FBC 0x020–0x07c, 0x140–0x7fc and 0x940–0xffc. THC 0x000–0x7fc (TME hints at THC+0x90/0x94 being written by the PROM). THC 0x81c–0x8f8. TEC beyond +8. DHC (0x240000) and ALT (0x280000) blocks.
- Exact semantics of STATUS write (does writing 0 clear exception bits?), CLIPCHECK, and the VBLANK bit in MODE.
- Exact semantics of PLOT/UNPLOT, RAST_LINEAR, ATTR_SUPP/UNSUPP, DRAW_PICK, INDEX/INDEX_MOD (the vertex index in MODE [5:4] likely exposes the "vertex counter" implied by Xsun's apoint→arect/atri/aquad chaining), and HRMONO.
- The precise POLYG overlap/non-overlap edge rule for lines/triangles/quads (top-left fill convention?). The quad convexity check: which exception/status bits get set?
- Font behaviour for spans > 32 px (repeat?) and interaction with clip; whether font writes stall the bus or queue (FIFO depth, GX_FULL semantics).
- Rasterizer coordinate width/signedness (drivers use 0x3fff and 4096 as "no clip"; Xsun uses 16-bit values) and clip handling of negative coordinates.
- FHC TEST window (testx/testy = 11 gives "1Kx1K" per the comment): what does it actually do, and why must CPU be "68020" on SPARC?
- FHC cache disables (FROP/ROW/SRC/DST) and the revision-specific bugs they avoid (rev 0/1/<5). What do revisions 5–10 versus ≥ 11 (TurboGX) change?
- Pixel clock selection for each FHC RES on GX versus TGX versus TGX+. THC CYCLS[3:0] meaning. CURSRES meaning. hsync2 ("hsync during vblank") exact role. THC RESET sequencing.
- Cursor position reference (top-left vs bottom-right) and the CURSRES effect.
- DAC: which Bt458-family part is on each board (Bt458 vs Bt467 on TGX+). ~~Why the PROM writes overlay colours with the colour-register sequence.~~ Resolved from the Bt458 data sheet: port +4 is always the palette RAM, so the sample loads palette entries 0, 0xff and 1; its "overlay" comments are wrong.
- Double-buffer (`dblbuf` property, BDISP/BREAD/BWRITE0/1 bits): which boards support it and how VRAM is split.
- The 501-2325 PROM's universal ROP 0x6c60. Confirm the fg/bg trick (§4) on hardware.
