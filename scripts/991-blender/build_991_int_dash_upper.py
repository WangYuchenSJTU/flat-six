# -*- coding: utf-8 -*-
"""Build 991.1 Carrera S Upper Dashboard, 5-Dial Instrument Cluster, Sport Chrono & Console Tail.

Follows full 7-view `blender-ref-modeling` pipeline (`audit | fit | fitfast | all | export`)
using `C:/Users/Admin/Pictures/991_interior_stage2_7views/dash_upper/` + steering-wheel-calibrated
BR/970 Black Nappa leather (#19191b, roughness=0.57, fine Voronoi pebble normal map).

Exports `.local/garage-models/991/int-dash-upper-991.glb` in exact 1:1 991.1 Car Space.
"""
import math
import sys
from pathlib import Path

import bmesh
from mathutils import Vector
import bpy

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import FLAT_SIX_991_DIR, cmat, cp
from build_991_cupholder_v1 import add_cupholder_991_geom
from build_991_burmester_grilles import add_burmester_grille_geom, build_burmester_materials
from int991_common import (
    add_bezel_ring_c,
    add_cyl,
    add_loft_solid_c,
    add_rbox,
    add_textured_disc_c,
    add_textured_quad_c,
    add_tube_c,
    run_7view_interior_pipeline,
    finalize_interior_part,
)
from biw_clearance_lib import clear_obj_against_biw, load_biw_bvhs

# Measured 991.1 Car-Space mating anchors (zero-clash against doors |X|>=0.640, drain hoses |X|>=0.632, PCM Y<=0.796)
DRIVER_X = 0.332
DASH_HALF_W = 0.626
DASH_Z_REAR = 0.402
DASH_Z_FRONT = 0.796


def dash_top_y(x: float, z: float) -> float:
    t = max(0.0, min(1.0, (z - DASH_Z_REAR) / (DASH_Z_FRONT - DASH_Z_REAR)))
    crown = 0.896 + 0.028 * math.sin(t * math.pi * 0.56) - 0.008 * (x / DASH_HALF_W) ** 2
    if t < 0.16:
        crown -= 0.016 * ((0.16 - t) / 0.16) ** 2
    return crown


def dash_rear_z_at_x(x: float) -> float:
    # Hugs the swept front edge of PCM (Z=0.398), closed silver cupholder trim (Z=0.395..0.404), and outer trims cleanly!
    return 0.402 + 0.018 * (x / DASH_HALF_W) ** 2


def dash_front_z_at_x(x: float) -> float:
    # Strictly inside windshield cowl glass curve (Window1Mtl) with >=15mm clearance
    return DASH_Z_FRONT - 0.112 * (x / DASH_HALF_W) ** 2


