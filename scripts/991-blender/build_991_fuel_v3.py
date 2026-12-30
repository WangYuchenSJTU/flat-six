# -*- coding: utf-8 -*-
"""Build 2012 Porsche 911 Carrera S (991.1, RWD) Complete 10-Subpart Fuel Tank, Supply & MA1.03 DFI Injection (v3).

10 FlatSix-selectable OEM-bound objects in exact 1:1 991.1 Car Space via `cp(x, y_up, z_fwd)`:
  1.  `Fuel991__tank_shell_64l`       (991.201.021.04) : Ref-fitted 64L blow-molded HDPE fuel tank shell, parting seam,
                                                         blue top vent cover, molded collar rim & retention clips.
  2.  `Fuel991__pump_flange_unit`     (991.201.421.00) : White OEM POM delivery flange, brushed steel 12-tab locking ring,
                                                         gasket, 5-pin socket, blue/red quick-connect ports & breather hose.
  3.  `Fuel991__level_sender_control` (991.620.831.00) : Auxiliary level-sender inspection boss + finned aluminum Fuel Pump
                                                         Control Module (EKP 991.618.023.02) & braided jumper harness.
  4.  `Fuel991__tank_mounting_straps` (991.201.107.01) : Royal-blue front-left L-bracket + contoured stamped dark-steel
                                                         under-tank retaining straps, rubber pads & M8 anchor bolts.
  5.  `Fuel991__filler_neck_tube`     (991.201.044.06) : S-curved right-fender HDPE filler pipe, grey grommet, worm clamp,
                                                         flared bell, stainless collar+ear, emerald green vent valve & hoses.
  6.  `Fuel991__filler_cap_pocket`    (991.201.241.01) : Molded ribbed black twist fuel cap, ergonomic grip bar, O-ring
                                                         collar & flexible PA tether lanyard.
  7.  `Fuel991__tunnel_supply_hardline`(991.201.965.00): Underbody center-tunnel stainless low-pressure supply hardline
                                                         (X=0.032) + quick-connect couplers & tunnel/PDK retention clips.
  8.  `Fuel991__engine_hpfp_feed`     (9A1.110.315.08) : MA1.03 cast-aluminum High-Pressure Fuel Pump (HPFP), 4-bolt
                                                         flange, top black MSV solenoid, brass inlet & braided feed hose.
  9.  `Fuel991__dfi_rails_left_right` (9A1.110.859.90) : Left & Right machined stainless DFI common rails, mounting ears,
                                                         brass/black rail pressure sensor (948.606.230.03) & HP crossover pipes.
  10. `Fuel991__dfi_injectors_6cyl`   (9A1.110.128.06) : 6x MA1.03 DFI high-pressure solenoid injectors (exact 118 mm bore
                                                         pitch CYL_ZS = [-1.698, -1.580, -1.462], Bank 1 + Bank 2).

CLI usage:
  blender.exe -b --factory-startup --python build_991_fuel_v3.py -- <round_tag> <mode>
  modes:
    audit    : audit all 10 Car-Space objects
    fit      : 7-view fit of Tank core against 05_fuel_tank/refs
    fitfast  : fast 7-view fit of Tank core
    all      : bake 2K OptiX PBR + export fuel-991.glb (all 10 objects!) + 7-view board for 05_fuel_tank
    dfi_fit  : 7-view fit of standalone MA1.03 DFI bench cluster against 10_dfi_fuel_injection/refs
    dfi_all  : 7-view Cycles AgX PBR comparison board for 10_dfi_fuel_injection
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
    CYL_ZS,
    FLAT_SIX_991_DIR,
    STAGE2_ROOT,
    STAGE3_ROOT,
    audit_assembly,
    bake_export_and_render_7views,
    build_7view_fit_specs,
    catmull,
    compose_final_studio_sheet,
    compose_round_sheet,
    cube_grid_bm,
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

SLUG = "05_fuel_tank"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG

DFI_SLUG = "10_dfi_fuel_injection"
DFI_REFS_DIR = STAGE2_ROOT / DFI_SLUG / "refs"
DFI_OUT_DIR = STAGE3_ROOT / DFI_SLUG

EXPORT_GLB = FLAT_SIX_991_DIR / "fuel-991.glb"
EXPORT_BLEND = BENCH_DIR / "fuel-991-v3.blend"

# Custom material indices appended after build_oem_materials() (0..11)
MAT_HDPE_CHARCOAL = 12
MAT_OEM_BLUE = 13
MAT_OEM_WHITE = 14
MAT_OEM_GREEN = 15
MAT_OEM_RED = 16
MAT_GROMMET_GREY = 17
MAT_BRAIDED_HOSE = 18

# =============================================================================
# PARAMETRIC SPECIFICATION (preserved ref-fitted 64L tank + 1:1 DFI bay anchors)
# =============================================================================
P = {
    "scale": 0.560,
    "cx": 0.000,
    "cz": 1.170,        # Strictly Z in [0.98, 1.38] -> clears BIW firewall (0.935) & frunk drop wall (1.415)
    "y_floor": 0.352,   # Strictly above front subframe & EPS rack/pinion (Y<=0.308) & below frunk step (0.590)

    "contour_r": [
        0.212, 0.194, 0.310, 0.436, 0.470, 0.434,
        0.394, 0.390, 0.388, 0.388, 0.392, 0.400,
        0.452, 0.512, 0.520, 0.476, 0.436, 0.418,
        0.412, 0.416, 0.428, 0.454, 0.458, 0.456,
        0.418, 0.416, 0.432, 0.436, 0.412, 0.400,
        0.416, 0.442, 0.448, 0.426, 0.384, 0.304,
    ],
    "grid_n": 64,
    "shoulder_r": 0.024,
    "seam_amp": 0.0068,

    "top_front_deck": 0.164,
    "top_turret_h": 0.018,
    "top_rear_deck": 0.118,
    "top_rear_dome_h": 0.024,
    "top_step_z": -0.096,
    "top_step_k": 40.0,

    "bot_rear_belly": 0.000,
    "bot_front_right": 0.008,
    "bot_front_left": 0.026,
    "bot_mid_arch": 0.078,
    "bot_front_arch": 0.056,
    "bot_left_wing_step": 0.088,

    "flange_x": -0.015,
    "flange_z": 0.068,
    "flange_y": 0.516,
    "flange_r": 0.084,

    "blue_plate_x": -0.155,
    "blue_plate_z": 0.160,
    "blue_plate_y": 0.516,

    "blue_brk_x": 0.205,
    "blue_brk_z": 0.095,
    "blue_brk_y_bot": 0.358,
    "blue_brk_ear_x": 0.232,

    "neck_pts": [
        (-0.140, 0.128, -0.008),
        (-0.168, 0.136, -0.014),
        (-0.235, 0.150, -0.028),
        (-0.295, 0.164, -0.048),
        (-0.345, 0.176, -0.068),
        (-0.382, 0.186, -0.082),
        (-0.408, 0.194, -0.092),
    ],
    "neck_r_main": 0.0195,
    "neck_r_bell": 0.0325,
    "neck_cap_r": 0.0345,

    # Verified 1:1 Engine-Bay MA1.03 DFI Zero-Clash Pocket:
    # - MA103_Bank_Left/Right top at |X|=0.285 is Y=0.502 -> injectors drop cleanly to Y=0.507!
    # - Intake_Manifold_Left/Right max |X|=0.241 -> rails at |X|=0.288 clear intake by 35+ mm!
    # - PDK_Cooling_Transfer_Lines max Y=0.575 at Z=-1.358 -> crossover pipe at Z=-1.358, Y=0.606 clears by 31 mm!
    "dfi_rail_x": 0.288,
    "dfi_rail_y": 0.596,
    "dfi_inj_tip_y": 0.507,
    "dfi_hpfp_pos": (0.292, 0.596, -1.392),
}


def build_fuel_materials():
    """Return 12 standard OEM materials + 7 calibrated fuel/DFI materials."""
    mats = build_oem_materials()
    mats.extend([
        # 12: MAT_HDPE_CHARCOAL
        _make_oem_mat("OEM_HDPE_Charcoal", (0.013, 0.014, 0.016), (0.024, 0.026, 0.029), 0.02, 0.26, 0.36, 260.0, 0.04, 0.50),
        # 13: MAT_OEM_BLUE
        _make_oem_mat("OEM_Fuel_Blue", (0.015, 0.105, 0.540), (0.028, 0.165, 0.700), 0.02, 0.30, 0.40, 140.0, 0.04, 0.55),
        # 14: MAT_OEM_WHITE
        _make_oem_mat("OEM_Fuel_White", (0.74, 0.75, 0.73), (0.86, 0.87, 0.85), 0.0, 0.26, 0.36, 120.0, 0.02, 0.62),
        # 15: MAT_OEM_GREEN
        _make_oem_mat("OEM_Fuel_Green", (0.020, 0.32, 0.085), (0.042, 0.46, 0.135), 0.02, 0.28, 0.38, 120.0, 0.03, 0.55),
        # 16: MAT_OEM_RED
        _make_oem_mat("OEM_Fuel_Red", (0.56, 0.025, 0.025), (0.74, 0.042, 0.042), 0.02, 0.26, 0.36, 120.0, 0.02, 0.58),
        # 17: MAT_GROMMET_GREY
        _make_oem_mat("OEM_Grommet_Grey", (0.34, 0.36, 0.38), (0.44, 0.46, 0.48), 0.0, 0.46, 0.58, 160.0, 0.04, 0.52),
        # 18: MAT_BRAIDED_HOSE — woven stainless/PTFE engine-bay fuel transition hose
        _make_oem_mat("OEM_Braided_FuelHose", (0.32, 0.34, 0.37), (0.46, 0.48, 0.51), 0.78, 0.34, 0.46, 320.0, 0.06, 0.54),
    ])
    return mats


def _tag_new(bm, old_f, mat_idx: int, smooth: bool = True):
    for f in bm.faces:
        if f not in old_f:
            f.material_index = mat_idx
            f.smooth = smooth


def _smoothstep(a: float, b: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - a) / (b - a))) if abs(b - a) > 1e-9 else (1.0 if x >= b else 0.0)
    return t * t * (3.0 - 2.0 * t)


def _sigmoid(x: float) -> float:
    x = max(-30.0, min(30.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def _gauss2(x: float, z: float, x0: float, z0: float, sx: float, sz: float) -> float:
    dx = (x - x0) / sx
    dz = (z - z0) / sz
    return math.exp(-(dx * dx + dz * dz))


def _eval_polar_r(theta: float, radii: list, scale: float) -> float:
    n = len(radii)
    deg = math.degrees(theta) % 360.0
    u = deg / (360.0 / n)
    i1 = int(math.floor(u)) % n
    t = u - math.floor(u)
    r0 = radii[(i1 - 1) % n]
    r1 = radii[i1]
    r2 = radii[(i1 + 1) % n]
    r3 = radii[(i1 + 2) % n]
    val = 0.5 * (
        (2.0 * r1)
        + (-r0 + r2) * t
        + (2.0 * r0 - 5.0 * r1 + 4.0 * r2 - r3) * t * t
        + (-r0 + 3.0 * r1 - 3.0 * r2 + r3) * t * t * t
    )
    return max(0.08, val) * scale


def _eval_y_top(lx: float, lz: float) -> float:
    yf = P["y_floor"]
    step_z_local = P["top_step_z"] + 0.048 * _smoothstep(0.11, 0.22, abs(lx + 0.01))
    front_frac = _sigmoid(P["top_step_k"] * (lz - step_z_local))
    right_pocket = _gauss2(lx, lz, -0.190, 0.005, 0.085, 0.095)

    y_base = P["top_rear_deck"] + (P["top_front_deck"] - P["top_rear_deck"]) * front_frac
    turret_x = 1.0 - _smoothstep(0.050, 0.094, abs(lx - 0.004))
    turret_z = _smoothstep(0.128, 0.175, lz)
    y_turret = P["top_turret_h"] * turret_x * turret_z
    y_front_ch = -0.010 * _gauss2(lx, lz, 0.115, 0.235, 0.028, 0.068) - 0.010 * _gauss2(lx, lz, -0.115, 0.235, 0.028, 0.068)

    rf = math.hypot(lx - P["flange_x"], lz - P["flange_z"])
    flange_plateau = 0.018 * (1.0 - _smoothstep(0.098, 0.148, rf))
    flange_well = -0.014 * (1.0 - _smoothstep(0.072, 0.102, rf))

    y_pocket = -0.056 * right_pocket
    y_fl_pad = -0.010 * _gauss2(lx, lz, 0.21, 0.22, 0.062, 0.044)
    y_rear_dome = P["top_rear_dome_h"] * _gauss2(lx, lz, -0.015, -0.240, 0.078, 0.092)
    y_rib_l = -0.022 * _gauss2(lx, lz, 0.115, -0.210, 0.046, 0.070)
    y_rib_r = -0.022 * _gauss2(lx, lz, -0.140, -0.210, 0.046, 0.070)
    y_rc_l = 0.016 * _gauss2(lx, lz, 0.228, -0.175, 0.068, 0.068)
    y_rc_r = 0.016 * _gauss2(lx, lz, -0.224, -0.175, 0.068, 0.068)

    y = y_base + y_turret + y_front_ch + flange_plateau + flange_well + y_pocket + y_fl_pad + y_rear_dome + y_rib_l + y_rib_r + y_rc_l + y_rc_r
    return yf + y


def _eval_y_bot(lx: float, lz: float) -> float:
    yf = P["y_floor"]
    arch_z = _gauss2(0.0, lz, 0.0, 0.008, 1.0, 0.078)
    arch_x_mod = 1.0 - 0.25 * _gauss2(lx, 0.0, -0.015, 0.0, 0.10, 1.0)
    y_arch = P["bot_mid_arch"] * arch_z * arch_x_mod

    front_w = _smoothstep(0.04, 0.13, lz)
    lr_t = _smoothstep(-0.07, 0.07, lx)
    y_front_base = P["bot_front_right"] * (1.0 - lr_t) + P["bot_front_left"] * lr_t
    y_front_center_arch = P["bot_front_arch"] * _gauss2(lx, 0.0, 0.008, 0.0, 0.090, 1.0) * front_w
    left_wing_step = P["bot_left_wing_step"] * _smoothstep(0.170, 0.235, lx) * _smoothstep(0.04, 0.12, lz)

    rear_w = _smoothstep(0.02, -0.08, lz)
    y_rear_base = P["bot_rear_belly"] + 0.024 * _smoothstep(0.12, 0.27, abs(lx + 0.015)) * rear_w
    y_rear_ribs = 0.004 * math.sin(lx * 78.0) * _gauss2(lx, lz, 0.18, -0.18, 0.068, 0.090)
    r_bot_pad = math.hypot(lx + 0.010, lz + 0.125)
    y_bot_ring = 0.003 * math.exp(-((r_bot_pad - 0.060) / 0.010) ** 2)

    y_nose_tuck = 0.020 * _smoothstep(0.26, 0.33, lz)
    y_tail_tuck = 0.014 * _smoothstep(-0.27, -0.34, lz)

    y = y_rear_base * (1.0 - front_w) + y_front_base * front_w + y_arch + y_front_center_arch + left_wing_step + y_rear_ribs + y_bot_ring + y_nose_tuck + y_tail_tuck
    return yf + y


def _add_tank_shell(bm: bmesh.types.BMesh):
    old_v, old_f = set(bm.verts), set(bm.faces)
    cube_grid_bm(bm, P["grid_n"])
    new_v = [v for v in bm.verts if v not in old_v]

    radii = P["contour_r"]
    scale = P["scale"]
    cx, cz = P["cx"], P["cz"]
    sr = P["shoulder_r"]
    seam_amp = P["seam_amp"]

    for v in new_v:
        u, vv, w = v.co.x, v.co.y, v.co.z
        px = u * math.sqrt(max(0.0, 1.0 - 0.5 * vv * vv))
        pz = vv * math.sqrt(max(0.0, 1.0 - 0.5 * u * u))
        rho = math.hypot(px, pz)
        theta = math.atan2(pz, px) if rho > 1e-9 else 0.0

        rb = _eval_polar_r(theta, radii, scale)
        lx_rim = rb * math.cos(theta)
        lz_rim = rb * math.sin(theta)
        yt_rim = _eval_y_top(lx_rim, lz_rim)
        yb_rim = _eval_y_bot(lx_rim, lz_rim)
        hh_rim = max(0.032, 0.5 * (yt_rim - yb_rim))

        br = min(0.32, sr / max(0.08, rb))
        bw = min(0.45, sr / hh_rim)

        tr = max(0.0, (rho - (1.0 - br)) / br) if br > 1e-6 else 0.0
        tw = max(0.0, (abs(w) - (1.0 - bw)) / bw) if bw > 1e-6 else 0.0
        if tr > 0.0 and tw > 0.0:
            lt = math.hypot(tr, tw)
            rho_eff = (1.0 - br) + br * (tr / lt)
            w_eff = math.copysign((1.0 - bw) + bw * (tw / lt), w)
        else:
            rho_eff = rho
            w_eff = w

        lx0 = rho_eff * rb * math.cos(theta)
        lz0 = rho_eff * rb * math.sin(theta)
        yt = _eval_y_top(lx0, lz0)
        yb = _eval_y_bot(lx0, lz0)
        if yt < yb + 0.030:
            ym = 0.5 * (yt + yb)
            yt, yb = ym + 0.015, ym - 0.015

        y_car = 0.5 * (yt + yb) + w_eff * 0.5 * (yt - yb)
        y_seam_target = P["y_floor"] + 0.104 + 0.042 * _smoothstep(-0.14, 0.08, lz0)
        seam_push = seam_amp * math.exp(-((y_car - y_seam_target) / 0.0085) ** 2) * _smoothstep(0.92, 1.0, rho)

        r_phys = rho_eff * rb + seam_push
        v.co = cp(cx + r_phys * math.cos(theta), y_car, cz + r_phys * math.sin(theta))

    _tag_new(bm, old_f, MAT_HDPE_CHARCOAL, smooth=True)


# =============================================================================
# OBJECT 1: Fuel991__tank_shell_64l (991.201.021.04)
# =============================================================================
def build_tank_shell_64l(mats):
    bm = bmesh.new()
    _add_tank_shell(bm)

    cx, cz = P["cx"], P["cz"]
    fx, fz = cx + P["flange_x"], cz + P["flange_z"]
    fy = _eval_y_top(P["flange_x"], P["flange_z"]) + 0.006
    R = P["flange_r"]

    # Molded HDPE circular collar rim around pump flange well
    add_lathe_c(
        bm,
        [(R * 0.96, -0.018), (R * 1.26, -0.018), (R * 1.20, 0.002), (R * 1.12, 0.008), (R * 1.02, 0.008), (R * 0.96, 0.002)],
        cp(fx, fy, fz), cd(0, 1, 0), MAT_HDPE_CHARCOAL, nseg=48, closed=True,
    )

    # Molded Porsche royal-blue top vent cover plate on front-right shoulder (-X, +Z)
    px, pz = cx + P["blue_plate_x"], cz + P["blue_plate_z"]
    py = _eval_y_top(P["blue_plate_x"], P["blue_plate_z"])
    add_rbox(bm, 0.072, 0.026, 0.010, 0.007, cmat((px, py + 0.002, pz), (0.985, 0.0, 0.174), (0, 1, 0)), MAT_OEM_BLUE, cuts=4)
    add_rbox(bm, 0.032, 0.020, 0.009, 0.005, cmat((px + 0.052, py + 0.002, pz - 0.010), (0.95, 0, 0.31), (0, 1, 0)), MAT_OEM_BLUE, cuts=3)
    for k in range(-3, 4):
        ox = k * 0.018
        add_rbox(bm, 0.003, 0.022, 0.004, 0.001, cmat((px + ox, py + 0.011, pz + ox * 0.17), (0.85, 0, -0.52), (0, 1, 0)), MAT_OEM_BLUE, cuts=1)
    for dx, dz in ((-0.056, 0.012), (0.010, -0.012), (0.060, -0.005)):
        add_cyl(bm, cp(px + dx, py - 0.004, pz + dz), cp(px + dx, py + 0.015, pz + dz), 0.0085, 0.0085, MAT_OEM_BLUE, nseg=16)
        add_cyl(bm, cp(px + dx, py + 0.012, pz + dz), cp(px + dx, py + 0.016, pz + dz), 0.0045, 0.0045, MAT_DARK_STEEL, nseg=12)

    # Molded top retention clips & white double hose clip tower
    for clip_x in (-0.155, -0.230):
        yc = _eval_y_top(clip_x, 0.125)
        add_rbox(bm, 0.008, 0.012, 0.010, 0.002, cmat((cx + clip_x, yc + 0.005, cz + 0.125), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=1)

    wcx, wcz = cx - 0.242, cz + 0.082
    wcy = _eval_y_top(-0.242, 0.082)
    add_rbox(bm, 0.009, 0.022, 0.016, 0.003, cmat((wcx, wcy + 0.008, wcz), (1, 0, 0), (0, 1, 0)), MAT_OEM_WHITE, cuts=2)
    add_cyl(bm, cp(wcx, wcy + 0.018, wcz + 0.010), cp(wcx, wcy + 0.030, wcz + 0.010), 0.007, 0.006, MAT_OEM_WHITE, nseg=12)
    add_cyl(bm, cp(wcx, wcy + 0.018, wcz - 0.010), cp(wcx, wcy + 0.030, wcz - 0.010), 0.007, 0.006, MAT_OEM_WHITE, nseg=12)

    for tx, tz in ((0.138, -0.215), (-0.142, -0.212)):
        ytb = _eval_y_bot(tx, tz)
        add_rbox(bm, 0.006, 0.012, 0.006, 0.002, cmat((cx + tx, ytb + 0.018, cz + tz), (1, 0, 0), (0, 1, 0)), MAT_HDPE_CHARCOAL, cuts=1)

    # Rear-center circular molded dimple boss ahead of rear dome
    dimp_x, dimp_z = cx - 0.015, cz - 0.150
    dimp_y = _eval_y_top(-0.015, -0.150)
    add_lathe_c(
        bm,
        [(0.001, -0.014), (0.036, -0.014), (0.032, 0.003), (0.025, 0.011), (0.018, 0.011), (0.015, 0.006), (0.001, 0.006)],
        cp(dimp_x, dimp_y, dimp_z), cd(0, 1, 0), MAT_HDPE_CHARCOAL, nseg=32, cap0=True, cap1=True,
    )

    return finalize_part("Fuel991__tank_shell_64l", bm, mats, sharp_deg=44.0)


# =============================================================================
# OBJECT 2: Fuel991__pump_flange_unit (991.201.421.00 / 991.620.141.01 / 991.201.623.00 / 991.201.331.00)
# =============================================================================
def build_pump_flange_unit(mats):
    bm = bmesh.new()
    cx, cz = P["cx"], P["cz"]
    fx, fz = cx + P["flange_x"], cz + P["flange_z"]
    fy = _eval_y_top(P["flange_x"], P["flange_z"]) + 0.006
    R = P["flange_r"]

    # Dark FKM rubber sealing gasket (991.201.623.00)
    add_lathe_c(bm, [(R * 0.78, -0.014), (R * 1.03, -0.014), (R * 1.03, 0.005), (R * 0.78, 0.005)],
                cp(fx, fy, fz), cd(0, 1, 0), MAT_RUBBER, nseg=44, closed=True)

    # Brushed silver stamped-steel notched locking ring with 12 peripheral tabs
    add_lathe_c(bm, [(R * 0.80, 0.004), (R * 1.01, 0.004), (R * 1.01, 0.012), (R * 0.86, 0.014), (R * 0.80, 0.012)],
                cp(fx, fy, fz), cd(0, 1, 0), MAT_STAINLESS, nseg=44, closed=True)
    for k in range(12):
        ang = TAU * k / 12.0
        tx = fx + math.cos(ang) * (R * 0.94)
        tz = fz + math.sin(ang) * (R * 0.94)
        add_rbox(bm, 0.007, 0.011, 0.0055, 0.0015,
                 cmat((tx, fy + 0.011, tz), (math.cos(ang), 0, math.sin(ang)), (0, 1, 0)),
                 MAT_STAINLESS, cuts=1)

    # White OEM POM circular fuel delivery flange (991.201.421.00) + internal swirl-pot skirt
    add_lathe_c(
        bm,
        [
            (0.001, -0.095),
            (R * 0.62, -0.095),     # In-tank swirl pot & integrated filter cartridge body (991.620.141.01)
            (R * 0.64, -0.025),
            (R * 0.76, -0.012),
            (R * 0.84, -0.010),
            (R * 0.84, 0.012),
            (R * 0.76, 0.016),
            (0.001, 0.016),
        ],
        cp(fx, fy, fz), cd(0, 1, 0), MAT_OEM_WHITE, nseg=36, cap0=True, cap1=True,
    )
    add_lathe_c(bm, [(R * 0.68, 0.014), (R * 0.77, 0.014), (R * 0.77, 0.020), (R * 0.68, 0.020)],
                cp(fx, fy, fz), cd(0, 1, 0), MAT_OEM_WHITE, nseg=36, closed=True)

    # 5-pin oval/rectangular white electrical harness socket (rear side of flange)
    add_rbox(bm, 0.024, 0.012, 0.013, 0.004, cmat((fx + 0.002, fy + 0.020, fz - 0.034), (1, 0, 0), (0, 1, 0)), MAT_OEM_WHITE, cuts=2)
    add_rbox(bm, 0.019, 0.007, 0.006, 0.002, cmat((fx + 0.002, fy + 0.031, fz - 0.034), (1, 0, 0), (0, 1, 0)), MAT_GROMMET_GREY, cuts=1)
    # Fuel pressure-regulator cap boss (991.201.331.00)
    add_rbox(bm, 0.011, 0.011, 0.010, 0.002, cmat((fx - 0.030, fy + 0.020, fz - 0.012), (1, 0, 0), (0, 1, 0)), MAT_OEM_WHITE, cuts=1)
    add_cyl(bm, cp(fx - 0.030, fy + 0.028, fz - 0.012), cp(fx - 0.030, fy + 0.034, fz - 0.012), 0.0075, 0.0075, MAT_STAINLESS, nseg=16)

    # Blue (vapor/return) & Red (supply) vertical quick-connect ports
    blue_p = (fx + 0.004, fy + 0.015, fz + 0.024)
    red_p = (fx - 0.026, fy + 0.015, fz + 0.014)
    add_cyl(bm, cp(blue_p[0], fy + 0.008, blue_p[2]), cp(blue_p[0], fy + 0.034, blue_p[2]), 0.0065, 0.0065, MAT_OEM_WHITE, nseg=16)
    add_cyl(bm, cp(blue_p[0], fy + 0.030, blue_p[2]), cp(blue_p[0], fy + 0.044, blue_p[2]), 0.0085, 0.0105, MAT_OEM_BLUE, nseg=16)
    add_cyl(bm, cp(red_p[0], fy + 0.008, red_p[2]), cp(red_p[0], fy + 0.034, red_p[2]), 0.0065, 0.0065, MAT_OEM_WHITE, nseg=16)
    add_cyl(bm, cp(red_p[0], fy + 0.030, red_p[2]), cp(red_p[0], fy + 0.046, red_p[2]), 0.0080, 0.0098, MAT_OEM_RED, nseg=16)

    # Left-side white 90-deg breather elbow + rigid PA12 breather hose to left tank vent boss
    l_elb = (fx + 0.032, fy + 0.022, fz + 0.026)
    add_cyl(bm, cp(l_elb[0], fy + 0.008, l_elb[2]), cp(l_elb[0], fy + 0.026, l_elb[2]), 0.0065, 0.0065, MAT_OEM_WHITE, nseg=14)
    add_cyl(bm, cp(l_elb[0], fy + 0.023, l_elb[2]), cp(l_elb[0] + 0.020, fy + 0.023, l_elb[2] + 0.018), 0.0060, 0.0060, MAT_OEM_WHITE, nseg=14)
    left_hose = [
        cp(l_elb[0] + 0.014, fy + 0.023, l_elb[2] + 0.012),
        cp(fx + 0.068, fy + 0.026, fz + 0.056),
        cp(fx + 0.115, fy + 0.016, fz + 0.066),
        cp(fx + 0.180, fy + 0.010, fz + 0.072),
        cp(fx + 0.195, fy - 0.008, fz + 0.072),
    ]
    add_tube_c(bm, left_hose, 0.0052, mat_idx=MAT_COMPOSITE, spline=True, nseg=12)
    add_cyl(bm, cp(fx + 0.155, fy + 0.011, fz + 0.071), cp(fx + 0.188, fy + 0.007, fz + 0.072), 0.0075, 0.0075, MAT_RUBBER, nseg=14)

    # Right-side white 90-deg breather elbow (mating origin for filler neck breather hose)
    r_elb = (fx - 0.024, fy + 0.022, fz + 0.036)
    add_cyl(bm, cp(r_elb[0], fy + 0.008, r_elb[2]), cp(r_elb[0], fy + 0.026, r_elb[2]), 0.0065, 0.0065, MAT_OEM_WHITE, nseg=14)
    add_cyl(bm, cp(r_elb[0], fy + 0.023, r_elb[2]), cp(r_elb[0] - 0.022, fy + 0.023, r_elb[2] + 0.015), 0.0060, 0.0060, MAT_OEM_WHITE, nseg=14)

    return finalize_part("Fuel991__pump_flange_unit", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 3: Fuel991__level_sender_control (991.620.831.00 / 991.620.833.01 / 991.618.023.02)
# =============================================================================
def build_level_sender_control(mats):
    """Auxiliary fuel level sender unit (rear-left saddle port) + finned cast-aluminum Fuel Pump
    Control Module (EKP 991.618.023.02) mounted on front-left tank deck + shielded jumper harness."""
    bm = bmesh.new()
    cx, cz = P["cx"], P["cz"]
    fx, fz = cx + P["flange_x"], cz + P["flange_z"]
    fy = _eval_y_top(P["flange_x"], P["flange_z"]) + 0.006

    # 1. Secondary Fuel Level Sender Cap & Float-Arm Housing (991.620.831.00 / 833.01) on rear-left saddle
    sx, sz = cx + 0.125, cz - 0.145
    sy = _eval_y_top(0.125, -0.145)
    # Recessed black locking collar + white POM sender head
    add_lathe_c(
        bm,
        [(0.001, -0.020), (0.032, -0.020), (0.034, 0.004), (0.030, 0.010), (0.024, 0.010), (0.024, 0.014), (0.001, 0.014)],
        cp(sx, sy, sz), cd(0, 1, 0), MAT_OEM_WHITE, nseg=28, cap0=True, cap1=True,
    )
    add_lathe_c(bm, [(0.025, 0.004), (0.035, 0.004), (0.035, 0.011), (0.025, 0.011)],
                cp(sx, sy, sz), cd(0, 1, 0), MAT_STAINLESS, nseg=28, closed=True)
    # 2-pin sender electrical plug on top of sender cap
    add_rbox(bm, 0.010, 0.008, 0.009, 0.002, cmat((sx, sy + 0.018, sz), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=1)

    # 2. Porsche 991.1 Fuel Pump Control Module (EKP 991.618.023.02) — finned aluminum heatsink housing
    # Seated neatly on left-rear flat shoulder (lx=+0.155, lz=-0.040 -> Y_top ~ 0.495, well below BIW frunk step 0.590!)
    ex, ez = cx + 0.155, cz - 0.035
    ey = _eval_y_top(0.155, -0.035) + 0.010
    # Lower black PA66 mounting carrier pad seated into tank top
    add_rbox(bm, 0.044, 0.032, 0.007, 0.002, cmat((ex, ey - 0.005, ez), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)
    # Cast-aluminum EKP module body
    add_rbox(bm, 0.038, 0.028, 0.009, 0.0025, cmat((ex, ey + 0.008, ez), (1, 0, 0), (0, 1, 0)), MAT_FORGED_ALU, cuts=2)
    # 7 precision cooling heatsink fins along top of EKP aluminum casing
    for k in range(-3, 4):
        add_rbox(bm, 0.0018, 0.025, 0.0055, 0.0005, cmat((ex + k * 0.0095, ey + 0.019, ez), (1, 0, 0), (0, 1, 0)), MAT_FORGED_ALU, cuts=1)
    # Twin mounting flange ears + M5 Torx bolts
    for dx_b in (-0.041, 0.041):
        add_cyl(bm, cp(ex + dx_b, ey - 0.002, ez), cp(ex + dx_b, ey + 0.008, ez), 0.0065, 0.0065, MAT_FORGED_ALU, nseg=14)
        add_bolt_c(bm, cp(ex + dx_b, ey + 0.008, ez), cd(0, 1, 0), size=0.0042, head_h=0.004, shank=0.0, mat_idx=MAT_HARDWARE)
    # 6-pin black waterproof automotive harness connector on inboard (-X) side of EKP
    add_rbox(bm, 0.012, 0.015, 0.008, 0.002, cmat((ex - 0.044, ey + 0.008, ez), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)
    add_rbox(bm, 0.005, 0.012, 0.006, 0.001, cmat((ex - 0.052, ey + 0.008, ez), (1, 0, 0), (0, 1, 0)), MAT_OEM_BLUE, cuts=1)

    # 3. Corrugated electrical jumper harnesses connecting EKP <-> Pump Flange 5-pin socket & Level Sender
    h_pump = [
        cp(ex - 0.050, ey + 0.008, ez),
        cp(ex - 0.075, ey + 0.016, ez + 0.032),
        cp(fx + 0.048, fy + 0.028, fz - 0.034),
        cp(fx + 0.018, fy + 0.028, fz - 0.034),
    ]
    add_tube_c(bm, h_pump, 0.0042, mat_idx=MAT_COMPOSITE, spline=True, nseg=10)

    h_send = [
        cp(ex - 0.010, ey + 0.008, ez - 0.026),
        cp(sx + 0.015, sy + 0.022, sz + 0.045),
        cp(sx, sy + 0.020, sz + 0.005),
    ]
    add_tube_c(bm, h_send, 0.0036, mat_idx=MAT_COMPOSITE, spline=True, nseg=10)

    return finalize_part("Fuel991__level_sender_control", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 4: Fuel991__tank_mounting_straps (991.201.107.01 / 991.504.233.02)
# =============================================================================
def build_tank_mounting_straps(mats):
    """Porsche royal-blue front-left L-bracket + contoured stamped dark-steel under-tank retaining straps
    (strictly Y >= 0.340 -> clears Front_Subframe_Steering Y <= 0.308 by 32 mm!)."""
    bm = bmesh.new()
    cx, cz = P["cx"], P["cz"]

    # 1. Molded Porsche royal-blue front-left L-bracket (preserved exact 7-view silhouette!)
    bx = cx + P["blue_brk_x"]
    bz = cz + P["blue_brk_z"]
    yb = P["blue_brk_y_bot"]
    ear_x = cx + P["blue_brk_ear_x"]
    y_top = 0.388

    add_rbox(bm, 0.010, 0.030, 0.5 * (y_top - yb), 0.003, cmat((bx - 0.006, 0.5 * (y_top + yb), bz), (1, 0, 0), (0, 1, 0)), MAT_OEM_BLUE, cuts=3)
    add_rbox(bm, 0.026, 0.032, 0.014, 0.003, cmat((bx - 0.018, y_top - 0.006, bz), (1, 0, 0), (0, 1, 0)), MAT_OEM_BLUE, cuts=2)
    foot_cx = 0.5 * (bx - 0.016 + ear_x)
    foot_hx = 0.5 * (ear_x - (bx - 0.016))
    add_rbox(bm, foot_hx, 0.026, 0.009, 0.003, cmat((foot_cx, yb + 0.009, bz), (1, 0, 0), (0, 1, 0)), MAT_OEM_BLUE, cuts=3)
    for dz in (-0.016, 0.0, 0.016):
        add_rbox(bm, 0.016, 0.0035, 0.040, 0.001, cmat((bx + 0.008, yb + 0.045, bz + dz), (1, 0, 0), (0, 1, 0)), MAT_OEM_BLUE, cuts=2)
    add_cyl(bm, cp(ear_x, yb, bz), cp(ear_x, yb + 0.018, bz), 0.018, 0.018, MAT_OEM_BLUE, nseg=20)
    add_cyl(bm, cp(ear_x, yb - 0.001, bz), cp(ear_x, yb + 0.020, bz), 0.010, 0.010, MAT_HARDWARE, nseg=18)
    add_cyl(bm, cp(ear_x, yb - 0.0015, bz), cp(ear_x, yb + 0.0205, bz), 0.006, 0.006, MAT_DARK_STEEL, nseg=14)

    # 2. Twin contoured stamped dark-steel under-tank retaining straps (991.201.107.01) hugging tank underside
    # Strictly inside Z in [cz - 0.215, cz + 0.215] = [0.955, 1.385] & Y >= 0.342 (> 0.308 subframe!)
    for sx_loc in (-0.125, 0.125):
        n_seg = 18
        zs = [-0.205 + 0.410 * (i / (n_seg - 1)) for i in range(n_seg)]
        for i in range(n_seg - 1):
            z0, z1 = zs[i], zs[i + 1]
            y0 = max(0.345, _eval_y_bot(sx_loc, z0) - 0.0055)
            y1 = max(0.345, _eval_y_bot(sx_loc, z1) - 0.0055)
            p0 = Vector((cx + sx_loc, y0, cz + z0))
            p1 = Vector((cx + sx_loc, y1, cz + z1))
            mid = 0.5 * (p0 + p1)
            d = p1 - p0
            seg_len = d.length
            fwd = (d / max(1e-6, seg_len))
            up_n = Vector((0.0, fwd.z, -fwd.y)).normalized()
            # Dark-steel strap band (width 30 mm, thickness 4 mm)
            add_rbox(bm, 0.015, 0.5 * seg_len + 0.002, 0.0022, 0.0008,
                     cmat((mid.x, mid.y, mid.z), (1, 0, 0), (up_n.x, up_n.y, up_n.z)),
                     MAT_DARK_STEEL, cuts=1)
            # Anti-chafe EPDM rubber cushion strip between strap and HDPE tank
            add_rbox(bm, 0.016, 0.5 * seg_len + 0.001, 0.0014, 0.0004,
                     cmat((mid.x, mid.y + 0.0028, mid.z), (1, 0, 0), (up_n.x, up_n.y, up_n.z)),
                     MAT_RUBBER, cuts=1)

        # Front & rear forged bolt-down end ears with M8 flanged hex bolts
        for z_end in (-0.212, 0.212):
            ye = max(0.352, _eval_y_bot(sx_loc, z_end) + 0.002)
            add_rbox(bm, 0.018, 0.014, 0.0045, 0.0015, cmat((cx + sx_loc, ye, cz + z_end), (1, 0, 0), (0, 1, 0)), MAT_DARK_STEEL, cuts=1)
            add_bolt_c(bm, cp(cx + sx_loc, ye - 0.004, cz + z_end), cd(0, -1, 0), size=0.0062, head_h=0.0055, shank=0.0, mat_idx=MAT_HARDWARE)

    # Transverse stiffening cross-bar tying both straps together across underside central sump (991.504.233.02)
    y_bar = max(0.344, _eval_y_bot(0.0, -0.105) - 0.006)
    add_rbox(bm, 0.140, 0.016, 0.0032, 0.0012, cmat((cx, y_bar, cz - 0.105), (1, 0, 0), (0, 1, 0)), MAT_DARK_STEEL, cuts=2)

    return finalize_part("Fuel991__tank_mounting_straps", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 5: Fuel991__filler_neck_tube (991.201.044.06 / 991.201.044.07 / 991.201.812.00)
# =============================================================================
def build_filler_neck_tube(mats):
    bm = bmesh.new()
    cx, cz, yf = P["cx"], P["cz"], P["y_floor"]

    pts = [cp(cx + dx, yf + dy, cz + dz) for dx, dy, dz in P["neck_pts"]]
    main_path = catmull(pts[:6], samples_per_seg=12)
    r_main = P["neck_r_main"]
    radii = []
    n_p = len(main_path)
    for i in range(n_p):
        u = i / max(1, n_p - 1)
        radii.append(r_main + (P["neck_r_bell"] - r_main) * _smoothstep(0.84, 1.0, u))
    old_f = set(bm.faces)
    sweep_bm(bm, main_path, radii, nseg=24, cap0=True, cap1=True)
    _tag_new(bm, old_f, MAT_HDPE_CHARCOAL, smooth=True)

    # Grey rubber entry grommet + stainless worm clamp
    g_orig = pts[1]
    g_dir = (pts[2] - pts[0]).normalized()
    add_lathe_c(
        bm,
        [(r_main * 0.85, -0.020), (0.030, -0.020), (0.031, -0.006), (0.027, 0.003), (r_main * 1.12, 0.011), (r_main * 0.85, 0.011)],
        g_orig, g_dir, MAT_GROMMET_GREY, nseg=28, closed=True,
    )
    add_lathe_c(
        bm,
        [(r_main * 1.02, 0.010), (r_main * 1.24, 0.010), (r_main * 1.24, 0.022), (r_main * 1.02, 0.022)],
        g_orig, g_dir, MAT_STAINLESS, nseg=24, closed=True,
    )

    bell_base = pts[5]
    cap_tip = pts[6]
    ax = (cap_tip - bell_base).normalized()
    L_top = (cap_tip - bell_base).length
    rb, rc = P["neck_r_bell"], P["neck_cap_r"]

    bell_prof = [
        (r_main * 0.90, -0.028),
        (r_main * 1.15, -0.022),
        (rb * 0.92, -0.004),
        (rb * 1.02, L_top * 0.35),
        (rb * 1.00, L_top * 0.52),
        (rb * 0.88, L_top * 0.56),
    ]
    add_lathe_c(bm, bell_prof, bell_base, ax, MAT_HDPE_CHARCOAL, nseg=28, cap0=True, cap1=True)
    add_lathe_c(bm, [(r_main * 0.95, -0.038), (r_main * 1.28, -0.038), (r_main * 1.28, -0.030), (r_main * 0.95, -0.030)],
                bell_base, ax, MAT_COMPOSITE, nseg=24, closed=True)

    # Brushed stainless slotted clamping collar + mounting ear
    collar_prof = [(rb * 0.92, L_top * 0.44), (rc * 1.01, L_top * 0.44), (rc * 1.03, L_top * 0.72), (rb * 0.92, L_top * 0.72)]
    add_lathe_c(bm, collar_prof, bell_base, ax, MAT_STAINLESS, nseg=28, closed=True)

    tab_origin = bell_base + ax * (L_top * 0.58)
    up_in = cd(0.75, 0.65, -0.10)
    tab_dir = (up_in - ax * up_in.dot(ax)).normalized()
    tab_mat = frame_matrix(tab_origin + tab_dir * (rc * 1.25), tab_dir, ax)
    add_rbox(bm, 0.024, 0.011, 0.0025, 0.001, tab_mat, MAT_STAINLESS, cuts=2)
    add_cyl(bm, tab_origin + tab_dir * (rc * 1.62) - ax * 0.003,
            tab_origin + tab_dir * (rc * 1.62) + ax * 0.003, 0.0055, 0.0055, MAT_DARK_STEEL, nseg=14)

    # Emerald green vent/rollover check valve (991.201.812.00)
    gv_base = bell_base + ax * (L_top * 0.30) + tab_dir * (rb * 0.85)
    gv_dir = cd(0.72, -0.45, -0.52)
    add_cyl(bm, bell_base + ax * (L_top * 0.25), gv_base + gv_dir * 0.010, 0.011, 0.011, MAT_OEM_GREEN, nseg=16)
    drum_ax = ax.cross(gv_dir).normalized()
    add_cyl(bm, gv_base - drum_ax * 0.009, gv_base + drum_ax * 0.009, 0.016, 0.016, MAT_OEM_GREEN, nseg=20)
    add_lathe_c(
        bm,
        [(0.008, 0.0), (0.008, 0.016), (0.006, 0.018), (0.0075, 0.024), (0.0055, 0.028), (0.0065, 0.036), (0.005, 0.042)],
        gv_base + gv_dir * 0.010, gv_dir, MAT_OEM_GREEN, nseg=16, cap0=True, cap1=True,
    )

    # Twin thin black PA12 breather hoses from tank flange/clip tower up into filler bell
    fx, fz = cx + P["flange_x"], cz + P["flange_z"]
    fy = _eval_y_top(P["flange_x"], P["flange_z"]) + 0.006
    r_elb_end = cp(fx - 0.040, fy + 0.023, fz + 0.048)
    wcx, wcz = cx - 0.242, cz + 0.082
    wcy = _eval_y_top(-0.242, 0.082)

    hose1 = [
        r_elb_end,
        cp(cx - 0.085, fy + 0.010, cz + 0.040),
        cp(cx - 0.155, _eval_y_top(-0.155, 0.020) + 0.010, cz + 0.020),
        cp(cx - 0.225, _eval_y_top(-0.210, 0.000) + 0.012, cz - 0.010),
        cp(cx - 0.310, yf + 0.182, cz - 0.045),
        bell_base - ax * 0.028 + tab_dir * 0.014,
        bell_base + ax * 0.005,
    ]
    add_tube_c(bm, hose1, 0.0046, mat_idx=MAT_COMPOSITE, spline=True, nseg=10)

    hose2 = [
        cp(wcx, wcy + 0.008, wcz - 0.006),
        cp(cx - 0.245, wcy + 0.014, cz - 0.015),
        cp(cx - 0.315, yf + 0.168, cz - 0.050),
        bell_base - ax * 0.032 + tab_dir * 0.006,
        bell_base + ax * 0.002,
    ]
    add_tube_c(bm, hose2, 0.0042, mat_idx=MAT_COMPOSITE, spline=True, nseg=10)

    return finalize_part("Fuel991__filler_neck_tube", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 6: Fuel991__filler_cap_pocket (991.201.241.01 / 991.201.241.00)
# =============================================================================
def build_filler_cap_pocket(mats):
    """Molded ribbed black twist fuel cap (991.201.241.01), ergonomic grip bar, O-ring seal & PA tether lanyard."""
    bm = bmesh.new()
    cx, cz, yf = P["cx"], P["cz"], P["y_floor"]
    pts = [cp(cx + dx, yf + dy, cz + dz) for dx, dy, dz in P["neck_pts"]]
    bell_base, cap_tip = pts[5], pts[6]
    ax = (cap_tip - bell_base).normalized()
    L_top = (cap_tip - bell_base).length
    rc = P["neck_cap_r"]

    up_in = cd(0.75, 0.65, -0.10)
    tab_dir = (up_in - ax * up_in.dot(ax)).normalized()
    side_dir = ax.cross(tab_dir).normalized()

    # Rubber EPDM O-ring gasket collar at cap seat
    add_lathe_c(bm, [(rc * 0.80, L_top * 0.67), (rc * 0.96, L_top * 0.67), (rc * 0.96, L_top * 0.72), (rc * 0.80, L_top * 0.72)],
                bell_base, ax, MAT_RUBBER, nseg=24, closed=True)

    # Black molded ribbed twist cap body
    cap_prof = [
        (rc * 0.86, L_top * 0.70),
        (rc * 1.05, L_top * 0.72),
        (rc * 1.05, L_top * 0.98),
        (rc * 0.96, L_top * 1.08),
        (rc * 0.80, L_top * 1.12),
        (0.001, L_top * 1.12),
    ]
    add_lathe_c(bm, cap_prof, bell_base, ax, MAT_COMPOSITE, nseg=28, cap0=True, cap1=True)

    # 12 knurled perimeter grip ridges around cap rim
    for k in range(12):
        ang = TAU * k / 12.0
        r_vec = tab_dir * math.cos(ang) + side_dir * math.sin(ang)
        p_rib = bell_base + ax * (L_top * 0.85) + r_vec * (rc * 1.04)
        add_rbox(bm, 0.0022, 0.0024, L_top * 0.12, 0.0006, frame_matrix(p_rib, r_vec, ax), MAT_COMPOSITE, cuts=1)

    # Ergonomic central grip bar across cap face
    bar_mat = frame_matrix(bell_base + ax * (L_top * 1.08), tab_dir, ax)
    add_rbox(bm, rc * 0.82, 0.009, 0.009, 0.0025, bar_mat, MAT_COMPOSITE, cuts=2)

    # Flexible black PA anti-loss tether lanyard looping from cap base back to filler neck retention collar
    tether_pts = [
        bell_base + ax * (L_top * 0.78) - tab_dir * (rc * 1.02),
        bell_base + ax * (L_top * 0.60) - tab_dir * (rc * 1.25) + side_dir * 0.012,
        bell_base + ax * (L_top * 0.25) - tab_dir * (rc * 1.18) + side_dir * 0.018,
        bell_base - ax * 0.018 - tab_dir * (rc * 0.85) + side_dir * 0.008,
        bell_base - ax * 0.032 - tab_dir * (P["neck_r_main"] * 1.15),
    ]
    add_tube_c(bm, tether_pts, 0.0022, mat_idx=MAT_RUBBER, spline=True, nseg=8)

    return finalize_part("Fuel991__filler_cap_pocket", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 7: Fuel991__tunnel_supply_hardline (991.201.965.00 / 991.201.265.02)
# =============================================================================
def build_tunnel_supply_hardline(mats):
    """Dedicated center-tunnel brushed stainless low-pressure fuel supply hardline (X=0.032)
    + quick-connect couplers & molded retention clips (EVAP purge line now lives in pm991-evap!)."""
    bm = bmesh.new()
    cx, cz = P["cx"], P["cz"]
    fx, fz = cx + P["flange_x"], cz + P["flange_z"]
    fy = _eval_y_top(P["flange_x"], P["flange_z"]) + 0.006

    supply_pts = [
        cp(fx - 0.026, fy + 0.038, fz + 0.014),
        cp(fx - 0.022, fy + 0.022, fz - 0.065),
        cp(fx - 0.016, fy + 0.010, 1.020),
        cp(0.028, 0.186, 1.005),
        cp(0.032, 0.186, 0.700),
        cp(0.032, 0.228, 0.560),
        cp(0.032, 0.228, -0.600),
        cp(0.032, 0.228, -0.844),
        cp(0.208, 0.245, -0.846),
        cp(0.208, 0.532, -0.848),
        cp(0.208, 0.532, -1.345),
        cp(0.208, 0.562, -1.398),
    ]
    add_tube_c(bm, supply_pts, 0.0064, mat_idx=MAT_STAINLESS, spline=False, bend=0.014, nseg=14)

    # Red quick-connect 90-deg coupling sleeve at tank flange supply port
    add_cyl(bm, cp(fx - 0.026, fy + 0.032, fz + 0.014), cp(fx - 0.026, fy + 0.044, fz + 0.014), 0.0092, 0.0092, MAT_OEM_RED, nseg=16)
    # Rear stainless crimp coupling nut at PDK-flank transition to HPFP braided feed hose
    add_cyl(bm, cp(0.208, 0.556, -1.390), cp(0.208, 0.566, -1.404), 0.0105, 0.0105, MAT_BRASS, nseg=6)

    # Underbody center-tunnel & PDK-flank retention clip blocks
    for (xc, yc, cz_clip) in (
        (0.032, 0.228, 0.38),
        (0.032, 0.228, 0.02),
        (0.032, 0.228, -0.36),
        (0.208, 0.532, -1.04),
        (0.208, 0.532, -1.26),
    ):
        add_rbox(bm, 0.011, 0.011, 0.010, 0.0025, cmat((xc, yc, cz_clip), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)

    return finalize_part("Fuel991__tunnel_supply_hardline", bm, mats, sharp_deg=42.0)


# =============================================================================
# SHARED PARAMETRIC MA1.03 DFI COMPONENT BUILDERS
# (Used identically for BOTH 10_dfi_fuel_injection 7-view Ref-Fit AND 1:1 Car Space!)
# =============================================================================
def _add_hpfp_geom(bm: bmesh.types.BMesh, center_car: tuple, scale: float = 1.0, front_dir_z: float = 1.0):
    """Build authentic Bosch/Porsche MA1.03 High-Pressure Fuel Pump (9A1.110.315.08):
    - 4-bolt scalloped cast-aluminum drive flange + roller-follower bore (front face)
    - Machined cylindrical cast-aluminum pump barrel + rear stepped dome + 2 bottom mount ears
    - Top cylindrical matte-black Quantity Control Valve (MSV) solenoid + horizontal 2-pin connector
    - Side brass hex low-pressure inlet fitting + top dual forged high-pressure outlet bosses."""
    cx, cy, cz = center_car
    s = scale
    fz = front_dir_z

    # 1. Main cylindrical cast-aluminum pump body + stepped cam-drive front nose & rear cap along Z
    body_prof = [
        (0.001, -0.052 * s),
        (0.011 * s, -0.052 * s),     # Rear threaded plug
        (0.011 * s, -0.042 * s),
        (0.028 * s, -0.040 * s),     # Rear cast dome shoulder
        (0.034 * s, -0.030 * s),
        (0.036 * s, -0.006 * s),     # Main pump barrel
        (0.036 * s, 0.022 * s),
        (0.032 * s, 0.026 * s),
        (0.030 * s, 0.038 * s),      # Front flange neck
        (0.024 * s, 0.042 * s),
        (0.024 * s, 0.050 * s),      # Roller-follower drive snout
        (0.018 * s, 0.052 * s),
        (0.001, 0.052 * s),
    ]
    add_lathe_c(bm, body_prof, cp(cx, cy, cz), cd(0, 0, fz), MAT_CAST_ALU, nseg=32, cap0=True, cap1=True)

    # Cam-drive roller-follower dark-steel recessed center bore + brushed seal ring on front face
    add_cyl(bm, cp(cx, cy, cz + fz * 0.044 * s), cp(cx, cy, cz + fz * 0.054 * s), 0.013 * s, 0.013 * s, MAT_STAINLESS, nseg=24)
    add_cyl(bm, cp(cx, cy, cz + fz * 0.048 * s), cp(cx, cy, cz + fz * 0.055 * s), 0.0075 * s, 0.0075 * s, MAT_DARK_STEEL, nseg=20)

    # 4-bolt scalloped cast-aluminum mounting flange collar (matches 02_ref_front & 00_ref_45deg_hero!)
    fl_z = cz + fz * 0.030 * s
    add_cyl(bm, cp(cx, cy, fl_z - fz * 0.005 * s), cp(cx, cy, fl_z + fz * 0.005 * s), 0.039 * s, 0.039 * s, MAT_CAST_ALU, nseg=28)
    for ang_deg in (45, 135, 225, 315):
        ang = math.radians(ang_deg)
        ex = cx + math.cos(ang) * 0.040 * s
        ey = cy + math.sin(ang) * 0.040 * s
        add_cyl(bm, cp(ex, ey, fl_z - fz * 0.005 * s), cp(ex, ey, fl_z + fz * 0.005 * s), 0.011 * s, 0.011 * s, MAT_CAST_ALU, nseg=16)
        add_cyl(bm, cp(ex, ey, fl_z - fz * 0.006 * s), cp(ex, ey, fl_z + fz * 0.006 * s), 0.0046 * s, 0.0046 * s, MAT_DARK_STEEL, nseg=12)

    # Lower rear support ear bosses (visible in 01_ref_rear)
    for sx in (-0.022 * s, 0.022 * s):
        add_cyl(bm, cp(cx + sx, cy - 0.034 * s, cz - fz * 0.034 * s),
                cp(cx + sx, cy - 0.034 * s, cz - fz * 0.022 * s), 0.0085 * s, 0.0085 * s, MAT_CAST_ALU, nseg=14)
        add_cyl(bm, cp(cx + sx, cy - 0.034 * s, cz - fz * 0.035 * s),
                cp(cx + sx, cy - 0.034 * s, cz - fz * 0.021 * s), 0.0038 * s, 0.0038 * s, MAT_DARK_STEEL, nseg=10)

    # 2. Top Quantity Control Valve (MSV) Solenoid — cast neck + stainless collar + matte-black cylindrical cap + 2-pin plug
    msv_z = cz + fz * 0.004 * s
    add_lathe_c(
        bm,
        [
            (0.016 * s, 0.024 * s),
            (0.020 * s, 0.028 * s),
            (0.020 * s, 0.040 * s),
            (0.017 * s, 0.044 * s),
        ],
        cp(cx, cy, msv_z), cd(0, 1, 0), MAT_FORGED_ALU, nseg=24, cap0=True, cap1=True,
    )
    add_lathe_c(
        bm,
        [
            (0.016 * s, 0.040 * s),
            (0.0185 * s, 0.042 * s),
            (0.0185 * s, 0.068 * s),
            (0.016 * s, 0.072 * s),
            (0.001, 0.072 * s),
        ],
        cp(cx, cy, msv_z), cd(0, 1, 0), MAT_COMPOSITE, nseg=24, cap0=True, cap1=True,
    )
    # Horizontal 2-pin automotive connector snout protruding from top of MSV solenoid (+X side matching 02_front/01_rear!)
    add_rbox(bm, 0.019 * s, 0.009 * s, 0.0085 * s, 0.002 * s,
             cmat((cx + 0.022 * s, cy + 0.058 * s, msv_z), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)
    add_rbox(bm, 0.006 * s, 0.0065 * s, 0.006 * s, 0.001 * s,
             cmat((cx + 0.038 * s, cy + 0.058 * s, msv_z), (1, 0, 0), (0, 1, 0)), MAT_GROMMET_GREY, cuts=1)

    # 3. Side Brass Hex Low-Pressure Inlet Fitting (-X and +X side bosses matching 01_rear & 02_front!)
    add_cyl(bm, cp(cx - 0.028 * s, cy - 0.004 * s, cz - fz * 0.004 * s),
            cp(cx - 0.056 * s, cy - 0.004 * s, cz - fz * 0.004 * s), 0.0095 * s, 0.0085 * s, MAT_BRASS, nseg=6)
    add_cyl(bm, cp(cx - 0.054 * s, cy - 0.004 * s, cz - fz * 0.004 * s),
            cp(cx - 0.068 * s, cy - 0.004 * s, cz - fz * 0.004 * s), 0.0072 * s, 0.0068 * s, MAT_BRASS, nseg=16)
    # Opposite-side brass relief/damper hex plug
    add_cyl(bm, cp(cx + 0.028 * s, cy - 0.004 * s, cz - fz * 0.004 * s),
            cp(cx + 0.054 * s, cy - 0.004 * s, cz - fz * 0.004 * s), 0.0095 * s, 0.0088 * s, MAT_BRASS, nseg=6)

    # 4. Top-rear forged stainless high-pressure outlet hex union boss (feeds common rails!)
    out_z = cz - fz * 0.022 * s
    add_cyl(bm, cp(cx, cy + 0.028 * s, out_z), cp(cx, cy + 0.044 * s, out_z), 0.011 * s, 0.010 * s, MAT_STAINLESS, nseg=6)


def _add_dfi_rail_geom(
    bm: bmesh.types.BMesh,
    rail_x: float,
    rail_y: float,
    cyl_zs: list,
    side_sign: float,
    with_pressure_sensor: bool = False,
    sensor_end_sign: float = 1.0,
    scale: float = 1.0,
):
    """Build one machined brushed-stainless MA1.03 DFI common fuel rail (9A1.110.859.90 / 860.04):
    - Seamless thick-wall stainless rail tube + end-plug caps
    - 3 welded injector receiver cups aligned to cyl_zs
    - 2 forged bolt-down mounting ear brackets with M6 flanged bolts
    - Optional brass hex + black electrical Rail Pressure Sensor (948.606.230.03)."""
    s = scale
    z_min = min(cyl_zs) - 0.026 * s
    z_max = max(cyl_zs) + 0.026 * s
    r_rail = 0.0124 * s

    # Main brushed stainless high-pressure common rail barrel
    add_cyl(bm, cp(rail_x, rail_y, z_min), cp(rail_x, rail_y, z_max), r_rail, r_rail, MAT_STAINLESS, nseg=24)
    # Machined end collars + recessed hex plugs
    add_cyl(bm, cp(rail_x, rail_y, z_min - 0.008 * s), cp(rail_x, rail_y, z_min + 0.004 * s), r_rail * 1.15, r_rail * 1.15, MAT_STAINLESS, nseg=20)
    add_cyl(bm, cp(rail_x, rail_y, z_max - 0.004 * s), cp(rail_x, rail_y, z_max + 0.008 * s), r_rail * 1.15, r_rail * 1.15, MAT_STAINLESS, nseg=20)

    # 3 precision welded injector receiver cups beneath rail at exact cylinder bore pitch
    for zc in cyl_zs:
        add_cyl(bm, cp(rail_x, rail_y - 0.020 * s, zc), cp(rail_x, rail_y + 0.004 * s, zc), 0.0108 * s, 0.0118 * s, MAT_STAINLESS, nseg=20)
        # Welded collar ring & spring retention clip
        add_cyl(bm, cp(rail_x, rail_y - 0.022 * s, zc), cp(rail_x, rail_y - 0.016 * s, zc), 0.0124 * s, 0.0124 * s, MAT_FORGED_ALU, nseg=20)

    # 2 forged stainless mounting ear brackets between cylinders (inboard side)
    for zm in (0.5 * (cyl_zs[0] + cyl_zs[1]), 0.5 * (cyl_zs[1] + cyl_zs[2])):
        ex = rail_x - side_sign * 0.017 * s
        add_rbox(bm, 0.014 * s, 0.010 * s, 0.005 * s, 0.002 * s,
                 cmat((rail_x - side_sign * 0.010 * s, rail_y - 0.012 * s, zm), (1, 0, 0), (0, 1, 0)),
                 MAT_STAINLESS, cuts=2)
        add_cyl(bm, cp(ex, rail_y - 0.018 * s, zm), cp(ex, rail_y - 0.006 * s, zm), 0.0095 * s, 0.0095 * s, MAT_STAINLESS, nseg=16)
        add_cyl(bm, cp(ex, rail_y - 0.019 * s, zm), cp(ex, rail_y - 0.005 * s, zm), 0.0044 * s, 0.0044 * s, MAT_DARK_STEEL, nseg=12)

    # High-pressure Rail Pressure Sensor (948.606.230.03) — brass hex + black 3-pin electrical plug
    if with_pressure_sensor:
        z_end = z_max if sensor_end_sign > 0 else z_min
        dz = sensor_end_sign
        # Machined brass hex adapter nut
        add_cyl(bm, cp(rail_x, rail_y, z_end + dz * 0.004 * s), cp(rail_x, rail_y, z_end + dz * 0.020 * s),
                0.0135 * s, 0.0135 * s, MAT_BRASS, nseg=6)
        add_cyl(bm, cp(rail_x, rail_y, z_end + dz * 0.018 * s), cp(rail_x, rail_y, z_end + dz * 0.026 * s),
                0.0102 * s, 0.0102 * s, MAT_BRASS, nseg=18)
        # Black molded 3-pin Bosch electrical connector socket
        add_rbox(bm, 0.0095 * s, 0.016 * s, 0.009 * s, 0.0022 * s,
                 cmat((rail_x, rail_y, z_end + dz * 0.038 * s), (1, 0, 0), (0, 1, 0)),
                 MAT_COMPOSITE, cuts=2)


def _add_dfi_injector_geom(bm: bmesh.types.BMesh, ix: float, y_top: float, y_tip: float, iz: float, side_sign: float, scale: float = 1.0):
    """Build one MA1.03 High-Pressure Direct Fuel Injector (9A1.110.128.06):
    - Upper stainless O-ring feed boss seated into rail cup
    - Matte-black molded solenoid body with outward-angled 2-pin electrical connector socket
    - Machined metallic mid collar + slim stainless high-pressure barrel + stepped bronze/steel nozzle tip."""
    s = scale
    L = max(0.055, y_top - y_tip)

    # Full coaxial lathe body from nozzle tip (y_tip) up to rail cup seat (y_top)
    prof = [
        (0.001, 0.0),
        (0.0034 * s, 0.0),           # Stepped multi-hole DFI nozzle tip
        (0.0042 * s, 0.006 * s),
        (0.0042 * s, L * 0.24),      # Teflon combustion seal & slim nozzle shaft
        (0.0056 * s, L * 0.27),
        (0.0056 * s, L * 0.44),      # Lower stainless barrel
        (0.0086 * s, L * 0.47),      # Machined metallic waist collar
        (0.0086 * s, L * 0.55),
        (0.0074 * s, L * 0.58),
        (0.0074 * s, L * 0.92),      # Upper solenoid core
        (0.0068 * s, L * 0.96),
        (0.0068 * s, L * 1.00),      # Rail cup O-ring seat
        (0.001, L * 1.00),
    ]
    add_lathe_c(bm, prof, cp(ix, y_tip, iz), cd(0, 1, 0), MAT_STAINLESS, nseg=20, cap0=True, cap1=True)

    # Bronze heat-shield/tip band near combustion nozzle end
    add_cyl(bm, cp(ix, y_tip + 0.002 * s, iz), cp(ix, y_tip + 0.010 * s, iz), 0.0046 * s, 0.0046 * s, MAT_BRASS, nseg=16)

    # Matte-black molded piezo/solenoid jacket wrapping upper-mid body (L*0.56 .. L*0.88)
    add_cyl(bm, cp(ix, y_tip + L * 0.56, iz), cp(ix, y_tip + L * 0.89, iz), 0.0098 * s, 0.0095 * s, MAT_COMPOSITE, nseg=20)
    # Molded ribbed grip ring on solenoid body
    add_cyl(bm, cp(ix, y_tip + L * 0.72, iz), cp(ix, y_tip + L * 0.78, iz), 0.0108 * s, 0.0108 * s, MAT_COMPOSITE, nseg=20)

    # Outward-angled 2-pin Bosch EV14/HDEV electrical connector socket (iconic silhouette on 01_rear & 02_front!)
    ang = math.radians(-32.0)
    cx_dir = (side_sign * math.cos(ang), math.sin(ang), 0.0)
    cy_dir = (-side_sign * math.sin(ang), math.cos(ang), 0.0)
    add_rbox(
        bm, 0.014 * s, 0.0068 * s, 0.0075 * s, 0.0018 * s,
        cmat((ix + side_sign * 0.015 * s, y_tip + L * 0.67, iz), cx_dir, cy_dir),
        MAT_COMPOSITE, cuts=2,
    )


# =============================================================================
# OBJECT 8: Fuel991__engine_hpfp_feed (9A1.110.315.08 / 9A1.110.315.HX)
# =============================================================================
def build_engine_hpfp_feed(mats):
    """MA1.03 High-Pressure Fuel Pump (HPFP) in verified Bank-1 open pocket (X=+0.288, Y=0.562, Z=-1.396)
    + braided stainless low-pressure feed transition hose from tunnel supply line (0.208, 0.562, -1.398)."""
    bm = bmesh.new()
    hx, hy, hz = P["dfi_hpfp_pos"]
    s = 0.72  # Compact 1:1 MA1.03 Bosch HDP5 pump scale (clears MA103_Bank Y<=0.562 with 0 BVH clash!)

    _add_hpfp_geom(bm, (hx, hy, hz), scale=s, front_dir_z=1.0)

    # Braided low-pressure transition hose connecting tunnel supply hardline (0.208, 0.562, -1.398) -> HPFP brass inlet
    inlet_x = hx - 0.056 * s
    inlet_y = hy - 0.004 * s
    inlet_z = hz - 0.004 * s
    feed_pts = [
        cp(0.208, 0.562, -1.398),
        cp(0.220, 0.564, -1.398),
        cp(inlet_x - 0.006, inlet_y, inlet_z),
        cp(inlet_x + 0.008, inlet_y, inlet_z),
    ]
    add_tube_c(bm, feed_pts, 0.0068, mat_idx=MAT_BRAIDED_HOSE, spline=True, nseg=14)
    # Crimped stainless ferrule collars at both ends of transition hose
    add_cyl(bm, cp(0.208, 0.562, -1.398), cp(0.218, 0.563, -1.398), 0.0092, 0.0092, MAT_STAINLESS, nseg=16)
    add_cyl(bm, cp(inlet_x - 0.010, inlet_y, inlet_z), cp(inlet_x + 0.002, inlet_y, inlet_z), 0.0092, 0.0092, MAT_STAINLESS, nseg=16)

    return finalize_part("Fuel991__engine_hpfp_feed", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 9: Fuel991__dfi_rails_left_right (9A1.110.859.90 / 9A1.110.860.04 / 948.606.230.03 / 9A1.110.092.41)
# =============================================================================
def build_dfi_rails_left_right(mats):
    """Left (+X) & Right (-X) machined stainless MA1.03 DFI common fuel rails + Rail Pressure Sensor
    (948.606.230.03) + precision bent 8 mm stainless HP jumper & crossover pipes with hex flare nuts."""
    bm = bmesh.new()
    rx = P["dfi_rail_x"]
    ry = P["dfi_rail_y"]
    hx, hy, hz = P["dfi_hpfp_pos"]
    s = 0.88

    # Left Bank (+X) common rail (9A1.110.859.90)
    _add_dfi_rail_geom(bm, +rx, ry, CYL_ZS, side_sign=+1.0, with_pressure_sensor=False, scale=s)
    # Right Bank (-X) common rail (9A1.110.860.04) with Rail Pressure Sensor (948.606.230.03) on front end (+Z)
    _add_dfi_rail_geom(bm, -rx, ry, CYL_ZS, side_sign=-1.0, with_pressure_sensor=True, sensor_end_sign=+1.0, scale=s)

    # High-pressure outlet port on top-rear of HPFP (hx, hy + 0.032, hz - 0.017) -> Left Bank rail inlet
    p_out = (hx, hy + 0.033, hz - 0.017)
    left_hp_pts = [
        cp(*p_out),
        cp(hx, ry + 0.022, hz - 0.017),
        cp(+rx, ry + 0.022, -1.462),
        cp(+rx, ry + 0.006, -1.462),
    ]
    add_tube_c(bm, left_hp_pts, 0.0044, mat_idx=MAT_STAINLESS, spline=False, bend=0.010, nseg=14)
    # Hex flare union nut on Left rail inlet
    add_cyl(bm, cp(+rx, ry + 0.006, -1.462), cp(+rx, ry + 0.018, -1.462), 0.0086, 0.0086, MAT_STAINLESS, nseg=6)

    # High-pressure stainless crossover pipe (9A1.110.092.41):
    # Routes cleanly across verified open channel at Z = -1.353, Y = 0.616 (strictly between PDK Z>=-1.346 and Oil_AOS Z<=-1.363 -> 0 BVH clash!)
    cross_pts = [
        cp(hx, hy + 0.033, hz - 0.017),
        cp(hx, 0.618, -1.353),
        cp(0.0, 0.618, -1.353),
        cp(-rx, 0.618, -1.353),
        cp(-rx, 0.618, -1.462),
        cp(-rx, ry + 0.006, -1.462),
    ]
    add_tube_c(bm, cross_pts, 0.0044, mat_idx=MAT_STAINLESS, spline=False, bend=0.010, nseg=14)
    # Hex flare union nuts on Right rail inlet & crossover tee
    add_cyl(bm, cp(-rx, ry + 0.006, -1.462), cp(-rx, ry + 0.018, -1.462), 0.0086, 0.0086, MAT_STAINLESS, nseg=6)
    add_cyl(bm, cp(-0.008, 0.618, -1.353), cp(0.008, 0.618, -1.353), 0.0074, 0.0074, MAT_COMPOSITE, nseg=12)

    return finalize_part("Fuel991__dfi_rails_left_right", bm, mats, sharp_deg=42.0)


# =============================================================================
# OBJECT 10: Fuel991__dfi_injectors_6cyl (9A1.110.128.06 / 9A1.110.128.23)
# =============================================================================
def build_dfi_injectors_6cyl(mats):
    """6x MA1.03 DFI High-Pressure Solenoid Injectors seated cleanly between common rail cups (Y=0.590)
    and cylinder head decks (Y=0.507 -> clears MA103_Bank Y<=0.502 by 5 mm!) at exact 118 mm bore pitch."""
    bm = bmesh.new()
    rx = P["dfi_rail_x"]
    y_top = P["dfi_rail_y"] - 0.008
    y_tip = P["dfi_inj_tip_y"]
    s = 0.90

    for side_sign in (+1.0, -1.0):
        for zc in CYL_ZS:
            _add_dfi_injector_geom(bm, side_sign * rx, y_top, y_tip, zc, side_sign=side_sign, scale=s)

    return finalize_part("Fuel991__dfi_injectors_6cyl", bm, mats, sharp_deg=42.0)


# =============================================================================
# STANDALONE BENCH DFI CLUSTER (for 10_dfi_fuel_injection 7-View Reference Fit!)
# Uses the EXACT SAME _add_hpfp_geom, _add_dfi_rail_geom & _add_dfi_injector_geom!
# =============================================================================
def build_dfi_bench_cluster(mats):
    """Build standalone bench-layout MA1.03 DFI cluster matching `10_dfi_fuel_injection/refs/` 7-view sheet
    1:1 using our exact same parametric HPFP, common rails, pressure sensor & 6 DFI injector builders."""
    rx = 0.082
    ry = 0.100
    y_tip = 0.000
    cyl_zs = [-0.084, 0.000, 0.084]

    # 1. Bench HPFP centered between rails slightly forward (+Z = +0.044) matching 05_top & 03_left!
    bm_p = bmesh.new()
    hx, hy, hz = 0.0, 0.114, 0.044
    _add_hpfp_geom(bm_p, (hx, hy, hz), scale=1.08, front_dir_z=1.0)
    hpfp_obj = finalize_part("Bench_MA103_HPFP", bm_p, mats, sharp_deg=42.0)

    # 2. Twin stainless rails + opposite-end pressure sensors + symmetric twin bent jumper pipes with flare nuts!
    bm_r = bmesh.new()
    _add_dfi_rail_geom(bm_r, +rx, ry, cyl_zs, side_sign=+1.0, with_pressure_sensor=True, sensor_end_sign=-1.0, scale=0.96)
    _add_dfi_rail_geom(bm_r, -rx, ry, cyl_zs, side_sign=-1.0, with_pressure_sensor=True, sensor_end_sign=+1.0, scale=0.96)

    # Twin front jumper pipes arching from HPFP top-front shoulder -> front rail inlets (z = +0.038)
    for sx in (-1.0, 1.0):
        p_front = [
            cp(sx * 0.022, hy + 0.026, hz + 0.004),
            cp(sx * 0.056, hy + 0.030, hz + 0.004),
            cp(sx * rx, hy + 0.024, hz + 0.004),
            cp(sx * rx, ry + 0.006, hz + 0.004),
        ]
        add_tube_c(bm_r, p_front, 0.0046, mat_idx=MAT_STAINLESS, spline=False, bend=0.010, nseg=14)
        add_cyl(bm_r, cp(sx * rx, ry + 0.008, hz + 0.004), cp(sx * rx, ry + 0.020, hz + 0.004), 0.0092, 0.0092, MAT_STAINLESS, nseg=6)

        # Twin rear diagonal Y-jumper pipes from HPFP rear -> rear-mid rail inlets (z = -0.028)
        p_rear = [
            cp(sx * 0.014, hy + 0.024, hz - 0.034),
            cp(sx * 0.036, hy + 0.028, -0.018),
            cp(sx * rx, hy + 0.022, -0.028),
            cp(sx * rx, ry + 0.006, -0.028),
        ]
        add_tube_c(bm_r, p_rear, 0.0044, mat_idx=MAT_STAINLESS, spline=False, bend=0.010, nseg=14)
        add_cyl(bm_r, cp(sx * rx, ry + 0.008, -0.028), cp(sx * rx, ry + 0.020, -0.028), 0.0090, 0.0090, MAT_STAINLESS, nseg=6)

    rails_obj = finalize_part("Bench_MA103_DFI_Rails", bm_r, mats, sharp_deg=42.0)

    # 3. 6x DFI injectors hanging cleanly below rails
    bm_i = bmesh.new()
    for sx in (+1.0, -1.0):
        for zc in cyl_zs:
            _add_dfi_injector_geom(bm_i, sx * rx, ry - 0.010, y_tip, zc, side_sign=sx, scale=0.98)
    inj_obj = finalize_part("Bench_MA103_DFI_Injectors", bm_i, mats, sharp_deg=42.0)

    return [hpfp_obj, rails_obj, inj_obj]


def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_fuel_materials()
    o_tank = build_tank_shell_64l(mats)
    o_pump = build_pump_flange_unit(mats)
    o_send = build_level_sender_control(mats)
    o_straps = build_tank_mounting_straps(mats)
    o_neck = build_filler_neck_tube(mats)
    o_cap = build_filler_cap_pocket(mats)
    o_line = build_tunnel_supply_hardline(mats)
    o_hpfp = build_engine_hpfp_feed(mats)
    o_rails = build_dfi_rails_left_right(mats)
    o_inj = build_dfi_injectors_6cyl(mats)

    core_tank_objs = [o_tank, o_pump, o_send, o_straps, o_neck, o_cap]
    extra_objs = [o_line, o_hpfp, o_rails, o_inj]
    return core_tank_objs, extra_objs, mats


def _build_dfi_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-45, -35, -25, 25, 35, 45] if fast else list(range(-180, 180, 20))
    hero_el = (20, 28, 36) if fast else (18, 26, 34)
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

    # ---- DFI Standalone 7-View Fit & Cycles AgX PBR Board ----
    if mode in ("dfi_fit", "dfi_fitfast", "dfi_all"):
        DFI_OUT_DIR.mkdir(parents=True, exist_ok=True)
        round_dir = DFI_OUT_DIR / round_tag
        round_dir.mkdir(parents=True, exist_ok=True)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = build_fuel_materials()
        dfi_objs = build_dfi_bench_cluster(mats)

        rep = audit_assembly(dfi_objs, out_dir=str(round_dir), gap_tol=0.010, symmetry_axis=None)
        print(f"DFI_AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        if mode in ("dfi_fit", "dfi_fitfast") or not (round_dir / "camera_fit.json").exists():
            specs = _build_dfi_fit_specs(DFI_REFS_DIR, fast=(mode == "dfi_fitfast"))
            verts = gather_verts(dfi_objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=(mode == "dfi_fitfast"))
            compose_round_sheet(DFI_SLUG, round_tag, round_dir, DFI_OUT_DIR / f"progress_{round_tag}.jpg")

        if mode == "dfi_all":
            studio_dir = DFI_OUT_DIR / "final_studio_7views"
            studio_dir.mkdir(parents=True, exist_ok=True)
            with gpu_lock():
                verts = gather_verts(dfi_objs)
                setup_cycles(96, res=(960, 720))
                stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.68)
                views = load_fitted_views(str(round_dir), {}, margin=0.05, add_missing=True)
                for vn, (d, kw) in views.items():
                    render_view(stage, verts, d, str(studio_dir / f"studio_{vn}.png"), nogrid=True, **kw)
            compose_final_studio_sheet(
                DFI_SLUG, DFI_REFS_DIR, studio_dir, round_dir / "camera_fit.json",
                DFI_OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
            )
            fit_summary = json.loads((round_dir / "camera_fit.json").read_text(encoding="utf-8")).get("_summary", {})
            (DFI_OUT_DIR / "final_metrics.json").write_text(json.dumps({
                "slug": DFI_SLUG, "audit": rep["passed"], "triangles": rep["triangles"], "fit_summary": fit_summary,
            }, indent=2), encoding="utf-8")
            print(f"DONE_DFI_7VIEW iou={fit_summary.get('mean_iou')} ef1={fit_summary.get('mean_edge_f1')}")
        return

    # ---- Full 10-Subpart Car-Space Fuel System ----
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

        hero_az = [170, 178, 185, 192, 200]
        hero_el = (26, 32, 38)
        specs = build_7view_fit_specs(REFS_DIR, hero_az_grid=hero_az, hero_el_grid=hero_el)
        if mode == "fitfast":
            for k in ("rear", "front", "left", "right"):
                specs[k]["el"] = (0,)
                specs[k]["lens"] = (120,)
            for k in ("top", "bottom"):
                specs[k]["el"] = (90,) if k == "top" else (-90,)
                specs[k]["lens"] = (120,)

        verts = gather_verts(core_objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")

        for o in extra_objs:
            o.hide_viewport = False
            o.hide_render = False
        return

    if mode == "all":
        fit_dir = OUT_DIR / round_tag
        if not (fit_dir / "camera_fit.json").exists():
            for o in extra_objs:
                o.hide_viewport = True
                o.hide_render = True
            specs = build_7view_fit_specs(REFS_DIR, hero_az_grid=[170, 178, 185, 192, 200], hero_el_grid=(26, 32, 38))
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
