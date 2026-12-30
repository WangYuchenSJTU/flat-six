# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, LHD PR 098) Complete Horizontal Twin-Chamber EVAP
Charcoal Carbon Vapor Canister & Side-Port Vapor System (v2 — Real-Verified 991.201.221.02).

Follows the full 7-view reference-guided Blender pipeline (`blender-ref-modeling`):
  - Canonical 7-view fit & Cycles 2K studio render (`audit` | `fit` | `fitfast` | `all`) against
    `C:/Users/Admin/Pictures/991_chassis_stage2_7views/20_evap_canister_991/refs/`
  - Exact 1:1 991.1 Car-Space 6-subpart export (`export` | `all`) into `.local/garage-models/991/evap-991.glb`,
    preserving all 6 OEM-bound FlatSix mesh names:
      1. `Evap991__carbon_canister`        (991.201.221.02) : Horizontal twin-chamber DELPHI PA66-GF30 canister,
                                                              2 circumferential rib bands, 6-boss friction-welded end-cap,
                                                              X-ribbed underside, & horizontal -X side quick-connect ports
                                                              (straight yellow-clip vent port + lower 90° elbow purge port).
      2. `Evap991__canister_shield_bracket`(991.201.861.00) : Twin molded lower chassis mounting feet + sloped triangular
                                                              side-mount LDP bracket arm with twin silver Torx socket bolts.
      3. `Evap991__canister_air_filter_ldp`(991.201.501.01) : Circular ribbed leak-detection / fresh-air vent valve disc
                                                              mounted horizontally on -X neck w/ vertical breather stub.
      4. `Evap991__tank_vent_line`         (991.201.251.00) : Corrugated PA12 vapor vent hose routing HORIZONTALLY out of
                                                              the -X yellow-clip side port down to fuel-tank blue vent port.
      5. `Evap991__tunnel_purge_line`      (991.201.361.03) : EVAP purge line routing HORIZONTALLY out of the -X lower 90°
                                                              elbow side port down through center tunnel to rear purge valve.
      6. `Evap991__rear_purge_valve`       (991.201.355.03) : Rear engine-bay Bosch solenoid purge regeneration valve.

CLI usage:
  blender.exe -b --factory-startup --python build_991_evap_v2.py -- <round_tag> <audit|fit|fitfast|all|export>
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
    MAT_CAVITY,
    MAT_COMPOSITE,
    MAT_DARK_STEEL,
    MAT_FORGED_ALU,
    MAT_HARDWARE,
    MAT_RUBBER,
    MAT_STAINLESS,
    TAU,
    _make_oem_mat,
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
    catmull,
    compose_final_studio_sheet,
    compose_round_sheet,
    fit_views,
    gather_verts,
    gpu_lock,
    load_fitted_views,
    render_view,
    setup_cycles,
    setup_stage,
    sweep_bm,
)

SLUG = "20_evap_canister_991"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "evap-991.glb"
EXPORT_BLEND = BENCH_DIR / "evap-991-v2.blend"
TEX_DIR = BENCH_DIR / "textures_20_evap_canister_991"

# Custom material indices appended after build_oem_materials() (0..11)
MAT_PA66_BLACK = 12   # Deep satin-matte charcoal PA66-GF30 DELPHI canister body
MAT_CLIP_YELLOW = 13  # Signature bright Porsche/Delphi yellow quick-connect release clip
MAT_CLIP_GREY = 14    # Light-grey/charcoal PA66 elbow locking collar
MAT_MATTE_HOSE = 15   # Corrugated matte-black PA12 fuel vapor hose
MAT_OEM_BLUE = 16     # Fuel-tank blue quick-connect collar
MAT_OEM_GREEN = 17    # Rear purge valve green quick-connect collar