def build_upper_dash_leather(mats, col):
    bm = bmesh.new()
    mat_list = [mats["leather_black"], mats["stitch_light"], mats["trim_1e0"], mats["silver_v08"]]

    # Extend smooth black Nappa upper dash outboard cheeks cleanly to |X|=0.672 (matching the
    # lower dash & silver trim bar |X|=0.681 right beneath it and meeting the closed door leather
    # bolster |X|=0.674 with a crisp 2 mm OEM shut-line — matching real 991.1 img_025/033.jpg!).
    DASH_OUTER_W = 0.672
    nx = 92
    sections = []
    for ix in range(nx + 1):
        u = ix / nx
        x = -DASH_OUTER_W + 2.0 * DASH_OUTER_W * u
        ax = abs(x)
        # Keep dash_top_y / dash_rear_z / dash_front_z curvature continuous past DASH_HALF_W = 0.626
        x_cl = math.copysign(min(ax, DASH_HALF_W), x)
        t_wing = max(0.0, min(1.0, (ax - DASH_HALF_W) / max(1e-6, DASH_OUTER_W - DASH_HALF_W)))
        s_wing = t_wing * t_wing * (3.0 - 2.0 * t_wing)
        zr = dash_rear_z_at_x(x_cl) + 0.009 * s_wing
        zf = dash_front_z_at_x(x_cl) - 0.055 * s_wing
        # Smooth, gap-free OEM panel fit right atop PCM (Y=0.796), inverted-trapezoid center vent shroud (|X|<=0.118),
        # driver inner silver trim (X=+0.13..+0.23, Y=0.771), and passenger cupholder (X=-0.62..-0.13, Y=0.774)!
        # Smooth Hermite transition between center PCM/vent arch (|X|<=0.116) and outer dash brow (|X|>=0.142)
        if ax <= 0.116:
            s_ctr = 1.0
        elif ax >= 0.142:
            s_ctr = 0.0
        else:
            t_c = (0.142 - ax) / (0.142 - 0.116)
            s_ctr = t_c * t_c * (3.0 - 2.0 * t_c)

        # Base outer lip sits snugly OVER top of passenger cupholder (Y=0.7746, Z=0.385..0.415) & driver silver trim (Y=0.7729)
        y_outer_bot = (0.7695 if x < 0.0 else 0.7695) + 0.0035 * s_wing
        z_outer_front = ((zr - 0.013) if x < 0.0 else (zr - 0.011)) + 0.004 * s_wing
        # Center arch meets PCM top bezel (Y=0.796, Z=0.396) with zero gap
        y_bot_r = y_outer_bot * (1.0 - s_ctr) + 0.7945 * s_ctr
        z_bot_front = z_outer_front * (1.0 - s_ctr) + 0.3955 * s_ctr

        # Steering column clearance strictly scoped to actual column width (X in [0.220..0.444])
        # so the brow directly above driver inner silver trim (X=+0.13..+0.22) stays tight & low!
        dx_drv = (x - DRIVER_X) / 0.118
        if abs(dx_drv) < 1.0:
            c_col = math.cos(dx_drv * math.pi * 0.5)
            y_bot_r = max(y_bot_r, 0.785 + 0.004 * c_col)
            z_bot_front = max(z_bot_front, 0.414 + 0.016 * c_col)
        y_bot_f = 0.822
        y_drop_wing = 0.006 * s_wing
        y_top_r = dash_top_y(x_cl, zr) - y_drop_wing
        y_top_m1 = dash_top_y(x_cl, zr + (zf - zr) * 0.26) - y_drop_wing * 0.8
        y_top_m2 = dash_top_y(x_cl, zr + (zf - zr) * 0.62) - y_drop_wing * 0.5
        y_top_f = dash_top_y(x_cl, zf) - y_drop_wing * 0.4

        # Carve recessed 5-dial cluster pocket strictly in front of the 5 overlapping dials (X in [0.132..0.532])
        # keeping X in [0.100..0.132] at full eyebrow height so BOTH left & right trapezoidal vent shoulders match symmetrically!
        dx_bin = abs(x - DRIVER_X)
        if dx_bin < 0.200:
            s_bin = max(0.0, min(1.0, (0.200 - dx_bin) / 0.022))
            s_bin = s_bin * s_bin * (3.0 - 2.0 * s_bin)
            y_pocket = 0.822
            y_top_r = y_top_r * (1.0 - s_bin) + y_pocket * s_bin
            y_top_m1 = y_top_m1 * (1.0 - s_bin) + (y_pocket + 0.008) * s_bin

        # Forward overhanging center eyebrow gently wraps right over the recessed trapezoidal twin air vents (img_029/033.jpg!)
        # Inside the center vent pocket (s_ctr > 0) AND outer left/right vent pockets (s_out > 0, |X| in [0.515..0.622]),
        # recess the mid-height wall back to Z+12mm so ALL 4 sculpted vents have full deep dark louver throats!
        s_out = 0.0
        if 0.512 <= ax <= 0.624:
            if ax < 0.530:
                t_o = (ax - 0.512) / 0.018
                s_out = t_o * t_o * (3.0 - 2.0 * t_o)
            elif ax > 0.614:
                t_o = (0.624 - ax) / 0.010
                s_out = t_o * t_o * (3.0 - 2.0 * t_o)
            else:
                s_out = 1.0

        z_brow = (zr - 0.0095) if ax <= 0.150 else (zr - 0.009)
        y_sec1 = (y_bot_r + 0.018) * (1.0 - s_ctr) + 0.858 * s_ctr
        z_sec0 = (z_bot_front + 0.008) * (1.0 - s_ctr) + 0.414 * s_ctr
        z_sec1 = z_bot_front * (1.0 - s_ctr) + 0.412 * s_ctr
        if s_out > 0.0:
            y_sec1 = y_sec1 * (1.0 - s_out) + 0.842 * s_out
            z_sec1 = z_sec1 * (1.0 - s_out) + (zr + 0.006) * s_out
        y_sec2 = (y_top_r - 0.020) * (1.0 - s_ctr) + (y_top_r - 0.014) * s_ctr
        # Taper only the hidden forward-outer windshield corner (|x|>0.585, front edge) smoothly inward
        # so the dash pad clears the BIW A-pillar steel tube (|X|>=0.600@Z>0.58) with zero visible cabin gap!
        x_f = x
        if ax > 0.585:
            t_corner = (ax - 0.585) / max(1e-6, DASH_OUTER_W - 0.585)
            x_f = math.copysign(0.585 + 0.011 * (t_corner ** 0.7), x)
        x_m2 = x + (x_f - x) * 0.52

        sec = [
            (x, y_bot_r, z_sec0),
            (x, y_sec1, z_sec1),
            (x, y_sec2, z_brow),
            (x, y_top_r, zr + 0.016),
            (x, y_top_m1, zr + (zf - zr) * 0.26),
            (x_m2, y_top_m2, zr + (zf - zr) * 0.62),
            (x_f, y_top_f, zf - 0.012),
            (x_f, y_top_f - 0.026, zf),
            (x_f, y_bot_f, zf - 0.025),
            (x, y_bot_r, zr + 0.120),
        ]
        sections.append(sec)

    add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

    # Subtle OEM twin contrast stitching seated tightly ON the curved front eyebrow (zero floating in macro!)
    # Extends cleanly across the widened outboard wings (|X|<=0.662) matching real 991.1 img_025/033.jpg!
    for t_st in (0.28, 0.50):
        pass_pts = []
        for k in range(37):
            x = -0.662 + 0.752 * (k / 36.0)
            ax = abs(x)
            x_cl = math.copysign(min(ax, DASH_HALF_W), x)
            t_w = max(0.0, min(1.0, (ax - DASH_HALF_W) / max(1e-6, DASH_OUTER_W - DASH_HALF_W)))
            s_w = t_w * t_w * (3.0 - 2.0 * t_w)
            zr = dash_rear_z_at_x(x_cl) + 0.009 * s_w
            y_tr = dash_top_y(x_cl, zr) - 0.006 * s_w
            s_ctr = 1.0 if ax <= 0.116 else (0.0 if ax >= 0.142 else ((0.142 - ax) / 0.026) ** 2 * (3.0 - 2.0 * (0.142 - ax) / 0.026))
            y2 = (y_tr - 0.020) * (1.0 - s_ctr) + (y_tr - 0.014) * s_ctr
            z2 = (zr - 0.0095) if ax <= 0.150 else (zr - 0.009)
            y3, z3 = y_tr, zr + 0.016
            ys = y2 + (y3 - y2) * t_st + 0.00025
            zs = z2 + (z3 - z2) * t_st - 0.00025
            pass_pts.append(cp(x, ys, zs))
        add_tube_c(bm, pass_pts, 0.00060, segs=6, mat=1)
        drv_pts = []
        for k in range(9):
            x = 0.574 + 0.088 * (k / 8.0)
            ax = abs(x)
            x_cl = math.copysign(min(ax, DASH_HALF_W), x)
            t_w = max(0.0, min(1.0, (ax - DASH_HALF_W) / max(1e-6, DASH_OUTER_W - DASH_HALF_W)))
            s_w = t_w * t_w * (3.0 - 2.0 * t_w)
            zr = dash_rear_z_at_x(x_cl) + 0.009 * s_w
            y_tr = dash_top_y(x_cl, zr) - 0.006 * s_w
            y2, z2 = y_tr - 0.020, zr - 0.009
            y3, z3 = y_tr, zr + 0.016
            drv_pts.append(cp(x, y2 + (y3 - y2) * t_st + 0.00025, z2 + (z3 - z2) * t_st - 0.00025))
        add_tube_c(bm, drv_pts, 0.00060, segs=6, mat=1)

    # 1. Sculpted OEM Black-Leather Upper PCM Side-Cheek Pillars & Hollow Console-Cheek Top Plugs (LEFT +X & RIGHT -X)
    #    Matches real 2012 991.1 close-up (img_029.jpg):
    #    - Seals the hollow open tops of Shared991__console_body_armrest (Y<=0.740, |X|=0.095..0.131) cleanly from Y=0.716!
    #    - Rises continuously alongside BOTH PCM 3.1 walls (|X|=0.1005..0.131), melting seamlessly BACK into the
    #      upper dashboard leather brow by Y=0.862 (zero protruding "column capital" above the vents!).
    for side in (-1.0, 1.0):
        # 1a. Solid black-leather inner plug seated tightly inside hollow console cheek top (Y=0.716..0.740)
        plug_secs = []
        for yp, zf_p in ((0.716, 0.373), (0.728, 0.375), (0.7392, 0.3765)):
            xi, xo = side * 0.1000, side * 0.1292
            xm = side * 0.1140
            ring = [
                (xi, yp, zf_p + 0.006),
                (xm, yp, zf_p),
                (xo, yp, zf_p + 0.007),
                (xo, yp, 0.448),
                (xi, yp, 0.448),
            ]
            if side < 0.0:
                ring = list(reversed(ring))
            plug_secs.append(ring)
        add_loft_solid_c(bm, plug_secs, mat_idx=0, cap_ends=True)

        # Crisp RECESSED matte-black horizontal panel parting groove at Y=0.7402 (inset 1.5mm behind cheek nose!)
        add_rbox(bm, cmat((side * 0.1150, 0.7402, 0.413), (1, 0, 0), (0, 0, 1)), (0.0135, 0.0012, 0.033), bevel=0.0004, mat=2)

        # 1b. Sculpted rounded black-leather upper cheek pillar rising from Y=0.7405 and flaring diagonally along
        #     the 18-deg inverted-trapezoid outer edge of the center air vent (img_029/033.jpg!), melting FLUSH into brow!
        xo_top = 0.1340 if side > 0.0 else 0.1460
        xo_hi = 0.1365 if side > 0.0 else 0.1480
        xo_mid = 0.1360 if side > 0.0 else 0.1430
        cheek_stations = [
            # (y,     x_in,   x_out,  z_nose, z_in,   z_out,  z_back)
            (0.7405, 0.1005, 0.1268, 0.3762, 0.3828, 0.3882, 0.448),
            (0.7485, 0.1006, 0.1308, 0.3775, 0.3845, 0.3895, 0.450),
            (0.7640, 0.1008, 0.1325, 0.3812, 0.3880, 0.3925, 0.452),
            (0.7820, 0.1010, 0.1342, 0.3855, 0.3918, 0.3955, 0.454),
            (0.7990, 0.0990, 0.1355, 0.3892, 0.3948, 0.3978, 0.456),
            (0.8180, 0.1035, xo_mid, 0.3918, 0.3965, 0.3992, 0.458),
            (0.8380, 0.1100, xo_hi,  0.3942, 0.3982, 0.4012, 0.460),
            (0.8540, 0.1155, xo_top, 0.3975, 0.4012, 0.4038, 0.462),
            (0.8630, 0.1110, xo_top - 0.004, 0.4035, 0.4055, 0.4065, 0.465),
        ]
        cheek_secs = []
        for (yc, xi_a, xo_a, zn, zi, zo, zb) in cheek_stations:
            xi = side * xi_a
            xo = side * xo_a
            xm1 = side * (xi_a + (xo_a - xi_a) * 0.28)
            xm2 = side * (xi_a + (xo_a - xi_a) * 0.56)
            xm3 = side * (xi_a + (xo_a - xi_a) * 0.82)
            ring = [
                (xi,  yc, zi + 0.008),
                (xi,  yc, zi),
                (xm1, yc, zn + 0.0012),
                (xm2, yc, zn),
                (xm3, yc, zn + 0.0030),
                (xo,  yc, zo),
                (xo,  yc, zb),
                (xi,  yc, zb),
            ]
            if side < 0.0:
                ring = list(reversed(ring))
            cheek_secs.append(ring)
        add_loft_solid_c(bm, cheek_secs, mat_idx=0, cap_ends=True)

        # 1c. Strictly recessed vertical shadow-seal behind lower console cheek (Y=0.635..0.732, Z=0.410..0.448)
        #     Tucked completely inside X<=0.123 so zero dark ears ever protrude beside the lower console cheeks!
        add_rbox(bm, cmat((side * 0.114, 0.684, 0.429), (1, 0, 0), (0, 0, 1)), (0.009, 0.049, 0.019), bevel=0.0020, mat=2)

    # 1d. Seamless sculpted matte-black & black-leather lower vent-to-PCM transition bridge (Y=0.793..0.811, |X|<=0.112)
    #     Eliminates EVERY gap between the bottom of the twin center air vents and the top edge of the PCM 3.1 bezel!
    add_rbox(bm, cmat((0.0, 0.8015, 0.415), (1, 0, 0), (0, 0.20, 0.98)), (0.110, 0.0090, 0.021), bevel=0.0025, mat=0)
    add_rbox(bm, cmat((0.0, 0.7985, 0.402), (1, 0, 0), (0, 0.25, 0.97)), (0.104, 0.0055, 0.009), bevel=0.0020, mat=2)

    # 2. Recessed matte-black dash backing aprons sealing ALL upper/PCM/trim/knee seams cleanly (zero light leak, 0 clash!)
    #    Passenger side behind cupholder & outer trim (Z=0.414..0.448, Y=0.730..0.792 — completely kills horizontal slit!)
    add_rbox(bm, cmat((-0.365, 0.761, 0.431), (1, 0, 0), (0, 0, 1)), (0.258, 0.031, 0.017), bevel=0.003, mat=2)
    #    Center behind PCM & air vents (Y=0.742..0.868, Z=0.428..0.456 — zero light bleed behind vents/PCM!)
    add_rbox(bm, cmat((0.0, 0.805, 0.442), (1, 0, 0), (0, 0, 1)), (0.132, 0.063, 0.014), bevel=0.003, mat=2)
    #    Driver inner side behind silver trim & knee panel (X=+0.115..+0.238, Y=0.630..0.792, Z=0.422..0.448 — strictly inboard of steering column!)
    add_rbox(bm, cmat((0.176, 0.712, 0.435), (1, 0, 0), (0, 0, 1)), (0.062, 0.080, 0.013), bevel=0.003, mat=2)
    #    Driver outer side behind headlight/vent trim (strictly outboard of steering column!)
    add_rbox(bm, cmat((0.548, 0.774, 0.446), (1, 0, 0), (0, 0, 1)), (0.072, 0.022, 0.012), bevel=0.003, mat=2)
    # 2b. Steering-column behind-wheel gap seal & pleated leather bellows boot (991.552.109.00):
    #     Seals the open chasm between 5-dial cluster bottom (Y=0.822), steering column neck (Y<=0.762@Z=0.44, Z<=0.539),
    #     and left/right driver silver trims (Y<=0.772)!
    #     - Left & right lower-cluster cheek walls flanking steering column
    add_rbox(bm, cmat((0.175, 0.802, 0.432), (1, 0, 0), (0, 0, 1)), (0.068, 0.024, 0.014), bevel=0.003, mat=0)
    add_rbox(bm, cmat((0.495, 0.802, 0.432), (1, 0, 0), (0, 0, 1)), (0.064, 0.024, 0.014), bevel=0.003, mat=0)
    #     - Contoured matte-black pleated accordion steering-column upper boot bridging column top (Z>=0.445, Y>=0.766) -> cluster shelf (Y=0.822)
    for k in range(5):
        zk = 0.442 + k * 0.009
        yk = 0.774 + k * 0.010
        add_rbox(bm, cmat((DRIVER_X, yk, zk), (1, 0, 0), (0, 0.35, 0.937)), (0.092, 0.008, 0.005), bevel=0.002, mat=2)
    #     - Recessed behind-column firewall closeout panel strictly behind steering column (Z=0.546..0.562) & clear of console (X>=0.138)!
    add_rbox(bm, cmat((DRIVER_X + 0.006, 0.742, 0.554), (1, 0, 0), (0, 0, 1)), (0.192, 0.082, 0.008), bevel=0.003, mat=2)
    # 3. Passenger under-dash footwell closeout baffle (991.552.414.00) sealing the void behind the glovebox
    #    strictly above glovebox lower tray (Y>=0.635) and clear of console cheek (X<=-0.140) & door panel!
    add_rbox(bm, cmat((-0.376, 0.688, 0.486), (1, 0, 0), (0, 0, 1)), (0.232, 0.050, 0.014), bevel=0.004, mat=2)

    # Subtle passenger airbag recessed outline seam on right top pad (visible in 05_ref_top.png!)
    ab_pts = [
        cp(-0.22, dash_top_y(-0.22, 0.51) + 0.001, 0.51),
        cp(-0.52, dash_top_y(-0.52, 0.53) + 0.001, 0.53),
        cp(-0.50, dash_top_y(-0.50, 0.70) + 0.001, 0.70),
        cp(-0.22, dash_top_y(-0.22, 0.72) + 0.001, 0.72),
        cp(-0.22, dash_top_y(-0.22, 0.51) + 0.001, 0.51),
    ]
    add_tube_c(bm, ab_pts, 0.0008, segs=6, mat=2, spline=False)

    return finalize_interior_part("Dash991__upper_dash_leather", bm, mat_list, col)


