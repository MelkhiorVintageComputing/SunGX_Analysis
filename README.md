# Sun GX (cg6) architecture description

A machine- and human-readable description of the Sun GX family (cg6 /
cgsix: GX, GXplus, TurboGX, TurboGXplus; internal name "Lego"). It aims to
be accurate enough to program the board or to build a compatible device.

## Layout

| Path | What |
|---|---|
| `spec/gx-spec.md` | Human-readable specification: conventions (bit/byte order), rendering model, FBC commands and status, raster ops, FHC, TEC, THC (timing, interrupts, cursor), DAC, card map and OS ABI, initialisation, programming recipes, context switching, variants/revisions, implementer checklist, sources, conflict register, open questions. |
| `spec/gx-chips.md` | Chips and data sheets: which parts are on which board, the evidence, and what is missing. |
| `spec/gx-registers.yaml` | Machine-readable register database (source of truth): blocks, offsets, access, context-save flags, bit fields with enums, card memory map, mmap ABI, revision table, variant-specific registers, per-item source keys and confidence (`documented` / `inferred` / `conflicting` / `unknown`). |
| `generated/` | Built from the YAML by `tools/gxreg.py`: `gx_regs.h` (C offsets, `_SHIFT`, `_FIELD` masks, `_V_` enum values), `registers.md` (tables), `gx-registers.json`. Do not edit. |
| `tools/gxreg.py` | Validates the YAML (alignment, overlaps, field widths, enum ranges, duplicate macros) and generates the outputs. |
| `tools/check_bitfields.py` | Lays out Sun's C bitfield structs MSB-first (68k/SPARC rule) and checks them against the YAML and Sun's hex masks. |
| `tools/check_timing.py` | Checks the THC timing presets, and the TurboGX+ modes and clock settings. |
| `work/notes/` | Analysis notes with file:line citations: `drivers.md` (SunOS/Solaris kernel drivers), `userland.md` (libpixrect, sundiag), `opensource.md` (NetBSD, OpenBSD, Linux, X11, MAME, TME, Sun FCode sample). |
| `work/text`, `work/pages` | OCR text and page renders of the two Sun manuals (scratch material). |
| `Inputs/` | Immutable source material (not modified). Only `Inputs/doc/` and `Inputs/photos/` are in the repository. |

## Regenerate and check

```sh
python3 tools/gxreg.py check
python3 tools/check_bitfields.py
python3 tools/check_timing.py
python3 tools/gxreg.py header   > generated/gx_regs.h
python3 tools/gxreg.py markdown > generated/registers.md
python3 tools/gxreg.py json     > generated/gx-registers.json
```

Requires Python 3 with PyYAML. The bitfield check reads `Inputs/OS`.

## Confidence

The 1988 FBC and TEC manuals are the primary source. Both scans are
incomplete: the FBC manual lacks chapter 4 (clip, pick and test windows)
and one register-summary page. Where the manuals, Sun's code and the
open-source code disagree, the spec says so (§14.1 of the spec lists the
conflicts and the resolution chosen).

Other sources: the Bt458 and Bt467 data sheets (DAC), Curtis Priem's 1990
papers (test window, rasteriser), and for the single-chip boards Sun's
STP3010 data sheet, LSI's L64845 manual and three boot PROMs (spec §12.1).
`spec/gx-chips.md` lists the chips on each board and which data sheets are
missing.

This project has not run anything on real hardware.

## Source documents

`Inputs/doc/` holds the documents the spec cites, unmodified except that the VRAM files
are page extracts. They remain
under their owners' copyright.

| File | Document |
|---|---|
| `Sun_GX_FBC_Jan1988.pdf` | Sun GX FBC manual, January 1988 (scan, incomplete) |
| `Sun_GX_TEC_Jan1988.pdf` | Sun GX TEC manual, January 1988 (scan, incomplete) |
| `m14015-l64845-….pdf` | LSI Logic L64845 SGX (single-chip GX) technical manual, 1992 |
| `L64845_datasheet.pdf` | Another scan of the same manual (no text layer) |
| `STP3010.pdf` | Sun STP3010 TurboGX chip data sheet, July 1997 |
| `BT458.pdf` | Bt458 RAMDAC data sheet |
| `BT467.pdf` | Brooktree Bt467 RAMDAC data sheet |
| `ICS1562B.pdf` | ICS1562B pixel-clock synthesizer data sheet |
| `HM538123B.pdf`, `TC528126B.pdf`, `TC528128B.pdf`, `KM428C256.pdf` | VRAM data sheets (extracts from 1991 and 1994 data books) |
| `801-5399-10.pdf` | Sun *TurboGX/TurboGXplus Hardware Installation Guide*, November 1993 |
| `Sun_FEH_Graphics_Sep2000.pdf` | Sun *Field Engineer Handbook*, graphics pages, September 2000 |
| `IPX_cgsix_PROM_Maydell.txt` | SPARCstation IPX graphics PROM listing, annotated by Peter Maydell |
| `802-7677.pdf` | Sun *Platform Notes: SMCC Frame Buffers*, April 1997 |
| `priem1990.pdf` | C. Priem, "Developing the GX Graphics Accelerator Architecture", IEEE Micro, February 1990 |
| `software-in-silicon-….pdf` | C. Priem, "Software in Silicon", Compcon Spring 1990 |
| `HC1.8.2.pdf` | Sun GX Series slides, Hot Chips 1, June 1989 |
| `Sun Technology Journal 1 (….05).pdf` | Sun Technology Journal, May 1989 |

The operating-system sources that the notes cite (`Inputs/OS/`: SunOS 3.4,
4.1.3 and 4.1.4, Solaris 2.5, NeWS 1.1) are not included. The bitfield check
needs them.
