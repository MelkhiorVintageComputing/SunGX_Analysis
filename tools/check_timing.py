#!/usr/bin/env python3
"""Decode THC timing presets (TEC manual Table 7-2) and check visible size/sync widths.
Horizontal fields are in 16-pixel units (32 in 1600-wide mode), vertical in lines;
values wrap modulo the line/frame total (TEC manual ch.7.1)."""
import sys

import yaml

MODES = {  # name: (unit, HCHS, HCHSDVS, HCHD, HCVS, HCVD, width, height, htotal_px, vtotal, hsync_px, vsync_lines)
    "1024x768":  (16, 0x00510007, 0x00490000, 0x00110051, 0x032c0005, 0x002c032c, 1024, 768, 1312, 813, 128, 6),
    "1024x1024": (16, 0x00010009, 0x00520000, 0x00180058, 0x00010005, 0x00260426, 1024, 1024, 1424, 1063, 128, 4),
    "1152x900":  (16, 0x00010009, 0x00570000, 0x0015005d, 0x00010005, 0x002403a8, 1152, 900, 1504, 937, 128, 4),
    "1152x870":  (16, 0x00010009, 0x00540000, 0x0012005a, 0x00020005, 0x002c0392, 1152, 870, 1456, 915, 128, 3),
    "1600x1280": (32, 0x00450007, 0x003d0000, 0x00130045, 0x05340009, 0x00340534, 1600, 1280, 2240, 1333, 256, 10),
}
bad = 0
for n, (u, hs, _hsd, hd, vs, vd, w, h, ht, vt, hsw, vsw) in MODES.items():
    f = lambda v, m: ((v >> 16) & m, v & m)
    hds, hde = f(hd, 0x7f); vds, vde = f(vd, 0x7ff); hss, hse = f(hs, 0x7f); vss, vse = f(vs, 0x7ff)
    got = ((hde - hds) * u, vde - vds, ((hse - hss) % (ht // u)) * u, (vse - vss) % vt)
    ok = got == (w, h, hsw, vsw)
    bad += not ok
    print(f"{'OK ' if ok else 'BAD'} {n:10} visible {got[0]}x{got[1]} hsync {got[2]}px vsync {got[3]} lines")

# TurboGX+: the register formulas must close on the line and frame totals, and
# the synthesizer settings must produce the stated pixel clock.
with open("spec/gx-registers.yaml") as fh:
    tgxp = yaml.safe_load(fh)["variants"]["TURBOGX_PLUS"]


def ics_hz(r):
    m, a = (r[3] | (r[4] & 3) << 4) + 1, r[2]
    n = 7 * m if a == 0 else 6 * m + a
    return 27e6 * n / (((r[0] | r[1] << 4) + 1) << r[11])


for n, (pix, hf, vf, hfp, hs, hbp, w, vfp, vs, vbp, h) in tgxp["modes"].items():
    ht, vt = hfp + hs + hbp + w, vfp + vs + vbp + h
    hde = hfp // 8 - 1 + hs // 8 + hbp // 8 + w // 8
    ok = hde == ht // 8 - 1 and ht % 8 == 0 and ics_hz(tgxp["ics1562_registers"][pix]) == pix
    bad += not ok
    note = "" if abs(pix / ht - hf) <= 5 else f"  (PROM states {hf / 1e3:.3f} kHz)"
    print(f"{'OK ' if ok else 'BAD'} TGX+ {n:12} total {ht}x{vt} {pix / ht / 1e3:.3f} kHz {pix / ht / vt:.2f} Hz{note}")
sys.exit(1 if bad else 0)