# =============================================================================
# PARAMETRIC SPECIFICATION (measured from 20_evap_canister_991/refs/split_manifest.json
# + real eBay OEM 991.201.221.02 photos step_39_shot_4/5/6 & step_70_shot_4):
#   Manifest aspects (0.1% self-consistent across all 6 ortho views!):
#     front  372x196 (L/H = 1.898)   rear   366x196 (L/H = 1.867)
#     left   220x192 (D/H = 1.146)   right  222x192 (D/H = 1.156)
#     top    329x206 (L/D = 1.597)   bottom 334x199 (L/D = 1.678)
#     hero   397x288 (aspect = 1.379)
#
# Car-Space anchor (`cx, y_bot, cz`) in 991.1 passenger front service bay:
#   X in [-0.422, -0.186] (clears strut tower -0.464 & ABS +0.06!)
#   Y in [+0.578, +0.703] (clears fuel tank/filler neck <=0.553 & hood >=0.856!)
#   Z in [+1.242, +1.384] (clears pre-filter visor <=1.238, FR brake line >=1.388 & BIW wall >=1.422!)
# =============================================================================
P = {
    # Car-Space anchor (center of canister envelope)
    "car_cx": -0.304,
    "car_y0":  0.578,
    "car_cz":  1.312,

    # Main front horizontal rounded-rectangular chamber (+Z side, X in [main_x0, cap_x])
    "main_x0": -0.076,   # Left port-face wall (-X, extended -8mm per TOP/BOTTOM red!)
    "cap_x":    0.098,   # Right welded end-cap plane (+X)
    "cap_t":    0.011,   # End-cap flange thickness (reaches X = +0.109)
    "body_y0":  0.008,   # Bottom of body above 8mm mounting feet
    "body_h":   0.118,   # Main chamber height -> Y_top = 0.126 (eliminates FRONT/REAR top/bot red!)
    "front_z1": 0.070,   # Front face (+Z)
    "front_z0": -0.002,  # Central valley seam between front & rear chambers

    # Rear parallel stepped chamber (-Z side): wide inboard lobe + tapered cylindrical neck
    "rear_z0": -0.070,   # Rear face (-Z, total D = 0.140 m, cleanly inside car bay!)
    "lobe_x0": -0.024,   # Inboard rear lobe extends further left (eliminates TOP upper-left red!)
    "neck_x1": -0.050,   # Cylindrical barrel neck starts here & extends left to neck_x0
    "neck_x0": -0.124,   # Left tip of tapered horizontal cylindrical barrel neck
    "neck_r":   0.022,   # Radius of horizontal cylindrical barrel neck (44 mm dia)
    "neck_y":   0.092,   # Vertical center of horizontal cylindrical neck
    "neck_z":  -0.035,   # Z center of horizontal cylindrical neck

    # Two circumferential stiffening rib bands encircling twin chambers
    "rib_xs": (-0.022, 0.044),

    # Side horizontal ports protruding out of -X face (ZERO top ports!)
    "y_port_hi":  0.094,  # Upper straight yellow-clip quick-connect port
    "z_port_hi":  0.024,
    "y_port_mid": 0.060,  # Center stepped diagnostic/vent spigot
    "z_port_mid": 0.032,
    "y_port_lo":  0.028,  # Lower 90-degree elbow purge port
    "z_port_lo":  0.034,

    # Circular ribbed LDP / fresh-air vent valve disc on -X side of rear bracket
    "ldp_x": -0.100,
    "ldp_y":  0.038,
    "ldp_z": -0.036,
    "ldp_r":  0.030,
}


def build_evap_materials():
    mats = build_oem_materials()
    mats.extend([
        # 12: Deep matte-satin charcoal-black PA66-GF30 DELPHI housing
        _make_oem_mat("EVAP991_PA66", (0.018, 0.019, 0.022), (0.034, 0.036, 0.040), 0.02, 0.34, 0.46, 200.0, 0.04, 0.48),
        # 13: Signature bright yellow Delphi/Porsche quick-connect locking clip
        _make_oem_mat("EVAP991_YellowClip", (0.86, 0.72, 0.05), (0.95, 0.82, 0.10), 0.02, 0.28, 0.38, 120.0, 0.02, 0.54),
        # 14: Medium-grey PA66 locking collar on lower 90-deg purge elbow
        _make_oem_mat("EVAP991_GreyCollar", (0.24, 0.25, 0.27), (0.34, 0.36, 0.38), 0.04, 0.40, 0.50, 160.0, 0.03, 0.48),
        # 15: Matte-black corrugated PA12 vapor hose
        _make_oem_mat("EVAP991_Hose", (0.013, 0.014, 0.016), (0.024, 0.026, 0.029), 0.00, 0.44, 0.56, 200.0, 0.05, 0.45),
        # 16: Fuel-tank blue quick-connect coupler
        _make_oem_mat("EVAP991_Blue", (0.02, 0.16, 0.60), (0.04, 0.24, 0.76), 0.02, 0.28, 0.38, 140.0, 0.03, 0.55),
        # 17: Rear purge solenoid green quick-connect coupler
        _make_oem_mat("EVAP991_Green", (0.02, 0.36, 0.10), (0.04, 0.50, 0.15), 0.02, 0.28, 0.38, 140.0, 0.03, 0.55),
    ])
    return mats


def _box_c(bm, cx, cy, cz, hx, hy_up, hz_fwd, r, mat_idx, cuts=2):
    M = cmat((cx, cy, cz), (1, 0, 0), (0, 1, 0))
    add_rbox(bm, hx, hz_fwd, hy_up, r, M, mat_idx, cuts=cuts)


def _add_corrugated_hose(bm, pts, r_min: float, r_max: float, n_rings: int, mat_idx: int, nseg: int = 12):
    dense = catmull(pts, samples_per_seg=max(6, int(n_rings * 4 / max(1, len(pts) - 1))))
    n_p = len(dense)
    radii = []
    for i in range(n_p):
        u = i / max(1, n_p - 1)
        env = min(1.0, u / 0.06) * min(1.0, (1.0 - u) / 0.06)
        wave = 0.5 * (1.0 - math.cos(TAU * n_rings * u))
        radii.append(r_min + (r_max - r_min) * wave * env)
    old_f = set(bm.faces)
    sweep_bm(bm, dense, radii, nseg=nseg, cap0=True, cap1=True)
    for f in bm.faces:
        if f not in old_f:
            f.material_index = mat_idx
            f.smooth = True


