# -*- coding: utf-8 -*-
"""Build 991.1 Coupe Sculpted Alcantara Headliner, Flush A/B/C Pillars, Visors, Carrera S Sills, 2+2 Carpets & 145L Frunk Tub.

Frames the PR 651 electric sunroof aperture (`int-sunroof-991.glb`) with a full contoured charcoal
Alcantara headliner shell and flat-faced OEM-profile A/B/C pillar trim panels (eliminating tubular
roll-cage silhouettes), strictly tucked inside the 991.1 Coupe greenhouse with zero interior clashes.

Follows full 7-view `blender-ref-modeling` pipeline (`audit | fit | fitfast | all | export`)
using `C:/Users/Admin/Pictures/991_interior_stage2_7views/cabin_liner/` + steering-wheel-calibrated
Alcantara, carpet & brushed stainless materials.

Exports `.local/garage-models/991/int-cabin-liner-991.glb` in exact 1:1 991.1 Car Space.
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
from int991_common import (
    add_cyl,
    add_loft_solid_c,
    add_rbox,
    add_textured_quad_c,
    add_tube_c,
    finalize_interior_part,
    run_7view_interior_pipeline,
)
from biw_clearance_lib import bl_to_car, car_to_bl, clear_obj_against_biw, load_biw_bvhs, load_ext_hood_bvh


def _add_shell_grid(
    bm: bmesh.types.BMesh,
    grid_a: list[list[tuple[float, float, float]]],
    grid_b: list[list[tuple[float, float, float]]],
    mat_idx: int = 0,
    mat_back: int | None = None,
):
    """Build a closed, manifold, smooth-shaded contoured automotive trim panel from two matching (nu x nv) grids.
    Optional `mat_back` assigns matte-black backing to the outward-facing (`grid_b`) exterior surface.
    """
    nu = len(grid_a)
    nv = len(grid_a[0])
    va = [[bm.verts.new(cp(x, y, z)) for (x, y, z) in row] for row in grid_a]
    vb = [[bm.verts.new(cp(x, y, z)) for (x, y, z) in row] for row in grid_b]
    front_faces = []
    back_faces = []
    edge_faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            front_faces.append(bm.faces.new((va[i][j], va[i + 1][j], va[i + 1][j + 1], va[i][j + 1])))
            back_faces.append(bm.faces.new((vb[i][j], vb[i][j + 1], vb[i + 1][j + 1], vb[i + 1][j])))
    # Perimeter edge walls
    for j in range(nv - 1):
        edge_faces.append(bm.faces.new((va[0][j], va[0][j + 1], vb[0][j + 1], vb[0][j])))
        edge_faces.append(bm.faces.new((va[-1][j + 1], va[-1][j], vb[-1][j], vb[-1][j + 1])))
    for i in range(nu - 1):
        edge_faces.append(bm.faces.new((va[i + 1][0], va[i][0], vb[i][0], vb[i + 1][0])))
        edge_faces.append(bm.faces.new((va[i][-1], va[i + 1][-1], vb[i + 1][-1], vb[i][-1])))
    all_faces = front_faces + back_faces + edge_faces
    bmesh.ops.recalc_face_normals(bm, faces=all_faces)
    bm_back = mat_idx if mat_back is None else mat_back
    for f in front_faces + edge_faces:
        f.material_index = mat_idx
        f.smooth = True
    for f in back_faces:
        f.material_index = bm_back
        f.smooth = True


def _add_sculpted_pillar_panel(
    bm: bmesh.types.BMesh,
    stations: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float], float, float]],
    mat_idx: int = 0,
):
    """Loft a flat-faced, softly crowned OEM interior pillar trim cover (not a round pipe!).

    Each station is `(center_car, width_dir_car, normal_inboard_car, half_width, thickness)`.
    """
    sections = []
    # 10-point chamfered flat-face trim cross-section: gently crowned inboard face + flat recessed back
    profile = [
        (-1.00, 0.00),
        (-0.88, 0.72),
        (-0.45, 1.00),
        (0.00, 1.06),
        (0.45, 1.00),
        (0.88, 0.72),
        (1.00, 0.00),
        (0.82, -0.30),
        (0.00, -0.35),
        (-0.82, -0.30),
    ]
    for center, wdir, ndir, hw, th in stations:
        wl = max(1e-6, math.sqrt(wdir[0] ** 2 + wdir[1] ** 2 + wdir[2] ** 2))
        wx, wy, wz = wdir[0] / wl, wdir[1] / wl, wdir[2] / wl
        nl = max(1e-6, math.sqrt(ndir[0] ** 2 + ndir[1] ** 2 + ndir[2] ** 2))
        nx, ny, nz = ndir[0] / nl, ndir[1] / nl, ndir[2] / nl
        # Orthogonalize w against n
        dot = wx * nx + wy * ny + wz * nz
        wx, wy, wz = wx - dot * nx, wy - dot * ny, wz - dot * nz
        wl2 = max(1e-6, math.sqrt(wx * wx + wy * wy + wz * wz))
        wx, wy, wz = wx / wl2, wy / wl2, wz / wl2
        cx, cy, cz = center
        sec = [
            (
                cx + wx * (pw * hw) + nx * (pn * th),
                cy + wy * (pw * hw) + ny * (pn * th),
                cz + wz * (pw * hw) + nz * (pn * th),
            )
            for (pw, pn) in profile
        ]
        sections.append(sec)
    add_loft_solid_c(bm, sections, mat_idx=mat_idx, cap_ends=True)


def _hl_y(x: float, z: float) -> float:
    """Smooth contoured 991.1 Coupe Alcantara headliner inner surface Y(x, z),
    strictly on the cabin side of BIW991__801_040__greenhouse_pillars_22MnB5 roof bows
    (Y_min=1.243..1.261 center, 1.192 front bow, 1.157 rear bow) AND strictly behind exterior frit!"""
    dz = z + 0.22
    if dz >= 0.0:
        # Smooth front dome from peak (Y=1.236 @ Z=-0.22) -> strictly below BIW front header (Y=1.184 @ Z=+0.175)
        y_ctr = 1.236 - 0.280 * (dz * dz) - 0.022 * dz
    else:
        # Smooth rear fastback sweep from peak (Y=1.236 @ Z=-0.22) -> strictly below BIW rear header (Y=1.148 @ Z=-0.895)
        y_ctr = 1.236 - 0.192 * (dz * dz)
    # Gentle downward crown toward left/right roof cantrails
    xw = max(0.42, _cantrail_x(z))
    lat = min(1.0, abs(x) / xw)
    y_lat = -0.028 * (lat ** 2.0)
    return y_ctr + y_lat


def _cantrail_x(z: float) -> float:
    """Outer roof-cantrail half-width X(z) strictly inboard of BIW roof cantrails & hidden behind exterior frit."""
    if z >= 0.0:
        t = min(1.0, z / 0.185)
        return 0.514 - 0.024 * (t ** 1.4)
    t = min(1.0, -z / 0.895)
    return 0.514 - 0.040 * (t ** 1.6)


def _front_header_z(x: float) -> float:
    """Curved front windshield header edge Z(x) strictly on cabin side of BIW front bow (+0.172 center -> +0.132 corner)."""
    lat = min(1.0, abs(x) / 0.495)
    return 0.172 - 0.040 * (lat ** 2.0)


def _rear_header_z(x: float) -> float:
    """Curved rear glass header edge Z(x) strictly on cabin side of BIW rear bow (-0.892 center -> -0.864 corner)."""
    lat = min(1.0, abs(x) / 0.485)
    return -0.892 + 0.028 * (lat ** 2.0)


def build_pillars_abc_coupe(mats, col):
    """Build complete, zero-gap sculpted 991.1 Coupe Alcantara headliner (full front header to rear
    window header, wide contoured roof cantrails, recessed sunroof opening & color-matched inner
    sunshade), full-length sculpted A-pillars + lower footwell kick panels, two-piece OEM B-pillars
    (lower leather + upper Alcantara Y-gusset + seatbelt slider/D-loop/webbing/coat-hook/airbag badge),
    and broad fastback C-pillar sail panels."""
    bm = bmesh.new()
    mat_list = [
        mats["alcantara_dark"],   # 0: OEM991_Alcantara_Charcoal (headliner, shade, A/upper-B/C pillars)
        mats["trim_1e0"],         # 1: OEM991_Trim_1E0_MatteBlack (bezels, hooks, tracks, gussets)
        mats["silver_v08"],       # 2: OEM991_Silver_V08_Galvanic (D-loop, trim accents)
        mats["belt_webbing"],     # 3: OEM991_Seatbelt_Webbing_Black (front B-pillar seatbelt strap)
        mats["leather_platinum"], # 4: OEM991_BR_Leather_PlatinumGrey (lower B-pillar & kick panels -> live-recolors!)
        mats["gauge_glass"],      # 5: OEM991_Gauge_Glass (PR 630 rear dome reading light lens)
    ]

    # -------------------------------------------------------------------------
    # 1. FULL CONTINUOUS CONTOURED ALCANTARA HEADLINER SHELL
    #    Curved front & rear headers strictly tucked behind 11Mtl roof paint & black window frit
    #    (ZERO headliner backside visible through windshield, side windows, or rear glass!)
    # -------------------------------------------------------------------------
    hl_th = 0.0055  # Solid 5.5 mm molded Alcantara headliner board (strictly below BIW roof bows!)
    sr_x = 0.308    # Sunroof opening half-width
    sr_zf = 0.036   # Sunroof opening front lip
    sr_zr = -0.710  # Sunroof opening rear lip

    # 1a. Left & Right wide contoured side roof cantrail panels (|X| = 0.308 -> outer cantrail, Z = -0.714..+0.040)
    for side in (-1.0, 1.0):
        nu, nv = 18, 9
        g_in, g_out = [], []
        for iu in range(nu):
            z = (sr_zr - 0.004) + ((sr_zf + 0.004) - (sr_zr - 0.004)) * (iu / (nu - 1))
            x_out = _cantrail_x(z)
            row_in, row_out = [], []
            for iv in range(nv):
                v = iv / (nv - 1)
                x = side * (sr_x + (x_out - sr_x) * v)
                # Subtle rolled outer cantrail lip staying strictly ABOVE side window top arch (Y>=1.238!)
                lip_drop = 0.011 * (v ** 3.0)
                y_in = _hl_y(x, z) - lip_drop
                row_in.append((x, y_in, z))
                row_out.append((x, y_in + hl_th, z))
            g_in.append(row_in)
            g_out.append(row_out)
        _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # 1b. Curved Front Overhead Alcantara Header Ceiling Panel (Z = sr_zf .. _front_header_z(x)!)
    nu, nv = 10, 24
    g_in, g_out = [], []
    for iu in range(nu):
        u = iu / (nu - 1)
        row_in, row_out = [], []
        for iv in range(nv):
            vx = -1.0 + 2.0 * (iv / (nv - 1))
            # Outer width tapers smoothly from cantrail at sr_zf to A-pillar top corner (0.494)
            xw = 0.514 * (1.0 - u) + 0.494 * u
            x = vx * xw
            z_f_edge = _front_header_z(x)
            z = (sr_zf - 0.002) + (z_f_edge - (sr_zf - 0.002)) * u
            av = abs(vx)
            lip_drop = 0.010 * (av ** 3.0)
            front_roll = 0.005 * (u ** 2.6)
            y_in = _hl_y(x, z) - lip_drop - front_roll
            row_in.append((x, y_in, z))
            row_out.append((x, y_in + hl_th, z))
        g_in.append(row_in)
        g_out.append(row_out)
    _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # Sculpted central Alcantara overhead-console boss blending dome console seamlessly into front headliner (strictly below BIW front header!)
    add_rbox(bm, cmat((0.0, 1.196, 0.104), (1, 0, 0), (0, -0.14, 0.990)), (0.084, 0.010, 0.042), bevel=0.006, mat=0)

    # 1c. Curved Rear Fastback Alcantara Header Ceiling Panel (Z = _rear_header_z(x) .. sr_zr!)
    nu, nv = 12, 24
    g_in, g_out = [], []
    for iu in range(nu):
        u = iu / (nu - 1)
        row_in, row_out = [], []
        for iv in range(nv):
            vx = -1.0 + 2.0 * (iv / (nv - 1))
            xw = 0.482 * (1.0 - u) + _cantrail_x(sr_zr) * u
            x = vx * xw
            z_r_edge = _rear_header_z(x)
            z = z_r_edge + ((sr_zr + 0.002) - z_r_edge) * u
            av = abs(vx)
            lip_drop = 0.012 * (av ** 3.0)
            rear_roll = 0.005 * ((1.0 - u) ** 2.4)
            y_in = _hl_y(x, z) - lip_drop - rear_roll
            row_in.append((x, y_in, z))
            row_out.append((x, y_in + hl_th, z))
        g_in.append(row_in)
        g_out.append(row_out)
    _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # PR 630 Rear Interior Reading Lamp Bezel embedded cleanly in rear headliner centerline (991.632.105.00)
    ry_lamp = _hl_y(0.0, -0.805) - 0.002
    add_rbox(bm, cmat((0.0, ry_lamp, -0.805), (1, 0, 0), (0, 0.22, 0.975)), (0.056, 0.006, 0.020), bevel=0.003, mat=1)
    add_rbox(bm, cmat((0.0, ry_lamp - 0.004, -0.805), (1, 0, 0), (0, 0.22, 0.975)), (0.042, 0.0020, 0.011), bevel=0.001, mat=5)

    # 1d. Recessed Molded Alcantara PR 651 Sunroof Surround Collar + Closed Color-Matched Inner Sunshade
    #     Seals 100% of the sunroof ceiling opening with a clean 5 mm upward step (strictly below BIW roof bows Y_min>=1.243!)
    sr_step = 0.005
    nu, nv = 12, 12
    g_in, g_out = [], []
    for iu in range(nu):
        z = (sr_zr - 0.006) + ((sr_zf + 0.006) - (sr_zr - 0.006)) * (iu / (nu - 1))
        row_in, row_out = [], []
        for iv in range(nv):
            x = -(sr_x + 0.008) + 2.0 * (sr_x + 0.008) * (iv / (nv - 1))
            y_sh = _hl_y(x, z) + sr_step
            row_in.append((x, y_sh, z))
            row_out.append((x, y_sh + 0.0045, z))
        g_in.append(row_in)
        g_out.append(row_out)
    _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # Vertical molded Alcantara reveal walls connecting main headliner cleanly up to the recessed sunshade
    for side in (-1.0, 1.0):
        nu = 12
        g_a, g_b = [], []
        for iu in range(nu):
            z = sr_zr + (sr_zf - sr_zr) * (iu / (nu - 1))
            x0 = side * sr_x
            y0 = _hl_y(x0, z)
            g_a.append([(x0, y0 - 0.001, z), (x0, y0 + sr_step + 0.005, z)])
            g_b.append([(x0 + side * 0.009, y0 - 0.001, z), (x0 + side * 0.009, y0 + sr_step + 0.005, z)])
        _add_shell_grid(bm, g_a, g_b, mat_idx=0, mat_back=1)
    for z_lip, dz_dir in ((sr_zf, 1.0), (sr_zr, -1.0)):
        nv = 12
        g_a, g_b = [], []
        for iv in range(nv):
            x = -sr_x + 2.0 * sr_x * (iv / (nv - 1))
            y0 = _hl_y(x, z_lip)
            g_a.append([(x, y0 - 0.001, z_lip), (x, y0 + sr_step + 0.005, z_lip)])
            g_b.append([(x, y0 - 0.001, z_lip + dz_dir * 0.009), (x, y0 + sr_step + 0.005, z_lip + dz_dir * 0.009)])
        _add_shell_grid(bm, g_a, g_b, mat_idx=0, mat_back=1)

    # Recessed matte-black sunroof sunshade finger-pull handle pocket at front center of shade
    add_rbox(bm, cmat((0.0, _hl_y(0.0, -0.005) + sr_step - 0.002, -0.005), (1, 0, 0), (0, 0, 1)), (0.056, 0.005, 0.015), bevel=0.002, mat=1)

    # -------------------------------------------------------------------------
    # 2. FULL-LENGTH SCULPTED A-PILLARS + FOOTWELL KICK PANELS,
    #    TWO-PIECE OEM B-PILLARS (LOWER LEATHER + UPPER ALCANTARA Y-GUSSET + HARDWARE),
    #    AND BROAD SWEPT C-PILLAR SAIL PANELS — ALL NESTED STRICTLY BEHIND OPAQUE
    #    EXTERIOR 11Mtl/FRIT PILLAR CAVITIES (ZERO BACKSIDE VISIBLE THROUGH WINDOWS!)
    # -------------------------------------------------------------------------
    for side in (-1.0, 1.0):
        # 2a) Full-length sculpted A-pillar Alcantara trim (991.555.281/282)
        #     Sleek OEM-proportioned pillar cover seating cleanly INTO the widened upper dashboard
        #     corner (Y=0.888, matching real 991.1 img_025/033.jpg!) + contoured Alcantara outer cheek
        #     sweeping outboard behind BIW to meet the EPDM window seal cleanly (0 BIW clash!).
        a_stations = [
            ((side * 0.630, 0.886, 0.566), (0.0, 0.36, 0.93), (-side * 0.88, -0.28, -0.37), 0.042, 0.008),
            ((side * 0.620, 0.940, 0.492), (0.0, 0.39, 0.92), (-side * 0.88, -0.31, -0.37), 0.042, 0.008),
            ((side * 0.606, 0.998, 0.410), (0.0, 0.43, 0.90), (-side * 0.87, -0.35, -0.36), 0.042, 0.008),
            ((side * 0.586, 1.055, 0.328), (0.0, 0.48, 0.88), (-side * 0.85, -0.39, -0.35), 0.042, 0.008),
            ((side * 0.561, 1.110, 0.250), (0.0, 0.53, 0.85), (-side * 0.82, -0.45, -0.35), 0.042, 0.008),
            ((side * 0.531, 1.158, 0.180), (0.0, 0.58, 0.81), (-side * 0.76, -0.55, -0.33), 0.042, 0.008),
            ((side * 0.506, 1.184, 0.138), (0.0, 0.65, 0.76), (-side * 0.64, -0.70, -0.28), 0.042, 0.008),
            ((side * 0.494, 1.194, 0.108), (0.0, 0.72, 0.69), (-side * 0.50, -0.84, -0.20), 0.040, 0.008),
        ]
        _add_sculpted_pillar_panel(bm, a_stations, mat_idx=0)

        # Continuous sculpted Alcantara outer A-pillar cheek wrapping smoothly from the main A-pillar
        # rear edge out to ~5 mm inboard of 11Mtl / Meshesbody0791Mtl black window surround (0 BIW clash!)
        # Starts cleanly AT the upper dash top deck (Y=0.886) and stays strictly FORWARD (+Z) of the
        # 991.1 door-mounted interior mirror triangle so ZERO hanging cliff or seal clash ever shows!
        # Tuple: (y, x_in, z_in, x_out, z_out)
        a_cheek_rows = [
            (0.886, 0.626, 0.538, 0.694, 0.526),
            (0.915, 0.620, 0.508, 0.712, 0.502),
            (0.945, 0.612, 0.476, 0.710, 0.474),
            (0.980, 0.600, 0.430, 0.700, 0.424),
            (1.020, 0.586, 0.376, 0.688, 0.366),
            (1.060, 0.568, 0.324, 0.674, 0.310),
            (1.100, 0.548, 0.270, 0.658, 0.252),
            (1.140, 0.524, 0.214, 0.638, 0.194),
            (1.175, 0.502, 0.158, 0.614, 0.138),
            (1.196, 0.490, 0.108, 0.584, 0.092),
        ]
        g_ck_in, g_ck_out = [], []
        for (y_c, xi, zi, xo, zo) in a_cheek_rows:
            row_r, row_f = [], []
            for j in range(5):
                v = j / 4.0
                xc = side * (xi + (xo - xi) * v)
                # Gentle smooth convex curve blending A-pillar face into window surround
                zc = zi + (zo - zi) * v - 0.004 * math.sin(math.pi * v)
                row_r.append((xc, y_c, zc))
                row_f.append((xc, y_c, zc + 0.022))
            g_ck_in.append(row_r)
            g_ck_out.append(row_f)
        _add_shell_grid(bm, g_ck_in if side > 0 else g_ck_out, g_ck_out if side > 0 else g_ck_in, mat_idx=0, mat_back=1)

        # Sleek Flush OEM Matte-Black Dashboard Side End-Cap (991.552.103/104)
        # Sits strictly ON the true outboard face of the widened upper/lower dash (|X|=0.668..0.674)
        # AND strictly FORWARD (Z >= 0.424) of the silver horizontal trim bar (Z<=0.412) & upper dash
        # leather front face (Z<=0.418) so it NEVER pokes past the air vent or slices the silver trim!
        # Tuple: (y, z_rear, z_front, x_in, x_out)
        cap_rows = [
            (0.590, 0.455, 0.568, 0.664, 0.672),
            (0.675, 0.432, 0.578, 0.666, 0.674),
            (0.755, 0.424, 0.582, 0.668, 0.675),
            (0.820, 0.426, 0.584, 0.668, 0.675),
            (0.865, 0.438, 0.580, 0.666, 0.673),
            (0.892, 0.478, 0.568, 0.662, 0.669),
        ]
        g_cap_in, g_cap_out = [], []
        for (yc, zr, zf, xi, xo) in cap_rows:
            row_i, row_o = [], []
            for j in range(6):
                v = j / 5.0
                zv = zr + (zf - zr) * v
                crown = 0.002 * math.sin(math.pi * v)
                row_i.append((side * xi, yc, zv))
                row_o.append((side * (xo + crown), yc, zv))
            g_cap_in.append(row_i)
            g_cap_out.append(row_o)
        _add_shell_grid(bm, g_cap_out if side > 0 else g_cap_in, g_cap_in if side > 0 else g_cap_out, mat_idx=1, mat_back=1)

        # Upper A-pillar door-jamb kick panel trim (Y=0.58..0.82); strictly inboard of BIW A-pillar base!
        kick_stations = [
            ((side * 0.630, 0.580, 0.562), (0.0, 0.0, 1.0), (-side * 0.99, 0.02, 0.0), 0.128, 0.010),
            ((side * 0.626, 0.700, 0.566), (0.0, 0.0, 1.0), (-side * 0.98, -0.10, 0.0), 0.130, 0.010),
            ((side * 0.618, 0.818, 0.566), (0.0, 0.0, 1.0), (-side * 0.96, -0.22, 0.0), 0.128, 0.010),
        ]
        _add_sculpted_pillar_panel(bm, kick_stations, mat_idx=4)

        # 2b) Two-Piece Full-Height OEM Coupe B-Pillar Trim (strictly cabin-side of BIW B-pillar AND
        #     raking cleanly REARWARD at 12.6 deg to match the exact real 991.1 Coupe exterior B-pillar
        #     band Z=[-0.630..-0.485] @ Y=0.90 -> Z=[-0.672..-0.579] @ Y=1.20 with ZERO glass overhang!)
        #     Lower B-pillar trim (991.555.391/392, lower cabin leather color, Y=0.258..0.892)
        b_lower_stations = [
            ((side * 0.654, 0.258, -0.516), (0.0, 0.0, 1.0), (-side * 0.99, -0.12, 0.0), 0.068, 0.012),
            ((side * 0.648, 0.460, -0.526), (0.0, 0.0, 1.0), (-side * 0.98, -0.18, 0.0), 0.070, 0.012),
            ((side * 0.638, 0.680, -0.540), (0.0, 0.0, 1.0), (-side * 0.96, -0.24, 0.0), 0.068, 0.012),
            ((side * 0.626, 0.892, -0.556), (0.0, 0.0, 1.0), (-side * 0.94, -0.32, 0.0), 0.060, 0.011),
        ]
        _add_sculpted_pillar_panel(bm, b_lower_stations, mat_idx=4)

        #     Upper B-pillar Alcantara trim (991.555.291/292, raking rearward parallel to exterior B-pillar & BIW,
        #     wrapping cleanly past the BIW steel column rear edge while staying 100% behind opaque exterior B-pillar!)
        b_upper_stations = [
            ((side * 0.624, 0.875, -0.558), (0.0, 0.0, 1.0), (-side * 0.94, -0.33, 0.0), 0.060, 0.010),
            ((side * 0.602, 0.955, -0.574), (0.0, 0.0, 1.0), (-side * 0.92, -0.38, 0.0), 0.052, 0.010),
            ((side * 0.576, 1.035, -0.591), (0.0, 0.0, 1.0), (-side * 0.88, -0.47, 0.0), 0.048, 0.010),
            ((side * 0.546, 1.115, -0.610), (0.0, 0.0, 1.0), (-side * 0.80, -0.60, 0.0), 0.045, 0.009),
            ((side * 0.514, 1.168, -0.622), (0.0, 0.0, 1.0), (-side * 0.64, -0.76, 0.0), 0.045, 0.008),
            ((side * 0.494, 1.190, -0.628), (0.0, 0.0, 1.0), (-side * 0.48, -0.88, 0.0), 0.046, 0.007),
        ]
        _add_sculpted_pillar_panel(bm, b_upper_stations, mat_idx=0)

        #     OEM B-pillar hardware seated cleanly onto slanted cabin-side B-pillar face (12.6 deg rearward rake!)
        #     `x_dir = (0, 0.218, 0.976)` aligns the box Y-axis strictly along the rearward-slanted B-pillar centerline!
        b_xdir = (0.0, 0.218, 0.976)
        add_rbox(bm, cmat((side * 0.588, 1.000, -0.580), b_xdir, (side * 0.90, 0.43, 0.0)), (0.022, 0.074, 0.008), bevel=0.003, mat=1)
        add_rbox(bm, cmat((side * 0.576, 1.015, -0.583), b_xdir, (side * 0.90, 0.43, 0.0)), (0.019, 0.014, 0.005), bevel=0.0025, mat=2)
        belt_pts = [
            ((side * 0.575, 1.010, -0.582), (0.0, 0.0, 1.0), (-side * 0.90, -0.43, 0.0), 0.022, 0.0025),
            ((side * 0.600, 0.895, -0.556), (0.0, 0.0, 1.0), (-side * 0.94, -0.34, 0.0), 0.022, 0.0025),
            ((side * 0.618, 0.720, -0.542), (0.0, 0.0, 1.0), (-side * 0.97, -0.24, 0.0), 0.022, 0.0025),
            ((side * 0.630, 0.500, -0.527), (0.0, 0.0, 1.0), (-side * 0.98, -0.18, 0.0), 0.022, 0.0025),
        ]
        _add_sculpted_pillar_panel(bm, belt_pts, mat_idx=3)
        add_rbox(bm, cmat((side * 0.633, 0.490, -0.527), (0, 0, 1), (side * 0.98, 0.18, 0)), (0.028, 0.014, 0.007), bevel=0.002, mat=1)
        add_rbox(bm, cmat((side * 0.566, 1.070, -0.618), b_xdir, (side * 0.88, 0.47, 0.0)), (0.009, 0.017, 0.007), bevel=0.0025, mat=1)
        add_rbox(bm, cmat((side * 0.558, 1.074, -0.618), b_xdir, (side * 0.88, 0.47, 0.0)), (0.006, 0.009, 0.006), bevel=0.002, mat=1)
        add_rbox(bm, cmat((side * 0.542, 1.132, -0.610), b_xdir, (side * 0.80, 0.60, 0.0)), (0.016, 0.007, 0.004), bevel=0.002, mat=1)

        # 2c) Sculpted fastback Coupe C-pillar sail trim (991.555.301/302)
        #     Strictly on cabin side of BIW C-pillar (|X|<=0.498) & tucked behind exterior frit!
        c_stations = [
            ((side * 0.476, 1.138, -0.862), (0.0, 0.40, 0.92), (-side * 0.72, -0.64, 0.26), 0.056, 0.008),
            ((side * 0.486, 1.078, -0.995), (0.0, 0.42, 0.91), (-side * 0.80, -0.54, 0.25), 0.060, 0.008),
            ((side * 0.494, 1.012, -1.135), (0.0, 0.44, 0.90), (-side * 0.85, -0.45, 0.25), 0.060, 0.008),
            ((side * 0.494, 0.946, -1.275), (0.0, 0.46, 0.89), (-side * 0.89, -0.36, 0.26), 0.058, 0.008),
            ((side * 0.484, 0.894, -1.395), (0.0, 0.48, 0.88), (-side * 0.92, -0.28, 0.26), 0.052, 0.008),
        ]
        _add_sculpted_pillar_panel(bm, c_stations, mat_idx=0)

    return finalize_interior_part("Liner991__pillars_abc_coupe", bm, mat_list, col)


def build_visors_dome_console(mats, col):
    bm = bmesh.new()
    mat_list = [
        mats["alcantara_dark"],
        mats["trim_1e0"],
        mats["silver_v08"],
        mats["gauge_glass"],
        mats["trim_gloss_black"],
    ]

    for side in (-1.0, 1.0):
        # Flush Alcantara sun visors (991.731.031/032) tucked snugly against lowered front headliner (strictly BELOW BIW front bow Y_min=1.192!)
        add_rbox(
            bm,
            cmat((side * 0.272, 1.178, 0.114), (1, 0, 0), (0, +0.26, 0.966)),
            (0.128, 0.006, 0.036),
            bevel=0.0030,
            mat=0,
        )
        # Illuminated vanity mirror flap recess on underside of visor
        add_rbox(
            bm,
            cmat((side * 0.272, 1.172, 0.116), (1, 0, 0), (0, +0.26, 0.966)),
            (0.068, 0.002, 0.022),
            bevel=0.001,
            mat=1,
        )
        # Solid outer visor pivot escutcheon & rod anchored strictly below BIW front header inside Alcantara headliner
        add_rbox(bm, cmat((side * 0.408, 1.182, 0.118), (1, 0, 0), (0, 0.24, 0.97)), (0.014, 0.007, 0.012), bevel=0.0030, mat=1)
        add_cyl(bm, cp(side * 0.408, 1.180, 0.117), cp(side * 0.386, 1.178, 0.115), 0.0046, 0.0040, segs=10, mat=1)
        # Solid inner visor retention clip anchored directly into Alcantara headliner
        add_rbox(bm, cmat((side * 0.132, 1.186, 0.116), (1, 0, 0), (0, 0.24, 0.97)), (0.011, 0.008, 0.010), bevel=0.003, mat=1)

    # Full OEM Front Overhead Dome Console (991.632.101) embedded flush into lowered Alcantara headliner boss (strictly below BIW bow!)
    add_rbox(bm, cmat((0.0, 1.186, 0.104), (1, 0, 0), (0, -0.14, 0.990)), (0.072, 0.008, 0.040), bevel=0.0035, mat=1)
    # Left & Right PR 630 LED reading lamp lenses
    for side in (-1.0, 1.0):
        add_rbox(bm, cmat((side * 0.040, 1.178, 0.118), (1, 0, 0), (0, -0.14, 0.990)), (0.017, 0.0022, 0.011), bevel=0.001, mat=3)
    # Center ambient dome diffuser + sunroof slide/tilt rocker switch + HomeLink buttons + mic acoustic slots
    add_rbox(bm, cmat((0.0, 1.178, 0.122), (1, 0, 0), (0, -0.14, 0.990)), (0.014, 0.0022, 0.010), bevel=0.001, mat=3)
    add_rbox(bm, cmat((0.0, 1.178, 0.094), (1, 0, 0), (0, -0.14, 0.990)), (0.018, 0.0030, 0.009), bevel=0.0015, mat=4)
    add_rbox(bm, cmat((0.0, 1.177, 0.094), (1, 0, 0), (0, -0.14, 0.990)), (0.014, 0.0018, 0.0034), bevel=0.001, mat=2)
    # HomeLink 3 tactile buttons (front rim)
    for hx in (-0.016, 0.0, 0.016):
        add_rbox(bm, cmat((hx, 1.177, 0.132), (1, 0, 0), (0, -0.14, 0.990)), (0.0044, 0.0018, 0.0028), bevel=0.001, mat=2)
    # Bluetooth hands-free acoustic mic grille bars (rear edge of dome console)
    for side in (-1.0, 1.0):
        add_rbox(bm, cmat((side * 0.038, 1.178, 0.082), (1, 0, 0), (0, -0.14, 0.990)), (0.014, 0.0018, 0.006), bevel=0.001, mat=4)

    return finalize_interior_part("Liner991__visors_dome_console", bm, mat_list, col)


def build_sills_carrera_s_seals(mats, col):
    bm = bmesh.new()
    mat_list = [
        mats["trim_1e0"],
        mats["sill_carrera_s"],
        mats["rubber_seal"],
        mats["silver_v08"],
    ]

    for side in (-1.0, 1.0):
        # Sculpted inner door sill cover strictly inboard of BIW rocker_sills (|X|<=0.704 < 0.710!) & clear of B-pillar!
        add_rbox(bm, cmat((side * 0.662, 0.298, 0.005), (1, 0, 0), (0, 0, 1)), (0.042, 0.042, 0.455), bevel=0.009, mat=0)

        gx, gy, gz = side * 0.664, 0.342, 0.005
        add_rbox(bm, cmat((gx, gy - 0.001, gz), (1, 0, 0), (0, 0, 1)), (0.034, 0.003, 0.275), bevel=0.001, mat=3)
        if side > 0:
            p00, p10 = (gx + 0.030, gy + 0.0025, gz + 0.265), (gx + 0.030, gy + 0.0025, gz - 0.265)
            p11, p01 = (gx - 0.030, gy + 0.0025, gz - 0.265), (gx - 0.030, gy + 0.0025, gz + 0.265)
        else:
            p00, p10 = (gx - 0.030, gy + 0.0025, gz - 0.265), (gx - 0.030, gy + 0.0025, gz + 0.265)
            p11, p01 = (gx + 0.030, gy + 0.0025, gz + 0.265), (gx + 0.030, gy + 0.0025, gz - 0.265)
        add_textured_quad_c(bm, p00, p10, p11, p01, mat_idx=1)

        # Complete continuous closed-loop 991.1 Coupe body-side door aperture EPDM weatherstrip
        # & upper frameless-glass roof-rail/B-pillar channel (991.537.075.04 Left / 076.04 Right).
        # Measured directly against Window1Mtl glass, 11Mtl exterior body, BIW greenhouse/rocker,
        # and Liner991__pillars_abc_coupe (0 BIW clashes, >= 2.5 mm inboard of exterior glass/skin!).
        aperture_ctrl = [
            # 1. Bottom sill pinch-weld bulb (strictly ABOVE BIW rocker Y_max=0.338!)
            (0.710, 0.347, -0.405),
            (0.712, 0.347, -0.220),
            (0.713, 0.347,  0.020),
            (0.712, 0.347,  0.280),
            (0.710, 0.347,  0.510),
            # 2. Front lower A-pillar jamb (strictly behind BIW A-pillar Z_min=0.651..0.759!)
            (0.696, 0.382,  0.556),
            (0.682, 0.510,  0.572),
            (0.678, 0.690,  0.572),
            (0.698, 0.850,  0.545),
            # 3. Upper A-pillar frameless glass channel hugging broadened A-pillar outer cheek strictly
            #    FORWARD (+Z) of the 991.1 door mirror triangle (Y=0.89..0.988) so zero seal-vs-triangle clash!
            (0.704, 0.895,  0.512),
            (0.704, 0.942,  0.474),
            (0.694, 0.985,  0.420),
            (0.684, 1.028,  0.362),
            (0.668, 1.072,  0.308),
            (0.646, 1.118,  0.246),
            (0.616, 1.160,  0.182),
            (0.574, 1.192,  0.118),
            # 4. Roof cantrail arch frameless glass seal channel (golden pocket below BIW Y_min=1.236 & inboard of Window1Mtl!)
            (0.542, 1.198,  0.048),
            (0.554, 1.206, -0.050),
            (0.558, 1.212, -0.150),
            (0.556, 1.213, -0.250),
            (0.553, 1.210, -0.350),
            (0.550, 1.203, -0.450),
            (0.548, 1.193, -0.535),
            # 5. Rear 12.6 deg slanted upper B-pillar frameless glass channel (behind opaque exterior B-pillar!)
            (0.550, 1.182, -0.580),
            (0.574, 1.132, -0.565),
            (0.602, 1.072, -0.545),
            (0.630, 1.012, -0.526),
            (0.656, 0.952, -0.506),
            (0.674, 0.912, -0.494),
            # 6. Lower B-pillar jamb return (strictly inboard of BIW lower B-pillar X_min=0.714!)
            (0.674, 0.780, -0.492),
            (0.676, 0.620, -0.486),
            (0.682, 0.470, -0.460),
            (0.695, 0.382, -0.424),
        ]
        # Subdivide closed Catmull-like loop cleanly with 3 linear/smoothed sub-steps per span
        n_ctrl = len(aperture_ctrl)
        loop_pts = []
        for ic in range(n_ctrl):
            p_m1 = aperture_ctrl[(ic - 1) % n_ctrl]
            p_0 = aperture_ctrl[ic]
            p_1 = aperture_ctrl[(ic + 1) % n_ctrl]
            p_2 = aperture_ctrl[(ic + 2) % n_ctrl]
            for s in range(3):
                t = s / 3.0
                t2 = t * t
                t3 = t2 * t
                # Catmull-Rom interpolation for silky automotive weatherstrip continuity
                pt = tuple(
                    0.5 * (
                        (2.0 * p_0[k])
                        + (-p_m1[k] + p_1[k]) * t
                        + (2.0 * p_m1[k] - 5.0 * p_0[k] + 4.0 * p_1[k] - p_2[k]) * t2
                        + (-p_m1[k] + 3.0 * p_0[k] - 3.0 * p_1[k] + p_2[k]) * t3
                    )
                    for k in range(3)
                )
                loop_pts.append((side * pt[0], pt[1], pt[2]))

        # Sweep sculpted 10-point OEM pinch-weld + hollow compression bulb cross-section around closed loop
        # (slim 6.5x8.5 mm glass channel on upper greenhouse Y>0.90, 8.5x10 mm bulb on lower jamb/sill)
        n_lp = len(loop_pts)
        # Flat-backed D-bulb + inboard pinch-weld clamping flange (tucks snugly over headliner cantrail
        # and A/B-pillar outer trim edges so ZERO hairline daylight gap shows from door-hidden views!)
        prof_lower = [
            (-0.0150, -0.0040),
            (-0.0155,  0.0010),
            (-0.0045,  0.0044),
            ( 0.0005,  0.0054),
            ( 0.0044,  0.0038),
            ( 0.0050,  0.0000),
            ( 0.0038, -0.0038),
            (-0.0050, -0.0046),
        ]
        prof_upper = [
            (-0.0260, -0.0060),
            (-0.0265,  0.0015),
            (-0.0070,  0.0046),
            ( 0.0012,  0.0042),
            ( 0.0042,  0.0022),
            ( 0.0044, -0.0012),
            ( 0.0020, -0.0042),
            (-0.0110, -0.0062),
        ]
        loop_center = (side * 0.62, 0.78, 0.0)
        ring_verts = []
        for idx in range(n_lp):
            p_prev = loop_pts[(idx - 1) % n_lp]
            p_cur = loop_pts[idx]
            p_next = loop_pts[(idx + 1) % n_lp]
            tx, ty, tz = p_next[0] - p_prev[0], p_next[1] - p_prev[1], p_next[2] - p_prev[2]
            tl = max(1e-6, math.sqrt(tx * tx + ty * ty + tz * tz))
            tx, ty, tz = tx / tl, ty / tl, tz / tl
            # Outboard normal approx (+side, 0, 0) orthogonalized against tangent
            ox, oy, oz = side, 0.0, 0.0
            dot_o = ox * tx + oy * ty + oz * tz
            ox, oy, oz = ox - dot_o * tx, oy - dot_o * ty, oz - dot_o * tz
            ol = max(1e-6, math.sqrt(ox * ox + oy * oy + oz * oz))
            ox, oy, oz = ox / ol, oy / ol, oz / ol
            # Radial direction perpendicular to tangent & outboard, pointing toward aperture center
            rx = ty * oz - tz * oy
            ry = tz * ox - tx * oz
            rz = tx * oy - ty * ox
            rl = max(1e-6, math.sqrt(rx * rx + ry * ry + rz * rz))
            rx, ry, rz = rx / rl, ry / rl, rz / rl
            if rx * (loop_center[0] - p_cur[0]) + ry * (loop_center[1] - p_cur[1]) + rz * (loop_center[2] - p_cur[2]) < 0:
                rx, ry, rz = -rx, -ry, -rz

            u_hi = max(0.0, min(1.0, (p_cur[1] - 0.88) / 0.12))
            ring = []
            for k in range(len(prof_lower)):
                po = prof_lower[k][0] * (1.0 - u_hi) + prof_upper[k][0] * u_hi
                pr = prof_lower[k][1] * (1.0 - u_hi) + prof_upper[k][1] * u_hi
                vx = p_cur[0] + ox * po + rx * pr
                vy = p_cur[1] + oy * po + ry * pr
                vz = p_cur[2] + oz * po + rz * pr
                ring.append(bm.verts.new(cp(vx, vy, vz)))
            ring_verts.append(ring)

        seal_faces = []
        n_pr = len(prof_lower)
        for idx in range(n_lp):
            r0 = ring_verts[idx]
            r1 = ring_verts[(idx + 1) % n_lp]
            for k in range(n_pr):
                kn = (k + 1) % n_pr
                seal_faces.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))
        bmesh.ops.recalc_face_normals(bm, faces=seal_faces)
        for f in seal_faces:
            f.material_index = 2
            f.smooth = True

    return finalize_interior_part("Liner991__sills_carrera_s_seals", bm, mat_list, col, preserve_existing_uv=True)


def build_carpet_mats_2plus2(mats, col):
    """Build complete, zero-gap 991.1 Carrera S 2+2 Molded Velour Cabin Carpet Tub (991.551.011/012)
    + Tailored PR 810 Carpeted Floor Mats (991.551.621/622) with driver 6-rib heel pad, twist-lock
    retention grommets, leather perimeter binding, and embroidered 'PORSCHE' script!

    Calibrated directly against bat_2012_silver_br img_025/026/033/034/036.jpg & exact GLB bounds:
      - BIW floorpan top Y=0.202, BIW tunnel top Y=0.345..0.355 -> carpet sits cleanly ABOVE BIW!
      - Shared991__pedals_pdk X=[+0.099,+0.533] Y=[+0.230,+0.548] Z=[+0.730,+0.846] -> ramp clears BEHIND!
      - Shared991__console_body_armrest Y>=0.379 -> tunnel carpet tucks cleanly up to Y=0.402 inside!
      - Dash991__console_rear_ext_badge Y>=0.291 -> rear tunnel carpet tucks cleanly up to Y=0.342!
      - Liner991__sills_carrera_s_seals |X|=0.620..0.728 Y=0.252..0.345 -> outer skirt tucks under sill!
      - Rear991__quarter_panels_burmester |X|<=0.646 Y>=0.365 -> rear side carpet tucks up to Y=0.390!
    """
    bm = bmesh.new()
    mat_list = [
        mats["carpet_cabin"],      # 0: OEM991_Carpet_Cabin_BR (plush velour molded cabin carpet + mats!)
        mats["carpet_dark"],       # 1: OEM991_Carpet_Dark_A31 (deep heel-well contrast / shadow backing)
        mats["leather_platinum"],  # 2: OEM991_BR_Leather_PlatinumGrey (tailored PR 810 mat binding & ribbed heel pad!)
        mats["trim_1e0"],          # 3: OEM991_Trim_1E0_MatteBlack (twist-lock retention posts & fuse-box cover!)
        mats["carpet_mat_badge"],  # 4: OEM991_Carpet_Cabin_MatBadge (embroidered 'PORSCHE' script patch!)
    ]

    # -------------------------------------------------------------------------
    # 1. FULL-LENGTH SCULPTED MOLDED VELOUR CABIN CARPET FLOOR + FRONT/MID CENTER
    #    TUNNEL FLANKS (Z = -0.458 .. +0.705) + SEPARATE LEFT/RIGHT REAR 2+2
    #    FOOTWELL BASINS (Z = -0.745 .. -0.455, cleanly flanking the leather rear tunnel!)
    #    Floor top Y=0.252 (bot=0.246 > BIW floorpan max Y=0.242!) -> ZERO BIW bleed-through!
    # -------------------------------------------------------------------------
    # Station tuple: (z, x_outer_top, y_outer_top, x_floor_out, x_tun_base, x_tun_top, y_tun_top)
    cabin_stations = [
        (-0.458, 0.624, 0.318, 0.584, 0.168, 0.104, 0.415),
        (-0.220, 0.626, 0.310, 0.590, 0.156, 0.094, 0.405),
        (+0.050, 0.626, 0.310, 0.590, 0.154, 0.094, 0.405),
        (+0.260, 0.626, 0.312, 0.588, 0.156, 0.104, 0.405),
        (+0.465, 0.624, 0.320, 0.584, 0.160, 0.114, 0.406),
        (+0.610, 0.616, 0.338, 0.572, 0.158, 0.118, 0.406),
        (+0.705, 0.606, 0.354, 0.558, 0.152, 0.116, 0.402),
    ]
    y_fl = 0.252
    th = 0.006
    sections = []
    for (z, x_ot, y_ot, x_fo, x_tb, x_tt, y_tt) in cabin_stations:
        top_pts = [
            (-x_ot, y_ot, z),
            (-(x_ot * 0.45 + x_fo * 0.55), y_fl + 0.028, z),
            (-x_fo, y_fl, z),
            (-x_tb, y_fl, z),
            (-(x_tb * 0.38 + x_tt * 0.62), (y_fl * 0.32 + y_tt * 0.68), z),
            (-x_tt, y_tt, z),
            (+x_tt, y_tt, z),
            (+(x_tb * 0.38 + x_tt * 0.62), (y_fl * 0.32 + y_tt * 0.68), z),
            (+x_tb, y_fl, z),
            (+x_fo, y_fl, z),
            (+(x_ot * 0.45 + x_fo * 0.55), y_fl + 0.028, z),
            (+x_ot, y_ot, z),
        ]
        bot_pts = [(x, y - th, z) for (x, y, z) in reversed(top_pts)]
        sections.append(top_pts + bot_pts)
    add_loft_solid_c(bm, sections, mat_idx=0, cap_ends=True)

    # 1b. Separate Left & Right Rear 2+2 Footwell Carpet Trays (Z = -0.742 .. -0.454)
    #     Tightly hugging the SLIM OEM BIW rear tunnel (|X| = 0.148..0.176) with ZERO carpet bleed-through!
    rear_fl_stations = [
        # (z,     x_in,  x_fo,  x_ot,  y_ot)
        (-0.742, 0.178, 0.552, 0.594, 0.390),
        (-0.620, 0.174, 0.562, 0.608, 0.390),
        (-0.505, 0.150, 0.574, 0.618, 0.386),
        (-0.454, 0.148, 0.584, 0.624, 0.318),
    ]
    for side in (-1.0, 1.0):
        r_secs = []
        for (z, xi, xfo, xot, yot) in rear_fl_stations:
            top_r = [
                (side * xi, y_fl + 0.014, z),
                (side * (xi + 0.018), y_fl, z),
                (side * xfo, y_fl, z),
                (side * (xot * 0.45 + xfo * 0.55), y_fl + 0.028, z),
                (side * xot, yot, z),
            ]
            bot_r = [(x, y - th, z) for (x, y, z) in reversed(top_r)]
            ring = top_r + bot_r
            if side < 0.0:
                ring = list(reversed(ring))
            r_secs.append(ring)
        add_loft_solid_c(bm, r_secs, mat_idx=0, cap_ends=True)

    # -------------------------------------------------------------------------
    # 2. SCULPTED FRONT FOOTWELL FIREWALL RAMPS (STRICTLY CABIN-SIDE OF BIW FIREWALL
    #    & FRONT SIDE MEMBERS: Z<=0.712@Y<0.32, Z<=0.822@Y=0.40, Z<=0.868@Y=0.56, Z<=0.896@Y=0.68!)
    # -------------------------------------------------------------------------
    # 2a. Driver Footwell Firewall Ramp (X = +0.110 .. +0.598):
    drv_profile = [
        (0.700, 0.252, 0.148, 0.598),
        (0.712, 0.278, 0.142, 0.592),
        (0.748, 0.342, 0.132, 0.586),
        (0.822, 0.430, 0.122, 0.580),
        (0.862, 0.555, 0.114, 0.574),
        (0.890, 0.675, 0.106, 0.568),
    ]
    g_in, g_out = [], []
    for (z, y, x0, x1) in drv_profile:
        row_i, row_o = [], []
        for iv in range(8):
            u = iv / 7.0
            x = x0 + (x1 - x0) * u
            z_c = z - 0.010 * ((2.0 * u - 1.0) ** 4)
            row_i.append((x, y, z_c))
            row_o.append((x, y - 0.005, z_c + 0.006))
        g_in.append(row_i)
        g_out.append(row_o)
    _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # 2b. Passenger Footwell Sculpted Angled Footrest Ramp (X = -0.598 .. -0.110)
    pas_profile = [
        (0.700, 0.252, -0.598, -0.148),
        (0.712, 0.285, -0.592, -0.142),
        (0.752, 0.355, -0.586, -0.132),
        (0.822, 0.445, -0.580, -0.122),
        (0.862, 0.565, -0.574, -0.114),
        (0.890, 0.678, -0.568, -0.106),
    ]
    g_in, g_out = [], []
    for (z, y, x0, x1) in pas_profile:
        row_i, row_o = [], []
        for iv in range(8):
            u = iv / 7.0
            x = x0 + (x1 - x0) * u
            z_c = z - 0.012 * ((2.0 * u - 1.0) ** 4)
            row_i.append((x, y, z_c))
            row_o.append((x, y - 0.005, z_c + 0.006))
        g_in.append(row_i)
        g_out.append(row_o)
    _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # 2c. Center Under-Console Upper Firewall Carpet Bridge (|X| <= 0.145, strictly cabin-side of BIW firewall!)
    ctr_profile = [
        (0.705, 0.402, 0.146),
        (0.775, 0.425, 0.142),
        (0.840, 0.500, 0.138),
        (0.872, 0.598, 0.134),
        (0.892, 0.682, 0.130),
    ]
    g_in, g_out = [], []
    for (z, y, hw) in ctr_profile:
        row_i, row_o = [], []
        for iv in range(6):
            u = -1.0 + 2.0 * (iv / 5.0)
            row_i.append((u * hw, y, z))
            row_o.append((u * hw, y - 0.005, z + 0.006))
        g_in.append(row_i)
        g_out.append(row_o)
    _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

    # 2d. Under-Dash Footwell Upper Closing Baffles (strictly cabin-side of BIW firewall Z<=0.87!)
    for side in (-1.0, 1.0):
        add_rbox(bm, cmat((side * 0.345, 0.618, 0.742), (1, 0, 0), (0, -0.18, 0.984)), (0.235, 0.008, 0.125), bevel=0.004, mat=3)

    # -------------------------------------------------------------------------
    # 3. LEFT & RIGHT OUTER FRONT FOOTWELL CARPET KICK WALLS + RECESSED FUSE-BOX
    #    ACCESS COVERS (strictly inboard of BIW side members & wheel housings!)
    # -------------------------------------------------------------------------
    for side in (-1.0, 1.0):
        zs_w = [0.455, 0.555, 0.655, 0.740, 0.815, 0.870]
        ys_w = [0.254, 0.335, 0.435, 0.535, 0.625]
        g_in, g_out = [], []
        for z in zs_w:
            t = (z - 0.455) / (0.870 - 0.455)
            x_base = side * (0.618 - 0.056 * (t ** 1.35))
            row_i, row_o = [], []
            for y in ys_w:
                x_in = x_base - side * 0.010 * max(0.0, (0.33 - y) / 0.08)
                row_i.append((x_in, y, z))
                row_o.append((x_in + side * 0.008, y, z))
            g_in.append(row_i)
            g_out.append(row_o)
        _add_shell_grid(bm, g_in, g_out, mat_idx=0, mat_back=1)

        # Authentic flush-recessed matte-black rectangular fuse-box access cover on lower outer footwell carpet
        x_fb = side * 0.602
        add_rbox(bm, cmat((x_fb, 0.405, 0.640), (0, 0, 1), (-side * 0.99, 0.0, -0.11)), (0.044, 0.084, 0.0038), bevel=0.0022, mat=3)
        add_rbox(bm, cmat((x_fb - side * 0.0025, 0.478, 0.640), (0, 0, 1), (-side * 0.99, 0.0, -0.11)), (0.016, 0.007, 0.0018), bevel=0.0008, mat=3)

        # Lower center tunnel forward side skirts closing front console cheek cleanly ahead of BIW firewall (Z=0.66..0.79)
        add_rbox(bm, cmat((side * 0.140, 0.365, 0.722), (1, 0, 0), (0, 0, 1)), (0.014, 0.082, 0.062), bevel=0.006, mat=0)

    # -------------------------------------------------------------------------
    # 4. REAR 2+2 UNDER-CUSHION VERTICAL CARPET RISERS (hugging slim rear tunnel |X|>=0.148!)
    # -------------------------------------------------------------------------
    for side in (-1.0, 1.0):
        add_rbox(bm, cmat((side * 0.354, 0.318, -0.506), (1, 0, 0), (0, -0.14, 0.99)), (0.206, 0.064, 0.014), bevel=0.006, mat=0)

    # -------------------------------------------------------------------------
    # 5. TAILORED OEM PR 810 CARPETED FLOOR MATS (991.551.621/622)
    #    Contoured tailored fit + color-matched velour + leather perimeter binding +
    #    twist-lock grommets + 6-rib sculpted driver heel pad + 'PORSCHE' script!
    # -------------------------------------------------------------------------
    def _add_tailored_mat(pts_2d, y_top, mat_body=0, mat_bind=2):
        """Build a solid tailored contoured floor mat with raised stitched leather perimeter binding."""
        n = len(pts_2d)
        cx = sum(p[0] for p in pts_2d) / n
        cz = sum(p[1] for p in pts_2d) / n
        # Inner velour mat body (5.5 mm thick with softly bevelled upper edge)
        r_bot = [bm.verts.new(cp(x, y_top - 0.0055, z)) for (x, z) in pts_2d]
        r_top = [bm.verts.new(cp(cx + (x - cx) * 0.975, y_top, cz + (z - cz) * 0.975)) for (x, z) in pts_2d]
        f_top = bm.faces.new(r_top)
        f_bot = bm.faces.new(list(reversed(r_bot)))
        f_top.material_index = mat_body
        f_bot.material_index = mat_body
        f_top.smooth = False
        side_faces = [f_top, f_bot]
        for i in range(n):
            inext = (i + 1) % n
            fs = bm.faces.new((r_bot[i], r_bot[inext], r_top[inext], r_top[i]))
            fs.material_index = mat_bind
            fs.smooth = True
            side_faces.append(fs)
        bmesh.ops.recalc_face_normals(bm, faces=side_faces)
        # Raised stitched leather perimeter piping bead hugging outer edge cleanly
        for i in range(n):
            inext = (i + 1) % n
            p0 = cp(pts_2d[i][0], y_top - 0.0012, pts_2d[i][1])
            p1 = cp(pts_2d[inext][0], y_top - 0.0012, pts_2d[inext][1])
            add_cyl(bm, p0, p1, 0.0036, 0.0036, segs=8, mat=mat_bind)

    for side in (-1.0, 1.0):
        # 5a. Tailored Front PR 810 Mat (Z=+0.305..+0.715, tapers smoothly forward with driver pedal cutout!)
        if side > 0:
            # Driver (Left +X): contoured rear-to-front with smooth cutout clearing gas pedal & dead pedal!
            front_mat_pts = [
                (0.165, 0.308),
                (0.555, 0.308),
                (0.562, 0.440),
                (0.552, 0.590),
                (0.515, 0.705),
                (0.420, 0.718),
                (0.260, 0.715),
                (0.185, 0.655),
                (0.165, 0.520),
            ]
        else:
            # Passenger (Right -X): contoured full-width footwell mat tapering up toward footrest ramp!
            front_mat_pts = [
                (-0.555, 0.308),
                (-0.165, 0.308),
                (-0.168, 0.525),
                (-0.195, 0.670),
                (-0.265, 0.702),
                (-0.490, 0.700),
                (-0.548, 0.605),
                (-0.562, 0.445),
            ]
        _add_tailored_mat(front_mat_pts, y_top=0.2600, mat_body=0, mat_bind=2)

        # Dual OEM circular black twist-lock retention grommets near rear edge of each front mat (Z=0.348)
        for gx in (side * 0.255, side * 0.465):
            add_cyl(bm, cp(gx, 0.2595, 0.348), cp(gx, 0.2635, 0.348), 0.0125, 0.0115, segs=16, mat=3)
            add_cyl(bm, cp(gx, 0.2630, 0.348), cp(gx, 0.2660, 0.348), 0.0055, 0.0048, segs=12, mat=3)

        # Embroidered 'PORSCHE' script patch along outer sill edge of each front mat (reading upright from door!)
        bx = side * 0.506
        bz0, bz1 = 0.420, 0.585
        bw = 0.020
        if side > 0:
            p00, p10 = (bx - bw, 0.2609, bz1), (bx - bw, 0.2609, bz0)
            p11, p01 = (bx + bw, 0.2609, bz0), (bx + bw, 0.2609, bz1)
        else:
            p00, p10 = (bx + bw, 0.2609, bz0), (bx + bw, 0.2609, bz1)
            p11, p01 = (bx - bw, 0.2609, bz1), (bx - bw, 0.2609, bz0)
        add_textured_quad_c(bm, p00, p10, p11, p01, mat_idx=4)

        # Authentic Driver Sculpted 6-Rib Anti-Slip Heel Pad (matches bat_2012_silver_br/img_025.jpg!)
        if side > 0:
            hx_c, hz_c = 0.345, 0.565
            add_rbox(bm, cmat((hx_c, 0.2615, hz_c), (1, 0, 0), (0, 0, 1)), (0.098, 0.0018, 0.082), bevel=0.0012, mat=2)
            for ir in range(6):
                rz_rib = hz_c - 0.060 + ir * 0.024
                add_rbox(bm, cmat((hx_c, 0.2631, rz_rib), (1, 0, 0), (0, 0, 1)), (0.084, 0.0012, 0.0065), bevel=0.0008, mat=2)

        # 5b. Tailored Rear 2+2 PR 810 Footwell Mats (Z=-0.482..-0.335, clear of front seat rails & rear plinth!)
        if side > 0:
            rear_mat_pts = [
                (0.185, -0.482),
                (0.538, -0.482),
                (0.548, -0.405),
                (0.530, -0.340),
                (0.185, -0.340),
                (0.178, -0.410),
            ]
        else:
            rear_mat_pts = [
                (-0.538, -0.482),
                (-0.185, -0.482),
                (-0.178, -0.410),
                (-0.185, -0.340),
                (-0.530, -0.340),
                (-0.548, -0.405),
            ]
        _add_tailored_mat(rear_mat_pts, y_top=0.2595, mat_body=0, mat_bind=2)

    return finalize_interior_part("Liner991__carpet_mats_2plus2", bm, mat_list, col, preserve_existing_uv=True)


def build_frunk_main_carpet_tub_145l(mats, col):
    """991.1 RWD Deep 145L Silky-Smooth Contoured Charcoal Needle-Punch Carpet Tub (matched 1:1 to img_046.jpg!).

    Lofted directly from the exact same 80-segment smooth rounded-trapezoid perimeter curve as the
    EPDM rubber frunk perimeter weatherstrip (`Shared991__frunk_lock_trim`) so the tub-to-weatherstrip
    seam is 100% continuous, watertight, and free of any jagged or uneven polygons, featuring the
    signature sculpted 2-tier stepped rear carpet contour (img_046.jpg) & 0 BIW clashes!
    """
    bm = bmesh.new()
    mat_list = [mats["carpet_dark"], mats["trim_1e0"]]

    def _deck_y(x: float, z: float) -> float:
        t = max(0.0, min(1.0, (z - 1.04) / (2.055 - 1.04)))
        yc = 0.854 - 0.088 * t - 0.204 * (t ** 1.72)
        u = min(1.15, abs(x) / 0.50)
        return yc - 0.024 * (u * u)

    def _tub_loop(inset_x: float, inset_z_r: float, inset_z_f: float, r_c: float, n_arc: int = 10, n_edge: int = 8):
        z_r = 1.486 + inset_z_r
        z_f = 1.882 - inset_z_f
        hw_r = 0.376 - inset_x
        hw_f = 0.348 - inset_x
        rc = max(0.020, r_c)

        def arch_z(px: float, pz: float) -> float:
            u = min(1.0, abs(px) / max(0.20, hw_r))
            return pz + 0.014 * (1.0 - u * u)

        corners = [
            (+(hw_f - rc), z_f - rc, 0.0, 0.5 * math.pi),
            (-(hw_f - rc), z_f - rc, 0.5 * math.pi, math.pi),
            (-(hw_r - rc), z_r + rc, math.pi, 1.5 * math.pi),
            (+(hw_r - rc), z_r + rc, 1.5 * math.pi, 2.0 * math.pi),
        ]
        pts = []
        for idx, (cx, cz, a0, a1) in enumerate(corners):
            for k in range(n_arc):
                a = a0 + (a1 - a0) * (k / n_arc)
                px = cx + rc * math.cos(a)
                pz = cz + rc * math.sin(a)
                pts.append((px, arch_z(px, pz)))
            p_ex, p_ez = cx + rc * math.cos(a1), cz + rc * math.sin(a1)
            ncx, ncz, na0, _ = corners[(idx + 1) % 4]
            p_nx, p_nz = ncx + rc * math.cos(na0), ncz + rc * math.sin(na0)
            for k in range(n_edge):
                t = k / n_edge
                px = p_ex + (p_nx - p_ex) * t
                pz = p_ez + (p_nz - p_ez) * t
                pts.append((px, arch_z(px, pz)))
        return pts

    # 6 vertical cross-section contours from flat floor (Y=0.334) -> signature stepped rear ledge -> upper weatherstrip lip!
    # Keeps outer skin strictly inside BIW frunk walls (|X|<=0.376 floor, Z>=1.468 rear, Z<=1.894 front)!
    levels = [
        # (frac_y_or_abs, is_abs, inset_x, inset_zr, inset_zf, r_c)
        (0.334, True,  0.032, 0.044, 0.020, 0.056),  # Floor inner perimeter
        (0.354, True,  0.022, 0.036, 0.014, 0.062),  # Lower rounded floor fillet
        (0.458, True,  0.014, 0.030, 0.010, 0.068),  # Mid-lower wall (below stepped rear shelf!)
        (0.484, True,  0.010, 0.010, 0.008, 0.072),  # Signature 991.1 rear horizontal step ledge (img_046.jpg!)
        (0.600, False, 0.004, 0.004, 0.004, 0.076),  # Upper sloped wall (60% up toward rim)
        (1.000, False, -0.003, -0.003, -0.002, 0.078),  # Top rim tucked 12mm cleanly beneath EPDM perimeter seal!
    ]

    inner_rings = []
    outer_rings = []
    wall_th = 0.0075
    for val, is_abs, ix, izr, izf, rc in levels:
        loop_i = _tub_loop(ix, izr, izf, rc)
        loop_o = _tub_loop(ix - wall_th, izr - wall_th, izf - wall_th, rc + wall_th * 0.6)
        ri, ro = [], []
        for (px, pz), (ox, oz) in zip(loop_i, loop_o):
            y_rim = _deck_y(px, pz) - 0.012
            if is_abs:
                y = min(val, y_rim - 0.015)
            else:
                y = 0.484 + (y_rim - 0.484) * val
            ri.append(bm.verts.new(cp(px, y, pz)))
            ro.append(bm.verts.new(cp(ox, y, oz)))
        inner_rings.append(ri)
        outer_rings.append(ro)

    n_lp = len(inner_rings[0])
    tub_faces = []
    # Loft smooth inner and outer tub walls
    for li in range(len(levels) - 1):
        ri0, ri1 = inner_rings[li], inner_rings[li + 1]
        ro0, ro1 = outer_rings[li], outer_rings[li + 1]
        for k in range(n_lp):
            kn = (k + 1) % n_lp
            tub_faces.append(bm.faces.new((ri0[k], ri0[kn], ri1[kn], ri1[k])))
            tub_faces.append(bm.faces.new((ro0[kn], ro0[k], ro1[k], ro1[kn])))
    # Close top rim cleanly
    for k in range(n_lp):
        kn = (k + 1) % n_lp
        tub_faces.append(bm.faces.new((inner_rings[-1][k], inner_rings[-1][kn], outer_rings[-1][kn], outer_rings[-1][k])))

    # Flat solid carpet floor closing inner & outer bottom rings
    c_in = bm.verts.new(cp(0.0, 0.334, 1.695))
    c_out = bm.verts.new(cp(0.0, 0.326, 1.695))
    for k in range(n_lp):
        kn = (k + 1) % n_lp
        tub_faces.append(bm.faces.new((c_in, inner_rings[0][kn], inner_rings[0][k])))
        tub_faces.append(bm.faces.new((c_out, outer_rings[0][k], outer_rings[0][kn])))
        # Connect bottom inner-to-outer floor edge
        tub_faces.append(bm.faces.new((inner_rings[0][k], outer_rings[0][k], outer_rings[0][kn], inner_rings[0][kn])))

    bmesh.ops.recalc_face_normals(bm, faces=tub_faces)
    for f in tub_faces:
        f.material_index = 0
        f.smooth = True

    # 4 neat matte-black OEM floor tie-down anchor grommets
    for sx in (-0.275, 0.275):
        for sz in (1.565, 1.825):
            add_rbox(bm, cmat((sx, 0.339, sz), (1, 0, 0), (0, 0, 1)), (0.014, 0.005, 0.014), bevel=0.0025, mat=1)

    return finalize_interior_part("Frunk991__main_carpet_tub_145l", bm, mat_list, col)


def build_frunk_lock_trim_panel(mats, col):
    bm = bmesh.new()
    mat_list = [mats["carpet_dark"], mats["trim_1e0"], mats["silver_v08"]]

    # Charcoal front bulkhead inner liner tucked cleanly inside curved 145L frunk tub front corners
    # (half_w=0.285 < tub front corner 0.348-0.060, Y=0.404..0.556 -> zero hanging fin below tub apron!)
    add_rbox(bm, cmat((0.0, 0.480, 1.894), (1, 0, 0), (0, 0, 1)), (0.285, 0.076, 0.007), bevel=0.004, mat=0)
    add_rbox(bm, cmat((0.0, 0.486, 1.899), (1, 0, 0), (0, 0, 1)), (0.062, 0.028, 0.007), bevel=0.003, mat=1)
    add_rbox(bm, cmat((0.0, 0.490, 1.902), (1, 0, 0), (0, 0, 1)), (0.020, 0.005, 0.005), bevel=0.002, mat=2)
    for side in (-1.0, 1.0):
        add_rbox(bm, cmat((side * 0.195, 0.448, 1.889), (1, 0, 0), (0, 0, 1)), (0.020, 0.012, 0.007), bevel=0.003, mat=1)

    return finalize_interior_part("Frunk991__lock_trim_panel", bm, mat_list, col)


def build_all(mats, col):
    objs = [
        build_pillars_abc_coupe(mats, col),
        build_visors_dome_console(mats, col),
        build_sills_carrera_s_seals(mats, col),
        build_carpet_mats_2plus2(mats, col),
        build_frunk_main_carpet_tub_145l(mats, col),
        build_frunk_lock_trim_panel(mats, col),
    ]
    biw_bvhs = load_biw_bvhs()
    ext_paint_bvh = load_ext_hood_bvh("11Mtl")
    ext_win_bvh = load_ext_hood_bvh("Window1Mtl")
    from mathutils import Vector as _Vec

    def _guard_against_ext_shell(obj, min_y: float, z_min_filter: float | None = None):
        me = obj.data
        mw = obj.matrix_world
        mw_inv = mw.inverted()
        adj_cnt = 0
        for v in me.vertices:
            cx, cy, cz = bl_to_car(mw @ v.co)
            if cy < min_y:
                continue
            if z_min_filter is not None and cz < z_min_filter:
                continue
            side_s = 1.0 if cx >= 0 else -1.0
            ax = abs(cx)
            orig_bl = car_to_bl(side_s * 0.42, cy, cz)
            dir_bl = _Vec((side_s, 0.0, 0.0))
            if cy > 0.88:
                hit_w, _, _, _ = ext_win_bvh.ray_cast(orig_bl, dir_bl, 0.45)
                if hit_w is not None and ax > abs(hit_w.x) - 0.0028:
                    ax = abs(hit_w.x) - 0.0034
                    adj_cnt += 1
                    v.co = mw_inv @ car_to_bl(side_s * ax, cy, cz)
            hit_p, _, _, _ = ext_paint_bvh.ray_cast(orig_bl, dir_bl, 0.55)
            if hit_p is not None and ax > abs(hit_p.x) - 0.0040:
                ax = abs(hit_p.x) - 0.0046
                adj_cnt += 1
                v.co = mw_inv @ car_to_bl(side_s * ax, cy, cz)
        if adj_cnt:
            me.update()
        return adj_cnt

    for o in objs:
        if o.name == "Liner991__pillars_abc_coupe":
            def _pillar_esc(x, y, z, bn):
                if y > 1.135 and abs(x) < 0.44:
                    return (0.0, -0.95, -0.30 if z > 0.08 else (0.30 if z < -0.78 else 0.0))
                if z > 0.10:
                    return (-math.copysign(0.76, x), -0.42, -0.49)
                if z < -0.76:
                    return (-math.copysign(0.76, x), -0.44, +0.48)
                return (-math.copysign(0.84, x), -0.54, 0.0)
            clear_obj_against_biw(o, biw_bvhs, _pillar_esc, step=0.0035, pad_margin=0.0025, max_iters=36, smooth_rings=2)
            adj_p = _guard_against_ext_shell(o, min_y=0.84, z_min_filter=0.08)
            if adj_p:
                clear_obj_against_biw(o, biw_bvhs, _pillar_esc, step=0.0025, pad_margin=0.0025, max_iters=24, smooth_rings=1)
            print(f"  [PILLAR_EXT_GUARD] adjusted_verts={adj_p}")
        elif o.name == "Liner991__visors_dome_console":
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (0.0, -0.82, -0.57),
                step=0.003, pad_margin=0.0025, max_iters=28, smooth_rings=1,
            )
        elif o.name == "Liner991__sills_carrera_s_seals":
            def _sill_esc(x, y, z, bn):
                if y > 1.12:
                    return (-math.copysign(0.55, x), -0.83, 0.0)
                if y > 0.42:
                    if z > 0.0:
                        return (-math.copysign(0.60, x), -0.20, -0.77)
                    return (-math.copysign(0.65, x), -0.15, 0.74)
                if y > 0.330:
                    return (-math.copysign(0.45, x), 0.89, 0.0)
                return (-math.copysign(0.95, x), 0.30, 0.0)
            clear_obj_against_biw(o, biw_bvhs, _sill_esc, step=0.003, pad_margin=0.0025, max_iters=44, smooth_rings=2)
            # Also verify aperture seal stays strictly INBOARD of exterior 11Mtl body & Window1Mtl glass!
            adj_cnt = _guard_against_ext_shell(o, min_y=0.36)
            if adj_cnt:
                clear_obj_against_biw(o, biw_bvhs, _sill_esc, step=0.0025, pad_margin=0.0025, max_iters=24, smooth_rings=1)
            print(f"  [APER_SEAL_EXT_GUARD] adjusted_verts={adj_cnt}")
        elif o.name == "Liner991__carpet_mats_2plus2":
            def _carp_esc(x, y, z, bn):
                if "firewall" in bn or "front_strut" in bn:
                    return (-math.copysign(0.25, x) if abs(x) > 0.50 else 0.0, 0.25, -0.94)
                if "front_side_members" in bn or "front_frunk_wheel" in bn:
                    return (-math.copysign(0.55, x), 0.45, -0.70)
                if "rear_" in bn:
                    return (-math.copysign(0.35, x) if abs(x) > 0.50 else 0.0, 0.40, 0.85)
                # floorpan_tunnel
                if abs(x) < 0.24 and y > 0.258:
                    return (math.copysign(0.45, x) if abs(x) > 0.06 else 0.0, 0.89, 0.0)
                return (0.0, 1.0, 0.0)
            clear_obj_against_biw(o, biw_bvhs, _carp_esc, step=0.004, pad_margin=0.0025, max_iters=64, smooth_rings=1)
        elif o.name in ("Frunk991__main_carpet_tub_145l", "Frunk991__lock_trim_panel"):
            def _ftub_esc(x, y, z, bn):
                if z > 1.85:
                    return (0.0, 0.20, -0.98)
                if z < 1.52:
                    return (0.0, 0.20, 0.98)
                return (-math.copysign(0.95, x), 0.30, 0.0)
            clear_obj_against_biw(o, biw_bvhs, _ftub_esc, step=0.003, pad_margin=0.0025, max_iters=32, smooth_rings=1)
    return objs


if __name__ == "__main__":
    run_7view_interior_pipeline(
        slug="cabin_liner",
        glb_filename="int-cabin-liner-991.glb",
        build_fn=build_all,
        context_glb=None,
        symmetry_axis="X",
        hero_az_grid=list(range(-180, 180, 20)),
        hero_el_grid=(14, 24, 34),
    )
