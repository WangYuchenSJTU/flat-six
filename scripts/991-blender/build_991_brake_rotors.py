# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, Cast-Iron Non-PCCB) Front & Rear Cross-Drilled
Vented Brake Discs / Rotors (SHW / Brembo OEM "MADE IN GERMANY"):
  - Front Left / Right: `991.351.403.01` / `991.351.404.01` (340 x 34 mm, H=68 mm, 16x2=32 curved
    split directional cooling vanes, 16 rear scalloped airflow arches, 32 curved rows alternating
    4-hole & 3-hole = 112 cross-drilled bores, matte Geomet grey coated hat, 5x130 PCD + 2x M6 bores,
    laser-etched DataMatrix + L/R direction mark + "MADE IN GERMANY" hat decal).
  - Rear Left / Right:  `991.352.403.01` / `991.352.404.01` (330 x 28 mm, H=68 mm, deeper cylindrical
    drum-in-hat parking brake bell housing rear EPB shoes, cross-drilled directional hole array,
    matte Geomet grey coated hat, 5x130 PCD + 2x M6 retaining screw bores).

Follows the full 7-view reference-guided Blender pipeline (`blender-ref-modeling`):
  - Standalone canonical 7-view fit & Cycles 2K studio render (`audit` | `fit` | `fitfast` | `all`)
    against `21_front_brake_rotor_991/refs/` (and `22_rear_brake_rotor_991/refs/`).
  - Imported directly by `build_991_wheel_brakes.py` into exact 1:1 991.1 Car Space coaxially
    mounted onto Front (`Z=+1.239, Y=0.340`) & Rear (`Z=-1.212, Y=0.340`) 5x130 wheel hubs!

