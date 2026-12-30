# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, 3.8L NA MA1.03) Sound Symposer Acoustic Assembly (PR I155).

OEM PETKA Components (`Intake_Sound_Symposer` — 5th selectable OEM subpart inside `intake-991.glb`):
  - Matte-black PA66-GF30 Sound Symposer Diaphragm Resonator Drum (`991.110.220.02` / `991.110.282.00`)
    with 12 radial molded stiffening ribs, stainless tensioner band clamp, & intake distributor bayonet inlet
  - Side-mounted Vacuum Diaphragm Actuator Pod + brass vacuum barb + braided rubber vacuum hose
  - Pierburg 3-Way Electric Change-Over Valve (COV, `7PP.906.270`) with stainless solenoid barrel & 2-pin socket
  - 6-Wave Corrugated Black EPDM Flexible Acoustic Bellows + twin stainless band clamps
  - Curved Rigid Black PA66 Acoustic Resonance Tube + molded underside C-clip bracket
  - Molded Oval Black EPDM Rear Firewall Bulkhead Pass-Through Grommet seating flush at Z_car = -1.0675 m!

Canonical local space (for 7-view ref-fitting & Cycles AgX studio rendering):
  +Z = forward toward cabin/firewall (grommet flange at +Z_max)
  -Z = rearward toward intake distributor (bayonet inlet at -Z_min)
  +Y = up
  +X = Car Left (outboard left shoulder of intake plenum)
  Mapped to Blender object space via lv(x, y, z) -> Vector((-x, -z, y)) so:
    - Front view (`az=0`, looking from -Y toward +Y in Blender) sees the +Z firewall grommet dead-on!
    - Rear view (`az=180`) sees the -Z intake bayonet & diaphragm drum dead-on!
    - Car Space mapping is a pure rigid translation `(car_x, car_y, car_z)` with zero scaling!

CLI usage:
  blender.exe -b --factory-startup --python build_991_sound_symposer.py -- <round_tag> <audit|fit|fitfast|all|export>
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
    add_tube_c,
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

SLUG = "15_sound_symposer"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = BENCH_DIR / "sound-symposer-991.glb"
EXPORT_BLEND = BENCH_DIR / "sound-symposer-991.blend"
SYM_TEX_DIR = TEX_CACHE_DIR / "symposer_v1"
SYM_TEX_DIR.mkdir(parents=True, exist_ok=True)

# Material slots
MAT_PA66_BLACK = 0     # Satin-matte PA66-GF30 drum, curved acoustic tube, clip, COV housing
MAT_EPDM_RUBBER = 1    # Deeper matte black EPDM corrugated bellows, firewall grommet, braided hose
MAT_STAINLESS = 2      # Brushed stainless band clamps & Pierburg solenoid barrel
MAT_BRASS = 3          # Brass vacuum barb & fitting nut
MAT_CAVITY = 4         # Deep dark acoustic bore interior & connector pin cavity

# =============================================================================
# PARAMETRIC DIMENSIONS (calibrated simultaneously to 15_sound_symposer 7-view
# refs AND exact 1:1 991.1 Car-Space corridor Z = [-1.425 .. -1.068]!)
# Canonical frame: Z=0 at rear end of intake bayonet (-1.424 Car Z), +Z forward to firewall!
# Total axial length ~0.354 m -> Car Z = [-1.422 .. -1.068] (2.5mm clear of BIW -1.065!)
# =============================================================================
P = {
    # Axial Z layout in canonical frame (metres, +Z = toward rear firewall / cabin)
    # Proportions locked directly to 15_sound_symposer 7-view ortho refs (LEFT aspect 1.66, TOP aspect 0.48)!
    "z_inlet_rear": 0.000,
    "z_drum_rear": 0.018,
    "z_drum_front": 0.096,      # 78 mm ribbed diaphragm drum
    "z_bel_rear": 0.096,
    "z_bel_front": 0.146,       # 50 mm 5-wave corrugated EPDM bellows
    "z_tube_front": 0.246,      # Curved rigid PA66 acoustic resonance tube
    "z_grom_mid": 0.258,        # Oval EPDM rear firewall bulkhead grommet
    "z_grom_front": 0.274,      # Total canonical length = 274 mm

    # Drum & tube radii (locked to 02_ref_front / 01_ref_rear / 03_ref_left!)
    "r_inlet": 0.0285,
    "r_drum": 0.0485,           # 97 mm canonical OD (at S_CAR=0.82 -> 79.5 mm OEM OD!)
    "r_bel_in": 0.0235,
    "r_bel_out": 0.0315,
    "r_tube": 0.0205,

    # Vertical S-drop from drum center (y=0) to oval firewall grommet center
    "y_grom": -0.042,

    # Oval EPDM Firewall Grommet (matches 02_ref_front & 03_ref_left!)
    "grom_rx": 0.052,
    "grom_ry": 0.040,

    # Vacuum Diaphragm Actuator Pod mounted on side of drum (+X = right in FRONT view!)
    "pod_x": 0.062,
    "pod_y": -0.002,
    "pod_z": 0.058,
    "pod_r": 0.0235,

    # Pierburg 3-Way COV Solenoid tucked underneath drum & pod (matches 03_ref_left / 02_ref_front / 01_ref_rear!)
    "cov_x": 0.058,
    "cov_y": -0.064,
    "cov_z": 0.054,

    # 1:1:1 Isotropic Car-Space coordinates grounded in REAL Porsche 991.1 Sound Symposer cutaway & photos:
    #   - Intake T-tap: Car-Left (+X) flank of corrugated EPDM accordion boot between Airbox & Throttle Body
    #     `(X=+0.050, Y=0.688, Z=-1.745)`!
    #   - Conical Snap-Clip Diaphragm Chamber + Vacuum Actuator & Pierburg COV: outboard left of Intake_Manifold_Left
    #     `(X=+0.286, Y=0.708, Z=-1.630..-1.550)` (55-84mm clear in every direction!)
    #   - Long Corrugated PA12 Acoustic Conduction Tube + Clip Collars running forward along left shoulder of intake
    #     -> 90-deg upward turn through REAL vertical Ø54mm BIW horizontal deck hole `(X=+0.270, Y=0.750..0.770, Z=-1.295)`
    #     -> UPWARD-FACING (+Y) cabin acoustic outlet vent at rear-window lower edge `(X=+0.270, Y=0.954, Z=-1.295)`!
    "car_scale": 0.70,
    "car_yaw_deg": 0.0,
    "biw_deck_hole_car": (0.265, 0.762, -1.485),
    "cabin_outlet_y": 0.857,
    "boot_tap_car": (0.050, 0.688, -1.745),
}


