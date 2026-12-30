# -*- coding: utf-8 -*-
"""2012/2013 Porsche 911 Carrera S (991.1, 3.8L NA, Non-X51) Front Twin Side Radiators,
A/C Condensers, Electric Cooling Fans, Air-Guide Ducts & Underbody Coolant Hardlines (v1).

Grounded directly in real 991.1 front-bumper-removed & undercarriage HD photographs:
  - rennlist_front_off_34.jpg (2000x1500): aluminum radiator/condenser core outboard of front rail
  - pelican_front_off_full.jpg (2591x1723): twin outboard side radiators with black air-guide ducts, NO 3rd center radiator
  - pelican_rad_R34.jpg & pelican_crashbox_rad.jpg (2591x1723): radiator core, shroud, crash-box rail & AC lines
  - pelican_center_tunnel_open.jpg (2591x1723): underbody center tunnel coolant/brake/fuel hardlines

3 Clean FlatSix-selectable objects in exact 1:1 991.1 Car Space (`cp(x, y_up, z_fwd)`):
  1. Front_Radiator_Left   (+X Car Left, 991.106.131.02 radiator + 991.573.111.02 condenser + 991.624.131.02 fan)
  2. Front_Radiator_Right  (-X Car Right, exact mirror)
  3. Coolant_Hardlines_991 (formed aluminum supply/return coolant pipes along Car-Right half of open BIW center tunnel)

CLI modes:
  blender -b --factory-startup --python build_991_cooling_v1.py -- [fast|bake]
"""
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

from chassis991_lib import _make_oem_mat
from stage3_common import (
    FLAT_SIX_991_DIR,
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
    V,
    _bake_atlas,
    add_bolt_c,
    add_cyl,
    add_lathe_c,
    add_rbox,
    add_tube_c,
    audit_assembly,
    build_oem_materials,
    cd,
    cmat,
    cp,
    finalize_part,
    gpu_lock,
)

EXPORT_GLB = FLAT_SIX_991_DIR / "cooling-991.glb"
EXPORT_BLEND = BENCH_DIR / "cooling-991-v1.blend"
TEX_DIR = BENCH_DIR / "textures_08_cooling_v1"

# =============================================================================
# EXACT 1:1 991.1 CAR-SPACE PARAMETERS (strictly inside open outboard BIW bays!)
# BIW front rail envelope: |X| <= 0.484 (Z=1.72..1.84), front crash beam Z >= 1.840,
# front tire outer Z <= 1.595, bumper lower lip Y >= 0.165, headlight tray Y <= 0.530.
# =============================================================================
P = {
    "rad_cx": 0.650,        # Center |X| -> spans [0.506, 0.774] cleanly outboard of BIW front rail (0.484)!
    "rad_cy": 0.335,        # Center Y -> spans [0.197, 0.473] flush with bumper lip & below headlight tray!
    "rad_cz": 1.735,        # Center Z -> spans [1.655, 1.815] cleanly behind crash beam (1.84) & ahead of tire (1.595)!
    "rad_yaw_deg": 12.0,    # Outward corner sweep matching 991.1 front bumper fascia contour
    "rad_hx": 0.110,        # Half-width of finned core (220 mm core + 24 mm side end-tanks = 244 mm total)
    "rad_hy": 0.130,        # Half-height of finned core (260 mm core + 16 mm top/bottom rails = 276 mm total)
    "rad_hz": 0.022,        # Half-thickness of main water radiator core (44 mm OEM thickness)
    "cond_hz": 0.009,       # Front-mounted A/C condenser core half-thickness (18 mm)
}


def _rad_mat(side: float, lx=0.0, ly_up=0.0, lz_fwd=0.0):
    """Build local-to-Blender frame for left (+1) or right (-1) angled side radiator.
    Local X = outboard (+X_car on Left, -X_car on Right); Local Y = forward (+Z_car canted); Local Z = up (+Y_car).
    """
    ang = math.radians(-side * P["rad_yaw_deg"])
    ca, sa = math.cos(ang), math.sin(ang)
    # Car-space basis vectors
    ex_car = (ca, 0.0, sa) if side > 0 else (-ca, 0.0, -sa)
    # Wait: keep right-handed car basis: +X_local = +X_car rotated by yaw around +Y_car
    ex_c = Vector((math.cos(ang), 0.0, math.sin(ang)))
    ez_c = Vector((-math.sin(ang), 0.0, math.cos(ang)))   # forward normal of radiator face
    ey_c = Vector((0.0, 1.0, 0.0))                        # straight up
    origin_c = Vector((side * P["rad_cx"], P["rad_cy"], P["rad_cz"])) + ex_c * (side * lx) + ey_c * ly_up + ez_c * lz_fwd
    # Convert to Blender (x, -z_fwd, y_up)
    ob = cp(origin_c.x, origin_c.y, origin_c.z)
    xb = cd(ex_c.x, ex_c.y, ex_c.z)
    zb = cd(ey_c.x, ey_c.y, ey_c.z)   # Blender local Z = Up
    # cmat(origin, x_car, z_car_up) sets local X=x_car, local Z=z_car_up, local Y=Z x X = -fwd
    return cmat((origin_c.x, origin_c.y, origin_c.z), (ex_c.x, ex_c.y, ex_c.z), (0.0, 1.0, 0.0))


def _rad_pt(side: float, lx=0.0, ly_up=0.0, lz_fwd=0.0):
    ang = math.radians(-side * P["rad_yaw_deg"])
    ex_c = Vector((math.cos(ang), 0.0, math.sin(ang)))
    ez_c = Vector((-math.sin(ang), 0.0, math.cos(ang)))
    ey_c = Vector((0.0, 1.0, 0.0))
    p = Vector((side * P["rad_cx"], P["rad_cy"], P["rad_cz"])) + ex_c * (side * lx) + ey_c * ly_up + ez_c * lz_fwd
    return (p.x, p.y, p.z)


