# -*- coding: utf-8 -*-
"""Build 2012 Porsche 911 Carrera S (991.1 Coupe, PR 651) Complete Electric Slide/Tilt Sunroof & Motor (v1 Ref-Fit).

9 FlatSix-selectable OEM-bound objects in exact 1:1 991.1 Car Space via `cp(x, y_up, z_fwd)`:
  1. `Sunroof991__cassette_frame`         (991.566.143.01)    : Arched black-anodized & extruded-alu cassette frame,
                                                                cross-beams, outer bolt flanges & 4 corner drain spigots.
  2. `Sunroof991__steel_lid_panel`        (991.566.343.01GRV) : Platinum Silver (1H/LM7T) external-sliding steel sunroof
                                                                lid panel in slightly-open tilted exhibition pose.
  3. `Sunroof991__drive_motor_ecu`        (991.624.909.00)    : Bosch/Webasto worm-gear drive motor, 8-rib alu gearbox,
                                                                4 mounting ears, hex Allen manual socket, 16-tooth bronze
                                                                drive pinion & Hall-sensor anti-pinch ECU + 6-pin plug.
  4. `Sunroof991__guide_rails_cables`     (991.566.351.00)    : Left/Right brushed-alu C-channel guide rails, sliding
                                                                carriages, scissor tilt-lift arms & twin drive cable tubes.
  5. `Sunroof991__wind_deflector_mesh`    (9P1.898.511)       : Front pop-up black fine-mesh wind deflector & hinged arms.
  6. `Sunroof991__perimeter_weatherseals` (9P1.898.522.A)     : Outer/inner EPDM weatherstrips & side channel trim seals.
  7. `Sunroof991__inner_sunshade_liner`   (991.555.591.01)    : Anthracite Alcantara sliding sunshade + inner aperture frame.
  8. `Sunroof991__drain_hoses_4corner`    (991.562.363.02)    : 4-corner A-pillar & C-pillar flexible drainage hoses + valves.
  9. `Sunroof991__overhead_switch_console`(991.613.124.011E0) : Overhead PR 651 electric sunroof switch bezel, rocker & harness.

CLI usage:
  blender.exe -b --factory-startup --python build_991_sunroof_v1.py -- <round_tag> <mode>
  modes:
    audit      : audit all 9 Car-Space objects
    fit        : 7-view fit of Sunroof cassette core against 11_sunroof_cassette/refs
    fitfast    : fast 7-view fit of Sunroof cassette core
    all        : bake 2K OptiX PBR + export int-sunroof-991.glb (all 9 objects!) + 7-view Cycles board
    motor_fit  : 7-view fit of standalone Bosch/Webasto drive motor against 12_sunroof_motor/refs
    motor_all  : 7-view Cycles AgX PBR comparison board for 12_sunroof_motor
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
    bake_export_and_render_7views,
    build_7view_fit_specs,
    catmull,
    compose_final_studio_sheet,
    compose_round_sheet,
    fit_views,
    frame_matrix,
    gather_verts,
    gpu_lock,
    load_fitted_views,
    render_view,
    setup_cycles,
    setup_stage,
    sweep_bm,
)
from biw_clearance_lib import clear_obj_against_biw, load_biw_bvhs

SLUG = "11_sunroof_cassette"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG

MOTOR_SLUG = "12_sunroof_motor"
MOTOR_REFS_DIR = STAGE2_ROOT / MOTOR_SLUG / "refs"
MOTOR_OUT_DIR = STAGE3_ROOT / MOTOR_SLUG

EXPORT_GLB = FLAT_SIX_991_DIR / "int-sunroof-991.glb"
EXPORT_BLEND = BENCH_DIR / "int-sunroof-991-v1.blend"

# Custom material indices appended after build_oem_materials() (0..11)
MAT_PLATINUM_SILVER = 12   # 1H / LM7T Platinum Silver Metallic painted PR 651 steel sunroof lid
MAT_ANODIZED_BLACK = 13    # Satin black-anodized cassette frame, multi-channel rails & lifting cam arms
MAT_ALCANTARA_DARK = 14    # Anthracite Porsche Alcantara headliner & sunshade
MAT_MESH_SCREEN = 15       # Fine matte charcoal acoustic mesh screen
MAT_MOTOR_BLACK = 16       # Matte-black PA66-GF30 Webasto ECU cover & motor coupler neck
MAT_ALU_EXTRUDED = 17      # Brushed silver extruded aluminum mounting flanges & cable guide tubes
MAT_PINION_STEEL = 18      # Hardened dark-grey machined steel 18-tooth Webasto sunroof drive pinion gear
MAT_NIDEC_ZINC = 19        # Bright galvanized zinc-plated silver steel Nidec 405.579 motor barrel & plate
MAT_OEM_LABEL = 20         # Crisp white OEM Webasto / Nidec identification sticker plate

# =============================================================================
# PARAMETRIC 1:1 991.1 COUPE ROOF CAVITY SPECIFICATION
# Strictly tucked inside roof bay X in [-0.435, +0.435], Z in [-0.675, +0.125]
# (clears BIW front bow Z=+0.20, BIW cantrails |X|>=0.480, Liner cantrails |X|>=0.442,
#  Liner visors/dome Z>=+0.134, and Liner rear header Z<=-0.780!)
# =============================================================================
P = {
    # Cassette lateral & longitudinal envelope (1:1 Car Space metres, L/W ~ 1.22 matching 11_sunroof_cassette refs!)
    "hx": 0.320,         # Frame rail half-width (outer alu flange reaches ~0.360, wide open inside 0.442 cantrail!)
    "z_front": 0.050,    # Front crossbeam center Z (motor sits ahead at Z=+0.076, ECU max Z=+0.124 < Liner dome Z=0.133!)
    "z_rear": -0.726,    # Rear crossbeam center Z (length = 0.776 m, exact 1.22 aspect ratio; clears rear header Z<=-0.780!)
    "z_mid": -0.303,     # Aperture rear divider cross-strut

    # Steel lid panel (Platinum Silver 1H/LM7T) slid open over rear half (Z_lid = [-0.703, -0.258])
    "lid_hx": 0.296,
    "lid_z0": -0.703,
    "lid_z1": -0.258,
    "lid_lift_front": 0.074,  # External-sliding steel lid sits cleanly ABOVE BIW roof cross-bows (Y>=1.284 > 1.281)!
    "lid_lift_rear": 0.090,   # Authentic Porsche 991.1 external-sliding spoiler tilt!

    # Motor center mounted front-center ahead of front crossbeam (strictly clears Liner visors/dome Z >= 0.133!)
    "motor_z": 0.076,
    "motor_scale": 0.80,
}


def build_sunroof_materials():
    """Return 12 standard OEM materials + 9 calibrated 991.1 PR 651 sunroof materials (verified from real OEM photos)."""
    mats = build_oem_materials()
    mats.extend([
        # 12: MAT_PLATINUM_SILVER — 1H / LM7T Platinum Silver Metallic clearcoat painted steel lid
        _make_oem_mat("OEM_Sunroof_PlatinumSilver", (0.58, 0.60, 0.62), (0.70, 0.72, 0.74), 0.72, 0.14, 0.22, 180.0, 0.015, 0.68),
        # 13: MAT_ANODIZED_BLACK — satin black-anodized cassette frame, multi-channel rails & serrated lifting cams
        _make_oem_mat("OEM_Sunroof_AnodizedBlack", (0.016, 0.017, 0.020), (0.030, 0.032, 0.036), 0.35, 0.30, 0.42, 200.0, 0.03, 0.52),
        # 14: MAT_ALCANTARA_DARK — deep Porsche anthracite Alcantara sunshade & inner surround
        _make_oem_mat("OEM_Sunroof_Alcantara", (0.026, 0.027, 0.030), (0.040, 0.042, 0.046), 0.0, 0.82, 0.94, 340.0, 0.08, 0.44),
        # 15: MAT_MESH_SCREEN — fine acoustic charcoal wind-deflector mesh screen
        _make_oem_mat("OEM_Sunroof_WindMesh", (0.038, 0.040, 0.044), (0.056, 0.058, 0.062), 0.05, 0.66, 0.78, 420.0, 0.09, 0.46),
        # 16: MAT_MOTOR_BLACK — matte-black PA66-GF30 Webasto ECU cover & gearbox coupler neck
        _make_oem_mat("OEM_Sunroof_MotorBlack", (0.014, 0.015, 0.017), (0.026, 0.028, 0.031), 0.06, 0.40, 0.52, 220.0, 0.03, 0.50),
        # 17: MAT_ALU_EXTRUDED — brushed extruded silver-aluminum cable guide tubes & mounting brackets
        _make_oem_mat("OEM_Sunroof_AluRail", (0.64, 0.66, 0.69), (0.78, 0.80, 0.83), 0.90, 0.22, 0.32, 220.0, 0.03, 0.60),
        # 18: MAT_PINION_STEEL — hardened machined dark-grey steel 18-tooth Webasto spur pinion gear
        _make_oem_mat("OEM_Sunroof_PinionSteel", (0.28, 0.29, 0.31), (0.38, 0.40, 0.42), 0.86, 0.26, 0.36, 200.0, 0.03, 0.58),
        # 19: MAT_NIDEC_ZINC — galvanized bright spangle silver steel Nidec 405.579 motor barrel & bracket
        _make_oem_mat("OEM_Sunroof_NidecZinc", (0.68, 0.70, 0.73), (0.82, 0.84, 0.87), 0.88, 0.24, 0.34, 280.0, 0.04, 0.64),
        # 20: MAT_OEM_LABEL — crisp satin-white Webasto / Nidec OEM barcode spec label plate
        _make_oem_mat("OEM_Sunroof_SpecLabel", (0.86, 0.87, 0.88), (0.93, 0.94, 0.95), 0.0, 0.42, 0.50, 120.0, 0.005, 0.50),
    ])
    return mats


def _roof_y(x: float, z: float) -> float:
    """Exact normalized 991.1 Coupe exterior roof arch surface Y(x, z) in Car Space metres."""
    dz = z + 0.28
    y_center = 1.318 - 0.165 * (dz * dz) - 0.028 * max(0.0, dz)
    y_crown = -0.020 * ((x / 0.43) ** 2)
    return y_center + y_crown


def _cass_y(x: float, z: float) -> float:
    """Cassette frame center plane height — cleanly tucked 96 mm below exterior roof skin
    so frame, tracks & seals sit strictly BELOW BIW roof cross-bows (Y_min=1.243..1.261) with 0 clash!"""
    return _roof_y(x, z) - 0.096


def _tag_new(bm, old_f, mat_idx: int, smooth: bool = True):
    for f in bm.faces:
        if f not in old_f:
            f.material_index = mat_idx
            f.smooth = smooth


def _add_curved_beam(bm, pts_car: list, half_w: float, half_h: float, mat_idx: int, perp_axis=(1, 0, 0)):
    """Loft a crisp chamfered rectangular beam along a 3D Car-Space curve."""
    px, py, pz = perp_axis
    old_f = set(bm.faces)
    rings = []
    n_pts = len(pts_car)
    for i, (x, y, z) in enumerate(pts_car):
        if i == 0:
            dx, dy, dz = pts_car[1][0] - x, pts_car[1][1] - y, pts_car[1][2] - z
        elif i == n_pts - 1:
            dx, dy, dz = x - pts_car[i - 1][0], y - pts_car[i - 1][1], z - pts_car[i - 1][2]
        else:
            dx = pts_car[i + 1][0] - pts_car[i - 1][0]
            dy = pts_car[i + 1][1] - pts_car[i - 1][1]
            dz = pts_car[i + 1][2] - pts_car[i - 1][2]
        t = Vector((dx, dy, dz)).normalized()
        u = Vector((px, py, pz))
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u).normalized()
        # 8-vertex chamfered cross section (crisp mechanical edges!)
        cw, ch = half_w * 0.82, half_h * 0.82
        profile = [
            (-cw, -half_h), (cw, -half_h),
            (half_w, -ch), (half_w, ch),
            (cw, half_h), (-cw, half_h),
            (-half_w, ch), (-half_w, -ch),
        ]
        ring = []
        base = Vector((x, y, z))
        for su, sv in profile:
            p = base + u * su + v * sv
            ring.append(bm.verts.new(cp(p.x, p.y, p.z)))
        rings.append(ring)
    m = len(rings[0])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(m):
            kn = (k + 1) % m
            try:
                bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            except ValueError:
                pass
    try:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    except ValueError:
        pass
    _tag_new(bm, old_f, mat_idx, smooth=False)


# =============================================================================
# SHARED PARAMETRIC BOSCH/WEBASTO SUNROOF DRIVE MOTOR BUILDER (991.624.909.00)
# Used IDENTICALLY for BOTH `12_sunroof_motor` 7-view Ref-Fit AND 1:1 Car Space!
# =============================================================================
def _add_sunroof_motor_geom(
    bm: bmesh.types.BMesh,
    center_car: tuple,
    scale: float = 1.0,
    motor_dir_x: float = -1.0,
    ecu_dir_z: float = 1.0,
):
    """Build authentic 2012 Porsche 991.1 Webasto PO 991 Steel / Nidec Sunroof Drive Motor (991.624.909.00 / 9P1.959.591),
    rebuilt directly from verified OEM studio photographs (`12_sunroof_motor/oem_real_photos/01_gear_side` & `02_ecu_side`):
      - Bright galvanized zinc-plated silver steel cylindrical Nidec 405.579 motor barrel + stepped rear bearing cap
        & white Nidec barcode label plate extending along `motor_dir_x`
      - Matte-black PA66 intermediate coupler neck collar with twin exposed brass terminal tabs at the motor joint
      - Asymmetric die-cast bright-silver aluminum worm gearbox housing (pinion lobe + adjacent circular 4-spoke recessed
        secondary lobe + upper retention window) with 3 asymmetric mounting bolt ears & black rubber/steel grommets
      - Hardened dark-grey steel 18-tooth spur drive pinion recessed in a thin brass bearing collar on the gearbox face (-Y),
        with a central recessed silver 4mm hexagonal Allen manual-crank socket
      - Contoured asymmetric matte-black PA66 Webasto ECU cover (`Webasto PO 991 Steel 9P1.959.591` white spec plate)
        wrapping the opposite face (+Y) + matte-black 6-pin electrical connector socket tucked parallel UNDER the Nidec barrel!
    """
    cx, cy, cz = center_car
    s = scale
    mx = motor_dir_x
    ez = ecu_dir_z

    # 1. Asymmetric Die-Cast Silver Aluminum Worm-Gear Housing (Gearbox side = -Y, ECU cover side = +Y)
    #    Main pinion circular lobe centered at (cx, cy, cz)
    r_pin_lobe = 0.028 * s
    h_gb = 0.0135 * s
    add_lathe_c(
        bm,
        [
            (0.001, -h_gb),
            (r_pin_lobe * 0.88, -h_gb),
            (r_pin_lobe * 1.00, -h_gb * 0.65),
            (r_pin_lobe * 1.02, 0.0),
            (r_pin_lobe * 0.96, h_gb * 0.55),
            (0.001, h_gb * 0.55),
        ],
        cp(cx, cy, cz), cd(0, 1, 0), MAT_CAST_ALU, nseg=32, cap0=True, cap1=True,
    )
    # Adjacent circular die-cast worm-wheel lobe shifted slightly toward motor (`mx`) & `ez` (with 4-spoke cross recess!)
    lobe2_x = cx + mx * 0.032 * s
    lobe2_z = cz + ez * 0.010 * s
    add_cyl(bm, cp(lobe2_x, cy - h_gb + 0.001 * s, lobe2_z), cp(lobe2_x, cy + h_gb * 0.52, lobe2_z),
            0.0225 * s, 0.0225 * s, MAT_CAST_ALU, nseg=28)
    # 4-spoke cross stiffening rib pattern on secondary underside lobe (seen in 01_gear_side!)
    for k in range(4):
        ang = math.radians(k * 45.0)
        add_rbox(bm, 0.018 * s, 0.0014 * s, 0.0016 * s, 0.0004 * s,
                 cmat((lobe2_x, cy - h_gb + 0.0006 * s, lobe2_z), (math.cos(ang), 0, math.sin(ang)), (0, 1, 0)),
                 MAT_CAST_ALU, cuts=1)
    # Die-cast bridge body unifying pinion lobe, secondary lobe, and upper latch pocket (opposite `ez`)
    add_rbox(bm, 0.026 * s, 0.0115 * s, 0.021 * s, 0.004 * s,
             cmat((cx + mx * 0.014 * s, cy - 0.002 * s, cz + ez * 0.002 * s), (1, 0, 0), (0, 1, 0)),
             MAT_CAST_ALU, cuts=2)
    # Upper rectangular aluminum latch pocket along `-ez` edge of gearbox (seen at top-left of 01_gear_side!)
    add_rbox(bm, 0.016 * s, 0.0085 * s, 0.010 * s, 0.0025 * s,
             cmat((cx - mx * 0.002 * s, cy - 0.001 * s, cz - ez * 0.022 * s), (1, 0, 0), (0, 1, 0)),
             MAT_CAST_ALU, cuts=2)

    # 2. 3 Asymmetric Mounting Bolt Ears with Black Rubber/Steel Grommet Bushings (exact 3-point triangle in 01_gear_side!)
    ears_local = [
        (-mx * 0.031 * s, -ez * 0.002 * s),   # Ear 1: Far outboard past pinion
        (+mx * 0.014 * s, +ez * 0.029 * s),   # Ear 2: Bottom-center below gearbox
        (+mx * 0.056 * s, +ez * 0.002 * s),   # Ear 3: Tucked cleanly under silver Nidec motor barrel
    ]
    for ex_off, ez_off in ears_local:
        ex, ez_p = cx + ex_off, cz + ez_off
        # Gusset connecting ear to gearbox body
        add_cyl(bm, cp(cx + ex_off * 0.62, cy - 0.004 * s, cz + ez_off * 0.62),
                cp(ex, cy - 0.004 * s, ez_p), 0.0072 * s, 0.0072 * s, MAT_CAST_ALU, nseg=14)
        # Cylindrical cast ear boss + dark rubber/black collar + steel bore sleeve
        add_cyl(bm, cp(ex, cy - h_gb + 0.001 * s, ez_p), cp(ex, cy + 0.003 * s, ez_p), 0.0088 * s, 0.0088 * s, MAT_CAST_ALU, nseg=18)
        add_cyl(bm, cp(ex, cy - h_gb - 0.0005 * s, ez_p), cp(ex, cy + 0.004 * s, ez_p), 0.0068 * s, 0.0068 * s, MAT_MOTOR_BLACK, nseg=16)
        add_cyl(bm, cp(ex, cy - h_gb - 0.0010 * s, ez_p), cp(ex, cy + 0.0045 * s, ez_p), 0.0038 * s, 0.0038 * s, MAT_STAINLESS, nseg=14)

    # 3. Exposed Underside (-Y) Hardened Dark-Grey Steel 18-Tooth Spur Drive Pinion + Thin Brass Bearing Ring!
    p_y0 = cy - h_gb
    # Thin recessed brass/copper bearing ring around pinion bore (signature detail in 01_gear_side!)
    add_cyl(bm, cp(cx, p_y0 - 0.004 * s, cz), cp(cx, p_y0 + 0.001 * s, cz), 0.0132 * s, 0.0138 * s, MAT_BRASS, nseg=24)
    # Hardened grey steel spur pinion body
    add_cyl(bm, cp(cx, p_y0 - 0.016 * s, cz), cp(cx, p_y0 - 0.002 * s, cz), 0.0102 * s, 0.0102 * s, MAT_PINION_STEEL, nseg=24)
    # 18 crisp radial spur gear teeth around steel pinion
    for k in range(18):
        ang = TAU * k / 18.0
        tx = cx + math.cos(ang) * (0.0112 * s)
        tz = cz + math.sin(ang) * (0.0112 * s)
        add_rbox(bm, 0.0016 * s, 0.00095 * s, 0.0065 * s, 0.00025 * s,
                 cmat((tx, p_y0 - 0.0092 * s, tz), (math.cos(ang), 0, math.sin(ang)), (0, 1, 0)),
                 MAT_PINION_STEEL, cuts=1)
    # Central recessed hex Allen emergency crank socket visible inside pinion & mirrored on ECU side!
    add_cyl(bm, cp(cx, p_y0 - 0.0168 * s, cz), cp(cx, p_y0 - 0.009 * s, cz), 0.0052 * s, 0.0052 * s, MAT_DARK_STEEL, nseg=6)

    # 4. Matte-Black PA66 Intermediate Coupler Neck Collar between Gearbox & Silver Nidec Motor Barrel!
    neck_x = cx + mx * 0.028 * s
    neck_z = cz - ez * 0.011 * s
    add_rbox(bm, 0.0125 * s, 0.0135 * s, 0.0185 * s, 0.0028 * s,
             cmat((neck_x, cy, neck_z), (1, 0, 0), (0, 1, 0)), MAT_MOTOR_BLACK, cuts=2)
    # Twin tiny gold/brass motor contact tabs peeking at neck-to-can seam (seen in 01_gear_side!)
    for dz_t in (-0.014 * s, +0.014 * s):
        add_cyl(bm, cp(neck_x + mx * 0.011 * s, cy - 0.002 * s, neck_z + dz_t),
                cp(neck_x + mx * 0.018 * s, cy - 0.002 * s, neck_z + dz_t), 0.0018 * s, 0.0018 * s, MAT_BRASS, nseg=10)

    # 5. Bright Galvanized Silver Steel Nidec 405.579 Cylindrical DC Motor Barrel extending along `mx`!
    m_base = cp(neck_x + mx * 0.012 * s, cy, neck_z)
    m_prof = [
        (0.001, 0.0),
        (0.0192 * s, 0.0),
        (0.0205 * s, 0.004 * s),
        (0.0205 * s, 0.058 * s),     # Long sleek galvanized silver Nidec barrel
        (0.0188 * s, 0.061 * s),
        (0.0125 * s, 0.063 * s),     # Stepped bearing shoulder
        (0.0120 * s, 0.068 * s),
        (0.0080 * s, 0.070 * s),     # Rear commutator end-cap nipple
        (0.0072 * s, 0.074 * s),
        (0.001, 0.074 * s),
    ]
    add_lathe_c(bm, m_prof, m_base, cd(mx, 0, 0), MAT_NIDEC_ZINC, nseg=28, cap0=True, cap1=True)
    # White rectangular Nidec barcode identification label wrap on upper face of silver barrel (seen in 02_ecu_side!)
    add_rbox(bm, 0.019 * s, 0.0012 * s, 0.011 * s, 0.0004 * s,
             cmat((neck_x + mx * 0.041 * s, cy + 0.0206 * s, neck_z), (1, 0, 0), (0, 1, 0)), MAT_OEM_LABEL, cuts=1)

    # 6. Contoured Asymmetric Matte-Black PA66 Webasto ECU Housing Cover wrapping +Y face (`02_ecu_side.jpg`!)
    #    Spans pinion lobe + secondary lobe cleanly, with white `Webasto PO 991 Steel 9P1.959.591` spec plate!
    add_cyl(bm, cp(cx, cy + 0.004 * s, cz), cp(cx, cy + h_gb + 0.004 * s, cz),
            r_pin_lobe * 0.96, r_pin_lobe * 0.92, MAT_MOTOR_BLACK, nseg=28)
    add_rbox(bm, 0.027 * s, 0.0075 * s, 0.024 * s, 0.004 * s,
             cmat((cx + mx * 0.016 * s, cy + h_gb - 0.002 * s, cz + ez * 0.006 * s), (1, 0, 0), (0, 1, 0)),
             MAT_MOTOR_BLACK, cuts=2)
    # Recessed bright silver hex Allen manual-crank socket on ECU cover face (exact match to 02_ecu_side!)
    add_cyl(bm, cp(cx, cy + h_gb + 0.001 * s, cz), cp(cx, cy + h_gb + 0.0052 * s, cz), 0.0062 * s, 0.0062 * s, MAT_STAINLESS, nseg=16)
    add_cyl(bm, cp(cx, cy + h_gb + 0.002 * s, cz), cp(cx, cy + h_gb + 0.0056 * s, cz), 0.0038 * s, 0.0038 * s, MAT_DARK_STEEL, nseg=6)
    # Crisp white rectangular `Webasto PO 991 Steel 9P1.959.591` specification sticker on black ECU cover!
    add_rbox(bm, 0.019 * s, 0.0012 * s, 0.0125 * s, 0.0004 * s,
             cmat((cx + mx * 0.004 * s, cy + h_gb + 0.0056 * s, cz - ez * 0.012 * s), (1, 0, 0), (0, 1, 0)),
             MAT_OEM_LABEL, cuts=1)

    # 7. Matte-Black Rectangular 6-Pin Waterproof Automotive Connector Socket tucked parallel UNDER Nidec barrel (`+ez` side!)
    plug_x = cx + mx * (0.056 * s)
    plug_z = cz + ez * (0.015 * s)
    add_rbox(bm, 0.015 * s, 0.0085 * s, 0.0115 * s, 0.0018 * s,
             cmat((plug_x, cy + 0.001 * s, plug_z), (1, 0, 0), (0, 1, 0)), MAT_MOTOR_BLACK, cuts=2)
    # Recessed pin cavity face pointing parallel to Nidec barrel (`mx`)
    add_rbox(bm, 0.003 * s, 0.0062 * s, 0.0088 * s, 0.0006 * s,
             cmat((plug_x + mx * 0.014 * s, cy + 0.001 * s, plug_z), (1, 0, 0), (0, 1, 0)), MAT_DARK_STEEL, cuts=1)


# =============================================================================
# OBJECT 1: Sunroof991__cassette_frame (991.566.143.01 / 991.566.443.01)
# =============================================================================
def build_cassette_frame(mats):
    bm = bmesh.new()
    hx = P["hx"]
    zf, zr, zm = P["z_front"], P["z_rear"], P["z_mid"]

    # 1. Left & Right arched black-anodized longitudinal cassette frame beams
    n_z = 18
    for side in (-1.0, 1.0):
        pts = []
        for i in range(n_z):
            u = i / (n_z - 1)
            z = zr + (zf - zr) * u
            pts.append((side * hx, _cass_y(side * hx, z), z))
        _add_curved_beam(bm, pts, half_w=0.022, half_h=0.013, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(1, 0, 0))

        # Outer brushed-aluminum roof-mounting flange lip with M6 bolt bosses (seen in 05_top & 03_left!)
        fl_pts = [(side * (hx + 0.026), _cass_y(side * (hx + 0.026), z) - 0.002, z) for _, _, z in pts]
        _add_curved_beam(bm, fl_pts, half_w=0.014, half_h=0.0045, mat_idx=MAT_ALU_EXTRUDED, perp_axis=(1, 0, 0))
        for zb in (zf - 0.04, 0.5 * (zf + zm), zm, 0.5 * (zm + zr), zr + 0.04):
            add_bolt_c(bm, cp(side * (hx + 0.028), _cass_y(side * (hx + 0.028), zb) + 0.003, zb),
                       cd(0, 1, 0), size=0.0048, head_h=0.0035, shank=0.0, mat_idx=MAT_HARDWARE)

    # 2. Front, Center Divider (991.566.443.01), & Rear arched transverse cross-beams
    n_x = 16
    for zb, hw_z, hh_y in ((zf, 0.024, 0.012), (zm, 0.018, 0.009), (zr, 0.024, 0.012)):
        x_pts = []
        for i in range(n_x):
            u = -1.0 + 2.0 * (i / (n_x - 1))
            x = u * (hx + 0.010)
            x_pts.append((x, _cass_y(x, zb), zb))
        _add_curved_beam(bm, x_pts, half_w=hw_z, half_h=hh_y, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(0, 0, 1))

    # Front-center stamped aluminum motor mounting cradle plate bolted ahead of front crossbeam!
    mz = P["motor_z"]
    my = _cass_y(0.0, mz) - 0.004
    add_rbox(bm, 0.056, 0.036, 0.004, 0.002, cmat((0.0, my, 0.5 * (zf + mz)), (1, 0, 0), (0, 1, 0)), MAT_ALU_EXTRUDED, cuts=2)

    # 3. Four molded corner black angled drainage spigots (prominently visible on all 4 side elevations!)
    for side in (-1.0, 1.0):
        for (zc, dz_out) in ((zf - 0.010, +0.024), (zr + 0.010, -0.024)):
            sx = side * (hx - 0.006)
            sy = _cass_y(sx, zc) - 0.006
            p0 = cp(sx, sy + 0.006, zc)
            p1 = cp(sx + side * 0.008, sy - 0.034, zc + dz_out)
            add_cyl(bm, p0, p1, 0.0082, 0.0068, MAT_ANODIZED_BLACK, nseg=14)
            # Corner gusset boss tying spigot solidly into cassette frame
            add_rbox(bm, 0.016, 0.016, 0.012, 0.003, cmat((sx, sy + 0.002, zc), (1, 0, 0), (0, 1, 0)), MAT_ANODIZED_BLACK, cuts=1)

    return finalize_part("Sunroof991__cassette_frame", bm, mats, sharp_deg=44.0)


# =============================================================================
# OBJECT 2: Sunroof991__steel_lid_panel (991.566.343.01GRV)
# =============================================================================
def build_steel_lid_panel(mats):
    """Gently crowned Platinum Silver Metallic (1H/LM7T) external-sliding steel sunroof panel
    in slightly-open tilted pose over the rear half of the cassette (matching 11_sunroof_cassette refs!)."""
    bm = bmesh.new()
    lhx = P["lid_hx"]
    z0, z1 = P["lid_z0"], P["lid_z1"]
    lf, lr = P["lid_lift_front"], P["lid_lift_rear"]

    nx, nz = 22, 18
    top_grid = []
    bot_grid = []
    old_f = set(bm.faces)

    for iz in range(nz):
        vz = iz / (nz - 1)
        z = z0 + (z1 - z0) * vz
        lift = lr * (1.0 - vz) + lf * vz
        row_t, row_b = [], []
        for ix in range(nx):
            ux = -1.0 + 2.0 * (ix / (nx - 1))
            # Superellipse corner rounding so the lid has authentic rounded Porsche steel-lid corners!
            r_corner = max(abs(ux), abs(2.0 * vz - 1.0))
            taper_x = 1.0 - 0.055 * (abs(2.0 * vz - 1.0) ** 6)
            x = ux * lhx * taper_x
            # Smooth compound dome crown matching Porsche 911 roof skin
            y_top = _cass_y(x, z) + lift + 0.014 * (1.0 - ux * ux) + 0.006 * (1.0 - (2.0 * vz - 1.0) ** 2)
            # Slight downward perimeter hem lip at outer edges
            edge_drop = 0.006 * (max(0.0, (r_corner - 0.85) / 0.15) ** 2)
            y_t = y_top - edge_drop
            y_b = y_t - 0.011
            row_t.append(bm.verts.new(cp(x, y_t, z)))
            row_b.append(bm.verts.new(cp(x, y_b, z)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    # Top painted steel skin (MAT_PLATINUM_SILVER)
    top_faces = []
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            f = bm.faces.new((top_grid[iz][ix], top_grid[iz][ix + 1], top_grid[iz + 1][ix + 1], top_grid[iz + 1][ix]))
            f.material_index = MAT_PLATINUM_SILVER
            f.smooth = True
            top_faces.append(f)

    # Bottom acoustic backing panel (MAT_ANODIZED_BLACK)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            f = bm.faces.new((bot_grid[iz][ix], bot_grid[iz + 1][ix], bot_grid[iz + 1][ix + 1], bot_grid[iz][ix + 1]))
            f.material_index = MAT_ANODIZED_BLACK
            f.smooth = True

    # Perimeter hemmed edge walls (MAT_ANODIZED_BLACK)
    for ix in range(nx - 1):
        f0 = bm.faces.new((top_grid[0][ix], bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1]))
        f1 = bm.faces.new((top_grid[-1][ix + 1], bot_grid[-1][ix + 1], bot_grid[-1][ix], top_grid[-1][ix]))
        f0.material_index = f1.material_index = MAT_ANODIZED_BLACK
    for iz in range(nz - 1):
        f0 = bm.faces.new((top_grid[iz + 1][0], bot_grid[iz + 1][0], bot_grid[iz][0], top_grid[iz][0]))
        f1 = bm.faces.new((top_grid[iz][-1], bot_grid[iz][-1], bot_grid[iz + 1][-1], top_grid[iz + 1][-1]))
        f0.material_index = f1.material_index = MAT_ANODIZED_BLACK

    # Inner stamped reinforcement side brackets underneath the lid where the scissor lift arms bolt on
    for side in (-1.0, 1.0):
        lx = side * (lhx - 0.032)
        z_m = 0.5 * (z0 + z1)
        y_m = _cass_y(lx, z_m) + 0.5 * (lf + lr) - 0.008
        add_rbox(bm, 0.012, 0.165, 0.006, 0.002, cmat((lx, y_m, z_m), (1, 0, 0), (0, 1, 0)), MAT_ANODIZED_BLACK, cuts=1)

    return finalize_part("Sunroof991__steel_lid_panel", bm, mats, sharp_deg=44.0)


# =============================================================================
# OBJECT 3: Sunroof991__drive_motor_ecu (991.624.909.00)
# =============================================================================
def build_drive_motor_ecu(mats):
    """Bosch/Webasto electric sunroof worm-gear drive motor + Hall-sensor anti-pinch ECU module
    mounted front-center on the cassette motor cradle plate (Z=+0.100)."""
    bm = bmesh.new()
    mz = P["motor_z"]
    my = _cass_y(0.0, mz) + 0.006
    _add_sunroof_motor_geom(bm, (0.0, my, mz), scale=P["motor_scale"], motor_dir_x=-1.0, ecu_dir_z=1.0)
    return finalize_part("Sunroof991__drive_motor_ecu", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 4: Sunroof991__guide_rails_cables (991.566.351.00 / 352.00 / 960.01)
# =============================================================================
def build_guide_rails_cables(mats):
    """Left & Right satin-black anodized multi-channel extruded aluminum guide rails (991.566.351.00 / 352.00),
    stamped 2-hole lateral mounting ear tabs, rectangular upper lid carrier bars, authentic curved 5-tooth
    serrated >PA< lifting cam racks & slotted guide linkages, silver spring-clip cable lock blocks,
    90-degree silver drive cable guide tubes, and exposed black spiral helical push-pull drive cables!"""
    bm = bmesh.new()
    hx = P["hx"]
    zf, zr = P["z_front"], P["z_rear"]
    z0, z1 = P["lid_z0"], P["lid_z1"]
    lf, lr = P["lid_lift_front"], P["lid_lift_rear"]
    mz = P["motor_z"]
    my = _cass_y(0.0, mz) + 0.004

    n_z = 16
    for side in (-1.0, 1.0):
        # 1. Satin-black anodized multi-channel extruded guide track (matches real 991.566.352.00 photos!)
        rx = side * (hx - 0.018)
        r_pts = []
        for i in range(n_z):
            z = zr + (zf - zr) * (i / (n_z - 1))
            r_pts.append((rx, _cass_y(rx, z) + 0.011, z))
        # Wide lower track base + twin raised parallel longitudinal channel ribs (multi-channel extrusion profile)
        _add_curved_beam(bm, r_pts, half_w=0.015, half_h=0.0045, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(1, 0, 0))
        for dx_wall in (-0.011, 0.0, +0.011):
            w_pts = [(rx + dx_wall, y + 0.005, z) for _, y, z in r_pts]
            _add_curved_beam(bm, w_pts, half_w=0.0022, half_h=0.0048, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(1, 0, 0))

        # Stamped satin-black lateral 2-hole mounting ear tabs along outer track edge (seen in rail_slider_34!)
        for z_tab in (zf - 0.075, 0.5 * (zf + zr), zr + 0.095):
            tx = rx + side * 0.022
            ty = _cass_y(tx, z_tab) + 0.008
            add_rbox(bm, 0.012, 0.0022, 0.020, 0.001, cmat((tx, ty, z_tab), (1, 0, 0), (0, 1, 0)), MAT_ANODIZED_BLACK, cuts=1)
            for dz_h in (-0.011, +0.011):
                add_bolt_c(bm, cp(tx + side * 0.003, ty + 0.002, z_tab + dz_h), cd(0, 1, 0),
                           size=0.0036, head_h=0.0024, shank=0.0, mat_idx=MAT_HARDWARE)

        # 2. Elevated Square-Section Satin-Black Steel Lid Carrier Rail Bar running cleanly underneath tilted steel lid
        #    (strictly ABOVE BIW roof cross-bow Y_max=1.281!)
        lx = side * (P["lid_hx"] - 0.032)
        bar_pts = [
            (lx, _cass_y(lx, z0 + 0.030) + lr - 0.008, z0 + 0.030),
            (lx, _cass_y(lx, 0.5 * (z0 + z1)) + 0.5 * (lf + lr) - 0.006, 0.5 * (z0 + z1)),
            (lx, _cass_y(lx, z1 - 0.020) + lf - 0.005, z1 - 0.020),
        ]
        _add_curved_beam(bm, bar_pts, half_w=0.0068, half_h=0.0045, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(1, 0, 0))

        # 3. Authentic Curved 5-Tooth Serrated >PA< Lifting Cam Mechanism & Slotted Guide Carrier (lifting_cam_detail!)
        #    Positioned in the 100% OPEN BIW rear roof bay (Z=[-0.84,-0.51]) so lift arms rise cleanly from track to external lid with 0 BIW clash!
        z_cam_f = z0 + 0.185   # -0.518 (cleanly aft of BIW bow Z=-0.470!)
        z_cam_r = z0 + 0.055   # -0.648
        y_rf = _cass_y(rx, z_cam_f) + 0.015
        y_rr = _cass_y(rx, z_cam_r) + 0.015
        add_rbox(bm, 0.010, 0.024, 0.0075, 0.002, cmat((rx, y_rf, z_cam_f), (1, 0, 0), (0, 1, 0)), MAT_ANODIZED_BLACK, cuts=1)
        add_rbox(bm, 0.010, 0.028, 0.0075, 0.002, cmat((rx, y_rr, z_cam_r), (1, 0, 0), (0, 1, 0)), MAT_ANODIZED_BLACK, cuts=1)
        # Pivot boss ring at front of lifting cam (exact match to left end of lifting_cam_detail.jpg!)
        add_cyl(bm, cp(rx - 0.008, y_rf + 0.007, z_cam_f + 0.010), cp(rx + 0.008, y_rf + 0.007, z_cam_f + 0.010),
                0.0075, 0.0075, MAT_ANODIZED_BLACK, nseg=16)
        add_cyl(bm, cp(rx - 0.009, y_rf + 0.007, z_cam_f + 0.010), cp(rx + 0.009, y_rf + 0.007, z_cam_f + 0.010),
                0.0042, 0.0042, MAT_HARDWARE, nseg=12)

        # Curved main stamped-steel/PA66 lifting cam blade sweeping upward from rail carriage to rear lid bar (strictly Z <= -0.505!)
        cam_pts = [
            (rx, y_rf + 0.005, z_cam_f + 0.006),
            (0.5 * (rx + lx), 0.5 * (y_rf + _cass_y(lx, z_cam_r + 0.05) + lr) - 0.004, 0.5 * (z_cam_f + z_cam_r)),
            (lx, _cass_y(lx, z_cam_r + 0.020) + lr - 0.010, z_cam_r + 0.020),
        ]
        _add_curved_beam(bm, cam_pts, half_w=0.0045, half_h=0.0100, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(1, 0, 0))
        # 5 prominent serrated ratchet teeth along upper rear arc of the >PA< lifting cam (signature feature in real photo!)
        for kt in range(5):
            u = 0.52 + 0.085 * kt
            zt = z_cam_f + (z_cam_r - z_cam_f) * u
            yt = y_rf + (_cass_y(lx, z_cam_r) + lr - 0.008 - y_rf) * u + 0.010
            xt = rx + (lx - rx) * u
            add_rbox(bm, 0.0036, 0.0045, 0.0055, 0.0008,
                     cmat((xt, yt, zt), (1, 0, 0), (0, 0.85, 0.52)), MAT_ANODIZED_BLACK, cuts=1)
        # Rear slotted cam support links connecting carriages cleanly up to lid carrier bar (strictly inside OPEN bay Z <= -0.505!)
        p_rail_r = cp(rx, y_rr + 0.004, z_cam_r)
        p_lid_r = cp(lx, _cass_y(lx, z0 + 0.045) + lr - 0.008, z0 + 0.045)
        p_lid_f = cp(lx, _cass_y(lx, z_cam_f - 0.010) + 0.5 * (lf + lr) - 0.006, z_cam_f - 0.010)
        add_cyl(bm, p_rail_r, p_lid_r, 0.0050, 0.0050, MAT_DARK_STEEL, nseg=12)
        add_cyl(bm, cp(rx, y_rf + 0.005, z_cam_f), p_lid_f, 0.0046, 0.0046, MAT_DARK_STEEL, nseg=12)

        # 4. Silver Spring-Clip Lock Block at Front End of Black Track + 90° Silver Aluminum Guide Tube
        #    + Exposed Black Helical Spiral Drive Cable into Webasto Motor Steel Pinion (exact match to rail_cable_full!)
        clip_z = zf - 0.018
        clip_y = _cass_y(rx, clip_z) + 0.012
        add_rbox(bm, 0.0095, 0.0065, 0.011, 0.0015, cmat((rx, clip_y, clip_z), (1, 0, 0), (0, 1, 0)), MAT_ALU_EXTRUDED, cuts=1)

        # Curved silver aluminum guide tube sweeping 90° smoothly from front track block toward center motor
        c_silver_pts = [
            cp(rx, clip_y, clip_z),
            cp(side * (hx + 0.008), _cass_y(side * (hx + 0.008), zf + 0.002) + 0.005, zf + 0.002),
            cp(side * (hx - 0.018), _cass_y(side * (hx - 0.018), mz - 0.006) - 0.004, mz - 0.006),
            cp(side * 0.125, _cass_y(side * 0.125, mz - 0.004) - 0.007, mz - 0.004),
        ]
        add_tube_c(bm, c_silver_pts, 0.0044, mat_idx=MAT_ALU_EXTRUDED, spline=True, nseg=12)
        # Exposed black spiral-wound push-pull helical drive cable entering center Webasto steel pinion housing
        c_helix_pts = [
            cp(side * 0.128, _cass_y(side * 0.128, mz - 0.004) - 0.007, mz - 0.004),
            cp(side * 0.065, my - 0.010, mz - 0.003),
            cp(side * 0.012, my - 0.013, mz - 0.001),
        ]
        add_tube_c(bm, c_helix_pts, 0.0036, mat_idx=MAT_ANODIZED_BLACK, spline=True, nseg=12)

    return finalize_part("Sunroof991__guide_rails_cables", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 5: Sunroof991__wind_deflector_mesh (9P1.898.511 / 991.566.161.00)
# =============================================================================
def build_wind_deflector_mesh(mats):
    """Pop-up aerodynamic black fine-mesh wind deflector screen + angled upper frame rail + dual hinged side arms."""
    bm = bmesh.new()
    wd_hx = P["hx"] - 0.044
    z_base = P["z_front"] - 0.018
    z_top = z_base - 0.056
    h_pop = 0.062

    # 1. Arched upper molded deflector lip bar & lower hinge base rail
    n_x = 14
    top_pts, bot_pts = [], []
    for i in range(n_x):
        u = -1.0 + 2.0 * (i / (n_x - 1))
        x = u * wd_hx
        yb = _cass_y(x, z_base) + 0.012
        yt = _cass_y(x, z_top) + 0.012 + h_pop
        bot_pts.append((x, yb, z_base))
        top_pts.append((x, yt, z_top))
    _add_curved_beam(bm, top_pts, half_w=0.006, half_h=0.0055, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(0, 0, 1))
    _add_curved_beam(bm, bot_pts, half_w=0.006, half_h=0.0045, mat_idx=MAT_ANODIZED_BLACK, perp_axis=(0, 0, 1))

    # 2. Stretched fine acoustic charcoal mesh screen panel (2-sided thin sheet + crisp vertical tension ribs)
    old_f = set(bm.faces)
    v_top_f, v_bot_f = [], []
    v_top_b, v_bot_b = [], []
    for (x, yt, zt), (_, yb, zb) in zip(top_pts, bot_pts):
        v_top_f.append(bm.verts.new(cp(x, yt - 0.002, zt + 0.0015)))
        v_bot_f.append(bm.verts.new(cp(x, yb + 0.002, zb + 0.0015)))
        v_top_b.append(bm.verts.new(cp(x, yt - 0.002, zt - 0.0015)))
        v_bot_b.append(bm.verts.new(cp(x, yb + 0.002, zb - 0.0015)))
    for i in range(n_x - 1):
        bm.faces.new((v_bot_f[i], v_bot_f[i + 1], v_top_f[i + 1], v_top_f[i]))
        bm.faces.new((v_top_b[i], v_top_b[i + 1], v_bot_b[i + 1], v_bot_b[i]))
    _tag_new(bm, old_f, MAT_MESH_SCREEN, smooth=True)

    # 3. Twin articulated hinged side pivot arms anchoring deflector ends cleanly into the guide rails!
    for side in (-1.0, 1.0):
        ax = side * wd_hx
        rx = side * (P["hx"] - 0.018)
        p_top = cp(ax, _cass_y(ax, z_top) + 0.012 + h_pop, z_top)
        p_hinge = cp(rx, _cass_y(rx, z_base - 0.145) + 0.016, z_base - 0.145)
        p_front = cp(ax, _cass_y(ax, z_base) + 0.012, z_base)
        add_cyl(bm, p_top, p_hinge, 0.0046, 0.0046, MAT_ANODIZED_BLACK, nseg=12)
        add_cyl(bm, p_top, p_front, 0.0042, 0.0042, MAT_ANODIZED_BLACK, nseg=12)
        add_cyl(bm, p_hinge, cp(rx, _cass_y(rx, z_base - 0.145) + 0.012, z_base - 0.145), 0.0065, 0.0065, MAT_HARDWARE, nseg=12)

    return finalize_part("Sunroof991__wind_deflector_mesh", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 6: Sunroof991__perimeter_weatherseals (9P1.898.522.A / 9P1.877.441 / 991.566.901.00)
# =============================================================================
def build_perimeter_weatherseals(mats):
    """Continuous outer EPDM aperture weatherseal + inner water-channel seal + left/right side track trim strips."""
    bm = bmesh.new()
    hx = P["hx"] - 0.036
    zf = P["z_front"] - 0.018
    zr = P["z_rear"] + 0.018

    # 1. Continuous closed EPDM rubber aperture seal loop hugging the top rim of the cassette frame (strictly below BIW bow!)
    loop_pts = []
    # Front edge (-hx -> +hx)
    for i in range(10):
        x = -hx + 2.0 * hx * (i / 9.0)
        loop_pts.append(cp(x, _cass_y(x, zf) + 0.012, zf))
    # Left edge (+hx, zf -> zr)
    for i in range(1, 14):
        z = zf + (zr - zf) * (i / 13.0)
        loop_pts.append(cp(hx, _cass_y(hx, z) + 0.012, z))
    # Rear edge (+hx -> -hx)
    for i in range(1, 10):
        x = hx - 2.0 * hx * (i / 9.0)
        loop_pts.append(cp(x, _cass_y(x, zr) + 0.012, zr))
    # Right edge (-hx, zr -> zf)
    for i in range(1, 14):
        z = zr + (zf - zr) * (i / 13.0)
        loop_pts.append(cp(-hx, _cass_y(-hx, z) + 0.012, z))

    old_f = set(bm.faces)
    sweep_bm(bm, loop_pts + [loop_pts[0]], 0.0060, nseg=12, cap0=True, cap1=True)
    _tag_new(bm, old_f, MAT_RUBBER, smooth=True)

    # 2. Left & Right outer transport-track rubber trim seals (991.566.901.00 / 902.00)
    for side in (-1.0, 1.0):
        sx = side * (P["hx"] + 0.008)
        s_pts = [cp(sx, _cass_y(sx, zr + (zf - zr) * (i / 13.0)) + 0.012, zr + (zf - zr) * (i / 13.0)) for i in range(14)]
        add_tube_c(bm, s_pts, 0.0044, mat_idx=MAT_RUBBER, spline=True, nseg=10)

    return finalize_part("Sunroof991__perimeter_weatherseals", bm, mats, sharp_deg=44.0)


# =============================================================================
# OBJECT 7: Sunroof991__inner_sunshade_liner (991.555.591.01)
# =============================================================================
def build_inner_sunshade_liner(mats):
    """Dark anthracite Porsche Alcantara sliding inner sunshade panel (tucked into rear half of cassette
    underside with recessed finger-pull pocket, matching 06_ref_bottom!) + inner aperture trim surround."""
    bm = bmesh.new()
    hx_in = P["hx"] - 0.036
    zf = P["z_front"] - 0.022
    zm = P["z_mid"]
    zr = P["z_rear"] + 0.024

    # 1. Anthracite Alcantara sliding sunshade panel spanning rear half (Z in [zr..zm]) on cassette underside
    nx, nz = 16, 12
    top_g, bot_g = [], []
    old_f = set(bm.faces)
    for iz in range(nz):
        z = zr + (zm - zr) * (iz / (nz - 1))
        rt, rb = [], []
        for ix in range(nx):
            x = -hx_in + 2.0 * hx_in * (ix / (nx - 1))
            y_b = _cass_y(x, z) - 0.013
            rt.append(bm.verts.new(cp(x, y_b + 0.007, z)))
            rb.append(bm.verts.new(cp(x, y_b, z)))
        top_g.append(rt)
        bot_g.append(rb)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            bm.faces.new((top_g[iz][ix], top_g[iz][ix + 1], top_g[iz + 1][ix + 1], top_g[iz + 1][ix]))
            bm.faces.new((bot_g[iz][ix], bot_g[iz + 1][ix], bot_g[iz + 1][ix + 1], bot_g[iz][ix + 1]))
    for ix in range(nx - 1):
        bm.faces.new((top_g[0][ix], bot_g[0][ix], bot_g[0][ix + 1], top_g[0][ix + 1]))
        bm.faces.new((top_g[-1][ix + 1], bot_g[-1][ix + 1], bot_g[-1][ix], top_g[-1][ix]))
    for iz in range(nz - 1):
        bm.faces.new((top_g[iz + 1][0], bot_g[iz + 1][0], bot_g[iz][0], top_g[iz][0]))
        bm.faces.new((top_g[iz][-1], bot_g[iz][-1], bot_g[iz + 1][-1], top_g[iz + 1][-1]))
    _tag_new(bm, old_f, MAT_ALCANTARA_DARK, smooth=True)

    # Recessed black molded finger-pull grip pocket at front center edge of sliding sunshade (seen in 06_ref_bottom!)
    y_pull = _cass_y(0.0, zm - 0.028) - 0.013
    add_rbox(bm, 0.056, 0.014, 0.0055, 0.002, cmat((0.0, y_pull, zm - 0.028), (1, 0, 0), (0, 1, 0)), MAT_ANODIZED_BLACK, cuts=2)

    # 2. Inner Alcantara sunroof opening surround trim collar (991.555.591.01) framing the underside aperture
    for side in (-1.0, 1.0):
        tx = side * (hx_in + 0.012)
        s_pts = [(tx, _cass_y(tx, zr + (zf - zr) * (i / 13.0)) - 0.011, zr + (zf - zr) * (i / 13.0)) for i in range(14)]
        _add_curved_beam(bm, s_pts, half_w=0.018, half_h=0.0055, mat_idx=MAT_ALCANTARA_DARK, perp_axis=(1, 0, 0))
    for zb in (zf, zr):
        x_pts = [(-hx_in + 2.0 * hx_in * (i / 11.0), _cass_y(-hx_in + 2.0 * hx_in * (i / 11.0), zb) - 0.011, zb) for i in range(12)]
        _add_curved_beam(bm, x_pts, half_w=0.018, half_h=0.0055, mat_idx=MAT_ALCANTARA_DARK, perp_axis=(0, 0, 1))

    return finalize_part("Sunroof991__inner_sunshade_liner", bm, mats, sharp_deg=44.0)


# =============================================================================
# OBJECT 8: Sunroof991__drain_hoses_4corner (991.562.363.02 / 991.562.364.02)
# =============================================================================
def build_drain_hoses_4corner(mats):
    """4-corner flexible sunroof drainage hoses running cleanly down the A-pillars & C-pillars
    from the 4 cassette drain spigots (extra_export_objs — hidden during 7-view cassette IoU fit!)."""
    bm = bmesh.new()
    hx = P["hx"]
    zf, zr = P["z_front"], P["z_rear"]

    for side in (-1.0, 1.0):
        # Front A-pillar drain hose: exits front spigot -> routes cleanly along cabin/inboard side of BIW A-pillar steel tube!
        sx_f = side * (hx - 0.006)
        sy_f = _cass_y(sx_f, zf - 0.010) - 0.036
        front_hose = [
            cp(sx_f + side * 0.008, sy_f, zf + 0.014),
            cp(side * 0.450, 1.175, 0.140),
            cp(side * 0.505, 1.148, 0.245),
            cp(side * 0.535, 1.088, 0.345),
            cp(side * 0.562, 1.005, 0.448),
            cp(side * 0.585, 0.875, 0.570),
            cp(side * 0.618, 0.660, 0.680),
        ]
        add_tube_c(bm, front_hose, 0.0055, mat_idx=MAT_RUBBER, spline=True, nseg=10)
        # Spring hose clamp at spigot & rubber duckbill check valve at lower cowl exit
        add_cyl(bm, cp(sx_f + side * 0.006, sy_f + 0.010, zf + 0.008),
                cp(sx_f + side * 0.009, sy_f - 0.002, zf + 0.016), 0.0085, 0.0085, MAT_STAINLESS, nseg=14)
        add_cyl(bm, cp(side * 0.618, 0.664, 0.680), cp(side * 0.620, 0.636, 0.688), 0.0082, 0.0050, MAT_COMPOSITE, nseg=12)

        # Rear C-pillar drain hose: exits rear spigot -> routes cleanly along cabin/inboard side of BIW C-pillar steel tube!
        sx_r = side * (hx - 0.006)
        sy_r = _cass_y(sx_r, zr + 0.010) - 0.036
        rear_hose = [
            cp(sx_r + side * 0.008, sy_r, zr - 0.014),
            cp(side * 0.440, 1.135, -0.810),
            cp(side * 0.468, 1.085, -0.975),
            cp(side * 0.478, 1.022, -1.140),
            cp(side * 0.462, 0.960, -1.275),
            cp(side * 0.456, 0.880, -1.335),
        ]
        add_tube_c(bm, rear_hose, 0.0055, mat_idx=MAT_RUBBER, spline=True, nseg=10)
        add_cyl(bm, cp(sx_r + side * 0.006, sy_r + 0.010, zr - 0.008),
                cp(sx_r + side * 0.009, sy_r - 0.002, zr - 0.016), 0.0085, 0.0085, MAT_STAINLESS, nseg=14)
        add_cyl(bm, cp(side * 0.456, 0.885, -1.335), cp(side * 0.460, 0.862, -1.338), 0.0082, 0.0050, MAT_COMPOSITE, nseg=12)

    return finalize_part("Sunroof991__drain_hoses_4corner", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 9: Sunroof991__overhead_switch_console (991.613.124.011E0 / 991.613.224.011E0)
# =============================================================================
def build_overhead_switch_console(mats):
    """Porsche 991.1 PR 651 overhead electric sunroof rocker/tilt switch console module
    mounted cleanly behind front dome console (Z=+0.104, strictly clearing dome Z>=0.133) + shielded harness into motor 6-pin ECU plug."""
    bm = bmesh.new()
    sx, sy, sz = 0.0, 1.164, 0.098

    # 1. Matte-black 1E0 PR 651 switch housing module recessed into overhead dome rear bezel
    mat_sw = cmat((sx, sy, sz), (1, 0, 0), (0, 0.990, 0.140))
    add_rbox(bm, 0.036, 0.018, 0.009, 0.003, mat_sw, MAT_MOTOR_BLACK, cuts=2)
    # Brushed galvanized-silver decorative surround frame around sunroof rocker
    add_rbox(bm, 0.022, 0.012, 0.0025, 0.001, cmat((sx, sy - 0.009, sz), (1, 0, 0), (0, 0.990, 0.140)), MAT_ALU_EXTRUDED, cuts=1)
    # Tactile 3-way slide/tilt rocker paddle protruding downward for driver finger operation
    add_rbox(bm, 0.016, 0.009, 0.006, 0.0018, cmat((sx, sy - 0.013, sz - 0.001), (1, 0, 0), (0, 0.990, 0.140)), MAT_MOTOR_BLACK, cuts=2)
    # Subtle metallic accent bar on rocker tip
    add_rbox(bm, 0.012, 0.002, 0.0015, 0.0005, cmat((sx, sy - 0.0185, sz - 0.004), (1, 0, 0), (0, 0.990, 0.140)), MAT_STAINLESS, cuts=1)

    # 2. 6-wire braided electrical control harness connecting switch module -> Webasto Motor 6-pin ECU plug!
    mz = P["motor_z"]
    my = _cass_y(0.0, mz) + 0.006
    s = P["motor_scale"]
    # Matches new under-barrel Webasto 6-pin connector at (-0.056*s, my + 0.001*s, mz + 0.015*s)!
    ecu_plug = cp(-0.068 * s, my + 0.001 * s, mz + 0.015 * s)
    h_pts = [
        cp(sx - 0.014, sy + 0.006, sz),
        cp(-0.048, sy + 0.016, sz + 0.002),
        cp(-0.068 * s, my - 0.008, mz + 0.024 * s),
        ecu_plug,
    ]
    add_tube_c(bm, h_pts, 0.0036, mat_idx=MAT_COMPOSITE, spline=True, nseg=10)
    # Mating 6-pin automotive connector plug seated cleanly at Webasto ECU socket
    add_rbox(bm, 0.009, 0.008, 0.010, 0.0015,
             cmat((-0.072 * s, my + 0.001 * s, mz + 0.015 * s), (1, 0, 0), (0, 1, 0)), MAT_MOTOR_BLACK, cuts=1)

    return finalize_part("Sunroof991__overhead_switch_console", bm, mats, sharp_deg=42.0)


def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_sunroof_materials()
    o_frame = build_cassette_frame(mats)
    o_lid = build_steel_lid_panel(mats)
    o_motor = build_drive_motor_ecu(mats)
    o_rails = build_guide_rails_cables(mats)
    o_wind = build_wind_deflector_mesh(mats)
    o_seals = build_perimeter_weatherseals(mats)
    o_shade = build_inner_sunshade_liner(mats)
    o_drains = build_drain_hoses_4corner(mats)
    o_switch = build_overhead_switch_console(mats)

    core_objs = [o_frame, o_lid, o_motor, o_rails, o_wind, o_seals, o_shade]
    extra_objs = [o_drains, o_switch]
    # Surgical BIW clearance pass guaranteeing 0 overlaps with BIW991__801_040__greenhouse_pillars_22MnB5
    biw_bvhs = load_biw_bvhs()
    for o in core_objs + extra_objs:
        if o.name == "Sunroof991__steel_lid_panel":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (0.0, 1.0, 0.0),
                step=0.003, pad_margin=0.0025, max_iters=24, smooth_rings=2,
            )
        elif o.name == "Sunroof991__drain_hoses_4corner":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (-math.copysign(0.75, x), -0.58, -0.32 if z > 0.0 else 0.32),
                step=0.003, pad_margin=0.0025, max_iters=32, smooth_rings=2,
            )
        else:
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (0.0, -1.0, 0.0),
                step=0.003, pad_margin=0.0025, max_iters=24, smooth_rings=2,
            )
    return core_objs, extra_objs, mats


def _build_cassette_fit_specs(refs_dir: Path, fast: bool = False):
    """7-view fit specs aligned to `11_sunroof_cassette/refs/`:
      - 01_ref_rear.png   : rear elevation (lid in foreground, wind mesh behind) -> az ~ 180
      - 02_ref_front.png  : front elevation (motor in foreground center)        -> az ~ 0
      - 03_ref_left.png   : left side (motor on LEFT, lid on RIGHT)             -> az ~ +90
      - 04_ref_right.png  : right side (lid on LEFT, motor on RIGHT)            -> az ~ -90
      - 05_ref_top.png    : top plan (motor on LEFT, lid on RIGHT)              -> el=+90, roll auto
      - 06_ref_bottom.png : underside (motor on LEFT, Alcantara shade on RIGHT) -> el=-90, roll auto
      - 00_ref_45deg_hero : front-left 3/4 elevated                             -> az ~ 30..65, el ~ 22..40
    """
    hero_az = [32, 40, 48, 56] if fast else list(range(15, 80, 10))
    hero_el = (22, 30, 38) if fast else (18, 26, 34, 42)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["front"]["el"] = (12, 18, 24)
    specs["rear"]["el"] = (12, 18, 24)
    specs["left"]["az"] = (84, 90, 96)
    specs["right"]["az"] = (-96, -90, -84)
    if fast:
        for k in ("rear", "front", "left", "right"):
            specs[k]["el"] = (0,)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (90,) if k == "top" else (-90,)
            specs[k]["lens"] = (120,)
    return specs


def _build_motor_fit_specs(refs_dir: Path, fast: bool = False):
    """7-view fit specs aligned to `12_sunroof_motor/refs/` (DC motor extends -X, ECU extends +Z):
      - 01_ref_rear.png   : looking at DC motor back cap (-X -> +X, ECU on right) -> az ~ +90
      - 02_ref_front.png  : looking at alu gearbox end (+X -> -X, ECU on left)    -> az ~ -90
      - 03_ref_left.png   : ECU in foreground, DC motor on LEFT (+Z -> -Z)        -> az ~ 0
      - 04_ref_right.png  : Gearbox in foreground, DC motor on RIGHT (-Z -> +Z)   -> az ~ 180
      - 05_ref_top.png    : top down (hex Allen socket)                           -> el=+90, roll auto
      - 06_ref_bottom.png : bottom up (bronze 16-tooth pinion gear)               -> el=-90, roll auto
      - 00_ref_45deg_hero : front-left 3/4 elevated (motor front-left, ECU right) -> az ~ 25..65, el ~ 20..38
    """
    hero_az = [32, 42, 52, 62] if fast else list(range(15, 85, 10))
    hero_el = (22, 30, 38) if fast else (18, 26, 34, 42)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["rear"]["az"] = (84, 90, 96)
    specs["rear"]["el"] = (0, 8, 16)
    specs["front"]["az"] = (-96, -90, -84)
    specs["front"]["el"] = (-6, 0, 8)
    specs["left"]["az"] = (-6, 0, 6)
    specs["right"]["az"] = (174, 180, 186)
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

    # ---- Standalone Bosch/Webasto Sunroof Drive Motor 7-View Fit & Cycles Board ----
    if mode in ("motor_fit", "motor_fitfast", "motor_all"):
        MOTOR_OUT_DIR.mkdir(parents=True, exist_ok=True)
        round_dir = MOTOR_OUT_DIR / round_tag
        round_dir.mkdir(parents=True, exist_ok=True)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = build_sunroof_materials()
        bm = bmesh.new()
        _add_sunroof_motor_geom(bm, (0.0, 0.050, 0.0), scale=1.0, motor_dir_x=-1.0, ecu_dir_z=1.0)
        motor_obj = finalize_part("Standalone_Sunroof_Motor_99162490900", bm, mats, sharp_deg=42.0)

        rep = audit_assembly([motor_obj], out_dir=str(round_dir), gap_tol=0.008, symmetry_axis=None)
        print(f"MOTOR_AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        if mode in ("motor_fit", "motor_fitfast") or not (round_dir / "camera_fit.json").exists():
            specs = _build_motor_fit_specs(MOTOR_REFS_DIR, fast=(mode == "motor_fitfast"))
            verts = gather_verts([motor_obj])
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=(mode == "motor_fitfast"))
            compose_round_sheet(MOTOR_SLUG, round_tag, round_dir, MOTOR_OUT_DIR / f"progress_{round_tag}.jpg")

        if mode == "motor_all":
            studio_dir = MOTOR_OUT_DIR / "final_studio_7views"
            studio_dir.mkdir(parents=True, exist_ok=True)
            with gpu_lock():
                verts = gather_verts([motor_obj])
                setup_cycles(96, res=(960, 720))
                stage = setup_stage(float(verts[:, 2].min()) - 0.002, hdri_strength=0.72)
                views = load_fitted_views(str(round_dir), {}, margin=0.05, add_missing=True)
                for vn, (d, kw) in views.items():
                    # Hide floor for negative-elevation or bottom views so ground never clips the underside gear!
                    floor_obj = bpy.data.objects.get("Floor")
                    if floor_obj:
                        floor_obj.hide_render = (vn == "bottom" or d[2] < -0.02)
                    render_view(stage, verts, d, str(studio_dir / f"studio_{vn}.png"), nogrid=True, **kw)
            compose_final_studio_sheet(
                MOTOR_SLUG, MOTOR_REFS_DIR, studio_dir, round_dir / "camera_fit.json",
                MOTOR_OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
            )
            fit_summary = json.loads((round_dir / "camera_fit.json").read_text(encoding="utf-8")).get("_summary", {})
            (MOTOR_OUT_DIR / "final_metrics.json").write_text(json.dumps({
                "slug": MOTOR_SLUG, "audit": rep["passed"], "triangles": rep["triangles"], "fit_summary": fit_summary,
            }, indent=2), encoding="utf-8")
            print(f"DONE_MOTOR_7VIEW iou={fit_summary.get('mean_iou')} ef1={fit_summary.get('mean_edge_f1')}")
        return

    # ---- Full 9-Subpart 1:1 Car-Space PR 651 Sunroof Assembly ----
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    core_objs, extra_objs, mats = build_all()
    all_objs = core_objs + extra_objs

    if mode == "audit":
        rep = audit_assembly(all_objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"],
            "triangles": rep["triangles"],
            "floating_groups": rep["floating_groups"],
            "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
        }))
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(all_objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        for o in extra_objs:
            o.hide_viewport = True
            o.hide_render = True

        specs = _build_cassette_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(core_objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")

        for o in extra_objs:
            o.hide_viewport = False
            o.hide_render = False
        return

    if mode == "export":
        t0 = time.time()
        rep = audit_assembly(all_objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT_EXPORT passed={rep['passed']} meshes={rep['meshes']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        tex_dir = BENCH_DIR / "textures_11_sunroof_v2"
        with gpu_lock():
            bake_sec = _bake_atlas(all_objs, mats, SLUG, tex_dir, res=2048)
            print(f"BAKED_SUNROOF_2K_PBR sec={bake_sec:.2f}")
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))
        bpy.ops.object.select_all(action="DESELECT")
        for o in all_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = all_objs[0]
        EXPORT_GLB.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=str(EXPORT_GLB),
            use_selection=True,
            export_format="GLB",
            export_apply=True,
            export_yup=True,
            export_normals=True,
            export_texcoords=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
        )
        print(f"EXPORTED_SUNROOF_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB) elapsed={time.time() - t0:.2f}s")
        return

    if mode == "all":
        fit_dir = OUT_DIR / round_tag
        if not (fit_dir / "camera_fit.json").exists():
            for o in extra_objs:
                o.hide_viewport = True
                o.hide_render = True
            specs = _build_cassette_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(core_objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(fit_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, fit_dir, OUT_DIR / f"progress_{round_tag}.jpg")
            for o in extra_objs:
                o.hide_viewport = False
                o.hide_render = False

        bake_export_and_render_7views(
            slug=SLUG,
            objs=core_objs,
            proc_mats=mats,
            refs_dir=REFS_DIR,
            out_dir=OUT_DIR,
            fit_dir=fit_dir,
            export_glb_path=EXPORT_GLB,
            export_blend_path=EXPORT_BLEND,
            bake_res=2048,
            samples=96,
            symmetry_axis=None,
            gap_tol=0.012,
            extra_export_objs=extra_objs,
        )


if __name__ == "__main__":
    main()
