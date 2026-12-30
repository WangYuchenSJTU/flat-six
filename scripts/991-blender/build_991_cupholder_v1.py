# -*- coding: utf-8 -*-
"""Build 2012 Porsche 911 Carrera S (991.1) Glovebox-Top Retractable Dual Cupholder (991.552.194.01V08).

Provides BOTH:
  1. `add_cupholder_991_geom(...)` — reusable parametric geometry builder called directly by
     `build_991_int_dash_upper.py` to mount `Dash991__cupholder_retractable` in exact 1:1 Car Space
     above the passenger glovebox (`X = [-0.502, -0.108]`, `Y = [0.744, 0.778]`, `Z = [0.385, 0.415]`).
  2. Full standalone 7-view `blender-ref-modeling` pipeline (`audit | fit | fitfast | all`) against
     `C:/Users/Admin/Pictures/991_interior_stage2_7views/cupholder_991/refs/` outputting
     `C:/Users/Admin/Pictures/991_interior_stage3_models/cupholder_991/00_FINAL_7view_Ref_vs_Cycles2K.jpg`.

CLI usage:
  blender.exe -b --factory-startup --python build_991_cupholder_v1.py -- <round_tag> <audit|fit|fitfast|all>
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
    TAU,
    _make_oem_mat,
    add_cyl,
    add_rbox,
    cmat,
    cp,
    finalize_part,
)
from stage3_common import (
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

SLUG = "cupholder_991"
REFS_DIR = Path(r"C:\Users\Admin\Pictures\991_interior_stage2_7views") / SLUG / "refs"
OUT_DIR = Path(r"C:\Users\Admin\Pictures\991_interior_stage3_models") / SLUG

# Material slot indices shared between standalone 7-view mode & int-dash-upper-991 integration:
#   0 = matte-black PA66-GF30 cupholder housing & arms (trim_1e0)
#   1 = brushed Galvano Silver V08 flip-up trim flap & curved ring accents (silver_v08)
#   2 = dark anti-slip rubber grip pads & inner recess shadow (rubber_seal / trim_gloss_black)


def _add_arc_strip(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    r_in: float,
    r_out: float,
    half_h: float,
    ang0_deg: float,
    ang1_deg: float,
    segs: int,
    mat_idx: int,
):
    """Build a crisp chamfered partial cylindrical ring arc around Car-Space +Y axis (0 deg = -Z cabin-facing)."""
    cx, cy, cz = center
    rings = []
    # 6-point slightly beveled cross-section in (r, y)
    prof = [
        (r_in, -half_h * 0.84),
        (r_in + (r_out - r_in) * 0.14, -half_h),
        (r_out - (r_out - r_in) * 0.14, -half_h),
        (r_out, -half_h * 0.84),
        (r_out, half_h * 0.84),
        (r_out - (r_out - r_in) * 0.14, half_h),
        (r_in + (r_out - r_in) * 0.14, half_h),
        (r_in, half_h * 0.84),
    ]
    for i in range(segs + 1):
        u = i / segs
        ang = math.radians(ang0_deg + (ang1_deg - ang0_deg) * u)
        # 0 deg points toward -Z (cabin front), +90 deg toward +X, -90 deg toward -X, 180 deg toward +Z (cassette)
        dx = math.sin(ang)
        dz = -math.cos(ang)
        ring = [bm.verts.new(cp(cx + dx * pr, cy + py, cz + dz * pr)) for (pr, py) in prof]
        rings.append(ring)

    m = len(prof)
    new_faces = []
    for i in range(segs):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(m):
            kn = (k + 1) % m
            new_faces.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))
    new_faces.append(bm.faces.new(list(reversed(rings[0]))))
    new_faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = True


def add_cupholder_991_geom(
    bm: bmesh.types.BMesh,
    center_front_car: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: float = 1.0,
    cassette_depth: float | None = None,
    flap_half_w: float | None = None,
    flap_tilt_deg: float = 46.0,
    deploy_ext: float = 1.0,
    include_ears: bool = True,
    closed: bool = False,
    x_span_closed: tuple[float, float] | None = None,
    mat_black: int = 0,
    mat_silver: int = 1,
    mat_dark: int = 2,
):
    """Build authentic 2012 Porsche 991.1 Retractable Dual Cupholder (`991.552.194.01V08`) in Car Space.

    Coordinate convention (matching 991.1 Car Space):
      +X = left (toward driver / PCM when mounted on passenger side)
      +Y = up
      +Z = forward (into dashboard cavity behind the front face)
      -Z = rearward (extending into cabin toward passenger!)

    When `closed=True`, builds the sleek factory-flush closed Galvano Silver (V08) cover trim door
    swept cleanly across `x_span_closed` (matching the exact outer silver trim cross-section & PCM
    edge!) with the matte-black cupholder cassette housing & folded arms stowed behind it.
    """
    cx, cy, cz = center_front_car
    s = scale

    if closed:
        x0, x1 = x_span_closed if x_span_closed is not None else (cx - 0.196, cx + 0.196)
        nx = 18
        # Loft the exact 8-point sculpted Galvano Silver (V08) beveled trim cross-section matching
        # Shared991__dash_trim_cupholder outer piece at X=-0.556 (Y=0.741..0.774, Z_front=0.385..0.408)
        # sweeping smoothly to PCM right edge at X=-0.102 (Y=0.741..0.775, Z_front=0.397..0.415)!
        rings_silver = []
        rings_back = []
        for i in range(nx + 1):
            u = i / nx  # 0 at outer passenger end (x0=-0.553) -> 1 at PCM end (x1=-0.105)
            x = x0 + (x1 - x0) * u
            # Smooth dash curvature matching outer trim (Z_front=0.385) -> PCM bezel corner (Z_front=0.392)
            z_shift = 0.008 * (u ** 1.15)
            y_shift = -0.0015 * u
            # 8-point chamfered Galvano Silver outer bar profile in (y, z)
            prof_s = [
                (0.7735 + y_shift, 0.404 + z_shift),  # top-rear bevel
                (0.7720 + y_shift, 0.397 + z_shift),  # top-front shoulder
                (0.7655 + y_shift, 0.389 + z_shift),  # upper front chamfer
                (0.7460 + y_shift, 0.384 + z_shift),  # main brushed silver face bottom
                (0.7435 + y_shift, 0.389 + z_shift),  # lower front bevel
                (0.7430 + y_shift, 0.399 + z_shift),  # bottom-rear return
                (0.7520 + y_shift, 0.405 + z_shift),  # rear backing lower
                (0.7660 + y_shift, 0.406 + z_shift),  # rear backing upper
            ]
            rings_silver.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in prof_s])

            # Matte-black recessed cupholder cassette collar tucked directly behind the closed silver cover
            # (strictly clear of Shared991__dash_trim_cupholder rear quad at Z=0.418!)
            if 0.02 <= u <= 0.98:
                z_bk = min(0.4155, 0.4135 + 0.002 * u)
                prof_b = [
                    (0.7748 + y_shift, z_bk),
                    (0.7748 + y_shift, 0.401 + z_shift),
                    (0.7425 + y_shift, 0.398 + z_shift),
                    (0.7425 + y_shift, z_bk),
                ]
                rings_back.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in prof_b])

        def _loft_closed(rings, mat_i: int, smooth: bool):
            m = len(rings[0])
            new_fs = []
            for i in range(len(rings) - 1):
                r0, r1 = rings[i], rings[i + 1]
                for k in range(m):
                    kn = (k + 1) % m
                    new_fs.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))
            new_fs.append(bm.faces.new(list(reversed(rings[0]))))
            new_fs.append(bm.faces.new(rings[-1]))
            bmesh.ops.recalc_face_normals(bm, faces=new_fs)
            for f in new_fs:
                f.material_index = mat_i
                f.smooth = smooth

        _loft_closed(rings_silver, mat_silver, smooth=True)
        _loft_closed(rings_back, mat_black, smooth=False)

        # Subtle dark OEM upper & lower recessed shadow trim lips framing the pop-out flap
        for y_off, z_off in ((0.7752, 0.399), (0.7428, 0.392)):
            lip_rings = []
            for i in range(9):
                u = i / 8.0
                x = (x0 + 0.002) + ((x1 - 0.002) - (x0 + 0.002)) * u
                zs = 0.011 * (u ** 1.15)
                ys = -0.002 * u
                prof_l = [
                    (y_off + ys - 0.0011, z_off + zs - 0.0012),
                    (y_off + ys + 0.0011, z_off + zs - 0.0012),
                    (y_off + ys + 0.0011, z_off + zs + 0.0025),
                    (y_off + ys - 0.0011, z_off + zs + 0.0025),
                ]
                lip_rings.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in prof_l])
            _loft_closed(lip_rings, mat_dark, smooth=False)
        return

    # Core OEM dimensions (in metres at scale=1.0 -> ~246mm housing width, 114mm deep, 44mm tall)
    hw_box = 0.122 * s            # Cassette body half-width (244 mm)
    hh_box = 0.022 * s            # Cassette body half-height (44 mm)
    depth = (0.106 * s) if cassette_depth is None else cassette_depth
    z_mid = cz + depth * 0.5
    z_back = cz + depth

    # 1. Main matte-black PA66-GF30 injection-molded cassette housing shell (hollow front bay!)
    wall = 0.0055 * s
    # Top & bottom housing walls
    add_rbox(bm, hw_box, depth * 0.5, wall * 0.5, 0.0015 * s,
             cmat((cx, cy + hh_box - wall * 0.5, z_mid), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)
    add_rbox(bm, hw_box, depth * 0.5, wall * 0.5, 0.0015 * s,
             cmat((cx, cy - hh_box + wall * 0.5, z_mid), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)
    # Left & right side housing walls
    for side in (-1.0, 1.0):
        add_rbox(bm, wall * 0.55, depth * 0.5, hh_box, 0.0015 * s,
                 cmat((cx + side * (hw_box - wall * 0.55), cy, z_mid), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)
    # Recessed back closure wall + dark interior cavity baffle
    add_rbox(bm, hw_box - wall * 0.6, 0.005 * s, hh_box - wall * 0.5, 0.0012 * s,
             cmat((cx, cy, z_back - 0.005 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)
    bay_back_z = min(z_back - 0.008 * s, cz + 0.024 * s)
    add_rbox(bm, hw_box - wall * 1.2, 0.004 * s, hh_box - wall * 1.1, 0.001 * s,
             cmat((cx, cy, bay_back_z), (1, 0, 0), (0, 1, 0)), mat_dark, cuts=1)
    # Center divider & dual push-release latch tabs inside front bay (seen in 00_hero & 02_front!)
    add_rbox(bm, 0.014 * s, 0.011 * s, hh_box - wall * 1.1, 0.0012 * s,
             cmat((cx, cy, cz + 0.012 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)
    add_rbox(bm, 0.009 * s, 0.003 * s, 0.0035 * s, 0.0008 * s,
             cmat((cx, cy + 0.003 * s, cz + 0.002 * s), (1, 0, 0), (0, 1, 0)), mat_dark, cuts=1)

    # Molded structural stiffening ribs along bottom, rear & sides (clearly visible in 01_rear, 03_left, 06_bottom!)
    if depth > 0.040 * s:
        # Rear alignment guide pins (2 pins protruding slightly at rear corners, seen in 05_top & 06_bottom!)
        for side in (-1.0, 1.0):
            px = cx + side * (hw_box * 0.78)
            add_cyl(bm, cp(px, cy, z_back - 0.002 * s), cp(px, cy, z_back + 0.011 * s),
                    0.0048 * s, 0.0040 * s, mat_black, nseg=12)
        # Rear horizontal + vertical reinforcing grid ribs (seen in 01_rear!)
        add_rbox(bm, hw_box * 0.94, 0.0028 * s, 0.0025 * s, 0.0006 * s,
                 cmat((cx, cy + 0.002 * s, z_back + 0.0012 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)
        for rx_f in (-0.68, -0.34, 0.0, 0.34, 0.68):
            add_rbox(bm, 0.0022 * s, 0.0025 * s, hh_box * 0.84, 0.0005 * s,
                     cmat((cx + rx_f * hw_box, cy, z_back + 0.0012 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)
        # Underside grid ribs (seen in 06_bottom!)
        for rx_f in (-0.58, -0.20, 0.20, 0.58):
            add_rbox(bm, 0.0022 * s, depth * 0.44, 0.0020 * s, 0.0005 * s,
                     cmat((cx + rx_f * hw_box, cy - hh_box - 0.001 * s, z_mid), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)
        add_rbox(bm, hw_box * 0.90, 0.0022 * s, 0.0020 * s, 0.0005 * s,
                 cmat((cx, cy - hh_box - 0.001 * s, z_mid), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)
        # Side horizontal guide rails & clip ridges (seen in 03_left & 04_right!)
        for side in (-1.0, 1.0):
            for dy_r in (-0.008 * s, 0.004 * s):
                add_rbox(bm, 0.0025 * s, depth * 0.44, 0.0022 * s, 0.0005 * s,
                         cmat((cx + side * (hw_box + 0.0012 * s), cy + dy_r, z_mid), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)

    # Front perimeter bezel lip + left/right 2-hole mounting ears (matches 01_rear, 02_front, 05_top!)
    fw_bezel = (hw_box + 0.008 * s) if flap_half_w is None else max(hw_box + 0.008 * s, flap_half_w)
    add_rbox(bm, fw_bezel, 0.0055 * s, hh_box + 0.0025 * s, 0.0018 * s,
             cmat((cx, cy, cz + 0.0055 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)
    # Re-carve clean visible front dark mouth recess inside bezel face
    add_rbox(bm, hw_box - wall * 0.9, 0.003 * s, hh_box - wall * 0.9, 0.001 * s,
             cmat((cx, cy, cz + 0.0008 * s), (1, 0, 0), (0, 1, 0)), mat_dark, cuts=1)

    if include_ears:
        for side in (-1.0, 1.0):
            ex = cx + side * (hw_box + 0.015 * s)
            add_rbox(bm, 0.010 * s, 0.0045 * s, hh_box * 0.78, 0.0022 * s,
                     cmat((ex, cy - 0.001 * s, cz + 0.008 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)
            # Twin oblong mounting bolt slots
            for dy_h in (-0.0085 * s, 0.0085 * s):
                add_rbox(bm, 0.0036 * s, 0.0050 * s, 0.0036 * s, 0.001 * s,
                         cmat((ex + side * 0.001 * s, cy + dy_h, cz + 0.008 * s), (1, 0, 0), (0, 1, 0)), mat_dark, cuts=1)

    # 2. Hinged Galvano Silver (V08) Flip-Up Trim Cover Flap (991.552.383.00V08)
    #    Hinged along top front rim of cassette and flipped open upward & slightly cabin-ward (-Z) at `flap_tilt_deg`!
    flap_hw = (hw_box + 0.006 * s) if flap_half_w is None else flap_half_w
    flap_h = 0.036 * s
    hinge_y = cy + hh_box + 0.001 * s
    hinge_z = cz + 0.002 * s
    # Twin matte-black hinge knuckle brackets linking top cassette rim to underside of flip-up flap
    for side in (-1.0, 1.0):
        hx_k = cx + side * (hw_box * 0.68)
        add_rbox(bm, 0.0065 * s, 0.008 * s, 0.007 * s, 0.0012 * s,
                 cmat((hx_k, hinge_y + 0.004 * s, hinge_z + 0.001 * s), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)

    rad_f = math.radians(flap_tilt_deg)
    # Direction along flap from bottom hinge -> top lip in Car Space: +Y up, -Z toward cups (matches REF LEFT & REF HERO!)
    ty_f, tz_f = math.sin(rad_f), -math.cos(rad_f)
    # Outward normal (facing up-forward / toward passenger & sky): +Y cos + +Z sin
    ny_f, nz_f = math.cos(rad_f), math.sin(rad_f)

    def _add_flap_slab(hw_s: float, h0: float, h1: float, n0: float, n1: float, mat_i: int):
        corners = [
            cp(cx - hw_s, hinge_y + h0 * ty_f + n0 * ny_f, hinge_z + h0 * tz_f + n0 * nz_f),
            cp(cx + hw_s, hinge_y + h0 * ty_f + n0 * ny_f, hinge_z + h0 * tz_f + n0 * nz_f),
            cp(cx + hw_s, hinge_y + h1 * ty_f + n0 * ny_f, hinge_z + h1 * tz_f + n0 * nz_f),
            cp(cx - hw_s, hinge_y + h1 * ty_f + n0 * ny_f, hinge_z + h1 * tz_f + n0 * nz_f),
            cp(cx - hw_s, hinge_y + h0 * ty_f + n1 * ny_f, hinge_z + h0 * tz_f + n1 * nz_f),
            cp(cx + hw_s, hinge_y + h0 * ty_f + n1 * ny_f, hinge_z + h0 * tz_f + n1 * nz_f),
            cp(cx + hw_s, hinge_y + h1 * ty_f + n1 * ny_f, hinge_z + h1 * tz_f + n1 * nz_f),
            cp(cx - hw_s, hinge_y + h1 * ty_f + n1 * ny_f, hinge_z + h1 * tz_f + n1 * nz_f),
        ]
        vs = [bm.verts.new(p) for p in corners]
        fs = [
            bm.faces.new((vs[0], vs[3], vs[2], vs[1])),
            bm.faces.new((vs[4], vs[5], vs[6], vs[7])),
            bm.faces.new((vs[0], vs[1], vs[5], vs[4])),
            bm.faces.new((vs[2], vs[3], vs[7], vs[6])),
            bm.faces.new((vs[0], vs[4], vs[7], vs[3])),
            bm.faces.new((vs[1], vs[2], vs[6], vs[5])),
        ]
        bmesh.ops.recalc_face_normals(bm, faces=fs)
        for f in fs:
            f.material_index = mat_i
            f.smooth = False

    # Outer brushed Galvano Silver decorative skin + inner matte-black structural substrate
    _add_flap_slab(flap_hw, 0.0, flap_h, 0.0012 * s, 0.0044 * s, mat_silver)
    _add_flap_slab(flap_hw - 0.003 * s, 0.001 * s, flap_h - 0.001 * s, -0.0028 * s, 0.0012 * s, mat_black)

    # 3. Left & Right Articulated Swing-Out Folding Cupholder Arms + Split C-Rings + Drop Coaster Trays!
    cup_r_in = 0.0365 * s         # Inner beverage diameter ~73 mm (fits standard Porsche 911 bottle/coffee cup!)
    cup_r_out = 0.0450 * s        # Outer ring diameter ~90 mm
    ring_y = cy - 0.005 * s       # Seated inside lower half of cassette bay
    ring_z = cz - (0.072 * s * deploy_ext)
    cup_dx = 0.073 * s            # Center-to-center spacing ~146 mm (matching 02_front & 05_top cleanly!)
    coaster_y = ring_y - 0.062 * s

    for side in (-1.0, 1.0):
        rx = cx + side * cup_dx

        # 3a. Primary straight horizontal extension slide arm entering cassette bay
        arm_z0 = cz + 0.012 * s
        arm_z1 = ring_z + cup_r_out * 0.72
        add_rbox(bm, 0.0095 * s, abs(arm_z0 - arm_z1) * 0.5, 0.0075 * s, 0.0018 * s,
                 cmat((rx + side * 0.018 * s, ring_y, 0.5 * (arm_z0 + arm_z1)), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)

        # 3b. Angled diagonal V-brace folding pivot strut (signature Porsche 991 dual-arm geometry seen in 05_top & 06_bottom!)
        p_in = cp(cx + side * 0.022 * s, ring_y, cz + 0.010 * s)
        p_out = cp(rx - side * 0.014 * s, ring_y, ring_z + cup_r_out * 0.78)
        d_vec = p_out - p_in
        d_len = max(1e-5, d_vec.length)
        # Build flat rectangular V-brace link connecting cassette center pivot -> cup ring rear boss
        v_dir_car = ((rx - side * 0.014 * s) - (cx + side * 0.022 * s), 0.0, (ring_z + cup_r_out * 0.78) - (cz + 0.010 * s))
        v_mid_car = (
            0.5 * ((cx + side * 0.022 * s) + (rx - side * 0.014 * s)),
            ring_y,
            0.5 * ((cz + 0.010 * s) + (ring_z + cup_r_out * 0.78)),
        )
        add_rbox(bm, d_len * 0.52, 0.0075 * s, 0.0070 * s, 0.0016 * s,
                 cmat(v_mid_car, v_dir_car, (0, 1, 0)), mat_black, cuts=1)

        # Rear hinge bridge joining both arm struts solidly onto the cup ring back
        add_rbox(bm, 0.026 * s, 0.012 * s, 0.0085 * s, 0.002 * s,
                 cmat((rx, ring_y, ring_z + cup_r_out * 0.90), (1, 0, 0), (0, 1, 0)), mat_black, cuts=2)

        # 3c. Main matte-black circular beverage support ring (open 52-degree split gap at cabin front 0 deg!)
        _add_arc_strip(bm, (rx, ring_y, ring_z), cup_r_in, cup_r_out, 0.0072 * s, 24.0, 336.0, segs=36, mat_idx=mat_black)

        # 3d. Iconic curved brushed Galvano Silver (V08) adjustable spring-clamp outer trim arcs on left & right jaws!
        _add_arc_strip(bm, (rx, ring_y + 0.0008 * s, ring_z), cup_r_out - 0.0022 * s, cup_r_out + 0.0026 * s,
                       0.0062 * s, 26.0, 138.0, segs=18, mat_idx=mat_silver)
        _add_arc_strip(bm, (rx, ring_y + 0.0008 * s, ring_z), cup_r_out - 0.0022 * s, cup_r_out + 0.0026 * s,
                       0.0062 * s, 222.0, 334.0, segs=18, mat_idx=mat_silver)

        # Inner matte-dark anti-slip ribbed rubber retention pads gripping the cup
        for deg_p in (70.0, 180.0, 290.0):
            ang = math.radians(deg_p)
            px = rx + math.sin(ang) * (cup_r_in - 0.0012 * s)
            pz = ring_z - math.cos(ang) * (cup_r_in - 0.0012 * s)
            add_rbox(bm, 0.0045 * s, 0.0065 * s, 0.0022 * s, 0.0008 * s,
                     cmat((px, ring_y, pz), (math.cos(ang), 0, math.sin(ang)), (0, 1, 0)), mat_dark, cuts=1)

        # 3e. Twin vertical drop-down folding support struts linking cup ring -> bottom circular coaster tray!
        for s_leg in (-1.0, 1.0):
            lx = rx + s_leg * (0.019 * s)
            p_top = cp(lx, ring_y - 0.002 * s, ring_z + cup_r_in * 0.86)
            p_bot = cp(lx, coaster_y + 0.002 * s, ring_z + cup_r_in * 0.72)
            # Crisp solid vertical drop strut connecting ring directly into lower coaster hinge barrel (0 floating!)
            add_cyl(bm, p_top, p_bot, 0.0044 * s, 0.0040 * s, mat_black, nseg=8)
            # Lower hinge barrel knuckle at coaster rear
            add_cyl(bm, cp(lx - 0.005 * s, coaster_y + 0.002 * s, ring_z + cup_r_in * 0.72),
                    cp(lx + 0.005 * s, coaster_y + 0.002 * s, ring_z + cup_r_in * 0.72),
                    0.0048 * s, 0.0048 * s, mat_black, nseg=12)

        # 3f. Circular dished matte-black bottom cup support coaster tray with raised outer lip!
        co_r = 0.032 * s
        co_z = ring_z - 0.002 * s
        # Bottom disc
        add_cyl(bm, cp(rx, coaster_y - 0.0032 * s, co_z), cp(rx, coaster_y + 0.0016 * s, co_z),
                co_r * 0.94, co_r, mat_black, nseg=32)
        # Raised outer retaining rim around coaster perimeter
        _add_arc_strip(bm, (rx, coaster_y + 0.0028 * s, co_z), co_r * 0.86, co_r, 0.0024 * s, 0.0, 360.0, segs=32, mat_idx=mat_black)
        # Inner dark anti-slip coaster pad
        add_cyl(bm, cp(rx, coaster_y + 0.0014 * s, co_z), cp(rx, coaster_y + 0.0022 * s, co_z),
                co_r * 0.84, co_r * 0.84, mat_dark, nseg=28)
        # Rear hinge tab connecting coaster disc cleanly into the twin lower hinge barrels
        add_rbox(bm, 0.024 * s, 0.012 * s, 0.0035 * s, 0.0012 * s,
                 cmat((rx, coaster_y + 0.001 * s, co_z + co_r * 0.74), (1, 0, 0), (0, 1, 0)), mat_black, cuts=1)


def _build_standalone_materials():
    return [
        # 0: Satin matte-black PA66-GF30 Porsche interior trim plastic (1E0)
        _make_oem_mat("OEM_Cupholder_Black1E0", (0.018, 0.019, 0.022), (0.032, 0.034, 0.038), 0.04, 0.34, 0.44, 240.0, 0.025, 0.48),
        # 1: Brushed Galvano Silver metallic Porsche dash trim (V08)
        _make_oem_mat("OEM_Cupholder_GalvanoV08", (0.66, 0.68, 0.71), (0.80, 0.82, 0.85), 0.92, 0.18, 0.28, 220.0, 0.02, 0.64),
        # 2: Deep matte rubber grip / recessed shadow baffle
        _make_oem_mat("OEM_Cupholder_Rubber", (0.010, 0.010, 0.012), (0.018, 0.019, 0.021), 0.0, 0.72, 0.84, 320.0, 0.05, 0.40),
    ]


def build_standalone():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = _build_standalone_materials()
    bm = bmesh.new()
    add_cupholder_991_geom(
        bm,
        center_front_car=(0.0, 0.0, 0.0),
        scale=1.0,
        cassette_depth=0.106,
        flap_half_w=None,
        flap_tilt_deg=46.0,
        deploy_ext=1.0,
        include_ears=True,
        mat_black=0,
        mat_silver=1,
        mat_dark=2,
    )
    obj = finalize_part("Dash991__cupholder_retractable", bm, mats, sharp_deg=42.0)
    return [obj], mats


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["round_1", "audit"]
    rtag = argv[0]
    mode = argv[1] if len(argv) > 1 else "audit"

    objs, mats = build_standalone()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rep = audit_assembly(objs, out_dir=str(OUT_DIR), gap_tol=0.008, symmetry_axis="X")
    print(
        f"AUDIT_CUPHOLDER passed={rep['passed']} tris={rep['triangles']} "
        f"floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} "
        f"non_manifold={len(rep.get('non_manifold', []))}"
    )
    if mode == "audit":
        return

    fit_dir = OUT_DIR / rtag
    fit_dir.mkdir(parents=True, exist_ok=True)
    verts = gather_verts(objs)

    if mode in ("fit", "fitfast"):
        specs = build_7view_fit_specs(
            REFS_DIR,
            hero_az_grid=list(range(-180, 180, 20)),
            hero_el_grid=(14, 24, 34),
        )
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(fit_dir), fast=(mode == "fitfast"), with_edges=True, top_k=2 if mode == "fit" else 1)
        compose_round_sheet(SLUG, rtag, REFS_DIR, fit_dir)
        res = json.loads((fit_dir / "camera_fit.json").read_text(encoding="utf-8"))
        s = res.get("_summary", {})
        print(
            f"FIT_CUPHOLDER {rtag}: mean_iou={s.get('mean_iou', 0):.4f} "
            f"min_iou={s.get('min_iou', 0):.4f} ({s.get('worst_view', '-')}) "
            f"ef1={s.get('mean_edge_f1', 0):.4f} inner_f1={s.get('mean_inner_edge_f1', 0):.4f}"
        )
        return

    if mode == "all":
        t0 = time.time()
        studio_dir = OUT_DIR / "final_studio_7views"
        studio_dir.mkdir(parents=True, exist_ok=True)
        with gpu_lock():
            setup_cycles(64, res=(960, 720))
            stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.72)
            views = load_fitted_views(str(fit_dir), {}, margin=0.05, add_missing=True)
            floor_obj = bpy.data.objects.get("Floor")
            for vn, (d, kw) in views.items():
                if floor_obj is not None:
                    floor_obj.hide_render = (vn == "bottom" or float(d[2]) < 0.02)
                render_view(stage, verts, d, str(studio_dir / f"studio_{vn}.png"), nogrid=True, **kw)
            if floor_obj is not None:
                floor_obj.hide_render = False
        compose_final_studio_sheet(
            SLUG,
            REFS_DIR,
            studio_dir,
            fit_dir / "camera_fit.json",
            OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
        )
        print(f"DONE_CUPHOLDER_7VIEW sec={time.time() - t0:.2f} -> {OUT_DIR / '00_FINAL_7view_Ref_vs_Cycles2K.jpg'}")


if __name__ == "__main__":
    main()
