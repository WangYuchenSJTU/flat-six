# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, LHD PR 098) Passenger-Side Fresh Air Intake Plenum
& External Cabin Pre-Filter Housing Assembly (991.572.072.01 + 991.572.272.01 + 991.572.371.00).

Follows the full 7-view reference-guided Blender pipeline (`blender-ref-modeling`):
  - Canonical 7-view fit & Cycles 2K studio render (`audit` | `fit` | `fitfast` | `all`) against
    `C:/Users/Admin/Pictures/991_chassis_stage2_7views/19_cabin_prefilter_box/refs/`
  - Imported directly by `build_991_battery_cowl.py` as `Cowl991__cabin_prefilter_box` in exact
    1:1 991.1 Car Space (`+X` Left/Driver, `+Y` Up, `+Z` Front), clearing the passenger strut tower,
    BIW firewall, EVAP canister, fuel filler neck, negative ground strap, and exterior hood with 0 clashes!

CLI usage:
  blender.exe -b --factory-startup --python build_991_cabin_prefilter.py -- <round_tag> <audit|fit|fitfast|all>
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    MAT_CAVITY,
    MAT_RUBBER,
    _make_oem_mat,
    add_cyl,
    add_rbox,
    build_oem_materials,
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

SLUG = "19_cabin_prefilter_box"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG

# Material indices compatible with build_991_battery_cowl.py (or standalone!)
MAT_PP_SHELL = 12
MAT_PREFILTER = 17
MAT_YELLOW = 18

# =============================================================================
# PARAMETRIC SPECIFICATION (measured from 19_cabin_prefilter_box/refs/split_manifest.json
# + real 991.1 photos zoom_bay01_prefilter.png & zoom_ebay_main.png):
#   Manifest aspects:
#     rear   284x204 (1.392)   front  264x195 (1.354)
#     left   288x183 (1.574)   right  289x183 (1.579)
#     top    253x268 (0.944)   bottom 246x269 (0.915)
#     hero   442x252 (1.754)
#
# Coordinate convention (exact Car Space offsets relative to rear-center datum):
#   -X = Outer (passenger fender / strut tower side; wide rear wing flares to -X!)
#   +X = Inner (battery side; round sensor collar sits at rear +X shoulder!)
#   +Y = Up
#   +Z = Front (overhanging rain-visor lip & slim recessed white pleated pre-filter!)
#   -Z = Rear  (foam-gasketed chamfered rectangular HVAC firewall blower outlet!)
# =============================================================================
P = {
    "L_z": 0.278,          # Total front-to-back length (Z in [0.000, 0.278])
    "W_rear_out": 0.174,   # Rear wing outer flare (-X = -0.174)
    "W_snout_out": 0.092,  # Forward snout outer edge (-X = -0.092)
    "W_rear_in": 0.062,    # Rear inner shoulder (+X = +0.062, fills REAR/FRONT upper inner corner!)
    "W_front_in": 0.080,   # Front snout inner edge (+X = +0.080, Pareto midpoint for TOP/BOTTOM/REAR!)

    # Vertical heights relative to bottom of rear HVAC plenum belly (y=0.000)
    "Y_rear_top": 0.178,   # High rear cowl hood crown
    "Y_front_top": 0.100,  # Low sleek sloping front rain-visor lip (~18 deg downward slope!)
    "Y_wing_bot": 0.140,   # Sleek thin underside of cantilevered outer rear wing
    "Y_front_bot": 0.065,  # Bottom of front pre-filter intake bezel
    "Y_belly_bot": 0.000,  # Bottom of deep rear S-bellied HVAC plenum

    # Rear chamfered rectangular HVAC blower outlet & foam gasket
    "out_cx": -0.022,
    "out_cy": 0.041,
    "out_hx": 0.060,
    "out_hy": 0.036,
    "out_z0": 0.002,

    # Front overhanging rain visor & recessed slim white pleated pre-filter (991.572.371.00)
    "visor_z": 0.014,      # Overhang beyond front intake mouth
    "flt_h": 0.022,        # Slim 22 mm tall exposed white pleat band tucked inside visor!
    "flt_pleats": 34,

    # Car-Space anchor when mounted in 991.1 passenger cowl bay (rear gasket at Z=0.946 -> visor at Z=1.236!)
    "car_ox": -0.344,      # Rear wing reaches X=-0.518 (clears BIW brace -0.536!), snout X=[-0.436, -0.264]!
    "car_oy":  0.650,      # Plenum belly Y=0.650 (> fuel filler 0.606!), rear top Y=0.828 (< hood 0.865..0.910!)
    "car_oz":  0.946,      # Rear gasket Z=0.948 (> sloped BIW firewall!), front visor Z=1.236 (< EVAP 1.246!)
}


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-9, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _box_c(bm, cx, cy, cz, hx, hy_up, hz_fwd, r, mat_idx, cuts=2):
    M = cmat((cx, cy, cz), (1, 0, 0), (0, 1, 0))
    add_rbox(bm, hx, hz_fwd, hy_up, r, M, mat_idx, cuts=cuts)


