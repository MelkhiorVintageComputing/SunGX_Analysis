# cg6 / cgsix / GX — hardware facts from the vintage kernel drivers

Sources (all paths relative to `/home/dolbeau3/GX_Analysis/Inputs/OS/`). Abbreviations used in the citations:

| Tag | File | Notes |
|---|---|---|
| **P4** | `SunOS-4.1.4/sys/sundev/cgsix.c` | P4-bus card (sun3/3x/sun4). Identical to 4.1.3 except for the sccsid string (`diff` shows 1 line). |
| **SB** | `SunOS-4.1.4/sys/sbusdev/cgsix.c` | SBus card (sun4c/sun4m). |
| **SB3** | `SunOS-4.1.3/sys/sbusdev/cgsix.c` | Older SBus driver. It differs from SB only in its locking, MP and debug code; the hardware code is the same (see §11). |
| **SOL** | `Solaris-2.5/uts/sun/io/cgsix.c` | DDI driver v1.83, 95/06/05. One binary for both P4 and SBus. |
| **REG** | `SunOS-4.1.4/sys/sundev/cg6reg.h` | 4.1.3 version differs only in the ROM `#if` (see §1.4). |
| **SREG** | `Solaris-2.5/uts/sun/sys/cg6reg.h` | |
| **SVAR** | `Solaris-2.5/uts/sun/sys/cg6var.h` | |
| **LTHC / LFBC / LTEC / LVAR** | `SunOS-4.1.4/usr.lib/libpixrect/pixrect/cg6{thc,fbc,tec,var}.h` | The headers the kernel actually includes (`<pixrect/cg6var.h>`). |
| **STHC / SFBC / STEC** | `Solaris-2.5/uts/sun/sys/cg6{thc,fbc,tec}.h` | |
| **P4REG** | `SunOS-4.1.4/sys/sundev/p4reg.h` | |
| **FBIO** | `SunOS-4.1.4/sys/sun/fbio.h` | |
| **SFBIO** | `Solaris-2.5/uts/common/sys/fbio.h` | |

Notation: `X:n` means line n of file X, and `X:n-m` a line range.

---

## 1. Address map

### 1.1 Physical offsets from the card base (REG:33-54 = SREG:27-52)

| Region | Offset | Size used by drivers | Notes |
|---|---|---|---|
| ROM (FCode/boot PROM) | **SBus: 0x000000**; **P4: 0x380000** | `CG6_ROM_SZ` = 64 KiB | REG:27-31. Solaris splits this into `CG6_ADDR_ROM_SBUS 0` and `CG6_ADDR_ROM_P4 0x380000` (SREG:27-28) and picks one with `ddi_dev_is_sid()` (SOL:768-769). |
| CMAP: Brooktree DAC (BT458) | 0x200000 | `CG6_CMAP_SZ` = 8 KiB | `struct cg6_cmap {addr; cmap; ctrl; omap;}` at +0x0/+0x4/+0x8/+0xC (REG:114-119). |
| DHC: "dac hardware" | 0x240000 | `CG6_DHC_SZ` = 8 KiB | Mapped only by SB (SB:211) and SOL (SOL:791). P4 never maps it. Function unknown. |
| ALT: "alternate registers (?)" | 0x280000 | `CG6_ALT_SZ` = 8 KiB | SB:212, SOL:796. The comment at SOL:32 is itself unsure what it is. sun4m PMC code uses `CG6OFFSET 0x280008` as a "frame buffer pm reg" (`Solaris-2.5/uts/sun4m/sys/pmcreg.h:40`, `pmcvar.h:36,61`). |
| P4REG / FHC | 0x300000 | `CG6_FHCTHC_SZ` = 8 KiB for FHC+THC | `CG6_ADDR_P4REG 0x300000` and `CG6_ADDR_FHC 0x300000` are the same address (REG:38,40). **The P4 ID register and the FHC config register are the same word.** |
| THC | 0x301000 | (in the FHC page) | `CG6_THC_POFF 0x1000` (REG:41,60). THC registers start at THC+0x800 (see §5). |
| OVERLAY | 0x400000 | — | Marked "FAKE" (REG:39). No driver uses it. |
| ENABLE | 0x600000 | — | Defined (REG:42). No driver uses it. |
| FBC | 0x700000 | `CG6_FBCTEC_SZ` = 8 KiB for FBC+TEC | REG:36. |
| TEC | 0x701000 | (in the FBC page) | `CG6_TEC_POFF 0x1000` (REG:37,59). |
| COLOR: VRAM, the "dumb frame buffer" (DFB) | 0x800000 | `CG6_FB_SZ` = 1 MiB, or 8 MiB if the PROM `vmsize` > 1 | REG:43,52; SB:575-579; SOL:713-717. |

* The SBus driver maps the VRAM physical address as `basepage + btop(CG6_ADDR_COLOR + off)` for `off < fbmappable`, with `fbmappable` = 1 MiB or 8 MiB (SB:753-754). On an 8 MiB board the card therefore decodes up to 0x1000000, i.e. a 16 MiB slot window.
* Solaris saves and restores off-screen VRAM across suspend at `CG6_ADDR_COLOR + w*h`, length `vmsize*1MiB - w*h` (SOL:915-945, 614-623). This confirms that VRAM is linear and that off-screen memory follows the visible area (the code assumes linebytes == w).
* The P4 config lines (`SunOS-4.1.4/sys/conf.common/master:2099,2196,2199`; `man4/cgsix.4s:8-10`) put the card base at:
  * 3/60: `obmem 0xff000000`;
  * 3x: `obmem 0x50000000`;
  * sun4: `obio 0xfb000000`.
  
  All use priority 4. `CG6_P4BASE` is 0xFB000000 on sparc and 0xFF000000 otherwise (REG:21-25).
* Solaris `cgsix.conf`: `name="cgsix" parent="obio" reg=0x0210,0xfb000000,0x2000 interrupts=8;` (`Solaris-2.5/uts/sun/io/cgsix.conf:6-8`). This entry is for the P4 card on sun4.

### 1.2 How the P4 driver probes and maps

* **Probe.** P4 maps `CG6_ADDR_P4REG` (0x300000) and `peekl()`s it. The board is accepted if `((id >> 24) & P4_ID_MASK) == P4_ID_FASTCOLOR (0x60)` (P4:379-388; P4REG:41,46).
* **Probe sections.** The probe then maps and `peekl`-tests CMAP, FHCTHC, FBCTEC and COLOR. If any of them faults, the probe fails (P4:86-96, 422-458).
* **Solaris P4 probe.** Same test: map reg 0 at `CG6_ADDR_P4REG`, `ddi_peekl`, `(id>>24)&0xf0 == 0x60` (SOL:558-578). The comment at SOL:555-556 reads "fbc will point to the first address in the fbc address space - the p4 register".
* **Generic P4 probe.** `p4probe()` in `SunOS-4.1.4/sys/sundev/fbutil.c:143-167` tries to write the ID with type bits `P4_ID_TYPE_MASK 0x7f000000` inverted (`fbutil.c:118,150`). If the bits change, the location is not a real P4 ID register and the probe fails, so the ID byte must be read-only. Type 0x6x (cgsix) is always reported as 1152x900 (`colorsize[5]`, fbutil.c:165-169).

### 1.3 User mmap offsets (REG:65-83, SREG:63-84)

`CG6_VBASE = 0x70000000` and `CG6_VADDR(x) = CG6_VBASE + x*8192`. SOL:21-44 lists the same values.

