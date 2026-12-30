# -*- coding: utf-8 -*-
"""Build 991.1 Carrera S Coupe Door-Mounted Frameless Window Inner Beltline Scraper,
Front Mirror-Triangle Corner Gusset & Door-Card Perimeter Cushion Seal (991.537.377.02 Left / 378.02 Right).

Measured & fitted directly against ALL THREE live 3D surfaces simultaneously (per locked postmortem rule):
  1. `.local/flat-six/carrera-s-991-1.glb` `Window1Mtl` frameless door glass + `11Mtl` outer door skin
  2. `.local/garage-models/boxster-primary.glb` `leftDoorTrim__interior_065__01` upper leather bolster
  3. `.local/garage-models/991/biw-991.glb` door aperture & B-pillar flanges (`0` BIW clashes!)

Verified against archived OEM real photos 01-05 & 08 (`coupe_door_seals_991/oem_real_photos/`):
  - Sleek stepped matte-black EPDM + velvet-flocked inner window beltline wipe lip bridging the exact
    17-21 mm vertical gap between the leather door top and bottom edge of the frameless door glass,
    overlapping 7 mm up the inside of the glass while staying strictly >= 2.0 mm INBOARD of Window1Mtl
    so it NEVER clips or pokes through the exterior glass!
  - Molded triangular EPDM front mirror-corner gusset (photo 02)
  - Continuous slim matte-black EPDM door-edge perimeter seal hugging the door-card front, bottom & rear
    perimeter strictly inboard of 11Mtl outer door skin (photos 01, 03, 04, 05)

Exports:
  - `.local/garage-models/991/door-seals-991.glb` (loaded by `shared-interior-991.ts` onto `pm991-int-doors`,
    so hiding left/right door hides its door-mounted beltline seal cleanly!)
  - Also rebuilds clean `.local/garage-models/991/shared-doors-991.glb` (stripping any stale rubber faces
    and merging our verified glass-fitted beltline seals with 0 BIW clashes!)

Run:
  blender -b --factory-startup --python scripts/991-blender/build_991_door_seals.py
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from biw_clearance_lib import bl_to_car, car_to_bl, clear_obj_against_biw, count_obj_biw_overlaps, load_biw_bvhs
from chassis991_lib import FLAT_SIX_991_DIR, cmat, cp
from int991_common import (
    add_loft_solid_c,
    add_rbox,
    build_interior_materials,
    finalize_interior_part,
)
from refmodel_toolkit import audit_assembly

FLATSIX = BENCH_DIR.parents[1]
EXT_GLB = FLATSIX / ".local" / "flat-six" / "carrera-s-991-1.glb"
BOXSTER_GLB = FLATSIX / ".local" / "garage-models" / "boxster-primary.glb"
DOOR_SEALS_GLB = FLAT_SIX_991_DIR / "door-seals-991.glb"
SHARED_DOORS_GLB = FLAT_SIX_991_DIR / "shared-doors-991.glb"
SCRATCH_OUT = Path(r"C:\Users\Admin\.gemini\antigravity\brain\c28c32ff-8c08-44d0-8e5e-1e31a60133f3\scratch\door_seals_audit")
SCRATCH_OUT.mkdir(parents=True, exist_ok=True)


def _build_car_bvh(objs, extra_mat=None):
    vs, ts = [], []
    off = 0
    deps = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        M = (extra_mat @ o.matrix_world) if extra_mat else o.matrix_world
        for v in me.vertices:
            vs.append(Vector(bl_to_car(M @ v.co)))
        for t in me.loop_triangles:
            ts.append((t.vertices[0] + off, t.vertices[1] + off, t.vertices[2] + off))
        off += len(me.vertices)
        eo.to_mesh_clear()
    return BVHTree.FromPolygons(vs, ts), np.array([[v.x, v.y, v.z] for v in vs], dtype=np.float64)


def load_reference_bvhs():
    """Load Window1Mtl, 11Mtl (exterior shell), and boxster left door bolster BVHs in 991.1 Car Space."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(EXT_GLB))
    bpy.context.view_layer.update()
    ext_meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    aw = [o.matrix_world @ v.co for o in ext_meshes for v in o.data.vertices]
    scale = 4.491 / (max(p.y for p in aw) - min(p.y for p in aw))
    cx = 0.5 * (min(p.x for p in aw) + max(p.x for p in aw)) * scale
    cy = 0.5 * (min(p.y for p in aw) + max(p.y for p in aw)) * scale
    mz = min(p.z for p in aw) * scale
    Mn = Matrix.Translation((-cx, -cy, -mz)) @ Matrix.Scale(scale, 4)

    win_objs = [o for o in ext_meshes if any(m and m.name == "Window1Mtl" for m in o.data.materials)]
    paint_objs = [o for o in ext_meshes if any(m and m.name == "11Mtl" for m in o.data.materials)]
    trim_objs = [o for o in ext_meshes if any(m and m.name == "Meshesbody0791Mtl" for m in o.data.materials)]
    win_bvh, win_pts = _build_car_bvh(win_objs, Mn)
    paint_bvh, _ = _build_car_bvh(paint_objs, Mn)
    trim_bvh, _ = _build_car_bvh(trim_objs, Mn)

    # Filter left (+X) front door glass points
    ld = win_pts[(win_pts[:, 0] > 0.54) & (win_pts[:, 2] > -0.60) & (win_pts[:, 2] < 0.62) & (win_pts[:, 1] > 0.88)]
    b_line_z = -0.505 - 0.34 * (ld[:, 1] - 0.90)
    ld_glass_pts = ld[ld[:, 2] > b_line_z]

    # Load boxster left door upper leather bolster (shifted by CABIN_OFFSET = (0, 0.115, -0.025))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(BOXSTER_GLB))
    bpy.context.view_layer.update()
    shift_bl = Matrix.Translation(car_to_bl(0.0, 0.115, -0.025))
    door_objs = [
        o for o in bpy.data.objects
        if o.type == "MESH" and o.name in (
            "Cabin__door-trim__leftDoorTrim__interior_065__01",
            "Cabin__door-trim__leftDoorTrim__interior_009__01__part_004",
        )
    ]
    door_bvh, door_pts = _build_car_bvh(door_objs, shift_bl)
    return win_bvh, paint_bvh, trim_bvh, ld_glass_pts, door_bvh, door_pts