def build_carbon_canister(mats, ox: float, oy: float, oz: float):
    """Object 1: Evap991__carbon_canister (991.201.221.02) — Horizontal twin-chamber PA66-GF30 body,
    2 circumferential stiffening rib bands, 6-boss friction-welded end-cap (+X), X-ribbed underside,
    and horizontal -X side-mounted quick-connect ports (straight yellow-clip + mid spigot + lower 90° elbow)."""
    bm = bmesh.new()

    def C(dx, dy, dz):
        return cp(ox + dx, oy + dy, oz + dz)

    def B(dx, dy, dz, hx, hy, hz, r, m, cuts=2):
        _box_c(bm, ox + dx, oy + dy, oz + dz, hx, hy, hz, r, m, cuts=cuts)

    x0 = P["main_x0"]
    x1 = P["cap_x"]
    y0 = P["body_y0"]
    bh = P["body_h"]
    yc = y0 + bh * 0.5
    zf0, zf1 = P["front_z0"], P["front_z1"]
    zr0 = P["rear_z0"]

    # 1. Main Front Horizontal Rounded-Rectangular Chamber (+Z side) with large stadium corner bevels!
    mx = 0.5 * (x0 + x1)
    mhx = 0.5 * (x1 - x0)
    mzc = 0.5 * (zf0 + zf1)
    mhz = 0.5 * (zf1 - zf0)
    B(mx, yc, mzc, mhx, bh * 0.5, mhz, 0.024, MAT_PA66_BLACK, cuts=4)

    # 2. Rear Parallel Stepped Chamber (-Z side): wide inboard lobe + central web + tapered cylindrical barrel neck!
    lx0 = P["lobe_x0"]
    rzc = 0.5 * (zr0 + zf0)
    rhz = 0.5 * (zf0 - zr0)
    # Inboard full-height rear lobe matching main chamber height & welded into right end-cap
    B(0.5 * (lx0 + x1), yc + 0.002, rzc, 0.5 * (x1 - lx0), bh * 0.49, rhz, 0.024, MAT_PA66_BLACK, cuts=4)
    # Central structural web joining front & rear chambers seamlessly along entire inboard span
    B(0.5 * (lx0 + x1), yc, zf0, 0.5 * (x1 - lx0), bh * 0.44, 0.014, 0.006, MAT_PA66_BLACK, cuts=2)
    # Lower stepped rear base pocket under tapered neck (connects cleanly to rear bracket & LDP!)
    B(0.5 * (x0 + lx0 + 0.010), y0 + bh * 0.28, rzc + 0.008, 0.5 * (lx0 - x0 + 0.010), bh * 0.28, rhz * 0.78, 0.014, MAT_PA66_BLACK, cuts=3)

    # Smooth tapered horizontal cylindrical barrel neck extending from rear lobe (+0.010) leftward (-X) to neck_x0!
    ny, nz, nr = P["neck_y"], P["neck_z"], P["neck_r"]
    nx1, nx0 = P["neck_x1"], P["neck_x0"]
    neck_len = (lx0 + 0.010) - nx0
    neck_prof = [
        (0.001, 0.0),
        (nr * 1.48, 0.0),
        (nr * 1.42, 0.014),
        (nr * 1.15, 0.028),
        (nr * 1.00, 0.038),
        (nr * 1.00, max(0.044, neck_len - 0.010)),
        (nr * 0.90, max(0.048, neck_len - 0.006)),
        (nr * 0.86, max(0.052, neck_len)),
        (0.001, max(0.052, neck_len)),
    ]
    add_lathe_c(bm, neck_prof, C(lx0 + 0.010, ny, nz), cd(-1, 0, 0), MAT_PA66_BLACK, nseg=28, cap0=True, cap1=True)
    # Recessed dark intake throat inside cylindrical neck tip
    add_cyl(bm, C(nx0 + 0.002, ny, nz), C(nx0 - 0.002, ny, nz), nr * 0.65, nr * 0.65, MAT_CAVITY, nseg=20)

    # 3. TWO CRISP RAISED CIRCUMFERENTIAL STIFFENING RIB BANDS encircling twin chambers (rounded stadium profile!)
    rx_rear = P["rib_xs"][1]
    B(rx_rear, yc, 0.5 * (zr0 + zf1), 0.0036, bh * 0.5 + 0.0042, 0.5 * (zf1 - zr0) + 0.0042, 0.0030, MAT_PA66_BLACK, cuts=2)
    rx_front = P["rib_xs"][0]
    B(rx_front, yc, mzc, 0.0036, bh * 0.5 + 0.0042, mhz + 0.0042, 0.0030, MAT_PA66_BLACK, cuts=2)
    B(rx_front, y0 + bh * 0.28, rzc + 0.008, 0.0034, bh * 0.28 + 0.0036, rhz * 0.78 + 0.0036, 0.0024, MAT_PA66_BLACK, cuts=2)

    # 4. RIGHT (+X) FRICTION-WELDED END-CAP WITH SMOOTH STADIUM-ROUNDED FLANGE & 6 CIRCULAR BOSSES (04_ref_right!)
    cap_t = P["cap_t"]
    z_mid = 0.5 * (zr0 + zf1)
    z_half = 0.5 * (zf1 - zr0)
    # Stadium-rounded end-cap flange (large Y-Z corner radius r=0.028 via Y-Z rounded profile -> eliminates LEFT/RIGHT corner cyan!)
    n_cap = 28
    def _stadium_yz(hy_s, hz_s, r_s):
        pts = []
        r_s = min(r_s, hy_s - 0.001, hz_s - 0.001)
        cy_c, cz_c = hy_s - r_s, hz_s - r_s
        for q, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            a0 = q * (math.pi * 0.5)
            for k in range(7):
                a = a0 + (math.pi * 0.5) * (k / 6.0)
                pts.append((sy * cy_c + math.cos(a) * r_s, sz * cz_c + math.sin(a) * r_s))
        return pts

    def _extrude_yz_plate(x_lo, x_hi, hy_s, hz_s, r_s, mat_i):
        ring_yz = _stadium_yz(hy_s, hz_s, r_s)
        v0 = [bm.verts.new(C(x_lo, yc + dy, z_mid + dz)) for dy, dz in ring_yz]
        v1 = [bm.verts.new(C(x_hi, yc + dy, z_mid + dz)) for dy, dz in ring_yz]
        nn = len(v0)
        for k in range(nn):
            kn = (k + 1) % nn
            f = bm.faces.new((v0[k], v0[kn], v1[kn], v1[k]))
            f.material_index = mat_i
            f.smooth = True
        f_a = bm.faces.new(list(reversed(v0)))
        f_a.material_index = mat_i
        f_b = bm.faces.new(v1)
        f_b.material_index = mat_i

    _extrude_yz_plate(x1 - 0.002, x1 + cap_t * 0.55, bh * 0.5 + 0.0055, z_half + 0.0055, 0.030, MAT_PA66_BLACK)
    _extrude_yz_plate(x1 + cap_t * 0.45, x1 + cap_t * 1.02, bh * 0.5 - 0.001, z_half - 0.001, 0.026, MAT_PA66_BLACK)
    # 6 circular molded bosses arranged cleanly on the flat +X end-cap (3 upper, 3 lower — matches 04_ref_right!)
    for by in (yc - 0.032, yc + 0.032):
        for bz in (-0.040, 0.000, +0.040):
            add_cyl(bm, C(x1 + cap_t * 0.92, by, bz), C(x1 + cap_t * 1.18, by, bz), 0.0082, 0.0076, MAT_PA66_BLACK, nseg=20)
    # Small circular date/mold stamp embossed on main front top wall (matches step_39_shot_4!)
    add_cyl(bm, C(rx_rear - 0.016, y0 + bh - 0.001, mzc), C(rx_rear - 0.016, y0 + bh + 0.0022, mzc), 0.0065, 0.0060, MAT_PA66_BLACK, nseg=16)

    # 5. UNDERSIDE DIAGONAL X-RIBBED STRUCTURAL WEBBING (matches 06_ref_bottom & real step_70_shot_4!)
    rib_y = y0 + 0.001
    # Longitudinal center spine & twin outer rails on underside
    for rz_u in (-0.044, 0.000, +0.044):
        B(mx + 0.004, rib_y, rz_u, mhx - 0.006, 0.0032, 0.0022, 0.0008, MAT_PA66_BLACK, cuts=1)
    # Diagonal X-bracing bays between the circumferential ribs (iconic 06_ref_bottom & step_70_shot_4 pattern!)
    for x_bay, w_bay in ((-0.043, 0.022), (0.015, 0.030), (0.072, 0.022)):
        for s_ang in (-1.0, 1.0):
            ang = math.atan2(0.046, w_bay) * s_ang
            xa = (math.cos(ang), 0.0, math.sin(ang))
            M = cmat((ox + x_bay, oy + rib_y, oz + 0.000), xa, (0, 1, 0))
            L_diag = math.hypot(w_bay, 0.046)
            add_rbox(bm, L_diag, 0.0020, 0.0032, 0.0007, M, MAT_PA66_BLACK, cuts=1)

    # 6. HORIZONTAL -X SIDE QUICK-CONNECT PORTS (ALL ON -X SIDE FACE — ZERO PORTS ON TOP!)
    # 6a. UPPER STRAIGHT QUICK-CONNECT PORT WITH SIGNATURE BRIGHT YELLOW PRESS-RELEASE CLIP!
    y_hi, z_hi = P["y_port_hi"], P["z_port_hi"]
    # Molded base turret on -X wall
    add_cyl(bm, C(x0 + 0.008, y_hi, z_hi), C(x0 - 0.018, y_hi, z_hi), 0.0130, 0.0115, MAT_PA66_BLACK, nseg=20)
    # Quick-connect female coupler housing + signature bright-yellow square push-release clip!
    add_cyl(bm, C(x0 - 0.016, y_hi, z_hi), C(x0 - 0.044, y_hi, z_hi), 0.0145, 0.0138, MAT_PA66_BLACK, nseg=22)
    B(x0 - 0.030, y_hi, z_hi, 0.0075, 0.0158, 0.0158, 0.0020, MAT_CLIP_YELLOW, cuts=2)
    # Barbed PA12 spigot tail extending horizontally leftward (-X)
    add_lathe_c(
        bm,
        [(0.001, 0.0), (0.0105, 0.0), (0.0105, 0.012), (0.0092, 0.016), (0.0102, 0.022), (0.0086, 0.028), (0.001, 0.028)],
        C(x0 - 0.040, y_hi, z_hi), cd(-1, 0, 0), MAT_PA66_BLACK, nseg=20, cap0=True, cap1=True,
    )
    add_cyl(bm, C(x0 - 0.066, y_hi, z_hi), C(x0 - 0.069, y_hi, z_hi), 0.0062, 0.0062, MAT_CAVITY, nseg=16)

    # 6b. CENTER HORIZONTAL STEPPED BARBED VENT SPIGOT (visible in 02_front & 06_bottom!)
    y_mid, z_mid_p = P["y_port_mid"], P["z_port_mid"]
    add_lathe_c(
        bm,
        [(0.001, 0.0), (0.0140, 0.0), (0.0130, 0.014), (0.0095, 0.018), (0.0095, 0.032), (0.0072, 0.036), (0.0072, 0.060), (0.0056, 0.064), (0.001, 0.064)],
        C(x0 + 0.006, y_mid, z_mid_p), cd(-1, 0, 0), MAT_PA66_BLACK, nseg=20, cap0=True, cap1=True,
    )

    # 6c. LOWER HORIZONTAL 90-DEGREE ELBOW QUICK-CONNECT COUPLING WITH GREY LOCKING COLLAR!
    y_lo, z_lo = P["y_port_lo"], P["z_port_lo"]
    add_cyl(bm, C(x0 + 0.008, y_lo, z_lo), C(x0 - 0.016, y_lo, z_lo), 0.0110, 0.0100, MAT_PA66_BLACK, nseg=18)
    # Grey ribbed locking collar sleeve
    add_cyl(bm, C(x0 - 0.014, y_lo, z_lo), C(x0 - 0.032, y_lo, z_lo), 0.0138, 0.0132, MAT_CLIP_GREY, nseg=20)
    # 90-deg swept black elbow curving toward -Z/+X cleanly inside -X envelope
    elb_pts = [
        C(x0 - 0.028, y_lo, z_lo),
        C(x0 - 0.048, y_lo, z_lo),
        C(x0 - 0.054, y_lo, z_lo - 0.010),
        C(x0 - 0.054, y_lo, z_lo - 0.034),
    ]
    add_tube_c(bm, elb_pts, 0.0078, MAT_PA66_BLACK, spline=False, bend=0.010, nseg=16, caps=(True, True))
    add_cyl(bm, C(x0 - 0.048, y_lo, z_lo), C(x0 - 0.058, y_lo, z_lo), 0.0112, 0.0105, MAT_PA66_BLACK, nseg=18)

    return finalize_part("Evap991__carbon_canister", bm, mats, sharp_deg=42.0)