def _gen_pa66_normal(path: Path) -> Path:
    if path.exists():
        return path
    rng = np.random.default_rng(991150)
    h = rng.normal(0.5, 0.14, (256, 256)).astype(np.float32)
    h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5.0
    _height_to_normal_png(h, strength=1.2, path=path)
    return path


def _gen_brushed_normal(path: Path) -> Path:
    if path.exists():
        return path
    rng = np.random.default_rng(991151)
    rows = rng.normal(0.5, 0.16, (256, 1)).astype(np.float32)
    h = np.clip(rows + rng.normal(0.0, 0.03, (256, 256)).astype(np.float32), 0.0, 1.0)
    _height_to_normal_png(h, strength=1.4, path=path)
    return path


def _sym_swatch_png(name: str, rgb01: tuple) -> Path:
    p = SYM_TEX_DIR / f"swatch_{name}.png"
    r, g, b = [max(0, min(255, int(round(c * 255)))) for c in rgb01]
    Image.new("RGB", (16, 16), (r, g, b)).save(p)
    return p


def build_materials():
    n_pa = _gen_pa66_normal(SYM_TEX_DIR / "pa66_normal.png")
    n_st = _gen_brushed_normal(SYM_TEX_DIR / "stainless_normal.png")
    return [
        _make_pbr_mat("OEM991_Symposer_PA66Black", (0.044, 0.046, 0.050), metallic=0.02, roughness=0.44, color_tex=_sym_swatch_png("pa66", (0.11, 0.115, 0.125)), normal_tex=n_pa, normal_strength=0.22),
        _make_pbr_mat("OEM991_Symposer_EPDM", (0.028, 0.030, 0.033), metallic=0.0, roughness=0.62, color_tex=_sym_swatch_png("epdm", (0.075, 0.08, 0.088)), normal_tex=n_pa, normal_strength=0.18),
        _make_pbr_mat("OEM991_Symposer_Stainless", (0.64, 0.65, 0.66), metallic=0.52, roughness=0.24, color_tex=_sym_swatch_png("ss", (0.76, 0.77, 0.78)), normal_tex=n_st, normal_strength=0.18),
        _make_pbr_mat("OEM991_Symposer_Brass", (0.72, 0.56, 0.18), metallic=0.55, roughness=0.26, color_tex=_sym_swatch_png("brass", (0.78, 0.62, 0.24))),
        _make_pbr_mat("OEM991_Symposer_Cavity", (0.008, 0.009, 0.011), metallic=0.0, roughness=0.88, color_tex=_sym_swatch_png("cav", (0.03, 0.03, 0.035))),
    ]


# Canonical upright Blender frame for 7-view fitting:
#   Blender +X = canonical +X (vacuum pod side -> right in front view!)
#   Blender -Y = canonical +Z (forward firewall grommet -> faces default front camera az=0!)
#   Blender +Z = canonical +Y (up!)
def lv(x, y, z):
    return Vector((float(x), -float(z), float(y)))


def ld(x, y, z):
    return Vector((float(x), -float(z), float(y))).normalized()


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


def add_lcyl(bm, p0, p1, r0, r1, mat_idx=0, nseg=28, cap=True):
    add_cyl(bm, lv(*p0), lv(*p1), r0, r1, mat_idx=mat_idx, nseg=nseg, caps=(cap, cap))


def add_llathe(bm, prof_rz, center=(0, 0, 0), axis=(0, 0, 1), mat_idx=0, nseg=48, closed=True):
    add_lathe_c(bm, prof_rz, lv(*center), ld(*axis), mat_idx=mat_idx, nseg=nseg, closed=closed)


def add_oval_flange(bm, cx, cy, z0, z1, rx_out, ry_out, rx_in, ry_in, mat_idx=1, nseg=48):
    """Build a smooth hollow stadium/oval EPDM bulkhead grommet ring."""
    def oval_pt(a, rx, ry):
        # Superellipse n=2.4 gives authentic Porsche oval-stadium bulkhead grommet silhouette!
        ca, sa = math.cos(a), math.sin(a)
        p = 2.0 / 2.35
        ox = math.copysign(abs(ca) ** p, ca) * rx
        oy = math.copysign(abs(sa) ** p, sa) * ry
        return ox, oy

    # 4 rings around cross-section (beveled outer & inner lip)
    dz = (z1 - z0) * 0.18
    sec = [
        (rx_in,  ry_in,  z0),
        (rx_out - 0.002, ry_out - 0.002, z0),
        (rx_out, ry_out, z0 + dz),
        (rx_out, ry_out, z1 - dz),
        (rx_out - 0.002, ry_out - 0.002, z1),
        (rx_in,  ry_in,  z1),
    ]
    rings = []
    for rx, ry, z in sec:
        ring = []
        for k in range(nseg):
            a = TAU * k / nseg
            ox, oy = oval_pt(a, rx, ry)
            ring.append(bm.verts.new(lv(cx + ox, cy + oy, z)))
        rings.append(ring)
    m = len(rings)
    for i in range(m):
        r0, r1 = rings[i], rings[(i + 1) % m]
        for k in range(nseg):
            kn = (k + 1) % nseg
            f = bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
            f.smooth = True
            f.material_index = mat_idx