def sample_left_beltline_station(z: float, win_bvh: BVHTree, paint_bvh: BVHTree, ld_glass_pts: np.ndarray, door_pts: np.ndarray):
    """Return exact (x_door_top, y_door_top, x_glass_bot, y_glass_bot, x_glass_top_lip) for left (+X) door at Z."""
    # Exact bottom edge of left door glass at Z
    sub_g = ld_glass_pts[np.abs(ld_glass_pts[:, 2] - z) < 0.032]
    if len(sub_g):
        ib = int(np.argmin(sub_g[:, 1]))
        xg_b, yg_b = float(sub_g[ib, 0]), float(sub_g[ib, 1])
    else:
        t = (z - (-0.48)) / (0.415 - (-0.48))
        xg_b = 0.706 + 0.027 * t
        yg_b = 0.924 - 0.025 * t

    # Raycast +X from cabin interior at (yg_b + 0.008, z) onto Window1Mtl to get exact glass inner-face X
    hit_g, _, _, _ = win_bvh.ray_cast(Vector((0.55, yg_b + 0.008, z)), Vector((1.0, 0.0, 0.0)), 0.30)
    xg_upper = float(hit_g.x) if hit_g is not None else (xg_b - 0.003)

    # Also raycast +X onto exterior 11Mtl painted door skin below beltline to enforce strict inboard limit!
    hit_p, _, _, _ = paint_bvh.ray_cast(Vector((0.55, yg_b - 0.016, z)), Vector((1.0, 0.0, 0.0)), 0.35)
    xp_below = float(hit_p.x) if hit_p is not None else (xg_b + 0.025)

    # Exact upper leather bolster crest (x_d, y_d) at Z (filter out mirror triangle spike > 0.905 at Z > 0.33)
    sub_d = door_pts[(np.abs(door_pts[:, 2] - z) < 0.045) & (door_pts[:, 1] > 0.855) & (door_pts[:, 1] < 0.908)]
    if len(sub_d):
        id_ = int(np.argmax(sub_d[:, 1]))
        yd = float(sub_d[id_, 1])
        near = sub_d[sub_d[:, 1] > yd - 0.010]
        xd_out = float(near[:, 0].max())
    else:
        t = (z - (-0.48)) / (0.415 - (-0.48))
        xd_out = 0.703 + 0.024 * t
        yd = 0.903 - 0.022 * t

    return xd_out, yd, xg_b, yg_b, xg_upper, xp_below