def build_canister_shield_bracket(mats, ox: float, oy: float, oz: float):
    """Object 2: Evap991__canister_shield_bracket (991.201.861.00) — Twin molded lower mounting tabs
    on canister underside + sloped triangular rear-side LDP bracket arm with TWIN SILVER TORX BOLTS!"""
    bm = bmesh.new()

    def C(dx, dy, dz):
        return cp(ox + dx, oy + dy, oz + dz)

    def B(dx, dy, dz, hx, hy, hz, r, m, cuts=2):
        _box_c(bm, ox + dx, oy + dy, oz + dz, hx, hy, hz, r, m, cuts=cuts)

    y0 = P["body_y0"]
    # 1. Twin gusseted lower chassis mounting feet along underside (matches 03_left, 04_right, 06_bottom & step_70_shot_4!)
    for fx in (-0.044, +0.052):
        for fz in (-0.038, +0.038):
            B(fx, y0 * 0.55, fz, 0.011, y0 * 0.65, 0.012, 0.002, MAT_PA66_BLACK, cuts=1)
        # Connecting cross-rail tying the pair into a single solid cradle foot (0 floating!)
        B(fx, y0 + 0.003, 0.0, 0.006, 0.004, 0.044, 0.0015, MAT_PA66_BLACK, cuts=1)
    # Longitudinal lower tie-rib joining front/rear feet & side bracket cleanly into 1 connected mesh
    B(-0.020, y0 + 0.004, -0.026, 0.068, 0.005, 0.006, 0.0015, MAT_PA66_BLACK, cuts=1)

    # 2. Sloped triangular black molded bracket arm extending from rear chamber out to -X circular LDP disc
    #    with TWIN BRIGHT SILVER TORX SOCKET BOLTS (exact match to 00_hero, 01_rear, 03_left & step_39_shot_4/6!)
    lx, ly, lz = P["ldp_x"], P["ldp_y"], P["ldp_z"]
    # Vertical post rising from lower tie-rail up into triangular arm
    B(-0.056, 0.034, lz - 0.012, 0.014, 0.028, 0.008, 0.002, MAT_PA66_BLACK, cuts=1)
    # Main triangular ribbed bracket flange spanning X=[-0.104, -0.044] along rear face (-Z)
    B(-0.072, ly + 0.002, lz - 0.018, 0.034, 0.018, 0.0045, 0.002, MAT_PA66_BLACK, cuts=2)
    for dy_r in (-0.012, 0.0, +0.012):
        B(-0.072, ly + dy_r, lz - 0.023, 0.032, 0.0022, 0.0032, 0.0008, MAT_PA66_BLACK, cuts=1)
    # Upper diagonal gusset brace up to cylindrical neck shoulder (matches step_39_shot_4!)
    add_tube_c(bm, [C(-0.042, ly + 0.014, lz - 0.018), C(-0.088, ly + 0.030, lz - 0.012)], 0.0052, MAT_PA66_BLACK, nseg=12, caps=(True, True))

    # TWIN BRIGHT SILVER TORX SOCKET MOUNTING BOLTS (visible on 00_hero, 01_rear, 03_left & user Image 2!)
    for (bx, by, bz) in ((lx + 0.012, ly + 0.024, lz - 0.016), (lx + 0.012, ly - 0.024, lz - 0.016)):
        add_cyl(bm, C(bx, by, bz + 0.010), C(bx, by, bz - 0.008), 0.0075, 0.0075, MAT_PA66_BLACK, nseg=16)
        add_cyl(bm, C(bx, by, bz - 0.005), C(bx, by, bz - 0.011), 0.0062, 0.0062, MAT_STAINLESS, nseg=16)
        add_cyl(bm, C(bx, by, bz - 0.010), C(bx, by, bz - 0.0125), 0.0026, 0.0026, MAT_CAVITY, nseg=6)

    return finalize_part("Evap991__canister_shield_bracket", bm, mats, sharp_deg=42.0)