def build_sound_symposer(mats, include_end_grommet: bool = True):
    bm = bmesh.new()
    z_in = P["z_inlet_rear"]
    z_dr0 = P["z_drum_rear"]
    z_dr1 = P["z_drum_front"]
    z_dr_m = 0.5 * (z_dr0 + z_dr1)
    r_in = P["r_inlet"]
    r_dr = P["r_drum"]

    # -------------------------------------------------------------------------
    # 1. REAR INTAKE PLENUM BAYONET INLET + RIBBED DIAPHRAGM RESONATOR DRUM
    # -------------------------------------------------------------------------
    drum_prof = [
        (r_in - 0.004, z_in),
        (r_in,         z_in),
        (r_in + 0.0025, z_in + 0.003),  # Bayonet O-ring retention lip
        (r_in + 0.0025, z_in + 0.008),
        (r_in,         z_in + 0.010),
        (r_in,         z_dr0),
        (r_dr * 0.78,  z_dr0 + 0.003),
        (r_dr,         z_dr0 + 0.012),
        (r_dr,         z_dr_m - 0.012),
        (r_dr + 0.0022, z_dr_m - 0.010), # Molded bead flanking stainless band clamp
        (r_dr + 0.0022, z_dr_m - 0.008),
        (r_dr,         z_dr_m - 0.007),
        (r_dr,         z_dr_m + 0.007),
        (r_dr + 0.0022, z_dr_m + 0.008),
        (r_dr + 0.0022, z_dr_m + 0.010),
        (r_dr,         z_dr_m + 0.012),
        (r_dr,         z_dr1 - 0.010),
        (r_dr * 0.78,  z_dr1 - 0.002),
        (P["r_bel_in"] + 0.003, z_dr1 + 0.002),
        (P["r_bel_in"] - 0.002, z_dr1 + 0.002),
        (P["r_bel_in"] - 0.002, z_in + 0.012),
        (r_in - 0.004, z_in + 0.012),
    ]
    add_llathe(bm, drum_prof, mat_idx=MAT_PA66_BLACK, nseg=56, closed=True)
    # Deep dark acoustic cavity visible inside rear bayonet bore (matches 01_ref_rear!)
    add_lcyl(bm, (0, 0, z_in + 0.002), (0, 0, z_in + 0.022), r_in - 0.0045, r_in - 0.0045, MAT_CAVITY, nseg=28)

    # 12 radial molded stiffening ribs wrapping front & rear domed shoulders of diaphragm drum!
    for k in range(12):
        ang = TAU * k / 12.0
        ca, sa = math.cos(ang), math.sin(ang)
        # Rear face rib + axial outer skirt rib + front face rib
        for rz_c, hz_r, rr_c, hr_r in (
            (z_dr0 + 0.010, 0.009, r_dr * 0.78, r_dr * 0.22),
            (z_dr1 - 0.010, 0.009, r_dr * 0.78, r_dr * 0.22),
            (z_dr_m - 0.019, 0.009, r_dr + 0.0014, 0.0024),
            (z_dr_m + 0.019, 0.009, r_dr + 0.0014, 0.0024),
        ):
            add_lbox(
                bm, rr_c * ca, rr_c * sa, rz_c,
                hr_r, 0.0018, hz_r, r=0.0007, mat_idx=MAT_PA66_BLACK, cuts=1,
                x_dir=(ca, sa, 0), z_dir=(0, 0, 1),
            )

    # Gleaming Brushed Stainless Steel Center Clamping Band + Worm-Screw Tensioner Boss (matches all 7 views!)
    add_llathe(
        bm,
        [
            (r_dr + 0.0002, z_dr_m - 0.0068),
            (r_dr + 0.0028, z_dr_m - 0.0068),
            (r_dr + 0.0028, z_dr_m + 0.0068),
            (r_dr + 0.0002, z_dr_m + 0.0068),
        ],
        mat_idx=MAT_STAINLESS, nseg=56, closed=True,
    )
    # Clamp tensioner screw block at 1:30 o'clock (+42 deg)
    ang_cl = math.radians(42.0)
    ca_c, sa_c = math.cos(ang_cl), math.sin(ang_cl)
    add_lbox(
        bm, (r_dr + 0.0065) * ca_c, (r_dr + 0.0065) * sa_c, z_dr_m,
        0.0055, 0.0075, 0.0065, r=0.0015, mat_idx=MAT_STAINLESS, cuts=2,
        x_dir=(ca_c, sa_c, 0), z_dir=(0, 0, 1),
    )
    # Screw stud sticking tangentially
    tx, ty = -sa_c, ca_c
    p_sc0 = ((r_dr + 0.0075) * ca_c - tx * 0.009, (r_dr + 0.0075) * sa_c - ty * 0.009, z_dr_m)
    p_sc1 = ((r_dr + 0.0075) * ca_c + tx * 0.011, (r_dr + 0.0075) * sa_c + ty * 0.011, z_dr_m)
    add_lcyl(bm, p_sc0, p_sc1, 0.0028, 0.0028, MAT_STAINLESS, nseg=12)

    # -------------------------------------------------------------------------
    # 2. SIDE VACUUM DIAPHRAGM ACTUATOR POD + BRASS BARB + PIERBURG COV + HOSE
    # -------------------------------------------------------------------------
    px, py, pz, pr = P["pod_x"], P["pod_y"], P["pod_z"], P["pod_r"]
    # Mounting neck joining pod cleanly to drum side wall
    add_lcyl(bm, (r_dr - 0.006, py, pz), (px - 0.008, py, pz), 0.0115, 0.0125, MAT_PA66_BLACK, nseg=20)
    # Hemispherical stepped matte-black vacuum actuator pot (facing +X outboard)
    pod_prof = [
        (0.001,  -0.010),
        (pr * 0.85, -0.010),
        (pr,     -0.004),
        (pr + 0.0022, -0.001), # Crimped diaphragm seam bead
        (pr + 0.0022,  0.002),
        (pr,      0.004),
        (pr * 0.86, 0.011),
        (pr * 0.50, 0.0155),
        (0.001,   0.0165),
    ]
    add_llathe(bm, pod_prof, center=(px, py, pz), axis=(1, 0, 0), mat_idx=MAT_PA66_BLACK, nseg=32, closed=True)
    # Brass vacuum nipple barb pointing forward (+Z) out of actuator pod!
    add_lcyl(bm, (px + 0.004, py, pz + pr - 0.003), (px + 0.004, py, pz + pr + 0.012), 0.0038, 0.0032, MAT_BRASS, nseg=14)
    add_lcyl(bm, (px + 0.004, py, pz + pr + 0.002), (px + 0.004, py, pz + pr + 0.006), 0.0052, 0.0052, MAT_BRASS, nseg=6)

    # Pierburg 3-Way Electric Change-Over Valve (COV, 7PP.906.270) mounted on lower bracket beneath drum & pod!
    cx, cy, cz = P["cov_x"], P["cov_y"], P["cov_z"]
    # Molded support bracket strut connecting COV cleanly to underside of drum & pod (ZERO floating!)
    add_lbox(bm, cx - 0.012, 0.5 * (cy + py) - 0.004, cz, 0.014, 0.024, 0.006, r=0.002, mat_idx=MAT_PA66_BLACK, cuts=2)
    # Brushed stainless Pierburg cylindrical solenoid barrel
    add_lcyl(bm, (cx, cy, cz - 0.014), (cx, cy, cz + 0.014), 0.0118, 0.0118, MAT_STAINLESS, nseg=24)
    # Black PA66 solenoid upper port cap + rearward 2-pin electrical connector housing (matches 01_ref_rear & 03_ref_left!)
    add_lbox(bm, cx, cy - 0.002, cz - 0.022, 0.011, 0.011, 0.016, r=0.0025, mat_idx=MAT_PA66_BLACK, cuts=2)
    add_lbox(bm, cx, cy - 0.002, cz - 0.036, 0.0082, 0.0062, 0.004, r=0.001, mat_idx=MAT_CAVITY, cuts=1)
    # Twin electrical pins inside 2-pin socket
    for dx_p in (-0.0028, 0.0028):
        add_lcyl(bm, (cx + dx_p, cy - 0.002, cz - 0.037), (cx + dx_p, cy - 0.002, cz - 0.032), 0.0009, 0.0009, MAT_STAINLESS, nseg=8)
    # Forward vacuum port stub + stainless pinch clip on COV
    add_lcyl(bm, (cx, cy, cz + 0.012), (cx, cy, cz + 0.024), 0.0052, 0.0044, MAT_PA66_BLACK, nseg=14)
    add_lcyl(bm, (cx, cy, cz + 0.018), (cx, cy, cz + 0.024), 0.0058, 0.0058, MAT_STAINLESS, nseg=14)

    # Graceful Curved Braided Black Rubber Vacuum Hose connecting Actuator Brass Barb -> COV Forward Port!
    hose_pts = [
        lv(px + 0.004, py,        pz + pr + 0.008),
        lv(px + 0.006, py - 0.004, pz + pr + 0.032),
        lv(px + 0.004, py - 0.026, pz + pr + 0.044),
        lv(cx + 0.002, cy - 0.004, cz + 0.044),
        lv(cx,         cy,         cz + 0.022),
    ]
    add_tube_c(bm, hose_pts, 0.0042, mat_idx=MAT_EPDM_RUBBER, spline=True, nseg=14)

    # -------------------------------------------------------------------------
    # 3. 6-WAVE CORRUGATED BLACK EPDM ACOUSTIC BELLOWS + TWIN STAINLESS CLAMPS
    # -------------------------------------------------------------------------
    zb0, zb1 = P["z_bel_rear"], P["z_bel_front"]
    rbi, rbo = P["r_bel_in"], P["r_bel_out"]
    bel_prof = [(rbi - 0.002, zb0), (rbo - 0.002, zb0), (rbo - 0.002, zb0 + 0.008)]
    n_waves = 5
    z_w0, z_w1 = zb0 + 0.009, zb1 - 0.009
    steps = n_waves * 8
    for i in range(steps + 1):
        u = i / steps
        s = 0.5 * (1.0 - math.cos(TAU * n_waves * u))
        bel_prof.append((rbi + (rbo - rbi) * (s ** 0.78), z_w0 + (z_w1 - z_w0) * u))
    bel_prof += [(rbo - 0.002, zb1 - 0.008), (rbo - 0.002, zb1), (rbi - 0.002, zb1)]
    add_llathe(bm, bel_prof, mat_idx=MAT_EPDM_RUBBER, nseg=40, closed=True)

    # Twin brushed stainless band clamps locking front & rear ends of corrugated bellows
    for zc_b in (zb0 + 0.004, zb1 - 0.004):
        add_llathe(
            bm,
            [(rbo - 0.0022, zc_b - 0.0036), (rbo + 0.0008, zc_b - 0.0036), (rbo + 0.0008, zc_b + 0.0036), (rbo - 0.0022, zc_b + 0.0036)],
            mat_idx=MAT_STAINLESS, nseg=40, closed=True,
        )

    # -------------------------------------------------------------------------
    # 4. CURVED RIGID BLACK PA66 ACOUSTIC RESONANCE TUBE + UNDERSIDE C-CLIP
    # -------------------------------------------------------------------------
    yt = P["y_grom"]
    zt0 = zb1 - 0.004
    zt1 = P["z_grom_mid"]
    L_t = zt1 - zt0
    tube_pts = [
        lv(0.0, 0.0,       zt0),
        lv(0.0, -0.002,    zt0 + L_t * 0.25),
        lv(0.0, yt * 0.34, zt0 + L_t * 0.55),
        lv(0.0, yt * 0.80, zt0 + L_t * 0.82),
        lv(0.0, yt,        zt1),
    ]
    add_tube_c(bm, tube_pts, P["r_tube"], mat_idx=MAT_PA66_BLACK, spline=True, nseg=32)

    # Molded underside C-clip harness/chassis retention bracket at mid-tube (signature detail in 03_ref_left / 04_ref_right!)
    zc_clip = zt0 + L_t * 0.46
    yc_clip = yt * 0.24
    # Collar & vertical stem
    add_lcyl(bm, (0.0, yc_clip, zc_clip - 0.007), (0.0, yc_clip, zc_clip + 0.007), P["r_tube"] + 0.0032, P["r_tube"] + 0.0032, MAT_PA66_BLACK, nseg=24)
    add_lbox(bm, 0.0, yc_clip - P["r_tube"] - 0.008, zc_clip, 0.0065, 0.009, 0.0065, r=0.0018, mat_idx=MAT_PA66_BLACK, cuts=1)
    # Open C-clip prongs opening downward
    cy_c = yc_clip - P["r_tube"] - 0.022
    for k in range(11):
        a0 = math.radians(-45 + k * 27.0)
        a1 = math.radians(-45 + (k + 1) * 27.0)
        rc = 0.0110
        p0 = (0.0, cy_c + rc * math.sin(a0), zc_clip + rc * math.cos(a0))
        p1 = (0.0, cy_c + rc * math.sin(a1), zc_clip + rc * math.cos(a1))
        add_lcyl(bm, p0, p1, 0.0032, 0.0032, MAT_PA66_BLACK, nseg=8)

    # -------------------------------------------------------------------------
    # 5. MOLDED OVAL BLACK EPDM REAR FIREWALL BULKHEAD PASS-THROUGH GROMMET
    #    (Built on canonical 7-view model; in Car-Space upward routing, the real horizontal
    #    BIW deck grommets sit on the 90-deg vertical riser directly at Y=0.738..0.784!)
    # -------------------------------------------------------------------------
    if include_end_grommet:
        zg = P["z_grom_mid"]
        zgf = P["z_grom_front"]
        grx, gry = P["grom_rx"], P["grom_ry"]
        # Dual-lip oval bulkhead sealing flange (rear flange + stepped groove + front flange)
        add_oval_flange(bm, 0.0, yt, zg - 0.012, zg - 0.003, grx * 0.94, gry * 0.94, P["r_tube"] - 0.001, P["r_tube"] - 0.001, MAT_EPDM_RUBBER, nseg=48)
        add_oval_flange(bm, 0.0, yt, zg - 0.004, zg + 0.003, grx * 0.78, gry * 0.78, P["r_tube"] - 0.001, P["r_tube"] - 0.001, MAT_EPDM_RUBBER, nseg=48)
        add_oval_flange(bm, 0.0, yt, zg + 0.002, zg + 0.011, grx,        gry,        P["r_tube"] - 0.001, P["r_tube"] - 0.001, MAT_EPDM_RUBBER, nseg=48)
        # Forward circular acoustic outlet collar & deep hollow resonance bore (matches 02_ref_front & 00_ref_hero!)
        add_llathe(
            bm,
            [
                (P["r_tube"] - 0.0035, zg - 0.006),
                (P["r_tube"] + 0.0045, zg - 0.006),
                (P["r_tube"] + 0.0045, zgf - 0.003),
                (P["r_tube"] + 0.0020, zgf),
                (P["r_tube"] - 0.0035, zgf),
            ],
            center=(0.0, yt, 0.0), axis=(0, 0, 1), mat_idx=MAT_EPDM_RUBBER, nseg=40, closed=True,
        )
        add_lcyl(bm, (0.0, yt, zg - 0.006), (0.0, yt, zgf - 0.002), P["r_tube"] - 0.0038, P["r_tube"] - 0.0038, MAT_CAVITY, nseg=28)

    # Finalize mesh with box-projected UVs & weighted normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Intake_Sound_Symposer")
    bm.to_mesh(me)
    bm.free()

    bm_uv = bmesh.new()
    bm_uv.from_mesh(me)
    uv_layer = bm_uv.loops.layers.uv.verify()
    scale = 7.0
    for f in bm_uv.faces:
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.y * scale, co.z * scale) if ax == 0 else ((co.x * scale, co.z * scale) if ax == 1 else (co.x * scale, co.y * scale))
    bm_uv.to_mesh(me)
    bm_uv.free()

    obj = bpy.data.objects.new("Intake_Sound_Symposer", me)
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