def build_side_radiator(side: float, mats):
    """Build Left (+1) or Right (-1) 991.1 Side Radiator + A/C Condenser + Rear Electric Fan + Front Air Duct."""
    tag = "Left" if side > 0 else "Right"
    bm = bmesh.new()
    hx, hy, hz = P["rad_hx"], P["rad_hy"], P["rad_hz"]

    # 1. Main Brazed Aluminum Water Radiator Core + Horizontal Louvered Fin Ribs (rennlist_front_off_34.jpg!)
    add_rbox(bm, hx, hz, hy, 0.003, _rad_mat(side, 0, 0, 0), MAT_FORGED_ALU, cuts=2)
    # 18 Crisp horizontal fin-tube louver ridges across front & rear faces
    for k in range(18):
        yy = -hy * 0.90 + (2.0 * hy * 0.90) * (k / 17.0)
        add_rbox(bm, hx * 0.98, hz + 0.0025, 0.0026, 0.0008, _rad_mat(side, 0, yy, 0), MAT_CAST_ALU, cuts=1)

    # 2. Top & Bottom Crimped Aluminum Header Channels + Left/Right Molded Black PA66 Coolant End-Tanks!
    for sy in (-1.0, 1.0):
        add_rbox(bm, hx + 0.018, hz + 0.004, 0.008, 0.002, _rad_mat(side, 0, sy * (hy + 0.006), 0), MAT_FORGED_ALU, cuts=2)
    for sx in (-1.0, 1.0):
        # Black PA66 ribbed end-tank (inboard & outboard vertical chambers)
        add_rbox(bm, 0.014, hz + 0.005, hy + 0.008, 0.005, _rad_mat(side, sx * (hx + 0.011), 0, 0), MAT_COMPOSITE, cuts=3)
        # Mounting pin bosses top & bottom
        for sy in (-1.0, 1.0):
            p0 = cp(*_rad_pt(side, sx * (hx + 0.010), sy * (hy + 0.008), 0))
            p1 = cp(*_rad_pt(side, sx * (hx + 0.010), sy * (hy + 0.022), 0))
            add_cyl(bm, p0, p1, 0.007, 0.006, MAT_RUBBER, nseg=12)

    # 3. Front-Mounted A/C Condenser Core (991.573.111.02) + Receiver-Dryer Tube + Twin Silver A/C Lines!
    cz_cond = hz + 0.012 + P["cond_hz"]
    add_rbox(bm, hx * 0.96, P["cond_hz"], hy * 0.94, 0.002, _rad_mat(side, 0, 0, cz_cond), MAT_STAINLESS, cuts=2)
    for k in range(14):
        yy = -hy * 0.86 + (2.0 * hy * 0.86) * (k / 13.0)
        add_rbox(bm, hx * 0.95, P["cond_hz"] + 0.0018, 0.0020, 0.0006, _rad_mat(side, 0, yy, cz_cond), MAT_DARK_STEEL, cuts=1)
    # Vertical cylindrical aluminum A/C condenser manifold tube on inboard side (visible in rennlist_front_off_34.jpg!)
    p_ac0 = cp(*_rad_pt(side, -(hx + 0.004), -hy * 0.92, cz_cond))
    p_ac1 = cp(*_rad_pt(side, -(hx + 0.004), +hy * 0.92, cz_cond))
    add_cyl(bm, p_ac0, p_ac1, 0.0105, 0.0105, MAT_FORGED_ALU, nseg=16)
    # Twin curved silver A/C lines exiting lower-inboard manifold block
    for dz_l, dy_l in ((0.006, -0.095), (-0.006, -0.112)):
        l_pts = [
            cp(*_rad_pt(side, -(hx + 0.004), dy_l, cz_cond)),
            cp(*_rad_pt(side, -(hx + 0.020), dy_l, cz_cond + dz_l)),
            cp(*_rad_pt(side, -(hx + 0.020), dy_l + 0.045, cz_cond - 0.032)),
        ]
        add_tube_c(bm, l_pts, 0.0052, mat_idx=MAT_FORGED_ALU, spline=True, nseg=12)

    # 4. Molded Black Front Bumper Air-Guide Shroud Rim (pelican_front_off_full.jpg!)
    cz_duct = cz_cond + P["cond_hz"] + 0.014
    # 4 perimeter duct walls forming open rectangular funnel around condenser face
    add_rbox(bm, hx + 0.012, 0.016, 0.004, 0.0015, _rad_mat(side, 0, +(hy + 0.004), cz_duct), MAT_COMPOSITE, cuts=2)
    add_rbox(bm, hx + 0.012, 0.016, 0.004, 0.0015, _rad_mat(side, 0, -(hy + 0.004), cz_duct), MAT_COMPOSITE, cuts=2)
    add_rbox(bm, 0.004, 0.016, hy + 0.008, 0.0015, _rad_mat(side, +(hx + 0.010), 0, cz_duct), MAT_COMPOSITE, cuts=2)
    add_rbox(bm, 0.004, 0.016, hy + 0.008, 0.0015, _rad_mat(side, -(hx + 0.010), 0, cz_duct), MAT_COMPOSITE, cuts=2)

    # 5. Rear Molded PA66 Electric Cooling Fan Shroud + 7-Blade Impeller & Brushless Motor Hub (991.624.131.02)
    cz_shroud = -(hz + 0.010)
    add_rbox(bm, hx + 0.006, 0.008, hy + 0.004, 0.003, _rad_mat(side, 0, 0, cz_shroud), MAT_COMPOSITE, cuts=2)
    # Circular fan ring + central electric motor hub
    p_f0 = cp(*_rad_pt(side, 0, 0, cz_shroud - 0.004))
    p_f1 = cp(*_rad_pt(side, 0, 0, cz_shroud - 0.024))
    ax_b = (p_f1 - p_f0).normalized()
    add_lathe_c(bm, [(0.098, 0.0), (0.106, 0.0), (0.106, 0.022), (0.098, 0.022)], p_f0, ax_b, MAT_COMPOSITE, nseg=32, closed=True)
    add_cyl(bm, p_f0, p_f1, 0.036, 0.034, MAT_DARK_STEEL, nseg=24)
    # 7 Sculpted curved fan blades + 3 radial stator arms
    m_fan = _rad_mat(side, 0, 0, cz_shroud - 0.014)
    for k in range(7):
        ang = TAU * k / 7.0
        ca, sa = math.cos(ang), math.sin(ang)
        bm_blade = m_fan @ Matrix.Translation((0.064 * ca, 0.0, 0.064 * sa)) @ Matrix.Rotation(ang, 4, "Y") @ Matrix.Rotation(math.radians(26), 4, "X")
        add_rbox(bm, 0.034, 0.003, 0.012, 0.001, bm_blade, MAT_COMPOSITE, cuts=1)
    for k in range(3):
        ang = TAU * k / 3.0 + 0.4
        ca, sa = math.cos(ang), math.sin(ang)
        p_s0 = cp(*_rad_pt(side, 0.030 * ca, 0.030 * sa, cz_shroud - 0.021))
        p_s1 = cp(*_rad_pt(side, 0.102 * ca, 0.102 * sa, cz_shroud - 0.021))
        add_cyl(bm, p_s0, p_s1, 0.004, 0.004, MAT_COMPOSITE, nseg=8)

    # 6. Upper & Lower Inboard Coolant Hose Spigots + Quick-Connect Collars + Top Bleed Port (on rear-inboard tank face)
    for dy_s in (+0.088, -0.068):
        p_sp0 = cp(*_rad_pt(side, -(hx + 0.012), dy_s, -0.008))
        p_sp1 = cp(*_rad_pt(side, -(hx + 0.032), dy_s, -0.024))
        add_cyl(bm, p_sp0, p_sp1, 0.014, 0.013, MAT_COMPOSITE, nseg=16)
        add_cyl(bm, p_sp1, p_sp1 + (p_sp1 - p_sp0).normalized() * 0.010, 0.0165, 0.0165, MAT_HARDWARE, nseg=16)
    # Small top-inboard air-bleed / degas hose barb
    p_bl0 = cp(*_rad_pt(side, -(hx + 0.012), +0.118, -0.008))
    p_bl1 = cp(*_rad_pt(side, -(hx + 0.028), +0.118, -0.020))
    add_cyl(bm, p_bl0, p_bl1, 0.0055, 0.0050, MAT_COMPOSITE, nseg=12)

    return finalize_part(f"Front_Radiator_{tag}", bm, mats, sharp_deg=42.0)


