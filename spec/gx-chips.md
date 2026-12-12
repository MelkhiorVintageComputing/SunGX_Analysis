# GX chips, boards and data sheets

Which parts are on which GX (cg6) board, how we know, and which data sheets we
have. Checked 2026-12-12.

Evidence: **photo** = we read the marking in a board photo; **doc** = Sun or LSI
document; **PROM** = boot PROM code; **page** = a web page says so; **listing** =
a seller says so (weak). Links are numbered at the end.

## 1. Graphics chips

| Part | What it is | Found on | Evidence | Data sheet |
|---|---|---|---|---|
| FBC + TEC pair | Original two-chip GX, two large ceramic PGAs. Markings not legible; one carries a label "100-2074-01" | 501-1481, 501-1645 (double-width SBus) | photo [1] | Sun FBC and TEC manuals, 1988: **have** (incomplete scans) |
| LSI **L1A4841**, Sun 100-2158-02, "SIF" | Companion of the pair; presumably the SBus interface **[inferred]** | 501-1481, 501-1645 | photo [1] | **missing** |
| LSI **L1B5837**, "SunGX" | Single-chip GX, i.e. Sun's "LSC" | 501-1996, SPARCstation IPX | photo, page [2][20] | None under this number; L64845 is the close equivalent |
| LSI **L1A6688**, "SunGX" | Single-chip GX, by its branding | **No board confirmed** | listing [3] | None under this number; as above |
| AT&T **1134A2**, "SunGX" | Second source of the single-chip GX | 501-1672, SPARCstation IPX and LX | photo [1][4][19] | **missing**; L64845 probably applies |
| LSI **L64845** "SGX" | LSI's own catalogue version of the single-chip GX | LSI's SGX card kit | doc | LSI M14015, 1992, with board schematics: **have** (two scans) |
| LSI **L1A7625** = Sun **STP3010PGA** | TurboGX "TGX" chip, 223-pin ceramic PGA | 501-2325, 501-2253 | photo [5][6]; one chip carries both numbers | STP3010, 1997: **have** (pins and electrical only) |
| LSI **L1A9765** | TGX chip in plastic BGA; same logic and speed [7] | 501-2922; presumably 501-2955 **[inferred]** | photo [5], page [7][8] | None for the BGA pinout. STP3010 covers the function |

Notes:

* The L64845 is the best substitute for an L1B5837 or L1A6688 data sheet. It
  has the same 223-pin package, oscillators (92.9405 and 105.561 MHz), VRAM and
  DAC as the 501-1996. LSI's schematics are numbered 502-1672-01 and dated May
  1991 [L64845 app. A], which matches Sun's 501-1672 GX: LSI's card is almost
  certainly Sun's design. That the chips are the same silicon is **[inferred]**.
* The SPARCstation IPX was fitted with either maker's chip. One machine has an
  LSI "L1B5837 FS DBA", date code 9306 [20]; another has an AT&T 1134A2, date
  code 9314 [19]. The packages look quite different (ceramic against a green
  circuit-board substrate) but fill the same position, so the two parts are
  interchangeable there. The AT&T chip is newer than the 1991 parts around it
  and may be a replacement **[inferred]**. A third IPX photo shows an LSI chip
  whose number is too small to read [9].
* The L1A6688 listing has the same "FS DBA SunGX" marking as the L1B5837, so it
  is probably another version of that chip **[inferred]**.
* "LSC" is the name on Sun's GXplus board drawing [10]. A parts list calls a
  board "LEGOSC" [11], and LSI's manual cites a Sun "Single Chip GX Reference
  Card", so LSC probably means "Lego Single Chip" **[inferred]**. LEGO was the cg6's
  project name, "Low End Graphics Option" [23].

## 2. Boards