def _add_corrugated_pa12_hose(bm, ctrl_pts_bl, r_core: float, r_rib: float, rib_spacing: float = 0.0085, mat_idx: int = MAT_EPDM_RUBBER):
    """Build a realistic Porsche OEM corrugated PA12 acoustic flex tube (matching real Sound Symposer photo!)
    with smooth base core tube + dense raised circumferential corrugation ribs along the spline."""
    path = add_tube_c(bm, ctrl_pts_bl, r_core, mat_idx=mat_idx, spline=True, nseg=24)
    # Sample ribs at uniform arc-length intervals along path
    acc = 0.0
    next_d = rib_spacing * 0.8
    total_len = sum((path[i + 1] - path[i]).length for i in range(len(path) - 1))
    for i in range(len(path) - 1):
        seg_v = path[i + 1] - path[i]
        seg_l = seg_v.length
        if seg_l < 1e-6:
            continue
        t_dir = seg_v / seg_l
        while next_d <= acc + seg_l and next_d < total_len - rib_spacing * 0.8:
            u = (next_d - acc) / seg_l
            p = path[i] + seg_v * u
            add_cyl(bm, p - t_dir * 0.0020, p + t_dir * 0.0020, r_rib, r_rib, mat_idx=mat_idx, nseg=20)
            next_d += rib_spacing
        acc += seg_l
    return path


