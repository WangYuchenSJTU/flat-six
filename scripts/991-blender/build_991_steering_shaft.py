# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, LHD PR 098) Lower Steering Column Extension,
Telescopic Intermediate Steering Shaft with Dual Cardan U-Joints (991.347.023.03 / 991.347.024.03)
and Firewall Sealing Bellows Boot with 3-Bolt Triangular Flange (991.347.037.02).

Follows the full 7-view reference-guided Blender pipeline (`blender-ref-modeling`):
  - Canonical 7-view fit & Cycles 2K studio render (`fit` / `fitfast` / `all`) against
    `C:/Users/Admin/Pictures/991_chassis_stage2_7views/17_steering_intermediate_shaft/refs/`
  - Real 1:1 991.1 Car-Space articulated export (`export`) bridging:
      Upper steering column clevis (`SteerCol991__splined_shaft_tube` front end `(+0.333, +0.695, +0.549)`)
      -> Upper collapsible column extension + dash firewall support bracket
      -> Upper Cardan Universal Joint #1 (`(+0.333, +0.610, +0.810)`)
      -> Firewall Sealing Bellows Boot & 3-Bolt Triangular Flange (`(+0.314, +0.546, +0.904)`, aligned to Ø74mm BIW hole)
      -> Telescopic Satin-Black Sleeve + Machined Steel Double-D Intermediate Shaft
      -> Lower Cardan Universal Joint #2 & M8x30 Torx Pinch-Bolt Yoke (`(+0.236, +0.308, +1.285)`)
      -> LHD EPS Steering Rack Pinion Input (`Front_Subframe_Steering`, `991.347.011.14`)

2 Clean FlatSix-selectable OEM-bound meshes (merged into `suspension-991.glb` so visible in X-Ray!):
  1. `Steering_Column_Lower_Shaft_991` (991.347.023.03 / 991.347.024.03 / WHT.004.955.A)
  2. `Steering_Firewall_Boot_991`      (991.347.037.02)

CLI usage:
  blender.exe -b --factory-startup --python build_991_steering_shaft.py -- <round_tag> <audit|fit|fitfast|all|export>