| Board | Sun part | Graphics chip | FHC REV | DAC | Clock | VRAM |
|---|---|---|---|---|---|---|
| P4 GX | 501-1374, -1532; -1505 with Sun-3/80 backpanel | FBC + TEC [22] | 1 on one board [12] | "RAMDAC", type not given | ? | 1 MB |
| GX, double-width SBus | 501-1481 | pair + L1A4841 | 1 [7] | AMD second source, ends in "-110JC" | 92.9405 MHz oscillator | 1 MB |
| GX, double-width SBus | 501-1645 | pair + L1A4841 | 2 [7] | Bt458LPJ110 | 92.9405 MHz | 1 MB |
| SPARCstation IPX | on board | L1B5837 [20] or AT&T 1134A2 [19] | 6 [13] | Brooktree, number not legible | 92.9405 and 105.561 MHz | 8 × TC528126AJ-10 [19], 1 MB |
| GX | 501-1672 | AT&T 1134A2 | 8 [7] | Bt458LPJ135 | two oscillators | 1 MB |
| GX | 501-1996 | L1B5837 | ? | Bt458LPJ135 | 92.9405 and 105.561 MHz | 8 × M5M482128AJ, 1 MB |
| GXplus | 501-1717, -2018, -2039 | "LSC" [10] | 6 on one board [7] | ? | 92.94 (×2), 105.5, 117 MHz | 4 MB |
| SPARCstation LX | on board | AT&T 1134A2 | ? | Bt467KG230 | ICS1562M | 1 MB, 2 with VSIMM |
| TurboGX | 501-2325 | L1A7625 / STP3010PGA | 11 [12] | Bt458LPJ135 | ICS1562M or AM-001 | 8 × 128K×8, 1 MB |
| TurboGX, later | 501-2922 | L1A9765 | 11 (same PROM [7]) | Bt458LPJ135 | ICS1562AM-001 | 8 × HM538123BJ, 1 MB |
| TurboGX+ | 501-2253 | L1A7625 | 11 [12] | Bt467KG220 or KG230 | ICS1562AM-001 | 4 MB |
| TurboGX+, later | 501-2955 | "TGX ASIC" | 11 (same PROM [7]) | Bt467 in a new package [7][10] | ? | 4 MB |

So **REV 1 and 2 are the chip pair, 5 to 8 the single-chip SunGX, and 11 the
TGX**. REV 7 has not been seen on a named board.

**P4 GX.** No photo found (searched 2026-12-12), only Sun's drawing [22]. It
shows separate FBC and TEC chips, an FCode PROM, the RAMDAC, two columns of
memory chips and a 13W3 connector, but no chip like the L1A4841. Sun lists it
for the Sun-3/60, 3/80 and 3/4xx, and for the Sun-4/1xx, 4/3xx and 4/4xx.

| Jumper | Default | Sun's description |
|---|---|---|
| J100 | out | Monitor ID |
| J500 | 1-2 in | "V.Y. CLK memory control" |
| J501 | out | "OSC 2 CLK" |
| J900 | 2-3 in | 1152×900 (on 270-1532 boards) |

Video is 1152×900, 61.8 kHz, 66 Hz. Current at 5 V is 3.5 A for the 501-1374
and 4.9 A for the 501-1505 and 501-1532. The 3/60, 4/100 and 4/300 need boot
PROM 3.0 or later.

Sun's TurboGX manual gives a clock rate of 30 MHz for the TurboGX and 46 MHz
for the TurboGX+ [14]; the GX runs at 23.24 MHz [L64845:B-4].

## 3. Supporting chips

| Part | Function | Data sheet |
|---|---|---|
| Brooktree Bt458 (LPJ110, LPJ135) | RAMDAC, 110 or 135 MHz | **have** |
| Brooktree Bt467 (KG220, KG230) | RAMDAC, 220 or 230 MHz | **have** |
| AMD RAMDAC "…-110JC" | Bt458 second source (501-1481) | **missing**; exact number not legible |
| ICS1562M, ICS1562AM-001 | Pixel-clock synthesizer (TurboGX, TurboGX+, LX) | **have** the successor, `ICS1562B.pdf` [15]; ICS calls it backward compatible |
| Hitachi HM538123BJ | 128K×8 VRAM (TurboGX 501-2922) | **have**, `HM538123B.pdf` [16] |
| Toshiba TC528128BJ | 128K×8 VRAM (TurboGX 501-2325) | **have**, `TC528128B.pdf` [17] |
| Toshiba TC528126AJ-10 | 128K×8 VRAM, 100 ns (SPARCstation IPX) | **have** the B version, `TC528126B.pdf` [21] |
| Mitsubishi M5M482128AJ | 128K×8 VRAM (GX 501-1996, TurboGX 501-2325) | **missing**; not found. The two above are the same size and organisation |
| Samsung KM428C256 (reading uncertain) | 256K×8 VRAM (TurboGX+) | **have**, `KM428C256.pdf` [18] |
| Motorola MC10H116 | Turns the chip's DOTCLK into the Bt458's differential clock (GX) [L64845 fig. A.4]; also on the IPX [20] | standard logic |
| Motorola MC10H350 | ECL-to-TTL translator (TurboGX), presumably for the synthesizer's clock | standard logic |
| AMD Am27C256 or equivalent | 32 KB FCode PROM | standard part |