| Name | mmap offset | Maps to | Notes |
|---|---|---|---|
| `CG6_VADDR_FBC` | 0x70000000 | FBC 0x700000 | 8 KiB covers FBC and TEC. |
| `CG6_VADDR_TEC` | 0x70001000 | TEC 0x701000 | |
| `CG6_VADDR_CMAP` | 0x70002000 | DAC 0x200000 | |
| `CG6_VADDR_FHC` | 0x70004000 | FHC 0x300000 | 8 KiB covers FHC and THC. |
| `CG6_VADDR_THC` | 0x70005000 | THC 0x301000 | |
| `CG6_VADDR_ROM` | 0x70006000 | ROM (0 or 0x380000) | 64 KiB. |
| `CG6_VADDR_COLOR` | 0x70016000 | VRAM 0x800000 | 1 MiB, or 8 MiB on SBus/SOL when vmsize > 1. |
| `CG6_VADDR_DHC` | 0x78000000 | 0x240000 | SB and SOL only. |
| `CG6_VADDR_ALT` | 0x78002000 | 0x280000 | SB and SOL only. |
| `CG6_VADDR_UART` | 0x78004000 | — | Defined but never mapped. SOL:801 says "TODO: uart (future)". |
| `CG6_VADDR_VRT` | 0x78006000 | kernel page holding the vertical-retrace counter | **Solaris only** (SREG:81). |

Differences between drivers in the low and special offsets:

* **SunOS SBus VRT page.** `VRT_OFFSET = CG6_VADDR_COLOR + CG6_FB_SZ = 0x70116000` (SB:222). It is returned by `FBIOVRTOFFSET` (SB:1008-1010). Solaris instead returns `CG6_VADDR_VRT = 0x78006000` (SOL:1495-1497). **The VRT offset differs between SunOS and Solaris.**
* **Lock pages.**
  * P4: `LOCK_OFFBASE = CG6_VADDR_COLOR + CG6_FB_SZ`, spaced PAGESIZE apart (P4:1543,1593).
  * SB: `LOCK_OFFBASE = VRT_OFFSET + PAGESIZE`, spaced `LOCK_PAGESIZE` (8 KiB) apart (SB:1562-1563,1864).
  * Solaris: no lock pages in cgsix. They moved to `/dev/winlock` (§8.5).
* **Emulation offsets below `CG6_VBASE`.**
  * P4 (cgfour emulation): offsets below `bw1size` (= 2 × the 1-bit plane size, i.e. overlay plus enable) map to a kernel blank page (P4:642-646). `cg6_addrs[MAP_CG4COLOR]` maps `vaddr = bw1size` to `CG6_ADDR_COLOR` (P4:463-464).
  * SB:
    * offsets ≥ `CG3_MMAP_OFFSET` (0x04000000, `libpixrect/cg3/cg3var.h:20`) go to COLOR (cgthree emulation);
    * offsets below `dummysize` (the 2 fake 1-bit planes) map to **the ROM** (read-only junk);
    * anything above that goes to COLOR (SB:744-751).
  * SOL: the mapping depends on `softc->emulation`:
    * SUN3COLOR: offset 0 → VRAM;
    * otherwise (cgfour): offsets below dummysize → ROM, then VRAM;
    * `CG3_MMAP_OFFSET` → VRAM in all cases (SOL:1146-1166).
* **Whole-register mapping size.** `MMAPSIZE(dfbsize) = CG6_VADDR_COLOR - CG6_VBASE + dfbsize` (0x16000 + fb) (REG:87).
* **P4 mmap table** (P4:86-96): CMAP, FHCTHC, FBCTEC, COLOR (at least 1 MiB, enlarged to `ctob(pages8)` if larger, P4:414-417), ROM. The P4 driver has no DHC or ALT mapping.

### 1.4 Differences between OS versions in cg6reg.h

* 4.1.3 `cg6reg.h`: ROM = 0 only `#ifdef sun4c`.
* 4.1.4: `#if defined(sun4c) || defined(sun4m)` (REG:27-31, with the 4.1.3/4.1.4 diff). This adds sun4m SBus support.
* Solaris adds `CG6_VADDR_VRT` and the two ROM constants (SREG:27-28,81).

---

## 2. Board identification

### 2.1 FHC config register (FHC+0, phys 0x300000)

Header: "FBC/FHC CONFIG register" (LFBC:464-490 = SFBC:467-492).

| Bits | Name | Notes |
|---|---|---|
| 31:24 | `FHC_CONFIG_FBID` (shift 24, mask 255) | P4 ID byte. P4 type 0x60 = `P4_ID_FASTCOLOR`; the low nibble is the resolution code. |
| 23:20 | `FHC_CONFIG_REV` (shift 20, mask 15) | FBC chip revision. |
| 19 | `FHC_CONFIG_FROP_DISABLE` | "fast rops" disable. |
| 18 | `FHC_CONFIG_ROW_DISABLE` | |
| 17 | `FHC_CONFIG_SRC_DISABLE` | |
| 16 | `FHC_CONFIG_DST_DISABLE` | Destination cache disable. |
| 15 | `FHC_CONFIG_RESET` | |
| 13 | `FHC_CONFIG_LITTLE_ENDIAN` | |
| 12:11 | `FHC_CONFIG_RES_MASK` | 0 = 1024, 1 = 1152, 2 = 1280, 3 = 1600. |
| 10:9 | `FHC_CONFIG_CPU_MASK` | 0 = SPARC, 1 = 68020, 2 = 386. |
| 8 | `FHC_CONFIG_TEST` | |
| 7:4 | `FHC_CONFIG_TESTX` | |
| 3:0 | `FHC_CONFIG_TESTY` | |

Revision field values, from the comments in SB:1383-1389 and SOL:1974-1981:

| REV | Meaning |
|---|---|
| 0 | FBC 0 ("not available to customers") |
| 1 | FBC 1 |
| 2 | FBC 2 |
| 3 | Toshiba ("never built") |
| 4 | Standard Cell ("not built yet") |
| 5 | LSC. Solaris calls it "LSC rev 2 (buggy)". |
| 6 | "LSC rev 3". Solaris only. |

Other facts about the revision:

* The driver reprograms FHC config only when `rev <= 4`, because the "PROM knows how to deal with LSC and above" (SB:1381-1382, SOL:1972-1974).
* All drivers read `chiprev` from this register, not from a PROM property (SB:654-655, SOL:816-817).
* If rev == 0, the boot message "Revision 0 FBC" is printed (SB:691-693, SOL:865-866).
* `cgsix%d: screen %dx%d, %s buffered, %dM mappable, rev %d` (SB:695-697, SOL:868-871).
* **FBC+0x000 also returns the revision.** `fbc_rev0(fbc)` is `((((char*)fbc)[1] & 0xf0) == 0)` (SVAR:129). It reads byte 1 (bits 23:16) of the word at **FBC offset 0** and tests the REV nibble. In `struct fbc`, offset 0..3 is an unnamed `fil0[4]` (SFBC:139). So FBC+0 apparently aliases or reads back the FHC config/rev word. This is not in the FBC register list (§12).

### 2.2 P4 resolution decode (P4:383-404)

```
#define CG6_ID_SHIFT 24
#define CG6_RES_SHIFT 20      /* defined, NOT used */
#define CG6_RES_MASK 0x0f
resolution = (id >> CG6_ID_SHIFT) & CG6_RES_MASK;   /* low nibble of P4 ID byte */
res[] = {1152x900, 2308x1800, 1600x1280, 1280x1024, 1152x900, 1152x870, 1024x768, 640x480}
```

This table **disagrees** with the generic P4 resolution codes in P4REG:51-58:

* 0 = 1600x1280, 1 = 1152x900, 2 = 1024x1024, 3 = 1280x1024, 4 = 1440x1440, 5 = 640x480.
* In P4REG, `P4_ID_RESCODES` is 7.

Solaris says the P4 card was only built as 1152x900 and uses the property defaults (SOL:677-683). fbutil also forces 1152x900 (fbutil.c:165-169). "2308x1800" looks like a typo or a placeholder.

### 2.3 SBus and Solaris PROM properties

All of these are read in SB:546-612 and SOL:687-763.

| Property | Default | Use |
|---|---|---|
| node name | — | `cgsix` (SB:516). SOL also accepts `SUNW,cgsix` (SOL:528-529). |
| `width` | 1152 | Screen width. |
| `height` | 900 | Screen height. |
| `linebytes` | `mpr_linebytes(w,8)` | Bytes per scanline. |
| `address` | 0 | Virtual address of the PROM's own VRAM mapping. SunOS uses it only if this node is the console fb, i.e. root property `fb` == this node id (SB:562-568). SOL uses it whenever it is present, and skips its own mapping if `fbmapped` ≥ w*h (SOL:727-734). |
| `vmsize` | 1 | MiB of VRAM. If > 1, `size = CG6MAPSIZE + 8MiB` and `fbmappable = 8MiB`; otherwise 1 MiB (SB:574-579, SOL:712-717). **This is the only VRAM-size detection.** There is no probing, and only two cases (1 MiB or "more", treated as 8 MiB). |
| `awidth` | 1152 | `cg6info.accessible_width`. `accessible_height = vmsize*1MiB / awidth` (SB:580-583, SOL:737-739). |
| `dblbuf` | 0 | `cg6info.hdb_capable`, i.e. hardware double-buffer capable. This is how **double-buffered (GX+/Turbo GX+) boards** are told apart (SB:584-585, SOL:740). |
| `boardrev` | 0 | `cg6info.boardrev` (u_char) (SB:586, SOL:741). |
| `montype` | 0 | `mon_info` bits: `MON_TYPE_STEREO 0x8`, `MON_TYPE_0_OFFSET 0x4` (0 IRE black), `MON_TYPE_OVERSCAN 0x2`, `MON_TYPE_GRAY 0x1` (FBIO:254-257). |
| `pixfreq` | 929405 | Default suggests 100 Hz units (92.94 MHz). |
| `hfreq` | 61795 | |
| `vfreq` | 65690 (SunOS SB:606), **66** (SOL:757) | Units are inconsistent between the two drivers. |
| `hfporch` | 32 | |
| `vfporch` | 2 | |
| `hbporch` | 192 | |
| `vbporch` | 31 | |
| `hsync` | 128 | |
| `vsync` | 4 | |
| `emulation` | — | SOL only: `"cgthree+"` → SUN3COLOR, `"cgfour+"` → SUN4COLOR, `"bwtwo+"` → SUN2BW, else SUNFAST_COLOR (SOL:687-700). |
| `fbmapped` | — | SOL only (SOL:731). |

Notes on these properties:

* No driver reads a `chiprev` or `fbc-revision` property. The revision always comes from FHC REV.
* `cg6info.slot` is computed from the SBus register address (SB:587-592). Solaris leaves it 0.

`boardrev` bits. These are defined in SOL:237-245 but **never used** by the driver code:

| Mask | Name | Meaning |
|---|---|---|
| 0x01 | `BRDRV_SETRES` | "board supports set resolution" |
| 0x78 | `BRDRV_TYPE` | Board type field: `BRDRV_GX 0x00`, `BRDRV_LSC 0x08`, `BRDRV_DUPLO 0x10`, `BRDRV_LEGOHR 0x18`, `BRDRV_QAUDRO 0x20` (sic) |
| 0x80 | `BRDRV_HIRES` | "hires dacs (junior vs. senior)" |

This is the only Turbo GX / GX+ / hi-res variant information in the drivers: board type through `boardrev`, double buffering through `dblbuf`, memory size through `vmsize`.

### 2.4 Revision-specific workarounds

**FBC rev 0 and rev 1.**

* In `cg6_reset`, FBC0 gets "test window = 0, disable fast rops", and FBC0/FBC1 get "disable destination cache" (SB:1390-1408, SOL:1982-2002).
* The P4 driver does the same with literal values (P4:544-551). Its comment is "For rev 0, set TESTX/TESTY to and disable FROP".
* `FBC_REV0` defaults to 1 ("include FBC0 support", LVAR:10-12, SVAR:14-16).
* There is a userland FBC0 workaround `cg6_draw_done0`: if `DRAW_INTERSECT` is set and x0 < 0 or x1 < 0, the result is treated as `L_FBC_DRAW_EXCEPTION` (SVAR:131-135).

**FHC rev 5 (LSC, "buggy"): the "LSC DFB BUG KLUDGE".**

The framebuffer must not be touched while the FBC is busy, so the VRAM mapping must also be part of the context-switched set.

* SOL:
  * VRAM mappings are forced `MAP_PRIVATE` only when `chiprev == 5` (SOL:2235-2252);
  * the context includes `CG6MAP_FB` only for rev 5 (SOL:2256-2257).
* SB (4.1.3 and 4.1.4):
  * the chiprev test is `#ifdef COMMENT`-ed out, so **all** mappings are forced `MAP_PRIVATE` (SB:1720-1723);
  * the context includes `SEG_FB` only for rev 5 (SB:1727-1730);
  * the `MAP_SHARED` path is also commented out (SB:1768-1772).

**Wait for the FBC before touching the framebuffer (P4, and SBus "cursor turd avoidance").**

* The kernel `mem_rop` wrapper polls `L_FBC_BUSY` for up to `cg6_rop_wait << 10` µs, about 50 ms (P4:270-302, SB:407-438).
* P4 comment: "If we do not wait, it seems that bus timeout errors occur."
* `savefbc` comment: "Wait until the cg6 is idle. If not, may get a bus timeout error" (P4:1250-1258).

---

## 3. Initialisation and reset sequences

### 3.1 P4 attach (`cgsixattach`, P4:480-576)

The steps run in this order.

**(a) DAC.** The accesses are replicated into all 4 byte lanes (P4:495-506):

```
cmap->addr = 0x06060606;   /* select BT458 command register (6) */
cmap->ctrl = 0x43434343;   /* command reg = 0x43 */
cmap->cmap = 0x43434343;   /* (writes 0x43 to palette data port — odd, possibly a bug) */
cmap->addr = 0x04040404;   /* read mask register */
cmap->ctrl = ~0;           /* read mask = 0xFF */
cmap->addr = 0x05050505;   /* blink mask register */
cmap->ctrl = 0;            /* blink mask = 0 */
```

**(b) THC** (P4:511-528), at `va[MAP_FHCTHC] + CG6_THC_POFF`:

```
l_thc_hchs    = 0x010009;
l_thc_hchsdvs = 0x570000;
l_thc_hchd    = 0x15005d;
l_thc_hcvs    = 0x010005;
l_thc_hcvd    = 0x2403a8;
l_thc_hcr     = 0x00016b;
l_thc_hcmisc |= THC_HCMISC_CLEAR_VBLANK_IRQ;   /* |= 0x8f */
l_thc_cursor  = (2000 << 16) | 2000;          /* cursor parked off-screen */
```

The comment on the `hcmisc` line says "or the value of this reg with bits to set the interrupt enable". But 0x8f contains neither INTEN (0x20) nor INT (0x10). It sets SYNCEN plus cycles = 0xF.

