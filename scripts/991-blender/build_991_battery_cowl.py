# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, LHD PR 098) Complete Front Battery, Stamped-Steel Tray,
Hold-Down Arch Strap, B+ Power Distribution / IBS Cables, Cabin Air Pre-Filter Housing, Firewall A/C
Expansion Valve & Hardlines, Windshield Wiper Motor & Linkage, and Windshield Washer Reservoir.

Follows the full 7-view reference-guided Blender pipeline (`blender-ref-modeling`):
  - Canonical 7-view fit & Cycles 2K studio render (`audit` | `fit` | `fitfast` | `all`) against
    `C:/Users/Admin/Pictures/991_chassis_stage2_7views/18_battery_cowl/refs/`
  - Exact 1:1 991.1 Car-Space 7-subpart export (`export`) into `.local/garage-models/991/electrical-991.glb`
    for assembly `pm991-electrical` (calibrated to real 991.1 cowl bay photos `tank_991_bay_01.jpg`,
    `tank_991_pump_01/02/03.jpg`, and cropped OEM part galleries `18_battery_cowl/real_refs/`):
      1. `Battery991__agm_12v_80ah`       (999.611.080.10) : DIN H7 80Ah 12V AGM battery w/ Porsche/Banner decals
      2. `Battery991__tray_crossbar_clamp`(991.504.151.10) : 3-pocket steel tray, transverse cross-bar & arch strap
      3. `Battery991__cables_power_dist`  (991.611.013.02) : Black (+) flip cover, B+ power dist, (-) IBS ground & vent
      4. `Cowl991__cabin_prefilter_box`   (991.572.371.00) : Sculpted 3-ribbed fresh-air intake box & white pre-filter
      5. `Cowl991__ac_valve_lines`        (991.573.921.00) : Firewall A/C expansion valve, EPDM cuff, Al lines & heater coupler
      6. `Cowl991__wiper_motor_linkage`   (991.628.035.10) : Bosch wiper motor & die-cast Al triangular truss linkage
      7. `Cowl991__washer_tank_filler`    (991.528.705.90) : Translucent washer tank, accordion neck, blue cap & pump

CLI usage:
  blender.exe -b --factory-startup --python build_991_battery_cowl.py -- <round_tag> <audit|fit|fitfast|all|export>
