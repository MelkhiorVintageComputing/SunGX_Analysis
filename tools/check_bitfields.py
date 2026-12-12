#!/usr/bin/env python3
"""Cross-check spec/gx-registers.yaml against Sun's C bitfield structs.

Sun compilers for 68k and SPARC (big-endian) allocate bitfields starting at
the MOST significant bit of the 32-bit word. This script lays the structs
out under that rule and compares each field with the YAML (bit 31 = MSB =
mask 0x80000000, the convention of the Sun manuals and of the explicit hex
masks such as L_FBC_BUSY 0x10000000 = bit 28).

usage: check_bitfields.py [--db spec/gx-registers.yaml] [--inputs Inputs/OS]
"""
import argparse
import re
import sys

import yaml

# (header file relative to --inputs, struct name, YAML block.register,
#  {struct field -> YAML field})
CHECKS = [
    ("Solaris-2.5/uts/sun/sys/cg6fbc.h", "l_fbc_misc", "FBC.MISC", {
        "l_fbc_misc_blit": "BLIT_SRC_CHK", "l_fbc_misc_vblank": "VBLANK_OCCURRED",
        "l_fbc_misc_data": "DATA", "l_fbc_misc_draw": "DRAW",
        "l_fbc_misc_bwrite0": "BWRITE0", "l_fbc_misc_bwrite1": "BWRITE1",
        "l_fbc_misc_bread": "BREAD", "l_fbc_misc_bdisp": "BDISP",
        "l_fbc_misc_index_mod": "INDEX_MOD", "l_fbc_misc_index": "INDEX"}),
    ("Solaris-2.5/uts/sun/sys/cg6fbc.h", "l_fbc_rasterop", "FBC.RASTEROP", {
        "l_fbc_rasterop_plane": "PLANE", "l_fbc_rasterop_pixel": "PIXEL",
        "l_fbc_rasterop_patt": "PATT", "l_fbc_rasterop_polyg": "POLYG",
        "l_fbc_rasterop_attr": "ATTR", "l_fbc_rasterop_rast": "RAST",
        "l_fbc_rasterop_plot": "PLOT", "l_fbc_rasterop_rop11": "ROP11",
        "l_fbc_rasterop_rop10": "ROP10", "l_fbc_rasterop_rop01": "ROP01",
        "l_fbc_rasterop_rop00": "ROP00"}),
    ("SunOS-4.1.4/diagnostics/sundiag/tests/cg6/lego-fbc-reg.h", "l_fbc_pattalign", "FBC.PATTALIGN", {
        "l_fbc_pattalign_alignx": "ALIGNX", "l_fbc_pattalign_aligny": "ALIGNY"}),
    ("SunOS-4.1.4/diagnostics/sundiag/tests/cg6/lego-fhc-reg.h", "l_fhc_config", "FHC.CONFIG", {
        "l_fhc_config_fb_id": "FBID", "l_fhc_config_version": "REV",
        "l_fhc_config_frop": "FROP_DISABLE", "l_fhc_config_row": "ROW_DISABLE",
        "l_fhc_config_dst": "DST_DISABLE", "l_fhc_config_reset": "RESET",
        "l_fhc_config_resolution": "RES", "l_fhc_config_cpu": "CPU",
        "l_fhc_config_tests_mod": "TEST", "l_fhc_config_testy": "TEST_HI",
        "l_fhc_config_testx": "TEST_LO"}),
    ("Solaris-2.5/uts/sun/sys/cg6tec.h", "l_tec_mv", "TEC.MV_MATRIX", {
        "l_tec_mv_div": "DIV", "l_tec_mv_autoload": "AUTOLOAD", "l_tec_mv_h": "H",
        "l_tec_mv_z": "Z", "l_tec_mv_i": "I", "l_tec_mv_j": "J", "l_tec_mv_index": "INDEX"}),
    ("Solaris-2.5/uts/sun/sys/cg6tec.h", "l_tec_clip", "TEC.CLIPCHECK", {
        "l_tec_clip_exception": "EXCEPTION", "l_tec_clip_hidden": "HIDDEN",
        "l_tec_clip_intersect": "INTERSECT", "l_tec_clip_visible": "VISIBLE",
        "l_tec_clip_enable": "ENABLE",
        "l_tec_clip_acc_z_backside": "ACC_Z_BACKSIDE", "l_tec_clip_acc_z_lt_front": "ACC_Z_LT_FRONT",
        "l_tec_clip_acc_z_inside": "ACC_Z_INSIDE", "l_tec_clip_acc_z_gt_back": "ACC_Z_GT_BACK",
        "l_tec_clip_z_lt_front": "Z_LT_FRONT", "l_tec_clip_z_gt_back": "Z_GT_BACK",
        "l_tec_clip_front": "CLIP_FRONT", "l_tec_clip_back": "CLIP_BACK",
        "l_tec_clip_acc_y_backside": "ACC_Y_BACKSIDE", "l_tec_clip_acc_y_lt_bottom": "ACC_Y_LT_BOTTOM",
        "l_tec_clip_acc_y_inside": "ACC_Y_INSIDE", "l_tec_clip_acc_y_gt_top": "ACC_Y_GT_TOP",
        "l_tec_clip_y_lt_bottom": "Y_LT_BOTTOM", "l_tec_clip_y_gt_top": "Y_GT_TOP",
        "l_tec_clip_bottom": "CLIP_BOTTOM", "l_tec_clip_top": "CLIP_TOP",
        "l_tec_clip_acc_x_backside": "ACC_X_BACKSIDE", "l_tec_clip_acc_x_lt_left": "ACC_X_LT_LEFT",
        "l_tec_clip_acc_x_inside": "ACC_X_INSIDE", "l_tec_clip_acc_x_gt_right": "ACC_X_GT_RIGHT",
        "l_tec_clip_x_lt_left": "X_LT_LEFT", "l_tec_clip_x_gt_right": "X_GT_RIGHT",
        "l_tec_clip_left": "CLIP_LEFT", "l_tec_clip_right": "CLIP_RIGHT"}),
    ("Solaris-2.5/uts/sun/sys/cg6tec.h", "l_tec_vdc", "TEC.VDC_MATRIX", {
        "l_tec_vdc_type": "TYPE", "l_tec_vdc_mul": "MUL", "l_tec_vdc_k": "K",
        "l_tec_vdc_index": "INDEX"}),
    ("Solaris-2.5/uts/sun/sys/cg6tec.h", "l_tec_cmd", "TEC.COMMAND", {
        "l_tec_cmd_m": "M", "l_tec_cmd_n": "N", "l_tec_cmd_i11": "I11_NEG",
        "l_tec_cmd_i22": "I22_NEG", "l_tec_cmd_i33": "I33_NEG", "l_tec_cmd_i44": "I44_NEG",
        "l_tec_cmd_Aindex": "A_INDEX", "l_tec_cmd_Bindex": "B_INDEX", "l_tec_cmd_Cindex": "C_INDEX"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hcmisc", "THC.HCMISC", {
        "l_thc_hcmisc_rev": "REV", "l_thc_hcmisc_reset": "RESET", "l_thc_hcmisc_vid": "VIDEO",
        "l_thc_hcmisc_sync": "SYNC_N", "l_thc_hcmisc_vsync": "VSYNC_N",
        "l_thc_hcmisc_ensync": "SYNCEN", "l_thc_hcmisc_cures": "CURSOR_RES",
        "l_thc_hcmisc_cycles": "CYCLES"}),   # 2-bit intr field covers INTEN(5)+INT(4), checked below
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hchs", "THC.HCHS", {"l_thc_hchs_hss": "HSS", "l_thc_hchs_hse": "HSE"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hchsdvs", "THC.HCHSDVS", {"l_thc_hchsdvs_hss": "HSEDVS", "l_thc_hchsdvs_hse": "CVLINE"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hchd", "THC.HCHD", {"l_thc_hchd_hds": "HDS", "l_thc_hchd_hde": "HDE"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hcvs", "THC.HCVS", {"l_thc_hcvs_vss": "VSS", "l_thc_hcvs_hse": "VSE"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hcvd", "THC.HCVD", {"l_thc_hcvd_vds": "VDS", "l_thc_hcvd_hde": "VDE"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_hcr", "THC.HCREFRESH", {"l_thc_hcr_clk": "REFRESH"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", "l_thc_cursor", "THC.CURSOR_XY", {"l_thc_cursor_x": "X", "l_thc_cursor_y": "Y"}),
]

# Explicit hex masks (#define NAME 0x...) that must equal YAML field masks.
MASKS = [
    ("Solaris-2.5/uts/sun/sys/cg6fbc.h", {
        "L_FBC_TEC_EXCEPTION": "FBC.STATUS.TEC_EXCEPTION", "L_FBC_FULL": "FBC.STATUS.FULL",
        "L_FBC_BUSY": "FBC.STATUS.BUSY", "L_FBC_UNSUPPORTED_ATTR": "FBC.STATUS.UNSUPPORTED_ATTR",
        "L_FBC_HRMONO": "FBC.STATUS.HRMONO", "L_FBC_ACC_OVERFLOW": "FBC.STATUS.ACC_OVERFLOW",
        "L_FBC_ACC_PICK": "FBC.STATUS.ACC_PICK", "L_FBC_TEC_HIDDEN": "FBC.STATUS.TEC_HIDDEN",
        "L_FBC_TEC_INTERSECT": "FBC.STATUS.TEC_INTERSECT", "L_FBC_TEC_VISIBLE": "FBC.STATUS.TEC_VISIBLE",
        "L_FBC_BLIT_HARDWARE": "FBC.STATUS.BLIT_HARDWARE", "L_FBC_BLIT_SOFTWARE": "FBC.STATUS.BLIT_SOFTWARE",
        "L_FBC_BLIT_SRC_HID": "FBC.STATUS.BLIT_SRC_HID", "L_FBC_BLIT_SRC_INT": "FBC.STATUS.BLIT_SRC_INT",
        "L_FBC_BLIT_SRC_VIS": "FBC.STATUS.BLIT_SRC_VIS", "L_FBC_BLIT_DST_HID": "FBC.STATUS.BLIT_DST_HID",
        "L_FBC_BLIT_DST_INT": "FBC.STATUS.BLIT_DST_INT", "L_FBC_BLIT_DST_VIS": "FBC.STATUS.BLIT_DST_VIS",
        "L_FBC_DRAW_HARDWARE": "FBC.STATUS.DRAW_HARDWARE", "L_FBC_DRAW_SOFTWARE": "FBC.STATUS.DRAW_SOFTWARE",
        "L_FBC_DRAW_HIDDEN": "FBC.STATUS.DRAW_HIDDEN", "L_FBC_DRAW_INTERSECT": "FBC.STATUS.DRAW_INTERSECT",
        "L_FBC_DRAW_VISIBLE": "FBC.STATUS.DRAW_VISIBLE", "L_FBC_ACC_CLEAR": "FBC.STATUS.ACC_CLEAR"}),
    ("Solaris-2.5/uts/sun/sys/cg6thc.h", {
        "THC_HCMISC_RESET": "THC.HCMISC.RESET", "THC_HCMISC_VIDEO": "THC.HCMISC.VIDEO",
        "THC_HCMISC_SYNC": "THC.HCMISC.SYNC_N", "THC_HCMISC_VSYNC": "THC.HCMISC.VSYNC_N",
        "THC_HCMISC_SYNCEN": "THC.HCMISC.SYNCEN", "THC_HCMISC_CURSOR_RES": "THC.HCMISC.CURSOR_RES",
        "THC_HCMISC_INTEN": "THC.HCMISC.INTEN", "THC_HCMISC_INT": "THC.HCMISC.INT"}),
]


def parse_structs(text):
    """Return {struct name: [(field name or None, width)]} for bitfield structs."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out = {}
    for m in re.finditer(r"struct\s+(\w+)\s*\{(.*?)\}", text, flags=re.S):
        fields = []
        for decl in m.group(2).split(";"):
            bm = re.search(r"(\w+)?\s*:\s*(\d+)\s*$", decl.strip())
            if not bm:
                continue
            words = decl.split(":")[0].split()
            name = words[-1] if len(words) >= 2 else None   # "unsigned : 4" -> pad
            fields.append((name, int(bm.group(2))))
        if fields:
            out[m.group(1)] = fields
    return out


def layout_msb_first(fields):
    pos, res = 32, {}
    for name, w in fields:
        hi, lo = pos - 1, pos - w
        pos -= w
        if name:
            res[name] = (hi, lo)
    return res, pos


def yaml_fields(db):
    idx = {}
    for b in db["blocks"]:
        for r in b.get("registers", []):
            for f in r.get("fields", []) or []:
                if "name" in f:
                    s = str(f["bits"])
                    hi, lo = (int(x) for x in s.split(":")) if ":" in s else (int(s), int(s))
                    idx[f"{b['name']}.{r['name']}.{f['name']}"] = (hi, lo)
    return idx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="spec/gx-registers.yaml")
    ap.add_argument("--inputs", default="Inputs/OS")
    a = ap.parse_args()
    db = yaml.safe_load(open(a.db))
    yf = yaml_fields(db)
    bad = 0
    for hdr, struct, reg, fmap in CHECKS:
        structs = parse_structs(open(f"{a.inputs}/{hdr}", errors="replace").read())
        lay, rest = layout_msb_first(structs[struct])
        note = "" if rest == 0 else f" (struct totals {32 - rest} bits)"
        for sf, yname in fmap.items():
            got, want = lay.get(sf), yf.get(f"{reg}.{yname}")
            ok = got == want
            bad += not ok
            print(f"{'OK ' if ok else 'BAD'} {reg}.{yname:<16} struct {struct}.{sf} -> {got}  yaml {want}{note}")
    if True:   # THC 2-bit intr field = bits 5:4
        lay, _ = layout_msb_first(parse_structs(open(f"{a.inputs}/Solaris-2.5/uts/sun/sys/cg6thc.h").read())["l_thc_hcmisc"])
        ok = lay["l_thc_hcmisc_intr"] == (5, 4) and yf["THC.HCMISC.INTEN"] == (5, 5) and yf["THC.HCMISC.INT"] == (4, 4)
        bad += not ok
        print(f"{'OK ' if ok else 'BAD'} THC.HCMISC intr field {lay['l_thc_hcmisc_intr']} == INTEN(5)+INT(4)")
    for hdr, mmap in MASKS:
        text = open(f"{a.inputs}/{hdr}").read()
        for macro, path in mmap.items():
            m = re.search(rf"#define\s+{macro}\s+(0x[0-9a-fA-F]+)", text)
            val = int(m.group(1), 16)
            hi, lo = yf[path]
            want = ((1 << (hi - lo + 1)) - 1) << lo
            ok = val == want
            bad += not ok
            print(f"{'OK ' if ok else 'BAD'} {macro:<24} {val:#010x} vs yaml {path} {want:#010x}")
    print(f"\n{bad} mismatch(es)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