def build_instrument_hood_bezel(mats, col):
    bm = bmesh.new()
    mat_list = [mats["leather_black"], mats["trim_1e0"], mats["stitch_light"]]

    # Wider arch (0.232) cleanly framing all 5 overlapping dials with zero corner clipping (img_025/028.jpg!)
    half_w = 0.232
    z_rear = 0.412
    z_front = 0.638
    n_arc = 32

    def arch_profile(t_x: float, z: float):
        dome = math.cos(t_x * math.pi * 0.5) ** 0.52
        zt = max(0.0, min(1.0, (z - z_rear) / (z_front - z_rear)))
        peak = 1.016 - 0.076 * (zt ** 1.30)
        base_y = dash_top_y(DRIVER_X + t_x * half_w, z) - 0.014
        y_outer = base_y + (peak - base_y) * dome
        return y_outer, base_y

    nz = 14
    sections = []
    for iz in range(nz + 1):
        zt = iz / nz
        z = z_rear + (z_front - z_rear) * zt
        z_curve_amp = 0.032 * (1.0 - zt * 0.58)
        outer_pts = []
        inner_pts = []
        thick = 0.016 * (1.0 - 0.35 * zt)
        for ia in range(n_arc + 1):
            tx = -1.0 + 2.0 * (ia / n_arc)
            x = DRIVER_X + tx * half_w * (1.0 - 0.05 * zt)
            z_pt = z + z_curve_amp * (tx * tx)
            y_out, y_base = arch_profile(tx, z_pt)
            outer_pts.append((x, y_out, z_pt))
            inner_pts.append((x, max(y_base - 0.008, y_out - thick), z_pt))
        sections.append(outer_pts + list(reversed(inner_pts)))

    add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

    # Arch-contoured dark instrument cavity backing strictly tucked INSIDE the curved dome (zero protruding square corners!)
    back_sections = []
    for z_bk in (0.502, 0.528):
        top_b, bot_b = [], []
        for ia in range(n_arc + 1):
            tx = -0.96 + 1.92 * (ia / n_arc)
            x = DRIVER_X + tx * (half_w - 0.008)
            y_out, _ = arch_profile(tx, z_bk)
            top_b.append((x, max(0.836, y_out - 0.018), z_bk))
            bot_b.append((x, 0.822, z_bk))
        back_sections.append(top_b + list(reversed(bot_b)))
    add_loft_solid_c(bm, back_sections, mat_idx=1, cap_ends=True)
    add_rbox(bm, cmat((DRIVER_X, 0.822, 0.464), (1, 0, 0), (0, 0, 1)), (0.224, 0.009, 0.058), bevel=0.004, mat=1)

    # Subtle fine contrast stitched rim tracing the curved 5-dial visor brow
    stitch_pts = []
    for ia in range(n_arc + 1):
        tx = -0.94 + 1.88 * (ia / n_arc)
        x = DRIVER_X + tx * half_w
        z_pt = z_rear + 0.032 * (tx * tx) - 0.0015
        y_out, _ = arch_profile(tx, z_pt)
        stitch_pts.append(cp(x, y_out + 0.0008, z_pt))
    add_tube_c(bm, stitch_pts, 0.00065, segs=6, mat=2)

    return finalize_interior_part("Dash991__instrument_hood_bezel", bm, mat_list, col)


def _ray_circle_max_r(
    du: float,
    dv: float,
    dir_u: float,
    dir_v: float,
    r_lim: float,
    r_occ: float,
) -> float:
    """Return max radius <= r_lim along ray (dir_u, dir_v) from origin before entering circle
    centered at (du, dv) with radius r_occ. Assumes origin lies strictly outside the occluder."""
    # Solve |(t*dir_u - du, t*dir_v - dv)|^2 = r_occ^2 -> t^2 - 2*b*t + c = 0
    b = dir_u * du + dir_v * dv
    c = du * du + dv * dv - r_occ * r_occ
    disc = b * b - c
    if disc <= 0.0:
        return r_lim
    t_hit = b - math.sqrt(disc)
    if t_hit <= 0.0:
        return r_lim
    return min(r_lim, t_hit)


