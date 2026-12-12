# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A machine- and human-readable description of the Sun GX family (cg6 / cgsix: GX, GXplus, TurboGX, TurboGXplus), meant to be accurate enough to program a board or build a compatible device. It is a documentation project: the Python in `tools/` only validates the register database and generates files from it. `README.md` has the file-by-file layout and the list of source documents.

## Commands

Run from the repository root (some paths are relative). Needs Python 3 with PyYAML.

```sh
python3 tools/gxreg.py check         # YAML: alignment, overlaps, field widths, enums, duplicate macros
python3 tools/check_bitfields.py     # YAML against Sun's C bitfield structs; needs Inputs/OS
python3 tools/check_timing.py        # video timing presets, TurboGX+ modes and clock settings

# Regenerate after any YAML change
python3 tools/gxreg.py header   > generated/gx_regs.h
python3 tools/gxreg.py markdown > generated/registers.md
python3 tools/gxreg.py json     > generated/gx-registers.json
gcc -Wall -Werror -fsyntax-only -x c generated/gx_regs.h
```

There is no test suite beyond these checks. `Inputs/OS/` (SunOS, Solaris and NeWS sources) is git-ignored, so `check_bitfields.py` cannot run in a fresh clone.

## How the pieces fit

- `spec/gx-registers.yaml` is the source of truth for registers. Its header comment defines the schema. Besides `blocks:`, it holds the card memory map, the mmap ABI, chip revisions and `variants:` (registers only some boards have).
- `generated/` is built from the YAML. Never edit it by hand; commit it together with the YAML change.
- `spec/gx-spec.md` is the prose specification: behaviour, initialisation, programming recipes, implementer's checklist. It repeats many register facts, so a correction usually has to be made in both the YAML and the spec. §12 covers chip revisions and the single-chip boards, §14.1 is the register of conflicts between sources, §14.2 the open questions.
- `spec/gx-chips.md` tracks which chips are on which board, the evidence, and which data sheets are held or missing. Its sources are numbered, and the numbers are cited throughout the file.
- `work/notes/` holds the underlying analysis with file:line citations into the sources.

## Conventions

- **Bit and byte order:** the hosts are big-endian (68k, SPARC). Bit 31 is the MSB, and bits 31:24 are the byte at the lowest address. Sun's C bitfields are allocated MSB-first.
- **Confidence:** mark claims as documented, inferred, conflicting or unknown, with a source key (YAML `src:`, listed under `sources:`) or a bracketed citation (Markdown). Where sources disagree, record it in §14.1 instead of silently choosing one.
- **Chip generations:** do not assume a feature is specific to one board. FHC REV 1–2 is the FBC+TEC pair, 5–8 the single-chip GX (LSC), and 11 the TurboGX chip (TGX). Many registers first seen on the TurboGX+ also exist on the LSC.
- Nothing here has been run on real hardware; do not imply otherwise.

## Inputs

`Inputs/` is immutable source material: never modify, rename or delete anything in it. New documents may be added to `Inputs/doc/`; list them in the `README.md` table and, for chips, in `spec/gx-chips.md`. These files remain under third-party copyright.