def build_door_seal_side(side: float, win_bvh, paint_bvh, ld_glass_pts, door_pts, mats, col):
    """Build sleek, OEM-accurate 991.537.377.02 (Left) / 378.02 (Right) frameless window inner
    beltline scraper, front triangular corner gusset, and slim lower door-card perimeter seal."""
    bm = bmesh.new()
    # 0: matte EPDM rubber seal, 1: velvet-flocked glass wipe lip, 2: satin matte-black OEM 1E0 interior mirror triangle
    mat_flocked = bpy.data.materials.new(f"OEM991_EPDM_FlockedFelt_{'L' if side > 0 else 'R'}")
    mat_flocked.use_nodes = True
    bsdf = mat_flocked.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.012, 0.013, 0.015, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.92
    mat_list = [mats["rubber_seal"], mat_flocked, mats["trim_1e0"]]

    # =========================================================================
    # 1. FRAMELESS WINDOW INNER BELTLINE SCRAPER / WIPE LIP (Z = -0.476 .. +0.415)
    #    Runs cleanly along the ENTIRE frameless door glass bottom edge right up to
    #    the rear vertical edge of the 1:1 exterior-aligned 991.1 interior mirror
    #    triangle (`Z = +0.413`, matching Window1Mtl front edge & real OEM photo 02)!
    # =========================================================================
    zs = np.linspace(-0.476, 0.415, 36)
    raw_stations = [sample_left_beltline_station(float(z), win_bvh, paint_bvh, ld_glass_pts, door_pts) for z in zs]

    # Light 3-point moving average on (xd_out, yd, xg_b, yg_b, xg_upper) for silky Class-A sweep
    arr = np.array(raw_stations, dtype=np.float64)
    sm = arr.copy()
    for _ in range(2):
        for i in range(1, len(sm) - 1):
            sm[i] = 0.25 * sm[i - 1] + 0.50 * sm[i] + 0.25 * sm[i + 1]

    belt_sections = []
    for i, z in enumerate(zs):
        xd_out, yd, xg_b, yg_b, xg_up, xp_bel = sm[i]
        # Subtle 18 mm tuck right into the 991.1 interior mirror-triangle rear base seam (Z = 0.397..0.415)
        t_tuck = max(0.0, min(1.0, (float(z) - 0.397) / 0.018))
        # Safe outboard ceiling: NEVER touch Window1Mtl (2.4 mm clearance) or 11Mtl (4.5 mm clearance)
        x_lim_low = min(xg_b - 0.0024, xp_bel - 0.0045)
        x_lim_hi = min(xg_up - 0.0024, xg_b - 0.0028)
        # Inboard base hugs top crest of door leather smoothly without protruding awkwardly into cabin
        x_in_base = min(xd_out - 0.0075, x_lim_low - 0.0085) + 0.0035 * t_tuck
        x_in_mid = min(xd_out - 0.0030, x_lim_hi - 0.0055) + 0.0020 * t_tuck
        y_base = yd - 0.0075        # tucks 7.5 mm cleanly behind/into leather top crest (zero gap!)
        y_shoulder = yd + 0.0030 - 0.0015 * t_tuck
        y_tip = yg_b + 0.0075 - 0.0030 * t_tuck

        # 10-point sleek stepped OEM scraper cross-section (CCW in XY for +Z sweep)
        pts_2d = [
            (x_in_base,         y_base),
            (x_in_base - 0.001, y_shoulder - 0.002),
            (x_in_mid,          y_shoulder + 0.003),
            (x_lim_hi - 0.0042, y_tip - 0.003),
            (x_lim_hi - 0.0028, y_tip),
            (x_lim_hi - 0.0006, y_tip + 0.0005),
            (x_lim_hi,          y_tip - 0.0025),
            (x_lim_low,         yg_b - 0.003),
            (x_lim_low - 0.001, y_base + 0.001),
            (0.5 * (x_in_base + x_lim_low), y_base - 0.001),
        ]
        if side < 0:
            pts_2d = [(-px, py) for (px, py) in reversed(pts_2d)]
        belt_sections.append([(px, py, float(z)) for (px, py) in pts_2d])

    add_loft_solid_c(bm, belt_sections, mat_idx=0, cap_ends=True)

    # Secondary super-slim velvet-flocked inner glass wipe bead right along the top-outboard edge (photo 08!)
    wipe_sections = []
    for i, z in enumerate(zs):
        _, _, xg_b, yg_b, xg_up, _ = sm[i]
        t_tuck = max(0.0, min(1.0, (float(z) - 0.397) / 0.018))
        x_lim_hi = min(xg_up - 0.0020, xg_b - 0.0024)
        y_tip = yg_b + 0.0072 - 0.0030 * t_tuck
        r_x = 0.0016 * (1.0 - 0.35 * t_tuck)
        r_y = 0.0026 * (1.0 - 0.35 * t_tuck)
        cx_w = x_lim_hi - r_x
        ring = []
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0
            ring.append((cx_w + r_x * math.cos(a), y_tip + r_y * math.sin(a)))
        if side < 0:
            ring = [(-px, py) for (px, py) in reversed(ring)]
        wipe_sections.append([(px, py, float(z)) for (px, py) in ring])
    add_loft_solid_c(bm, wipe_sections, mat_idx=1, cap_ends=True)

    # =========================================================================
    # 1B. TRUE 991.1 INTERIOR MIRROR-CORNER TRIANGLE COVER (991.555.275/276)
    #     Replaces the misaligned 981 Boxster triangle with a sleek, slim OEM
    #     satin matte-black trim matched 1:1 to `carrera-s-991-1.glb` exterior
    #     `Object_20` black corner triangle (Y=0.898..0.988, Z_rear=0.413->0.392,
    #     Z_front=0.492->0.395), tapering smoothly to a crisp pointed apex and
    #     clearing the A-pillar EPDM aperture seal cleanly along its front slope!
    # =========================================================================
    # Slice tuple: (y, z_rear, z_front, x_out, thickness_inboard)
    # Kept strictly monotonic on cabin face x_in = x_out - th_in (0.7105 -> 0.6948) so it seats
    # straight & flush atop the rounded door leather bolster crest with ZERO banana twist or pinch!
    tri_slices = [
        (0.866, 0.4130, 0.4910, 0.7285, 0.0180),  # x_in=0.7105 tucked cleanly into door leather bolster crest
        (0.884, 0.4130, 0.4920, 0.7305, 0.0200),  # x_in=0.7105 straight flush beltline transition
        (0.900, 0.4130, 0.4910, 0.7290, 0.0190),  # x_in=0.7100 exact base of exterior Object_20 corner triangle
        (0.920, 0.4080, 0.4840, 0.7220, 0.0145),  # x_in=0.7075 smooth gentle inward sweep
        (0.940, 0.4030, 0.4640, 0.7130, 0.0095),  # x_in=0.7035 mid section matching Object_20 1:1
        (0.958, 0.3975, 0.4410, 0.7060, 0.0065),  # x_in=0.6995 upper mid section
        (0.974, 0.3935, 0.4170, 0.7005, 0.0045),  # x_in=0.6960 smooth taper toward apex
        (0.983, 0.3925, 0.4030, 0.6980, 0.0032),  # x_in=0.6948 fine upper tip
        (0.988, 0.3925, 0.3955, 0.6970, 0.0022),  # x_in=0.6948 crisp pointed apex matching exterior Object_20!
    ]
    tri_sections = []
    for (yt, zr, zf, xo, th_in) in tri_slices:
        dz = max(0.0025, zf - zr)
        xi = xo - th_in
        xm = xo - th_in * 0.48
        # Sleek slim 10-point automotive-beveled cross-section (flat glass-facing back, gently crowned cabin face)
        pts_t = [
            (xo,                zr + 0.0003),
            (xo,                zr + dz * 0.35),
            (xo,                zr + dz * 0.70),
            (xo,                zf - 0.0003),
            (xm,                zf),
            (xi + th_in * 0.14, zf - dz * 0.15),
            (xi,                zr + dz * 0.62),
            (xi,                zr + dz * 0.32),
            (xi + th_in * 0.16, zr + dz * 0.10),
            (xm,                zr),
        ]
        if side < 0:
            pts_t = [(-px, pz) for (px, pz) in reversed(pts_t)]
        tri_sections.append([(px, yt, pz) for (px, pz) in pts_t])
    add_loft_solid_c(bm, tri_sections, mat_idx=2, cap_ends=True)

    # =========================================================================
    # 2. CONTINUOUS SLIM DOOR-CARD PERIMETER CUSHION SEAL (real photos 01, 03, 04, 05)
    #    Starts strictly BELOW the door front nose (Y <= 0.830) so it NEVER peeks up into the
    #    mirror-triangle window corner, running cleanly around front/bottom/rear door-card perimeter!
    # =========================================================================
    perim_ctrl = [
        # Front vertical door-card edge starting strictly below mirror triangle & door-top nose
        (0.716, 0.822, +0.465),
        (0.720, 0.740, +0.492),
        (0.722, 0.625, +0.520),
        (0.720, 0.490, +0.515),
        (0.716, 0.402, +0.465),
        # Lower door-card bottom edge (strictly ABOVE sill Y=0.355 so zero clash!)
        (0.714, 0.386, +0.320),
        (0.715, 0.384, +0.080),
        (0.714, 0.384, -0.180),
        (0.710, 0.392, -0.370),
        (0.706, 0.435, -0.448),
        # Rear vertical door-card edge ascending cleanly ahead of B-pillar back up to rear beltline
        (0.704, 0.560, -0.468),
        (0.702, 0.710, -0.474),
        (0.701, 0.830, -0.476),
        (0.701, 0.896, -0.476),
    ]
    # Clamp every perimeter control point strictly >= 6 mm inboard of exterior 11Mtl door skin!
    perim_safe = []
    for (px, py, pz) in perim_ctrl:
        hit_p, _, _, _ = paint_bvh.ray_cast(Vector((0.50, py, pz)), Vector((1.0, 0.0, 0.0)), 0.45)
        x_s = px
        if hit_p is not None:
            x_s = min(x_s, float(hit_p.x) - 0.007)
        perim_safe.append((side * x_s, py, pz))

    # Subdivide smoothly along perimeter & sweep a compact 4.2mm x 5.2mm D-profile EPDM bead
    perim_pts = []
    for i in range(len(perim_safe) - 1):
        p0 = Vector(perim_safe[i])
        p1 = Vector(perim_safe[i + 1])
        steps = 4
        for s in range(steps):
            perim_pts.append(p0.lerp(p1, s / steps))
    perim_pts.append(Vector(perim_safe[-1]))

    perim_secs = []
    for i, pt in enumerate(perim_pts):
        p_prev = perim_pts[max(0, i - 1)]
        p_next = perim_pts[min(len(perim_pts) - 1, i + 1)]
        tang = (p_next - p_prev).normalized()
        out_x = Vector((side, 0.0, 0.0))
        binrm = tang.cross(out_x)
        if binrm.length < 1e-4:
            binrm = Vector((0.0, 1.0, 0.0))
        binrm.normalize()
        in_x = binrm.cross(tang).normalized()
        if in_x.x * side < 0:
            in_x = -in_x
        ring = []
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0
            rx = 0.0040 * math.cos(a)
            ry = 0.0048 * math.sin(a)
            v = pt + in_x * rx + binrm * ry
            ring.append((v.x, v.y, v.z))
        perim_secs.append(ring)
    add_loft_solid_c(bm, perim_secs, mat_idx=0, cap_ends=True)

    obj_name = "DoorSeal991__left" if side > 0 else "DoorSeal991__right"
    return finalize_interior_part(obj_name, bm, mat_list, col)