def _add_clipped_cluster_pod(
    bm: bmesh.types.BMesh,
    origin_car: tuple[float, float, float],
    u_axis: tuple[float, float, float],
    v_axis: tuple[float, float, float],
    w_axis: tuple[float, float, float],
    u_c: float,
    v_c: float,
    w_c: float,
    r_in: float,
    r_out: float,
    depth: float,
    occluder: tuple[float, float, float] | None,
    mat_bezel_dark: int,
    mat_silver_lip: int,
    mat_dial: int,
    mat_glass: int,
    segs: int = 72,
):
    """Build one 991.1 5-dial gauge pod (deep matte-black conical barrel + slim satin-silver outer lip
    + undistorted planar-UV dial face + recessed AR glass) analytically clipped cleanly against its
    higher-priority neighbor pod so adjacent dials overlap in true stepped Porsche hierarchy with ZERO
    interpenetrating/crossing rings!"""
    ox, oy, oz = origin_car

    def pt_car(u: float, v: float, w: float):
        return (
            ox + u * u_axis[0] + v * v_axis[0] + w * w_axis[0],
            oy + u * u_axis[1] + v * v_axis[1] + w * w_axis[1],
            oz + u * u_axis[2] + v * v_axis[2] + w * w_axis[2],
        )

    def exposed_arc(r_test: float, r_clip: float):
        """Return (a_start, a_end, is_closed) for circle (u_c, v_c, r_test) outside occluder."""
        if occluder is None:
            return 0.0, math.tau, True
        ou, ov, _ = occluder
        du, dv = ou - u_c, ov - v_c
        d = math.hypot(du, dv)
        if d >= r_test + r_clip - 1e-6:
            return 0.0, math.tau, True
        phi = math.atan2(dv, du)
        cos_a = max(-1.0, min(1.0, (d * d + r_test * r_test - r_clip * r_clip) / max(1e-8, 2.0 * d * r_test)))
        alpha = math.acos(cos_a)
        return phi + alpha, phi + math.tau - alpha, False

    def add_swept_arc_profile(profile_rw: list[tuple[float, float]], mat_idx: int, r_clip_margin: float):
        """Sweep a closed 2D cross-section profile [(r, w), ...] around the exposed arc of this pod."""
        # Use max radius of profile for exact angular trim so outer wall stops tucked just inside occluder
        r_ref = max(r for (r, _) in profile_rw)
        r_clip = (occluder[2] - r_clip_margin) if occluder is not None else 0.0
        a0, a1, closed = exposed_arc(r_ref, r_clip)
        n_steps = segs if closed else max(24, int(round(segs * (a1 - a0) / math.tau)))
        m_prof = len(profile_rw)
        rings = []
        count = n_steps if closed else n_steps + 1
        for i in range(count):
            t = i / n_steps
            ang = a0 + (a1 - a0) * t
            ca, sa = math.cos(ang), math.sin(ang)
            ring = []
            for (pr, pw) in profile_rw:
                # Clamp inner profile points cleanly too so nothing protrudes inside occluder barrel
                rr = pr
                if occluder is not None:
                    ou, ov, orad = occluder
                    rr = _ray_circle_max_r(ou - u_c, ov - v_c, ca, sa, pr, orad - r_clip_margin)
                ring.append(bm.verts.new(cp(*pt_car(u_c + rr * ca, v_c + rr * sa, w_c + pw))))
            rings.append(ring)

        new_faces = []
        u_lim = n_steps if closed else n_steps
        for i in range(u_lim):
            r0 = rings[i]
            r1 = rings[(i + 1) % len(rings)]
            for j in range(m_prof):
                jn = (j + 1) % m_prof
                new_faces.append(bm.faces.new((r0[j], r1[j], r1[jn], r0[jn])))
        if not closed:
            new_faces.append(bm.faces.new(list(reversed(rings[0]))))
            new_faces.append(bm.faces.new(rings[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=new_faces)
        for f in new_faces:
            f.material_index = mat_idx
            f.smooth = True

    # 1. Deep matte-black conical gauge tunnel hood (img_028.jpg: thick matte-black stepped barrel)
    #    w = 0 is the driver-facing front rim; +w goes forward into the dash toward the dial face!
    dark_profile = [
        (r_in * 0.96, depth),           # Rear inner flange behind dial
        (r_out * 1.03, depth),          # Rear outer base wall
        (r_out * 1.02, 0.004),          # Outer sculpted barrel wall
        (r_out * 0.99, 0.000),          # Front outer bevel shoulder
        (r_in * 1.035, 0.000),          # Front inner rim top
        (r_in * 1.00, 0.003),           # Inner chamfer stepping down into recessed tunnel
        (r_in * 0.96, depth - 0.002),   # Tapered conical inner wall down to dial face
    ]
    add_swept_arc_profile(dark_profile, mat_bezel_dark, r_clip_margin=0.0014)

    # 2. Sleek OEM thin (~2 mm) satin-silver anodized trim lip on outer rim shoulder (matches img_028.jpg!)
    lip_r0 = r_out * 0.952
    lip_r1 = r_out * 0.994
    silver_profile = [
        (lip_r0, 0.0008),
        (lip_r1, 0.0008),
        (lip_r1 + 0.0004, -0.0010),
        ((lip_r0 + lip_r1) * 0.5, -0.0018),
        (lip_r0 - 0.0004, -0.0008),
    ]
    add_swept_arc_profile(silver_profile, mat_silver_lip, r_clip_margin=0.0016)

    # 3. Undistorted planar-UV clipped dial face disc (recessed cleanly at w = depth - 0.003) & AR glass disc
    uv_layer = bm.loops.layers.uv.verify()

    def add_clipped_disc(w_plane: float, r_disc: float, mat_idx: int, r_clip_margin: float):
        r_clip = (occluder[2] - r_clip_margin) if occluder is not None else 0.0
        vc = bm.verts.new(cp(*pt_car(u_c, v_c, w_plane)))
        ring_v = []
        ring_uv = []
        for i in range(segs):
            ang = math.tau * i / segs
            ca, sa = math.cos(ang), math.sin(ang)
            rr = r_disc
            if occluder is not None:
                ou, ov, _ = occluder
                rr = _ray_circle_max_r(ou - u_c, ov - v_c, ca, sa, r_disc, r_clip)
            du_p = rr * ca
            dv_p = rr * sa
            ring_v.append(bm.verts.new(cp(*pt_car(u_c + du_p, v_c + dv_p, w_plane))))
            # Keep exact planar UV mapping relative to full dial radius so graphics never squash!
            # Note: u_axis = +X_car (driver's LEFT), so screen-right = -u -> u_tex = 0.5 - du/(2*r_disc)
            ring_uv.append((0.5 - du_p / (2.0 * r_disc), 0.5 + dv_p / (2.0 * r_disc)))
        faces = []
        for i in range(segs):
            inext = (i + 1) % segs
            # Winding facing driver (-w_axis)
            f = bm.faces.new((vc, ring_v[inext], ring_v[i]))
            f.material_index = mat_idx
            f.smooth = False
            f.loops[0][uv_layer].uv = (0.5, 0.5)
            f.loops[1][uv_layer].uv = ring_uv[inext]
            f.loops[2][uv_layer].uv = ring_uv[i]
            faces.append(f)
        # Verify outward normal faces -w_axis (toward driver)
        n_want = cp(-w_axis[0], -w_axis[1], -w_axis[2]).normalized()
        if faces and faces[0].normal.dot(n_want) < 0.0:
            for f in faces:
                f.normal_flip()

    add_clipped_disc(w_c + depth - 0.0035, r_in * 0.985, mat_dial, r_clip_margin=0.0022)
    add_clipped_disc(w_c + 0.0045, r_in * 0.995, mat_glass, r_clip_margin=0.0020)


def build_cluster_5dial_s(mats, col):
    """Build authentic 2012/2013 Porsche 911 Carrera S (991.1) 5-dial overlapping instrument cluster
    matching real macro reference (`img_028.jpg` & `img_025.jpg`):
      - Strict stepped overlapping hierarchy: Center Tachometer (#2, frontmost, 360 deg unbroken)
        overlaps Inner-Left Speedometer (#1) & Inner-Right 4.6" TFT (#3), which in turn overlap
        Outer-Left Oil Temp/Press (#0) & Outer-Right Coolant/Fuel (#4)!
      - Zero crossing / interpenetrating Olympic rings from any viewing angle!
    """
    bm = bmesh.new()
    mat_list = [
        mats["silver_v08"],  # 0: Sleek satin-silver rim accent
        mats["trim_1e0"],    # 1: Deep matte-black conical gauge hoods & trip-reset button
        mats["dial_0"],      # 2: Far-left Oil Temp / Oil Pressure dual sub-dial
        mats["dial_1"],      # 3: Inner-left Speedometer (black face)
        mats["dial_2"],      # 4: Center Carrera S Brushed Silver Tachometer
        mats["dial_3"],      # 5: Inner-right 4.6" High-Res Color TFT
        mats["dial_4"],      # 6: Far-right Coolant Temp / Fuel Level dual sub-dial
        mats["gauge_glass"], # 7: Low-glare AR glass lens
    ]

    # Tilted cluster coordinate frame:
    #   u_axis = (+1, 0, 0) -> driver's LEFT (+X_car)
    #   v_axis = (0, +0.987, +0.16) -> UP along dial face
    #   w_axis = (0, -0.16, +0.987) -> INTO dash (+Z_car, away from driver)
    u_axis = (1.0, 0.0, 0.0)
    v_axis = (0.0, 0.987, 0.160)
    w_axis = (0.0, -0.160, 0.987)
    origin_car = (DRIVER_X, 0.896, 0.464)

    # Exact stepped 991.1 5-dial layout (center frontmost w=0, inner w=+0.0045, outer w=+0.0090)
    r_in_2, r_out_2 = 0.0525, 0.0585
    r_in_1, r_out_1 = 0.0455, 0.0510
    r_in_0, r_out_0 = 0.0365, 0.0415

    pods = [
        # (u_c, v_c, w_c, r_in, r_out, depth, occluder(u, v, r_out), dial_mat_idx)
        # 2: Center Carrera S Silver Tachometer — FRONTMOST, 100% UNBROKEN 360°!
        (0.000, +0.004, 0.0000, r_in_2, r_out_2, 0.024, None, 4),
        # 1: Inner-Left Speedometer — tucked cleanly BEHIND Center Tachometer!
        (+0.086, -0.002, 0.0045, r_in_1, r_out_1, 0.022, (0.000, +0.004, r_out_2), 3),
        # 3: Inner-Right 4.6" TFT — tucked cleanly BEHIND Center Tachometer!
        (-0.086, -0.002, 0.0045, r_in_1, r_out_1, 0.022, (0.000, +0.004, r_out_2), 5),
        # 0: Outer-Left Oil Temp / Pressure — tucked cleanly BEHIND Inner-Left Speedometer!
        (+0.160, -0.009, 0.0090, r_in_0, r_out_0, 0.020, (+0.086, -0.002, r_out_1), 2),
        # 4: Outer-Right Coolant / Fuel — tucked cleanly BEHIND Inner-Right TFT!
        (-0.160, -0.009, 0.0090, r_in_0, r_out_0, 0.020, (-0.086, -0.002, r_out_1), 6),
    ]

    for (uc, vc, wc, rin, rout, dep, occ, dmat) in pods:
        _add_clipped_cluster_pod(
            bm, origin_car, u_axis, v_axis, w_axis,
            uc, vc, wc, rin, rout, dep, occ,
            mat_bezel_dark=1, mat_silver_lip=0, mat_dial=dmat, mat_glass=7, segs=72,
        )

    # OEM trip-odometer reset stalk positioned cleanly between Dial #0 & Dial #1 lower junction (visible in img_028.jpg!)
    add_cyl(bm, cp(DRIVER_X + 0.126, 0.854, 0.474), cp(DRIVER_X + 0.126, 0.850, 0.449), 0.0036, 0.0032, segs=14, mat=1)
    add_cyl(bm, cp(DRIVER_X + 0.126, 0.850, 0.449), cp(DRIVER_X + 0.126, 0.8495, 0.447), 0.0030, 0.0028, segs=14, mat=0)
    return finalize_interior_part("Dash991__cluster_5dial_s", bm, mat_list, col, preserve_existing_uv=True)


def build_sport_chrono_clock(mats, col):
    bm = bmesh.new()
    mat_list = [
        mats["leather_black"],
        mats["silver_v08"],
        mats["chrono_dial"],
        mats["gauge_glass"],
        mats["trim_1e0"],
    ]

    # Sculpted OEM 991.1 Sport Chrono teardrop blister smoothly flaring into center island (img_031.jpg!)
    cx, cy, cz = 0.0, 0.953, 0.548
    n_sc = (0.0, 0.26, -0.966)
    up_sc = (0.0, 0.966, 0.26)
    tilt_dz_dy = 0.26 / 0.966  # +Z shift per +Y so front plane lies strictly parallel to dial face

    # Smooth wide-base teardrop cowl (never a pointy cone!): broad rounded arch tapering gracefully into dash pad
    n_sec = 16
    sections = []
    for i in range(n_sec):
        t = i / (n_sec - 1)
        z_base = (cz + 0.0055) + t * 0.118
        # Broad base flare smoothly hugging the stopwatch then melting downward into the center tray
        rx = 0.0435 * (1.0 - 0.18 * (t ** 1.4)) + 0.010 * math.sin(t * math.pi)
        y_floor = dash_top_y(0.0, z_base) - 0.003
        # Smooth bell-curve height melt from visor brow down to flush deck (img_031.jpg)
        peak_h = 0.072 * (math.cos(t * math.pi * 0.5) ** 1.25)
        y_peak = y_floor + max(0.005, peak_h)
        y_center = y_floor + peak_h * 0.44
        ry_top = max(0.004, y_peak - y_center)
        tilt_blend = (1.0 - t) ** 1.4
        sec = []
        for k in range(24):
            u = k / 23.0
            a = -0.08 * math.pi + (1.16 * math.pi) * u
            px = rx * math.cos(a)
            py = max(y_floor, y_center + ry_top * math.sin(a))
            pz = z_base + tilt_blend * tilt_dz_dy * (py - cy)
            sec.append((px, py, pz))
        sections.append(sec)
    add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

    # Sculpted curved matte-black recessed shroud cradling the stopwatch lower rim (img_031.jpg)
    add_rbox(bm, cmat((0.0, dash_top_y(0.0, cz + 0.036) + 0.001, cz + 0.036), (1, 0, 0), (0, 0.06, 0.998)),
             (0.052, 0.005, 0.068), bevel=0.004, mat=4)

    # Deep matte inner dial barrel + razor-crisp thin 1.5mm silver outer ring (img_031.jpg) + full 360-deg dial + AR cover glass
    add_bezel_ring_c(bm, (0.0, cy, cz + 0.0018), n_sc, 0.0312, 0.0355, 0.011, mat_idx=4, segs=56)
    add_bezel_ring_c(bm, (0.0, cy, cz - 0.0032), n_sc, 0.0326, 0.0342, 0.0055, mat_idx=1, segs=56)
    add_textured_disc_c(bm, (0.0, cy, cz), n_sc, up_sc, 0.0320, mat_idx=2, segs=48)
    add_textured_disc_c(bm, (0.0, cy, cz - 0.0038), n_sc, up_sc, 0.0318, mat_idx=3, segs=44)

    return finalize_interior_part("Dash991__sport_chrono_clock", bm, mat_list, col, preserve_existing_uv=True)


def build_center_speaker_defrost(mats, col):
    """Sculpted matte-black central Sport Chrono tray with crisp twin slatted vents (img_031.jpg) & windshield defroster slots.
    (Center & Left/Right Burmester PR 682 speaker grilles are now modeled individually as dedicated 3D meshes!)"""
    bm = bmesh.new()
    mat_list = [mats["trim_1e0"], mats["burmester"], mats["silver_v08"], mats["trim_gloss_black"]]

    # Central sculpted matte-black island sitting cleanly on the curved dash crown (img_031.jpg!)
    y_mid = dash_top_y(0.0, 0.635)
    add_rbox(bm, cmat((0.0, y_mid + 0.0015, 0.635), (1, 0, 0), (0, 0.055, 0.998)), (0.148, 0.0045, 0.122), bevel=0.003, mat=0)
    # Twin flanking deeply-recessed swept boomerang/tapered slatted defrost vents hugging the Sport Chrono pod (img_031.jpg!)
    for side in (-1.0, 1.0):
        z_stations = [
            # (z, x_in, x_out)
            (0.532, 0.062, 0.118),
            (0.556, 0.056, 0.130),
            (0.592, 0.054, 0.136),
            (0.630, 0.056, 0.134),
            (0.664, 0.060, 0.122),
            (0.688, 0.066, 0.104),
        ]
        # Sculpted tapered dark recess trough following dash crown
        tr_secs = []
        for (zv, xi_a, xo_a) in z_stations:
            xi, xo = side * xi_a, side * xo_a
            yi = dash_top_y(xi, zv) + 0.0020
            yo = dash_top_y(xo, zv) + 0.0020
            ring = [
                (xi, yi + 0.0030, zv),
                (xo, yo + 0.0030, zv),
                (xo, yo - 0.0010, zv),
                (xi, yi - 0.0010, zv),
            ]
            if side < 0.0:
                ring = list(reversed(ring))
            tr_secs.append(ring)
        add_loft_solid_c(bm, tr_secs, mat_idx=3, cap_ends=True)

        # Crisp matte-black angled louvers trimmed cleanly to the curved boomerang outline (9 blades, img_031.jpg!)
        for k in range(9):
            t_k = (k + 0.5) / 9.0
            zs = 0.542 + t_k * 0.136
            # Piecewise linear interp along z_stations
            xi_k, xo_k = 0.056, 0.132
            for j in range(len(z_stations) - 1):
                z0, a0, b0 = z_stations[j]
                z1, a1, b1 = z_stations[j + 1]
                if z0 <= zs <= z1:
                    f = (zs - z0) / max(1e-6, z1 - z0)
                    xi_k = a0 + (a1 - a0) * f
                    xo_k = b0 + (b1 - b0) * f
                    break
            cx_k = side * 0.5 * (xi_k + xo_k)
            hw_k = max(0.010, 0.5 * (xo_k - xi_k) - 0.0035)
            ys = dash_top_y(cx_k, zs) + 0.0058
            add_rbox(bm, cmat((cx_k, ys, zs), (1, 0, 0), (0, 0.24, 0.97)),
                     (hw_k, 0.0016, 0.0034), bevel=0.0005, mat=0)

    # Sleek continuous flush curved windshield defroster channel tucked right along the front cowl lip
    # (matches real 991.1 img_032/034.jpg — eliminates the 10 protruding rectangular blocks!)
    n_df = 28
    df_outer_secs = []
    df_slot_secs = []
    for k in range(n_df):
        u = -1.0 + 2.0 * (k / (n_df - 1))
        dx = u * 0.485
        dz_c = dash_front_z_at_x(dx) - 0.015
        dy_c = dash_top_y(dx, dz_c)
        # Ultra-flush matte-black perimeter lip (8.4 mm fore-aft, only +0.8 mm above leather)
        df_outer_secs.append([
            (dx, dy_c - 0.0012, dz_c - 0.0042),
            (dx, dy_c + 0.0008, dz_c - 0.0040),
            (dx, dy_c + 0.0008, dz_c + 0.0040),
            (dx, dy_c - 0.0012, dz_c + 0.0042),
        ])
        # Slim recessed dark airflow channel inside the cowl lip (4.4 mm fore-aft)
        df_slot_secs.append([
            (dx, dy_c - 0.0008, dz_c - 0.0022),
            (dx, dy_c + 0.0011, dz_c - 0.0020),
            (dx, dy_c + 0.0011, dz_c + 0.0020),
            (dx, dy_c - 0.0008, dz_c + 0.0022),
        ])
    add_loft_solid_c(bm, df_outer_secs, mat_idx=0, cap_ends=True)
    add_loft_solid_c(bm, df_slot_secs, mat_idx=3, cap_ends=True)

    return finalize_interior_part("Dash991__center_speaker_defrost", bm, mat_list, col)


def build_burmester_dash_grilles(col):
    """Build 3 individually selectable, OEM-bound 3D PR 682 Burmester dashboard grilles matching real 2012 991.1 photos (img_086.jpg & img_077.jpg):
      1. `Dash991__burmester_center`        (991.552.151.015Q0 / 7PP.035.828.E) — flush matte-black micro-perforated mesh behind Sport Chrono
      2. `Dash991__burmester_tweeter_left`  (991.552.375.005Q0 / 7PP.035.399.B) — flush diagonal corner AMT tweeter mesh near left A-pillar
      3. `Dash991__burmester_tweeter_right` (991.552.376.005Q0 / 7PP.035.399.B) — flush diagonal corner AMT tweeter mesh near right A-pillar
    """
    bmats = build_burmester_materials()
    objs = []

    # 1. Center Dashboard Burmester Midrange Grille — FLUSH matte-black perforated trapezoid directly behind Sport Chrono (img_086.jpg!)
    bm_c = bmesh.new()
    y_spk = dash_top_y(0.0, 0.706) + 0.0056
    add_burmester_grille_geom(
        bm_c,
        center_car=(0.0, y_spk, 0.706),
        u_axis_car=(-1.0, 0.0, 0.0),
        v_axis_car=(0.0, 0.045, 0.999),
        half_w=0.044,
        half_h=0.026,
        skew_x=0.0,
        taper_top=0.22,
        taper_right=0.0,
        bezel_w=0.0028,
        bezel_depth=0.0018,
        dome_h=0.0007,
        include_rear_housing=False,
        include_logo_bar=False,
        mat_bezel=6,
        mat_mesh=4,
    )
    objs.append(finalize_interior_part("Dash991__burmester_center", bm_c, bmats, col, preserve_existing_uv=True))

    # 2 & 3. Left & Right Corner Dashboard Burmester AMT Ribbon Tweeter Grilles — FLUSH matte-black diagonal corner grilles (img_077.jpg & img_086.jpg!)
    for side, s_tag in ((+1.0, "left"), (-1.0, "right")):
        bm_t = bmesh.new()
        tx, tz = side * 0.576, 0.592
        ty = dash_top_y(tx, tz) + 0.0018
        yaw = side * 0.42
        u_t = (-math.cos(yaw), 0.0, -math.sin(yaw))
        v_t = (-math.sin(yaw), 0.05, math.cos(yaw))
        add_burmester_grille_geom(
            bm_t,
            center_car=(tx, ty, tz),
            u_axis_car=u_t,
            v_axis_car=v_t,
            half_w=0.026,
            half_h=0.046,
            skew_x=0.14 * side,
            taper_top=0.22,
            taper_right=0.08 * side,
            bezel_w=0.0030,
            bezel_depth=0.0018,
            dome_h=0.0006,
            include_rear_housing=False,
            include_logo_bar=False,
            mat_bezel=6,
            mat_mesh=4,
        )
        objs.append(finalize_interior_part(f"Dash991__burmester_tweeter_{s_tag}", bm_t, bmats, col, preserve_existing_uv=True))

    return objs


def _rounded_poly_2d(corners: list[tuple[float, float, float]], arc_segs: int = 8):
    """Build a smooth closed CCW 2D rounded-polygon perimeter + unit outward normals from (u, v, radius) corners."""
    n = len(corners)
    pts: list[tuple[float, float]] = []
    for i in range(n):
        u_prev, v_prev, _ = corners[(i - 1) % n]
        u_cur, v_cur, r = corners[i]
        u_next, v_next, _ = corners[(i + 1) % n]

        e1x, e1y = u_prev - u_cur, v_prev - v_cur
        e2x, e2y = u_next - u_cur, v_next - v_cur
        l1 = math.hypot(e1x, e1y)
        l2 = math.hypot(e2x, e2y)
        d1x, d1y = e1x / l1, e1y / l1
        d2x, d2y = e2x / l2, e2y / l2

        cos_a = max(-0.999, min(0.999, d1x * d2x + d1y * d2y))
        half_a = 0.5 * math.acos(cos_a)
        tan_h = math.tan(half_a)
        dist = min(r / max(1e-4, tan_h), l1 * 0.45, l2 * 0.45)
        r_eff = dist * tan_h

        t1x, t1y = u_cur + d1x * dist, v_cur + d1y * dist
        t2x, t2y = u_cur + d2x * dist, v_cur + d2y * dist

        bx, by = d1x + d2x, d1y + d2y
        bl = math.hypot(bx, by)
        bx, by = bx / max(1e-6, bl), by / max(1e-6, bl)
        c_dist = r_eff / max(1e-4, math.sin(half_a))
        cx, cy = u_cur + bx * c_dist, v_cur + by * c_dist

        a1 = math.atan2(t1y - cy, t1x - cx)
        a2 = math.atan2(t2y - cy, t2x - cx)
        da = a2 - a1
        while da <= -math.pi:
            da += 2.0 * math.pi
        while da > math.pi:
            da -= 2.0 * math.pi

        for k in range(arc_segs + 1):
            ang = a1 + da * (k / arc_segs)
            pts.append((cx + r_eff * math.cos(ang), cy + r_eff * math.sin(ang)))

    # Ensure CCW winding so right-hand normal (ty, -tx) points OUTWARD
    area2 = 0.0
    m = len(pts)
    for i in range(m):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % m]
        area2 += x0 * y1 - x1 * y0
    if area2 < 0.0:
        pts.reverse()

    norms: list[tuple[float, float]] = []
    for i in range(m):
        xp, yp = pts[(i - 1) % m]
        xn, yn = pts[(i + 1) % m]
        tx, ty = xn - xp, yn - yp
        tl = max(1e-8, math.hypot(tx, ty))
        norms.append((ty / tl, -tx / tl))
    return pts, norms


def _poly_u_span_at_v(pts: list[tuple[float, float]], v_query: float) -> tuple[float, float] | None:
    """Intersect horizontal line v = v_query with closed 2D polygon and return (u_min, u_max)."""
    hits = []
    m = len(pts)
    for i in range(m):
        u0, v0 = pts[i]
        u1, v1 = pts[(i + 1) % m]
        if (v0 <= v_query < v1) or (v1 <= v_query < v0):
            t = (v_query - v0) / (v1 - v0)
            hits.append(u0 + t * (u1 - u0))
    if len(hits) < 2:
        return None
    return min(hits), max(hits)


def _poly_v_span_at_u(pts: list[tuple[float, float]], u_query: float) -> tuple[float, float] | None:
    """Intersect vertical line u = u_query with closed 2D polygon and return (v_min, v_max)."""
    hits = []
    m = len(pts)
    for i in range(m):
        u0, v0 = pts[i]
        u1, v1 = pts[(i + 1) % m]
        if (u0 <= u_query < u1) or (u1 <= u_query < u0):
            t = (u_query - u0) / (u1 - u0)
            hits.append(v0 + t * (v1 - v0))
    if len(hits) < 2:
        return None
    return min(hits), max(hits)


def _sweep_closed_vent_ring(
    bm,
    origin_car: tuple[float, float, float],
    u_ax: tuple[float, float, float],
    v_ax: tuple[float, float, float],
    n_ax: tuple[float, float, float],
    pts_2d: list[tuple[float, float]],
    norms_2d: list[tuple[float, float]],
    prof_rn: list[tuple[float, float]],
    mat_idx: int,
):
    """Sweep a closed 2D profile [(dr, dn), ...] around a closed rounded-polygon loop in Car Space.
    `dn` moves along +n_ax (INTO dashboard, +Z).
    """
    ox, oy, oz = origin_car
    ux, uy, uz = u_ax
    vx, vy, vz = v_ax
    nx, ny, nz = n_ax

    m = len(pts_2d)
    p_cnt = len(prof_rn)
    rings = []
    for (dr, dn) in prof_rn:
        ring = []
        for i in range(m):
            pu, pv = pts_2d[i]
            nu, nv = norms_2d[i]
            u_w = pu + nu * dr
            v_w = pv + nv * dr
            px = ox + ux * u_w + vx * v_w + nx * dn
            py = oy + uy * u_w + vy * v_w + ny * dn
            pz = oz + uz * u_w + vz * v_w + nz * dn
            ring.append(bm.verts.new(cp(px, py, pz)))
        rings.append(ring)

    for j in range(p_cnt):
        r0 = rings[j]
        r1 = rings[(j + 1) % p_cnt]
        for i in range(m):
            inxt = (i + 1) % m
            try:
                f = bm.faces.new((r0[i], r0[inxt], r1[inxt], r1[i]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass


def build_air_vents_set(mats, col):
    """Authentic 2012 Porsche 991.1 Carrera S Rounded-Trapezoid / Slanted-Parallelogram Air Vents
    pixel-matched to real interior photos (img_025.jpg, img_029.jpg, img_033.jpg):
      1. Center Twin Vents: SINGLE unified inverted-trapezoid continuous satin-silver outer ring (wider at top,
         18-deg inward-slanted sides with lush 12.5mm lower corner fillets, NO vertical silver bars down the middle!),
         tapered matte-black dual-thumbwheel divider with white o/• icons, 3 trimmed louvers + rear vertical vanes per side.
      2. Driver Outer Left & Passenger Outer Right Vents: Sweeping asymmetric slanted rounded-parallelogram/trapezoid
         with continuous thin satin-silver ring, slanted inboard knurled thumbwheel bay (o/•), 3 trimmed louvers + chrome tab.
    """
    bm = bmesh.new()
    mat_list = [mats["trim_1e0"], mats["silver_v08"], mats["trim_gloss_black"]]

    def add_poly_vent_shell(origin_c, u_ax, v_ax, n_ax, pts_2d, norms_2d):
        """Swept matte-black outer housing, continuous thin beveled satin-silver perimeter bezel,
        chamfered matte-black inner funnel wall, and deep gloss-black throat backing cap."""
        ox, oy, oz = origin_c
        ux, uy, uz = u_ax
        vx, vy, vz = v_ax
        nx, ny, nz = n_ax

        # 1. Matte-black outer sculpted mounting collar seating cleanly into dash leather (zero edge gaps!)
        _sweep_closed_vent_ring(
            bm, origin_c, u_ax, v_ax, n_ax, pts_2d, norms_2d,
            [
                (-0.0045, 0.0185),
                (+0.0042, 0.0185),
                (+0.0042, 0.0032),
                (+0.0022, 0.0010),
                (-0.0020, 0.0010),
                (-0.0052, 0.0135),
            ],
            mat_idx=0,
        )
        # 2. Continuous thin beveled brushed Galvano Silver (V08) outer perimeter trim loop (img_029/033/025.jpg!)
        _sweep_closed_vent_ring(
            bm, origin_c, u_ax, v_ax, n_ax, pts_2d, norms_2d,
            [
                (-0.0017, +0.0018),
                (-0.0019, -0.0005),
                (-0.0008, -0.0016),
                (+0.0009, -0.0016),
                (+0.0019, -0.0004),
                (+0.0018, +0.0020),
            ],
            mat_idx=1,
        )
        # 3. Deep gloss-black recessed interior throat backing polygon
        back_verts = []
        for (pu, pv), (nu, nv) in zip(pts_2d, norms_2d):
            u_w = pu - nu * 0.0042
            v_w = pv - nv * 0.0042
            dn = 0.0145
            back_verts.append(bm.verts.new(cp(
                ox + ux * u_w + vx * v_w + nx * dn,
                oy + uy * u_w + vy * v_w + ny * dn,
                oz + uz * u_w + vz * v_w + nz * dn,
            )))
        try:
            f_bk = bm.faces.new(back_verts)
            f_bk.material_index = 2
            f_bk.smooth = False
        except ValueError:
            pass

    def add_louver_bay(origin_c, u_ax, v_ax, n_ax, pts_2d, u_clip_fn, v_levels, n_rear_vanes=4, tab_u_frac=0.5):
        """Populate a trapezoidal/parallelogram vent opening with 3 trimmed horizontal louvers,
        subtle rear vertical vanes, and a sculpted pill-shaped matte-black + chrome slider tab."""
        ox, oy, oz = origin_c
        ux, uy, uz = u_ax
        vx, vy, vz = v_ax
        nx, ny, nz = n_ax

        def loc_pt(u, v, dn):
            return (
                ox + ux * u + vx * v + nx * dn,
                oy + uy * u + vy * v + ny * dn,
                oz + uz * u + vz * v + nz * dn,
            )

        # Ensure right-handed orthonormal frame for add_rbox
        # cmat expects x_dir and z_dir; let's pass u_ax and n_ax directly (handles mirrored u_ax cleanly!)
        def rbox_local(u, v, dn, hu, hv, hn, mat, bevel=0.0004, pitch_tilt=0.0):
            # Keep cmat strictly right-handed with +Y up even when u_ax points toward -X (driver outer vent)
            x_d = u_ax if (u_ax[0] * n_ax[2] - u_ax[2] * n_ax[0]) >= 0.0 else (-u_ax[0], -u_ax[1], -u_ax[2])
            cp_t, sp_t = math.cos(pitch_tilt), math.sin(pitch_tilt)
            zd = (nx * cp_t + vx * sp_t, ny * cp_t + vy * sp_t, nz * cp_t + vz * sp_t)
            add_rbox(bm, cmat(loc_pt(u, v, dn), x_d, zd), (hu, hv, hn), bevel=bevel, mat=mat)

        # 1. Three crisp horizontal matte-black louver blades trimmed strictly inside the slanted walls!
        mid_span = None
        for idx_v, vl in enumerate(v_levels):
            sp = _poly_u_span_at_v(pts_2d, vl)
            if not sp:
                continue
            u0, u1 = u_clip_fn(vl, sp[0] + 0.0040, sp[1] - 0.0040)
            if u1 - u0 < 0.012:
                continue
            um = 0.5 * (u0 + u1)
            hu = 0.5 * (u1 - u0)
            rbox_local(um, vl, 0.0052, hu, 0.0014, 0.0052, mat=0, bevel=0.00035, pitch_tilt=-0.06)
            if idx_v == len(v_levels) // 2:
                mid_span = (u0, u1, vl)

        # 2. Subtle dark vertical rear vanes tucked behind the horizontal blades (visible in real_vents_zoom.jpg!)
        if mid_span:
            u0_m, u1_m, _ = mid_span
            for k in range(n_rear_vanes):
                frac = (k + 1.0) / (n_rear_vanes + 1.0)
                uq = u0_m + (u1_m - u0_m) * frac
                vsp = _poly_v_span_at_u(pts_2d, uq)
                if not vsp:
                    continue
                v0, v1 = vsp[0] + 0.0045, vsp[1] - 0.0045
                if v1 - v0 < 0.010:
                    continue
                rbox_local(uq, 0.5 * (v0 + v1), 0.0108, 0.0009, 0.5 * (v1 - v0), 0.0032, mat=0, bevel=0.0002)

            # 3. Sculpted pill-shaped matte-black directional tab with thin horizontal chrome highlight bar
            u_tab = u0_m + (u1_m - u0_m) * tab_u_frac
            v_tab = mid_span[2]
            rbox_local(u_tab, v_tab, 0.0018, 0.0085, 0.0040, 0.0042, mat=0, bevel=0.0014)
            rbox_local(u_tab, v_tab, -0.0022, 0.0076, 0.0011, 0.0009, mat=1, bevel=0.0004)

    def add_white_o_dot(p_o_c, p_dot_c, n_ax):
        """Tiny OEM white open ring 'o' (top) & solid dot '•' (bottom) beside each thumbwheel (img_033.jpg!)."""
        nx, ny, nz = n_ax
        # Bottom solid dot '•'
        p0 = (p_dot_c[0] + nx * 0.0004, p_dot_c[1] + ny * 0.0004, p_dot_c[2] + nz * 0.0004)
        p1 = (p_dot_c[0] - nx * 0.0007, p_dot_c[1] - ny * 0.0007, p_dot_c[2] - nz * 0.0007)
        add_cyl(bm, cp(*p0), cp(*p1), 0.00105, 0.00105, segs=12, mat=1)
        # Top open ring 'o' (silver disc + tiny concentric dark core)
        q0 = (p_o_c[0] + nx * 0.0004, p_o_c[1] + ny * 0.0004, p_o_c[2] + nz * 0.0004)
        q1 = (p_o_c[0] - nx * 0.0006, p_o_c[1] - ny * 0.0006, p_o_c[2] - nz * 0.0006)
        q2 = (p_o_c[0] - nx * 0.0008, p_o_c[1] - ny * 0.0008, p_o_c[2] - nz * 0.0008)
        add_cyl(bm, cp(*q0), cp(*q1), 0.00135, 0.00135, segs=12, mat=1)
        add_cyl(bm, cp(*q1), cp(*q2), 0.00072, 0.00072, segs=10, mat=0)

    # =========================================================================
    # 1. CENTER TWIN AC VENTS — Unified Inverted-Trapezoid Shield (img_029 & img_033!)
    # =========================================================================
    ctr_orig = (0.0, 0.8335, 0.3958)
    ctr_u, ctr_v, ctr_n = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    ctr_corners = [
        (+0.1145, +0.0255, 0.0065),  # Top-Left (+X)
        (-0.1145, +0.0255, 0.0065),  # Top-Right (-X)
        (-0.0975, -0.0260, 0.0125),  # Bottom-Right (-X) — sweeping Porsche lower curve!
        (+0.0975, -0.0260, 0.0125),  # Bottom-Left (+X)
    ]
    ctr_pts, ctr_norms = _rounded_poly_2d(ctr_corners, arc_segs=10)
    add_poly_vent_shell(ctr_orig, ctr_u, ctr_v, ctr_n, ctr_pts, ctr_norms)

    # Pure matte-black slightly-tapered center dual-thumbwheel divider (NO silver bars down the middle!)
    div_secs = []
    for dn in (0.0005, 0.0145):
        div_secs.append([
            (-0.0125, 0.8335 + 0.0245, 0.3958 + dn),
            (+0.0125, 0.8335 + 0.0245, 0.3958 + dn),
            (+0.0102, 0.8335 - 0.0245, 0.3958 + dn),
            (-0.0102, 0.8335 - 0.0245, 0.3958 + dn),
        ])
    add_loft_solid_c(bm, div_secs, mat_idx=0, cap_ends=True)
    # Recessed vertical thumbwheel slots + twin knurled matte-black vertical dials
    for sw in (-1.0, 1.0):
        add_rbox(bm, cmat((sw * 0.0044, 0.8335, 0.3982), (1, 0, 0), (0, 0, 1)), (0.0028, 0.0145, 0.0035), bevel=0.0005, mat=2)
        add_cyl(bm, cp(sw * 0.0044 - 0.0019, 0.8342, 0.3980), cp(sw * 0.0044 + 0.0019, 0.8342, 0.3980), 0.0092, 0.0092, segs=20, mat=0)
    add_white_o_dot((0.0, 0.8335 + 0.0178, 0.3958), (0.0, 0.8335 - 0.0178, 0.3958), ctr_n)

    # Left (+X) & Right (-X) center louver bays — 3 crisp blades trimmed strictly to the 18-deg inverted trapezoid!
    ctr_v_levels = (-0.0122, 0.0000, +0.0122)
    add_louver_bay(
        ctr_orig, ctr_u, ctr_v, ctr_n, ctr_pts,
        u_clip_fn=lambda vl, u0, u1: (max(u0, 0.0120 + 0.0012 * (vl / 0.025)), u1),
        v_levels=ctr_v_levels, n_rear_vanes=4, tab_u_frac=0.48,
    )
    add_louver_bay(
        ctr_orig, ctr_u, ctr_v, ctr_n, ctr_pts,
        u_clip_fn=lambda vl, u0, u1: (u0, min(u1, -0.0120 - 0.0012 * (vl / 0.025))),
        v_levels=ctr_v_levels, n_rear_vanes=4, tab_u_frac=0.52,
    )

    # =========================================================================
    # 2. OUTER LEFT (DRIVER +X) & OUTER RIGHT (PASSENGER -X) SLANTED TRAPEZOID VENTS
    #    Exact asymmetric mirror pair matched to real img_025.jpg (Driver) & img_033.jpg (Passenger)!
    # =========================================================================
    for side in (+1.0, -1.0):
        # Local +u ALWAYS points INBOARD toward center of car; -u points OUTBOARD toward the door!
        # Matches exact curvature of dash_rear_z_at_x (dZ/d|X| = +0.052 at |X|=0.568):
        # moving inboard decreases Z, so n_ax (into dash +Z) tilts slightly inboard!
        yaw = 0.058
        cs, sn = math.cos(yaw), math.sin(yaw)
        n_ax = (-side * sn, 0.0, cs)
        u_ax = (-side * cs, 0.0, -sn)
        v_ax = (0.0, 1.0, 0.0)

        cx = side * 0.568
        cy = 0.8175 if side > 0.0 else 0.8195
        cz = 0.4025 if side > 0.0 else 0.4015
        orig = (cx, cy, cz)

        # Sweeping slanted parallelogram-trapezoid (img_025 & img_033!):
        #   - Inboard edge (+u) slants OUTBOARD going down (~15 deg) housing the vertical thumbwheel!
        #   - Outboard edge (-u) slants OUTBOARD going down hugging the rounded outer dash corner!
        #   - Top edge gently slopes downward toward the door!
        out_corners = [
            (+0.0450, +0.0230, 0.0065),  # Top-Inboard
            (-0.0385, +0.0195, 0.0080),  # Top-Outboard (tucked under rounded dash shoulder)
            (-0.0510, -0.0225, 0.0095),  # Bottom-Outboard (flared toward door along silver trim)
            (+0.0345, -0.0215, 0.0085),  # Bottom-Inboard (slanted outboard going down!)
        ]
        o_pts, o_norms = _rounded_poly_2d(out_corners, arc_segs=10)
        add_poly_vent_shell(orig, u_ax, v_ax, n_ax, o_pts, o_norms)

        # Slanted inboard matte-black thumbwheel strip (tilted ~15 deg matching inboard wall!)
        def loc_o(u, v, dn):
            return (
                orig[0] + u_ax[0] * u + v_ax[0] * v + n_ax[0] * dn,
                orig[1] + u_ax[1] * u + v_ax[1] * v + n_ax[1] * dn,
                orig[2] + u_ax[2] * u + v_ax[2] * v + n_ax[2] * dn,
            )

        # Slanted thumbwheel housing loft inside the inboard edge of the silver ring
        tw_secs = []
        for dn in (0.0006, 0.0140):
            ring = [
                loc_o(+0.0425, +0.0205, dn),
                loc_o(+0.0300, +0.0205, dn),
                loc_o(+0.0205, -0.0195, dn),
                loc_o(+0.0325, -0.0195, dn),
            ]
            if side > 0.0:
                ring = list(reversed(ring))
            tw_secs.append(ring)
        add_loft_solid_c(bm, tw_secs, mat_idx=0, cap_ends=True)

        # Single vertical knurled matte-black thumbwheel tilted along the inboard bay
        tw_u, tw_v = 0.0315, 0.0005
        p_tw0 = loc_o(tw_u - 0.0019, tw_v, 0.0024)
        p_tw1 = loc_o(tw_u + 0.0019, tw_v, 0.0024)
        add_cyl(bm, cp(*p_tw0), cp(*p_tw1), 0.0086, 0.0086, segs=18, mat=0)
        add_white_o_dot(loc_o(0.0355, +0.0148, 0.0004), loc_o(0.0270, -0.0145, 0.0004), n_ax)

        # 3 crisp trimmed horizontal louver blades + 4 rear vertical vanes + chrome-accented tab
        def _outer_u_clip(vl, u0, u1):
            # Slanted inboard divider inner edge runs linearly from u=+0.0295@v=+0.020 to u=+0.0200@v=-0.020
            u_div = 0.02475 + 0.2375 * vl
            return (u0, min(u1, u_div - 0.0015))

        add_louver_bay(
            orig, u_ax, v_ax, n_ax, o_pts,
            u_clip_fn=_outer_u_clip,
            v_levels=(-0.0108, 0.0000, +0.0108),
            n_rear_vanes=4,
            tab_u_frac=0.50,
        )

    return finalize_interior_part("Dash991__air_vents_set", bm, mat_list, col)


def build_console_rear_ext_badge(mats, col):
    """Sleek rounded-dome 991.1 rear tunnel bridge matching real BR/970 photo (img_036.jpg)."""
    bm = bmesh.new()
    mat_list = [
        mats["leather_black"],
        mats["leather_platinum"],
        mats["trim_1e0"],
        mats["silver_v08"],
        mats["badge_911s"],
        mats["carpet_cabin"],
    ]

    # Rising sculpted SLIM OEM 991.1 HOLLOW Platinum Grey rear center console tunnel saddle matching real BR/970 photos (img_036/037.jpg!)
    # Matches the exact slim ~22-24 cm OEM width on top while clearing hidden BIW PDK knee (|X|<=0.174 below Y=0.408)!
    # Extends slightly forward to Z=-0.436 so it meets the front center armrest cleanly with ZERO triangular floor gap!
    # Station: (z, hw_base_out, hw_crown, y_bot, y_top, shell_th)
    z_stations = [
        (-0.436, 0.138, 0.104, 0.340, 0.498, 0.011),
        (-0.545, 0.146, 0.108, 0.362, 0.520, 0.011),
        (-0.655, 0.178, 0.114, 0.388, 0.538, 0.011),
        (-0.775, 0.180, 0.120, 0.408, 0.556, 0.011),
        (-0.840, 0.176, 0.118, 0.428, 0.552, 0.011),
        (-0.885, 0.160, 0.112, 0.458, 0.538, 0.011),
    ]
    n_arc = 15
    sections = []
    for z, hw_b, hw_c, y_bot, y_top, th in z_stations:
        outer_arc = []
        inner_arc = []
        for k in range(n_arc):
            ang = math.pi * (k / (n_arc - 1))
            ca, sa = math.cos(ang), math.sin(ang)
            # Crisp sleek Porsche vertical flanks tapering gracefully into rounded narrow top dome (img_036/037.jpg!)
            hw_k = hw_b * ((1.0 - sa) ** 1.15) + hw_c * (1.0 - (1.0 - sa) ** 1.15)
            ox = (1.0 if ca >= 0 else -1.0) * (abs(ca) ** 0.72) * hw_k
            oy = y_bot + (y_top - y_bot) * (sa ** 0.68)
            outer_arc.append((ox, oy, z))
            ix = ox * max(0.80, 1.0 - th / max(0.05, abs(ox))) if abs(ox) > 0.01 else ox
            iy = oy - th * (0.25 + 0.75 * sa)
            inner_arc.append((ix, iy, z))
        sections.append(outer_arc + list(reversed(inner_arc)))
    add_loft_solid_c(bm, sections, mat_idx=1, cap_ends=True)

    # Warm stone-grey carpeted lower side skirts wrapping cleanly along slim BIW tunnel base (img_036/037.jpg!)
    for side in (-1.0, 1.0):
        sk_secs = []
        for z, hw_b, _, y_bot, _, _ in z_stations[:4]:
            y_fl = 0.256 if z > -0.74 else 0.386
            x_in = side * (hw_b - 0.006)
            x_out = side * (hw_b + 0.005)
            ring = [(x_in, y_fl, z), (x_out, y_fl, z), (x_out, y_bot + 0.012, z), (x_in, y_bot + 0.012, z)]
            if side < 0.0:
                ring = list(reversed(ring))
            sk_secs.append(ring)
        add_loft_solid_c(bm, sk_secs, mat_idx=5, cap_ends=True)

    # Sculpted beveled oblong recessed storage tray flush in the rising slim Platinum Grey tunnel crown (img_036/037.jpg!)
    tray_m = cmat((0.0, 0.5355, -0.635), (1, 0, 0), (0, -0.155, 0.988))
    add_rbox(bm, tray_m, (0.032, 0.0045, 0.094), bevel=0.0042, mat=1)
    add_rbox(bm, cmat((0.0, 0.5385, -0.635), (1, 0, 0), (0, -0.155, 0.988)), (0.020, 0.0030, 0.078), bevel=0.0028, mat=2)
    # Subtle dark ribbed rubber tray liner
    for k in range(-1, 2):
        add_rbox(bm, cmat((k * 0.0075, 0.5412, -0.635), (1, 0, 0), (0, -0.155, 0.988)), (0.0012, 0.0006, 0.068), bevel=0.0003, mat=0)

    # Iconic 991.1 chrome "Carrera S" console script directly centered on the PDK gate apron (Z=0.168, equidistant between PDK bezel Z=0.184 & hazard/lock recess Z=0.151!)
    pl_c = (0.0, 0.5800, 0.168)
    pl_m = cmat(pl_c, (1, 0, 0), (0, 0.218, 0.976))
    hw_p, hh_p = 0.022, 0.0056
    # Ensure alpha channel of dash_badge_carrera_s_v3.png drives Principled BSDF Alpha (pure floating chrome script, zero box seam!)
    badge_mat = mats["badge_911s"]
    badge_mat.blend_method = "BLEND"
    nt = badge_mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    tex_n = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if bsdf and tex_n:
        nt.links.new(tex_n.outputs["Alpha"], bsdf.inputs["Alpha"])
    uv_layer = bm.loops.layers.uv.verify()
    v0 = bm.verts.new(pl_m @ Vector((-hw_p, 0.0005, -hh_p)))
    v1 = bm.verts.new(pl_m @ Vector((+hw_p, 0.0005, -hh_p)))
    v2 = bm.verts.new(pl_m @ Vector((+hw_p, 0.0005, +hh_p)))
    v3 = bm.verts.new(pl_m @ Vector((-hw_p, 0.0005, +hh_p)))
    f_pl = bm.faces.new((v0, v1, v2, v3))
    f_pl.material_index = 4
    f_pl.smooth = False
    for loop, uv in zip(f_pl.loops, ((1.0, 0.0), (0.0, 0.0), (0.0, 1.0), (1.0, 1.0))):
        loop[uv_layer].uv = uv

    return finalize_interior_part("Dash991__console_rear_ext_badge", bm, mat_list, col, preserve_existing_uv=True)


def build_cupholder_retractable(mats, col):
    """2012 Porsche 991.1 Glovebox-Top Retractable Dual Cupholder in CLOSED OEM state (991.552.194.01V08).

    Flush-mounted brushed Galvano Silver (V08) cover trim door spanning cleanly from the outer right
    upper-dash edge (`X=-0.618`) to the PCM 3.1 bezel (`X=-0.1035`), with the matte-black cupholder
    cassette housing stowed behind it (`Z <= 0.4155`) and lower seam seal meeting the glovebox cleanly.
    """
    bm = bmesh.new()
    mat_list = [mats["trim_1e0"], mats["silver_v08"], mats["rubber_seal"], mats["leather_platinum"]]
    add_cupholder_991_geom(
        bm,
        center_front_car=(-0.360, 0.755, 0.390),
        closed=True,
        x_span_closed=(-0.618, -0.128),
        mat_black=0,
        mat_silver=1,
        mat_dark=2,
    )
    # Subtle Platinum Grey leather lower transition lip closing the thin shadow slot above the glovebox lid!
    add_rbox(bm, cmat((-0.373, 0.735, 0.394), (1, 0, 0), (0, 0, 1)), (0.244, 0.006, 0.010), bevel=0.002, mat=3)
    return finalize_interior_part("Dash991__cupholder_retractable", bm, mat_list, col)


def build_all(mats, col):
    objs = [
        build_upper_dash_leather(mats, col),
        build_instrument_hood_bezel(mats, col),
        build_cluster_5dial_s(mats, col),
        build_sport_chrono_clock(mats, col),
        build_center_speaker_defrost(mats, col),
        *build_burmester_dash_grilles(col),
        build_air_vents_set(mats, col),
        build_cupholder_retractable(mats, col),
        build_console_rear_ext_badge(mats, col),
    ]
    biw_bvhs = load_biw_bvhs()
    for o in objs:
        if o.name == "Dash991__upper_dash_leather":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (-math.copysign(0.75, x), -0.15, -0.65),
                step=0.003, pad_margin=0.0025, max_iters=24, smooth_rings=2,
            )
        elif o.name == "Dash991__console_rear_ext_badge":
            def _tun_esc(x, y, z, bn):
                if abs(x) < 0.08:
                    return (0.0, 1.0, 0.0)
                return (math.copysign(0.65, x), 0.76, 0.0)
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=_tun_esc,
                step=0.003, pad_margin=0.0025, max_iters=32, smooth_rings=2,
            )
    return objs


if __name__ == "__main__":
    run_7view_interior_pipeline(
        slug="dash_upper",
        glb_filename="int-dash-upper-991.glb",
        build_fn=build_all,
        context_glb=FLAT_SIX_991_DIR / "shared-console-991.glb",
        symmetry_axis=None,
        hero_az_grid=list(range(-180, 180, 20)),
        hero_el_grid=(12, 22, 32),
    )
