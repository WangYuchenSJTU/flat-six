# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1) Steering Column-to-Steering-Wheel Interface Sub-Assembly.

Completes all OEM mechanical & electrical hardware bridging the steering column shroud
(`Shared991__driver_controls_column`) and the PR 840 SportDesign steering wheel (`pm991-int-steering`):
  1. SteerCol991__clockspring_sas          — Clockspring / Slip Ring & Steering Angle Sensor (7PP.953.568.BB)
     with concentric labyrinth dust seals, 12-o'clock OEM safety-yellow 2-pin airbag squib plug,
     black 12-pin multifunction/paddle harness socket, radial ribs, & 4 perimeter T20 mounting lugs.
  2. SteerCol991__shroud_collar_carrier    — Combination Switch Front Dust-Closing Collar (991.613.051.501E0),
     brushed-steel upper bearing barrel, & twin-ear bead-blasted cast-aluminum dash crossbeam bracket.
  3. SteerCol991__splined_shaft_tube       — CNC-machined 28-tooth splined steel steering spindle with
     gold-zinc retaining circlip, matte-black collapsible column jacket tube (991.347.019.xx),
     and rear cast-aluminum U-joint clevis yoke.
  4. SteerCol991__tilt_adjust_lever        — PR 647/655 Manual 4-Way Steering Column Tilt/Telescope
     Locking Lever (991.347.821.xx), pivot cam block, & underside lower-shroud recess closeout plate.

Canonical local space (for 7-view ref-fitting & Cycles studio sheets):
  +Z = driver-facing front (clockspring & splined shaft tip)
  -Z = firewall-facing rear (collapsible column tube & U-joint clevis)
  +Y = 12 o'clock up
  +X = driver right (-X_car)
  Exact rigid transform to 1:1 991.1 Car Space aligns coaxially with `int-steering-991.glb`
  (`car_center = (0.33155, 0.820, 0.188)`, `car_tilt_deg = 18.0`, `hub_y = -0.0115`).

CLI usage:
  blender.exe -b --factory-startup --python build_991_steering_column_interface.py -- <round_tag> <audit|fit|fitfast|all|export>