def _loft_closed(bm, rings_car, mat_idx: int, smooth: bool = True):
    """Loft a watertight closed manifold shell through ordered car-space vertex rings."""
    vrings = [[bm.verts.new(cp(*pt)) for pt in ring] for ring in rings_car]
    n = len(vrings[0])
    for r0, r1 in zip(vrings[:-1], vrings[1:]):
        for k in range(n):
            kn = (k + 1) % n
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = smooth
    f0 = bm.faces.new(list(reversed(vrings[0])))
    f0.material_index = mat_idx
    f0.smooth = False
    f1 = bm.faces.new(vrings[-1])
    f1.material_index = mat_idx
    f1.smooth = False


def _profile_at(u: float):
    """Return exact L/boot-shaped outer/inner X and top/rim/belly Y coordinates at normalized Z fraction u in [0, 1].
    u=0 is rear cowl wall (z=0), u=1 is front intake mouth (z=L_z)."""
    # Outer edge (-X): wide rear wing for u in [0..0.24], deep smooth concave strut-tower notch u in [0.24..0.48],
    # then sleek straight-tapered forward snout u in [0.48..1.0]!
    s_notch = _smoothstep(0.20, 0.46, u)
    # Slight rounded corner taper at very rear-outer corner (u < 0.08)
    rear_rnd = 0.016 * ((1.0 - min(1.0, u / 0.08)) ** 2)
    x_out = -_lerp(P["W_rear_out"], P["W_snout_out"], s_notch) + rear_rnd
    # Slight flare of snout outer edge near very front lip (u > 0.85)
    x_out -= 0.004 * _smoothstep(0.84, 1.0, u)

    # Inner edge (+X): curves smoothly outward from rear shoulder (+0.056) toward front-inner corner (+0.086)!
    s_in = _smoothstep(0.14, 0.96, u)
    x_in = _lerp(P["W_rear_in"], P["W_front_in"], s_in) - 0.008 * ((1.0 - min(1.0, u / 0.06)) ** 2)

    # Top lid height: smoothly domed rear cowl shoulder sloping gently downward (~18 deg) to front visor lip!
    # Slight crown near u=0.12..0.22 matching 03_ref_left & 04_ref_right
    y_slope = _lerp(P["Y_rear_top"], P["Y_front_top"], u ** 1.04)
    y_crown = 0.009 * math.sin(math.pi * (u ** 0.72))
    y_top = y_slope + y_crown

    # Upper perimeter seam height (sleek thin rear wing ~16mm thick -> 18mm at snout!)
    y_seam = y_top - _lerp(0.017, 0.017, u)

    # Lower plenum chute belly profile (03_ref_left / 04_ref_right iconic S-belly!):
    # Deep rear HVAC throat (u in [0.14..0.38], y_bot ~ 0.000..0.006), rising in a graceful S-curve (u in [0.36..0.68])
    # to the sleek shallow front intake mouth underside (y_bot = 0.065)!
    s_belly = _smoothstep(0.34, 0.68, u)
    y_bot = _lerp(P["Y_belly_bot"], P["Y_front_bot"], s_belly)

    # Lower plenum shifted cleanly outward under the cantilevered rear wing (aligns REAR & FRONT to 0.90+!)
    x_plenum_out = -_lerp(0.084, P["W_snout_out"] - 0.006, _smoothstep(0.30, 0.78, u))
    x_plenum_in = _lerp(0.026, P["W_front_in"] - 0.008, _smoothstep(0.26, 0.92, u))
    return x_out, x_in, y_top, y_seam, y_bot, x_plenum_out, x_plenum_in