"""
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from build_991_cabin_prefilter import P as PREFILTER_P, build_cabin_prefilter_into
from chassis991_lib import (
    MAT_BRASS,
    MAT_CAST_ALU,
    MAT_CAVITY,
    MAT_COMPOSITE,
    MAT_DARK_STEEL,
    MAT_FORGED_ALU,
    MAT_HARDWARE,
    MAT_RUBBER,
    MAT_STAINLESS,
    TAU,
    _make_oem_mat,
    add_bolt_c,
    add_cyl,
    add_lathe_c,
    add_rbox,
    add_tube_c,
    build_oem_materials,
    cd,
    cmat,
    cp,
    finalize_part,
)
from stage3_common import (
    FLAT_SIX_991_DIR,
    STAGE2_ROOT,
    STAGE3_ROOT,
    _bake_atlas,
    audit_assembly,
    build_7view_fit_specs,
    compose_final_studio_sheet,
    compose_round_sheet,
    fit_views,
    gather_verts,
    gpu_lock,
    load_fitted_views,
    render_view,
    setup_cycles,
    setup_stage,
)

SLUG = "18_battery_cowl"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "electrical-991.glb"
EXPORT_BLEND = BENCH_DIR / "electrical-991-v1.blend"
TEX_DIR = BENCH_DIR / "textures_18_battery_cowl"

# Extra material slots appended after build_oem_materials() (0..11)
MAT_BATT_CASE = 12       # Matte charcoal PP-C AGM battery casing & lid
MAT_TRAY_STEEL = 13      # Satin e-coated black stamped sheet steel (tray, cross-bar, arch strap)
MAT_RED_CABLE = 14       # Crimson-red heavy B+ positive cable jacket & '+' emblem
MAT_BLUE_CAP = 15        # Porsche bright-blue windshield washer filler cap & '-' indicator
MAT_WASHER_HDPE = 16     # Translucent milky-white blow-molded HDPE washer reservoir
MAT_PREFILTER_PAPER = 17 # Crisp off-white pleated cabin air pre-filter element
MAT_YELLOW_CLIP = 18     # Bright yellow cowl alignment tab on cabin airbox
MAT_AC_ALU = 19          # Bright brushed mandrel-bent aluminum A/C hardlines & CNC valve block
MAT_DECAL_SPEC = 20      # Crisp white/grey Porsche 999.611.080.10 technical top decal
MAT_DECAL_BANNER = 21    # Crisp red/silver Banner Running Bull AGM top decal
MAT_DECAL_WARN = 22      # Crisp white/yellow/red safety warning sticker strip on arch strap

# =============================================================================
# MASTER PARAMETERS (measured from 18_battery_cowl/refs/split_manifest.json +
# real 991.1 DIN H7 80Ah AGM spec 315x175x185 mm & real cowl bay clearances)
#   Manifest aspects:
#     rear  374x237 (1.578)   front 372x249 (1.494)
#     left  261x217 (1.203)   right 260x217 (1.198)
#     top   305x235 (1.298)   bottom 298x226 (1.319)
# =============================================================================
P = {
    # Battery body (DIN H7 AGM, refined in Round 2 against 7-view ortho silhouette & edge diffs)
    "bat_hx": 0.141,      # Length = 282 mm (tightened -10mm to eliminate TOP/BOTTOM X-cyan!)
    "bat_hz": 0.090,      # Width  = 180 mm (widened +8mm to match LEFT/RIGHT depth!)
    "bat_h":  0.188,      # Total case height = 188 mm
    "lid_h":  0.024,      # Top lid skirt height
    "b13_lip": 0.007,     # B13 bottom hold-down flange projection

    # Stamped black steel 3-pocket tray (991.504.151.10)
    "tray_hx": 0.157,     # Inner/rim half-length = 314 mm (eliminates TOP/BOTTOM side cyan!)
    "tray_hz": 0.105,     # Inner/rim half-width  = 210 mm (matches LEFT/RIGHT & TOP/BOTTOM aspect!)
    "tray_h":  0.020,     # Upturned perimeter lip height
    "tray_t":  0.005,     # Stamped steel base thickness
    "ear_dx":  0.014,     # 4 corner mounting ears extending to ±171 mm
    "tongue_z": 0.042,    # Protruding front center bolt tongue (+Z front -> Z = +147 mm)
    "tongue_hx": 0.030,   # Front tongue half-width

    # Over-the-top center hold-down arch strap (991.611.212.00)
    "strap_hx": 0.020,    # 40 mm wide stamped steel strap
    "strap_t":  0.0045,   # 4.5 mm profile thickness

    # Terminal post positions (relative to battery center X, Z; +X = Positive, -X = Negative)
    "pos_x":  +0.114,
    "neg_x":  -0.114,
    "post_z": +0.058,     # Front-side terminal shelf (matches 00_hero, 02_front, 03_left, 04_right!)

    # 991.1 Car-Space datum for battery tray underside (strictly clear of Fuel Y<=0.571,
    # BIW firewall Z<=0.968, Brake booster X>=0.188, ABS Z>=1.238, EVAP Z>=1.246!)
    "car_cx": -0.025,
    "car_y0":  0.616,     # Tray bottom sits at Y=0.616 -> Battery top Y=0.813, strap top Y=0.820!
    "car_cz":  1.088,     # Battery Z=[0.998, 1.178], Tray rear Z=0.974 > BIW 0.968, front tongue Z<=1.229 < ABS 1.238!
}


def dv(dx: float, dy: float, dz: float) -> Vector:
    """Exact unnormalized Car-Space displacement (dx_left, dy_up, dz_fwd) in Blender space."""
    return Vector((dx, -dz, dy))


def box_c(bm: bmesh.types.BMesh, cx: float, cy: float, cz: float, hx: float, hy_up: float, hz_fwd: float, r: float, mat_idx: int, cuts: int = 2):
    """Axis-aligned rounded box in exact Car Space (center cx,cy,cz; half-extents hx, hy_up, hz_fwd).
    Note: cmat(origin, (1,0,0), (0,1,0)) maps local X->Car+X, local Y->Car-Z, local Z->Car+Y."""
    M = cmat((cx, cy, cz), (1, 0, 0), (0, 1, 0))
    add_rbox(bm, hx, hz_fwd, hy_up, r, M, mat_idx, cuts=cuts)


def _load_font(size: int, bold: bool = True):
    fname = "arialbd.ttf" if bold else "arial.ttf"
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{fname}", size)
    except Exception:
        return ImageFont.load_default()


def _make_packed_decal_mat(name: str, pil_img: Image.Image, rough: float = 0.36):
    import numpy as np
    im = pil_img.convert("RGBA").transpose(Image.FLIP_TOP_BOTTOM)
    w, h = im.size
    arr = np.asarray(im, dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name=f"{name}_img", width=w, height=h, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = rough
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    return m


def _gen_porsche_spec_decal() -> Image.Image:
    im = Image.new("RGB", (512, 320), (232, 234, 236))
    dr = ImageDraw.Draw(im)
    f_hdr = _load_font(28, True)
    f_sub = _load_font(19, True)
    f_sm = _load_font(15, False)
    dr.rectangle([6, 6, 505, 313], outline=(40, 44, 50), width=4)
    dr.rectangle([10, 10, 501, 64], fill=(24, 27, 32))
    dr.text((22, 20), "PORSCHE  Original Teile", fill=(242, 244, 246), font=f_hdr)
    dr.text((22, 78), "999.611.080.10  |  12V 80Ah 800A (EN)", fill=(22, 24, 28), font=f_sub)
    dr.text((22, 112), "VRLA AGM  Start/Stop  DIN H7 / L4", fill=(55, 60, 68), font=f_sm)
    dr.text((22, 140), "DO NOT OPEN  -  SEALED AGM BATTERY", fill=(180, 26, 26), font=f_sm)
    for k in range(44):
        bx = 24 + k * 7
        bw = 4 if (k % 3 == 0 or k % 7 == 1) else 2
        dr.rectangle([bx, 182, bx + bw, 250], fill=(18, 20, 24))
    dr.text((24, 258), "*99961108010*   MADE IN GERMANY", fill=(40, 44, 50), font=f_sm)
    dr.ellipse([410, 188, 486, 264], fill=(205, 28, 28), outline=(140, 18, 18), width=3)
    dr.rectangle([442, 204, 454, 248], fill=(248, 248, 248))
    dr.rectangle([426, 220, 470, 232], fill=(248, 248, 248))
    return im


def _gen_banner_decal() -> Image.Image:
    im = Image.new("RGB", (512, 320), (30, 33, 38))
    dr = ImageDraw.Draw(im)
    f_big = _load_font(62, True)
    f_sub = _load_font(22, True)
    f_sm = _load_font(16, True)
    dr.rectangle([6, 6, 505, 313], outline=(190, 196, 204), width=4)
    dr.rectangle([14, 14, 497, 134], fill=(206, 24, 28))
    dr.text((92, 38), "Banner", fill=(252, 252, 252), font=f_big)
    dr.rectangle([14, 142, 497, 224], fill=(205, 210, 216))
    dr.text((34, 154), "RUNNING BULL AGM  580 01", fill=(22, 24, 28), font=f_sub)
    dr.text((34, 190), "12V   80Ah   800A (EN)   140 Min RC", fill=(48, 52, 58), font=f_sm)
    dr.rectangle([14, 232, 497, 305], fill=(232, 235, 238))
    dr.ellipse([30, 240, 88, 298], fill=(26, 98, 202), outline=(16, 64, 140), width=3)
    dr.rectangle([44, 264, 74, 274], fill=(248, 248, 248))
    for i, col in enumerate([(225, 185, 24), (200, 32, 32), (24, 110, 205), (38, 148, 62)]):
        cx = 140 + i * 78
        dr.ellipse([cx - 22, 246, cx + 22, 290], fill=col, outline=(30, 34, 40), width=2)
    return im


def _gen_strap_warning_decal() -> Image.Image:
    im = Image.new("RGB", (220, 480), (236, 238, 240))
    dr = ImageDraw.Draw(im)
    dr.rectangle([4, 4, 215, 475], outline=(32, 36, 42), width=4)
    centers = [86, 240, 394]
    cy = centers[0]
    dr.ellipse([48, cy - 62, 172, cy + 62], fill=(242, 242, 242), outline=(205, 26, 26), width=12)
    dr.line([70, cy - 42, 150, cy + 42], fill=(205, 26, 26), width=11)
    cy = centers[1]
    dr.polygon([(110, cy - 58), (48, cy + 54), (172, cy + 54)], fill=(238, 198, 24), outline=(22, 24, 28))
    dr.rectangle([104, cy - 26, 116, cy + 16], fill=(22, 24, 28))
    dr.ellipse([103, cy + 26, 117, cy + 40], fill=(22, 24, 28))
    cy = centers[2]
    dr.ellipse([48, cy - 62, 172, cy + 62], fill=(24, 102, 204), outline=(18, 64, 140), width=6)
    dr.rectangle([76, cy - 28, 144, cy + 28], fill=(244, 246, 248))
    return im


def build_cowl_materials():
    """Return 12 standard OEM materials + 11 calibrated battery & front-cowl materials."""
    mats = build_oem_materials()
    mats.extend([
        _make_oem_mat("Batt991_PPCase", (0.022, 0.023, 0.026), (0.040, 0.042, 0.046), 0.02, 0.34, 0.44, 180.0, 0.04, 0.48),
        _make_oem_mat("Batt991_TraySteel", (0.030, 0.032, 0.036), (0.056, 0.060, 0.066), 0.58, 0.26, 0.38, 160.0, 0.03, 0.54),
        _make_oem_mat("Batt991_RedCable", (0.58, 0.038, 0.038), (0.76, 0.062, 0.058), 0.02, 0.32, 0.42, 140.0, 0.03, 0.52),
        _make_oem_mat("Cowl991_BlueCap", (0.024, 0.24, 0.72), (0.048, 0.36, 0.88), 0.02, 0.28, 0.38, 140.0, 0.02, 0.54),
        _make_oem_mat("Cowl991_WasherHDPE", (0.74, 0.74, 0.70), (0.85, 0.85, 0.80), 0.00, 0.28, 0.38, 160.0, 0.02, 0.52),
        _make_oem_mat("Cowl991_PreFilterPaper", (0.80, 0.80, 0.77), (0.89, 0.89, 0.86), 0.00, 0.68, 0.82, 240.0, 0.06, 0.42),
        _make_oem_mat("Cowl991_YellowClip", (0.84, 0.68, 0.04), (0.94, 0.78, 0.08), 0.02, 0.30, 0.40, 120.0, 0.02, 0.54),
        _make_oem_mat("Cowl991_ACAlu", (0.68, 0.70, 0.73), (0.82, 0.84, 0.86), 0.92, 0.18, 0.28, 180.0, 0.02, 0.62),
        _make_packed_decal_mat("Batt991_DecalPorsche", _gen_porsche_spec_decal(), rough=0.34),
        _make_packed_decal_mat("Batt991_DecalBanner", _gen_banner_decal(), rough=0.34),
        _make_packed_decal_mat("Batt991_DecalStrapWarn", _gen_strap_warning_decal(), rough=0.36),
    ])
    return mats


def _add_uv_decal_plate(bm: bmesh.types.BMesh, cx: float, y_top: float, cz: float, hx: float, hz: float, mat_idx: int, thick: float = 0.0014):
    uv_layer = bm.loops.layers.uv.verify()
    y0 = y_top - thick
    y1 = y_top
    # Looking from front (+Z) down onto top (+Y): -X is LEFT, +X is RIGHT, -Z (windshield) is UP, +Z (front) is DOWN!
    # Winding (BL, BR, TR, TL) produces exact +Z_blender (+Y_car UP) outward normal & crisp left-to-right readable text!
    pts_t = [
        cp(cx - hx, y1, cz + hz),  # bottom-left  (u=0, v=0)
        cp(cx + hx, y1, cz + hz),  # bottom-right (u=1, v=0)
        cp(cx + hx, y1, cz - hz),  # top-right    (u=1, v=1)
        cp(cx - hx, y1, cz - hz),  # top-left     (u=0, v=1)
    ]
    pts_b = [
        cp(cx - hx, y0, cz + hz),
        cp(cx + hx, y0, cz + hz),
        cp(cx + hx, y0, cz - hz),
        cp(cx - hx, y0, cz - hz),
    ]
    vt = [bm.verts.new(p) for p in pts_t]
    vb = [bm.verts.new(p) for p in pts_b]
    f_top = bm.faces.new((vt[0], vt[1], vt[2], vt[3]))
    f_top.material_index = mat_idx
    for loop, uv in zip(f_top.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    f_bot = bm.faces.new((vb[3], vb[2], vb[1], vb[0]))
    f_bot.material_index = MAT_BATT_CASE
    for i in range(4):
        inext = (i + 1) % 4
        fs = bm.faces.new((vb[i], vb[inext], vt[inext], vt[i]))
        fs.material_index = MAT_BATT_CASE


def _build_battery_body_into(bm: bmesh.types.BMesh, ox: float, oy: float, oz: float, rear_terminals: bool = False):
    """DIN H7 80Ah AGM Battery (999.611.080.10). `oy` = tray floor top where battery rests.
    When `rear_terminals=True` (authentic 991.1 installed orientation per real cowl photo!),
    the recessed terminal wells & SAE posts face rearward (-Z, inner/cabin side) and the
    Porsche/Banner decals sit on the forward (+Z) top deck."""
    hx = P["bat_hx"]
    hz = P["bat_hz"]
    bh = P["bat_h"]
    lh = P["lid_h"]
    lip = P["b13_lip"]
    tsgn = -1.0 if rear_terminals else 1.0

    def C(dx, dy, dz):
        return cp(ox + dx, oy + dy, oz + dz)

    def B(dx, dy, dz, xh, yh, zh, r, m, cuts=2):
        box_c(bm, ox + dx, oy + dy, oz + dz, xh, yh, zh, r, m, cuts=cuts)

    # 1. B13 base hold-down flange skirt (sits flush on tray floor y=0..11mm)
    B(0, 0.0055, 0, hx + lip, 0.0055, hz + lip, 0.003, MAT_BATT_CASE, cuts=2)
    # 2. Main slightly beveled PP battery casing (y=0.004..bh - lh)
    body_h = bh - lh
    B(0, body_h * 0.5, 0, hx, body_h * 0.5, hz, 0.007, MAT_BATT_CASE, cuts=2)
    # Outer vertical corner mold ribs along front/rear & short ends (removed inner pair to match clean OEM case walls!)
    for sx in (-0.112, 0.112):
        for sz in (-1.0, 1.0):
            B(sx, body_h * 0.48, sz * (hz + 0.001), 0.0042, body_h * 0.44, 0.0022, 0.001, MAT_BATT_CASE, cuts=1)
    for sz in (-0.048, 0.048):
        for sx in (-1.0, 1.0):
            B(sx * (hx + 0.001), body_h * 0.48, sz, 0.0022, body_h * 0.44, 0.0042, 0.001, MAT_BATT_CASE, cuts=1)

    # 3. Overhanging upper lid skirt collar (stepped lip around top perimeter y=body_h..bh)
    B(0, body_h + lh * 0.42, 0, hx + 0.0045, lh * 0.48, hz + 0.004, 0.004, MAT_BATT_CASE, cuts=2)
    # Raised cell-manifold deck opposite the terminal wells (front +Z half in 991.1 Car Space!)
    B(0, bh - 0.009, -tsgn * hz * 0.40, hx - 0.003, 0.011, hz * 0.56, 0.003, MAT_BATT_CASE, cuts=2)
    # Raised central bridge between the two recessed terminal pockets (under the center hold-down strap!)
    B(0, bh - 0.009, tsgn * hz * 0.48, 0.082, 0.010, hz * 0.46, 0.003, MAT_BATT_CASE, cuts=2)

    # 4. Twin recessed front/rear folding carry handle bosses & tucked bail bars
    for sx in (-1.0, 1.0):
        add_cyl(bm, C(sx * 0.052, bh - 0.014, hz + 0.001), C(sx * 0.052, bh - 0.014, hz + 0.007), 0.0075, 0.0065, MAT_BATT_CASE, nseg=14)
        B(sx * 0.042, bh - 0.014, hz + 0.005, 0.026, 0.0045, 0.004, 0.0015, MAT_BATT_CASE, cuts=1)
        add_cyl(bm, C(sx * 0.052, bh - 0.014, -hz - 0.001), C(sx * 0.052, bh - 0.014, -hz - 0.007), 0.0075, 0.0065, MAT_BATT_CASE, nseg=14)

    # 5. Recessed terminal pockets (+X Positive, -X Negative) on inner/rear (-Z) side in Car Space!
    px_pos, px_neg, pz = P["pos_x"], P["neg_x"], tsgn * P["post_z"]
    add_cyl(bm, C(px_pos, bh - 0.022, pz), C(px_pos, bh - 0.014, pz), 0.0135, 0.0135, MAT_RED_CABLE, nseg=20)
    add_cyl(bm, C(px_pos, bh - 0.015, pz), C(px_pos, bh + 0.005, pz), 0.0096, 0.0086, MAT_FORGED_ALU, nseg=20)
    add_cyl(bm, C(px_neg, bh - 0.022, pz), C(px_neg, bh - 0.014, pz), 0.0130, 0.0130, MAT_BLUE_CAP, nseg=20)
    add_cyl(bm, C(px_neg, bh - 0.015, pz), C(px_neg, bh + 0.005, pz), 0.0089, 0.0079, MAT_FORGED_ALU, nseg=20)

    # 6. Side AGM degassing vent port collar on -X upper lip (clear of rear IBS clamp!)
    vent_z = 0.024 if rear_terminals else 0.012
    add_cyl(bm, C(-hx - 0.002, bh - 0.018, vent_z), C(-hx - 0.009, bh - 0.018, vent_z), 0.0055, 0.0045, MAT_BATT_CASE, nseg=12)

    # 7. Crisp UV-mapped Porsche Technical Spec Decal (+X half) & Banner Running Bull Decal (-X half)
    decal_z = oz - tsgn * 0.032
    _add_uv_decal_plate(bm, ox + 0.082, oy + bh + 0.0026, decal_z, hx=0.052, hz=0.038, mat_idx=MAT_DECAL_SPEC)
    _add_uv_decal_plate(bm, ox - 0.082, oy + bh + 0.0026, decal_z, hx=0.052, hz=0.038, mat_idx=MAT_DECAL_BANNER)


def _build_tray_and_strap_into(bm: bmesh.types.BMesh, ox: float, oy_bot: float, oz: float, with_crossbar: bool = False):
    """3-pocket embossed black stamped-steel Battery Tray (991.504.151.10),
    over-the-top stamped-steel center hold-down arch strap (991.611.212.00) w/ safety decal,
    and optionally the full-width 991.1 Car-Space transverse steel support cross-bar (991.504.233.02)."""
    thx = P["tray_hx"]
    thz = P["tray_hz"]
    th = P["tray_h"]
    tt = P["tray_t"]
    ear = P["ear_dx"]
    tz = 0.035 if with_crossbar else P["tongue_z"]
    thx_t = P["tongue_hx"]
    shx = P["strap_hx"]
    st = P["strap_t"]
    oy_floor = oy_bot + tt + 0.004

    def C(dx, dy, dz):
        return cp(ox + dx, oy_bot + dy, oz + dz)

    def B(dx, dy, dz, xh, yh, zh, r, m, cuts=2):
        box_c(bm, ox + dx, oy_bot + dy, oz + dz, xh, yh, zh, r, m, cuts=cuts)

    # 1. Main stamped-steel base pan + 3 iconic embossed underside structural pockets (06_ref_bottom & real step_22!)
    B(0, tt * 0.5 + 0.002, 0, thx, tt * 0.5 + 0.002, thz, 0.012, MAT_TRAY_STEEL, cuts=2)
    for px in (-0.094, 0.000, +0.094):
        B(px, 0.0018, 0.0, 0.034, 0.0042, 0.072, 0.009, MAT_TRAY_STEEL, cuts=2)

    # 2. Upturned stamped perimeter walls + rolled horizontal top flange
    rim_y = th * 0.5 + 0.002
    for sz in (-1.0, 1.0):
        B(0, rim_y, sz * (thz - 0.003), thx, rim_y, 0.0045, 0.002, MAT_TRAY_STEEL, cuts=1)
        B(0, th + 0.001, sz * (thz + 0.002), thx + 0.007, 0.0026, 0.007, 0.002, MAT_TRAY_STEEL, cuts=1)
    for sx in (-1.0, 1.0):
        B(sx * (thx - 0.003), rim_y, 0, 0.0045, rim_y, thz, 0.002, MAT_TRAY_STEEL, cuts=1)
        B(sx * (thx + 0.002), th + 0.001, 0, 0.007, 0.0026, thz + 0.007, 0.002, MAT_TRAY_STEEL, cuts=1)

    # 3. Four outward corner mounting bolt ears with embossed washers (tightened toward corners per TOP/BOTTOM ref!)
    for sx in (-1.0, 1.0):
        for sz in (-0.72, +0.72):
            ex = sx * (thx + ear * 0.42)
            ez = sz * thz
            B(ex, 0.005, ez, ear * 0.70, 0.0035, 0.012, 0.004, MAT_TRAY_STEEL, cuts=1)
            add_cyl(bm, C(sx * (thx + ear * 0.55), 0.001, ez), C(sx * (thx + ear * 0.55), 0.010, ez), 0.0050, 0.0050, MAT_HARDWARE, nseg=12)

    # 4. Iconic protruding front center mounting tongue with raised boss & downward stud (991.504.151.10!)
    z_tng = thz + tz * 0.50
    B(0, 0.006, z_tng, thx_t, 0.005, tz * 0.58, 0.009, MAT_TRAY_STEEL, cuts=2)
    B(0, 0.009, z_tng - 0.002, thx_t * 0.80, 0.007, tz * 0.45, 0.007, MAT_TRAY_STEEL, cuts=2)
    add_cyl(bm, C(0, -0.006, thz + tz * 0.62), C(0, 0.018, thz + tz * 0.62), 0.0055, 0.0055, MAT_HARDWARE, nseg=12)

    # 5. Over-the-Top Stamped-Steel Center Hold-Down Arch Strap (991.611.212.00)!
    y_top = (oy_floor - oy_bot) + P["bat_h"] + 0.006
    z_f_leg = P["bat_hz"] + 0.006
    z_r_leg = -(P["bat_hz"] + 0.006)
    # Top horizontal bar across battery center + upturned side strengthening ribs
    B(0, y_top, 0, shx, st * 0.5, P["bat_hz"] + 0.010, 0.002, MAT_TRAY_STEEL, cuts=2)
    for sx in (-1.0, 1.0):
        B(sx * (shx - 0.0015), y_top + 0.002, 0, 0.0025, 0.0042, P["bat_hz"] + 0.006, 0.001, MAT_TRAY_STEEL, cuts=1)
    # Front vertical leg descending from top bar down to protruding front tray tongue!
    h_leg = y_top - 0.016
    B(0, 0.016 + h_leg * 0.5, z_f_leg, shx, h_leg * 0.5, st * 0.55, 0.002, MAT_TRAY_STEEL, cuts=2)
    # Front bottom foot extending horizontally onto the protruding tray tongue + M8 hex bolt & washer!
    z_ft_len = (thz + tz * 0.82) - z_f_leg
    B(0, 0.018, z_f_leg + z_ft_len * 0.48, shx * 1.05, 0.0038, z_ft_len * 0.55, 0.002, MAT_TRAY_STEEL, cuts=1)
    z_bolt = thz + tz * 0.62
    add_cyl(bm, C(0, 0.020, z_bolt), C(0, 0.024, z_bolt), 0.012, 0.012, MAT_HARDWARE, nseg=18)
    add_cyl(bm, C(0, 0.024, z_bolt), C(0, 0.032, z_bolt), 0.0085, 0.0085, MAT_HARDWARE, nseg=6)
    # Rear vertical leg descending along rear face of battery & hooking into rear tray catch bracket!
    B(0, 0.016 + h_leg * 0.5, z_r_leg, shx, h_leg * 0.5, st * 0.55, 0.002, MAT_TRAY_STEEL, cuts=2)
    # Rear tray stamped catch arch & hook bracket
    B(0, 0.036, -thz - 0.003, shx * 1.45, 0.030, 0.0055, 0.003, MAT_TRAY_STEEL, cuts=1)
    B(0, 0.066, -thz - 0.004, shx * 1.15, 0.0045, 0.011, 0.002, MAT_TRAY_STEEL, cuts=1)
    B(0, 0.016, z_r_leg - 0.006, shx * 1.05, 0.004, 0.008, 0.002, MAT_TRAY_STEEL, cuts=1)

    # UV-mapped white/red/yellow warning sticker strip atop center hold-down arch strap!
    _add_uv_decal_plate(bm, ox, oy_bot + y_top + st * 0.5 + 0.0014, oz + 0.004, hx=0.0145, hz=0.064, mat_idx=MAT_DECAL_WARN)

    # 6. Full-Width 991.1 Car-Space Transverse Steel Battery Support Cross-Bar (991.504.233.02)!
    if with_crossbar:
        x_l, x_r = +0.172, -0.448
        x_mid = 0.5 * (x_l + x_r)
        x_half = 0.5 * (x_l - x_r)
        z_bar = oz + thz + 0.015  # = 1.208 (cleanly under tray front tongue, >16mm clear of ABS Z>=1.238 & EVAP Z>=1.246!)
        box_c(bm, x_mid, 0.604, z_bar, x_half, 0.011, 0.013, 0.003, MAT_TRAY_STEEL, cuts=2)
        box_c(bm, x_mid, 0.594, z_bar, x_half - 0.012, 0.003, 0.019, 0.0015, MAT_TRAY_STEEL, cuts=1)
        for bx in (x_r + 0.014, x_l - 0.014, ox - 0.130, ox + 0.130):
            add_cyl(bm, cp(bx, 0.614, z_bar), cp(bx, 0.621, z_bar), 0.0065, 0.0065, MAT_HARDWARE, nseg=6)
        # Rear tray tie-pads resting cleanly 7mm ahead of BIW rear firewall brackets (Z=0.968 -> pad Z>=0.975!)
        for sx in (-1.0, 1.0):
            box_c(bm, sx * 0.145, 0.622, oz - thz + 0.006, 0.016, 0.0035, 0.010, 0.002, MAT_TRAY_STEEL, cuts=1)


def _build_cables_and_power_dist_into(bm: bmesh.types.BMesh, ox: float, oy_floor: float, oz: float, car_space: bool = False):
    """Positive (+) clamp & BLACK hinged flip cover w/ red '+', B+ cable/power distributor,
    Negative (-) metallic clamp, IBS sensor block, curved ground strap w/ Al eyelet, and AGM vent elbow.
    In 991.1 Car Space (`car_space=True`), both (+) and (-) terminals sit on the INNER/REAR (-Z) side
    closest to the windshield firewall (exact match to real Porsche 991.1 photo!)."""
    bh = P["bat_h"]
    hx = P["bat_hx"]
    px_pos, px_neg = P["pos_x"], P["neg_x"]
    pz = -P["post_z"] if car_space else P["post_z"]

    def C(dx, dy, dz):
        return cp(ox + dx, oy_floor + dy, oz + dz)

    def B(dx, dy, dz, xh, yh, zh, r, m, cuts=2):
        box_c(bm, ox + dx, oy_floor + dy, oz + dz, xh, yh, zh, r, m, cuts=cuts)

    # 1. POSITIVE (+X) TERMINAL CLAMP & AUTHENTIC BLACK HINGED FLIP COVER (991.611.016.00)
    add_cyl(bm, C(px_pos, bh - 0.014, pz), C(px_pos, bh + 0.003, pz), 0.0135, 0.0135, MAT_HARDWARE, nseg=20)
    B(px_pos + 0.010, bh - 0.006, pz, 0.016, 0.006, 0.012, 0.002, MAT_HARDWARE, cuts=1)
    B(px_pos + 0.002, bh + 0.002, pz, 0.024, 0.012, 0.022, 0.0035, MAT_BATT_CASE, cuts=2)
    add_cyl(bm, C(px_pos - 0.021, bh - 0.004, pz - 0.014), C(px_pos - 0.021, bh - 0.004, pz + 0.014), 0.004, 0.004, MAT_BATT_CASE, nseg=12)
    # Raised crimson-red '+' emblem on top of black flip cover
    B(px_pos + 0.002, bh + 0.0145, pz, 0.009, 0.0018, 0.0022, 0.0005, MAT_RED_CABLE, cuts=1)
    B(px_pos + 0.002, bh + 0.0145, pz, 0.0022, 0.0018, 0.009, 0.0005, MAT_RED_CABLE, cuts=1)

    if not car_space:
        pts_pos = [
            C(px_pos + 0.016, bh - 0.004, pz),
            C(hx + 0.016, bh - 0.008, pz + 0.012),
            C(hx + 0.030, bh - 0.020, pz + 0.026),
        ]
        add_tube_c(bm, pts_pos, 0.0068, MAT_RED_CABLE, nseg=14, caps=(True, True))
        add_cyl(bm, pts_pos[-1], pts_pos[-1] + dv(0.005, -0.005, 0.005), 0.0048, 0.0048, MAT_BRASS, nseg=12)
    else:
        # Short direct B+ busbar/cable from rear-driver (+X, -Z) post right into B+ Power Distributor box!
        pts_bplus_in = [
            C(px_pos + 0.014, bh - 0.004, pz),
            cp(0.132, 0.802, 1.030),
            cp(0.156, 0.788, 1.030),
        ]
        add_tube_c(bm, pts_bplus_in, 0.0072, MAT_RED_CABLE, nseg=14, caps=(True, True))
        # B+ High-Current Power Distributor / Main Fuse Link Box (991.610.301.03) tucked on rear-driver side
        box_c(bm, 0.156, 0.752, 1.030, 0.019, 0.036, 0.040, 0.004, MAT_BATT_CASE, cuts=2)
        box_c(bm, 0.156, 0.790, 1.030, 0.016, 0.004, 0.032, 0.002, MAT_RED_CABLE, cuts=1)
        for sz_b in (1.006, 1.030, 1.054):
            add_cyl(bm, cp(0.156, 0.790, sz_b), cp(0.156, 0.798, sz_b), 0.0042, 0.0042, MAT_BRASS, nseg=10)
        pts_bplus_out = [
            cp(0.156, 0.718, 1.012),
            cp(0.156, 0.655, 0.992),
            cp(0.145, 0.592, 0.980),
            cp(0.125, 0.570, 0.972),
        ]
        add_tube_c(bm, pts_bplus_out, 0.0072, MAT_RED_CABLE, nseg=14, caps=(True, True))

    # 2. NEGATIVE (-X) METALLIC TERMINAL CLAMP, IBS INTELLIGENT BATTERY SENSOR & GROUND STRAP (991.611.014.01)
    add_cyl(bm, C(px_neg, bh - 0.014, pz), C(px_neg, bh + 0.005, pz), 0.0140, 0.0140, MAT_STAINLESS, nseg=20)
    B(px_neg - 0.012, bh - 0.004, pz, 0.018, 0.007, 0.011, 0.002, MAT_STAINLESS, cuts=1)
    add_cyl(bm, C(px_neg - 0.014, bh - 0.004, pz - 0.014), C(px_neg - 0.014, bh - 0.004, pz + 0.015), 0.0042, 0.0042, MAT_HARDWARE, nseg=10)
    add_cyl(bm, C(px_neg - 0.014, bh - 0.004, pz + 0.011), C(px_neg - 0.014, bh - 0.004, pz + 0.017), 0.0070, 0.0070, MAT_HARDWARE, nseg=6)

    # Compact black IBS sensor block on outer -X shoulder at rear terminal!
    B(-hx - 0.006, bh - 0.004, pz - 0.002, 0.016, 0.011, 0.022, 0.0025, MAT_BATT_CASE, cuts=2)
    add_cyl(bm, C(-hx - 0.006, bh - 0.004, pz - 0.022), C(-hx - 0.006, bh - 0.004, pz - 0.032), 0.0055, 0.0050, MAT_HARDWARE, nseg=12)

    if not car_space:
        pts_gnd = [
            C(-hx - 0.010, bh - 0.006, pz + 0.002),
            C(-hx - 0.017, bh - 0.038, pz + 0.004),
            C(-hx - 0.015, bh - 0.062, pz - 0.006),
            C(-hx - 0.012, bh - 0.046, pz - 0.024),
        ]
        add_tube_c(bm, pts_gnd, 0.0058, MAT_RUBBER, nseg=14, caps=(True, True))
        e_pt = pts_gnd[-1]
        add_cyl(bm, e_pt + dv(-0.0025, 0, 0), e_pt + dv(+0.0025, 0, 0), 0.010, 0.010, MAT_STAINLESS, nseg=18)
        add_cyl(bm, e_pt + dv(-0.0032, 0, 0), e_pt + dv(+0.0032, 0, 0), 0.0046, 0.0046, MAT_CAVITY, nseg=14)
        pts_v = [
            C(-hx - 0.004, bh - 0.018, 0.012),
            C(-hx - 0.013, bh - 0.022, 0.012),
            C(-hx - 0.015, bh - 0.056, 0.014),
            C(-hx - 0.011, bh - 0.064, 0.032),
        ]
        add_tube_c(bm, pts_v, 0.0040, MAT_RUBBER, nseg=12, caps=(True, True))
    else:
        # Short direct negative ground strap from rear-passenger (-X, -Z) IBS straight to firewall ground stud!
        pts_gnd_car = [
            C(-hx - 0.010, bh - 0.004, pz - 0.006),
            cp(-0.198, 0.800, 1.006),
            cp(-0.214, 0.794, 0.980),
            cp(-0.216, 0.788, 0.954),
        ]
        add_tube_c(bm, pts_gnd_car, 0.0065, MAT_RUBBER, nseg=14, caps=(True, True))
        add_cyl(bm, cp(-0.216, 0.788, 0.949), cp(-0.216, 0.788, 0.958), 0.012, 0.012, MAT_STAINLESS, nseg=18)
        add_cyl(bm, cp(-0.216, 0.788, 0.957), cp(-0.216, 0.788, 0.964), 0.007, 0.007, MAT_BRASS, nseg=6)
        pts_v_car = [
            C(-hx - 0.004, bh - 0.018, 0.024),
            C(-hx - 0.022, bh - 0.022, 0.024),
            C(-hx - 0.024, bh - 0.110, 0.022),
            C(-hx - 0.024, bh - 0.185, 0.016),
        ]
        add_tube_c(bm, pts_v_car, 0.0042, MAT_RUBBER, nseg=12, caps=(True, True))
        # Front Auxiliary Fuse/Relay Junction Carrier clipped to inboard wall of cabin airbox (tank_991_bay_01.jpg!)
        # Bridge cleanly from ground strap / vent junction so Battery991__cables_power_dist has 0 floating islands!
        box_c(bm, -0.218, 0.742, 1.015, 0.014, 0.036, 0.032, 0.003, MAT_BATT_CASE, cuts=2)
        add_tube_c(bm, [cp(-0.214, 0.794, 0.980), cp(-0.216, 0.776, 1.005)], 0.0035, MAT_RUBBER, nseg=10, caps=(True, True))
        add_tube_c(bm, [cp(-0.218, 0.708, 1.015), cp(-0.215, 0.665, 1.008), cp(-0.205, 0.635, 0.995)], 0.0052, MAT_RED_CABLE, nseg=12, caps=(True, True))


def build_cabin_prefilter_box(mats):
    """Object 4: Cowl991__cabin_prefilter_box (991.572.072.01 / 991.572.272.01 / 991.572.371.00).
    Uses the 7-view ref-fitted procedural housing from build_991_cabin_prefilter.py."""
    bm = bmesh.new()
    build_cabin_prefilter_into(
        bm,
        ox=PREFILTER_P["car_ox"],
        oy=PREFILTER_P["car_oy"],
        oz=PREFILTER_P["car_oz"],
        mat_shell=MAT_BATT_CASE,
        mat_filter=MAT_PREFILTER_PAPER,
        mat_yellow=MAT_YELLOW_CLIP,
        include_yellow_tab=True,
    )
    return finalize_part("Cowl991__cabin_prefilter_box", bm, mats, sharp_deg=42.0)


def build_ac_valve_and_lines(mats):
    """Object 5: Cowl991__ac_valve_lines (991.573.921.00 / 991.573.091.04 / 991.573.093.04)."""
    bm = bmesh.new()
    # Oval EPDM firewall sealing cuff cleanly in corridor between BIW upper firewall (Z<=0.935 at Y=0.68..0.76)
    # and battery rear face (Z>=0.985) -> 0 BIW clash & 0 battery clash!
    box_c(bm, -0.032, 0.762, 0.946, 0.050, 0.034, 0.012, 0.010, MAT_RUBBER, cuts=2)
    box_c(bm, -0.032, 0.762, 0.957, 0.036, 0.024, 0.005, 0.004, MAT_CAVITY, cuts=1)
    # CNC Aluminum A/C Thermal Expansion Valve Block (991.573.921.00)
    box_c(bm, -0.032, 0.762, 0.960, 0.026, 0.019, 0.011, 0.003, MAT_AC_ALU, cuts=2)
    for dy in (-0.009, +0.009):
        add_cyl(bm, cp(-0.014, 0.762 + dy, 0.968), cp(-0.014, 0.762 + dy, 0.974), 0.0040, 0.0040, MAT_STAINLESS, nseg=6)
    add_cyl(bm, cp(-0.032, 0.781, 0.960), cp(-0.032, 0.790, 0.960), 0.0095, 0.0085, MAT_AC_ALU, nseg=18)

    # Dual Mandrel-Bent Bright Aluminum A/C Refrigerant Hardlines (strictly ahead of BIW firewall Z>=0.962!)
    lp_pts = [
        cp(-0.056, 0.768, 0.962), cp(-0.115, 0.768, 0.968), cp(-0.175, 0.730, 0.970),
        cp(-0.228, 0.654, 0.972), cp(-0.295, 0.620, 0.976), cp(-0.395, 0.614, 0.988),
    ]
    hp_pts = [
        cp(-0.056, 0.748, 0.962), cp(-0.110, 0.746, 0.968), cp(-0.165, 0.710, 0.970),
        cp(-0.214, 0.638, 0.972), cp(-0.285, 0.602, 0.976), cp(-0.388, 0.596, 0.988),
    ]
    add_tube_c(bm, lp_pts, 0.0072, MAT_AC_ALU, nseg=14, caps=(True, True))
    add_tube_c(bm, hp_pts, 0.0050, MAT_AC_ALU, nseg=14, caps=(True, True))
    add_cyl(bm, cp(-0.125, 0.768, 0.968), cp(-0.125, 0.788, 0.968), 0.0082, 0.0082, MAT_BATT_CASE, nseg=14)
    add_cyl(bm, cp(-0.155, 0.717, 0.970), cp(-0.155, 0.736, 0.970), 0.0070, 0.0070, MAT_BATT_CASE, nseg=14)
    box_c(bm, -0.250, 0.620, 0.974, 0.012, 0.020, 0.009, 0.002, MAT_RUBBER, cuts=1)

    # Twin Heater Core Firewall Bulkhead Quick-Connect Coupler (red arrow in tank_991_pump_01.jpg!)
    box_c(bm, -0.008, 0.692, 0.964, 0.034, 0.018, 0.010, 0.003, MAT_BATT_CASE, cuts=2)
    for hx_p in (-0.022, +0.006):
        add_cyl(bm, cp(hx_p, 0.692, 0.964), cp(hx_p, 0.666, 0.968), 0.0095, 0.0088, MAT_RUBBER, nseg=16)
        add_cyl(bm, cp(hx_p, 0.706, 0.968), cp(hx_p, 0.713, 0.968), 0.0042, 0.0042, MAT_HARDWARE, nseg=6)
    box_c(bm, -0.022, 0.728, 0.954, 0.015, 0.026, 0.0045, 0.002, MAT_RUBBER, cuts=1)

    return finalize_part("Cowl991__ac_valve_lines", bm, mats, sharp_deg=42.0)


def build_wiper_motor_linkage(mats):
    """Object 6: Cowl991__wiper_motor_linkage (991.628.035.10 / .04) — lowered -28mm strictly beneath cowl/hood skin!"""
    bm = bmesh.new()
    x_drv = +0.310
    x_pas = -0.055
    z_piv = 0.908
    y_piv_bot = 0.816
    y_piv_top = 0.868

    p_hub = cp(0.165, 0.830, 0.924)
    p_top_ear = cp(0.145, 0.858, 0.910)
    p_drv_piv = cp(x_drv, 0.824, z_piv)
    p_pas_piv = cp(x_pas, 0.824, z_piv)
    p_truss_lo = cp(0.245, 0.796, 0.926)

    box_c(bm, 0.165, 0.830, 0.924, 0.034, 0.021, 0.019, 0.005, MAT_CAST_ALU, cuts=2)
    add_cyl(bm, p_hub, p_top_ear, 0.0115, 0.0115, MAT_CAST_ALU, nseg=14)
    add_cyl(bm, cp(0.145, 0.858, 0.900), cp(0.145, 0.858, 0.920), 0.0125, 0.0125, MAT_RUBBER, nseg=18)
    add_cyl(bm, cp(0.145, 0.858, 0.899), cp(0.145, 0.858, 0.921), 0.006, 0.006, MAT_HARDWARE, nseg=14)

    add_tube_c(bm, [p_hub, p_truss_lo, p_drv_piv], 0.011, MAT_CAST_ALU, nseg=14, caps=(True, True))
    add_cyl(bm, p_hub, p_drv_piv, 0.0095, 0.0095, MAT_CAST_ALU, nseg=14)
    add_cyl(bm, cp(0.245, 0.796, 0.916), cp(0.245, 0.796, 0.936), 0.0125, 0.0125, MAT_CAST_ALU, nseg=16)

    add_tube_c(bm, [p_hub, cp(0.055, 0.826, 0.916), p_pas_piv], 0.010, MAT_CAST_ALU, nseg=16, caps=(True, True))

    # Bosch Cylindrical Metallic/Grey 12V Wiper Motor & Black 4-Pin Connector
    m_p0 = cp(0.188, 0.836, 0.934)
    m_p1 = cp(0.268, 0.842, 0.942)
    add_cyl(bm, m_p0, m_p1, 0.0245, 0.0235, MAT_FORGED_ALU, nseg=28)
    add_cyl(bm, m_p1, m_p1 + dv(0.010, 0.001, 0.001), 0.022, 0.016, MAT_FORGED_ALU, nseg=24)
    box_c(bm, 0.165, 0.830, 0.944, 0.024, 0.019, 0.012, 0.004, MAT_BATT_CASE, cuts=2)
    box_c(bm, 0.165, 0.809, 0.946, 0.012, 0.007, 0.010, 0.002, MAT_BATT_CASE, cuts=1)

    for px in (x_drv, x_pas):
        add_cyl(bm, cp(px, y_piv_bot, z_piv), cp(px, y_piv_top - 0.012, z_piv), 0.013, 0.011, MAT_CAST_ALU, nseg=20)
        add_cyl(bm, cp(px, y_piv_top - 0.014, z_piv), cp(px, y_piv_top - 0.005, z_piv), 0.0135, 0.0105, MAT_RUBBER, nseg=18)
        add_cyl(bm, cp(px, y_piv_top - 0.005, z_piv), cp(px, y_piv_top + 0.006, z_piv), 0.0060, 0.0050, MAT_STAINLESS, nseg=16)
        box_c(bm, px, y_piv_bot + 0.004, z_piv + 0.014, 0.008, 0.004, 0.018, 0.002, MAT_DARK_STEEL, cuts=1)
        add_cyl(bm, cp(px, y_piv_bot, z_piv + 0.027), cp(px, y_piv_bot + 0.013, z_piv + 0.027), 0.0062, 0.0062, MAT_BATT_CASE, nseg=14)

    p_crank = cp(0.165, 0.820, 0.952)
    add_cyl(bm, cp(0.165, 0.824, 0.930), p_crank, 0.0062, 0.0062, MAT_DARK_STEEL, nseg=12)
    add_cyl(bm, cp(0.165, 0.814, 0.952), cp(0.165, 0.828, 0.952), 0.0078, 0.0078, MAT_BATT_CASE, nseg=14)
    add_cyl(bm, p_crank, cp(x_drv, y_piv_bot + 0.007, z_piv + 0.027), 0.0046, 0.0046, MAT_DARK_STEEL, nseg=12)
    add_cyl(bm, p_crank, cp(x_pas, y_piv_bot + 0.007, z_piv + 0.027), 0.0046, 0.0046, MAT_DARK_STEEL, nseg=12)

    return finalize_part("Cowl991__wiper_motor_linkage", bm, mats, sharp_deg=42.0)


def build_washer_tank_and_filler(mats):
    """Object 7: Cowl991__washer_tank_filler (991.528.705.90 / 991.528.403.00 / 991.528.413.00) —
    Tucked cleanly in driver aft fender pocket Z=[0.968, 1.032], X=[+0.456, +0.556] (strictly behind
    BIW strut tower reinforcement web Z>=1.035 & ahead of BIW firewall Z<=0.955 -> 0 BIW clash!)."""
    bm = bmesh.new()
    # Contoured blow-molded translucent white HDPE bottle tucked cleanly behind left strut-tower web!
    box_c(bm, 0.506, 0.548, 0.998, 0.048, 0.052, 0.030, 0.010, MAT_WASHER_HDPE, cuts=2)
    box_c(bm, 0.496, 0.628, 0.998, 0.042, 0.044, 0.028, 0.009, MAT_WASHER_HDPE, cuts=2)
    box_c(bm, 0.484, 0.684, 1.000, 0.030, 0.026, 0.024, 0.008, MAT_WASHER_HDPE, cuts=2)
    box_c(bm, 0.506, 0.584, 0.998, 0.050, 0.0035, 0.032, 0.002, MAT_WASHER_HDPE, cuts=1)

    # Black 12V Centrifugal Windshield Washer Pump (997.628.182.00) on inboard flank (Z<=1.015, X>=0.448)
    add_cyl(bm, cp(0.460, 0.520, 1.008), cp(0.460, 0.580, 1.008), 0.0135, 0.0135, MAT_BATT_CASE, nseg=20)
    add_cyl(bm, cp(0.460, 0.578, 1.008), cp(0.460, 0.594, 1.008), 0.010, 0.010, MAT_BATT_CASE, nseg=16)
    add_cyl(bm, cp(0.462, 0.525, 1.002), cp(0.474, 0.525, 1.002), 0.0095, 0.0095, MAT_RUBBER, nseg=14)
    # Round grey rubber fluid-level sensor grommet on inboard flank
    add_cyl(bm, cp(0.460, 0.562, 0.986), cp(0.452, 0.562, 0.986), 0.0105, 0.0095, MAT_RUBBER, nseg=16)
    add_cyl(bm, cp(0.454, 0.562, 0.986), cp(0.448, 0.562, 0.986), 0.0055, 0.0048, MAT_BATT_CASE, nseg=12)

    # Black Corrugated Accordion Filler Neck (991.528.403.00) + triangular cowl mount flange
    add_cyl(bm, cp(0.480, 0.704, 1.004), cp(0.476, 0.718, 1.008), 0.017, 0.0155, MAT_RUBBER, nseg=20)
    p_n0 = cp(0.476, 0.716, 1.008)
    p_n1 = cp(0.466, 0.768, 1.018)
    ax_n = (p_n1 - p_n0).normalized()
    n_len = (p_n1 - p_n0).length
    prof = [(0.014, 0.0)]
    for k in range(7):
        prof.append((0.0180, n_len * (k + 0.5) / 7.0))
        prof.append((0.0132, n_len * (k + 1.0) / 7.0))
    add_lathe_c(bm, prof, p_n0, ax_n, MAT_BATT_CASE, nseg=20, cap0=True, cap1=True)
    add_cyl(bm, p_n1 - ax_n * 0.003, p_n1 + ax_n * 0.016, 0.016, 0.022, MAT_BATT_CASE, nseg=22)
    box_c(bm, 0.465, 0.778, 1.020, 0.026, 0.0035, 0.024, 0.006, MAT_BATT_CASE, cuts=1)

    # Iconic Porsche Bright-Blue Hinged Windshield Washer Filler Cap (991.528.413.00)!
    cap_c = cp(0.464, 0.784, 1.022)
    add_cyl(bm, cap_c, cap_c + dv(0, 0.009, 0), 0.0225, 0.0215, MAT_BLUE_CAP, nseg=28)
    box_c(bm, 0.464, 0.789, 1.044, 0.009, 0.0025, 0.008, 0.0015, MAT_BLUE_CAP, cuts=1)
    box_c(bm, 0.464, 0.787, 0.998, 0.006, 0.0025, 0.008, 0.0015, MAT_BLUE_CAP, cuts=1)

    hose_pts = [
        cp(0.460, 0.588, 1.008), cp(0.452, 0.642, 1.010),
        cp(0.452, 0.720, 1.002), cp(0.444, 0.775, 0.985),
    ]
    add_tube_c(bm, hose_pts, 0.0036, MAT_RUBBER, nseg=10, caps=(True, True))

    return finalize_part("Cowl991__washer_tank_filler", bm, mats, sharp_deg=42.0)


def build_canonical_assembly(mats):
    bm_bat = bmesh.new()
    bm_tray = bmesh.new()
    bm_cab = bmesh.new()
    oy_bot = 0.0
    oy_floor = oy_bot + P["tray_t"] + 0.004
    _build_battery_body_into(bm_bat, 0.0, oy_floor, 0.0)
    _build_tray_and_strap_into(bm_tray, 0.0, oy_bot, 0.0, with_crossbar=False)
    _build_cables_and_power_dist_into(bm_cab, 0.0, oy_floor, 0.0, car_space=False)
    return [
        finalize_part("Battery991__agm_12v_80ah", bm_bat, mats, sharp_deg=42.0),
        finalize_part("Battery991__tray_crossbar_clamp", bm_tray, mats, sharp_deg=42.0),
        finalize_part("Battery991__cables_power_dist", bm_cab, mats, sharp_deg=42.0),
    ]


def build_car_space_assembly(mats):
    ox, oy_bot, oz = P["car_cx"], P["car_y0"], P["car_cz"]
    oy_floor = oy_bot + P["tray_t"] + 0.004

    bm_bat = bmesh.new()
    bm_tray = bmesh.new()
    bm_cab = bmesh.new()
    _build_battery_body_into(bm_bat, ox, oy_floor, oz, rear_terminals=True)
    _build_tray_and_strap_into(bm_tray, ox, oy_bot, oz, with_crossbar=True)
    _build_cables_and_power_dist_into(bm_cab, ox, oy_floor, oz, car_space=True)

    return [
        finalize_part("Battery991__agm_12v_80ah", bm_bat, mats, sharp_deg=42.0),
        finalize_part("Battery991__tray_crossbar_clamp", bm_tray, mats, sharp_deg=42.0),
        finalize_part("Battery991__cables_power_dist", bm_cab, mats, sharp_deg=42.0),
        build_cabin_prefilter_box(mats),
        build_ac_valve_and_lines(mats),
        build_wiper_motor_linkage(mats),
        build_washer_tank_and_filler(mats),
    ]


def _build_battery_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-55, -45, -35, -25, 25, 35, 45, 55] if fast else list(range(-170, 180, 15))
    hero_el = (18, 26, 34) if fast else (16, 24, 32, 40)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    if fast:
        for k in ("rear", "front", "left", "right"):
            specs[k]["el"] = (0,)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (90,) if k == "top" else (-90,)
            specs[k]["lens"] = (120,)
    return specs


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "round_1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_cowl_materials()

    if mode == "export":
        t0 = time.time()
        objs = build_car_space_assembly(mats)
        rep_bat = audit_assembly(objs[:3], out_dir=str(round_dir), gap_tol=0.015, symmetry_axis=None)
        print(
            f"AUDIT_BATTERY_CLUSTER passed={rep_bat['passed']} meshes={rep_bat['meshes']} "
            f"tris={rep_bat['triangles']} floating={len(rep_bat['floating_groups'])} "
            f"inv={len(rep_bat['inverted_normals'])} nm={len(rep_bat.get('non_manifold', []))}"
        )
        for u in objs[3:]:
            udir = round_dir / f"audit_{u.name}"
            udir.mkdir(parents=True, exist_ok=True)
            ru = audit_assembly([u], out_dir=str(udir), gap_tol=0.015, symmetry_axis=None)
            print(
                f"AUDIT_UNIT {u.name:34s} passed={ru['passed']} tris={ru['triangles']:5d} "
                f"floating={len(ru['floating_groups'])} inv={len(ru['inverted_normals'])} nm={len(ru.get('non_manifold', []))}"
            )
        with gpu_lock():
            bake_sec = _bake_atlas(objs, mats, SLUG, TEX_DIR, res=2048)
            print(f"BAKED_COWL_2K_PBR sec={bake_sec:.2f}")

        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        EXPORT_GLB.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=str(EXPORT_GLB),
            use_selection=True,
            export_format="GLB",
            export_apply=True,
            export_yup=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
        )
        print(f"EXPORTED_ELECTRICAL {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB, parts={len(objs)}) elapsed={time.time() - t0:.2f}s")
        return

    objs = build_canonical_assembly(mats)

    if mode == "audit":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"],
            "triangles": rep["triangles"],
            "size_mm": rep["size_mm"],
            "floating_groups": rep["floating_groups"],
            "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
        }))
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} size_mm={rep['size_mm']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        specs = _build_battery_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} size_mm={rep['size_mm']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        fit_json = round_dir / "camera_fit.json"
        if not fit_json.exists():
            specs = _build_battery_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        studio_dir = OUT_DIR / "final_studio_7views"
        studio_dir.mkdir(parents=True, exist_ok=True)
        with gpu_lock():
            verts = gather_verts(objs)
            setup_cycles(96, res=(960, 720))
            stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.72)
            views = load_fitted_views(str(round_dir), {}, margin=0.05, add_missing=True)
            floor_obj = bpy.data.objects.get("Floor")
            for vn, (d, kw) in views.items():
                if floor_obj is not None:
                    floor_obj.hide_render = (vn in ("top", "bottom") or abs(float(d[2])) > 0.85 or float(d[2]) < 0.02)
                out_png = studio_dir / f"studio_{vn}.png"
                render_view(stage, verts, d, str(out_png), nogrid=True, **kw)
            if floor_obj is not None:
                floor_obj.hide_render = False
        compose_final_studio_sheet(
            SLUG, REFS_DIR, studio_dir, round_dir / "camera_fit.json",
            OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
        )
        print("SAVED_7VIEW_STUDIO_SHEET", OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg")


if __name__ == "__main__":
    main()