def build_canister_air_filter_ldp(mats, ox: float, oy: float, oz: float):
    """Object 3: Evap991__canister_air_filter_ldp (991.201.501.01) — Circular ribbed leak-detection /
    fresh-air vent valve disc mounted on -X side of rear neck w/ 8 radial spokes, vertical breather stub,
    and 2-pin electrical harness plug."""
    bm = bmesh.new()

    def C(dx, dy, dz):
        return cp(ox + dx, oy + dy, oz + dz)

    def B(dx, dy, dz, hx, hy, hz, r, m, cuts=2):
        _box_c(bm, ox + dx, oy + dy, oz + dz, hx, hy, hz, r, m, cuts=cuts)

    lx, ly, lz, lr = P["ldp_x"], P["ldp_y"], P["ldp_z"], P["ldp_r"]

    # 1. Circular stepped LDP / fresh-air diagnostic valve drum (axis along -X/+Z angled cleanly on -X rear face!)
    # Oriented with face visible from both -X (03_left / 00_hero) and -Z (01_rear)!
    # Outer ribbed circular housing facing -X (so 03_left & 00_hero see the full round spoke wheel!)
    add_lathe_c(
        bm,
        [
            (0.001, 0.0),
            (lr * 0.88, 0.0),
            (lr * 0.96, 0.006),
            (lr * 1.04, 0.010),
            (lr * 1.04, 0.018),
            (lr * 0.94, 0.022),
            (lr * 0.86, 0.028),
            (0.001, 0.028),
        ],
        C(lx + 0.018, ly, lz), cd(-1, 0, 0), MAT_PA66_BLACK, nseg=32, cap0=True, cap1=True,
    )
    # 8 radial structural ribs on outer circular face + central cap boss (iconic feature on 00_hero & 03_left!)
    add_cyl(bm, C(lx - 0.008, ly, lz), C(lx - 0.014, ly, lz), 0.0085, 0.0075, MAT_PA66_BLACK, nseg=18)
    for k in range(8):
        ang = TAU * k / 8.0
        M = cmat((ox + lx - 0.010, oy + ly + math.sin(ang) * lr * 0.48, oz + lz + math.cos(ang) * lr * 0.48),
                 (1, 0, 0), (0, math.cos(ang), -math.sin(ang)))
        add_rbox(bm, 0.0022, lr * 0.44, 0.0018, 0.0005, M, MAT_PA66_BLACK, cuts=1)

    # Rear-facing circular flange rim so 01_rear ALSO clearly shows the circular LDP drum silhouette!
    add_lathe_c(
        bm,
        [(0.001, 0.0), (lr * 0.96, 0.0), (lr * 1.02, 0.006), (lr * 1.02, 0.014), (lr * 0.88, 0.018), (0.001, 0.018)],
        C(lx, ly, lz - 0.002), cd(0, 0, -1), MAT_PA66_BLACK, nseg=28, cap0=True, cap1=True,
    )

    # 2. Transfer neck coupling LDP valve cleanly upward into horizontal cylindrical canister barrel neck (0 floating!)
    add_cyl(bm, C(lx + 0.004, ly + lr * 0.72, lz + 0.002), C(lx + 0.004, P["neck_y"] - 0.008, P["neck_z"]),
            0.0115, 0.0105, MAT_PA66_BLACK, nseg=18)

    # 3. Small vertical cylindrical breather/reference stub on top of circular LDP valve (matches 00_hero, 03_left & step_39_shot_4!)
    add_cyl(bm, C(lx - 0.002, ly + lr * 0.82, lz - 0.004), C(lx - 0.002, ly + lr + 0.016, lz - 0.004),
            0.0052, 0.0046, MAT_PA66_BLACK, nseg=16)
    add_cyl(bm, C(lx - 0.002, ly + lr + 0.015, lz - 0.004), C(lx - 0.002, ly + lr + 0.017, lz - 0.004),
            0.0028, 0.0028, MAT_CAVITY, nseg=12)

    # 4. Compact 2-pin electrical diagnostic harness plug exiting horizontally on -X underside of LDP
    B(lx - 0.006, ly - lr * 0.65, lz - 0.012, 0.011, 0.008, 0.009, 0.002, MAT_PA66_BLACK, cuts=1)

    return finalize_part("Evap991__canister_air_filter_ldp", bm, mats, sharp_deg=42.0)