def verify_exterior_clearance(objs: list[bpy.types.Object], win_bvh: BVHTree, paint_bvh: BVHTree, trim_bvh: BVHTree):
    """Mathematically verify EVERY vertex of door seals & interior mirror triangles stays strictly INBOARD
    of Window1Mtl, 11Mtl, and exterior Meshesbody0791Mtl black window-corner trim!"""
    violations = 0
    for o in objs:
        side = 1.0 if o.name.endswith("_left") else -1.0
        me = o.data
        mw = o.matrix_world
        mw_inv = mw.inverted()
        for v in me.vertices:
            cx, cy, cz = bl_to_car(mw @ v.co)
            ax = abs(cx)
            moved = False
            # Check Window1Mtl when Y > 0.885
            if cy > 0.885:
                hit_g, _, _, _ = win_bvh.ray_cast(Vector((0.50, cy, cz)), Vector((1.0, 0.0, 0.0)), 0.40)
                if hit_g is not None and ax > hit_g.x - 0.0018:
                    ax = hit_g.x - 0.0022
                    moved = True
            # Check exterior Meshesbody0791Mtl black corner triangle when Y > 0.895 & Z > 0.38
            if cy > 0.895 and cz > 0.380:
                hit_t, _, _, _ = trim_bvh.ray_cast(Vector((0.50, cy, cz)), Vector((1.0, 0.0, 0.0)), 0.40)
                if hit_t is not None and ax > hit_t.x - 0.0020:
                    ax = hit_t.x - 0.0024
                    moved = True
            # Check 11Mtl paint skin
            hit_p, _, _, _ = paint_bvh.ray_cast(Vector((0.45, cy, cz)), Vector((1.0, 0.0, 0.0)), 0.50)
            if hit_p is not None and ax > hit_p.x - 0.0035:
                ax = hit_p.x - 0.0040
                moved = True
            if moved:
                violations += 1
                v.co = mw_inv @ car_to_bl(side * ax, cy, cz)
        me.update()
    print(f"DOOR_SEAL_EXTERIOR_CLAMP_ADJUSTMENTS={violations}")