def build_car_real_991_symposer(mats):
    """Build the authentic 2012/2013 Porsche 991.1 Carrera S Sound Symposer directly in 1:1 Car Space,
    grounded directly in the real Porsche 991.1 cutaway/workbench photo + OEM conical snap-clip diaphragm photo:
      1. T-tap off Car-Left (+X) flank of corrugated EPDM accordion boot between Airbox & Throttle Body (`Z=-1.745`)
      2. Rear corrugated PA12 flex tube sweeping outboard (+X) between Airbox & Intake_Manifold_Left
      3. Conical Snap-Clip PA66 Diaphragm Chamber (8 radial snap-lock tabs + molded mounting foot) +
         Side Vacuum Membrane Actuator Pod + Pierburg 3-Way COV Solenoid (`7PP.906.270`) + braided vacuum hose
      4. Long forward corrugated PA12 acoustic conduction tube + snap-on clip collars running along the
         outboard left shoulder of Intake_Manifold_Left (`X=+0.285, Y=0.708 -> 0.692`)
      5. Smooth 90-deg upward elbow -> dual horizontal EPDM sealing grommets -> vertical pass-through through
         REAL Ø54mm BIW horizontal deck hole (`X=+0.270, Y=0.750..0.770, Z=-1.295`) -> UPWARD-FACING (+Y)
         louvered cabin acoustic outlet nozzle at rear-window lower edge (`Y=0.954`)!
    """
    bm = bmesh.new()

    def bl(x, y, z):
        return Vector((float(x), -float(z), float(y)))

    bx, by, bz = P["boot_tap_car"]
    hx, hy_deck, hz = P["biw_deck_hole_car"]
    y_out = P["cabin_outlet_y"]

    # Diaphragm Chamber center in wide-open left intake corridor (55-84mm clear in every direction!)
    dx, dy, dz_rear, dz_front = 0.284, 0.708, -1.648, -1.568
    dz_mid = 0.5 * (dz_rear + dz_front)

    # -------------------------------------------------------------------------
    # 1. REAR INTAKE TAP (CORRUGATED ACCORDION BOOT -> OUTBOARD CORRUGATED HOSE -> DIAPHRAGM)
    # -------------------------------------------------------------------------
    rear_pts = [
        bl(bx,    by,    bz),       # Plugged into Car-Left (+X) boot T-tap collar
        bl(0.130, 0.706, -1.724),   # Passes cleanly through 34mm-clear slot between Airbox & Manifold Left
        bl(0.235, 0.710, -1.722),   # Sweeps outboard past rear corner of Intake_Manifold_Left
        bl(dx,    dy,    -1.692),   # Turns forward (+Z) cleanly along driver's side
        bl(dx,    dy,    dz_rear),  # Enters straight into conical diaphragm chamber rear neck
    ]
    rear_path = _add_corrugated_pa12_hose(bm, rear_pts, r_core=0.0128, r_rib=0.0156, rib_spacing=0.0072, mat_idx=MAT_EPDM_RUBBER)
    # Stainless band clamp at boot tap + molded PA66 inline valve barrel & quick-clip collar (exact match to 02_bell_hoses_closeup!)
    add_cyl(bm, bl(bx, by, bz), bl(bx + 0.014, by + 0.003, bz + 0.004), 0.0165, 0.0165, mat_idx=MAT_STAINLESS, nseg=24)
    # Smooth cylindrical PA66 inline butterfly-valve sleeve directly behind conical diaphragm bell (`02_bell_hoses_closeup` & `09_actuator_tap_macro`!)
    add_cyl(bm, bl(dx, dy, dz_rear - 0.038), bl(dx, dy, dz_rear + 0.004), 0.0185, 0.0185, mat_idx=MAT_PA66_BLACK, nseg=28)
    add_cyl(bm, bl(dx, dy, dz_rear - 0.038), bl(dx, dy, dz_rear - 0.031), 0.0210, 0.0210, mat_idx=MAT_PA66_BLACK, nseg=28)

    # -------------------------------------------------------------------------
    # 2. CONICAL 8-TAB SNAP-LOCK DIAPHRAGM BELL + TOP-MOUNTED VACUUM ACTUATOR POD
    #    + PIERBURG 3-WAY COV (7PP.906.270) — rebuilt directly from 9 real 991.1 airbox OEM photos!
    # -------------------------------------------------------------------------
    r_d = 0.0355
    diaph_prof = [
        (0.0155, 0.000),
        (0.0185, 0.010),
        (r_d * 0.96, 0.016),
        (r_d + 0.0052, 0.018),  # Wide flanged 8-slot snap-lock locking collar (`02_bell_hoses_closeup`!)
        (r_d + 0.0052, 0.035),
        (r_d * 0.98, 0.037),
        (r_d * 0.90, 0.052),    # Smooth conical-domed acoustic diaphragm bell
        (r_d * 0.66, 0.066),
        (0.0172,     0.076),
        (0.0155,     0.082),
    ]
    add_lathe_c(bm, diaph_prof, bl(dx, dy, dz_rear), Vector((0.0, -1.0, 0.0)), mat_idx=MAT_PA66_BLACK, nseg=40, closed=True)

    # 8 Slotted Radial Snap-Lock U-Clips around wide diaphragm collar (`02_bell_hoses_closeup` & `05_bell_actuator_right`!)
    for k in range(8):
        ang = TAU * k / 8.0
        ca, sa = math.cos(ang), math.sin(ang)
        p_tab = bl(dx + (r_d + 0.0058) * ca, dy + (r_d + 0.0058) * sa, dz_rear + 0.0265)
        m_tab = Matrix.Translation(p_tab) @ Matrix.Rotation(ang, 4, "Y")
        add_rbox(bm, 0.0032, 0.0085, 0.0058, 0.0010, m_tab, mat_idx=MAT_PA66_BLACK, cuts=1)
        # Subtle dark slot relief window inside each snap clip
        p_sl = bl(dx + (r_d + 0.0072) * ca, dy + (r_d + 0.0072) * sa, dz_rear + 0.0265)
        m_sl = Matrix.Translation(p_sl) @ Matrix.Rotation(ang, 4, "Y")
        add_rbox(bm, 0.0012, 0.0042, 0.0026, 0.0003, m_sl, mat_idx=MAT_CAVITY, cuts=1)

    # Molded flat T-foot mounting bracket on lower-outboard flank of conical bell (`02_bell_hoses_closeup`!)
    add_rbox(bm, 0.015, 0.014, 0.007, 0.002, Matrix.Translation(bl(dx + 0.022, dy - 0.023, dz_rear + 0.050)), mat_idx=MAT_PA66_BLACK, cuts=1)

    # TOP-MOUNTED Flat-Topped Cylindrical PA66 Vacuum Diaphragm Actuator Pod sitting right ON TOP (+Y)
    # of the inline valve barrel directly behind the conical bell (`02_bell_hoses_closeup`, `05`, `09_actuator_tap_macro`!)
    px, py, pz, pr = dx, dy + 0.028, dz_rear - 0.018, 0.0180
    add_cyl(bm, bl(dx, dy + 0.012, pz), bl(px, py - 0.004, pz), 0.0095, 0.0105, mat_idx=MAT_PA66_BLACK, nseg=20)
    pod_prof = [
        (0.001, -0.006), (pr * 0.88, -0.006), (pr, -0.002),
        (pr + 0.0022, 0.001), (pr + 0.0022, 0.004), (pr, 0.006),
        (pr * 0.86, 0.012), (0.001, 0.013),
    ]
    add_lathe_c(bm, pod_prof, bl(px, py, pz), Vector((0.0, 0.0, 1.0)), mat_idx=MAT_PA66_BLACK, nseg=28, closed=True)
    # Molded matte-black 90-deg vacuum elbow nipple on top of pod (NO fake brass hex fitting!)
    add_cyl(bm, bl(px, py + 0.011, pz), bl(px, py + 0.019, pz), 0.0038, 0.0034, mat_idx=MAT_PA66_BLACK, nseg=12)
    add_cyl(bm, bl(px, py + 0.017, pz), bl(px + 0.012, py + 0.017, pz - 0.004), 0.0032, 0.0028, mat_idx=MAT_PA66_BLACK, nseg=12)

    # Pierburg 3-Way COV Solenoid (`7PP.906.270`) tucked cleanly outboard-below valve body + slim black EPDM vacuum line!
    cx, cy, cz = dx + 0.042, dy - 0.036, dz_rear - 0.010
    add_rbox(bm, 0.012, 0.005, 0.015, 0.002, Matrix.Translation(bl(dx + 0.026, dy - 0.018, cz)), mat_idx=MAT_PA66_BLACK, cuts=1)
    add_cyl(bm, bl(cx, cy, cz - 0.012), bl(cx, cy, cz + 0.012), 0.0095, 0.0095, mat_idx=MAT_STAINLESS, nseg=20)
    add_rbox(bm, 0.008, 0.012, 0.008, 0.002, Matrix.Translation(bl(cx, cy, cz - 0.018)), mat_idx=MAT_PA66_BLACK, cuts=1)
    add_tube_c(
        bm,
        [bl(px + 0.010, py + 0.017, pz - 0.004), bl(px + 0.036, py + 0.012, pz - 0.012), bl(cx + 0.004, cy + 0.010, cz + 0.022), bl(cx, cy, cz + 0.011)],
        0.0030, mat_idx=MAT_EPDM_RUBBER, spline=True, nseg=12,
    )

    # -------------------------------------------------------------------------
    # 3. FORWARD CORRUGATED PA12 ACOUSTIC CONDUCTION TUBE + TWIN CLIP COLLARS
    #    (Sweeps forward along left shoulder of Intake_Manifold_Left -> BIW deck hole at Z=-1.485!)
    # -------------------------------------------------------------------------
    fwd_pts = [
        bl(dx,    dy,    dz_front + 0.002),  # Exits front of conical diaphragm bell (-1.566)
        bl(0.276, 0.708, -1.528),            # Runs cleanly along left shoulder of Intake_Manifold_Left
        bl(hx,    0.710, -1.500),            # Approaches vertical BIW deck hole cleanly at Z=-1.485
    ]
    _add_corrugated_pa12_hose(bm, fwd_pts, r_core=0.0132, r_rib=0.0160, rib_spacing=0.0072, mat_idx=MAT_EPDM_RUBBER)
    # Molded PA66 quick-clip retention collars along forward corrugated tube (`02_bell_hoses_closeup`!)
    add_cyl(bm, bl(dx, dy, -1.554), bl(dx, dy, -1.540), 0.0192, 0.0192, mat_idx=MAT_PA66_BLACK, nseg=24)

    # -------------------------------------------------------------------------
    # 4. 90-DEG UPWARD ELBOW -> LOWER BIW DECK PASS-THROUGH -> FLUSH SNAP-IN
    #    OPEN-MOUTH ACOUSTIC OUTLET COLLAR AT BIW POCKET (X=+0.265, Y=0.856..0.870, Z=-1.485)
    #    EXACT 1:1 MATCH TO REAL CLOSE-UP PHOTO: thin-walled deep hollow circular PA66 mouth
    #    (ID=36mm, OD=42mm, 55mm deep pitch-black hollow throat!) + 3 slotted cantilever snap tabs!
    # -------------------------------------------------------------------------
    r_up = 0.0170  # Ø34mm OD -> 9mm radial clearance inside lower Ø52mm & 6mm inside upper Ø46mm BIW hole!
    # Stop solid elbow tube 52mm BELOW the mouth so the upper 55mm is a TRUE DEEP HOLLOW BORE!
    up_pts = [
        bl(hx, 0.710, -1.500),
        bl(hx, 0.722, -1.488),
        bl(hx, 0.760, hz),
        bl(hx, y_out - 0.048, hz),
    ]
    add_tube_c(bm, up_pts, r_up, mat_idx=MAT_PA66_BLACK, spline=True, nseg=32)

    # Engine-side horizontal EPDM sealing grommet cleanly below lower BIW deck (Y=0.752..0.760, 3mm clear of 0.764!)
    add_lathe_c(
        bm,
        [(r_up - 0.001, 0.000), (0.0320, 0.000), (0.0345, 0.004), (0.0345, 0.008), (r_up - 0.001, 0.008)],
        bl(hx, 0.752, hz), Vector((0.0, 0.0, 1.0)), mat_idx=MAT_EPDM_RUBBER, nseg=36, closed=True,
    )
    # Intermediate EPDM retaining collar cleanly between lower BIW deck (0.784) & upper pocket plate (0.844)
    add_lathe_c(
        bm,
        [(r_up - 0.001, 0.000), (0.0300, 0.000), (0.0300, 0.006), (0.0225, 0.009), (r_up - 0.001, 0.009)],
        bl(hx, 0.789, hz), Vector((0.0, 0.0, 1.0)), mat_idx=MAT_EPDM_RUBBER, nseg=36, closed=True,
    )

    # TRUE DEEP HOLLOW SNAP-IN PA66 OPEN-MOUTH COLLAR (matches Real Photo 2!)
    # Outer sleeve rises cleanly through upper BIW Ø46mm hole (r_out=0.0170 -> 0.0212 above Y=0.856 -> +2mm clear of 0.854!)
    # Deep hollow inner wall drops 55mm straight down to Y=0.809 so looking down shows a REAL deep dark bore!
    add_lathe_c(
        bm,
        [
            (0.0138, -0.050),
            (0.0170, -0.050),
            (0.0170, -0.002),
            (0.0212, -0.001),       # Snug flange lip sitting +2mm proud of BIW shelf deck (0.854)
            (0.0212,  0.013),       # Thin 2.4mm sharp PA66 cylindrical mouth wall protruding ~13mm upward!
            (0.0188,  0.013),
            (0.0188, -0.002),       # Stepped internal throat shoulder (visible in Real Photo 2!)
            (0.0148, -0.008),
            (0.0138, -0.050),
        ],
        bl(hx, y_out, hz), Vector((0.0, 0.0, 1.0)), mat_idx=MAT_PA66_BLACK, nseg=44, closed=True,
    )
    # Pitch-black deep interior acoustic throat sleeve & deep bottom plug (50mm down -> real dark abyss!)
    add_lathe_c(
        bm,
        [
            (0.0010, -0.049),
            (0.0144, -0.049),
            (0.0146, -0.009),
            (0.0138, -0.009),
            (0.0136, -0.047),
            (0.0010, -0.047),
        ],
        bl(hx, y_out, hz), Vector((0.0, 0.0, 1.0)), mat_idx=MAT_CAVITY, nseg=32, closed=True,
    )
    # 3 Slotted Cantilever Snap-Fit Locking Tabs around perimeter of open mouth (exact match to Real Photo 2!)
    for k in range(3):
        ang = math.radians(35.0 + k * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        # Raised cantilever clip finger + outward rectangular latching barb flanked by narrow dark vertical slots
        p_clip = bl(hx + 0.0222 * ca, y_out + 0.0060, hz + 0.0222 * sa)
        m_clip = Matrix.Translation(p_clip) @ Matrix.Rotation(-ang, 4, "Z")
        add_rbox(bm, 0.0022, 0.0038, 0.0062, 0.0006, m_clip, mat_idx=MAT_PA66_BLACK, cuts=1)
        # Flanking dark slot relief grooves on either side of each snap clip
        for s_off in (-0.0052, +0.0052):
            ang_s = ang + s_off / 0.0212
            ps = bl(hx + 0.0205 * math.cos(ang_s), y_out + 0.0065, hz + 0.0205 * math.sin(ang_s))
            ms = Matrix.Translation(ps) @ Matrix.Rotation(-ang_s, 4, "Z")
            add_rbox(bm, 0.0014, 0.0009, 0.0066, 0.0002, ms, mat_idx=MAT_CAVITY, cuts=1)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    scale = 7.0
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.y * scale, co.z * scale) if ax == 0 else ((co.x * scale, co.z * scale) if ax == 1 else (co.x * scale, co.y * scale))
    me = bpy.data.meshes.new("Intake_Sound_Symposer")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Intake_Sound_Symposer", me)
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


def build_all(include_car_feeder: bool = False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_materials()
    if include_car_feeder:
        obj = build_car_real_991_symposer(mats)
        return [obj], mats
    obj = build_sound_symposer(mats, include_end_grommet=True)
    return [obj], mats


def transform_to_car_space(objs):
    """Identity when `build_all(include_car_feeder=True)` already placed the mesh in Car Space."""
    pass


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
    objs, _ = build_all(include_car_feeder=True)
    transform_to_car_space(objs)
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
    print(f"EXPORTED_SYMPOSER_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "r1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    objs, mats = build_all()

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