"""
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    TAU,
    add_cyl,
    add_lathe_c,
    add_rbox,
    cd,
    cmat,
    cp,
)
from int991_common import (
    TEX_CACHE_DIR,
    _height_to_normal_png,
    _make_pbr_mat,
)
from stage3_common import (
    FLAT_SIX_991_DIR,
    STAGE2_ROOT,
    STAGE3_ROOT,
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

SLUG = "14_steering_column_interface"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "int-steering-column-991.glb"
EXPORT_BLEND = BENCH_DIR / "int-steering-column-991.blend"
COL_TEX_DIR = TEX_CACHE_DIR / "steer_col_v1"
COL_TEX_DIR.mkdir(parents=True, exist_ok=True)

# Material slot indices (0..9) — verified directly from OEM photos (991.347.015.23 & 7PP.953.568.AP)
MAT_PA66_BLACK = 0     # Satin-matte black PA66-GF30 clockspring housing, lower square ECU base & tilt lever
MAT_TUBE_BLACK = 1     # Dark stamped-steel heavy U-channel dash mounting cradle frame (991.347.015.23)
MAT_STEEL_SPLINE = 2   # CNC-machined bright brushed steel telescoping upper tube & 28-tooth splined spindle
MAT_CAST_ALU = 3       # Bright die-cast silver aluminum ribbed outer steering column housing (991.347.015.23)
MAT_CAUTION_YELLOW = 4 # Bright OEM safety-yellow curved caution arc along bottom rim of 7PP.953.568.AP
MAT_RIBBON_AMBER = 5   # Warm amber-gold coiled flat spiral ribbon visible behind translucent 7PP.953.568.AP ring
MAT_DARK_CAVITY = 6    # Deep shadow cavity / connector pin socket interior
MAT_HARDWARE = 7       # Dark zinc/oxide Torx bolts & pivot pins
MAT_CONN_WHITE = 8     # Crisp OEM off-white/ivory 12-o'clock connector tower & OEM barcode label plates
MAT_STAMPED_STEEL = 9  # Warm gunmetal-grey stamped steel mounting bracket cradle frame (991.347.015.23)

# =============================================================================
# PARAMETRIC DIMENSIONS (calibrated simultaneously to 14_steering_column_interface
# 7-view refs AND exact 1:1 991.1 shroud/wheel measurements!)
# Canonical local space centered on shaft centerline (0, 0, z); shifted by
# (lx_off, hub_y, z_shift) when transforming to 991.1 Car Space!
# =============================================================================
P = {
    # Axial Z layout in canonical local frame (+Z = toward steering wheel, -Z = toward firewall)
    # Offset in car-space wheel frame: z_wheel = z_local + z_car_offset
    # With z_car_offset = -0.106:
    #   z_shaft_tip = +0.036  -> z_wheel = -0.070 (sits cleanly inside Steer991 splined bore!)
    #   z_cs_front  = +0.022  -> z_wheel = -0.084 (2.0 mm crisp clearance behind Steer991 hub -0.082!)
    #   z_cs_rear   = -0.024  -> z_wheel = -0.130 (extends 18mm inside shroud front mouth!)
    #   z_collar_r  = -0.068  -> z_wheel = -0.174 (steel upper bearing barrel)
    #   z_tube_rear = -0.208  -> z_wheel = -0.314 (collapsible black steel column tube)
    #   z_clevis_r  = -0.258  -> z_wheel = -0.364 (cast alu rear U-joint clevis, flush inside shroud!)
    "z_shaft_tip": 0.068,
    "z_cs_front": 0.020,
    "z_cs_mid": 0.004,
    "z_cs_rear": -0.014,
    "z_bearing_rear": -0.058,
    "z_clamp_front": -0.088,
    "z_clamp_rear": -0.152,
    "z_tube_rear": -0.214,
    "z_clevis_rear": -0.246,

    # Radial dimensions (metres, 1:1 OEM 991.1)
    "cs_r_outer": 0.0645,       # 129 mm OD clockspring drum (exact match to Steer991 R=0.0634..0.0672!)
    "cs_r_step": 0.0605,        # Front stepped dust-closing collar lip
    "cs_r_rotor": 0.0535,       # Rotating slip-ring face radius
    "cs_r_bore": 0.0245,        # Inner shaft clearance bore
    "shaft_r_spline": 0.0114,   # 22.8 mm OD splined steel spindle (clears Steer991 r_in=0.0126!)
    "shaft_r_shoulder": 0.0185, # Machined bearing shoulder behind spline
    "bearing_r": 0.0345,        # Brushed steel upper bearing barrel radius
    "tube_r": 0.0255,           # Black collapsible column jacket tube radius

    # Cast-aluminum twin-ear dash mounting bracket (tucked cleanly inside shroud |lx|<=0.078!)
    "brk_z": -0.124,
    "brk_span_x": 0.075,        # Outer ear half-width (150 mm total -> matches 02_ref_front!)
    "brk_y": 0.008,

    # Manual 4-way tilt/telescope locking lever (matches 03_ref_left / 02_ref_front / 06_ref_bottom!)
    "lev_pivot_z": -0.118,
    "lev_pivot_y": -0.042,
    "lev_x_off": 0.047,         # Offset cleanly to driver-right (+X_loc) per 02_ref_front & 06_ref_bottom!
    "lev_tip_z": -0.008,
    "lev_tip_y": -0.106,

    # Exact 991.1 Car Space installation pose (synced with `build_991_steering_v2.py`!)
    "car_center": (0.33155, 0.820, 0.188),
    "car_tilt_deg": 18.0,
    "wheel_lx_off": -0.0010,    # Splits 2 mm delta between Steer991 (0) and shroud (-0.002)
    "wheel_hub_y": -0.0115,     # Exact Steer991 hub_y
    "wheel_z_off": -0.1440,     # Places clockspring front cleanly behind V2 SportDesign hub (0 clash!)
}


# =============================================================================
# PROCEDURAL MICRO-GRAIN & BRUSHED METAL PBR TEXTURES
# =============================================================================
def _gen_pa66_grain_normal(path: Path) -> Path:
    if path.exists():
        return path
    rng = np.random.default_rng(99114)
    h = rng.normal(0.5, 0.14, (256, 256)).astype(np.float32)
    # Mild box blur for fine injection-molded PA66-GF30 pebble texture
    h = (
        h
        + np.roll(h, 1, 0) + np.roll(h, -1, 0)
        + np.roll(h, 1, 1) + np.roll(h, -1, 1)
    ) / 5.0
    _height_to_normal_png(h, strength=1.2, path=path)
    return path


def _gen_brushed_steel_normal(path: Path) -> Path:
    if path.exists():
        return path
    rng = np.random.default_rng(99115)
    rows = rng.normal(0.5, 0.16, (256, 1)).astype(np.float32)
    fine = rng.normal(0.0, 0.03, (256, 256)).astype(np.float32)
    h = np.clip(rows + fine, 0.0, 1.0)
    _height_to_normal_png(h, strength=1.4, path=path)
    return path


def _swatch_png(name: str, rgb01: tuple) -> Path:
    p = COL_TEX_DIR / f"swatch_{name}.png"
    r, g, b = [max(0, min(255, int(round(c * 255)))) for c in rgb01]
    Image.new("RGB", (16, 16), (r, g, b)).save(p)
    return p


def build_materials():
    n_pa66 = _gen_pa66_grain_normal(COL_TEX_DIR / "pa66_normal.png")
    n_steel = _gen_brushed_steel_normal(COL_TEX_DIR / "brushed_steel_normal.png")
    return [
        _make_pbr_mat("OEM991_SteerCol_PA66Black", (0.042, 0.044, 0.047), metallic=0.02, roughness=0.46, color_tex=_swatch_png("pa66", (0.09, 0.095, 0.10)), normal_tex=n_pa66, normal_strength=0.22),
        _make_pbr_mat("OEM991_SteerCol_CradleSteel", (0.28, 0.27, 0.25), metallic=0.46, roughness=0.42, color_tex=_swatch_png("cradle", (0.44, 0.43, 0.40)), normal_tex=n_steel, normal_strength=0.18),
        _make_pbr_mat("OEM991_SteerCol_SteelSpline", (0.64, 0.65, 0.67), metallic=0.52, roughness=0.24, color_tex=_swatch_png("spline", (0.76, 0.77, 0.79)), normal_tex=n_steel, normal_strength=0.20),
        _make_pbr_mat("OEM991_SteerCol_CastAlu", (0.68, 0.69, 0.71), metallic=0.46, roughness=0.34, color_tex=_swatch_png("alu", (0.78, 0.79, 0.81)), normal_tex=n_pa66, normal_strength=0.26),
        _make_pbr_mat("OEM991_SteerCol_CautionYellow", (0.92, 0.76, 0.04), metallic=0.0, roughness=0.32, color_tex=_swatch_png("yellow", (0.95, 0.82, 0.08))),
        _make_pbr_mat("OEM991_SteerCol_RibbonAmber", (0.76, 0.60, 0.22), metallic=0.18, roughness=0.26, color_tex=_swatch_png("amber", (0.82, 0.68, 0.30))),
        _make_pbr_mat("OEM991_SteerCol_Cavity", (0.010, 0.011, 0.013), metallic=0.0, roughness=0.85, color_tex=_swatch_png("cav", (0.04, 0.04, 0.05))),
        _make_pbr_mat("OEM991_SteerCol_Hardware", (0.14, 0.15, 0.16), metallic=0.48, roughness=0.36, color_tex=_swatch_png("hw", (0.26, 0.27, 0.29))),
        _make_pbr_mat("OEM991_SteerCol_ConnWhite", (0.86, 0.87, 0.85), metallic=0.0, roughness=0.34, color_tex=_swatch_png("white", (0.92, 0.92, 0.90))),
        _make_pbr_mat("OEM991_SteerCol_StampedSteel", (0.36, 0.34, 0.31), metallic=0.48, roughness=0.40, color_tex=_swatch_png("stamp", (0.52, 0.50, 0.46)), normal_tex=n_steel, normal_strength=0.18),
    ]


# =============================================================================
# GEOMETRY HELPERS (authoring in canonical upright frame: +X right, +Y up, +Z front)
# Mapped to Blender object space via lv(x, y, z) -> Vector((x, -z, y)) so:
#   Blender +X = +X_loc (driver right)
#   Blender -Y = +Z_loc (driver front, facing default front camera at az=0!)
#   Blender +Z = +Y_loc (12 o'clock up!)
# =============================================================================
def lv(x, y, z):
    return Vector((x, -z, y))


def ld(x, y, z):
    return Vector((x, -z, y)).normalized()


def lmat(pos, x_dir=(1, 0, 0), z_dir=(0, 0, 1)):
    x_v = ld(*x_dir)
    z_v = ld(*z_dir)
    y_v = z_v.cross(x_v).normalized()
    x_v = y_v.cross(z_v).normalized()
    p = lv(*pos)
    return Matrix((
        (x_v.x, y_v.x, z_v.x, p.x),
        (x_v.y, y_v.y, z_v.y, p.y),
        (x_v.z, y_v.z, z_v.z, p.z),
        (0.0,   0.0,   0.0,   1.0),
    ))


def add_lbox(bm, cx, cy, cz, hx, hy, hz, r=0.002, mat_idx=0, cuts=2, x_dir=(1, 0, 0), z_dir=(0, 0, 1)):
    m = lmat((cx, cy, cz), x_dir=x_dir, z_dir=z_dir)
    add_rbox(bm, hx, hy, hz, min(r, hx * 0.45, hy * 0.45, hz * 0.45), m, mat_idx=mat_idx, cuts=max(1, cuts))


def add_lcyl(bm, p0, p1, r0, r1, mat_idx=0, nseg=32, cap=True):
    add_cyl(bm, lv(*p0), lv(*p1), r0, r1, mat_idx=mat_idx, nseg=nseg, caps=(cap, cap))


def add_llathe(bm, prof_rz, center, axis=(0, 0, 1), mat_idx=0, nseg=48, closed=True):
    add_lathe_c(bm, prof_rz, lv(*center), ld(*axis), mat_idx=mat_idx, nseg=nseg, closed=closed)


def add_tube_local(bm, pts_local, radii, mat_idx=0, nseg=16, cap0=True, cap1=True):
    """Sweep a circular or smoothly varying cross-section tube along a list of local (x,y,z) points."""
    pts = [lv(*p) for p in pts_local]
    if isinstance(radii, (int, float)):
        rads = [float(radii)] * len(pts)
    else:
        rads = [float(r) for r in radii]
    rings = []
    prev_u = None
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_u is None:
            ref = Vector((1, 0, 0)) if abs(t.x) < 0.85 else Vector((0, 0, 1))
            u = (ref - t * ref.dot(t)).normalized()
        else:
            u = (prev_u - t * prev_u.dot(t)).normalized()
        v = t.cross(u).normalized()
        prev_u = u
        r = rads[i]
        ring = [bm.verts.new(p + (u * math.cos(TAU * k / nseg) + v * math.sin(TAU * k / nseg)) * r) for k in range(nseg)]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(nseg):
            kn = (k + 1) % nseg
            f = bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
            f.smooth = True
            f.material_index = mat_idx
    if cap0:
        f = bm.faces.new(list(reversed(rings[0])))
        f.smooth = False
        f.material_index = mat_idx
    if cap1:
        f = bm.faces.new(rings[-1])
        f.smooth = False
        f.material_index = mat_idx


def add_flat_bar_sweep(bm, pts_local, half_w, half_t, mat_idx=0):
    """Sweep a beveled rectangular flat bar (ideal for ergonomic curved steering column tilt lever)."""
    pts = [lv(*p) for p in pts_local]
    # Cross-section: 8-point chamfered rectangle in local (x_right, normal_in_yz)
    def sec_pts(hw, ht):
        c = min(hw, ht) * 0.34
        return [
            (-hw + c, -ht), (hw - c, -ht), (hw, -ht + c), (hw, ht - c),
            (hw - c, ht), (-hw + c, ht), (-hw, ht - c), (-hw, -ht + c),
        ]
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        # Keep width strictly along X (Blender +X), thickness perpendicular in YZ plane
        u = Vector((1, 0, 0))
        v = t.cross(u).normalized()
        u = v.cross(t).normalized()
        hw = half_w[i] if isinstance(half_w, (list, tuple)) else half_w
        ht = half_t[i] if isinstance(half_t, (list, tuple)) else half_t
        ring = [bm.verts.new(p + u * sx + v * sy) for sx, sy in sec_pts(hw, ht)]
        rings.append(ring)
    n = len(rings[0])
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            kn = (k + 1) % n
            f = bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
            f.smooth = True
            f.material_index = mat_idx
    f0 = bm.faces.new(list(reversed(rings[0]))); f0.smooth = False; f0.material_index = mat_idx
    f1 = bm.faces.new(rings[-1]); f1.smooth = False; f1.material_index = mat_idx


def finalize_mesh(name, bm, mats, sharp_deg=44.0):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    # Apply box-projected UVs so procedural PBR normal maps render cleanly with zero stretching
    bm_uv = bmesh.new()
    bm_uv.from_mesh(me)
    uv_layer = bm_uv.loops.layers.uv.verify()
    scale = 6.0
    for f in bm_uv.faces:
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for lp in f.loops:
            co = lp.vert.co
            if ax == 0:
                lp[uv_layer].uv = (co.y * scale, co.z * scale)
            elif ax == 1:
                lp[uv_layer].uv = (co.x * scale, co.z * scale)
            else:
                lp[uv_layer].uv = (co.x * scale, co.y * scale)
    bm_uv.to_mesh(me)
    bm_uv.free()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    mod = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    return obj


# =============================================================================
# 1. CLOCKSPRING / STEERING ANGLE SENSOR (7PP.953.568.AP — rebuilt from OEM photos!)
# =============================================================================
def build_clockspring_sas(mats):
    bm = bmesh.new()
    zf = P["z_cs_front"]
    zm = P["z_cs_mid"]
    zr = P["z_cs_rear"]
    r_out = P["cs_r_outer"]
    r_step = P["cs_r_step"]
    r_rot = P["cs_r_rotor"]
    r_bore = P["cs_r_bore"]

    # Main stepped circular matte-black PA66-GF30 clockspring stator drum (7PP.953.568.AP)
    prof = [
        (r_bore, zr),
        (r_out - 0.002, zr),
        (r_out, zr + 0.003),
        (r_out, zm - 0.002),
        (r_out - 0.0018, zm),
        (r_out, zm + 0.002),
        (r_out, zf - 0.006),
        (r_step, zf - 0.004),
        (r_step, zf - 0.001),
        (r_rot + 0.002, zf),
        (r_rot, zf),
        (r_rot, zf - 0.0048),
        (r_bore + 0.006, zf - 0.0048),
        (r_bore + 0.006, zf - 0.0005),
        (r_bore, zf - 0.0005),
    ]
    add_llathe(bm, prof, (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_PA66_BLACK, nseg=64, closed=True)

    # Signature Rectangular Lower ECU & Harness Connector Base Block merged seamlessly at 6-o'clock
    # (exact silhouette of 7PP.953.568.AP in `clockspring_01_front_face` & `clockspring_03_rear_ports`!)
    add_lbox(bm, 0.0, -0.044, 0.5 * (zr + zf - 0.005), 0.056, 0.025, 0.5 * (zf - zr - 0.005), r=0.003, mat_idx=MAT_PA66_BLACK, cuts=2)
    # Twin recessed multi-pin rear harness ports along bottom edge of lower ECU block (`03_rear_ports.jpg`!)
    for sx_p in (-0.032, +0.032):
        add_lbox(bm, sx_p, -0.062, zr + 0.006, 0.016, 0.007, 0.007, r=0.001, mat_idx=MAT_PA66_BLACK, cuts=1)
        add_lbox(bm, sx_p, -0.063, zr + 0.002, 0.013, 0.0045, 0.004, r=0.0006, mat_idx=MAT_DARK_CAVITY, cuts=1)
    # Side white OEM barcode label plate on left flank (`7PP.953.568.AP` in `01_front_face` & `02_side_label`!)
    add_lbox(bm, -0.057, -0.016, zm + 0.004, 0.005, 0.015, 0.010, r=0.001, mat_idx=MAT_PA66_BLACK, cuts=1)
    add_lbox(bm, -0.061, -0.016, zm + 0.006, 0.0015, 0.012, 0.007, r=0.0004, mat_idx=MAT_CONN_WHITE, cuts=1)
    # Lower front barcode plate (`2832329` at 6-o'clock in `01_front_face`!)
    add_lbox(bm, 0.0, -0.066, zf - 0.005, 0.014, 0.0045, 0.0015, r=0.0004, mat_idx=MAT_CONN_WHITE, cuts=1)

    # Signature Coiled Amber-Gold Flat Spiral Ribbon Track visible behind translucent front cover (`01_front_face` & `04_iso_ribbon`!)
    for r_coil in (r_bore + 0.010, r_bore + 0.015, r_bore + 0.020, r_bore + 0.025):
        add_llathe(
            bm,
            [(r_coil - 0.0014, zf - 0.0046), (r_coil + 0.0014, zf - 0.0046), (r_coil + 0.0014, zf - 0.0016), (r_coil - 0.0014, zf - 0.0016)],
            (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_RIBBON_AMBER, nseg=56, closed=True,
        )
    # Dark channel floor behind spiral ribbon
    add_llathe(
        bm,
        [(r_bore + 0.007, zf - 0.0048), (r_rot - 0.001, zf - 0.0048), (r_rot - 0.001, zf - 0.0041), (r_bore + 0.007, zf - 0.0041)],
        (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_DARK_CAVITY, nseg=48, closed=True,
    )

    # Signature Curved BRIGHT SAFETY-YELLOW Caution Arc Label along 6-o'clock front rim (`01_front_face`!)
    for k in range(11):
        ang = math.radians(-135.0 + k * 9.0)
        ca, sa = math.cos(ang), math.sin(ang)
        rm = r_rot - 0.0045
        add_lbox(
            bm, rm * ca, rm * sa, zf - 0.0006,
            0.0048, 0.0062, 0.0012, r=0.0004, mat_idx=MAT_CAUTION_YELLOW, cuts=1,
            x_dir=(ca, sa, 0), z_dir=(0, 0, 1),
        )

    # Signature 12 o'clock OFF-WHITE/IVORY Rectangular Front Airbag/MFSW Connector Tower (`01_front_face` & `04_iso_ribbon`!)
    yx, yy = 0.004, 0.041
    add_lbox(bm, yx, yy, zf + 0.0050, 0.0098, 0.0082, 0.0095, r=0.0016, mat_idx=MAT_CONN_WHITE, cuts=2)
    add_lbox(bm, yx, yy + 0.0072, zf + 0.0068, 0.0070, 0.0020, 0.0062, r=0.0008, mat_idx=MAT_CONN_WHITE, cuts=1)
    for ix in (-1, 0, 1):
        add_lbox(bm, yx + ix * 0.0042, yy - 0.0005, zf + 0.0132, 0.0014, 0.0026, 0.0018, r=0.0003, mat_idx=MAT_DARK_CAVITY, cuts=1)
        add_lcyl(bm, (yx + ix * 0.0042, yy - 0.0005, zf + 0.010), (yx + ix * 0.0042, yy - 0.0005, zf + 0.0138), 0.0007, 0.0007, MAT_STEEL_SPLINE, nseg=8)

    # 10 o'clock Small Black Side Alignment Indexing Pin & 4 Rear Mounting Lugs
    add_lcyl(bm, (-0.026, 0.036, zf - 0.002), (-0.026, 0.036, zf + 0.009), 0.0040, 0.0036, MAT_PA66_BLACK, nseg=14)
    for ang_deg in (38, 142, 218, 322):
        ang = math.radians(ang_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        rl = r_out + 0.0045
        add_lcyl(bm, (rl * ca, rl * sa, zr + 0.003), (rl * ca, rl * sa, zr + 0.013), 0.0060, 0.0060, MAT_PA66_BLACK, nseg=16)
        add_lcyl(bm, (rl * ca, rl * sa, zr + 0.001), (rl * ca, rl * sa, zr + 0.0145), 0.0028, 0.0028, MAT_HARDWARE, nseg=12)

    return finalize_mesh("SteerCol991__clockspring_sas", bm, mats)


# =============================================================================
# 2. DIE-CAST SILVER ALUMINUM COLUMN HOUSING & STAMPED-STEEL CRADLE (991.347.015.23)
# =============================================================================
def build_shroud_collar_carrier(mats):
    bm = bmesh.new()
    zr = P["z_cs_rear"]
    zb = P["z_bearing_rear"]
    zcf = P["z_clamp_front"]
    zcr = P["z_clamp_rear"]
    r_b = P["bearing_r"]

    # Stepped rear combination switch carrier flange seating cleanly behind clockspring
    add_llathe(
        bm,
        [
            (r_b - 0.002, zr - 0.010),
            (0.056, zr - 0.010),
            (0.059, zr - 0.003),
            (0.059, zr + 0.003),
            (r_b - 0.002, zr + 0.003),
        ],
        (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_PA66_BLACK, nseg=48, closed=True,
    )

    # Bright Die-Cast Silver Aluminum Ribbed Steering Column Outer Housing (`991.347.015.23` — NOT black!)
    # Runs from upper bearing collar cleanly rearward across the telescoping guide body!
    add_llathe(
        bm,
        [
            (0.022, zcr - 0.052),
            (0.0295, zcr - 0.052),
            (0.0315, zcr - 0.044),
            (0.0315, zcf + 0.018),
            (r_b, zb + 0.004),
            (r_b + 0.002, zr - 0.008),
            (r_b + 0.002, zr + 0.002),
            (0.022, zr + 0.002),
        ],
        (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_CAST_ALU, nseg=44, closed=True,
    )
    # Prominent longitudinal cast-aluminum stiffening fins & upper guide rails (`column_01_front_left_34` & `column_03_front_right_34`!)
    for sx in (-1.0, 1.0):
        add_lbox(bm, sx * 0.031, 0.012, 0.5 * (zcr - 0.030 + zcf + 0.010), 0.0065, 0.012, 0.058, r=0.0025, mat_idx=MAT_CAST_ALU, cuts=2)
    add_lbox(bm, 0.0, 0.033, 0.5 * (zcr - 0.020 + zcf + 0.008), 0.012, 0.0055, 0.052, r=0.002, mat_idx=MAT_CAST_ALU, cuts=2)

    # Heavy Stamped-Steel U-Channel Dash Crossbeam Mounting Cradle Frame with 4 Mounting Ears (`column_01..04`!)
    # Strictly stays inside shroud width (|lx| <= 0.074 m -> 0 clash!)
    bz = P["brk_z"]
    by = P["brk_y"]
    # Central stamped-steel U-saddle embracing the cast-aluminum column jacket
    add_lbox(bm, 0.0, by + 0.020, bz, 0.040, 0.010, 0.052, r=0.003, mat_idx=MAT_STAMPED_STEEL, cuts=2)
    for sx in (-1.0, 1.0):
        # Side vertical walls of U-channel bracket frame
        add_lbox(bm, sx * 0.040, by - 0.004, bz, 0.005, 0.028, 0.052, r=0.002, mat_idx=MAT_STAMPED_STEEL, cuts=2)
        # Front & rear flared mounting bolt ears (4-point dash mount seen in `column_01` & `column_04`!)
        for dz_ear in (-0.038, +0.038):
            add_lbox(bm, sx * 0.056, by + 0.016, bz + dz_ear, 0.018, 0.0055, 0.014, r=0.003, mat_idx=MAT_STAMPED_STEEL, cuts=2)
            add_lcyl(bm, (sx * 0.060, by + 0.009, bz + dz_ear), (sx * 0.060, by + 0.023, bz + dz_ear), 0.0058, 0.0058, MAT_DARK_CAVITY, nseg=14)
    # White OEM `*991.347.015.23*` barcode label on lower cross-strap of stamped steel cradle (`column_05_oem_label`!)
    add_lbox(bm, 0.0, by - 0.032, bz, 0.032, 0.0035, 0.018, r=0.001, mat_idx=MAT_STAMPED_STEEL, cuts=1)
    add_lbox(bm, 0.0, by - 0.0358, bz, 0.024, 0.0010, 0.011, r=0.0003, mat_idx=MAT_CONN_WHITE, cuts=1)

    return finalize_mesh("SteerCol991__shroud_collar_carrier", bm, mats)


# =============================================================================
# 3. TELESCOPING MACHINED STEEL TUBE, 28-TOOTH SPLINED SPINDLE & LOWER SPLINED STUB
#    (991.347.015.23 — rebuilt directly from real OEM photos!)
# =============================================================================
def build_splined_shaft_tube(mats):
    bm = bmesh.new()
    ztip = P["z_shaft_tip"]
    zf = P["z_cs_front"]
    zb = P["z_bearing_rear"]
    ztr = P["z_tube_rear"]
    zcl = P["z_clevis_rear"]
    rs = P["shaft_r_spline"]

    # 3A. CNC-Machined Bright Silver Steel Steering Spindle + 28-Tooth Spline Engaging Steer991 Rear Hub Bore!
    #     (Clean chamfered stepped steel nose — removed fictional mid-shaft gold circlip!)
    prof_sp = [
        (0.0060, zb - 0.030),
        (P["shaft_r_shoulder"] + 0.003, zb - 0.030),
        (P["shaft_r_shoulder"] + 0.003, zf + 0.002),
        (rs + 0.0040, zf + 0.005),
        (rs + 0.0040, zf + 0.011),
        (rs, zf + 0.012),
        (rs, ztip - 0.003),
        (rs - 0.0016, ztip),
        (0.0068, ztip),
        (0.0068, ztip - 0.016),
        (0.0060, ztip - 0.018),
    ]
    add_llathe(bm, prof_sp, (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_STEEL_SPLINE, nseg=40, closed=True)
    add_lcyl(bm, (0, 0, ztip - 0.016), (0, 0, ztip - 0.002), 0.0064, 0.0064, MAT_DARK_CAVITY, nseg=20)
    # 28 crisp machined external spline teeth around spindle nose (`column_01` & `column_02`!)
    n_teeth = 28
    for k in range(n_teeth):
        ang = TAU * k / n_teeth
        ca, sa = math.cos(ang), math.sin(ang)
        add_lbox(
            bm, (rs + 0.0005) * ca, (rs + 0.0005) * sa, 0.5 * (zf + 0.013 + ztip - 0.003),
            0.0009, 0.00075, 0.5 * (ztip - zf - 0.016),
            r=0.0002, mat_idx=MAT_STEEL_SPLINE, cuts=1, x_dir=(ca, sa, 0), z_dir=(0, 0, 1),
        )

    # 3B. Bright Machined Silver Steel Telescoping Inner/Outer Column Barrel + Keyway Collar (`column_02_rear_right_34`!)
    add_llathe(
        bm,
        [
            (0.014, ztr - 0.006),
            (0.0225, ztr - 0.006),
            (0.0245, ztr + 0.004),
            (0.0245, zb + 0.004),
            (0.014, zb + 0.004),
        ],
        (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_STEEL_SPLINE, nseg=40, closed=True,
    )
    # Stamped rectangular telescoping lock keyway saddle block on upper steel barrel (`column_02_rear_right_34`!)
    add_lbox(bm, 0.0, 0.025, 0.5 * (zb + ztr) + 0.015, 0.0085, 0.0055, 0.028, r=0.0015, mat_idx=MAT_CAST_ALU, cuts=1)

    # 3C. Rear Bright Machined Silver Steel Splined Lower Shaft Stub (`column_01` & `column_04` — NO fake clevis fork!)
    #     Mates cleanly straight into Upper Cardan U-Joint #1 of `991.347.023.03`!
    add_llathe(
        bm,
        [
            (0.001, zcl),
            (0.0110, zcl),
            (0.0120, zcl + 0.004),
            (0.0120, ztr - 0.016),
            (0.0175, ztr - 0.012),
            (0.0230, ztr - 0.004),
            (0.0230, ztr + 0.012),
            (0.001, ztr + 0.012),
        ],
        (0, 0, 0), axis=(0, 0, 1), mat_idx=MAT_STEEL_SPLINE, nseg=36, closed=True,
    )
    # 18 lower shaft spline ridges visible at rear end (`column_01_front_left_34`!)
    for k in range(18):
        ang = TAU * k / 18.0
        ca, sa = math.cos(ang), math.sin(ang)
        add_lbox(
            bm, 0.0124 * ca, 0.0124 * sa, 0.5 * (zcl + 0.004 + ztr - 0.020),
            0.0008, 0.0008, 0.5 * (ztr - zcl - 0.026),
            r=0.0002, mat_idx=MAT_STEEL_SPLINE, cuts=1, x_dir=(ca, sa, 0), z_dir=(0, 0, 1),
        )

    return finalize_mesh("SteerCol991__splined_shaft_tube", bm, mats)


# =============================================================================
# 4. MANUAL 4-WAY STEERING COLUMN TILT/TELESCOPE LOCKING LEVER (991.347.821.xx)
#    + UNDERSIDE LOWER-SHROUD RECESS CLOSEOUT HOUSING
# =============================================================================
def build_tilt_adjust_lever(mats, car_centered: bool = False):
    bm = bmesh.new()
    pz = P["lev_pivot_z"]
    py = P["lev_pivot_y"]
    lx_o = -0.001 if car_centered else P["lev_x_off"]
    lx_root = -0.001 if car_centered else 0.020
    tz = P["lev_tip_z"]
    ty = P["lev_tip_y"]

    # 4A. Lower Clamping Cam Block & Pivot Clevis under Mid-Column (matches 03_ref_left / 04_ref_right / 06_ref_bottom!)
    add_lbox(bm, 0.0, py + 0.008, pz, 0.023, 0.017, 0.024, r=0.004, mat_idx=MAT_PA66_BLACK, cuts=2)
    # Horizontal pivot shaft + machined steel locking nut visible on left/right sides!
    add_lcyl(bm, (-0.029, py, pz), (0.036, py, pz), 0.0105, 0.0105, MAT_PA66_BLACK, nseg=20)
    add_lcyl(bm, (-0.032, py, pz), (0.042, py, pz), 0.0052, 0.0052, MAT_HARDWARE, nseg=16)
    add_lcyl(bm, (-0.026, py, pz - 0.020), (-0.026, py, pz + 0.018), 0.0038, 0.0038, MAT_HARDWARE, nseg=12)

    # 4B. Ergonomic Curved Matte-Black PA66 Manual Tilt/Telescope Locking Lever Arm + Thumb Paddle!
    arm_pts = [
        (lx_root,                             py,         pz),
        (lx_root + (lx_o - lx_root) * 0.20,   py - 0.020, pz + 0.018),
        (lx_root + (lx_o - lx_root) * 0.50,   py - 0.045, pz + 0.038),
        (lx_o,                                ty + 0.012, pz + 0.062),
        (lx_o,                                ty + 0.002, tz - 0.020),
        (lx_o,                                ty,         tz),
    ]
    arm_hw = [0.0075, 0.0070, 0.0065, 0.0065, 0.0072, 0.0080]
    arm_ht = [0.0085, 0.0072, 0.0062, 0.0055, 0.0050, 0.0048]
    add_flat_bar_sweep(bm, arm_pts, arm_hw, arm_ht, mat_idx=MAT_PA66_BLACK)

    # Pivot knuckle sleeve wrapping lever root
    add_lcyl(bm, (lx_root - 0.011, py, pz), (lx_root + 0.011, py, pz), 0.0125, 0.0125, MAT_PA66_BLACK, nseg=24)
    add_lcyl(bm, (lx_root + 0.010, py, pz), (lx_root + 0.014, py, pz), 0.0062, 0.0062, MAT_HARDWARE, nseg=16)

    # Ergonomic flared rounded thumb paddle tip (matches 00_ref_hero, 02_ref_front, 03_ref_left, 06_ref_bottom!)
    paddle_hw = 0.0195 if car_centered else 0.0145
    add_lbox(bm, lx_o, ty - 0.002, tz + 0.012, paddle_hw, 0.0072, 0.0185, r=0.0055, mat_idx=MAT_PA66_BLACK, cuts=3)
    # Subtle tactile grip indent ridge on underside of thumb paddle
    add_lbox(bm, lx_o, ty - 0.0085, tz + 0.012, paddle_hw * 0.72, 0.0018, 0.0125, r=0.0010, mat_idx=MAT_DARK_CAVITY, cuts=1)

    return finalize_mesh("SteerCol991__tilt_adjust_lever", bm, mats)


def build_all(include_car_closeout: bool = False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_materials()
    objs = [
        build_clockspring_sas(mats),
        build_shroud_collar_carrier(mats),
        build_splined_shaft_tube(mats),
        build_tilt_adjust_lever(mats, car_centered=include_car_closeout),
    ]
    if include_car_closeout:
        # Append flush matte-black underside dust-pocket seal plate sealing `part_009`'s rectangular cutout
        # (ly_wheel = -0.088 -> ly_local = -0.0765, z_wheel in [-0.356, -0.194] -> z_local in [-0.252, -0.090])
        # AND a contoured front dust-skirt collar bridging interior_063 & part_009 into the clockspring!
        bm = bmesh.new()
        bm.from_mesh(objs[3].data)
        add_lbox(bm, -0.001, -0.0755, -0.172, 0.052, 0.0055, 0.084, r=0.002, mat_idx=MAT_PA66_BLACK, cuts=2)
        add_llathe(
            bm,
            [
                (0.058, -0.016),
                (0.0665, -0.016),
                (0.0655, 0.012),
                (0.0620, 0.018),
                (0.058, 0.018),
            ],
            (-0.001, 0.0, 0.0), axis=(0, 0, 1), mat_idx=MAT_PA66_BLACK, nseg=56, closed=True,
        )
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(objs[3].data)
        bm.free()
        objs[3].data.update()
    return objs, mats


def transform_objs_to_car_space(objs):
    """Apply exact rigid transform from canonical local frame to 1:1 991.1 Car Space,
    coaxial with `int-steering-991.glb` (`car_center`, `car_tilt_deg = 18.0`)."""
    # Step 1: Shift canonical shaft origin to steering wheel local frame (lx_off, hub_y, wheel_z_off)
    # Remember Blender local coords are (x_loc, -z_loc, y_loc)!
    shift_bl = Matrix.Translation(Vector((P["wheel_lx_off"], -P["wheel_z_off"], P["wheel_hub_y"])))

    # Step 2: Identical rigid transform as `build_991_steering_v2.py`!
    cx, cy, cz = P["car_center"]
    tilt = math.radians(P["car_tilt_deg"])
    ct, st = math.cos(tilt), math.sin(tilt)

    def cvec(x, y, z):
        return Vector((x, -z, y))

    origin_bl = cvec(cx, cy, cz)
    col_x = cvec(-1.0, 0.0, 0.0)
    col_y = cvec(0.0, ct, st)
    col_z = cvec(0.0, st, -ct)

    M_car = Matrix((
        (col_x.x, -col_z.x, col_y.x, origin_bl.x),
        (col_x.y, -col_z.y, col_y.y, origin_bl.y),
        (col_x.z, -col_z.z, col_y.z, origin_bl.z),
        (0.0,     0.0,      0.0,     1.0),
    ))
    M = M_car @ shift_bl
    for o in objs:
        o.data.transform(M)
        o.data.update()


def _build_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-64, -56, -48, -40, 40, 48, 56, 64] if fast else list(range(-72, 76, 8))
    hero_el = (12, 20, 28, 36) if fast else (8, 16, 24, 32, 40)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["left"]["az"] = (-96, -90, -84, 84, 90, 96)
    specs["right"]["az"] = (84, 90, 96, -96, -90, -84)
    specs["top"]["roll"] = (0, 180)
    specs["bottom"]["roll"] = (0, 180)
    if fast:
        for k in ("rear", "front", "left", "right"):
            specs[k]["el"] = (-2, 0, 2)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (88, 90) if k == "top" else (-90, -88)
            specs[k]["lens"] = (120,)
    return specs


def export_car_space_glb():
    """Rebuild with Car-Space closeout skirt & underside pocket, transform to 1:1 991.1 Car Space,
    and export production PBR GLB."""
    objs, _ = build_all(include_car_closeout=True)
    transform_objs_to_car_space(objs)
    EXPORT_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(EXPORT_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    print(f"EXPORTED_CAR_SPACE_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "r1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    objs, mats = build_all(include_car_closeout=False)

    if mode == "audit":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"],
            "triangles": rep["triangles"],
            "floating_groups": rep["floating_groups"],
            "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
            "bad_scale": rep.get("bad_scale", []),
        }))
        return

    if mode == "export":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        export_car_space_glb()
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        specs = _build_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        t0 = time.time()
        rep = audit_assembly(objs, out_dir=str(OUT_DIR), gap_tol=0.012, symmetry_axis="X")
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        fit_dir = OUT_DIR / round_tag
        if not (fit_dir / "camera_fit.json").exists():
            specs = _build_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(fit_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, fit_dir, OUT_DIR / f"progress_{round_tag}.jpg")

        studio_dir = OUT_DIR / "final_studio_7views"
        studio_dir.mkdir(parents=True, exist_ok=True)
        with gpu_lock():
            bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
            verts = gather_verts(objs)
            setup_cycles(96, res=(960, 720))
            stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.72)
            views = load_fitted_views(str(fit_dir), {}, margin=0.05, add_missing=True)
            floor_obj = bpy.data.objects.get("Floor")
            for vn, (d, kw) in views.items():
                if floor_obj is not None:
                    floor_obj.hide_render = (vn in ("top", "bottom") or abs(float(d[2])) > 0.85 or float(d[2]) < 0.02)
                out_png = studio_dir / f"studio_{vn}.png"
                render_view(stage, verts, d, str(out_png), nogrid=True, **kw)
                print(f"RENDERED {out_png}")
            if floor_obj is not None:
                floor_obj.hide_render = False

        compose_final_studio_sheet(
            SLUG, REFS_DIR, studio_dir, fit_dir / "camera_fit.json",
            OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
        )
        export_car_space_glb()
        print(f"ALL_DONE elapsed={time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
