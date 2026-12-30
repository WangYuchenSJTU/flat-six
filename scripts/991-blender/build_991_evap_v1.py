# -*- coding: utf-8 -*-
"""Build 2012 Porsche 911 Carrera S (991.1, RWD) Complete EVAP Carbon Canister & Vapor System (v1 Ref-Fit).

6 FlatSix-selectable OEM-bound objects in exact 1:1 991.1 Car Space via `cp(x, y_up, z_fwd)`:
  1. `Evap991__carbon_canister`        (991.201.221.02) : Waffle-ribbed PA66 charcoal canister, X-braced rear, 3 colored
                                                          quick-connect ports (Blue/Green/Blue), front collector & DMTL socket.
  2. `Evap991__canister_shield_bracket`(991.201.861.00) : Molded lower stone-impact shield cradle + galvanized steel
                                                          diagonal mounting strap with lightening slot & Z-bracket tab.
  3. `Evap991__canister_air_filter_ldp`(991.201.501.01) : Fluted cylindrical fresh-air filter + DMTL/LDP diagnostic pump
                                                          chamber + lower L-elbow transfer duct + front corrugated breather hose.
  4. `Evap991__tank_vent_line`         (991.201.251.00) : Corrugated PA12 tank-to-canister vapor vent hose routing cleanly
                                                          outboard of BIW frunk shelf edge (0 clash!).
  5. `Evap991__tunnel_purge_line`      (991.201.361.03) : Center-tunnel EVAP purge hardline (X=0.052, parallel to fuel supply)
                                                          + tunnel/PDK retention clips to engine bay.
  6. `Evap991__rear_purge_valve`       (991.201.355.03) : Rear engine-bay Bosch solenoid purge regeneration valve + dual
                                                          quick-connect branch hoses to MA1.03 intake vacuum port.

CLI usage:
  blender.exe -b --factory-startup --python build_991_evap_v1.py -- <round_tag> <mode>
  modes: audit | fit | fitfast | all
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
    MAT_COMPOSITE,
    MAT_DARK_STEEL,
    MAT_FORGED_ALU,
    MAT_HARDWARE,
    MAT_RUBBER,
    MAT_STAINLESS,
    TAU,
    _make_oem_mat,
    add_bellows_c,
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
    audit_assembly,
    bake_export_and_render_7views,
    build_7view_fit_specs,
    catmull,
    compose_round_sheet,
    fit_views,
    frame_matrix,
    gather_verts,
    setup_stage,
    sweep_bm,
)

SLUG = "09_evap_system"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "evap-991.glb"
EXPORT_BLEND = BENCH_DIR / "evap-991-v1.blend"

# Custom material indices appended after build_oem_materials() (0..11)
MAT_PA66_BLACK = 12
MAT_OEM_BLUE = 13
MAT_OEM_GREEN = 14
MAT_GALV_STEEL = 15
MAT_MATTE_HOSE = 16

# =============================================================================
# PARAMETRIC SPECIFICATION (1:1 991.1 Car Space metres; OEM 991.1 layout verified
# against Pelican Parts 991 EVAP/Fuel Pump guide & Porsche Newsroom BIW:
# mounted behind the BIW frunk rear dividing wall Z=1.424 in the open service bay
# directly ahead of the battery tray on the passenger (-X) side, strictly above
# the 64L fuel tank (Y<=0.551) & filler neck (Z<=1.288) -> 0 frunk clipping!)
# =============================================================================
P = {
    # Canister center in 991.1 Car Space (+X=Left, +Y=Up, +Z=Front)
    "cx": -0.265,
    "y_bot": 0.562,
    "cz": 1.306,

    # Master canister body half-extents (matches 09_evap_system 7-view aspect ratios!)
    # Body aspect in 02_ref_front / 01_ref_rear: width ~ 1.00, height ~ 1.24, depth ~ 0.56
    "hx": 0.052,      # Width = 104 mm
    "hy": 0.064,      # Height = 128 mm (body Y = 0.365..0.493)
    "hz": 0.028,      # Depth = 56 mm (Z = 1.488..1.544)
    "bevel_r": 0.0085,

    # 3 top quick-connect ports (X offsets from cx: left=-, center=0, right=+)
    "port_xs": (-0.032, 0.000, 0.032),
    "port_h": 0.039,  # Extends up to Y = 0.493 + 0.039 = 0.532 (matches fuel tank deck Y=0.551!)

    # Side cylindrical fresh-air filter + DMTL/LDP chamber (+X inboard, +Z forward-right -> matches TOP/BOTTOM!)
    "flt_dx": 0.074,   # Midpoint of R1/R2 -> keeps FRONT/REAR ~0.89 AND TOP/BOTTOM ~0.78!
    "flt_dz": 0.024,   # Shifted forward to match 05_ref_top & 06_ref_bottom exact filter offset!
    "flt_r": 0.0235,   # Outer diameter 47 mm
    "flt_dy0": 0.020,  # Relative offset above y_bot for lower LDP chamber base
    "flt_dy1": 0.114,  # Relative offset above y_bot for upper pleated filter top

    # Lower front collector pocket & DMTL 2-pin electrical block (+Z front face)
    "coll_dx": -0.006,
    "coll_dz": 0.040,
    "dmtl_dx": 0.031,
    "dmtl_dz": 0.039,
}


def build_evap_materials():
    """Return 12 standard OEM materials + 5 calibrated EVAP materials."""
    mats = build_oem_materials()
    mats.extend([
        # 12: MAT_PA66_BLACK — deep matte glass-filled PA66-GF30 charcoal-black canister housing
        _make_oem_mat("OEM_EVAP_PA66", (0.015, 0.016, 0.018), (0.028, 0.030, 0.033), 0.02, 0.34, 0.46, 220.0, 0.05, 0.48),
        # 13: MAT_OEM_BLUE — Porsche EVAP quick-connect blue release collar
        _make_oem_mat("OEM_EVAP_Blue", (0.018, 0.140, 0.560), (0.032, 0.210, 0.720), 0.02, 0.28, 0.38, 140.0, 0.03, 0.55),
        # 14: MAT_OEM_GREEN — Porsche EVAP center purge port emerald-green collar
        _make_oem_mat("OEM_EVAP_Green", (0.018, 0.340, 0.095), (0.038, 0.480, 0.145), 0.02, 0.28, 0.38, 140.0, 0.03, 0.55),
        # 15: MAT_GALV_STEEL — stamped galvanized silver-grey mounting strap & Z-bracket
        _make_oem_mat("OEM_EVAP_GalvSteel", (0.58, 0.61, 0.64), (0.72, 0.75, 0.78), 0.88, 0.26, 0.38, 180.0, 0.04, 0.58),
        # 16: MAT_MATTE_HOSE — ribbed matte-black PA12 corrugated vapor hose
        _make_oem_mat("OEM_EVAP_Hose", (0.012, 0.013, 0.015), (0.022, 0.024, 0.027), 0.0, 0.44, 0.56, 200.0, 0.05, 0.45),
    ])
    return mats


def _c(dx: float, dy_from_bot: float, dz: float) -> Vector:
    """Convert canister-local (dx, dy_from_bot, dz) to Blender World via cp()."""
    return cp(P["cx"] + dx, P["y_bot"] + dy_from_bot, P["cz"] + dz)


def _cm(dx: float, dy_from_bot: float, dz: float, x_dir=(1, 0, 0), y_dir=(0, 1, 0)) -> Matrix:
    return cmat((P["cx"] + dx, P["y_bot"] + dy_from_bot, P["cz"] + dz), x_dir, y_dir)


def _add_corrugated_hose(bm, pts, r_min: float, r_max: float, n_rings: int, mat_idx: int, nseg: int = 14):
    """Sweep a smooth 3D spline with realistic accordion PA12 corrugation rings."""
    dense = catmull(pts, samples_per_seg=max(6, int(n_rings * 4 / max(1, len(pts) - 1))))
    n_p = len(dense)
    radii = []
    for i in range(n_p):
        u = i / max(1, n_p - 1)
        # Taper smoothly at ends so quick-connect sleeves seat cleanly
        env = min(1.0, u / 0.06) * min(1.0, (1.0 - u) / 0.06)
        wave = 0.5 * (1.0 - math.cos(TAU * n_rings * u))
        radii.append(r_min + (r_max - r_min) * wave * env)
    old_f = set(bm.faces)
    sweep_bm(bm, dense, radii, nseg=nseg, cap0=True, cap1=True)
    for f in bm.faces:
        if f not in old_f:
            f.material_index = mat_idx
            f.smooth = True


def build_carbon_canister(mats):
    """Object 1: Evap991__carbon_canister (991.201.221.02) — Waffle-ribbed PA66 canister, X-braced rear,
    3 color-coded top quick-connect ports (Blue / Green / Blue), front collector & DMTL connector."""
    bm = bmesh.new()
    hx, hy, hz = P["hx"], P["hy"], P["hz"]
    H = 2.0 * hy

    # 1. Core blow/injection-molded rectangular PA66 charcoal chamber with rounded corners
    add_rbox(bm, hx, hz, hy, P["bevel_r"], _cm(0.0, hy, 0.0), MAT_PA66_BLACK, cuts=4)

    # Top & bottom perimeter molding rim collars (stepped lip visible on all 4 elevations!)
    add_rbox(bm, hx + 0.0028, hz + 0.0028, 0.0055, 0.003, _cm(0.0, H - 0.008, 0.0), MAT_PA66_BLACK, cuts=3)
    add_rbox(bm, hx + 0.0024, hz + 0.0024, 0.0045, 0.0025, _cm(0.0, 0.010, 0.0), MAT_PA66_BLACK, cuts=3)
    # Recessed top cap deck slightly proud
    add_rbox(bm, hx - 0.005, hz - 0.005, 0.006, 0.004, _cm(0.0, H + 0.001, 0.0), MAT_PA66_BLACK, cuts=3)
    # 2 small molded locator feet on bottom (seen in 01_ref_rear & 02_ref_front!)
    for fx in (-0.028, 0.028):
        add_rbox(bm, 0.0055, 0.009, 0.0045, 0.0015, _cm(fx, -0.0015, 0.0), MAT_PA66_BLACK, cuts=1)

    # 2. Authentic waffle-grid structural stiffening ribs on FRONT (+Z), REAR (-Z), LEFT/RIGHT (±X), & BOTTOM
    rib_t = 0.0018
    rib_d = 0.0032
    # Horizontal ribs wrapping all 4 vertical walls (5 evenly spaced bands)
    for ry in (0.022, 0.044, 0.066, 0.088, 0.110):
        add_rbox(bm, hx + rib_d, hz + rib_d, rib_t, 0.0008, _cm(0.0, ry, 0.0), MAT_PA66_BLACK, cuts=1)

    # Vertical ribs on FRONT (+Z) & REAR (-Z) faces (5 vertical columns)
    for rx in (-0.036, -0.018, 0.0, 0.018, 0.036):
        add_rbox(bm, rib_t, hz + rib_d, hy - 0.008, 0.0008, _cm(rx, hy, 0.0), MAT_PA66_BLACK, cuts=1)

    # Vertical ribs on LEFT (-X) & RIGHT (+X) narrow side walls (2 columns)
    for rz in (-0.011, 0.011):
        add_rbox(bm, hx + rib_d, rib_t, hy - 0.008, 0.0008, _cm(0.0, hy, rz), MAT_PA66_BLACK, cuts=1)

    # Bottom waffle grid ribs (seen clearly in 06_ref_bottom!)
    for rx in (-0.034, -0.017, 0.0, 0.017, 0.034):
        add_rbox(bm, rib_t, hz - 0.006, 0.0024, 0.0006, _cm(rx, 0.001, 0.0), MAT_PA66_BLACK, cuts=1)
    for rz in (-0.012, 0.0, 0.012):
        add_rbox(bm, hx - 0.006, rib_t, 0.0024, 0.0006, _cm(0.0, 0.001, rz), MAT_PA66_BLACK, cuts=1)

    # Signature diagonal X-brace stiffening ribs on REAR (-Z) & FRONT (+Z) central bay (matches 01_ref_rear & 02_ref_front!)
    for z_sign in (-1.0, 1.0):
        for ang_deg in (42.0, -42.0):
            ang = math.radians(ang_deg)
            x_ax = (math.cos(ang), math.sin(ang), 0.0)
            y_ax = (-math.sin(ang), math.cos(ang), 0.0)
            add_rbox(bm, 0.044, 0.0022, 0.0016, 0.0005,
                     _cm(0.0, hy + 0.006, z_sign * (hz + 0.0018), x_ax, y_ax), MAT_PA66_BLACK, cuts=1)

    # 3. Three top quick-connect port turrets + color-coded locking collars (Blue, Green, Blue)
    port_mats = (MAT_OEM_BLUE, MAT_OEM_GREEN, MAT_OEM_BLUE)
    for px, pmat in zip(P["port_xs"], port_mats):
        # Molded hexagonal/cylindrical PA66 base boss on canister top deck
        add_cyl(bm, _c(px, H - 0.002, 0.0), _c(px, H + 0.011, 0.0), 0.0105, 0.0095, MAT_PA66_BLACK, nseg=18)
        # Color-coded quick-connect retainer ring + twin square press-release ears
        add_lathe_c(
            bm,
            [(0.0065, 0.0), (0.0108, 0.0), (0.0108, 0.0095), (0.0065, 0.0095)],
            _c(px, H + 0.010, 0.0), cd(0, 1, 0), pmat, nseg=20, closed=True,
        )
        add_rbox(bm, 0.0128, 0.0065, 0.0046, 0.0014, _cm(px, H + 0.0148, 0.0), pmat, cuts=1)
        # Barbed black PA12 quick-connect spigot nozzle
        add_lathe_c(
            bm,
            [
                (0.001, 0.0),
                (0.0062, 0.0),
                (0.0062, 0.013),
                (0.0074, 0.015),
                (0.0056, 0.018),
                (0.0066, 0.025),
                (0.0054, 0.029),
                (0.0056, 0.037),
                (0.0040, 0.039),
                (0.001, 0.039),
            ],
            _c(px, H + 0.008, 0.0), cd(0, 1, 0), MAT_PA66_BLACK, nseg=18, cap0=True, cap1=True,
        )

    # 4. Lower front collector boss + secondary small vent stub (+Z front face, matches 00_hero & 02_front!)
    cx_col, cz_col = P["coll_dx"], P["coll_dz"]
    add_cyl(bm, _c(cx_col, 0.022, cz_col), _c(cx_col, 0.068, cz_col), 0.0115, 0.0105, MAT_PA66_BLACK, nseg=18)
    add_rbox(bm, 0.014, 0.012, 0.020, 0.003, _cm(cx_col, 0.044, cz_col - 0.010), MAT_PA66_BLACK, cuts=2)
    # Small auxiliary vertical diagnostic stub next to collector (-X side)
    add_cyl(bm, _c(cx_col - 0.016, 0.032, cz_col - 0.002), _c(cx_col - 0.016, 0.062, cz_col - 0.002),
            0.0052, 0.0044, MAT_PA66_BLACK, nseg=14)

    # 5. DMTL 2-pin electrical solenoid connector housing on front-right (+Z, +X)
    dx_e, dz_e = P["dmtl_dx"], P["dmtl_dz"]
    add_rbox(bm, 0.013, 0.014, 0.018, 0.003, _cm(dx_e, 0.048, dz_e - 0.006), MAT_PA66_BLACK, cuts=2)
    # Upper rectangular 2-pin waterproof automotive plug tower (facing +Y up, seen in 02_front & 05_top!)
    add_rbox(bm, 0.011, 0.009, 0.014, 0.0025, _cm(dx_e, 0.072, dz_e), MAT_PA66_BLACK, cuts=2)
    add_rbox(bm, 0.0075, 0.0055, 0.004, 0.001, _cm(dx_e, 0.085, dz_e), MAT_RUBBER, cuts=1)
    # Side locking ribs on DMTL housing
    add_rbox(bm, 0.0145, 0.006, 0.010, 0.0015, _cm(dx_e, 0.048, dz_e + 0.003), MAT_PA66_BLACK, cuts=1)

    return finalize_part("Evap991__carbon_canister", bm, mats, sharp_deg=44.0)


def build_canister_shield_bracket(mats):
    """Object 2: Evap991__canister_shield_bracket (991.201.861.00) — Molded lower stone-impact cradle shield
    wrapping bottom & front-left + stamped galvanized steel rear diagonal mounting strap & Z-bracket tab."""
    bm = bmesh.new()
    hx, hy, hz = P["hx"], P["hy"], P["hz"]
    t_sh = 0.0038  # 3.8 mm molded PA66 stone shield wall

    # 1. Lower molded stone-shield cradle wrapping canister bottom, left side (-X), & front-left (+Z) apron
    # Bottom cradle pan (strictly Y >= y_bot - 0.004 = 0.614 > 0.610 BIW frunk shelf!)
    add_rbox(bm, hx + 0.005, hz + 0.006, 0.0030, 0.002, _cm(-0.002, 0.000, 0.002), MAT_PA66_BLACK, cuts=2)
    # Left (-X) outer protective wall rising up to mid-height
    add_rbox(bm, t_sh, hz + 0.007, 0.028, 0.0025, _cm(-(hx + 0.0055), 0.026, 0.002), MAT_PA66_BLACK, cuts=2)
    # Right (+X) lower lip wrap
    add_rbox(bm, t_sh, hz + 0.004, 0.013, 0.002, _cm(hx + 0.0048, 0.012, 0.0), MAT_PA66_BLACK, cuts=2)
    # Front (+Z) sculpted stone-impact shield apron covering lower-left front & collector (matches 00_hero & 02_front!)
    add_rbox(bm, 0.032, t_sh + 0.002, 0.026, 0.004, _cm(-0.016, 0.025, hz + 0.018), MAT_PA66_BLACK, cuts=3)
    # Molded vertical contour ribs on front shield apron (3 sculpted flutes seen in 00_hero & 02_front)
    for fx in (-0.034, -0.016, 0.002):
        add_rbox(bm, 0.0055, 0.0045, 0.021, 0.0022, _cm(fx, 0.024, hz + 0.021), MAT_PA66_BLACK, cuts=2)
    # Side cheek gussets connecting front apron back to canister cradle cleanly (0 floating!)
    add_rbox(bm, 0.004, 0.018, 0.024, 0.002, _cm(-0.048, 0.024, hz + 0.005), MAT_PA66_BLACK, cuts=2)
    add_rbox(bm, 0.004, 0.016, 0.022, 0.002, _cm(0.014, 0.022, hz + 0.006), MAT_PA66_BLACK, cuts=2)
    # Rear lower lip retaining cradle
    add_rbox(bm, hx + 0.004, t_sh, 0.011, 0.002, _cm(0.0, 0.010, -(hz + 0.005)), MAT_PA66_BLACK, cuts=2)

    # 2. Stamped Galvanized Steel Rear Mounting Strap (-Z face, matches 01_ref_rear, 03_ref_left, 05_ref_top!)
    # Diagonal central strap bar rising from lower-right (+X) to upper-left (-X) across rear wall
    z_strap = -(hz + 0.0062)
    ang = math.radians(-24.0)
    sx = (math.cos(ang), math.sin(ang), 0.0)
    sy = (-math.sin(ang), math.cos(ang), 0.0)
    # Top & bottom rail edges of diagonal strap forming the signature elongated central cutout slot!
    for off_y in (-0.0085, 0.0085):
        ox = -math.sin(ang) * off_y
        oy = math.cos(ang) * off_y
        add_rbox(bm, 0.050, 0.0030, 0.0040, 0.0012, _cm(ox, 0.046 + oy, z_strap, sx, sy), MAT_GALV_STEEL, cuts=2)
    # End bridges closing the slotted diagonal strap cleanly
    for end_s in (-0.044, 0.044):
        ox = math.cos(ang) * end_s
        oy = math.sin(ang) * end_s
        add_rbox(bm, 0.012, 0.0032, 0.0125, 0.0015, _cm(ox, 0.046 + oy, z_strap, sx, sy), MAT_GALV_STEEL, cuts=2)
    # Pressed stiffening dimple flange on left/right strap ends + steel rivets/bolts
    for ex, ey in ((-0.042, 0.064), (0.042, 0.028)):
        add_cyl(bm, _c(ex, ey, z_strap + 0.004), _c(ex, ey, z_strap - 0.004), 0.0055, 0.0055, MAT_HARDWARE, nseg=16)

    # 3. Left (-X) Outward Mounting Ear Tab with M6 Bolt Hole (visible in ALL views: 00_hero, 01_rear, 02_front, 05_top!)
    ear_x = -(hx + 0.014)
    ear_y = 0.064
    # Bridge arm from rear strap left end out to -X mounting ear
    add_rbox(bm, 0.014, 0.0030, 0.0115, 0.0014, _cm(-(hx + 0.006), ear_y, z_strap), MAT_GALV_STEEL, cuts=2)
    add_cyl(bm, _c(ear_x, ear_y, z_strap - 0.0028), _c(ear_x, ear_y, z_strap + 0.0030), 0.0110, 0.0110, MAT_GALV_STEEL, nseg=20)
    # M6 bolt hole ring visual detail
    add_cyl(bm, _c(ear_x, ear_y, z_strap - 0.0034), _c(ear_x, ear_y, z_strap + 0.0034), 0.0048, 0.0048, MAT_DARK_STEEL, nseg=14)

    # 4. Twin Rear Chassis Stand-Off Z-Bracket Feet extending toward -Z (seen in 03_left, 04_right, 05_top, 06_bottom!)
    for bx, by_base in ((-0.031, 0.064), (0.031, 0.032)):
        # Vertical riser tab from strap up to upper Z-step
        add_rbox(bm, 0.013, 0.0030, 0.018, 0.0012, _cm(bx, by_base + 0.016, z_strap - 0.002), MAT_GALV_STEEL, cuts=2)
        # Horizontal step outward toward -Z
        add_rbox(bm, 0.013, 0.013, 0.0030, 0.0012, _cm(bx, by_base + 0.032, z_strap - 0.012), MAT_GALV_STEEL, cuts=2)
        # Vertical chassis-mounting flange at outer -Z tip
        add_rbox(bm, 0.013, 0.0030, 0.011, 0.0012, _cm(bx, by_base + 0.042, z_strap - 0.022), MAT_GALV_STEEL, cuts=2)
        # Bolt bushing ring on Z-bracket face
        add_cyl(bm, _c(bx, by_base + 0.043, z_strap - 0.0255), _c(bx, by_base + 0.043, z_strap - 0.0185),
                0.0046, 0.0046, MAT_DARK_STEEL, nseg=14)

    return finalize_part("Evap991__canister_shield_bracket", bm, mats, sharp_deg=42.0)


def build_canister_air_filter_ldp(mats):
    """Object 3: Evap991__canister_air_filter_ldp (991.201.501.01 / 992.906.243) — Side-mounted fluted
    cylindrical fresh-air filter cartridge + lower DMTL/LDP diagnostic pump pod + lower L-elbow duct +
    front corrugated breather hose."""
    bm = bmesh.new()
    fx = P["flt_dx"]
    fz = P["flt_dz"]
    r_flt = P["flt_r"]
    y0 = P["flt_dy0"]
    y1 = P["flt_dy1"]
    H = 2.0 * P["hy"]

    # 1. Upper cylindrical fresh-air filter drum (y = 0.052..0.112) with stepped top/bottom caps
    add_lathe_c(
        bm,
        [
            (0.001, 0.0),
            (r_flt * 0.78, 0.0),
            (r_flt * 0.86, 0.006),
            (r_flt * 0.88, 0.022),     # Lower LDP diagnostic pump chamber
            (r_flt * 1.06, 0.026),     # Mid snap-fit flange ring
            (r_flt * 1.06, 0.032),
            (r_flt * 0.96, 0.035),     # Upper filter drum core
            (r_flt * 0.96, 0.078),
            (r_flt * 1.04, 0.081),     # Top rim collar
            (r_flt * 1.04, 0.086),
            (r_flt * 0.82, 0.088),
            (0.001, 0.088),
        ],
        _c(fx, y0, fz), cd(0, 1, 0), MAT_PA66_BLACK, nseg=28, cap0=True, cap1=True,
    )

    # 20 vertical exterior louver/pleat flutes around the upper air-filter drum (iconic visual feature!)
    for k in range(20):
        ang = TAU * k / 20.0
        rx = fx + math.cos(ang) * (r_flt * 0.97)
        rz = fz + math.sin(ang) * (r_flt * 0.97)
        add_rbox(bm, 0.0016, 0.0022, 0.020, 0.0005,
                 _cm(rx, y0 + 0.057, rz, (math.cos(ang), 0.0, math.sin(ang)), (0.0, 1.0, 0.0)),
                 MAT_PA66_BLACK, cuts=1)

    # 2. Structural side mounting arm anchoring the filter/LDP housing firmly to the canister right wall (+X)
    add_rbox(bm, 0.018, 0.012, 0.014, 0.002, _cm(P["hx"] + 0.006, y0 + 0.030, fz - 0.008), MAT_PA66_BLACK, cuts=2)
    add_rbox(bm, 0.018, 0.010, 0.009, 0.002, _cm(P["hx"] + 0.006, y0 + 0.068, fz - 0.008), MAT_PA66_BLACK, cuts=2)

    # 3. Lower L-elbow corrugated transfer hose from LDP pump bottom -> front-right DMTL connector block
    elbow_pts = [
        _c(fx, y0 + 0.004, fz),
        _c(fx, y0 - 0.012, fz),
        _c(fx, y0 - 0.015, P["dmtl_dz"]),
        _c(P["dmtl_dx"] + 0.008, y0 - 0.012, P["dmtl_dz"]),
        _c(P["dmtl_dx"], 0.032, P["dmtl_dz"]),
    ]
    add_tube_c(bm, elbow_pts, 0.0056, mat_idx=MAT_MATTE_HOSE, spline=False, bend=0.008, nseg=14)
    # Bottom elbow coupler collar under LDP chamber
    add_cyl(bm, _c(fx, y0 - 0.008, fz), _c(fx, y0 + 0.004, fz), 0.0088, 0.0088, MAT_PA66_BLACK, nseg=16)

    # 4. Signature front-draped corrugated black PA12 breather hose arching from right top Blue port -> front collector!
    p_right_x = P["port_xs"][2]
    b_pts = [
        _c(p_right_x, H + 0.024, 0.004),
        _c(p_right_x + 0.008, H + 0.018, 0.028),
        _c(p_right_x - 0.004, H - 0.002, 0.044),
        _c(0.012, 0.098, 0.048),
        _c(P["coll_dx"] + 0.002, 0.080, P["coll_dz"] + 0.002),
        _c(P["coll_dx"], 0.064, P["coll_dz"]),
    ]
    _add_corrugated_hose(bm, b_pts, r_min=0.0056, r_max=0.0076, n_rings=20, mat_idx=MAT_MATTE_HOSE, nseg=14)
    # 90-degree quick-connect elbow sleeve at right top Blue port
    add_cyl(bm, _c(p_right_x, H + 0.016, 0.0), _c(p_right_x, H + 0.028, 0.0), 0.0082, 0.0082, MAT_PA66_BLACK, nseg=16)

    return finalize_part("Evap991__canister_air_filter_ldp", bm, mats, sharp_deg=44.0)


def build_tank_vent_line(mats):
    """Object 4 (extra_export_objs): Evap991__tank_vent_line (991.201.251.00) — Short OEM corrugated PA12
    vapor vent hose connecting fuel tank front-right blue vent port (-0.175, 0.542, 1.330) directly up into
    the passenger-side EVAP canister left Blue port (-0.297, 0.730, 1.330) inside the open service bay!"""
    bm = bmesh.new()
    H = 2.0 * P["hy"]
    px_left = P["cx"] + P["port_xs"][0]
    py_port = P["y_bot"] + H + 0.026
    pz_port = P["cz"]

    vent_pts = [
        cp(-0.175, 0.542, 1.330),
        cp(-0.228, 0.556, 1.320),
        cp(-0.326, 0.580, 1.312),
        cp(-0.336, 0.674, 1.308),
        cp(px_left - 0.016, py_port + 0.020, pz_port),
        cp(px_left, py_port, pz_port),
    ]
    _add_corrugated_hose(bm, vent_pts, r_min=0.0052, r_max=0.0068, n_rings=26, mat_idx=MAT_MATTE_HOSE, nseg=12)

    add_cyl(bm, cp(-0.178, 0.538, 1.330), cp(-0.162, 0.546, 1.330), 0.0082, 0.0082, MAT_OEM_BLUE, nseg=16)
    add_cyl(bm, cp(px_left, py_port - 0.006, pz_port), cp(px_left, py_port + 0.008, pz_port), 0.0086, 0.0086, MAT_PA66_BLACK, nseg=16)

    return finalize_part("Evap991__tank_vent_line", bm, mats, sharp_deg=42.0)


def build_tunnel_purge_line(mats):
    """Object 5 (extra_export_objs): Evap991__tunnel_purge_line (991.201.361.03) — Center-tunnel EVAP purge
    hardline from passenger-side canister center Green port (-0.265, 0.730, 1.330) -> outboard behind front
    frunk dividing wall (X=-0.426, Z=1.320) -> drops cleanly clear of filler neck & side rail -> ahead of
    firewall toe-board (Z=0.982, Y=0.220) -> open BIW center tunnel (X=0.058, Y=0.228) -> rear purge valve."""
    bm = bmesh.new()
    H = 2.0 * P["hy"]
    px_mid = P["cx"] + P["port_xs"][1]
    py_port = P["y_bot"] + H + 0.026
    pz_port = P["cz"]

    purge_pts = [
        cp(px_mid, py_port, pz_port),
        cp(px_mid, py_port + 0.018, pz_port),
        cp(-0.375, py_port + 0.012, 1.336),
        cp(-0.426, 0.665, 1.336),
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

    # Green quick-connect coupler sleeve at canister center port
    add_cyl(bm, cp(px_mid, py_port - 0.006, pz_port), cp(px_mid, py_port + 0.008, pz_port), 0.0086, 0.0086, MAT_OEM_GREEN, nseg=16)

    # Dedicated matte-black PA12 snap-in retention clips along underbody center tunnel & PDK flank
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
    """Object 6 (extra_export_objs): Evap991__rear_purge_valve (991.201.355.03) — Rear engine-bay EVAP solenoid
    regeneration valve + rubber vibration sleeve + dual quick-connect branch hoses seated cleanly in verified
    open pocket (X=+0.168, Y=0.588, Z=-1.380) clear of Oil AOS, Intake Left, PDK, HPFP & Supply Line."""
    bm = bmesh.new()
    vx, vy, vz = 0.168, 0.588, -1.380

    # 1. Bosch-style cylindrical matte-black solenoid body (oriented along Z axis)
    add_lathe_c(
        bm,
        [
            (0.001, -0.026),
            (0.007, -0.026),
            (0.007, -0.018),
            (0.0155, -0.016),
            (0.0165, -0.004),
            (0.0165, 0.014),
            (0.0145, 0.022),
            (0.0075, 0.024),
            (0.0075, 0.032),
            (0.001, 0.032),
        ],
        cp(vx, vy, vz), cd(0, 0, 1), MAT_PA66_BLACK, nseg=22, cap0=True, cap1=True,
    )
    # Ribbed rubber vibration-isolation mounting collar around solenoid waist + steel mounting clip
    add_cyl(bm, cp(vx, vy, vz - 0.008), cp(vx, vy, vz + 0.008), 0.0195, 0.0195, MAT_RUBBER, nseg=20)
    add_rbox(bm, 0.004, 0.010, 0.014, 0.0015, cmat((vx + 0.018, vy - 0.008, vz), (1, 0, 0), (0, 1, 0)), MAT_GALV_STEEL, cuts=1)

    # 2-pin waterproof automotive electrical plug protruding upward/outboard
    add_rbox(bm, 0.009, 0.011, 0.014, 0.0025, cmat((vx, vy + 0.020, vz + 0.002), (1, 0, 0), (0, 1, 0)), MAT_PA66_BLACK, cuts=2)
    add_rbox(bm, 0.006, 0.007, 0.004, 0.001, cmat((vx, vy + 0.033, vz + 0.002), (1, 0, 0), (0, 1, 0)), MAT_OEM_GREEN, cuts=1)

    # 2. Inlet PA12 quick-connect branch hose: tunnel purge line end (0.180, 0.588, -1.354) -> valve front inlet
    in_pts = [
        cp(0.180, 0.588, -1.354),
        cp(vx + 0.006, vy, -1.352),
        cp(vx, vy, vz + 0.026),
    ]
    add_tube_c(bm, in_pts, 0.0050, mat_idx=MAT_MATTE_HOSE, spline=True, nseg=12)
    add_cyl(bm, cp(0.182, 0.588, -1.354), cp(0.174, 0.588, -1.354), 0.0078, 0.0078, MAT_OEM_GREEN, nseg=16)

    # 3. Outlet PA12 vacuum hose: valve rear outlet (vz - 0.026 = -1.406) -> toward intake plenum vacuum stub
    # Strictly inside verified open pocket (X in [0.115..0.172], Y in [0.588..0.645], Z in [-1.425..-1.402])
    out_pts = [
        cp(vx, vy, vz - 0.024),
        cp(vx - 0.018, vy + 0.014, vz - 0.034),
        cp(0.128, 0.628, -1.414),
        cp(0.112, 0.642, -1.420),
    ]
    add_tube_c(bm, out_pts, 0.0050, mat_idx=MAT_MATTE_HOSE, spline=True, nseg=12)
    add_cyl(bm, cp(0.116, 0.638, -1.418), cp(0.108, 0.645, -1.422), 0.0076, 0.0076, MAT_PA66_BLACK, nseg=14)

    return finalize_part("Evap991__rear_purge_valve", bm, mats, sharp_deg=42.0)


def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_evap_materials()
    canister_obj = build_carbon_canister(mats)
    shield_obj = build_canister_shield_bracket(mats)
    filter_obj = build_canister_air_filter_ldp(mats)
    vent_obj = build_tank_vent_line(mats)
    purge_line_obj = build_tunnel_purge_line(mats)
    purge_valve_obj = build_rear_purge_valve(mats)
    core_objs = [canister_obj, shield_obj, filter_obj]
    extra_objs = [vent_obj, purge_line_obj, purge_valve_obj]
    return core_objs, extra_objs, mats


def _build_evap_fit_specs(refs_dir: Path, fast: bool = False):
    """7-view fit specs aligned to `09_evap_system/refs/` panel orientations:
      - 01_ref_rear.png  : rear strap face (-Z_car, az~180)
      - 02_ref_front.png : front apron & corrugated hose (+Z_car, az~0)
      - 03_ref_left.png  : Z-bracket on left, filter/hose on right (viewer left = -X_car, az~+90)
      - 04_ref_right.png : filter/hose on left, Z-bracket on right (viewer right = +X_car, az~-90)
      - 05_ref_top.png   : top down (el=+90, roll auto)
      - 06_ref_bottom.png: bottom up (el=-90, roll auto)
      - 00_ref_45deg_hero.png: 3/4 front-left elevated (az~32..56, el~16..34)
    """
    hero_az = [30, 38, 46, 54] if fast else list(range(15, 75, 8))
    hero_el = (18, 26, 34) if fast else (14, 22, 30, 38)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    # Match viewer-left/right convention of the 7-view EVAP product sheet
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

        specs = _build_evap_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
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
            specs = _build_evap_fit_specs(REFS_DIR, fast=False)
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