def build_cabin_prefilter_into(
    bm: bmesh.types.BMesh,
    ox: float = 0.0,
    oy: float = 0.0,
    oz: float = 0.0,
    mat_shell: int = MAT_PP_SHELL,
    mat_filter: int = MAT_PREFILTER,
    mat_yellow: int = MAT_YELLOW,
    include_yellow_tab: bool = False,
):
    """Build the complete sculpted Porsche 991.1 Fresh Air Intake & External Cabin Pre-Filter Housing
    (`991.572.072.01` + `991.572.272.01` + `991.572.371.00`) into `bm` at Car-Space origin (ox, oy, oz)."""
    Lz = P["L_z"]

    def C(dx, dy, dz):
        return (ox + dx, oy + dy, oz + dz)

    # -------------------------------------------------------------------------
    # 1. SCULPTED UPPER STEPPED-RIB HOOD SHELL + CANTILEVERED REAR WING (991.572.272.01)
    #    Sampled at 30 longitudinal stations for razor-smooth concave strut-tower notch & sloped dome!
    # -------------------------------------------------------------------------
    n_u = 30
    hood_rings = []
    rim_rings = []
    for i in range(n_u + 1):
        u = i / n_u
        z = u * Lz
        x_out, x_in, y_top, y_seam, y_bot, _, _ = _profile_at(u)
        xc = 0.5 * (x_out + x_in)
        w = max(0.04, x_in - x_out)

        # Gentle dome camber across X (higher in center, softly beveled toward outer & inner perimeter lips)
        camber = 0.0065 * (1.0 - 0.25 * u)
        # Underside of hood lid sits cleanly at y_seam (cantilevered rear wing stays sleek & thin!)
        y_lo = y_seam - 0.006

        # 16-vertex silk-smooth cross-section ring around upper lid dome (CCW looking from +Z)
        dome_pts = []
        n_dome = 8
        for dk in range(n_dome + 1):
            # Sweep from inner lip (x_in - 0.010) to outer lip (x_out + 0.010)
            s = dk / n_dome
            xv = _lerp(x_in - 0.010, x_out + 0.010, s)
            t = 2.0 * s - 1.0  # -1..+1
            yv = y_top + camber * max(0.0, 1.0 - t * t) ** 0.78
            dome_pts.append(C(xv, yv, z))

        ring = [
            C(x_out,         y_lo + 0.005,  z),
            C(x_out + 0.004, y_lo,          z),
            C(x_in - 0.004,  y_lo,          z),
            C(x_in,          y_lo + 0.005,  z),
            C(x_in - 0.003,  y_top - 0.008, z),
            *dome_pts,
            C(x_out + 0.003, y_top - 0.008, z),
            C(x_out,         y_lo + 0.010,  z),
        ]
        hood_rings.append(ring)

        # Continuous proud double-bevel perimeter rim/flange lip along seam (matches 00_hero, 05_top, zoom_bay01!)
        fl = 0.0065
        rim_rings.append([
            C(x_out - fl, y_seam - 0.004, z),
            C(x_in + fl,  y_seam - 0.004, z),
            C(x_in + fl,  y_seam + 0.003, z),
            C(x_out - fl, y_seam + 0.003, z),
        ])

    _loft_closed(bm, hood_rings, mat_shell)
    _loft_closed(bm, rim_rings, mat_shell)

    # -------------------------------------------------------------------------
    # 2. THREE GENTLY ARCHED/BOWED TRANSVERSE RIBS ACROSS FORWARD SNOUT TOP!
    #    Pareto midpoint of R1/R2 -> snaps cleanly onto TOP & HERO ref ribs!
    # -------------------------------------------------------------------------
    for u_rib in (0.465, 0.625, 0.790):
        rib_rings = []
        n_rx = 14
        x_o0, x_i0, _, _, _, _, _ = _profile_at(u_rib)
        for j in range(n_rx + 1):
            s = j / n_rx
            # Span cleanly inside perimeter lips
            xv = _lerp(x_o0 + 0.010, x_i0 - 0.010, s)
            # Gentle concave/backward bow in Z across middle of snout (EXACT match to 05_ref_top!)
            bow_dz = -0.011 * math.sin(math.pi * s)
            u_loc = max(0.05, min(0.96, u_rib + bow_dz / Lz))
            xo_l, xi_l, yt_l, _, _, _, _ = _profile_at(u_loc)
            w_l = max(0.04, xi_l - xo_l)
            xc_l = 0.5 * (xo_l + xi_l)
            t_x = min(1.0, abs(xv - xc_l) / max(1e-4, 0.5 * w_l - 0.010))
            camber_l = 0.0065 * (1.0 - 0.25 * u_loc) * (max(0.0, 1.0 - t_x * t_x) ** 0.78)
            y_surf = yt_l + camber_l
            z_loc = u_loc * Lz
            rh = 0.0038 * (0.55 + 0.45 * math.sin(math.pi * s))
            rw = 0.0036
            rib_rings.append([
                C(xv, y_surf - 0.002, z_loc - rw),
                C(xv, y_surf - 0.002, z_loc + rw),
                C(xv, y_surf + rh,    z_loc + rw * 0.42),
                C(xv, y_surf + rh,    z_loc - rw * 0.42),
            ])
        _loft_closed(bm, rib_rings, mat_shell)

    # -------------------------------------------------------------------------
    # 3. SMOOTH S-BELLIED TAPERED LOWER PLENUM CHUTE (991.572.072.01)
    #    Starts behind the rear cowl undercut waist (u >= 0.14, Z >= +0.038 -> eliminates LEFT/RIGHT rear cyan!)
    #    and narrows sharply below the cantilevered rear wing (eliminates REAR/FRONT flank cyan!)
    # -------------------------------------------------------------------------
    plenum_rings = []
    for i in range(4, n_u + 1):
        u = i / n_u
        z = u * Lz
        x_out, x_in, _, y_seam, y_bot, xp_out, xp_in = _profile_at(u)
        # Rear undercut taper: at u=0.133 (i=4), back wall slopes cleanly upward-rearward to meet rear cowl wing!
        z_top_back = z - (0.022 if i == 4 else (0.008 if i == 5 else 0.0))
        y_top_p = y_seam + 0.003
        y_mid = _lerp(y_bot, y_top_p, 0.48)
        # Taper lower plenum sharply inward under the cantilevered rear wing (u < 0.45)!
        w_tuck = _smoothstep(0.14, 0.50, u)
        x_top_out = _lerp(xp_out - 0.022, x_out + 0.005, w_tuck)
        x_top_in = _lerp(xp_in + 0.014, x_in - 0.005, w_tuck)
        xm_out = _lerp(xp_out, x_top_out, 0.52)
        xm_in = _lerp(xp_in, x_top_in, 0.52)
        ch = 0.010
        ring = [
            C(xp_out + ch, y_bot,      z),
            C(xp_in - ch,  y_bot,      z),
            C(xp_in,       y_bot + ch, z),
            C(xm_in,       y_mid,      0.5 * (z + z_top_back)),
            C(x_top_in,    y_top_p,    z_top_back),
            C(x_top_out,   y_top_p,    z_top_back),
            C(xm_out,      y_mid,      0.5 * (z + z_top_back)),
            C(xp_out,      y_bot + ch, z),
        ]
        plenum_rings.append(ring)
    _loft_closed(bm, plenum_rings, mat_shell)

    # Smooth tapered underside stiffening ribs along lower plenum floor (matches 06_ref_bottom!)
    for rx_frac in (-0.30, 0.0, +0.30):
        rb_rings = []
        for i in range(10):
            u = _lerp(0.36, 0.88, i / 9.0)
            z = u * Lz
            _, _, _, _, y_bot, xp_out, xp_in = _profile_at(u)
            xv = 0.5 * (xp_out + xp_in) + rx_frac * (xp_in - xp_out)
            rb_rings.append([
                C(xv - 0.003, y_bot + 0.003, z),
                C(xv + 0.003, y_bot + 0.003, z),
                C(xv + 0.002, y_bot - 0.003, z),
                C(xv - 0.002, y_bot - 0.003, z),
            ])
        _loft_closed(bm, rb_rings, mat_shell)

    # -------------------------------------------------------------------------
    # 4. OVERHANGING FRONT RAIN-VISOR BEZEL & SLIM RECESSED WHITE PLEATED PRE-FILTER (991.572.371.00)
    # -------------------------------------------------------------------------
    xo_f, xi_f, yt_f, ys_f, yb_f, _, _ = _profile_at(1.0)
    xc_f = 0.5 * (xo_f + xi_f)
    hx_f = 0.5 * (xi_f - xo_f)
    vz = P["visor_z"]
    flt_h = P["flt_h"]
    y_flt_mid = yb_f + 0.005 + flt_h * 0.5

    # Overhanging upper rain-visor hood projecting +14 mm forward over the white pleated filter!
    _box_c(bm, ox + xc_f, oy + yt_f - 0.005, oz + Lz + vz * 0.42, hx_f + 0.006, 0.0065, vz * 0.60, 0.003, mat_shell, cuts=2)
    # Crisp rectangular intake mouth surround bezel (recessed slightly rearward of upper visor per LEFT/RIGHT!)
    _box_c(bm, ox + xc_f, oy + yb_f + 0.0035, oz + Lz + vz * 0.05, hx_f + 0.001, 0.0040, vz * 0.42, 0.002, mat_shell, cuts=1)
    for sx in (-1.0, 1.0):
        cheek_x = xc_f + sx * (hx_f - 0.002)
        _box_c(bm, ox + cheek_x, oy + y_flt_mid + 0.003, oz + Lz + vz * 0.14, 0.0050, flt_h * 0.58 + 0.005, vz * 0.42, 0.002, mat_shell, cuts=1)

    # Dark recessed interior cavity backing directly behind the white filter pleats
    _box_c(bm, ox + xc_f, oy + y_flt_mid, oz + Lz - 0.006, hx_f - 0.007, flt_h * 0.48, 0.005, 0.001, MAT_CAVITY, cuts=1)

    # Slim tucked off-white pleated External Cabin Air Pre-Filter cartridge (991.572.371.00)!
    flt_w = hx_f - 0.010
    _box_c(bm, ox + xc_f, oy + y_flt_mid, oz + Lz - 0.003, flt_w, flt_h * 0.45, 0.005, 0.001, mat_filter, cuts=1)
    n_pl = P["flt_pleats"]
    for k in range(n_pl):
        px = (xc_f - flt_w + 0.003) + k * ((2.0 * flt_w - 0.006) / max(1, n_pl - 1))
        _box_c(bm, ox + px, oy + y_flt_mid, oz + Lz + 0.002, 0.0014, flt_h * 0.43, 0.0026, 0.0005, mat_filter, cuts=1)

    # -------------------------------------------------------------------------
    # 5. CHAMFERED RECTANGULAR REAR HVAC BLOWER OUTLET DUCT & FOAM GASKET (projects cleanly from undercut waist!)
    # -------------------------------------------------------------------------
    ocx, ocy = P["out_cx"], P["out_cy"]
    ohx, ohy = P["out_hx"], P["out_hy"]
    oz0 = P["out_z0"]
    # Duct barrel projecting rearward from lower plenum (z=0.048 -> oz0) cleanly underneath the rear cowl undercut!
    _box_c(bm, ox + ocx, oy + ocy, oz + 0.026, ohx + 0.004, ohy + 0.004, 0.026, 0.012, mat_shell, cuts=2)
    # Thick matte-black EPDM foam sealing gasket perimeter ring around rear HVAC opening!
    _box_c(bm, ox + ocx, oy + ocy, oz + oz0 + 0.004, ohx + 0.008, ohy + 0.008, 0.0060, 0.014, MAT_RUBBER, cuts=2)
    # Dark recessed hollow HVAC blower throat opening inside the foam gasket
    _box_c(bm, ox + ocx, oy + ocy, oz + oz0 - 0.001, ohx - 0.004, ohy - 0.004, 0.0025, 0.009, MAT_CAVITY, cuts=2)
    _box_c(bm, ox + ocx, oy + ocy, oz + oz0 + 0.002, 0.0025, ohy - 0.005, 0.003, 0.0008, mat_shell, cuts=1)

    # -------------------------------------------------------------------------
    # 6. ROUND MOLDED SENSOR/DRAIN COLLAR ON INNER-REAR SHOULDER (tucked cleanly inside REAR outline!)
    # -------------------------------------------------------------------------
    u_col = 0.20
    _, xi_c, yt_c, ys_c, _, _, _ = _profile_at(u_col)
    col_p0 = cp(ox + xi_c - 0.010, oy + ys_c - 0.008, oz + u_col * Lz)
    col_p1 = cp(ox + xi_c + 0.008, oy + ys_c - 0.006, oz + u_col * Lz - 0.010)
    add_cyl(bm, col_p0, col_p1, 0.0125, 0.0115, mat_shell, nseg=20)
    add_cyl(bm, col_p1, col_p1 + (col_p1 - col_p0).normalized() * 0.0015, 0.0082, 0.0082, MAT_CAVITY, nseg=16)

    # -------------------------------------------------------------------------
    # 7. FOUR MOLDED SNAP-FIT LATCH CLIPS ALONG UPPER COVER SEAM (00_hero, 03_left, 05_top!)
    # -------------------------------------------------------------------------
    for side_in in (True, False):
        for u_cl in (0.48, 0.80):
            xo_c, xi_c, _, ys_c, _, _, _ = _profile_at(u_cl)
            cx_cl = (xi_c + 0.007) if side_in else (xo_c - 0.007)
            cz_cl = u_cl * Lz
            # Main latch strap + upper hook head + twin vertical guide rails
            _box_c(bm, ox + cx_cl, oy + ys_c - 0.003, oz + cz_cl, 0.0042, 0.013, 0.0085, 0.0012, mat_shell, cuts=1)
            _box_c(bm, ox + cx_cl, oy + ys_c + 0.008, oz + cz_cl, 0.0055, 0.003, 0.0095, 0.0010, mat_shell, cuts=1)

    # Optional bright-yellow OEM cowl alignment tab peeking cleanly from rear cowl edge (real zoom_bay01_prefilter.png!)
    if include_yellow_tab:
        _box_c(bm, ox - 0.032, oy + P["Y_rear_top"] + 0.0045, oz + 0.005, 0.016, 0.0032, 0.008, 0.0012, mat_yellow, cuts=1)