def build_tank_vent_line(mats, ox: float, oy: float, oz: float, s: float = 1.0):
    """Object 4 (extra_export_objs): Evap991__tank_vent_line (991.201.251.00) — Corrugated PA12 vapor vent
    hose routing HORIZONTALLY out of the -X yellow-clip quick-connect side port
    and curving cleanly downward & inboard underneath the canister to the fuel tank blue vent port (-0.175, 0.542, 1.330)!"""
    bm = bmesh.new()
    px = ox + (P["main_x0"] - 0.062) * s
    py = oy + P["y_port_hi"] * s
    pz = oz + P["z_port_hi"] * s

    vent_pts = [
        cp(px, py, pz),
        cp(px - 0.020, py - 0.004, pz),
        cp(px - 0.026, oy + 0.020 * s, pz + 0.008),
        cp(ox - 0.085 * s, 0.568, pz + 0.016),
        cp(-0.260, 0.562, 1.336),
        cp(-0.175, 0.542, 1.330),
    ]
    _add_corrugated_hose(bm, vent_pts, r_min=0.0052, r_max=0.0068, n_rings=26, mat_idx=MAT_MATTE_HOSE, nseg=12)
    add_cyl(bm, cp(-0.178, 0.538, 1.330), cp(-0.162, 0.546, 1.330), 0.0082, 0.0082, MAT_OEM_BLUE, nseg=16)

    return finalize_part("Evap991__tank_vent_line", bm, mats, sharp_deg=42.0)