**(c) FHC config** (P4:534-553). Comment: "Initialize FHC for 1152 X 900 screen". The value depends on REV:

* REV == 0: `*cfg = 0x090b00`, which is FROP_DISABLE | DST_DISABLE | 1152 | CPU_68020 | TEST, TESTX = TESTY = 0;
* REV == 1: `*cfg = 0x10bbb`, which is DST_DISABLE | 1152 | 68020 | TEST | TESTX = 11 | TESTY = 11;
* otherwise: `*cfg = 0xbbb`, which is 1152 | 68020 | TEST | TESTX = 11 | TESTY = 11.

**(d) TEC.** `l_tec_mv = 0; l_tec_clip = 0; l_tec_vdc = 0;` (P4:558-565).

**(e) Save FBC state for the PROM.** `savefbc(&softc->fbc, fbc, DIR_FROM_FBC)` (P4:570). The P4 close path restores this (P4:605).

**(f) Colormaps.** Software maps are reset (entry 0 = white, all others black; cursor map entry 0 white, entry 1 black). The full update is scheduled for the next vblank interrupt (P4:572-575, 1126-1135).

### 3.2 SBus and Solaris attach/close: `cg6_reset()` (SB:1360-1422, SOL:1949-2016)

Attach calls `cg6_reset` (SB:666, SOL:819). So do close (SB:727, SOL:1110) and Solaris resume (SOL:608).

1. Disable the hardware cursor: `thc->l_thc_cursor = CG6_CURSOR_OFFPOS (0xffe0ffe0)`.
2. TEC: `mv = 0; clip = 0; vdc = 0`.
3. If FHC REV ≤ 4: `conf = (*fhc & FHC_CONFIG_RES_MASK) | FHC_CONFIG_CPU_68020`. Then:
   * rev 0 (`FBC_REV0`): `conf |= TEST | FROP_DISABLE`;
   * other revs: `conf |= TEST | (11 << TESTX_SHIFT) | (11 << TESTY_SHIFT)` ("test window = 1K x 1K");
   * rev ≤ 1: also `conf |= DST_DISABLE`;
   * finally `*fhc = conf`.
   
   The resolution bits are kept from the current register. **CPU field = 68020 even on SPARC hosts** (see §13).
4. DAC: `cmap->addr = 6 << 24; cmap->ctrl = cmap->ctrl | (0x3 << 24);`. This is a read-modify-write of the BT458 command register that sets CR1:0, overlay display enable, "to enable HW cursor use".

The full hardware init, `cg6_init()`, is compiled only with `NOHWINIT` (SB:1424-1496). In Solaris the same code survives as a comment, "no longer used, since OBP proms now do all device initialization" (SOL:2018-2097). Steps:

1. **DAC.** For each pair `{4,0xff}, {5,0}, {6,0x73}, {7,0}`: `addr = reg << 24; ctrl = val << 24`. That is: read mask 0xFF, blink mask 0, **command 0x73**, control/test 0.
   * The P4 driver uses command 0x43. 0x73 additionally sets CR5:4 = 11 (blink rate).
2. **THC.**
   * `vidon = hcmisc & VIDEO`;
   * `hcmisc = RESET | INIT` (0x1000 | 0x9f), then `hcmisc = INIT` (0x9f);
   * write the six timing registers with the same values as P4;
   * `hcmisc = RESET | INIT`, then `hcmisc = INIT`;
   * if vidon, set VIDEO again;
   * print the TEC/THC revision from `hcmisc >> 16 & 15`.
3. **FHC.** `*fhc = FHC_CONFIG_1152 | CPU_68020 | TEST | (rev==0 ? FROP_DISABLE : 0) | (rev<=1 ? DST_DISABLE : 0)`.
   * There is a C precedence bug in the SunOS version (SB:1488-1494): the `?:` operands combine with `|` in an unintended way. Solaris adds parentheses.

Attach then resets the software colormaps and schedules a full load (SB:684-687, SOL:848-851).

### 3.3 THC timing values: decoded for 1152x900

The field layouts are in LTHC/STHC struct `l_thc_hch*`: `hss`/`hse` are 7-bit fields at bits 22:16 and 6:0, vertical fields are 11-bit.

**Horizontal.**

* `hchs` 0x010009: hss = 1, hse = 9.
* `hchd` 0x15005d: hds = 21, hde = 93.
* With 16-pixel units this gives:
  * hsync (9-1) × 16 = 128, which matches the `hsync` default;
  * back porch (21-9) × 16 = 192, which matches `hbporch`;
  * active (93-21) × 16 = 1152.
* pixfreq / hfreq = 92940500 / 61795 ≈ 1504 px = 94 units. That fits front porch 32 = 2 units if the counter ends at 93+1.
* `hchsdvs` 0x570000: hss field = 0x57 = 87, "hor. sync end DVS" (serration during vsync?).

**Vertical.**

* `hcvs` 0x010005: vss = 1, vse = 5 → 4 lines of vsync, which matches `vsync` = 4.
* `hcvd` 0x2403a8: vds = 36, vde = 936 → back porch 31 (matches `vbporch`) and 900 active lines.

**Refresh.** `hcr` 0x16b = 363 is the "refresh counter".

The 16-pixel unit is my inference from the arithmetic, not stated in the source.

---

## 4. Colormap (LUT) programming

**BT458 port layout at 0x200000** (REG:114-119): `addr` +0, `cmap` (palette data) +4, `ctrl` (control registers) +8, `omap` (overlay palette) +0xC.

**Byte lane.** SBus/Solaris and the P4 interrupt path put the DAC byte in bits 31:24 (`index << 24`). The P4 attach writes the byte replicated in all four lanes (0x06060606).

**Write pattern** (P4:1091-1117, SB:1205-1231, SOL:1776-1802):

1. `addr = (index & ~3) << 24`: the start index is rounded down to a multiple of 4.
2. The shadow map is stored as packed bytes R0 G0 B0 R1 G1 B1 …. Each 32-bit word of it is written to `cmap` 4 times, as `tmp`, `tmp <<= 8`, `tmp <<= 8`, `tmp <<= 8`. The DAC latches only the top byte.
3. So 3 writes are made per entry, in R, G, B order, using the BT458 address auto-increment. Each loop iteration covers 4/3 of an entry. `count = ((count + (index & 3) + 3) >> 2) * 3` words.

**When the hardware is loaded.**

* Updates are deferred: the ioctl updates the shadow map, merges `cmap_index`/`cmap_count`, and enables the THC vblank interrupt. The interrupt handler writes the DAC during vertical blank (P4:712-750, SB:832-893, SOL:1295-1314).
* If an update is still pending, the interrupt is disabled first, to lock out a half-written update.

**Cursor/overlay colours.** These are loaded in the same interrupt (SB:1185-1203, SOL:1758-1775, P4:1072-1089):

```
cmap->addr = 1 << 24;  omap <- R0,G0,B0   (cursor cmap[0] = "background") -> BT458 overlay color 1
cmap->addr = 3 << 24;  omap <- R1,G1,B1   (cursor cmap[1] = "foreground") -> BT458 overlay color 3
```

Overlay colours 0 and 2 are never written. The cursor colormap has 2 entries (`FBIOGCURSOR` reports count 2).

**On close.**

* Solaris `cg6_restore_prom_cmap`: writes `hwcmap->addr = 0` (note: **unshifted 0**), then the same 4-bytes-per-word loop for all 256 entries, synchronously. The data comes from the reset shadow map (white at entry 0, black elsewhere) (SOL:1106-1107, 1886-1908).
* SunOS SBus close does not touch the colormap.