def _add_henn_coupling(bm, p0, p1, r_pipe):
    """Add authentic Porsche Henn quick-connect PA66 coupling housing + stainless spring wire latch collar."""
    d = p1 - p0
    L = d.length
    if L < 1e-5:
        return
    u = d / L
    mid = 0.5 * (p0 + p1)
    add_cyl(bm, p0, p1, r_pipe + 0.0038, r_pipe + 0.0038, MAT_COMPOSITE, nseg=20)
    add_cyl(bm, mid - u * (L * 0.22), mid + u * (L * 0.22), r_pipe + 0.0052, r_pipe + 0.0052, MAT_STAINLESS, nseg=20)


def _add_spring_clamp(bm, p0, p1, r_pipe):
    """Add constant-tension OEM stainless spring-band hose clamp."""
    add_cyl(bm, p0, p1, r_pipe + 0.0024, r_pipe + 0.0024, MAT_STAINLESS, nseg=18)


def build_front_coolant_hoses_manifold(mats):
    """PET 105-000 / 105-010 (991.106.621.02 / 622.02 / 623.02 / 624.02 / 512.02):
    Complete front radiator upper (hot supply) & lower (cooled return) molded EPDM hoses,
    Henn quick-connect collars, front Supply/Return Y-junction crossover manifolds under the frunk pan,
    front radiator top air-bleed crossover tube, and PA66 twin-pipe isolator brackets."""
    bm = bmesh.new()

    p_lu = cp(*_rad_pt(+1.0, -(P["rad_hx"] + 0.028), +0.088, -0.022))
    p_ru = cp(*_rad_pt(-1.0, -(P["rad_hx"] + 0.028), +0.088, -0.022))
    p_ll = cp(*_rad_pt(+1.0, -(P["rad_hx"] + 0.032), -0.068, -0.024))
    p_rl = cp(*_rad_pt(-1.0, -(P["rad_hx"] + 0.032), -0.068, -0.024))
    p_lb = cp(*_rad_pt(+1.0, -(P["rad_hx"] + 0.024), +0.118, -0.018))
    p_rb = cp(*_rad_pt(-1.0, -(P["rad_hx"] + 0.024), +0.118, -0.018))

    # 1. UPPER HOT SUPPLY CIRCUIT (Left & Right upper radiator spigots -> drop cleanly outboard of BIW front rails
    #    at |X|=0.526, Z=1.696 [>15mm clear of front_side_members |X|<=0.491!] -> sweep across Y=0.252, Z=1.712!)
    r_hose = 0.0108
    l_up_pts = [
        p_lu,
        cp(+0.526, 0.418, 1.702),
        cp(+0.526, 0.310, 1.696),
        cp(+0.485, 0.252, 1.706),
        cp(+0.260, 0.252, 1.712),
        cp(-0.048, 0.252, 1.712),
    ]
    r_up_pts = [
        p_ru,
        cp(-0.526, 0.418, 1.702),
        cp(-0.526, 0.310, 1.696),
        cp(-0.485, 0.252, 1.706),
        cp(-0.260, 0.252, 1.712),
        cp(-0.048, 0.252, 1.712),
    ]
    add_tube_c(bm, l_up_pts, r_hose, mat_idx=MAT_RUBBER, spline=False, bend=0.022, nseg=18)
    add_tube_c(bm, r_up_pts, r_hose, mat_idx=MAT_RUBBER, spline=False, bend=0.022, nseg=18)

    # 2. LOWER COOLED RETURN CIRCUIT (Left & Right lower radiator spigots -> sweep cleanly across Y=0.252, Z=1.652
    #    corridor [42mm clear below frunk pan!] into Front Return Y-Junction at X=-0.078!)
    l_lo_pts = [
        p_ll,
        cp(+0.475, 0.258, 1.678),
        cp(+0.260, 0.252, 1.652),
        cp(-0.078, 0.252, 1.652),
    ]
    r_lo_pts = [
        p_rl,
        cp(-0.475, 0.258, 1.678),
        cp(-0.260, 0.252, 1.652),
        cp(-0.078, 0.252, 1.652),
    ]
    add_tube_c(bm, l_lo_pts, r_hose, mat_idx=MAT_RUBBER, spline=False, bend=0.022, nseg=18)
    add_tube_c(bm, r_lo_pts, r_hose, mat_idx=MAT_RUBBER, spline=False, bend=0.022, nseg=18)

    # 3. Cast-Aluminum / PA66 Front Supply & Return Y-Junction Manifolds + Henn Quick-Connects to Tunnel Pipes!
    # Supply Y-Junction at (-0.048, 0.252, 1.712) feeding rearward into Main Supply Hardline (-0.048, 0.252, 1.612)
    add_rbox(bm, 0.020, 0.017, 0.016, 0.005, cmat((-0.048, 0.252, 1.712), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=3)
    add_tube_c(bm, [cp(-0.048, 0.252, 1.712), cp(-0.048, 0.252, 1.612)], r_hose, mat_idx=MAT_RUBBER, spline=False, bend=0.01, nseg=18)
    _add_henn_coupling(bm, cp(-0.048, 0.252, 1.630), cp(-0.048, 0.252, 1.608), r_hose)
    # Return Y-Junction at (-0.078, 0.252, 1.652) feeding rearward into Main Return Hardline (-0.078, 0.252, 1.612)
    add_rbox(bm, 0.020, 0.017, 0.016, 0.005, cmat((-0.078, 0.252, 1.652), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=3)
    add_tube_c(bm, [cp(-0.078, 0.252, 1.652), cp(-0.078, 0.252, 1.612)], r_hose, mat_idx=MAT_RUBBER, spline=False, bend=0.01, nseg=18)
    _add_henn_coupling(bm, cp(-0.078, 0.252, 1.630), cp(-0.078, 0.252, 1.608), r_hose)

    # Henn quick-connect collars on all 4 radiator spigot hose ends (positioned slightly outboard so zero BIW rail graze!)
    for p_sp, p_nx in ((p_lu, cp(+0.526, 0.418, 1.702)), (p_ru, cp(-0.526, 0.418, 1.702)),
                       (p_ll, cp(+0.475, 0.258, 1.678)), (p_rl, cp(-0.475, 0.258, 1.678))):
        u = (p_nx - p_sp).normalized()
        _add_henn_coupling(bm, p_sp + u * 0.004, p_sp + u * 0.022, r_hose)

    # 4. Front Radiator Top Air-Bleed / Degas Crossover Hose (Ø8mm PA12, 991.106.767.03 front branch)
    r_bl = 0.0040
    l_bl_pts = [
        p_lb,
        cp(+0.534, 0.444, 1.724),
        cp(+0.534, 0.264, 1.734),
        cp(+0.485, 0.254, 1.744),
        cp(-0.094, 0.254, 1.744),
    ]
    r_bl_pts = [
        p_rb,
        cp(-0.534, 0.444, 1.724),
        cp(-0.534, 0.264, 1.734),
        cp(-0.485, 0.254, 1.744),
        cp(-0.094, 0.254, 1.744),
    ]
    add_tube_c(bm, l_bl_pts, r_bl, mat_idx=MAT_RUBBER, spline=False, bend=0.016, nseg=12)
    add_tube_c(bm, r_bl_pts, r_bl, mat_idx=MAT_RUBBER, spline=False, bend=0.016, nseg=12)
    # Brass 3-way front bleed T-union feeding rearward to tunnel bleed line at (-0.094, 0.254, 1.612)
    add_rbox(bm, 0.008, 0.008, 0.007, 0.002, cmat((-0.094, 0.254, 1.744), (1, 0, 0), (0, 1, 0)), MAT_BRASS, cuts=2)
    add_tube_c(bm, [cp(-0.094, 0.254, 1.744), cp(-0.094, 0.254, 1.612)], r_bl, mat_idx=MAT_RUBBER, spline=False, bend=0.01, nseg=12)

    # 5. Molded PA66 Triple-Pipe Isolator Brackets (991.106.512.02) clamping front crossover lines cleanly
    for bx in (-0.34, +0.16, +0.36):
        add_rbox(bm, 0.014, 0.056, 0.015, 0.003, cmat((bx, 0.252, 1.698), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)

    return finalize_part("Front_Coolant_Hoses_Manifold_991", bm, mats, sharp_deg=42.0)


def build_coolant_hardlines(mats):
    """PET 105-010 (991.106.525.02 / 527.02 / 813.04 / 767.03):
    Complete 5-pipe underbody center-tunnel coolant hardline bundle along the Car-Right (-X) half of the open
    BIW center tunnel (opposite fuel/EVAP lines on +X -> ZERO overlap!):
      1. Main Supply Formed Aluminum Hardline (Ø20mm)
      2. Main Return Formed Aluminum/Stainless Hardline (Ø20mm)
      3. Cabin Heater Core Supply Hardline (Ø11.6mm) + Front Firewall Twin Bulkhead Grommet
      4. Cabin Heater Core Return Hardline (Ø11.6mm)
      5. Front-to-Rear Coolant Air-Bleed / Degas Tube (Ø8mm)"""
    bm = bmesh.new()

    # 1 & 2. Main Supply (-0.048 -> -0.198) & Main Return (-0.078 -> -0.220) Formed Aluminum Hardlines
    # Strictly inside the open PDK/BIW rear-bulkhead arch window X=[-0.232..-0.184], Y=[0.525..0.625] -> ZERO clash!
    r_main = 0.0096
    supply_line = [
        cp(-0.048, 0.252, 1.614),
        cp(-0.048, 0.252, 1.425),
        cp(-0.048, 0.328, 1.385),
        cp(-0.048, 0.328, 0.990),
        cp(-0.048, 0.180, 0.910),
        cp(-0.048, 0.180, 0.700),
        cp(-0.048, 0.222, 0.560),
        cp(-0.048, 0.222, -0.600),
        cp(-0.048, 0.222, -0.844),
        cp(-0.198, 0.222, -0.846),
        cp(-0.198, 0.540, -0.848),
        cp(-0.198, 0.540, -1.345),
    ]
    return_line = [
        cp(-0.078, 0.252, 1.614),
        cp(-0.078, 0.252, 1.425),
        cp(-0.078, 0.328, 1.385),
        cp(-0.078, 0.328, 0.990),
        cp(-0.078, 0.180, 0.910),
        cp(-0.078, 0.180, 0.700),
        cp(-0.078, 0.222, 0.560),
        cp(-0.078, 0.222, -0.600),
        cp(-0.078, 0.222, -0.844),
        cp(-0.220, 0.222, -0.846),
        cp(-0.220, 0.540, -0.848),
        cp(-0.220, 0.540, -1.345),
    ]
    add_tube_c(bm, supply_line, r_main, mat_idx=MAT_FORGED_ALU, spline=False, bend=0.020, nseg=18)
    add_tube_c(bm, return_line, r_main, mat_idx=MAT_STAINLESS, spline=False, bend=0.020, nseg=18)

    # 3 & 4. Cabin Heater Core Supply (-0.048 -> -0.198) & Return (-0.072 -> -0.220) Aluminum Hardlines (991.106.813.04)
    # Dip cleanly below PDK belly (Y=0.224 < PDK Y_min=0.238!) during the Z=-0.844 lateral swing to X<=-0.198!
    r_htr = 0.0056
    htr_sup = [
        cp(-0.048, 0.388, 0.875),
        cp(-0.048, 0.198, 0.875),
        cp(-0.048, 0.198, 0.700),
        cp(-0.048, 0.254, 0.560),
        cp(-0.048, 0.254, -0.600),
        cp(-0.048, 0.224, -0.640),
        cp(-0.048, 0.224, -0.844),
        cp(-0.198, 0.224, -0.846),
        cp(-0.198, 0.568, -0.848),
        cp(-0.198, 0.568, -1.345),
    ]
    htr_ret = [
        cp(-0.072, 0.388, 0.875),
        cp(-0.072, 0.198, 0.875),
        cp(-0.072, 0.198, 0.700),
        cp(-0.072, 0.254, 0.560),
        cp(-0.072, 0.254, -0.600),
        cp(-0.072, 0.224, -0.640),
        cp(-0.072, 0.224, -0.844),
        cp(-0.220, 0.224, -0.846),
        cp(-0.220, 0.568, -0.848),
        cp(-0.220, 0.568, -1.345),
    ]
    add_tube_c(bm, htr_sup, r_htr, mat_idx=MAT_FORGED_ALU, spline=False, bend=0.016, nseg=14)
    add_tube_c(bm, htr_ret, r_htr, mat_idx=MAT_FORGED_ALU, spline=False, bend=0.016, nseg=14)
    # Front Firewall Cabin Heater-Core Twin EPDM Bulkhead Grommet Block (at Z=0.875, Y=0.382)
    add_rbox(bm, 0.024, 0.012, 0.014, 0.004, cmat((-0.060, 0.382, 0.875), (1, 0, 0), (0, 1, 0)), MAT_RUBBER, cuts=2)

    # 5. Front-to-Rear Coolant Air-Bleed / Degas Hardline (991.106.767.03, Ø8mm PA12/Al)
    # Dips cleanly below PDK belly (Y=0.220 < 0.238) during lateral swing, then rises at X=-0.209 inside BIW arch!
    r_bl = 0.0040
    bleed_line = [
        cp(-0.094, 0.254, 1.614),
        cp(-0.094, 0.254, 1.425),
        cp(-0.094, 0.332, 1.385),
        cp(-0.094, 0.332, 0.990),
        cp(-0.094, 0.194, 0.910),
        cp(-0.094, 0.194, 0.700),
        cp(-0.094, 0.246, 0.560),
        cp(-0.094, 0.246, -0.600),
        cp(-0.094, 0.220, -0.640),
        cp(-0.094, 0.220, -0.844),
        cp(-0.209, 0.220, -0.846),
        cp(-0.209, 0.586, -0.848),
        cp(-0.209, 0.586, -1.345),
    ]
    add_tube_c(bm, bleed_line, r_bl, mat_idx=MAT_DARK_STEEL, spline=False, bend=0.018, nseg=12)

    # Multi-Pipe Tunnel & PDK-Flank PA66 Isolator P-Clamps holding all 5 coolant lines cleanly (0 floating!)
    for (xc, yc, z_c, hx_c, hy_c) in (
        (-0.068, 0.236,  0.42, 0.036, 0.028),
        (-0.068, 0.236,  0.05, 0.036, 0.028),
        (-0.068, 0.236, -0.32, 0.036, 0.028),
        (-0.068, 0.236, -0.58, 0.036, 0.028),
        (-0.209, 0.560, -1.04, 0.022, 0.030),
        (-0.209, 0.560, -1.26, 0.022, 0.030),
    ):
        add_rbox(bm, hx_c, 0.012, hy_c, 0.003, cmat((xc, yc, z_c), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)

    # Rear Bulkhead Henn Quick-Connect Couplings at Z=-1.340 (mating 1:1 into Rear_Coolant_Manifold_Hoses_991!)
    _add_henn_coupling(bm, cp(-0.198, 0.540, -1.326), cp(-0.198, 0.540, -1.348), r_main)
    _add_henn_coupling(bm, cp(-0.220, 0.540, -1.326), cp(-0.220, 0.540, -1.348), r_main)
    _add_henn_coupling(bm, cp(-0.198, 0.568, -1.328), cp(-0.198, 0.568, -1.348), r_htr)
    _add_henn_coupling(bm, cp(-0.220, 0.568, -1.328), cp(-0.220, 0.568, -1.348), r_htr)

    return finalize_part("Coolant_Hardlines_991", bm, mats, sharp_deg=42.0)


def build_rear_coolant_manifold_hoses(mats):
    """PET 105-005 / 105-010 (9A1.106.038.10 / 991.106.833.04 / 991.106.767.03 / 9A1.106.225.00):
    Complete rear engine-bay coolant plumbing closing the entire 991.1 MA1.03 cooling loop:
      1. Rear Tunnel-to-Engine Molded EPDM Supply & Return Hoses along Car-Right engine flank
      2. Rear Cast-Aluminum Thermostat & Water-Pump Collector Block (with 6mm hex drain plug & ECT sensor)
         + Transverse Formed Aluminum Rear Coolant Distributor Pipe + Left & Right Cylinder-Bank Feeds
      3. Vacuum Coolant Shut-Off Valve & Water-to-Oil Cooler Coolant Feed/Return Branch
      4. Complete Expansion Tank Plumbing: Bottom Suction EPDM Hose + Upper Bleed/Degas Pipe with
         Manual Service Air-Bleed Valve + Cap-Neck Overflow Drain Tube"""
    bm = bmesh.new()
    r_main = 0.0102
    r_htr = 0.0060
    r_bl = 0.0042

    # 1. REAR TUNNEL-TO-ENGINE SUPPLY & RETURN EPDM HOSES
    # Sweep from Rear Henn Couplings (Z=-1.345) along Car-Right engine flank (X=-0.376 / -0.398),
    # dipping cleanly UNDERNEATH the right PADM engine-mount bracket at Z=-1.80 (Y=0.460 / 0.425 -> 38-45mm clear!)
    # before sweeping directly into the Rear Coolant Distributor & Thermostat Block at Z=-1.908!
    rear_sup_pts = [
        cp(-0.198, 0.540, -1.344),
        cp(-0.372, 0.540, -1.372),
        cp(-0.376, 0.540, -1.680),
        cp(-0.378, 0.462, -1.755),
        cp(-0.378, 0.462, -1.875),
        cp(-0.340, 0.500, -1.908),
        cp(-0.240, 0.500, -1.908),
    ]
    rear_ret_pts = [
        cp(-0.220, 0.540, -1.344),
        cp(-0.396, 0.518, -1.388),
        cp(-0.398, 0.512, -1.680),
        cp(-0.382, 0.424, -1.755),
        cp(-0.382, 0.424, -1.878),
        cp(-0.330, 0.456, -1.908),
        cp(-0.100, 0.456, -1.908),
    ]
    add_tube_c(bm, rear_sup_pts, r_main, mat_idx=MAT_RUBBER, spline=False, bend=0.024, nseg=18)
    add_tube_c(bm, rear_ret_pts, r_main, mat_idx=MAT_RUBBER, spline=False, bend=0.024, nseg=18)
    # Twin PA66 hose-retention clips along Car-Right engine flank (ahead of PADM mount)
    for zc in (-1.48, -1.64):
        add_rbox(bm, 0.024, 0.012, 0.026, 0.003, cmat((-0.386, 0.526, zc), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)

    # 2. REAR CAST-ALUMINUM THERMOSTAT / WATER-PUMP COLLECTOR BLOCK + TRANSVERSE DISTRIBUTOR PIPE
    #    Seated cleanly in verified 55-102mm open corridor Z=-1.908, Y=0.43..0.52 (behind MA103_Belt_Drive,
    #    below Intake_Airbox_991, above Center_PreMuffler -> ZERO clash!)
    # Transverse formed aluminum upper coolant distributor manifold pipe (X=-0.26..+0.35, Y=0.500, Z=-1.908)
    add_cyl(bm, cp(-0.255, 0.500, -1.908), cp(+0.355, 0.500, -1.908), 0.0112, 0.0112, MAT_FORGED_ALU, nseg=20)
    _add_spring_clamp(bm, cp(-0.256, 0.500, -1.908), cp(-0.240, 0.500, -1.908), 0.0112)
    # Lower return collector pipe feeding right into Thermostat / Water-Pump Block
    add_cyl(bm, cp(-0.110, 0.456, -1.908), cp(+0.115, 0.456, -1.908), 0.0112, 0.0112, MAT_FORGED_ALU, nseg=20)
    _add_spring_clamp(bm, cp(-0.112, 0.456, -1.908), cp(-0.096, 0.456, -1.908), 0.0112)

    # Cast-Aluminum Map-Controlled Thermostat & Water-Pump Collector Housing (9A1.106.038.10 / 9A1.106.225.00)
    add_rbox(bm, 0.056, 0.022, 0.036, 0.008, cmat((+0.095, 0.478, -1.906), (1, 0, 0), (0, 1, 0)), MAT_CAST_ALU, cuts=3)
    # Round cast thermostat dome facing rearward-left
    add_cyl(bm, cp(+0.105, 0.468, -1.910), cp(+0.105, 0.468, -1.938), 0.026, 0.022, MAT_CAST_ALU, nseg=24)
    # Authentic 6mm Brass Hex Coolant Drain Plug on bottom of thermostat housing!
    add_cyl(bm, cp(+0.095, 0.442, -1.906), cp(+0.095, 0.431, -1.906), 0.0075, 0.0075, MAT_BRASS, nseg=6)
    # Engine Coolant Temperature (ECT) Sensor + 2-Pin Black Connector on top of thermostat housing
    add_cyl(bm, cp(+0.068, 0.514, -1.906), cp(+0.068, 0.528, -1.906), 0.0065, 0.0060, MAT_BRASS, nseg=12)
    add_rbox(bm, 0.008, 0.008, 0.009, 0.002, cmat((+0.068, 0.535, -1.906), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)
    # Water-pump block mating neck sweeping forward cleanly toward rear of MA103_Crankcase_Sump/Belt_Drive
    add_tube_c(
        bm,
        [cp(+0.105, 0.468, -1.906), cp(+0.145, 0.450, -1.886), cp(+0.145, 0.450, -1.854)],
        0.0112, mat_idx=MAT_RUBBER, spline=False, bend=0.016, nseg=18,
    )

    # Left (+X) & Right (-X) Cylinder-Bank Coolant Jacket Feed Elbows from Transverse Distributor Pipe!
    for sx in (-1.0, +1.0):
        bx = sx * 0.250
        bank_pts = [
            cp(bx, 0.500, -1.908),
            cp(bx, 0.465, -1.894),
            cp(bx, 0.465, -1.825),
        ]
        add_tube_c(bm, bank_pts, 0.0090, mat_idx=MAT_RUBBER, spline=False, bend=0.016, nseg=16)
        _add_spring_clamp(bm, cp(bx, 0.492, -1.905), cp(bx, 0.480, -1.900), 0.0090)
        _add_spring_clamp(bm, cp(bx, 0.465, -1.842), cp(bx, 0.465, -1.830), 0.0090)

    # 3. VACUUM COOLANT SHUT-OFF VALVE (991.106.833.04), CABIN HEATER RETURN & OIL-COOLER BRANCH!
    # Vacuum Coolant Shut-Off / Changeover Valve tucked cleanly ahead of Fuel991__dfi_rails (Z=-1.346!) at Z=-1.332, Y=0.564
    add_rbox(bm, 0.016, 0.016, 0.014, 0.004, cmat((-0.258, 0.564, -1.332), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=2)
    add_cyl(bm, cp(-0.258, 0.576, -1.332), cp(-0.258, 0.594, -1.332), 0.0125, 0.0115, MAT_COMPOSITE, nseg=18)
    # Connect Heater Core Supply & Return tunnel ends (-0.198/-0.220, 0.568, -1.345) cleanly into Shut-Off Valve!
    add_tube_c(bm, [cp(-0.198, 0.568, -1.344), cp(-0.198, 0.564, -1.332), cp(-0.254, 0.564, -1.332)], r_htr, mat_idx=MAT_RUBBER, spline=False, bend=0.010, nseg=14)
    add_tube_c(bm, [cp(-0.220, 0.568, -1.344), cp(-0.258, 0.564, -1.332)], r_htr, mat_idx=MAT_RUBBER, spline=False, bend=0.010, nseg=14)
    # Engine Oil-Cooler Coolant Feed & Return Branch: stays strictly BELOW DFI rails (Y<=0.564 < 0.577) going inboard,
    # and climbs ABOVE DFI rails (Y=0.656 > 0.633) strictly outboard at X=-0.376 -> ZERO clash with Fuel991__dfi_rails!
    oc_feed = [
        cp(-0.258, 0.564, -1.332),
        cp(-0.105, 0.564, -1.332),
        cp(-0.095, 0.564, -1.438),
        cp(-0.042, 0.564, -1.438),
    ]
    oc_ret = [
        cp(-0.042, 0.556, -1.466),
        cp(-0.108, 0.556, -1.466),
        cp(-0.118, 0.556, -1.332),
        cp(-0.376, 0.556, -1.332),
        cp(-0.376, 0.656, -1.375),
        cp(-0.376, 0.656, -1.870),
        cp(-0.330, 0.500, -1.908),
    ]
    add_tube_c(bm, oc_feed, r_htr, mat_idx=MAT_RUBBER, spline=False, bend=0.014, nseg=14)
    add_tube_c(bm, oc_ret, r_htr, mat_idx=MAT_RUBBER, spline=False, bend=0.014, nseg=14)
    _add_spring_clamp(bm, cp(-0.056, 0.564, -1.438), cp(-0.046, 0.564, -1.438), r_htr)
    _add_spring_clamp(bm, cp(-0.056, 0.556, -1.466), cp(-0.046, 0.556, -1.466), r_htr)

    # 4. COMPLETE COOLANT EXPANSION TANK PLUMBING (zero dangling ends!)
    #    A) Main Expansion Tank Bottom Suction / Return Hose (Ø18mm EPDM) dropping cleanly through verified
    #       wide-open corridor X=+0.358, Z=-1.896 (hits=[]!) straight into Left end of Rear Coolant Distributor!
    r_exp = 0.0088
    exp_drop_pts = [
        cp(+0.400, 0.698, -1.878),
        cp(+0.364, 0.668, -1.894),
        cp(+0.356, 0.565, -1.906),
        cp(+0.352, 0.500, -1.908),
    ]
    add_tube_c(bm, exp_drop_pts, r_exp, mat_idx=MAT_RUBBER, spline=False, bend=0.022, nseg=16)
    _add_spring_clamp(bm, cp(+0.395, 0.693, -1.881), cp(+0.386, 0.685, -1.886), r_exp)
    _add_spring_clamp(bm, cp(+0.353, 0.514, -1.908), cp(+0.352, 0.502, -1.908), r_exp)

    #    B) Upper Coolant Air-Bleed / Degas Pipe (991.106.767.03, Ø8.4mm PA12) + Manual Flip-Up Air-Bleed Valve!
    #       Arcs cleanly OVER right PADM mount & DFI rails at X=-0.392, Y=0.676 -> drops ahead of DFI rails at Z=-1.334!
    bleed_rear_pts = [
        cp(+0.386, 0.764, -1.882),
        cp(+0.356, 0.764, -1.896),
        cp(+0.336, 0.720, -1.912),
        cp(+0.336, 0.538, -1.914),
        cp(+0.115, 0.538, -1.914),
        cp(-0.348, 0.538, -1.914),
        cp(-0.392, 0.676, -1.880),
        cp(-0.392, 0.676, -1.334),
        cp(-0.209, 0.656, -1.334),
        cp(-0.209, 0.586, -1.344),
    ]
    add_tube_c(bm, bleed_rear_pts, r_bl, mat_idx=MAT_RUBBER, spline=False, bend=0.018, nseg=12)
    # Iconic Porsche Manual Service Air-Bleed Valve & Stainless Flip-Up Wire Bail right beside Expansion Tank!
    add_cyl(bm, cp(+0.356, 0.754, -1.896), cp(+0.356, 0.782, -1.896), 0.0082, 0.0072, MAT_COMPOSITE, nseg=16)
    add_tube_c(bm, [cp(+0.348, 0.778, -1.896), cp(+0.348, 0.794, -1.896), cp(+0.364, 0.794, -1.896), cp(+0.364, 0.778, -1.896)], 0.0014, mat_idx=MAT_STAINLESS, spline=False, bend=0.003, nseg=8)
    # Short vertical thermostat high-point bleed tap joining transverse bleed line at (+0.115, 0.538, -1.914)
    add_tube_c(bm, [cp(+0.115, 0.510, -1.908), cp(+0.115, 0.538, -1.914)], r_bl, mat_idx=MAT_RUBBER, spline=False, bend=0.006, nseg=12)
    add_rbox(bm, 0.007, 0.007, 0.007, 0.002, cmat((+0.115, 0.538, -1.914), (1, 0, 0), (0, 1, 0)), MAT_BRASS, cuts=2)

    #    C) Expansion Tank Cap-Neck Overflow Drain Tube (dropping neatly down rear-left fender well)
    ovf_pts = [
        cp(+0.432, 0.818, -1.882),
        cp(+0.440, 0.810, -1.888),
        cp(+0.440, 0.620, -1.896),
        cp(+0.432, 0.545, -1.905),
    ]
    add_tube_c(bm, ovf_pts, 0.0034, mat_idx=MAT_RUBBER, spline=False, bend=0.012, nseg=10)

    return finalize_part("Rear_Coolant_Manifold_Hoses_991", bm, mats, sharp_deg=42.0)


def build_coolant_expansion_tank(mats):
    """Rear-Left Engine-Bay Coolant Expansion Tank (991.106.031.02) & Blue-Icon Pressure Cap (991.106.457.01)
    seated immediately outboard of the Oil Filler Cap (+0.352, 0.714, -1.885) inside the open rear-left
    service bay matching real 2012 991.1 Carrera S decklid photos (bat_60.jpg & img_041.jpg)."""
    bm = bmesh.new()
    # Extra cooling-specific material slots appended in main():
    #   MAT_TANK_IVORY = len(mats) - 2 (translucent ivory-white blow-molded HDPE reservoir)
    #   MAT_CAP_BLUE   = len(mats) - 1 (bright OEM Porsche blue coolant-thermometer icon)
    mat_ivory = len(mats) - 2
    mat_blue = len(mats) - 1

    cap_x, cap_y, cap_z = 0.412, 0.850, -1.874
    # 1. Translucent ivory-white blow-molded coolant reservoir body tucked cleanly right beneath
    #    the left service cover (X=[+0.384..+0.440], Y=[0.695..0.790], Z=[-1.910..-1.832], ZERO BIW/shroud clash!)
    add_rbox(bm, 0.028, 0.038, 0.044, 0.011, cmat((0.412, 0.742, -1.870), (1, 0, 0), (0, 1, 0)), mat_ivory, cuts=4)
    # Horizontal ultrasonic weld seam rib around tank midsection
    add_rbox(bm, 0.030, 0.040, 0.0035, 0.0015, cmat((0.412, 0.746, -1.870), (1, 0, 0), (0, 1, 0)), mat_ivory, cuts=2)
    # Threaded cylindrical reservoir filler neck rising concentrically through left service cover cutout (r=0.0225 < 0.0325!)
    add_cyl(bm, cp(cap_x, 0.782, cap_z), cp(cap_x, cap_y + 0.002, cap_z), 0.0225, 0.0220, mat_ivory, nseg=28)
    # Molded matte-black neck collar tucked cleanly below left service cover cutout (r<=0.0265 < r_hole=0.0325 -> 0 clash!)
    add_lathe_c(
        bm,
        [(0.022, -0.020), (0.0265, -0.012), (0.0265, -0.003), (0.023, 0.000)],
        cp(cap_x, cap_y, cap_z), cd(0, 1, 0), mat_idx=MAT_COMPOSITE, nseg=32, cap0=True, cap1=True,
    )

    # 2. Authentic 991.1 Porsche Coolant Pressure Cap (991.106.457.01) matching bat_60.jpg & img_041.jpg:
    #    - Larger diameter (r=0.0295m) than adjacent oil filler cap
    #    - Matte-black cap body + gleaming brushed silver perimeter ring + ribbed black grip bar + bright BLUE icon!
    cap_r = 0.0295
    add_lathe_c(
        bm,
        [
            (0.0215, -0.002),
            (cap_r * 0.94, 0.000),
            (cap_r * 0.96, 0.008),
            (cap_r * 0.88, 0.013),
            (cap_r * 0.72, 0.015),
        ],
        cp(cap_x, cap_y, cap_z), cd(0, 1, 0), mat_idx=MAT_COMPOSITE, nseg=36, cap0=True, cap1=True,
    )
    # Gleaming brushed-silver perimeter bezel ring
    add_lathe_c(
        bm,
        [
            (cap_r * 0.90, 0.001),
            (cap_r * 1.02, 0.003),
            (cap_r * 1.03, 0.009),
            (cap_r * 0.95, 0.0135),
            (cap_r * 0.84, 0.0140),
            (cap_r * 0.84, 0.0110),
        ],
        cp(cap_x, cap_y, cap_z), cd(0, 1, 0), mat_idx=MAT_FORGED_ALU, nseg=36, cap0=True, cap1=True,
    )
    # Raised matte-black central grip bar
    bar_y = cap_y + 0.0165
    add_rbox(
        bm, cap_r * 0.86, cap_r * 0.34, 0.0055, 0.0022,
        cmat((cap_x, bar_y, cap_z), (1, 0, 0), (0, 1, 0)), MAT_COMPOSITE, cuts=3,
    )
    # Crisp bright BLUE OEM Coolant Thermometer & Wave Icon inlaid atop cap grip!
    y_ico = bar_y + 0.0058
    # Thermometer stem
    add_rbox(bm, 0.0016, 0.0058, 0.0010, 0.0003, cmat((cap_x, y_ico, cap_z + 0.0015), (1, 0, 0), (0, 1, 0)), mat_blue, cuts=1)
    # Thermometer bulb
    add_cyl(bm, cp(cap_x, y_ico - 0.0006, cap_z - 0.0042), cp(cap_x, y_ico + 0.0010, cap_z - 0.0042), 0.0025, 0.0025, mat_blue, nseg=12)
    # Twin coolant wave lines flanking bulb
    for sx in (-0.0058, +0.0058):
        add_rbox(bm, 0.0032, 0.0011, 0.0010, 0.0002, cmat((cap_x + sx, y_ico, cap_z - 0.0038), (1, 0, 0), (0, 1, 0)), mat_blue, cuts=1)
        add_rbox(bm, 0.0026, 0.0011, 0.0010, 0.0002, cmat((cap_x + sx, y_ico, cap_z - 0.0008), (1, 0, 0), (0, 1, 0)), mat_blue, cuts=1)

    # 3. Clean molded OEM hose spigots mating 1:1 into Rear_Coolant_Manifold_Hoses_991 (zero dangling stub!)
    # Bottom main suction/return spigot (+0.400, 0.698, -1.878)
    add_cyl(bm, cp(0.404, 0.712, -1.874), cp(0.398, 0.692, -1.880), 0.0096, 0.0090, mat_ivory, nseg=16)
    # Upper-inboard air-bleed spigot (+0.386, 0.764, -1.882)
    add_cyl(bm, cp(0.396, 0.764, -1.876), cp(0.382, 0.764, -1.884), 0.0052, 0.0048, mat_ivory, nseg=12)
    # Cap-neck overflow barb (+0.432, 0.818, -1.882)
    add_cyl(bm, cp(0.422, 0.822, -1.878), cp(0.436, 0.816, -1.884), 0.0042, 0.0038, MAT_COMPOSITE, nseg=12)

    return finalize_part("Coolant_Expansion_Tank_991", bm, mats, sharp_deg=42.0)


def main():
    t0 = time.time()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["fast"]
    mode = argv[0].lower()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_oem_materials()
    # Append translucent ivory HDPE tank material & bright OEM blue coolant-cap icon material
    mats.append(_make_oem_mat("OEM_Coolant_Tank_Ivory", (0.72, 0.70, 0.63), (0.84, 0.82, 0.75), metallic=0.0, rough_lo=0.38, rough_hi=0.50, noise_scale=80.0, bump_str=0.05, ao_dark=0.65))
    mats.append(_make_oem_mat("OEM_Coolant_Cap_Blue", (0.04, 0.34, 0.82), (0.09, 0.48, 0.96), metallic=0.02, rough_lo=0.28, rough_hi=0.38, noise_scale=60.0, bump_str=0.03, ao_dark=0.60))
    objs = [
        build_side_radiator(+1.0, mats),
        build_side_radiator(-1.0, mats),
        build_front_coolant_hoses_manifold(mats),
        build_coolant_hardlines(mats),
        build_rear_coolant_manifold_hoses(mats),
        build_coolant_expansion_tank(mats),
    ]

    rep = audit_assembly(objs, out_dir=None, gap_tol=0.012, symmetry_axis=None)
    print(
        f"AUDIT_COOLING passed={rep['passed']} meshes={rep['meshes']} tris={rep['triangles']} "
        f"floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}"
    )

    if mode == "bake":
        with gpu_lock():
            bake_sec = _bake_atlas(objs, mats, "08_cooling_v1", TEX_DIR, res=2048)
            print(f"BAKED_COOLING_2K_PBR sec={bake_sec:.2f}")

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
    sz = EXPORT_GLB.stat().st_size / (1024 * 1024)
    print(f"EXPORTED_COOLING {EXPORT_GLB} ({sz:.2f} MB) elapsed={time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