The TurboGX+ photo is described in `work/notes/tgxplus.md`.

## 4. Documents still wanted

1. **Sun "Single Chip GX Reference Card".** LSI's manual says it lists the
   contents of the FHC and THC registers. It would probably define STRAP, the
   new timing registers and the test window: our largest remaining gaps.
2. A complete FBC manual (chapter 4 is missing from our scan).
3. A board photo showing an L1A6688, and any photo of a P4 GX.
4. L1A4841 (SIF) and AT&T 1134A2 documentation.
5. GXplus Installation Guide, Sun 800-5940-10.

Web searches on 2026-12-12 found no copy of item 1 or 5.

## Sources

1. Frame Buffer FAQ board scans: http://www.sunhelp.org/faq/images/501-1481.jpg
   (also `501-1645`, `501-1672`, `501-2325`, `501-2922`)
2. https://www.zx.net.nz/computers/sun/cards/sbus/gx/
3. https://www.ebay.com/itm/275844261078 (L1A6688, "SunGX")
4. http://www.obsolyte.com/sun_lx/ (motherboard scan)
5. https://www.zx.net.nz/computers/sun/cards/sbus/tgx/ (three boards)
6. https://github.com/mdehling/tgx-plus-vesa-mod;
   http://www.hyperstation.de/SBus-Framebuffer/SUN_TurboGX__/sun_turbogx__.html
7. http://www.sunhelp.org/faq/FrameBuffer.html
8. http://www.sunhelp.org/pipermail/sunhelp/2002-November/017863.html
   (read through the Internet Archive)
9. http://www.obsolyte.com/sun_ipx/
10. Sun Field Engineer Handbook, graphics pages (September 2000):
    https://www.artisantg.com/info/Sun_Graphics_Datasheet.pdf
11. https://zx.net.nz/mirror/sunstuff.org/hardware/partnumbers/all_no_links.html
    (501-8072)
12. NetBSD cgsix(4), boot messages: https://man.netbsd.org/sparc/cgsix.4
13. http://www.chiark.greenend.org.uk/~pmaydell/misc/cgsixdata.txt (IPX PROM)
14. Sun 801-5399-10, TurboGX/TurboGXplus Hardware Installation Guide:
    https://www.filibeto.org/sun/lib/hardware/graphics/801-5399-10.pdf
15. https://www.renesas.com/en/document/dst/1562b-datasheet
16. Hitachi Graphic Memory Data Book, 1994, PDF pages 181–222
17. Toshiba SDRAM/VRAM/RDRAM data book, 1994, PDF pages 131–188
18. Samsung Video RAM data book, 1994, PDF pages 110–150
19. `Inputs/photos/ipx_sungx.jpg`, SPARCstation IPX, photo supplied by the repository
    owner
20. `Inputs/photos/ipx2_sungx.jpg`, a second SPARCstation IPX, same source
21. Toshiba 1M DRAM / 1M VRAM data book, 1991, PDF pages 836–873
22. Sun System Handbook, CG6 Color Frame Buffer:
    https://www.sun3arc.org/FEH/Graphics/cg6.phtml and
    https://archives.retrobridge.org/sun/system-handbook/3.4/Systems/Sun4/GRAPH_CG6_Clr_Frm_Bffr.html
23. http://www.sunhelp.org/faq/FrameBufferHistory.html

16 to 18 and 21 are extracts from scans on bitsavers.org (`components/`). Copies of 10,
13, 14 and 15 are also in `Inputs/doc/`.

LX PROM: https://github.com/mdehling/sslx-vesa-mod