def sync_static_shared_doors_glb(biw_bvhs: dict):
    """Sync verified glass-fitted beltline seals & 991.1 mirror triangle into `.local/garage-models/991/shared-doors-991.glb`,
    stripping any stale EPDM faces and misaligned 981 mirror-triangle faces first, verifying 0 BIW overlaps!"""
    backup_src = Path(r"C:\Users\Admin\.gemini\antigravity\brain\a9bc4486-b01c-493d-a55a-4bed9c4173cb\scratch\biw_clean_backups\shared-doors-991.glb")
    src = backup_src if backup_src.exists() else SHARED_DOORS_GLB

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
    bpy.context.view_layer.update()

    # Strip any stale EPDM faces + misaligned 981 Boxster mirror-triangle faces from shared-doors backup
    for o in [o for o in bpy.data.objects if o.type == "MESH" and "door_panel_" in o.name]:
        rm_indices = {i for i, m in enumerate(o.data.materials) if m and "EPDM" in m.name}
        tri981_indices = {
            i for i, m in enumerate(o.data.materials)
            if m and ("material_038" in m.name or "PlatinumGrey" in m.name)
        }
        bm = bmesh.new()
        bm.from_mesh(o.data)
        mw = o.matrix_world
        dead = []
        for f in bm.faces:
            if f.material_index in rm_indices:
                dead.append(f)
            elif f.material_index in tri981_indices:
                # 981 mirror-triangle cover occupies |X|=0.692..0.730, Y=0.875..0.945, Z=0.354..0.422
                fc = bl_to_car(mw @ f.calc_center_median())
                if 0.690 <= abs(fc[0]) <= 0.732 and 0.874 <= fc[1] <= 0.946 and 0.354 <= fc[2] <= 0.422:
                    dead.append(f)
        if dead:
            bmesh.ops.delete(bm, geom=dead, context="FACES")
            bm.to_mesh(o.data)
            o.data.update()
            print(f"  Stripped {len(dead)} stale EPDM / 981-triangle faces from {o.name}")
        bm.free()

    bpy.ops.import_scene.gltf(filepath=str(DOOR_SEALS_GLB))
    bpy.context.view_layer.update()

    for suf in ("left", "right"):
        base_obj = bpy.data.objects.get(f"Shared991__door_panel_{suf}")
        seal_obj = bpy.data.objects.get(f"DoorSeal991__{suf}")
        if base_obj and seal_obj:
            bpy.ops.object.select_all(action="DESELECT")
            seal_obj.select_set(True)
            base_obj.select_set(True)
            bpy.context.view_layer.objects.active = base_obj
            bpy.ops.object.join()

    def _door_esc(x, y, z, bn):
        return (-math.copysign(0.18, x), 0.0, 0.98)

    total_rem = 0
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        ov = count_obj_biw_overlaps(o, biw_bvhs)
        if ov:
            rem = clear_obj_against_biw(
                o, biw_bvhs, _door_esc,
                step=0.0025, pad_margin=0.0025, max_iters=36, smooth_rings=2, neighbor_max_dist=0.035,
            )
            total_rem += rem
    print(f"STATIC shared-doors-991.glb BIW remaining_pairs={total_rem}")

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=str(SHARED_DOORS_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
        export_apply=False,
    )
    print(f"SYNCED {SHARED_DOORS_GLB} ({SHARED_DOORS_GLB.stat().st_size / 1024:.1f} KB)")
    return total_rem


