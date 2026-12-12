# TurboGX+ (501-2253): board photo and PROM analysis

Source: https://github.com/mdehling/tgx-plus-vesa-mod (Malte Dehling), read 2026-12-12.
Files used: `img/tgx+-mod.jpg`, `sun-tgx+.bin` (original 32 KiB PROM dump),
`sun-tgx+.fth` (detokenized source), `sun-tgx+-vesa.fth` (modified version).
Not copied into this repository.

Reliability: Sun's PROM ("@(#)TurboGX 2.0", copyright 1991), tokenized with
headers, so most word names are Sun's. Comments in the .fth are Dehling's. The
FCode rebuilt from the source differs from the PROM dump in 13 of 9832 bytes
(including header length and checksum), so the transcription is faithful.

## Photo
- Bt467KG220, date code 9432.
- One LSI Logic ASIC, marked L1A7625, date code 9436: FBC and TEC in one chip.
- ICS1562AM programmable pixel-clock synthesizer, with crystal X0201.
- Main crystal X0101 next to the SBus connector; the marking seems to start "46." (poor resolution).
- The ASIC socket silkscreen runs 1..18 by A.., matching the STP3010's 18x18 grid.
- 8 Samsung KM428-series VRAMs on top (full part number not legible). The
  board owner reports a second row underneath. 16 x 256Kx8 = 4 MiB.

## PROM facts
- model "SUNW,501-2253"; vmsize 4; boardrev 0xA1 = HIRES 0x80 | QUADRO 0x20 | SETRES 0x01.
- `legoqs-probe`: sense id = 7 - (CONFIG[27:24]); chip rev = CONFIG[23:20] -> property "chiprev".
- `lego-init-hc`: CONFIG = 0x8000 (RESET), then 0x01FF (TEST, window codes 15/15, CPU = 0),
  then |= 0x10000 (DST_DISABLE). Same code path for revs 5, 6, 7, 8 and default.
- `fbc-res` masks CONFIG with 0xFFFFE3FF, i.e. bits 12:10, then ORs
  0 (1024) / 0x0800 (1152) / 0x1000 (1280) / 0x1800 (1600) / 0x0400 (1920) / 0x1400 (2048).
- `init-blit-reg`: MISC = 0x00229540. In dbuf.c's layout: [13:12]=1 read buffer 0,
  [11:10]=1 and [9:8]=1 write both buffers. In the 1988 layout it is nonsense.
- `vert`/`horz`: timing goes to THC+0x0A0..0x0B0 and 0x0C0..0x0CC. 0x800-0x814 are never written.
- `lego-init-dac`: indices 4=0xFF, 5=0, 6=0x43, 7=0, 9=0x06. Palette 0=0xFF, 0xFF=0, 1=(64,41,B4).
  Overlays 1=0xFF, 2=0, 3=0.
- `ics-write`: ALT+0 drives the ICS1562: bits 31:28 = nibble, bit 27 = strobe.
- `setup-oscillator-ad` (a second synthesizer type on the same port) is present but never called.
- `flag-strings`: GRAY=1, OVERSCAN=2, 0OFFSET=4, STEREO=8 ("montype" property).

## From the modified version (author's comments, tested on hardware)
1600x1200@60, 1920x1200@60 work; 2048x1152@60 "unsupported but works"; 2560x1600 faults.

## SunTurboGX (https://github.com/MelkhiorVintageComputing/SunTurboGX)
The user's own project; same board family and the same PROM words.
- `bt467.c`: decodes the ICS1562 registers. Checked against all clock settings in both projects.
- `extra.fth`: modes with per-monitor results. Reported working: 1920x1080@55 (135 MHz),
  1280x1024@60, 1024x768@75, 800x600@72 (exercises the width < 1024 path), 1600x1200@75 (202.5 MHz).

## STP3010 data sheet (Inputs/doc/STP3010.pdf, "Preliminary", July 1997)
- p5: ID[2:0] monitor sense appears in CONFIG. p6: STRAP[5] core clock select; nominal 46.48 MHz, max 50.
  p7-8: STRAP[18] DSF mode, "LSC/LAF on a Duplo/Quadro configuration"; Sense Bus Register at thc + 0x80.
  p9: DAC_MUX selects LD = DOT_CLK / 4 or / 8.
- Consistency: the PROM's strap 0x000D327E has bit 5 = 1, so MAIN_OSC must be <= 50 MHz. That fits
  the "46." crystal. The PROM's unused constant `mainosc` = 92,940,500 Hz is twice 46.47 MHz, which
  would suit a board with STRAP[5] = 0.
- Slips in the sheet: 106 MHz (p14) vs 100 MHz (p6) maximum MAIN_OSC; "8 or 18" 128Kx8 VRAMs in
  Figure 3, surely 16; the package drawing shows 279 pins, the part has 223. Figure 3 does not
  list 256Kx8 VRAM, which the photographed board seems to use.

## Other PROMs and manuals (added later on 2026-12-12)
- IPX PROM (Maydell): chiprev 6, boardrev 8, MISC 0x229540, CONFIG 0x3BB, timing at THC 0xA0-0xCC,
  STRAP bit 0x40 cleared only for oscillator 92940500, bit 0x800 set around the DST_DISABLE write.
- LX PROM (Dehling; rebuilds byte-identical per its README): strap 0x1238, CONFIG 0x1BB, boardrev
  0x89 / 0x91, STRAP bit 0 set when 2 MB found, Bt467 index 9 = 0x06, ICS1562 on ALT+0.
- These replace the earlier assumption that the new registers and MISC layout were TurboGX+ only.
- L64845 and STP3010 share the package and the pins checked (MAIN_OSC H3, ALT_OSC J4, CS_ROM L3).
