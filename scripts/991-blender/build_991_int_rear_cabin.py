# -*- coding: utf-8 -*-
"""Build 991.1 Carrera S 2+2 Rear Seats, Rear Quarter Panels (PR 682 Burmester) & Parcel Shelf.

Follows full 7-view `blender-ref-modeling` pipeline (`audit | fit | fitfast | all | export`)
using `C:/Users/Admin/Pictures/991_interior_stage2_7views/rear_cabin/` + steering-wheel-calibrated
BR/970 Black & Platinum Grey Nappa leather.

Exports `.local/garage-models/991/int-rear-cabin-991.glb` in exact 1:1 991.1 Car Space.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import cmat, cp
from build_991_burmester_grilles import add_burmester_grille_geom, build_burmester_materials
from int991_common import (
    add_loft_solid_c,
    add_rbox,
    add_tube_c,
    finalize_interior_part,
    run_7view_interior_pipeline,
)
from biw_clearance_lib import clear_obj_against_biw, load_biw_bvhs


def build_seat_cushions_2plus2(mats, col):
    """Sculpted 991.1 2+2 bucket rear cushions + plump lower ISOFIX bolsters + stone-grey carpeted bench plinth (img_036/037.jpg)."""
    bm = bmesh.new()
    mat_list = [
        mats["leather_platinum"],
        mats["leather_black"],
        mats["trim_1e0"],
        mats["carpet_cabin"],
        mats["stitch_light"],
    ]

    for side in (-1.0, 1.0):
        # Strictly outside rising BIW floorpan_tunnel (|X|<=0.161@Z=-0.50 -> 0.200@Z=-0.81) & inboard of quarter wall (|X|<=0.562)!
        nz, nx = 14, 18
        sections = []

        def cush_y(tx_v: float, tz_v: float) -> float:
            # Plump rolled front thigh nose + deep sculpted center seat bucket + gentle side bolsters (img_036.jpg)
            front_roll = -0.024 * ((1.0 - min(1.0, tz_v / 0.14)) ** 2.0) if tz_v < 0.14 else 0.0
            thigh_rise = 0.052 * ((1.0 - tz_v) ** 1.35)
            bolster = 0.044 * (abs(tx_v) ** 2.2)
            center_dip = -0.020 * math.cos(tx_v * math.pi * 0.5) * math.sin(tz_v * math.pi)
            return 0.432 + thigh_rise + bolster + center_dip + front_roll - 0.008 * tz_v

        for iz in range(nz):
            tz = iz / (nz - 1)
            # Sweeps cleanly back to Z=-0.880 (sealing flush against lower lumbar bulkhead with zero dark slit!)
            z = -0.502 - tz * 0.378
            # Inner edge hugs the TRUE SLIM OEM rear tunnel (0.144 at front -> 0.170 at rear); wide plush 2+2 bucket cushions (img_036/037.jpg!)
            x_in_a = 0.144 + 0.026 * (tz ** 0.85)
            x_out_a = 0.558 - 0.018 * (tz ** 1.3)
            xc = side * 0.5 * (x_in_a + x_out_a)
            hw = 0.5 * (x_out_a - x_in_a)
            # Base clears BIW floor step (Y>=0.384) & rises cleanly over rear bulkhead ramp (Y>=0.485 at Z=-0.880)!
            rear_step = max(0.0, (tz - 0.68) / 0.32)
            y_base = 0.384 + 0.032 * tz + 0.085 * (rear_step ** 1.3)
            top_pts, bot_pts = [], []
            for ix in range(nx):
                tx = -1.0 + 2.0 * (ix / (nx - 1))
                x = xc + tx * hw
                y_top = cush_y(tx, tz) + 0.022 * (rear_step ** 1.4)
                top_pts.append((x, y_top, z))
                bot_pts.append((x, min(y_top - 0.012, y_base), z))
            sections.append(top_pts + list(reversed(bot_pts)))
        add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

        # Authentic curved U-shaped seat-pan stitch seam (light platinum thread hugging the bucket dish — img_036/037.jpg!)
        u_pts = []
        for k in range(15):
            u = -1.0 + 2.0 * (k / 14.0)
            tx_u = 0.64 * u
            tz_u = 0.44 + 0.20 * (1.0 - u * u)
            x_in_u = 0.144 + 0.026 * (tz_u ** 0.85)
            x_out_u = 0.558 - 0.018 * (tz_u ** 1.3)
            xc_u = side * 0.5 * (x_in_u + x_out_u)
            hw_u = 0.5 * (x_out_u - x_in_u)
            u_pts.append(cp(xc_u + tx_u * hw_u, cush_y(tx_u, tz_u) + 0.0007, -0.502 - tz_u * 0.378))
        add_tube_c(bm, u_pts, 0.00075, segs=6, mat=4)

        # Plump rounded Platinum Grey lower ISOFIX bolster pillow seated snugly at rear cushion/lumbar seam (Z=-0.858, Y=0.498!)
        xc_b = side * 0.360
        add_rbox(bm, cmat((xc_b, 0.498, -0.858), (1, 0, 0), (0, 0.26, 0.966)), (0.184, 0.042, 0.024), bevel=0.018, mat=0)
        # Subtle circular ISOFIX trim buttons near inner & outer lower corners of the bolster (img_036/092.jpg)
        for bx_off in (-0.145, +0.145):
            add_rbox(bm, cmat((xc_b + bx_off, 0.486, -0.834), (1, 0, 0), (0, 0.26, 0.966)), (0.007, 0.007, 0.002), bevel=0.003, mat=4)

        # Stone-grey carpeted lower bench plinth strictly FORWARD of BIW rear floor step & outboard of slim tunnel (|X|>=0.170)!
        add_rbox(bm, cmat((side * 0.362, 0.322, -0.624), (1, 0, 0), (0, 0, 1)), (0.186, 0.062, 0.118), bevel=0.014, mat=3)

    return finalize_interior_part("Rear991__seat_cushions_2plus2", bm, mat_list, col)


def build_seat_backrests_2plus2(mats, col):
    """Authentic 991.1 2+2 plush rounded folding backrests + visible stone-grey carpeted lumbar band + glossy black center hinge (img_036/037/092.jpg)."""
    bm = bmesh.new()
    mat_list = [
        mats["leather_platinum"],
        mats["carpet_dark"],
        mats["trim_1e0"],
        mats["carpet_cabin"],
        mats["stitch_light"],
        mats["trim_gloss_black"],
    ]

    # Iconic warm stone-grey carpeted lumbar bulkhead band cleanly visible between lower ISOFIX bolster (Y<=0.53) and folding backrests (Y>=0.578)
    # Positioned strictly forward of BIW rear bulkhead/engine cradle (Z_max=-0.960@Y>0.50, Z_max=-0.863@Y<0.50)!
    add_rbox(bm, cmat((0.0, 0.562, -0.892), (1, 0, 0), (0, +0.26, 0.965)), (0.515, 0.052, 0.018), bevel=0.008, mat=3)

    for side in (-1.0, 1.0):
        # Plush rounded folding backrest pillow from Y=0.580 up to Y=0.868 (strictly forward of BIW rear bulkhead Z=-1.032!)
        xc = side * 0.266
        ny, nx = 16, 18
        sections = []

        def back_z(tx_v: float, ty_v: float) -> float:
            zf = -0.892 - ty_v * 0.088
            # Smooth rounded pillow crown at top/bottom/sides (zero flat cardboard box edges!)
            edge_y = math.sin(max(0.04, min(0.96, ty_v)) * math.pi) ** 0.42
            edge_x = math.cos(tx_v * math.pi * 0.5) ** 0.35
            bolster_z = 0.028 * (abs(tx_v) ** 2.2) * edge_y
            # 3 plush horizontal pleated center pads matching img_036/037/092.jpg
            pleat_z = 0.008 * abs(math.sin(ty_v * math.pi * 3.0)) * (1.0 - 0.85 * tx_v * tx_v) * edge_y
            pillow_z = 0.016 * edge_x * edge_y
            return zf + bolster_z + pleat_z + pillow_z

        for iy in range(ny):
            ty = iy / (ny - 1)
            y = 0.580 + ty * 0.288
            # Softly rounded top & bottom corners
            corner_w = 1.0 - 0.08 * ((2.0 * ty - 1.0) ** 4.0)
            hw = 0.252 * corner_w - 0.014 * (ty ** 2.0)
            thick = 0.042 * (0.65 + 0.35 * math.sin(max(0.05, min(0.95, ty)) * math.pi) ** 0.4)
            front_pts, back_pts = [], []
            for ix in range(nx):
                tx = -1.0 + 2.0 * (ix / (nx - 1))
                x = xc + tx * hw
                zf_pt = back_z(tx, ty)
                front_pts.append((x, y, zf_pt))
                # Clamp back face strictly forward of BIW rear bulkhead (Z>=-1.018)
                back_pts.append((x, y, max(-1.018, -0.892 - ty * 0.088 - thick)))
            sections.append(front_pts + list(reversed(back_pts)))
        add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

        # Crisp subtle recessed pleat stitch grooves (light platinum thread, NOT thick dark black wires — img_036.jpg!)
        for ty_p in (0.333, 0.667):
            yp = 0.580 + ty_p * 0.288
            cw_p = 1.0 - 0.08 * ((2.0 * ty_p - 1.0) ** 4.0)
            hw_p = 0.252 * cw_p - 0.014 * (ty_p ** 2.0)
            pts = [cp(xc + tx * 0.64 * hw_p, yp, back_z(tx * 0.64, ty_p) + 0.0005) for tx in [-1.0 + 2.0 * (k / 12.0) for k in range(13)]]
            add_tube_c(bm, pts, 0.0008, segs=6, mat=4)
        for tx_s in (-0.66, 0.66):
            pts = [
                cp(
                    xc + tx_s * (0.252 * (1.0 - 0.08 * ((2.0 * ty_v - 1.0) ** 4.0)) - 0.014 * (ty_v ** 2.0)),
                    0.580 + ty_v * 0.288,
                    back_z(tx_s, ty_v) + 0.0005,
                )
                for ty_v in [0.05 + 0.90 * (k / 12.0) for k in range(13)]
            ]
            add_tube_c(bm, pts, 0.0008, segs=6, mat=4)

        # Dark charcoal carpeted hard-shell folding backrest back panel (strictly forward of BIW Z=-1.032!)
        add_rbox(
            bm,
            cmat((xc, 0.724, -0.976), (1, 0, 0), (0, +0.28, 0.960)),
            (0.214, 0.132, 0.008),
            bevel=0.005,
            mat=1,
        )
        # Top black folding release pull-latch
        add_rbox(bm, cmat((xc + side * 0.135, 0.868, -0.986), (1, 0, 0), (0, 0, 1)), (0.030, 0.008, 0.018), bevel=0.003, mat=2)

    # Iconic sculpted glossy-black center backrest hinge pivot bracket right above the rear tunnel dome (img_036/092.jpg!)
    add_rbox(bm, cmat((0.0, 0.592, -0.882), (1, 0, 0), (0, +0.24, 0.970)), (0.021, 0.032, 0.022), bevel=0.010, mat=5)

    return finalize_interior_part("Rear991__seat_backrests_2plus2", bm, mat_list, col)


def build_rear_parcel_shelf(mats, col):
    """Clean black Alcantara/carpet rear parcel shelf + raised rear bolster wall sealing behind backrests (img_092.jpg!)."""
    bm = bmesh.new()
    mat_list = [mats["carpet_dark"], mats["alcantara_dark"], mats["trim_1e0"], mats["silver_v08"]]

    nz = 14
    sections = []
    for iz in range(nz):
        tz = iz / (nz - 1)
        # Rests cleanly ABOVE BIW rear engine deck (Y_max=0.790 across Z=[-1.44,-0.96]) & ahead of BIW rear vertical wall (Z=-1.44)!
        z = -1.005 - tz * 0.430
        hw = 0.498 - 0.118 * (tz ** 1.30)
        y_bot = 0.802 + 0.028 * tz
        y_top = 0.854 + 0.032 * tz
        sec = [
            (-hw, y_bot, z),
            (hw, y_bot, z),
            (hw, y_top + 0.016, z),
            (hw * 0.76, y_top + 0.012, z),
            (hw * 0.68, y_top, z),
            (-hw * 0.68, y_top, z),
            (-hw * 0.76, y_top + 0.012, z),
            (-hw, y_top + 0.016, z),
        ]
        sections.append(sec)
    add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

    # Raised plump black Alcantara rear parcel shelf bolster cleanly ahead of BIW rear bulkhead lip (Z>=-1.438!)
    add_rbox(bm, cmat((0.0, 0.910, -1.402), (1, 0, 0), (0, -0.10, 0.995)), (0.405, 0.040, 0.036), bevel=0.018, mat=1)

    # Rear parcel shelf child-seat top-tether anchor caps
    for side in (-1.0, 1.0):
        add_rbox(bm, cmat((side * 0.345, 0.870, -1.165), (1, 0, 0), (0, -0.09, 0.996)),
                 (0.022, 0.004, 0.026), bevel=0.002, mat=2)
        add_rbox(bm, cmat((side * 0.390, 0.888, -1.385), (1, 0, 0), (0, -0.09, 0.996)),
                 (0.018, 0.004, 0.022), bevel=0.002, mat=2)

    # Real 991.1 Sound Symposer cabin acoustic outlet sits concealed underneath the rear-window Alcantara bolster
    # as a flush snap-in open-mouth collar on the BIW pocket deck (X=+0.265, Y=0.857..0.869, Z=-1.485, matching
    # real rear-window disassembly photos — no protruding surface louver block on top of the bolster!).

    return finalize_interior_part("Rear991__rear_parcel_shelf", bm, mat_list, col)


def build_quarter_panels_burmester(mats, col):
    """Sculpted 991.1 Coupe rear quarter panels with black stitched upper beltline & Platinum Grey lower armrest wall (img_036/037.jpg)."""
    bm = bmesh.new()
    mat_list = [
        mats["leather_platinum"],
        mats["leather_black"],
        mats["stitch_light"],
        mats["carpet_cabin"],
        mats["trim_1e0"],
    ]

    for side in (-1.0, 1.0):
        nz = 16
        sections_lo, sections_hi = [], []
        stitch_pts = []
        for iz in range(nz):
            tz = iz / (nz - 1)
            # Starts seamlessly at B-pillar seam (Z=-0.492) and sweeps cleanly to rear parcel bolster (Z=-1.120)
            z = -0.492 - tz * 0.628
            # Slim 16mm OEM molded trim backing strictly inboard of BIW rear wheel housings & strut towers!
            x_in_lo = side * (0.584 - 0.056 * (tz ** 1.35))
            x_out = x_in_lo + side * 0.016
            x_in_arm = side * (0.556 - 0.042 * (tz ** 1.35))
            rear_sweep = max(0.0, (tz - 0.56) / 0.44)
            y_bot = 0.365 + 0.058 * tz + 0.390 * (rear_sweep ** 1.25)
            y_mid = max(y_bot + 0.032, 0.778 + 0.026 * tz)
            y_top = 0.896 - 0.008 * tz

            sec_lo = [
                (x_out, y_bot, z),
                (x_in_lo, y_bot, z),
                (x_in_arm, max(y_bot + 0.012, min(y_mid - 0.015, 0.545 + 0.035 * tz)), z),
                (x_in_lo, y_mid, z),
                (x_out, y_mid, z),
            ]
            if side < 0:
                sec_lo = list(reversed(sec_lo))
            sections_lo.append(sec_lo)

            sec_hi = [
                (x_out, y_mid - 0.005, z),
                (x_in_lo, y_mid - 0.005, z),
                (x_in_lo + side * 0.018, y_top, z),
                (x_out, y_top, z),
            ]
            if side < 0:
                sec_hi = list(reversed(sec_hi))
            sections_hi.append(sec_hi)

            # Iconic light-platinum contrast stitching hugging the black Nappa upper beltline roll (img_036/037/092.jpg!)
            if 0.02 <= tz <= 0.90:
                stitch_pts.append(cp(x_in_lo + side * 0.006, y_mid + 0.072, z))

        add_loft_solid_c(bm, sections_lo, mat_idx=0, cap_ends=True)
        add_loft_solid_c(bm, sections_hi, mat_idx=1, cap_ends=True)
        if len(stitch_pts) >= 2:
            add_tube_c(bm, stitch_pts, 0.0009, segs=6, mat=2)

    return finalize_interior_part("Rear991__quarter_panels_burmester", bm, mat_list, col)


def build_burmester_rear_grilles(col):
    """Build 3 individually selectable, OEM-bound 3D PR 682 Burmester rear cabin components matching real 2012 991.1 photos (img_036/037/092.jpg):
      1. `Rear991__burmester_quarter_left`  (991.555.049.001E0 / 7PP.035.415.B) — 100% unclipped flush honeycomb grille aligned to quarter wall slope
      2. `Rear991__burmester_quarter_right` (991.555.050.001E0 / 7PP.035.415.B) — 100% unclipped flush honeycomb grille aligned to quarter wall slope
      3. `Rear991__burmester_subwoofer`     (991.555.465.001E0 / 991.645.551.00) — hidden OEM 300W acoustic enclosure tucked cleanly beneath rear shelf
    """
    bmats = build_burmester_materials()
    objs = []

    # 1 & 2. Left & Right Rear Quarter-Panel Burmester Surround Grilles — EXACTLY aligned to quarter wall yaw & roll (ZERO wall clipping!)
    # Quarter inner wall at z=-0.685 (tz=0.307), y=0.680 has exact surface |X|=0.5625, dx/dz = +side*0.078 (widens forward!), dx/dy = +side*0.098!
    for side, s_tag in ((+1.0, "left"), (-1.0, "right")):
        bm_q = bmesh.new()
        gx = side * 0.5588  # cleanly 3.5 mm proud of exact quarter wall surface (0.5625) so 100% of bezel + mesh is crisp & unclipped!
        gy, gz = 0.680, -0.685
        # u points along wall (+Z forward on left, -Z aft on right) with EXACT wall dx/dz=+0.078 + subtle upward beltline tilt (+0.11)!
        # Check cross product u x v: on left (side=+1), (+0.078, +0.11, +0.991) x (+0.098, +0.995, 0) = (-0.986, +0.097, +0.067) -> points INBOARD (-X)!
        # On right (side=-1), (+0.078, -0.11, -0.991) x (-0.098, +0.995, 0) = (+0.986, +0.097, +0.067) -> points INBOARD (+X)!
        u_q = (0.078, side * 0.11, side * 0.991)
        v_q = (side * 0.098, 0.995, 0.0)
        add_burmester_grille_geom(
            bm_q,
            center_car=(gx, gy, gz),
            u_axis_car=u_q,
            v_axis_car=v_q,
            half_w=0.074,
            half_h=0.044,
            skew_x=0.14 * side,
            taper_top=0.10,
            taper_right=0.22 * side,
            bezel_w=0.0055,
            bezel_depth=0.0028,
            dome_h=0.0012,
            include_rear_housing=False,
            include_logo_bar=False,
            mat_bezel=5,
            mat_mesh=4,
        )
        objs.append(finalize_interior_part(f"Rear991__burmester_quarter_{s_tag}", bm_q, bmats, col, preserve_existing_uv=True))

    # 3. OEM 300W Active Burmester Subwoofer Enclosure — tucked cleanly ABOVE BIW engine deck (Y_max=0.790) under parcel shelf!
    bm_s = bmesh.new()
    add_rbox(bm_s, cmat((0.0, 0.818, -1.235), (1, 0, 0), (0, -0.07, 0.998)), (0.140, 0.018, 0.074), bevel=0.004, mat=3)
    add_rbox(bm_s, cmat((0.0, 0.836, -1.235), (1, 0, 0), (0, -0.07, 0.998)), (0.106, 0.003, 0.054), bevel=0.0015, mat=4)
    objs.append(finalize_interior_part("Rear991__burmester_subwoofer", bm_s, bmats, col))

    return objs


def build_seatbelts_rear(mats, col):
    """Authentic 991.1 rear seatbelts hugging outer backrest bolsters + tunnel-side recessed red buckles (img_036/037/092.jpg!)."""
    bm = bmesh.new()
    mat_list = [mats["belt_webbing"], mats["trim_1e0"], mats["buckle_red"], mats["silver_v08"]]

    for side in (-1.0, 1.0):
        # Upper C-pillar belt exit slot bezel
        add_rbox(bm, cmat((side * 0.486, 0.876, -1.018), (1, 0, 0), (0, 0.15, 0.988)), (0.026, 0.009, 0.016), bevel=0.003, mat=1)

        # Thin flat satin-black webbing draping snugly down the outer rounded backrest bolster (img_036/037.jpg)
        belt_pts = [
            (side * 0.482, 0.866, -1.004),
            (side * 0.468, 0.782, -0.968),
            (side * 0.456, 0.680, -0.930),
            (side * 0.448, 0.585, -0.896),
            (side * 0.452, 0.495, -0.876),
        ]
        strap_secs = []
        for (bx, by, bz) in belt_pts:
            strap_secs.append([
                (bx - 0.021, by, bz - 0.0012),
                (bx + 0.021, by, bz - 0.0012),
                (bx + 0.021, by, bz + 0.0012),
                (bx - 0.021, by, bz + 0.0012),
            ])
        add_loft_solid_c(bm, strap_secs, mat_idx=0, cap_ends=True)

        # Sleek tapered black-and-chrome seatbelt latch tongue resting cleanly on outer belt at mid-lower height (img_036/037.jpg!)
        add_rbox(bm, cmat((side * 0.451, 0.562, -0.888), (1, 0, 0), (0, +0.26, 0.965)), (0.024, 0.014, 0.0045), bevel=0.002, mat=1)
        add_rbox(bm, cmat((side * 0.451, 0.542, -0.882), (1, 0, 0), (0, +0.26, 0.965)), (0.015, 0.013, 0.0020), bevel=0.0008, mat=3)

        # Iconic 991.1 RED-BUTTON SEATBELT BUCKLES RECESSED TIGHTLY ON THE SIDES OF THE SLIM REAR TUNNEL (img_036/037.jpg!)
        # Mounted cleanly outside the slimmed BIW rear tunnel (|X|<=0.124 top @ Z=-0.75) right on the tunnel cheek!
        bk_c = (side * 0.144, 0.534, -0.752)
        bk_x = (side * 0.55, 0.72, 0.42)
        bk_z = (-side * 0.62, 0.68, -0.39)
        bk_m = cmat(bk_c, bk_x, bk_z)
        # Molded black recessed pocket surround + buckle housing + crisp bright Porsche red release button!
        add_rbox(bm, bk_m, (0.022, 0.028, 0.011), bevel=0.0040, mat=1)
        add_rbox(bm, cmat((side * 0.149, 0.541, -0.742), bk_x, bk_z), (0.015, 0.020, 0.010), bevel=0.0026, mat=1)
        add_rbox(bm, cmat((side * 0.154, 0.549, -0.731), bk_x, bk_z), (0.0120, 0.009, 0.0090), bevel=0.0018, mat=2)

    return finalize_interior_part("Rear991__seatbelts_rear", bm, mat_list, col)


def build_all(mats, col):
    objs = [
        build_seat_cushions_2plus2(mats, col),
        build_seat_backrests_2plus2(mats, col),
        build_rear_parcel_shelf(mats, col),
        build_quarter_panels_burmester(mats, col),
        *build_burmester_rear_grilles(col),
        build_seatbelts_rear(mats, col),
    ]
    biw_bvhs = load_biw_bvhs()
    for o in objs:
        if o.name == "Rear991__seat_cushions_2plus2":
            def _cush_esc(x, y, z, bn):
                if "floorpan_tunnel" in bn:
                    return (math.copysign(0.55, x) if abs(x) < 0.24 else 0.0, 0.85, 0.15)
                return (0.0, 0.35, 0.94)
            clear_obj_against_biw(o, biw_bvhs, _cush_esc, step=0.0035, pad_margin=0.0025, max_iters=32, smooth_rings=2)
        elif o.name == "Rear991__seat_backrests_2plus2":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (0.0, 0.12, 0.99),
                step=0.0035, pad_margin=0.0025, max_iters=32, smooth_rings=2,
            )
        elif o.name in ("Rear991__rear_parcel_shelf", "Rear991__burmester_subwoofer"):
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (0.0, 0.88, 0.48 if z < -1.42 else 0.12),
                step=0.0035, pad_margin=0.0025, max_iters=32, smooth_rings=2,
            )
        elif o.name == "Rear991__quarter_panels_burmester":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (-math.copysign(0.82, x), 0.28, 0.50),
                step=0.004, pad_margin=0.0025, max_iters=64, smooth_rings=1,
            )
        elif o.name == "Rear991__seatbelts_rear":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (math.copysign(0.55, x), 0.82, 0.15),
                step=0.003, pad_margin=0.0025, max_iters=24, smooth_rings=1,
            )
    return objs


if __name__ == "__main__":
    run_7view_interior_pipeline(
        slug="rear_cabin",
        glb_filename="int-rear-cabin-991.glb",
        build_fn=build_all,
        context_glb=None,
        symmetry_axis="X",
        hero_az_grid=list(range(-180, 180, 20)),
        hero_el_grid=(14, 24, 34),
    )