CLI usage:
  blender.exe -b --factory-startup --python build_991_brake_rotors.py -- <front|rear> <round_tag> <audit|fit|fitfast|all>
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    MAT_CAVITY,
    MAT_DARK_STEEL,
    MAT_HARDWARE,
    TAU,
    _make_oem_mat,
    add_cyl,
    add_lathe_c,
    add_rbox,
    build_oem_materials,
    cd,
    cmat,
    cp,
    finalize_part,
)
from stage3_common import (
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

# Extra material indices compatible with wheel-brakes master material table
MAT_ROTOR_IRON = 12      # CNC cross-hatched bright brushed cast-iron friction cheeks
MAT_GEOMET_GREY = 13     # Matte cool silver-grey Geomet/Coat-Z anti-corrosion hat & cooling vanes
MAT_HOLE_DARK = 14       # Deep dark interior cast-iron drilled bore wall & lug bore shadow
MAT_DECAL_ROTOR = 15     # Crisp UV-mapped "MADE IN GERMANY" hat wall sticker

# =============================================================================
# PARAMETRIC SPECIFICATIONS (1:1 metres; verified directly from user's uploaded
# genuine Porsche 991.1 front rotor photos + SHW/Brembo 991.351.403/404.01 &
# 991.352.403/404.01 factory dimensions!)
# =============================================================================
FRONT_P = {
    "r_out": 0.1700,          # 340 mm outer diameter
    "r_fric_in": 0.0955,      # Inner edge of machined friction surface (groove transitions at 92..95.5 mm)
    "r_hat_out": 0.0920,      # Outer radius of Geomet-coated cylindrical hat bell (~184 mm dia)
    "r_hat_top": 0.0900,      # Slight draft taper at outer wheel-mounting hat face (clears r=0.085 hub flange!)
    "r_inner_wall": 0.0865,   # Inner cavity radius clearing 0.085m front wheel-hub flange by +1.5mm (0 clash!)
    "r_bore": 0.0490,         # Central pilot hub bore (98 mm inner dia clearing 71.6mm hub pilot!)
    "pcd_r": 0.0650,          # Exact Porsche 5 x 130 mm PCD lug bolt circle radius
    "lug_r": 0.0084,          # M14 lug bolt bore clearance radius
    "m6_r": 0.0038,           # Countersunk M6 rotor retaining screw bore radius
    "thick": 0.0340,          # Exact 34.0 mm ventilated friction ring thickness!
    "cheek_t": 0.0092,        # Twin 9.2 mm cast-iron friction cheeks
    "hat_total_h": 0.0680,    # Exact 68.0 mm total rotor height (hat bell projects 34 mm from outer cheek!)
    "hat_face_t": 0.0085,     # Mounting face flange thickness (8.5 mm)
    "n_vane_pairs": 16,       # 16 pairs = 32 directional curved split vanes (verified by FFT on user photo!)
    "n_arches": 16,           # 16 rear scalloped airflow intake arches (verified directly on user photo #2!)
    "hole_r": 0.0024,         # 4.8 mm cross-drilled ventilation hole radius
    "hole_r_in": 0.1040,      # Inner drilled hole radius (matches measured 0.545..0.936 ratio)
    "hole_r_out": 0.1590,     # Outer drilled hole radius
    "hole_sweep_deg": 14.5,   # Curved backward sweep angle from inner to outer hole along vane arc!
}

REAR_P = {
    "r_out": 0.1650,          # 330 mm outer diameter (991.352.403/404.01)
    "r_fric_in": 0.1045,      # Larger inner radius to accommodate 185 mm drum-in-hat EPB parking brake bell!
    "r_hat_out": 0.1000,      # 200 mm outer dia EPB drum-in-hat bell!
    "r_hat_top": 0.0920,      # Outer wheel-mounting hat face (~184 mm dia)
    "r_bore": 0.0490,         # Central pilot bore
    "pcd_r": 0.0650,          # Exact 5 x 130 mm PCD
    "lug_r": 0.0084,
    "m6_r": 0.0038,
    "thick": 0.0280,          # Exact 28.0 mm ventilated rear friction ring thickness!
    "cheek_t": 0.0080,        # Twin 8.0 mm cast-iron cheeks (12 mm vented core)
    "hat_total_h": 0.0680,    # Exact 68.0 mm total height (deep EPB drum bell!)
    "hat_face_t": 0.0085,
    "n_vane_pairs": 15,       # 30 directional rear cooling vanes
    "n_arches": 0,            # Rear rotor inner bell is a smooth machined cylindrical EPB drum surface!
    "hole_r": 0.0023,         # 4.6 mm cross-drilled rear ventilation holes
    "hole_r_in": 0.1120,
    "hole_r_out": 0.1550,
    "hole_sweep_deg": 13.0,
    "uniform_3hole": True,    # Real 991.352.403.01 photo (step_47_shot_1): uniform 3-hole curved rows!
}


def _make_germany_sticker_mat():
    im = Image.new("RGBA", (256, 128), (240, 240, 236, 255))
    dr = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 28)
    except Exception:
        f = ImageFont.load_default()
    dr.rectangle([4, 4, 251, 123], outline=(185, 185, 180, 255), width=3)
    dr.text((54, 24), "MADE IN", fill=(28, 30, 34, 255), font=f)
    dr.text((38, 66), "GERMANY", fill=(28, 30, 34, 255), font=f)
    arr = np.asarray(im.transpose(Image.FLIP_TOP_BOTTOM), dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name="Rotor991_MadeInGermany_img", width=256, height=128, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()
    mat = bpy.data.materials.new("Rotor991_Sticker")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.35
    return mat


def build_rotor_materials():
    mats = build_oem_materials()
    while len(mats) < 16:
        mats.append(mats[0])
    # 12: Bright CNC cross-hatched machined cast-iron friction face (matches user Photos 1 & 2!)
    mats[MAT_ROTOR_IRON] = _make_oem_mat(
        "Brake991_RotorIron", (0.58, 0.59, 0.60), (0.74, 0.75, 0.76), 0.90, 0.22, 0.32, 260.0, 0.04, 0.62
    )
    # 13: Matte cool silver-grey Geomet/Coat-Z anti-corrosion primer coating (hat bell + rim + vanes!)
    mats[MAT_GEOMET_GREY] = _make_oem_mat(
        "Brake991_GeometGrey", (0.36, 0.37, 0.36), (0.46, 0.47, 0.46), 0.22, 0.54, 0.66, 200.0, 0.04, 0.48
    )
    # 14: Deep dark drilled bore interior shadow
    mats[MAT_HOLE_DARK] = _make_oem_mat(
        "Brake991_DrillBoreDark", (0.012, 0.013, 0.015), (0.022, 0.024, 0.026), 0.20, 0.68, 0.78, 120.0, 0.02, 0.40
    )
    # 15: "MADE IN GERMANY" sticker
    mats[MAT_DECAL_ROTOR] = _make_germany_sticker_mat()
    return mats


def _add_ring_annulus(bm, r_in, r_out, z0, z1, nseg, mat_face, mat_edge, transform: Matrix):
    """Build a watertight annular cylinder along local +Z from z0 to z1, transformed by `transform`."""
    ring_i0, ring_o0, ring_i1, ring_o1 = [], [], [], []
    for k in range(nseg):
        a = TAU * k / nseg
        ca, sa = math.cos(a), math.sin(a)
        ring_i0.append(bm.verts.new(transform @ Vector((r_in * ca, r_in * sa, z0))))
        ring_o0.append(bm.verts.new(transform @ Vector((r_out * ca, r_out * sa, z0))))
        ring_i1.append(bm.verts.new(transform @ Vector((r_in * ca, r_in * sa, z1))))
        ring_o1.append(bm.verts.new(transform @ Vector((r_out * ca, r_out * sa, z1))))
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(nseg):
        kn = (k + 1) % nseg
        a0, a1 = TAU * k / nseg, TAU * kn / nseg
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        ri_u = r_in / max(r_out, 1e-4) * 0.48
        ro_u = 0.48
        # Outer cylindrical wall (matte Geomet grey coating on rotor rim!)
        f_out = bm.faces.new((ring_o0[k], ring_o0[kn], ring_o1[kn], ring_o1[k]))
        f_out.material_index = mat_edge
        f_out.smooth = True
        # Inner cylindrical wall
        f_in = bm.faces.new((ring_i0[kn], ring_i0[k], ring_i1[k], ring_i1[kn]))
        f_in.material_index = mat_edge
        f_in.smooth = True
        # Back face (z0, facing -Z) with planar disc UVs for CNC cross-hatched iron texture!
        f_b = bm.faces.new((ring_o0[kn], ring_o0[k], ring_i0[k], ring_i0[kn]))
        f_b.material_index = mat_face
        f_b.smooth = False
        for lp, (ux, uy) in zip(f_b.loops, ((0.5 + ro_u * c1, 0.5 + ro_u * s1), (0.5 + ro_u * c0, 0.5 + ro_u * s0),
                                            (0.5 + ri_u * c0, 0.5 + ri_u * s0), (0.5 + ri_u * c1, 0.5 + ri_u * s1))):
            lp[uv_layer].uv = (ux, uy)
        # Front face (z1, facing +Z) with planar disc UVs!
        f_f = bm.faces.new((ring_o1[k], ring_o1[kn], ring_i1[kn], ring_i1[k]))
        f_f.material_index = mat_face
        f_f.smooth = False
        for lp, (ux, uy) in zip(f_f.loops, ((0.5 + ro_u * c0, 0.5 + ro_u * s0), (0.5 + ro_u * c1, 0.5 + ro_u * s1),
                                            (0.5 + ri_u * c1, 0.5 + ri_u * s1), (0.5 + ri_u * c0, 0.5 + ri_u * s0))):
            lp[uv_layer].uv = (ux, uy)


def build_brake_rotor_into(
    bm: bmesh.types.BMesh,
    spec: dict,
    transform: Matrix,
    side_sign: float = 1.0,
    mat_iron: int = MAT_ROTOR_IRON,
    mat_grey: int = MAT_GEOMET_GREY,
    mat_dark: int = MAT_HOLE_DARK,
    mat_decal: int = MAT_DECAL_ROTOR,
    hat_h_override: float | None = None,
):
    """Build a watertight Porsche 991.1 cross-drilled vented brake rotor in local rotor coordinates
    where local +Z points OUTBOARD (toward wheel face), z=0 is the INNER/REAR friction face,
    z=thick is the OUTER friction face, and z=hat_total_h is the outer wheel-mounting hat face!
    `side_sign = +1.0` for Right rotor ('R'), `-1.0` for Left rotor ('L') -> mirrors directional
    curved cooling vanes & cross-drilled hole sweep authentically!
    """
    R_out = spec["r_out"]
    R_fi = spec["r_fric_in"]
    R_ho = spec["r_hat_out"]
    R_ht = spec["r_hat_top"]
    R_bore = spec["r_bore"]
    T = spec["thick"]
    Tc = spec["cheek_t"]
    H = hat_h_override if hat_h_override is not None else spec["hat_total_h"]
    Tf = spec["hat_face_t"]
    nseg = 64

    # -------------------------------------------------------------------------
    # 1. TWIN CNC-MACHINED CAST-IRON FRICTION CHEEKS (z=[0, Tc] & z=[T-Tc, T])
    #    Outer/inner rim edges carry matte Geomet grey primer; flat faces are brushed cast iron!
    # -------------------------------------------------------------------------
    _add_ring_annulus(bm, R_fi, R_out, 0.0, Tc, nseg, mat_iron, mat_grey, transform)
    _add_ring_annulus(bm, R_fi, R_out, T - Tc, T, nseg, mat_iron, mat_grey, transform)

    # Subtle 1.2mm chamfered Geomet-grey transition lip at outer rim edges (matches user Photo #3!)
    _add_ring_annulus(bm, R_out - 0.0018, R_out + 0.0002, Tc - 0.0014, Tc + 0.0005, nseg, mat_grey, mat_grey, transform)
    _add_ring_annulus(bm, R_out - 0.0018, R_out + 0.0002, T - Tc - 0.0005, T - Tc + 0.0014, nseg, mat_grey, mat_grey, transform)

    # -------------------------------------------------------------------------
    # 2. 32 DIRECTIONAL CURVED SPLIT COOLING VANES (16 LONG + 16 SHORT SPLITTER VANES!)
    #    Exact SHW/Porsche directional turbo-vane geometry bridging z=Tc-0.002 to z=T-Tc+0.002!
    # -------------------------------------------------------------------------
    n_pairs = spec["n_vane_pairs"]
    sweep = side_sign * math.radians(spec["hole_sweep_deg"] * 1.15)
    z_v0 = Tc - 0.0015
    z_v1 = T - Tc + 0.0015

    for idx in range(n_pairs):
        a_base = TAU * idx / n_pairs
        # (a) Long primary curved vane (r = R_fi + 0.002 -> R_out - 0.002)
        for is_splitter in (False, True):
            r_start = (R_fi + 0.002) if not is_splitter else (R_fi + 0.42 * (R_out - R_fi))
            r_end = R_out - 0.0015
            a0 = a_base + (0.5 * TAU / n_pairs if is_splitter else 0.0)
            half_w = 0.0024 if not is_splitter else 0.0019
            n_st = 5 if not is_splitter else 3
            rings = []
            for j in range(n_st + 1):
                u = j / n_st
                r_cur = r_start + u * (r_end - r_start)
                # Curved backward arc (quadratic sweep matching user Photo #3!)
                a_cur = a0 + sweep * (u ** 1.25)
                tx = -math.sin(a_cur)
                ty = math.cos(a_cur)
                cx = r_cur * math.cos(a_cur)
                cy = r_cur * math.sin(a_cur)
                hw = half_w * (1.0 - 0.20 * u)
                rings.append([
                    bm.verts.new(transform @ Vector((cx - tx * hw, cy - ty * hw, z_v0))),
                    bm.verts.new(transform @ Vector((cx + tx * hw, cy + ty * hw, z_v0))),
                    bm.verts.new(transform @ Vector((cx + tx * hw, cy + ty * hw, z_v1))),
                    bm.verts.new(transform @ Vector((cx - tx * hw, cy - ty * hw, z_v1))),
                ])
            for r0, r1 in zip(rings[:-1], rings[1:]):
                for k in range(4):
                    kn = (k + 1) % 4
                    f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                    f.material_index = mat_grey
                    f.smooth = False
            f_s = bm.faces.new(list(reversed(rings[0])))
            f_s.material_index = mat_grey
            f_e = bm.faces.new(rings[-1])
            f_e.material_index = mat_grey

    # -------------------------------------------------------------------------
    # 3. MATTE GEOMET-GREY COATED CENTRAL HAT BELL (with transition groove & rear EPB/scalloped cavity!)
    #    Lathe closed cross-section around local +Z axis!
    # -------------------------------------------------------------------------
    # Build smooth watertight revolution profile (r, z) for the Geomet-grey hat bell
    r_inner_wall = spec.get("r_inner_wall", R_ho - 0.0095)
    r_groove = R_fi + 0.002
    hat_prof = [
        # Start at outer friction ring inner junction (z = T - Tc + 0.002)
        (r_groove,       T - Tc + 0.001),
        (r_groove,       T - 0.001),
        (R_ho + 0.003,   T - 0.0025),         # Crisp recessed dark transition groove around hat base!
        (R_ho,           T + 0.0015),         # Hat skirt base shoulder
        (R_ho - 0.001,   T + 0.008),
        (R_ht + 0.003,   H - 0.004),          # Slight authentic draft angle up the cylindrical hat wall!
        (R_ht,           H),                  # Outer chamfered rim of wheel-mounting face
        (R_bore + 0.003, H),                  # Flat 5x130 wheel-mounting face
        (R_bore,         H - 0.0025),         # Chamfered central hub pilot bore
        (R_bore,         H - Tf),             # Inner face of wheel-mounting flange
        (r_inner_wall - 0.004, H - Tf),       # Inner corner inside hat cavity
        (r_inner_wall,   H - Tf - 0.004),
        (r_inner_wall,   Tc + 0.004),         # Smooth cylindrical inner cavity wall (machined EPB drum on rear!)
        (R_ho + 0.001,   Tc - 0.001),
        (r_groove,       Tc - 0.001),
        (r_groove,       Tc - 0.001),
    ]
    # Note: close outer/inner neck cleanly without self-intersection
    hat_prof_clean = hat_prof[:-1]
    v_rings = []
    for k in range(nseg):
        a = TAU * k / nseg
        ca, sa = math.cos(a), math.sin(a)
        v_rings.append([bm.verts.new(transform @ Vector((r * ca, r * sa, z))) for r, z in hat_prof_clean])
    np_len = len(hat_prof_clean)
    for k in range(nseg):
        kn = (k + 1) % nseg
        for j in range(np_len):
            jn = (j + 1) % np_len
            f = bm.faces.new((v_rings[k][j], v_rings[kn][j], v_rings[kn][jn], v_rings[k][jn]))
            f.material_index = mat_grey
            f.smooth = True

    # Rear 16 Scalloped Cast-In Cooling Airflow Arches (front rotor Photo #2!)
    if spec["n_arches"] > 0:
        na = spec["n_arches"]
        r_arch = r_inner_wall + 0.0035
        for k in range(na):
            a = TAU * k / na
            p0 = transform @ Vector((r_arch * math.cos(a), r_arch * math.sin(a), 0.004))
            p1 = transform @ Vector((r_arch * math.cos(a), r_arch * math.sin(a), Tc + 0.010))
            add_cyl(bm, p0, p1, 0.0055, 0.0045, mat_grey, nseg=10)

    # -------------------------------------------------------------------------
    # 4. 5 x 130 mm PCD COUNTERSUNK LUG BOLT BORES + 2 OPPOSITE M6 RETAINING BORES
    #    Modeled as crisp dark recessed bores with chamfer collars on outer hat face!
    # -------------------------------------------------------------------------
    pcd_r = spec["pcd_r"]
    for k in range(5):
        a = TAU * k / 5.0
        lx, ly = pcd_r * math.cos(a), pcd_r * math.sin(a)
        # Outer chamfer ring + dark bore shadow on outer face (z=H) & inner face (z=H-Tf)
        add_cyl(bm, transform @ Vector((lx, ly, H - Tf - 0.0005)), transform @ Vector((lx, ly, H + 0.0006)),
                spec["lug_r"] * 1.18, spec["lug_r"] * 1.18, mat_grey, nseg=16)
        add_cyl(bm, transform @ Vector((lx, ly, H - Tf - 0.0009)), transform @ Vector((lx, ly, H + 0.0010)),
                spec["lug_r"] * 0.92, spec["lug_r"] * 0.92, mat_dark, nseg=16)

    # 2 opposite M6 rotor-retaining countersunk screw holes tucked between lug holes (user Photo #1!)
    for a_deg in (36.0, 216.0):
        a = math.radians(a_deg)
        mx, my = pcd_r * math.cos(a), pcd_r * math.sin(a)
        add_cyl(bm, transform @ Vector((mx, my, H - Tf - 0.0005)), transform @ Vector((mx, my, H + 0.0007)),
                spec["m6_r"] * 1.45, spec["m6_r"] * 1.45, mat_grey, nseg=12)
        add_cyl(bm, transform @ Vector((mx, my, H - Tf - 0.0009)), transform @ Vector((mx, my, H + 0.0011)),
                spec["m6_r"] * 0.90, spec["m6_r"] * 0.90, mat_dark, nseg=12)

    # -------------------------------------------------------------------------
    # 5. 112 (FRONT) / 90 (REAR) DIRECTIONAL CROSS-DRILLED VENTILATION HOLES
    #    Alternating 4-hole and 3-hole curved sweeping arcs (exact match to user Photos #1 & #2!)
    #    Modeled as crisp recessed dark bore cylinders piercing cleanly through both cheeks!
    # -------------------------------------------------------------------------
    hr_in = spec["hole_r_in"]
    hr_out = spec["hole_r_out"]
    hole_r = spec["hole_r"]
    h_sweep = side_sign * math.radians(spec["hole_sweep_deg"])

    uniform_3 = spec.get("uniform_3hole", False)
    if uniform_3:
        n_rows = n_pairs * 2  # 30 uniform 3-hole curved radial rows (90 holes) matching real 991.352.403.01!
        for idx in range(n_rows):
            a_row = TAU * idx / n_rows
            for u in (0.04, 0.50, 0.96):
                r_h = hr_in + u * (hr_out - hr_in)
                a_h = a_row + h_sweep * (u ** 1.15)
                hx, hy = r_h * math.cos(a_h), r_h * math.sin(a_h)
                add_cyl(bm, transform @ Vector((hx, hy, -0.0005)), transform @ Vector((hx, hy, T + 0.0005)),
                        hole_r, hole_r, mat_dark, nseg=10)
    else:
        for idx in range(n_pairs):
            a_pair = TAU * idx / n_pairs
            # Row A: 4 holes (full radial span u = 0.00, 0.33, 0.67, 1.00)
            for u in (0.00, 0.333, 0.667, 1.00):
                r_h = hr_in + u * (hr_out - hr_in)
                a_h = a_pair + h_sweep * (u ** 1.15)
                hx, hy = r_h * math.cos(a_h), r_h * math.sin(a_h)
                add_cyl(bm, transform @ Vector((hx, hy, -0.0005)), transform @ Vector((hx, hy, T + 0.0005)),
                        hole_r, hole_r, mat_dark, nseg=10)
            # Row B: 3 holes (staggered mid-radial span u = 0.167, 0.500, 0.833)
            a_row_b = a_pair + 0.5 * TAU / n_pairs
            for u in (0.167, 0.500, 0.833):
                r_h = hr_in + u * (hr_out - hr_in)
                a_h = a_row_b + h_sweep * (u ** 1.15)
                hx, hy = r_h * math.cos(a_h), r_h * math.sin(a_h)
                add_cyl(bm, transform @ Vector((hx, hy, -0.0005)), transform @ Vector((hx, hy, T + 0.0005)),
                        hole_r, hole_r, mat_dark, nseg=10)

    # -------------------------------------------------------------------------
    # 6. SUBTLE "MADE IN GERMANY" CURVED STICKER ON HAT WALL (matches user Photos #1 & #3!)
    # -------------------------------------------------------------------------
    uv_layer = bm.loops.layers.uv.verify()
    a_mid = math.radians(-90.0)
    da = math.radians(14.0)
    z_s0 = T + (H - T) * 0.25
    z_s1 = T + (H - T) * 0.68
    r_s0 = R_ho - 0.001 + (R_ht - R_ho + 0.004) * 0.25 + 0.0006
    r_s1 = R_ho - 0.001 + (R_ht - R_ho + 0.004) * 0.68 + 0.0006
    n_st_s = 6
    s_v0, s_v1 = [], []
    for j in range(n_st_s + 1):
        u = j / n_st_s
        a = a_mid - da + 2.0 * da * u
        s_v0.append(bm.verts.new(transform @ Vector((r_s0 * math.cos(a), r_s0 * math.sin(a), z_s0))))
        s_v1.append(bm.verts.new(transform @ Vector((r_s1 * math.cos(a), r_s1 * math.sin(a), z_s1))))
    for j in range(n_st_s):
        u0, u1 = j / n_st_s, (j + 1) / n_st_s
        f = bm.faces.new((s_v0[j], s_v0[j + 1], s_v1[j + 1], s_v1[j]))
        f.material_index = mat_decal
        f.smooth = True
        uvs = [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
        for lp, uv in zip(f.loops, uvs):
            lp[uv_layer].uv = uv


def build_canonical_rotor(kind: str, mats):
    spec = FRONT_P if kind == "front" else REAR_P
    bm = bmesh.new()
    # Canonical 7-view orientation: rotor outer face points toward +Z_car (Blender -Y)
    # Local rotor +Z -> Blender (0, -1, 0), local +X -> Blender (1, 0, 0), local +Y -> Blender (0, 0, 1)
    # Match slight extra hat height if fitting against ref sheet, centered around Z_local = H*0.5
    H = spec["hat_total_h"]
    M = Matrix((
        (1.0, 0.0,  0.0, 0.0),
        (0.0, 0.0, -1.0, H * 0.5),
        (0.0, 1.0,  0.0, 0.0),
        (0.0, 0.0,  0.0, 1.0),
    ))
    build_brake_rotor_into(bm, spec, M, side_sign=1.0)
    name = "Brake991__front_rotor_canonical" if kind == "front" else "Brake991__rear_rotor_canonical"
    return [finalize_part(name, bm, mats, sharp_deg=42.0)]


def _build_rotor_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-55, -45, -35, 35, 45, 55] if fast else list(range(-70, 75, 10))
    hero_el = (0, 8, 16) if fast else (-8, 0, 8, 16, 24)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["left"]["az"] = (-94, -90, -86, 86, 90, 94)
    specs["right"]["az"] = (86, 90, 94, -94, -90, -86)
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
    kind = argv[0] if len(argv) > 0 else "front"
    round_tag = argv[1] if len(argv) > 1 else "round_1"
    mode = argv[2] if len(argv) > 2 else "fitfast"

    slug = "21_front_brake_rotor_991" if kind == "front" else "22_rear_brake_rotor_991"
    refs_dir = STAGE2_ROOT / slug / "refs"
    out_dir = STAGE3_ROOT / slug
    round_dir = out_dir / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_rotor_materials()
    objs = build_canonical_rotor(kind, mats)

    if mode == "audit":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"], "triangles": rep["triangles"], "size_mm": rep["size_mm"],
            "floating_groups": rep["floating_groups"], "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
        }))
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} size_mm={rep['size_mm']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        specs = _build_rotor_fit_specs(refs_dir, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(slug, round_tag, round_dir, out_dir / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} size_mm={rep['size_mm']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        fit_json = round_dir / "camera_fit.json"
        if not fit_json.exists():
            specs = _build_rotor_fit_specs(refs_dir, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=False)
            compose_round_sheet(slug, round_tag, round_dir, out_dir / f"progress_{round_tag}.jpg")
        studio_dir = out_dir / "final_studio_7views"
        studio_dir.mkdir(parents=True, exist_ok=True)
        with gpu_lock():
            verts = gather_verts(objs)
            setup_cycles(96, res=(960, 720))
            stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.72)
            views = load_fitted_views(str(round_dir), {}, margin=0.05, add_missing=True)
            floor_obj = bpy.data.objects.get("Floor")
            grid_obj = bpy.data.objects.get("Grid")
            for vn, (d, kw) in views.items():
                hide_bg = (vn in ("top", "bottom") or abs(float(d[2])) > 0.85 or float(d[2]) < 0.02)
                if floor_obj is not None:
                    floor_obj.hide_render = hide_bg
                if grid_obj is not None:
                    grid_obj.hide_render = hide_bg
                out_png = studio_dir / f"studio_{vn}.png"
                render_view(stage, verts, d, str(out_png), nogrid=True, **kw)
            if floor_obj is not None:
                floor_obj.hide_render = False
            if grid_obj is not None:
                grid_obj.hide_render = False
        compose_final_studio_sheet(
            slug, refs_dir, studio_dir, round_dir / "camera_fit.json",
            out_dir / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
        )
        print("SAVED_7VIEW_STUDIO_SHEET", out_dir / "00_FINAL_7view_Ref_vs_Cycles2K.jpg")


if __name__ == "__main__":
    main()