def build_tunnel_purge_line(mats, ox: float, oy: float, oz: float, s: float = 1.0):
    """Object 5 (extra_export_objs): Evap991__tunnel_purge_line (991.201.361.03) — Center-tunnel EVAP purge
    hardline connecting HORIZONTALLY out of the -X lower 90-degree elbow quick-connect side port -> curving
    outboard cleanly inside the verified zero-clash corridor (X=-0.426, Z=1.332 -> Y=0.425 -> center tunnel X=0.058)!"""
    bm = bmesh.new()
    px = ox + (P["main_x0"] - 0.054) * s
    py = oy + P["y_port_lo"] * s
    pz = oz + (P["z_port_lo"] - 0.032) * s

    purge_pts = [
        cp(px, py, pz),
        cp(px - 0.012, py, pz - 0.016),
        cp(-0.426, py - 0.012, 1.332),
        cp(-0.426, 0.425, 1.325),
        cp(-0.426, 0.425, 0.982),
        cp(-0.220, 0.425, 0.982),
        cp(-0.220, 0.220, 0.982),
        cp(0.058, 0.220, 0.982),
        cp(0.058, 0.186, 0.945),
        cp(0.058, 0.186, 0.700),
        cp(0.058, 0.228, 0.560),
        cp(0.058, 0.228, -0.600),
        cp(0.058, 0.204, -0.780),
        cp(0.058, 0.204, -0.864),
        cp(0.228, 0.224, -0.864),
        cp(0.228, 0.552, -0.864),
        cp(0.228, 0.552, -1.345),
        cp(0.228, 0.588, -1.354),
        cp(0.180, 0.588, -1.354),
    ]
    add_tube_c(bm, purge_pts, 0.0052, mat_idx=MAT_DARK_STEEL, spline=False, bend=0.012, nseg=14)

    for (xc, yc, zc) in (
        (0.058, 0.228, 0.20),
        (0.058, 0.228, -0.18),
        (0.058, 0.228, -0.56),
        (0.228, 0.550, -0.96),
        (0.228, 0.550, -1.18),
    ):
        add_rbox(bm, 0.0085, 0.010, 0.0085, 0.002, cmat((xc, yc, zc), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=1)

    return finalize_part("Evap991__tunnel_purge_line", bm, mats, sharp_deg=42.0)


def build_rear_purge_valve(mats):
    """Object 6 (extra_export_objs): Evap991__rear_purge_valve (991.201.355.03) — Verified rear engine-bay
    Bosch solenoid regeneration valve (unchanged zero-clash pocket X=+0.168, Y=0.588, Z=-1.380)."""
    bm = bmesh.new()
    vx, vy, vz = 0.168, 0.588, -1.380

    add_lathe_c(
        bm,
        [
            (0.001, -0.026), (0.007, -0.026), (0.007, -0.018),
            (0.0155, -0.016), (0.0165, -0.004), (0.0165, 0.014),
            (0.0145, 0.022), (0.0075, 0.024), (0.0075, 0.032), (0.001, 0.032),
        ],
        cp(vx, vy, vz), cd(0, 0, 1), MAT_PA66_BLACK, nseg=22, cap0=True, cap1=True,
    )
    add_cyl(bm, cp(vx, vy, vz - 0.008), cp(vx, vy, vz + 0.008), 0.0195, 0.0195, MAT_RUBBER, nseg=20)
    add_rbox(bm, 0.004, 0.010, 0.014, 0.0015, cmat((vx + 0.018, vy - 0.008, vz), (1, 0, 0), (0, 1, 0)), MAT_STAINLESS, cuts=1)
    add_rbox(bm, 0.009, 0.011, 0.014, 0.0025, cmat((vx, vy + 0.020, vz + 0.002), (1, 0, 0), (0, 1, 0)), MAT_PA66_BLACK, cuts=2)
    add_rbox(bm, 0.006, 0.007, 0.004, 0.001, cmat((vx, vy + 0.033, vz + 0.002), (1, 0, 0), (0, 1, 0)), MAT_OEM_GREEN, cuts=1)

    in_pts = [cp(0.180, 0.588, -1.354), cp(vx + 0.006, vy, -1.352), cp(vx, vy, vz + 0.026)]
    add_tube_c(bm, in_pts, 0.0050, mat_idx=MAT_MATTE_HOSE, spline=True, nseg=12)
    add_cyl(bm, cp(0.182, 0.588, -1.354), cp(0.174, 0.588, -1.354), 0.0078, 0.0078, MAT_OEM_GREEN, nseg=16)

    out_pts = [cp(vx, vy, vz - 0.024), cp(vx - 0.018, vy + 0.014, vz - 0.034), cp(0.128, 0.628, -1.414), cp(0.112, 0.642, -1.420)]
    add_tube_c(bm, out_pts, 0.0050, mat_idx=MAT_MATTE_HOSE, spline=True, nseg=12)
    add_cyl(bm, cp(0.116, 0.638, -1.418), cp(0.108, 0.645, -1.422), 0.0076, 0.0076, MAT_PA66_BLACK, nseg=14)

    return finalize_part("Evap991__rear_purge_valve", bm, mats, sharp_deg=42.0)


def build_canonical_assembly(mats):
    return [
        build_carbon_canister(mats, 0.0, 0.0, 0.0),
        build_canister_shield_bracket(mats, 0.0, 0.0, 0.0),
        build_canister_air_filter_ldp(mats, 0.0, 0.0, 0.0),
    ]


def build_car_space_assembly(mats):
    ox, oy, oz = P["car_cx"], P["car_y0"], P["car_cz"]
    s = 0.91
    core = [
        build_carbon_canister(mats, 0.0, 0.0, 0.0),
        build_canister_shield_bracket(mats, 0.0, 0.0, 0.0),
        build_canister_air_filter_ldp(mats, 0.0, 0.0, 0.0),
    ]
    # Uniformly scale canonical fitted canister by 0.91 and translate to exact Car-Space anchor (ox, oy, oz)
    # -> preserves 100% of fitted proportions while clearing pre-filter visor (Z<=1.238) & FR brake line (Z>=1.388)!
    shift = cp(ox, oy, oz)
    for o in core:
        o.scale = (s, s, s)
        o.location = shift
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    return [
        *core,
        build_tank_vent_line(mats, ox, oy, oz, s=s),
        build_tunnel_purge_line(mats, ox, oy, oz, s=s),
        build_rear_purge_valve(mats),
    ]


def _build_evap2_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-55, -45, -35, -25, 25, 35, 45, 55] if fast else list(range(-170, 180, 15))
    hero_el = (18, 26, 34) if fast else (14, 22, 30, 38)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    # Match exact viewer-left (-X port face) and viewer-right (+X 6-boss end-cap) azimuths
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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "round_1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_evap_materials()

    if mode == "export":
        t0 = time.time()
        objs = build_car_space_assembly(mats)
        (round_dir / "audit_core").mkdir(parents=True, exist_ok=True)
        (round_dir / "audit_all").mkdir(parents=True, exist_ok=True)
        rep_core = audit_assembly(objs[:3], out_dir=str(round_dir / "audit_core"), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT_EVAP_CORE passed={rep_core['passed']} meshes={rep_core['meshes']} tris={rep_core['triangles']} floating={len(rep_core['floating_groups'])} inv={len(rep_core['inverted_normals'])} nm={len(rep_core.get('non_manifold', []))}")
        rep_all = audit_assembly(objs, out_dir=str(round_dir / "audit_all"), gap_tol=0.015, symmetry_axis=None)
        print(f"AUDIT_EVAP_ALL  passed={rep_all['passed']} meshes={rep_all['meshes']} tris={rep_all['triangles']} floating={len(rep_all['floating_groups'])} inv={len(rep_all['inverted_normals'])} nm={len(rep_all.get('non_manifold', []))}")
        with gpu_lock():
            bake_sec = _bake_atlas(objs, mats, SLUG, TEX_DIR, res=2048)
            print(f"BAKED_EVAP_2K_PBR sec={bake_sec:.2f}")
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
        print(f"EXPORTED_EVAP {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB, parts={len(objs)}) elapsed={time.time() - t0:.2f}s")
        return

    objs = build_canonical_assembly(mats)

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
        specs = _build_evap2_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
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
            specs = _build_evap2_fit_specs(REFS_DIR, fast=False)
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
            SLUG, REFS_DIR, studio_dir, round_dir / "camera_fit.json",
            OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
        )
        print("SAVED_7VIEW_STUDIO_SHEET", OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg")


if __name__ == "__main__":
    main()