def main():
    win_bvh, paint_bvh, trim_bvh, ld_glass_pts, _, door_pts = load_reference_bvhs()
    biw_bvhs = load_biw_bvhs()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new("DoorSeals991")
    bpy.context.scene.collection.children.link(col)
    mats = build_interior_materials()

    left_obj = build_door_seal_side(+1.0, win_bvh, paint_bvh, ld_glass_pts, door_pts, mats, col)
    right_obj = build_door_seal_side(-1.0, win_bvh, paint_bvh, ld_glass_pts, door_pts, mats, col)
    objs = [left_obj, right_obj]

    # Enforce mathematical clearance against Window1Mtl, 11Mtl, Meshesbody0791Mtl AND BIW!
    verify_exterior_clearance(objs, win_bvh, paint_bvh, trim_bvh)
    for o in objs:
        ov = count_obj_biw_overlaps(o, biw_bvhs)
        if ov:
            clear_obj_against_biw(
                o, biw_bvhs,
                escape_dir_car_fn=lambda x, y, z, bn: (-math.copysign(0.35, x), 0.15, 0.92 if z < 0 else -0.92),
                step=0.0025, pad_margin=0.0025, max_iters=32, smooth_rings=2,
            )
    verify_exterior_clearance(objs, win_bvh, paint_bvh, trim_bvh)

    rep = audit_assembly(objs, out_dir=SCRATCH_OUT, gap_tol=0.020, symmetry_axis="X")
    biw_hits = {o.name: ov for o in objs if (ov := count_obj_biw_overlaps(o, biw_bvhs))}
    print("DOOR_SEALS_AUDIT:", json.dumps({
        "inverted_normals": rep.get("inverted_normals", []),
        "bad_scale": rep.get("bad_scale", []),
        "biw_hits": biw_hits,
        "left_verts": len(left_obj.data.vertices),
        "right_verts": len(right_obj.data.vertices),
    }, indent=2))
    if biw_hits:
        raise RuntimeError(f"Door seals clashed with BIW: {biw_hits}")

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(DOOR_SEALS_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_apply=True,
    )
    print(f"EXPORTED {DOOR_SEALS_GLB} ({DOOR_SEALS_GLB.stat().st_size / 1024:.1f} KB)")

    rem = sync_static_shared_doors_glb(biw_bvhs)
    if rem != 0:
        raise RuntimeError(f"Static shared-doors-991.glb still has {rem} BIW overlaps!")


if __name__ == "__main__":
    main()