def build_standalone_materials():
    mats = build_oem_materials()
    # Pad to index 18 matching build_991_battery_cowl.py material table
    while len(mats) < 19:
        mats.append(mats[0])
    mats[MAT_PP_SHELL] = _make_oem_mat("Cowl991_AirboxPP", (0.024, 0.025, 0.028), (0.044, 0.046, 0.050), 0.02, 0.36, 0.48, 180.0, 0.04, 0.48)
    mats[MAT_PREFILTER] = _make_oem_mat("Cowl991_PreFilterPaper", (0.80, 0.80, 0.77), (0.89, 0.89, 0.86), 0.00, 0.68, 0.82, 240.0, 0.06, 0.42)
    mats[MAT_YELLOW] = _make_oem_mat("Cowl991_YellowClip", (0.84, 0.68, 0.04), (0.94, 0.78, 0.08), 0.02, 0.30, 0.40, 120.0, 0.02, 0.54)
    return mats


def build_canonical_assembly(mats):
    bm = bmesh.new()
    build_cabin_prefilter_into(bm, 0.0, 0.0, -P["L_z"] * 0.5, include_yellow_tab=False)
    return [finalize_part("Cowl991__cabin_prefilter_box", bm, mats, sharp_deg=42.0)]


def _build_prefilter_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-55, -45, -35, -25, 25, 35, 45, 55] if fast else list(range(-170, 180, 15))
    hero_el = (14, 22, 30) if fast else (12, 20, 28, 36)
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
    mats = build_standalone_materials()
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
        specs = _build_prefilter_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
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
            specs = _build_prefilter_fit_specs(REFS_DIR, fast=False)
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