**MP fix in 4.1.4** (SB:457-478, 838-859, 1235-1240, 2562-2567). Under `MULTIPROCESSOR`, all user mappings of the CMAP page are `hat_unload`ed while the kernel programs the DAC. Comment: "Need to keep user processes from touching the colormap registers while we're touching them or *waiting* to do so". The address-then-data DAC sequence is not atomic. In 4.1.3 this was done only in `cg6_intr` (the SB3 diff).

---

## 5. Hardware cursor (THC)

**THC register offsets** (relative to THC base = FHC + 0x1000, i.e. phys 0x301000). Sources: LTHC:17-23,61-126,213-299; STHC:30,229-239.

| Offset | Register |
|---|---|
| 0x800 | `l_thc_hchs` |
| 0x804 | `l_thc_hchsdvs` (`L_THC_HCHSDVB` in the #define) |
| 0x808 | `l_thc_hchd` |
| 0x80C | `l_thc_hcvs` |
| 0x810 | `l_thc_hcvd` |
| 0x814 | `l_thc_hcr` |
| 0x818 | `l_thc_hcmisc` |
| **0x8FC** | `l_thc_cursor`: cursor position (word 575) |
| 0x900–0x97C | `l_thc_cursora00..31`: plane A, 32 words |
| 0x980–0x9FC | `l_thc_cursorb00..31`: plane B, 32 words |

**Position register.** `(x << 16) | (y & 0xffff)`, where x = `pos.x - hot.x` and y = `pos.y - hot.y` (signed 16-bit each) (P4:1202-1211, SB:1324-1333, SOL:1913-1922).

**Disabling.** There is no enable bit. The cursor is "disabled" by moving it off-screen:

* `CG6_CURSOR_OFFPOS = 0xffe0ffe0`, i.e. (-32, -32) (P4:223, SB:358, SOL:254);
* P4 attach uses (2000, 2000) instead (P4:527).

**Bitmap** (P4:1216-1236, SB:1338-1358, SOL:1927-1947):

* 32x32 pixels, one 32-bit word per row, **MSB = leftmost pixel**.
* The right-edge mask is `~0 << (32 - size.x)`.
* Plane A[i] = `mask[i] & edge`.
* Plane B[i] = `mask[i] & edge & image[i]`.

Combined with the overlay colour setup in §4: A = 1, B = 0 shows overlay colour 1 (cursor background); A = 1, B = 1 shows overlay colour 3 (foreground); A = 0 is transparent. So plane A drives DAC overlay bit 0 (OL0) and plane B drives OL1. This needs the BT458 command register bits CR1:0 set (overlay display enable), which `cg6_reset` does.

**Other cursor facts.**

* Maximum size 32x32 (`FBIOGCURMAX`). Larger shapes return EINVAL.
* `THC_HCMISC_CURSOR_RES` (0x40, "cursor resolution") exists but no driver uses it.

---

## 6. Vertical retrace interrupt

### 6.1 HCMISC register (THC+0x818)

Sources: LTHC:25-55, 195-207; STHC:32-62.

| Bits | Field | Notes |
|---|---|---|
| 31:20 | unused | |
| 19:16 | REV | `THC_HCMISC_REV_SHIFT 16`, mask 15. The debug print calls it "TEC rev". |
| 15:13 | unused | |
| 12 | `THC_HCMISC_RESET` | 0x1000 |
| 11 | unused | |
| 10 | `THC_HCMISC_VIDEO` | 0x0400. 1 = display, 0 = blank (`L_THC_HCMISC_VID_BLANK` / `_DISPLAY`). |
| 9 | `THC_HCMISC_SYNC` | 0x0200 |
| 8 | `THC_HCMISC_VSYNC` | 0x0100 |
| 7 | `THC_HCMISC_SYNCEN` | 0x0080 ("enable/disable sync") |
| 6 | `THC_HCMISC_CURSOR_RES` | 0x0040 |
| 5:4 | intr field | `THC_HCMISC_INTEN` 0x0020, `THC_HCMISC_INT` 0x0010. Enum `L_THC_HCMISC_INTR_IGNORE` = 0, `_CLEAR` = 1, `_SET` = 2. |
| 3:0 | cycles | "cycles before xfer" |

Two composite values: `THC_HCMISC_INIT` = 0x009f and `THC_HCMISC_CLEAR_VBLANK_IRQ` = 0x008f.

Interrupt macros (LTHC:47-55):

* `thc_int_enable`: `hcmisc |= INTEN`.
* `thc_int_disable`: `hcmisc = (hcmisc & ~INTEN) | INT`. So **writing 1 to INT (0x10) clears the pending vblank**.
* `thc_int_pending`: `hcmisc & INT`. INT reads 1 when a vblank has occurred.

Caveat: `thc_int_enable` is a read-modify-write. If INT is pending it reads back as 1 and is written back as 1, which presumably clears it.

### 6.2 P4 driver (P4:216-241)

It uses local defines `TEC_EN_VBLANK_IRQ 0x20` and `TEC_HCMISC_IRQBIT 0x10`.

* **Enable:** `hcmisc = (hcmisc & ~THC_HCMISC_RESET) | 0x20; setintrenable(1)`.
* **Disable:** `setintrenable(0); spl4; hcmisc = (hcmisc & ~(RESET | 0x20)) | 0x10`.
* `setintrenable` on sun4 sets or clears `IR_ENA_VID8` (0x10) in the sun4 interrupt register (`SunOS-4.1.4/sys/sparc/sparc_subr.s:573-579`, `sun4/intreg.h:28`). So **the P4 cg6 interrupts at SPARC level 8**: locore `level8: IOINTR(4)` "normally used by video retrace" (`sun4/locore.s:2109-2113`). This is why the config says `priority 4` and Solaris says `interrupts=8`.
* `cgsixpoll` assumes the interrupt is the cg6's whenever an update is pending. The check of `*p4reg & P4_REG_INT` is under `#ifdef LATER` and `p4reg` is never set (P4:1035-1059).
  * Note: the generic P4 register bits (`P4_REG_INT 0x04`, `INTEN 0x02`, `VIDEO 0x20`, `SYNC 0x10` …, P4REG:29-38) would collide with the FHC TESTY/TESTX bits. **cg6 does not use the generic P4 control bits.** Video and interrupts go through the THC.
* The interrupt routine loads the colormaps, then disables the interrupt (P4:1061-1121).

### 6.3 SBus driver (SB:366-373, 1135-1245)

* Uses the `thc_int_*` macros. The interrupt level comes from the PROM (`devi->devi_intr[0].int_pri`) and the handler is installed with `addintr(..., cg6_poll, ...)` (SB:671-675).
* `cg6_poll`: for each unit, if `thc_int_pending`:
  * if a cmap update is pending or `vrtflag` is set, call `cg6_intr`;
  * otherwise call `cg6_int_disable` (clear and disable).
* `cg6_intr`:
  1. if `CG6VRTCTR` is set, increment `*vrtpage` (or drop the flag if `vrtmaps == 0`);
  2. if `CG6VRTIOCTL` is set, clear it and `wakeup` the `FBIOVERTICAL` sleeper;
  3. load the cursor and main colormaps;
  4. `cg6_int_disable` (acknowledge);
  5. `cg6_int_enable` again if `vrtflag` is still set, which gives a continuous retrace counter.

### 6.4 Solaris (SOL:421-440, 1712-1812)

* `cg6_int_enable`: `thc_int_enable`, plus `setintrenable(1)` if this is a P4 card (`p4reg != 0`).
* `cg6_int_disable_intr`: `setintrenable(0)` if P4, then `thc_int_disable`.
* `cg6_int_disable`: takes the interlock, sets `intr_flag = 1`, then disables.
* The handler claims the interrupt if INT is pending, **or** if `intr_flag` is set (a race where non-interrupt code cleared INT just before the handler ran). Otherwise it returns `DDI_INTR_UNCLAIMED`. The rest is the same as SB.

### 6.5 User-visible VRT features

* `FBIOVERTICAL` sleeps until the next vblank (SB:994-1006, SOL:1486-1493).
* The VRT page is a shared counter incremented on every vblank. Mapping it (offset `VRT_OFFSET` / `CG6_VADDR_VRT`, length exactly 1 page) turns on continuous interrupts (SB:1653-1665, SOL:2205-2223). The last unmap turns them off (SB:2194-2197).
* The P4 driver has neither feature.

---

## 7. Video enable/blank and sync

* **P4** `cg6_videnable` (P4:1281-1293) writes `hcmisc` with absolute values: `0x48f` for on (VIDEO | SYNCEN | cycles = 0xF) and `0x8f` for off (SYNCEN | cycles = 0xF).
  * It also calls `setvideoenable()`. On sun4 that toggles `ENA_VIDEO` in the system enable register (sparc_subr.s:293-302), and the comment says "does this do anything ?".
  * `FBIOGVIDEO` tests `hcmisc & 0x400` (P4:907-912).
  * `FBIOGPIXRECT` also enables video (P4:886-889).
* **SBus and Solaris:** `thc_set_video` does a read-modify-write of bit 0x400 (LTHC:39-45). Used by `FBIOSVIDEO` and `FBIOGVIDEO` (SB:962-971, SOL:1439-1464).
* **Sync** (Solaris only): `cg6_set_sync` does a read-modify-write of `THC_HCMISC_SYNCEN` (0x80) (SOL:415-418). It is used for power management:
  * power on: sync on, then video on;
  * power off: video off, then sync off (SOL:1019-1029).
* Solaris detach blanks video unless the PROM mapped the fb, i.e. unless this is the console (SOL:961-962).
* Solaris saves and restores the video state across suspend/resume (SOL:611, 912).

---

## 8. Context switching (the "lego segment driver")

### 8.1 Context save area

The layout is the same in all three drivers: P4:1315-1337, SB:1522-1549, SOL:261-289. SB and SOL put `link`, `seg_list`/`pvt`, `pid` and `flag` in front of it.

```
tec { u_int mv, clip, vdc; u_int data[64][2]; }
fbc { u_int status, clipcheck; struct l_fbc_misc misc;
      u_int x0,y0,x1,y1,x2,y2,x3,y3; rasteroffx,rasteroffy; autoincx,autoincy;
      clipminx,clipminy,clipmaxx,clipmaxy; fcolor,bcolor;
      struct l_fbc_rasterop rasterop; planemask,pixelmask;
      union l_fbc_pattalign pattalign; pattern0..pattern7; }
```

These registers are **not** saved: Z0–Z3, COLOR0–3, FONT, and the indexed/relative vertex aliases. The comment is "many registers in the tec and fbc do not need to be saved/restored".

### 8.2 Save sequence: `cg6_cntxsave` (P4:2157-2236, SB:2720-2803, SOL:2554-2634)

1. Wait for `!(fbc->l_fbc_status & L_FBC_BUSY)`:
   * P4: spin 100000 iterations, return 0 on timeout;
   * SB/SOL: `CDELAY(..., CG6_FBC_WAIT = 500000)` µs, about 0.5 s; SB prints "cgsix: cntxsave: fbc stayed busy".
2. Read the FBC registers in this order: status, clipcheck, misc, x0, y0, x1, y1, x2, y2, x3, y3, rasteroffx, rasteroffy, autoincx, autoincy, clipminx, clipminy, clipmaxx, clipmaxy, fcolor, bcolor, rasterop, planemask, pixelmask, pattalign, pattern0..7.
3. Read TEC mv, clip, vdc.
4. **TEC data registers (36 bits internally):**
   * write `tec->l_tec_vdc = 0x8000` (`L_TEC_VDC_INTRNL0`, i.e. VDC type = 4 in bits 15:13), then read `l_tec_data00..63` (TEC+0x100..0x1FC) into `data[i][0]`;
   * write `vdc = 0xa000` (`L_TEC_VDC_INTRNL1`, type 5), then read the 64 registers again into `data[i][1]`.
   
   The comment explains: "internally, they are 36 bits. what we see in the register file is a 32-bit window onto the underlying data register. changing the data-type in the VDC gets us either of two parts of the data register. the internal format is opaque to us." The redefinition comes with the comment "please don't mess with these defines" (SOL:2543-2552).
   
   Header enum: `L_TEC_VDC_INT = 0, FIXED = 1, FLOAT = 2, INTRNL0 = 4, INTRNL1 = 5`. VDC fields: type at bits 15:13, mul at bit 12, k (2D/3D) at bit 8, index at bits 5:0 (LTEC:415-440, STEC:429).

### 8.3 Restore sequence: `cg6_cntxrestore`

1. Wait for idle.
2. `vdc = 0x8000`, write data00..63 ← `[i][0]`.
3. `vdc = 0xa000`, write data00..63 ← `[i][1]`.
4. TEC mv, clip, then vdc (the saved value).
5. FBC x0..y3, rasteroffx/y, autoincx/y, clipmin/max.
6. fcolor, bcolor, rasterop, planemask, pixelmask, pattalign, pattern0..7.
7. clipcheck, then misc.
8. **status last.** In the hardware, a STATUS write with bit 31 set means `L_FBC_ACC_CLEAR` (LFBC:437).

### 8.4 Policy

**P4** (P4:1402-1515, 2033-2109):

* `MAP_SHARED` mappings that cover FBC/TEC share one global `shared_context`.
* `MAP_PRIVATE` mappings get their own context.
* On a fault for a segment whose context is not current:
  1. unload the old segment's translations;
  2. save the hardware into the old context;
  3. restore from the new one;
  4. validate.
* Only one context's mappings are valid at a time.

**SB** (SB:1605-1775, 1963-2013, 2542-2671):

* Each segment is classified as SEG_FBC (FBC page), SEG_TEC (TEC page), SEG_FB or SEG_CMAP.
* Segments from the same PID are grouped into one context while the types do not repeat (`ctx_seg_insert`).
* A switch unloads **all** segments of the old context.
* Save/restore happens only if the context includes FBC or TEC.
* Under MP the fault runs at `splvm` plus `xc_attention`.

**SOL** (SOL:2126-2541):

* Uses `ddi_mapdev` / `ddi_mapdev_intercept` / `ddi_mapdev_nointercept`.
* `CG6MAP_FBCTEC` = 0x08, `CG6MAP_FB` = 0x10.
* `cg6map_access` does the following:
  1. intercept all mappings of the current context;
  2. save the registers;
  3. **idle-wait again** ("Idle the chips");
  4. restore if the new context includes FBCTEC.
* Gratuitous `MAP_PRIVATE` mappings of non-context regions are turned into `MAP_SHARED` (SOL:2299-2309).
* Suspend: wait up to 2 s twice for FBC idle ("FBC still busy" warning), save VRAM beyond the visible area, save the context (SOL:908-950).
* Resume:
  1. `cg6_reset`;
  2. restore video state and VRAM;
  3. `cntxrestore`;
  4. cursor position and shape;
  5. full cmap reload via interrupt (SOL:602-633).

### 8.5 Lock pages ("Window Grabber")

Ioctls: `GRABPAGEALLOC`, `GRABPAGEFREE`, `GRABATTACH`, `GRABLOCKINFO` (P4:915-922, SB:973-980).

* There are `NLOCKS` = 16 locks.
* `GRABPAGEALLOC` returns an mmap offset (§1.3).
* A lock is mapped twice by each client: a "lock" mapping and an "unlock" mapping.
* Lock = write 1 to the lock page. Unlock = write 0 to the unlock page.
* On contention:
  * the other process sleeps;
  * the owner's unlock mapping is invalidated so that the release faults;
  * the owner then gets a "trash page" mapping;
  * the sleeper is woken.
* Timeout: `LOCKTIME` = 5 s on P4 (P4:1361), 3 s on SB (SB:1566). It is set only when the *creator* sleeps.
* `GRABLOCKINFO` returns 0, meaning only two clients. `GRABATTACH` returns EINVAL.
* 4.1.4 SBus fix for bug 1111182 ("system hangs when running DGA on gx on sun4"):
  * the timeout routine no longer touches the HAT; it just sets `*lp->page = 0` and wakes the sleeper;
  * the lock fault runs inside `xc_attention` / `xc_dismissed` (SB:5-12, 2294-2328, 2579-2589).
* Solaris cgsix has no GRAB* ioctls. `uts/common/io/winlockio.c:12-31` keeps "Compatibility with cgsix device driver lockpage ioctls". Its `GRABLOCKINFO` returns 1 (multiple clients). The protocol is the same (winlockio.c:63-97, default `LOCKTIME` 3 s at :164).

---

## 9. Idle/busy polling and hardware-bug comments

* **Busy bit.** Every wait polls the FBC STATUS register (FBC+0x010) for **`L_FBC_BUSY = 0x10000000`** (LFBC:442, SFBC:444). Examples: `cg6_waitidle` (LVAR:66-67) and all of the waits listed above.
* **Other STATUS bits** (LFBC:437-462):

  | Bit(s) | Name |
  |---|---|
  | 0x80000000 | `ACC_CLEAR` on write; `DRAW_EXCEPTION` / `BLIT_EXCEPTION` on read |
  | 0x40000000 | `TEC_EXCEPTION` |
  | 0x20000000 | `FULL` |
  | 0x02000000 | `UNSUPPORTED_ATTR` |
  | 0x01000000 | `HRMONO` |
  | 0x00200000 | `ACC_OVERFLOW` |
  | 0x00100000 | `ACC_PICK` |
  | 0x40000 / 0x20000 / 0x10000 | `TEC_HIDDEN` / `INTERSECT` / `VISIBLE` |
  | 0x8000 / 0x4000 | `BLIT_HARDWARE` / `SOFTWARE` |
  | 0x2000–0x100 | blit source/destination hidden/intersect/visible |
  | 0x10 / 0x8 / 0x4 / 0x2 / 0x1 | `DRAW_HARDWARE` / `SOFTWARE` / `HIDDEN` / `INTERSECT` / `VISIBLE` |

* **DRAWSTATUS polling.** `cg6_draw_done` re-reads DRAWSTATUS while it is negative **and** has FULL set (LVAR:81-84).
* **Read-activated registers.** savefbc comment: "Have to do individual fields because some registers can not be read (eg. read activated)" (P4:1238-1242). Reading DRAWSTATUS or BLITSTATUS triggers an operation, so a context save must not block-copy the register file.
* **Hardware-bug and quirk comments:**
  * bus timeouts if the fb or registers are accessed while the FBC is busy (P4:270-275, 1250-1253);
  * "XXX cursor turd avoidance" (SB:407);
  * the LSC rev 5 DFB bug (§2.4);
  * FBC0/FBC1 destination-cache disable and FBC0 FROP disable (§2.4);
  * "can set this [clipcheck] before idle in FBC1" (LVAR:116);
  * MP DAC access race (§4);
  * Solaris "TODO catch stray interrupts?" (SOL:1737).

---

## 10. Ioctls, FB types and emulation

### 10.1 FB type numbers (FBIO:309-330, same in SFBIO)

* `FBTYPE_SUNFAST_COLOR` = **12**, "accelerated 8bit", the real cg6 type.
* `FBTYPE_SUN4COLOR` = 8 (cg4).
* `FBTYPE_SUN3COLOR` = 6 (cg3).
* `FBTYPE_SUN2BW` = 2.
* `CGSIXMAJOR` = 67 (`sun4/autoconf.c:1211,1253`; `sun/conf.c:1186`).
* Boot-PROM quirk: a VME accelerated 8-bit FB (the VX) is also reported as `SUNFAST_COLOR`. autoconf works around this with `fb_type == 12 && console color && v_fbaddr == 0` → VX (`sun4/autoconf.c:1285-1294`).

### 10.2 Per-driver type reporting

**P4** (P4:185-202):

* `FBIOGATTR`: `real_type` = SUNFAST_COLOR, `fbtype` = {SUNFAST_COLOR, h, w, 8, 256, size}, default `emu_type` = SUN4COLOR, `emu_types` = {SUNFAST_COLOR, SUN4COLOR, -1, -1}.
* `FBIOGTYPE` returns SUN4COLOR by default (`emu_type`), or SUNFAST_COLOR (P4:834-860).
* `fb_size` = `ctob(2*pages1 + pages8)`, which is cg4-like.
* `FBIOSATTR` supports `FB_ATTR_DEVSPECIFIC` "set owner": `dev_specific[FB_ATTR_CG6_SETOWNER_CMD = 0] == 1`, PID in `[FB_ATTR_CG6_SETOWNER_PID = 1]` (P4:769-812, LVAR:24-26).

**SB** (SB:326-336, 913-935):

* `emu_types` = {SUNFAST_COLOR, SUN3COLOR, SUN4COLOR, -1}.
* `FBIOGATTR` returns the SUNFAST_COLOR fbtype.
* **`FBIOGTYPE` always returns SUN4COLOR.**
* `fb_size` = `CG6MAPSIZE + fb bytes`, or `CG6MAPSIZE + 8 MiB`.
* There is no `FBIOSATTR`.

**SOL** (SOL:383-392, 1359-1438):

* `FBIOSATTR` can set the emulation to SUN3COLOR, SUN4COLOR, SUN2BW or SUNFAST_COLOR.
* `FBIOGATTR` reports `fb_type` = the current emulation.
* `FBIOGTYPE` always returns SUN4COLOR, "to support older software which was staticly-linked before cg6 was invented".
* `VIS_GETIDENTIFIER` returns "SUNWcg6" (SOL:170, 1210-1217).

### 10.3 Ioctl list

`F` is 'F'. Solaris spells them as `FIOC|n` = ('F'<<8)|n.

| n | Ioctl | Supported by |
|---|---|---|
| 0 | GTYPE | P4, SB, SOL |
| 1 | GPIXRECT | P4, SB (kernel pixrect) |
| 3 / 4 | PUTCMAP / GETCMAP | P4, SB, SOL. Index group must be 0 or `PIXPG_8BIT_COLOR`. |
| 5 / 6 | SATTR / GATTR | see §10.2 |
| 7 / 8 | SVIDEO / GVIDEO | P4, SB, SOL |
| 9 | VERTICAL | SB, SOL |
| 10 / 11 / 12 / 29 | GRABPAGEALLOC / FREE / ATTACH / LOCKINFO | P4, SB |
| 24 / 25 | SCURSOR / GCURSOR | P4, SB, SOL |
| 26 / 27 | SCURPOS / GCURPOS | P4, SB, SOL |
| 28 | GCURMAX | P4, SB, SOL |
| 38 | `FBIOVRTOFFSET` | SB, SOL |
| 39 | `FBIOGXINFO` → `struct cg6_info` | SB, SOL |
| 40 | `FBIOMONINFO` → `struct mon_info` | SB, SOL |

Debug-only ioctls in SB:1115-1125: `_IOW(F,255,int)` (debug level) and `_IO(F,254)` (dump locks).

`struct cg6_info` (FBIO:244-252): `u_short accessible_width, accessible_height, line_bytes, hdb_capable, vmsize; u_char boardrev, slot; u_long pad1`. `pad1` is set to `CG6_VADDR_COLOR + CG6_FB_SZ` under DEBUG (SB:596-599).

`struct mon_info` (FBIO:259-272): `u_long mon_type, pixfreq, hfreq, vfreq, vsync, hsync; u_short hfporch, hbporch, vfporch, vbporch`.

---

## 11. Differences between versions

**SunOS 4.1.3 → 4.1.4, P4 driver (`sundev/cgsix.c`).** Only the sccsid changed. `cg6reg.h` gained sun4m in the ROM-at-0 `#if`.

**SunOS 4.1.3 → 4.1.4, SBus driver.**

* Bug 1111182 fix (§8.5).
* MP colormap unmapping moved from `cg6_intr` to `putcolormap`/`FBIOPUTCMAP`, plus the `cmap_sleeping` handshake.
* `KMEM_NOSLEEP` → `KMEM_SLEEP`.
* Debug ioctls added.
* Lock-fault logic rewritten.

No register-level changes.

**SunOS SBus → Solaris 2.5.**

* VRT offset moved from 0x70116000 to 0x78006000.
* The rev-5 kludge applies only on chiprev 5; SunOS forces `MAP_PRIVATE` always.
* Lock pages moved to winlock.
* Added `emulation` property support, DDI suspend/resume/power, sync control, PROM cmap restore on close.
* `vfreq` default changed from 65690 to 66.
* A single binary probes the P4 ID register too.

---

## 12. Relation to the 1988 FBC/TEC manuals

These offsets come from the headers the drivers include. Cross-check them against the manual.

* **FBC** (LFBC:142-417):

  | Offset | Register |
  |---|---|
  | 0x004 | MISC |
  | 0x008 | CLIPCHECK |
  | 0x010 | STATUS |
  | 0x014 | DRAWSTATUS |
  | 0x018 | BLITSTATUS |
  | 0x01C | FONT |
  | 0x080–0x0BC | X/Y/Z/COLOR 0–3 |
  | 0x0C0 / 0x0C4 | RASTEROFFX / Y |
  | 0x0D0 / 0x0D4 | AUTOINCX / Y |
  | 0x0E0 / 0x0E4 | CLIPMINX / Y |
  | 0x0F0 / 0x0F4 | CLIPMAXX / Y |
  | 0x100 | FCOLOR |
  | 0x104 | BCOLOR |
  | 0x108 | RASTEROP |
  | 0x10C | PLANEMASK |
  | 0x110 | PIXELMASK |
  | 0x11C | PATTALIGN |
  | 0x120–0x13C | PATTERN0–7 |
  | 0x800–0x93C | indexed point/line/tri/quad/rect abs/rel/colour registers |

  The 0x93C end is slightly beyond the "0x918" end quoted in the task: IRECTCOLR..A are at 0x930–0x93C (LFBC:414-417).
* **FBC+0x000** is unnamed in the struct but read by `fbc_rev0()` as the config/REV word (§2.1). This is a possible extension to the manual.
* **TEC** at FBC+0x1000 (LTEC:15-98, 483-514):

  | Offset | Register |
  |---|---|
  | 0x000 | MV (matrix) |
  | 0x004 | CLIP(CHECK) |
  | 0x008 | VDC |
  | 0x010–0x01C | COMMAND1–4 |
  | 0x100–0x1FC | DATA00–63 |
  | 0x800+ | indexed point/line/… X/Y/Z/W |

* **Extension: TEC data registers.** They are 36 bits wide, and the two halves are accessed through VDC type 4/5 (`INTRNL0`/`INTRNL1`, values 0x8000/0xa000) (§8.2). Check whether the manual documents this.
* **FHC/THC.** The FHC config register at 0x300000 is also the P4 ID register (§1.2, §2.1). The THC registers sit at +0x800 inside the THC page, the cursor at +0x8FC/+0x900/+0x980, and the vblank INT bit is write-1-to-clear (§6.1). There are no FHC/THC manuals among the FBC/TEC ones, so the drivers and headers are the primary source.

---

## 13. Open questions and uncertainties

1. **FHC CPU field.** Why do all drivers write `FHC_CONFIG_CPU_68020` (0x200), even on SPARC hosts and on SBus? Is the CPU field about bus protocol or byte order rather than the processor? Is SPARC = 0 ever correct?
2. **Is FHC config really the P4 ID word on SBus boards?** Is FBID (bits 31:24) = 0x6x there too, and does the low nibble encode the resolution? The P4 res[] table (P4:390-399) contradicts `p4reg.h`, and nothing reads FBID on SBus.
3. **FBC+0x000.** Does it really mirror FHC config/REV (`fbc_rev0` reads byte 1)? Or is it a separate FBC-internal ID register with the same layout?
4. **THC REV (hcmisc 19:16)** is called "TEC rev" in a debug print. Which chip's revision is it, THC or TEC?
5. **THC timing units** (16-pixel horizontal units, 0- or 1-based counters) and the `hchsdvs`/`hcr` semantics are inferred, not stated. `pixfreq` and `vfreq` default units are inconsistent (929405 vs 92.94 MHz; 65690 vs 66).
6. **P4 attach writes 0x43434343 to the DAC palette port** (`cmap->cmap`) right after the command register. Is this a bug or an intentional dummy write? The DAC command value also differs: 0x43 (P4) vs 0x73 (`cg6_init`) vs the RMW `|= 0x03` (`cg6_reset`).
7. **`THC_HCMISC_CLEAR_VBLANK_IRQ` = 0x8f** does not include the INT bit (0x10), despite its name. Only `thc_int_disable` (`|= 0x10`) actually acknowledges. Should INT be read as write-1-to-clear, with the 2-bit "intr" field meaning 1 = clear and 2 = set/enable?
8. **DHC (0x240000), ALT (0x280000), UART.** Their contents are unknown. The PMC "frame buffer pm reg" at ALT+8 (0x280008) suggests ALT holds board-control registers on some variants.
9. **VRAM size detection** relies entirely on the PROM `vmsize`. The driver treats any value > 1 as 8 MiB mappable. What is the real decode on 2/4 MiB boards (GX+ / Turbo GX+)?
10. **`boardrev` bit meanings** (`BRDRV_*`) are defined but unused. Which values do real GX, GX+, Turbo GX and Turbo GX+ PROMs report?
11. **Rev numbering.** Solaris says rev 5 = "LSC rev 2 (buggy)" and rev 6 = "LSC rev 3". SunOS says just "rev 5 : LSC". Revs 2–4 never get `DST_DISABLE`. Revs ≥ 5 have their config left as the PROM set it, so the LSC config values are not known from the drivers.
12. **Writing `l_fbc_status` with the saved value on restore.** What does a STATUS write do apart from bit 31 `ACC_CLEAR`?
13. **`cg6_restore_prom_cmap` writes `addr = 0` without the `<< 24` shift.** That is harmless only because the index is 0.