"""
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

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

SLUG = "17_steering_intermediate_shaft"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = BENCH_DIR / "steering-shaft-991.glb"
EXPORT_BLEND = BENCH_DIR / "steering-shaft-991.blend"
TEX_DIR = BENCH_DIR / "textures_17_steering_shaft"

# Extra material slots appended to build_oem_materials()
MAT_EXTRUDED_ALU = 12  # Bright natural extruded silver aluminum telescoping steering shaft tube (991.347.023.03)
MAT_FORGED_YOKE = 13   # Bright satin-silver forged aluminum Cardan U-joint yokes (991.347.023.03)
MAT_BOOT_EPDM = 14     # Deep matte-black molded >CR< chloroprene rubber 5-pleat firewall bellows (991.347.037.02)
MAT_WHITE_BUSHING = 15 # Bright off-white nylon/PTFE inner glide bushing collar inside 991.347.037.02 boot
MAT_OEM_LABEL = 16     # White OEM barcode specification sticker (991.347.023.03) on flat face of shaft tube


def build_shaft_materials():
    mats = build_oem_materials()
    mats.extend([
        _make_oem_mat("Steer991_ExtrudedAlu", (0.64, 0.66, 0.68), (0.78, 0.80, 0.82), 0.62, 0.24, 0.34, 180.0, 0.03, 0.60),
        _make_oem_mat("Steer991_ForgedYoke", (0.60, 0.61, 0.63), (0.74, 0.75, 0.77), 0.60, 0.28, 0.38, 180.0, 0.05, 0.58),
        _make_oem_mat("Steer991_BootCR", (0.015, 0.016, 0.018), (0.026, 0.028, 0.031), 0.00, 0.56, 0.70, 240.0, 0.05, 0.44),
        _make_oem_mat("Steer991_WhiteBushing", (0.84, 0.85, 0.83), (0.92, 0.93, 0.91), 0.00, 0.34, 0.44, 140.0, 0.01, 0.50),
        _make_oem_mat("Steer991_OemLabel", (0.88, 0.89, 0.90), (0.95, 0.96, 0.96), 0.00, 0.42, 0.50, 120.0, 0.005, 0.50),
    ])
    return mats


# =============================================================================
# CANONICAL PARAMETERS (measured directly from 17_steering_intermediate_shaft/refs/split_manifest.json:
#   LEFT: 329x100 (L/H=3.290), TOP: 329x118 (L/W=2.788), REAR/FRONT: 136x158)
# Canonical frame: shaft runs along Blender +Y from y=0.000 (lower rack end) to y=0.330 (upper column end);
# +Z = up (top ear of triangular flange); +X = right.
# =============================================================================
P = {
    "L": 0.330,
    # Left (lower) U-joint (y = 0.000..0.079)
    "uj1_y": 0.043,
    # Exposed silver double-D shaft (y = 0.072..0.124)
    "dd_y0": 0.070,
    "dd_y1": 0.124,
    "dd_r": 0.0096,
    # Satin-black telescopic sleeve (y = 0.120..0.200)
    "slv_y0": 0.120,
    "slv_y1": 0.202,
    "slv_r": 0.0168,
    # Stainless clamp + 5-pleat EPDM bellows boot (y = 0.200..0.248)
    "boot_y0": 0.200,
    "boot_y1": 0.248,
    # 3-bolt rounded-triangular aluminum firewall flange (y = 0.246..0.255)
    "flg_y0": 0.246,
    "flg_y1": 0.255,
    "flg_ear_r": 0.0445,   # Tighter 3-ear pitch matching REAR/FRONT cyan corner diff!
    "flg_pad_r": 0.0125,   # Rounded ear radius around each M6 hole
    # Right (upper) U-joint (y = 0.255..0.330)
    "uj2_y": 0.292,
}


def _frame_from_axis(origin: Vector, axis_z: Vector, up_hint: Vector = Vector((0, 0, 1))) -> Matrix:
    """Build right-handed Blender 4x4 matrix whose local +Z aligns with `axis_z` and local +Y ~ `up_hint`."""
    z = axis_z.normalized()
    up = up_hint.normalized()
    if abs(z.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    x = up.cross(z).normalized()
    y = z.cross(x).normalized()
    m = Matrix((
        (x.x, y.x, z.x, origin.x),
        (x.y, y.y, z.y, origin.y),
        (x.z, y.z, z.z, origin.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return m


def _add_cardan_ujoint(bm, center: Vector, axis_in: Vector, axis_out: Vector,
                       up_hint: Vector = Vector((0, 0, 1)),
                       pinch_on_in: bool = True, pinch_on_out: bool = False,
                       pinch_dir_sign: float = -1.0, scale: float = 1.0):
    """Build an authentic forged Porsche Cardan Universal Joint (double-ear yokes + needle-bearing spider cross
    + slotted splined clamping sleeve & M8x30 Torx pinch bolt) articulated smoothly between `axis_in` and `axis_out`!
    `axis_in` points INTO `center`; `axis_out` points OUT OF `center`."""
    s = scale
    # Bisector frame for spider cross
    ax_mid = (axis_in.normalized() + axis_out.normalized())
    if ax_mid.length < 1e-4:
        ax_mid = axis_in.normalized()
    m_in = _frame_from_axis(center, axis_in, up_hint)
    m_out = _frame_from_axis(center, axis_out, up_hint)
    m_mid = _frame_from_axis(center, ax_mid, up_hint)

    # 1. Central Cardan Spider Cross & 4 Pressed-Steel Needle Bearing Caps (orthogonal in m_mid X and Y!)
    r_trun = 0.0072 * s
    h_span = 0.0175 * s
    # Cross trunnion bar along X (mates to `in` fork ears) and along Y (mates to `out` fork ears)
    p_x0 = m_mid @ Vector((-h_span, 0, 0))
    p_x1 = m_mid @ Vector((+h_span, 0, 0))
    p_y0 = m_mid @ Vector((0, -h_span, 0))
    p_y1 = m_mid @ Vector((0, +h_span, 0))
    add_cyl(bm, p_x0, p_x1, r_trun, r_trun, MAT_DARK_STEEL, nseg=16)
    add_cyl(bm, p_y0, p_y1, r_trun, r_trun, MAT_DARK_STEEL, nseg=16)
    # Central forged cross block
    add_rbox(bm, 0.0085 * s, 0.0085 * s, 0.0085 * s, 0.002 * s, m_mid, MAT_DARK_STEEL, cuts=1)
    # 4 Needle-bearing end caps proud of fork ears
    for p0, p1 in ((p_x0, p_x1), (p_y0, p_y1)):
        u = (p1 - p0).normalized()
        add_cyl(bm, p0 - u * (0.003 * s), p0 + u * (0.004 * s), 0.0092 * s, 0.0092 * s, MAT_HARDWARE, nseg=18)
        add_cyl(bm, p1 - u * (0.004 * s), p1 + u * (0.003 * s), 0.0092 * s, 0.0092 * s, MAT_HARDWARE, nseg=18)

    # 2. Input-side Yoke (`-Z` along m_in, fork ears on ±X of m_in!)
    def _build_yoke_half(m_side: Matrix, dir_z: float, ear_axis: str, has_pinch: bool):
        # Twin sculpted fork ears embracing spider bearing caps
        ear_off = 0.0165 * s
        for es in (-1.0, 1.0):
            if ear_axis == "X":
                e_pos = Vector((es * ear_off, 0.0, dir_z * 0.007 * s))
                ear_m = m_side @ Matrix.Translation(e_pos)
                add_rbox(bm, 0.0042 * s, 0.0115 * s, 0.0145 * s, 0.0025 * s, ear_m, MAT_FORGED_YOKE, cuts=2)
                # Round bearing eye boss at spider center
                p_e0 = m_side @ Vector((es * (ear_off - 0.004 * s), 0.0, 0.0))
                p_e1 = m_side @ Vector((es * (ear_off + 0.0045 * s), 0.0, 0.0))
                add_cyl(bm, p_e0, p_e1, 0.0118 * s, 0.0118 * s, MAT_FORGED_YOKE, nseg=20)
            else:
                e_pos = Vector((0.0, es * ear_off, dir_z * 0.007 * s))
                ear_m = m_side @ Matrix.Translation(e_pos)
                add_rbox(bm, 0.0115 * s, 0.0042 * s, 0.0145 * s, 0.0025 * s, ear_m, MAT_FORGED_YOKE, cuts=2)
                p_e0 = m_side @ Vector((0.0, es * (ear_off - 0.004 * s), 0.0))
                p_e1 = m_side @ Vector((0.0, es * (ear_off + 0.0045 * s), 0.0))
                add_cyl(bm, p_e0, p_e1, 0.0118 * s, 0.0118 * s, MAT_FORGED_YOKE, nseg=20)
        # Forged U-yoke bridge saddle joining both ears
        br_pos = Vector((0.0, 0.0, dir_z * 0.0185 * s))
        if ear_axis == "X":
            add_rbox(bm, 0.0195 * s, 0.0125 * s, 0.0065 * s, 0.003 * s, m_side @ Matrix.Translation(br_pos), MAT_FORGED_YOKE, cuts=2)
        else:
            add_rbox(bm, 0.0125 * s, 0.0195 * s, 0.0065 * s, 0.003 * s, m_side @ Matrix.Translation(br_pos), MAT_FORGED_YOKE, cuts=2)

        if has_pinch:
            # Slotted splined clamping collar + twin pinch ears + M8x30 Torx clamping bolt (WHT.004.955.A)!
            p_c0 = m_side @ Vector((0.0, 0.0, dir_z * 0.020 * s))
            p_c1 = m_side @ Vector((0.0, 0.0, dir_z * 0.044 * s))
            add_cyl(bm, p_c0, p_c1, 0.0168 * s, 0.0162 * s, MAT_FORGED_YOKE, nseg=24)
            # Dark splined end bore cavity visible in REAR & FRONT views
            add_cyl(bm, m_side @ Vector((0.0, 0.0, dir_z * 0.036 * s)),
                    m_side @ Vector((0.0, 0.0, dir_z * 0.0445 * s)), 0.0102 * s, 0.0102 * s, MAT_CAVITY, nseg=20)
            # Pinch-bolt clamping lugs protruding toward `pinch_dir_sign * Y`
            py_lug = pinch_dir_sign * 0.0185 * s
            for sx_l in (-0.0058 * s, +0.0058 * s):
                add_rbox(bm, 0.0044 * s, 0.0095 * s, 0.0105 * s, 0.002 * s,
                         m_side @ Matrix.Translation(Vector((sx_l, py_lug, dir_z * 0.033 * s))), MAT_FORGED_YOKE, cuts=2)
            # Dark pinch slot seam between lugs
            add_rbox(bm, 0.0014 * s, 0.0105 * s, 0.0110 * s, 0.0004 * s,
                     m_side @ Matrix.Translation(Vector((0.0, py_lug, dir_z * 0.033 * s))), MAT_CAVITY, cuts=1)
            # Transverse M8x30 Torx pinch bolt & lock nut clamping the lugs!
            pb0 = m_side @ Vector((-0.0155 * s, py_lug, dir_z * 0.033 * s))
            pb1 = m_side @ Vector((+0.0155 * s, py_lug, dir_z * 0.033 * s))
            add_cyl(bm, pb0, pb1, 0.0046 * s, 0.0046 * s, MAT_STAINLESS, nseg=14)
            add_cyl(bm, pb0 - (pb1 - pb0).normalized() * (0.0055 * s), pb0, 0.0072 * s, 0.0072 * s, MAT_HARDWARE, nseg=6)
            add_cyl(bm, pb1, pb1 + (pb1 - pb0).normalized() * (0.0045 * s), 0.0072 * s, 0.0072 * s, MAT_STAINLESS, nseg=12)
        else:
            # Tapered weld neck collar transitioning cleanly into shaft tube
            p_n0 = m_side @ Vector((0.0, 0.0, dir_z * 0.020 * s))
            p_n1 = m_side @ Vector((0.0, 0.0, dir_z * 0.034 * s))
            add_cyl(bm, p_n0, p_n1, 0.0155 * s, 0.0125 * s, MAT_FORGED_YOKE, nseg=20)

    _build_yoke_half(m_in, -1.0, "X", pinch_on_in)
    _build_yoke_half(m_out, +1.0, "Y", pinch_on_out)


def _add_firewall_boot_and_flange(bm, origin_flange: Vector, axis_fwd: Vector,
                                  up_hint: Vector = Vector((0, 0, 1)),
                                  boot_len: float = 0.068, scale: float = 1.0):
    """Build authentic OEM Porsche 991.347.037.02 (>CR<) Molded Rubber Firewall Sealing Bellows Boot,
    rebuilt directly from verified OEM studio photographs (`17_steering_intermediate_shaft/oem_real_photos/boot_01..05`):
      - Wide circular dual-lip snap-in chloroprene rubber (>CR<) firewall sealing collar with deep circumferential
        panel-engagement groove and single molded indexing alignment lug (NO fake 3-bolt aluminum triangle plate!)
      - 5-pleat tapered matte-black conical accordion bellows (zero metal clamp!)
      - Angled/beveled upper molded rubber shaft-entry collar housing a prominent BRIGHT WHITE NYLON/PTFE inner
        glide bushing ring (`boot_02_white_bushing_end.jpg` & `boot_03_angled_bushing.jpg`)!
    """
    s = scale
    m = _frame_from_axis(origin_flange, axis_fwd, up_hint)
    ax = axis_fwd.normalized()

    # 1. Circular Dual-Lip Grooved Snap-In >CR< Rubber Firewall Sealing Rim + 5-Pleat Conical Bellows + Upper Collar
    #    Lathed seamlessly as one continuous authentic molded >CR< elastomer part!
    b_L = boot_len * s
    n_pleats = 5
    steps = n_pleats * 8
    prof = [
        # Inner bore edge at rear face
        (0.0245 * s, -0.007 * s),
        # Rear retaining lip flange (OD = 88 mm -> r = 0.044*s, seats flush against firewall!)
        (0.0425 * s, -0.007 * s),
        (0.0445 * s, -0.005 * s),
        (0.0445 * s, -0.001 * s),
        # Deep circumferential BIW firewall sheet-metal retention groove (`boot_05_crest_stamp.jpg`!)
        (0.0375 * s,  0.000 * s),
        (0.0375 * s,  0.005 * s),
        # Forward firewall-sealing stepped lip bead (wider rounded seal skirt!)
        (0.0455 * s,  0.006 * s),
        (0.0465 * s,  0.011 * s),
        (0.0430 * s,  0.014 * s),
        # Smooth conical skirt transition into 5-pleat bellows (`boot_01_side_5pleats.jpg`!)
        (0.0370 * s,  0.018 * s),
    ]
    z_p0 = 0.020 * s
    z_p1 = b_L * 0.74
    for i in range(steps + 1):
        u = i / steps
        zz = z_p0 + (z_p1 - z_p0) * u
        r_base = (0.0325 * (1.0 - u) + 0.0225 * u) * s
        wave = 0.5 * (1.0 - math.cos(TAU * n_pleats * u))
        r_amp = (0.0054 * (1.0 - 0.25 * u)) * s
        prof.append((r_base + r_amp * wave, zz))
    # Upper cylindrical shaft-entry sleeve collar + flared beveled lip (`boot_01_side_5pleats`!)
    prof.extend([
        (0.0228 * s, z_p1 + 0.002 * s),
        (0.0228 * s, b_L * 0.94),
        (0.0252 * s, b_L * 0.97),
        (0.0252 * s, b_L),
        (0.0202 * s, b_L),
        (0.0202 * s, z_p1),
        (0.0245 * s, 0.014 * s),
    ])
    add_lathe_c(bm, prof, origin_flange, ax, MAT_BOOT_EPDM, nseg=40, cap0=False, cap1=False)

    # Single molded rubber anti-rotation indexing tab lug on outer perimeter of circular firewall seal rim (`boot_01` & `boot_05`!)
    add_rbox(bm, 0.0045 * s, 0.0085 * s, 0.0085 * s, 0.0018 * s,
             m @ Matrix.Translation(Vector((0.0, 0.0455 * s, 0.005 * s))), MAT_BOOT_EPDM, cuts=1)

    # 2. Prominent BRIGHT WHITE NYLON/PTFE INNER GLIDE BUSHING RING nested inside upper collar (`boot_02` & `boot_03`!)
    bush_prof = [
        (0.0150 * s, b_L * 0.76),
        (0.0202 * s, b_L * 0.76),
        (0.0202 * s, b_L * 0.995),
        (0.0185 * s, b_L * 1.008),
        (0.0155 * s, b_L * 1.008),
        (0.0145 * s, b_L * 0.985),
        (0.0145 * s, b_L * 0.78),
    ]
    add_lathe_c(bm, bush_prof, origin_flange, ax, MAT_WHITE_BUSHING, nseg=32, cap0=False, cap1=False)


def _add_double_d_shaft(bm, p0: Vector, p1: Vector, r: float, up_hint: Vector = Vector((0, 0, 1)), mat_idx: int = MAT_STAINLESS):
    """Build machined steel double-D collapsible steering shaft (cylinder with twin opposite machined flats)."""
    d = p1 - p0
    L = d.length
    if L < 1e-5:
        return
    m = _frame_from_axis(p0, d, up_hint)
    nseg = 28
    v0s, v1s = [], []
    for k in range(nseg):
        a = TAU * k / nseg
        x = r * math.cos(a)
        y = max(-r * 0.78, min(r * 0.78, r * math.sin(a)))  # Authentic machined double-D flats!
        v0s.append(bm.verts.new(m @ Vector((x, y, 0.0))))
        v1s.append(bm.verts.new(m @ Vector((x, y, L))))
    old_f = set(bm.faces)
    for k in range(nseg):
        kn = (k + 1) % nseg
        bm.faces.new((v0s[k], v0s[kn], v1s[kn], v1s[k]))
    bm.faces.new(list(reversed(v0s)))
    bm.faces.new(v1s)
    for f in bm.faces:
        if f not in old_f:
            f.material_index = mat_idx
            f.smooth = True


# =============================================================================
# MODE 1: CANONICAL STRAIGHT 7-VIEW ASSEMBLY (for 7-view IoU + Edge-F1 fit & studio render)
# =============================================================================
def build_canonical_assembly(mats):
    bm_shaft = bmesh.new()
    bm_boot = bmesh.new()

    # Center assembly around y=0 so camera orbit is centered cleanly (y_off = -L/2)
    y_off = -0.5 * P["L"]
    def Y(v): return Vector((0.0, v + y_off, 0.0))

    # 1. Lower Cardan U-Joint (left end of LEFT view, y = 0.000..0.079)
    _add_cardan_ujoint(
        bm_shaft,
        center=Y(P["uj1_y"]),
        axis_in=Vector((0, 1, 0)),
        axis_out=Vector((0, 1, 0)),
        up_hint=Vector((0, 0, 1)),
        pinch_on_in=True,
        pinch_on_out=False,
        pinch_dir_sign=-1.0,
        scale=0.90,
    )

    # 2. Exposed CNC-Machined Silver Steel Double-D Sliding Shaft (y = 0.070..0.124)
    _add_double_d_shaft(bm_shaft, Y(P["dd_y0"]), Y(P["dd_y1"]), P["dd_r"], mat_idx=MAT_STAINLESS)

    # 3. Natural Extruded Silver Aluminum Telescopic Outer Tube (`991.347.023.03`, NOT black!)
    add_cyl(bm_shaft, Y(P["slv_y0"]), Y(P["slv_y1"]), P["slv_r"] * 0.90, P["slv_r"] * 0.90, MAT_EXTRUDED_ALU, nseg=32)
    # Stepped chamfer collar & OEM barcode sticker wrap on natural aluminum tube (`shaft_05_oem_label_2012.jpg`!)
    add_cyl(bm_shaft, Y(P["slv_y0"] - 0.003), Y(P["slv_y0"] + 0.003), P["slv_r"] * 0.78, P["slv_r"] * 0.90, MAT_FORGED_YOKE, nseg=28)
    add_cyl(bm_shaft, Y(P["slv_y0"] + 0.016), Y(P["slv_y0"] + 0.058), P["slv_r"] * 0.92, P["slv_r"] * 0.92, MAT_OEM_LABEL, nseg=28)
    # Continuous inner machined steel shaft core connecting through bellows to upper U-joint (ensures 0 floating!)
    add_cyl(bm_shaft, Y(P["slv_y1"] - 0.004), Y(P["uj2_y"] - 0.020), 0.0110, 0.0110, MAT_STAINLESS, nseg=20)

    # 4. Upper Cardan U-Joint (right end of LEFT view, y = 0.255..0.330)
    _add_cardan_ujoint(
        bm_shaft,
        center=Y(P["uj2_y"]),
        axis_in=Vector((0, 1, 0)),
        axis_out=Vector((0, 1, 0)),
        up_hint=Vector((0, 0, 1)),
        pinch_on_in=False,
        pinch_on_out=True,
        pinch_dir_sign=-1.0,
        scale=0.90,
    )

    # 5. Firewall Sealing Bellows Boot & 3-Bolt Triangular Flange (pointing toward -Y along sleeve!)
    _add_firewall_boot_and_flange(
        bm_boot,
        origin_flange=Y(0.5 * (P["flg_y0"] + P["flg_y1"])),
        axis_fwd=Vector((0, -1, 0)),
        up_hint=Vector((0, 0, 1)),
        boot_len=P["boot_y1"] - P["boot_y0"],
        scale=0.94,
    )

    obj_shaft = finalize_part("Steering_Column_Lower_Shaft_991", bm_shaft, mats, sharp_deg=42.0)
    obj_boot = finalize_part("Steering_Firewall_Boot_991", bm_boot, mats, sharp_deg=42.0)
    return [obj_shaft, obj_boot]


# =============================================================================
# MODE 2: REAL 1:1 991.1 CAR-SPACE ARTICULATED INSTALLATION (ZERO CLASH, ZERO FLOATING!)
# =============================================================================
def build_car_space_assembly(mats):
    bm_shaft = bmesh.new()
    bm_boot = bmesh.new()

    # Exact 991.1 LHD kinematic endpoints (verified against SteerCol991__splined_shaft_tube & LHD EPS rack!):
    # P0: Front cast clevis of SteerCol991__splined_shaft_tube (+0.333, +0.695, +0.549)
    # P1: Upper Cardan U-Joint #1 inside driver footwell (+0.333, +0.610, +0.810) [exact 18 deg column axis!]
    # P_fw: Sloped BIW front firewall Ø74mm pass-through hole (+0.314, +0.546, +0.908)
    # P2: Lower Cardan U-Joint #2 clamping straight onto LHD EPS Pinion Input (+0.236, +0.308, +1.285)
    p0 = cp(0.333, 0.695, 0.549)
    p1 = cp(0.333, 0.610, 0.810)
    p2 = cp(0.236, 0.308, 1.285)

    ax_col = (p1 - p0).normalized()   # Exact 18 deg steering column axis down-forward!
    ax_int = (p2 - p1).normalized()   # Intermediate shaft axis through firewall to EPS pinion!

    # Exact intersection of P1 -> P2 with sloped BIW firewall midplane (u = 0.205 -> (+0.313, +0.548, +0.907))
    u_fw = 0.205
    p_fw = p1.lerp(p2, u_fw)
    # Firewall outward normal (sloped plane Y=0.420..0.625, Z=0.865..0.935 -> normal tilts slightly up-forward!)
    fw_nrm = cd(0.0, -0.325, +0.946).normalized()  # Points into front axle bay (+Z_car, slightly -Y_car)

    # 1. UPPER STEERING COLUMN LOWER COLLAPSIBLE EXTENSION TUBE & PEDAL-BOX FIREWALL SUPPORT BRACKET (P0 -> P1)
    #    Coaxially continues SteerCol991__splined_shaft_tube (+0.333, 0.695, 0.549) to Upper Cardan U-Joint #1 (P1)!
    # Natural extruded silver aluminum/steel collapsible column lower jacket + cast aluminum bearing housing (matches 991.347.015.23!)
    add_cyl(bm_shaft, p0 - ax_col * 0.012, p0 + ax_col * 0.165, 0.0220, 0.0205, MAT_EXTRUDED_ALU, nseg=28)
    add_cyl(bm_shaft, p0 + ax_col * 0.160, p0 + ax_col * 0.195, 0.0175, 0.0155, MAT_CAST_ALU, nseg=24)
    # Inner machined steel steering column shaft connecting jacket -> U-joint #1
    add_cyl(bm_shaft, p0 + ax_col * 0.185, p1 - ax_col * 0.020, 0.0110, 0.0110, MAT_STAINLESS, nseg=20)
    # Cast-aluminum lower dash / pedal-box column mounting saddle bracket (tucked cleanly inside cabin!)
    m_brk = _frame_from_axis(p0 + ax_col * 0.115, ax_col, Vector((0, 0, 1)))
    add_rbox(bm_shaft, 0.044, 0.026, 0.022, 0.005, m_brk, MAT_CAST_ALU, cuts=2)
    for sx in (-0.032, +0.032):
        add_cyl(bm_shaft, m_brk @ Vector((sx, 0.018, 0.0)), m_brk @ Vector((sx, 0.044, 0.0)), 0.0095, 0.0095, MAT_CAST_ALU, nseg=16)
        add_cyl(bm_shaft, m_brk @ Vector((sx, 0.042, 0.0)), m_brk @ Vector((sx, 0.050, 0.0)), 0.0055, 0.0055, MAT_HARDWARE, nseg=6)

    # 2. UPPER CARDAN UNIVERSAL JOINT #1 (articulated cleanly right at P1 = (+0.333, +0.610, +0.810)!)
    _add_cardan_ujoint(
        bm_shaft,
        center=p1,
        axis_in=ax_col,
        axis_out=ax_int,
        up_hint=Vector((0, 0, 1)),
        pinch_on_in=True,
        pinch_on_out=False,
        pinch_dir_sign=-1.0,
        scale=0.92,
    )

    # 3. TELESCOPIC INTERMEDIATE STEERING SHAFT (991.347.023.03): P1 -> through BIW firewall Ø74mm hole -> P2!
    #    100% NATURAL SILVER ALUMINUM & MACHINED STEEL per verified 2012 OEM photos (`shaft_01..05`)!
    L_int = (p2 - p1).length  # ~0.573 m
    p_slv0 = p1 + ax_int * (L_int * 0.28)  # Natural extruded aluminum telescoping tube emerging from firewall boot!
    p_slv1 = p1 + ax_int * (L_int * 0.64)
    # Upper machined silver double-D/splined shaft passing cleanly through center of BIW firewall hole & white nylon boot bushing!
    add_cyl(bm_shaft, p1 + ax_int * 0.024, p_slv0 + ax_int * 0.012, 0.0108, 0.0108, MAT_STAINLESS, nseg=20)
    # Bright natural extruded silver-aluminum telescoping outer tube (`991.347.023.03`, NO black paint!)
    add_cyl(bm_shaft, p_slv0, p_slv1, 0.0156, 0.0156, MAT_EXTRUDED_ALU, nseg=28)
    add_cyl(bm_shaft, p_slv0 - ax_int * 0.004, p_slv0 + ax_int * 0.004, 0.0138, 0.0156, MAT_FORGED_YOKE, nseg=24)
    add_cyl(bm_shaft, p_slv1 - ax_int * 0.004, p_slv1 + ax_int * 0.004, 0.0156, 0.0138, MAT_FORGED_YOKE, nseg=24)
    # Crisp white OEM barcode spec sticker (`991.347.023.03 27.09.2012 Made in Germany`) wrapped mid-tube!
    p_lbl0 = p_slv0.lerp(p_slv1, 0.28)
    p_lbl1 = p_slv0.lerp(p_slv1, 0.62)
    add_cyl(bm_shaft, p_lbl0, p_lbl1, 0.0160, 0.0160, MAT_OEM_LABEL, nseg=28)
    # Exposed CNC-machined silver steel double-D lower sliding shaft entering Lower Cardan U-Joint #2!
    _add_double_d_shaft(bm_shaft, p_slv1 - ax_int * 0.006, p2 - ax_int * 0.022, 0.0098, mat_idx=MAT_STAINLESS)

    # 4. LOWER CARDAN UNIVERSAL JOINT #2 & M8x30 TORX PINCH-BOLT YOKE clamping directly onto LHD EPS Pinion!
    ax_pinion_down = (cp(0.200, 0.228, 1.326) - p2).normalized()
    _add_cardan_ujoint(
        bm_shaft,
        center=p2,
        axis_in=ax_int,
        axis_out=ax_pinion_down,
        up_hint=Vector((0, 0, 1)),
        pinch_on_in=False,
        pinch_on_out=True,
        pinch_dir_sign=+1.0,
        scale=0.88,
    )

    # 5. MOLDED >CR< RUBBER 5-PLEAT FIREWALL BELLOWS BOOT & CIRCULAR SEALING RIM (991.347.037.02)
    #    Seated flush & concentric on sloped BIW front firewall face (+28 mm along fw_nrm -> 0 BIW clash!)
    p_flg = p_fw + fw_nrm * 0.028
    _add_firewall_boot_and_flange(
        bm_boot,
        origin_flange=p_flg,
        axis_fwd=fw_nrm,
        up_hint=Vector((0, 0, 1)),
        boot_len=0.066,
        scale=0.86,
    )

    obj_shaft = finalize_part("Steering_Column_Lower_Shaft_991", bm_shaft, mats, sharp_deg=42.0)
    obj_boot = finalize_part("Steering_Firewall_Boot_991", bm_boot, mats, sharp_deg=42.0)
    return [obj_shaft, obj_boot]


def _build_shaft_fit_specs(refs_dir: Path, fast: bool = False):
    """7-view fit specs matching 17_steering_intermediate_shaft/refs/:
      Canonical model lies along Blender Y (-Y=lower U-joint/left of LEFT, +Y=upper U-joint/right of LEFT, +Z=up).
      - 01_ref_rear.png  : axial view looking at +Y upper U-joint & flange (az=0/180)
      - 02_ref_front.png : axial view looking at -Y lower U-joint & bellows (az=180/0)
      - 03_ref_left.png  : side elevation, lower U-joint on left, flange/boot on right (az=-90)
      - 04_ref_right.png : side elevation, flange/boot on left, lower U-joint on right (az=+90)
      - 05_ref_top.png   : top-down plan (el=+90)
      - 06_ref_bottom.png: bottom-up (el=-90)
      - 00_ref_45deg_hero.png: oblique 3/4 view
    """
    hero_az = [-145, -135, -125, -55, -45, -35, 35, 45, 55, 125, 135, 145] if fast else list(range(-170, 180, 12))
    hero_el = (18, 26, 34) if fast else (14, 22, 30, 38)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["rear"]["az"] = (0, 180)
    specs["front"]["az"] = (180, 0)
    specs["left"]["az"] = (-90, 90)
    specs["right"]["az"] = (90, -90)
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
    mats = build_shaft_materials()

    if mode == "export":
        t0 = time.time()
        objs = build_car_space_assembly(mats)
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.015, symmetry_axis=None)
        print(f"AUDIT_CAR passed={rep['passed']} meshes={rep['meshes']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        with gpu_lock():
            bake_sec = _bake_atlas(objs, mats, SLUG, TEX_DIR, res=2048)
            print(f"BAKED_SHAFT_2K_PBR sec={bake_sec:.2f}")
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=str(EXPORT_GLB),
            use_selection=True,
            export_format="GLB",
            export_apply=True,
            export_yup=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
        )
        print(f"EXPORTED_SHAFT {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB) elapsed={time.time() - t0:.2f}s")
        return

    objs = build_canonical_assembly(mats)

    if mode == "audit":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"],
            "triangles": rep["triangles"],
            "floating_groups": rep["floating_groups"],
            "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
        }))
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        specs = _build_shaft_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        fit_json = round_dir / "camera_fit.json"
        if not fit_json.exists():
            specs = _build_shaft_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        # Render 2K Cycles studio 7-view comparison sheet!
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
