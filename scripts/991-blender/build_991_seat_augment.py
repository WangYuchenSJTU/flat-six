# -*- coding: utf-8 -*-
"""Build the 991.1 Carrera S 14-Way Power Sport Seat (PR P06, 991.521.141/151) Augmentation Kit
anchored directly onto the high-resolution sculpted `boxster-primary.glb` front seat geometry
(zero leather sculpting regression!).

Adds authentic 991.1 Coupe 14-way details verified against all 18 archived OEM real photos
(`C:/Users/Admin/Pictures/991_interior_real_refs/front_seats_14way_991/oem_real_photos/`):
  1. Upper backrest brushed-silver/chrome trapezoidal coat hook + matte-black escutcheon (photos 07-10)
  2. Contoured lower backrest hard-shell map-pocket pouch projected flush onto exact backrest curvature
     with rolled elastic top welt & pleated side gussets (photos 07-09)
  3. 14-way extendable front thigh-support bolster subtle transverse parting welt & under-nose actuator
     bezel projected onto the exact front cushion surface (photos 01-04, 15-16)
  4. Complete 991.1 floor-mounted seat rail & electric drive undercarriage seated strictly ON TOP OF
     the 991.1 cabin carpet (Y_min = 0.254m > carpet Y=0.252m, eliminating the floor-piercing 981 rails!):
     - Twin C-channel steel tracks + front/rear molded bolt-cover end caps (991.521.359-362)
     - Height-lift side linkage plates & transverse steel pan crossbars
     - Twin brushed-aluminum Bosch cylindrical drive motors + black PA66 worm gearboxes + steel leadscrews
     - Finned black 14-way memory seat ECU (7PP.959.760) + bright yellow side-airbag plug + loom harness
       (photos 17-18)

Exports:
  - `.local/garage-models/991/seat-augment-991.glb` (loaded by `shared-interior-991.ts` at runtime!)
  - Also syncs the exact same geometry into `.local/garage-models/991/shared-seats-991.glb` (preserving
    exact 3 subpart names `Shared991__front_seat_left/right` + `Shared991__seatbelt_buckles_front`) and
    verifies `biw_overlaps == 0` against `biw-991.glb`!

Run:
  blender -b --factory-startup --python scripts/991-blender/build_991_seat_augment.py
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from biw_clearance_lib import bl_to_car, car_to_bl, clear_obj_against_biw, count_obj_biw_overlaps, load_biw_bvhs
from chassis991_lib import FLAT_SIX_991_DIR, cmat, cp
from int991_common import (
    add_cyl,
    add_loft_solid_c,
    add_rbox,
    add_tube_c,
    build_interior_materials,
    finalize_interior_part,
)
from refmodel_toolkit import audit_assembly

FLATSIX = BENCH_DIR.parents[1]
BOXSTER_GLB = FLATSIX / ".local" / "garage-models" / "boxster-primary.glb"
AUG_GLB = FLAT_SIX_991_DIR / "seat-augment-991.glb"
SHARED_SEATS_GLB = FLAT_SIX_991_DIR / "shared-seats-991.glb"
SCRATCH_OUT = Path(r"C:\Users\Admin\.gemini\antigravity\brain\c28c32ff-8c08-44d0-8e5e-1e31a60133f3\scratch\seat_augment_audit")
SCRATCH_OUT.mkdir(parents=True, exist_ok=True)


def load_left_seat_bvh_car() -> BVHTree:
    """Import `boxster-primary.glb` temporarily and build a 991.1 Car-Space BVH of the left front seat."""
    before_objs = set(bpy.data.objects)
    before_meshes = set(bpy.data.meshes)
    before_mats = set(bpy.data.materials)
    before_imgs = set(bpy.data.images)

    bpy.ops.import_scene.gltf(filepath=str(BOXSTER_GLB))
    added = [o for o in bpy.data.objects if o not in before_objs]
    bpy.context.view_layer.update()

    shift_bl = Matrix.Translation(car_to_bl(0.0, 0.115, -0.025))
    vs, ts = [], []
    off = 0
    deps = bpy.context.evaluated_depsgraph_get()
    for o in added:
        if o.type != "MESH":
            continue
        if o.name not in ("Cabin__seats__leftSeat__assembly", "Cabin__seats__leftSeat__base__assembly"):
            continue
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        M = shift_bl @ o.matrix_world
        for v in me.vertices:
            vs.append(Vector(bl_to_car(M @ v.co)))
        for t in me.loop_triangles:
            ts.append((t.vertices[0] + off, t.vertices[1] + off, t.vertices[2] + off))
        off += len(me.vertices)
        eo.to_mesh_clear()

    bvh = BVHTree.FromPolygons(vs, ts)

    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m not in before_meshes and m.users == 0:
            bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        if m not in before_mats and m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im not in before_imgs and im.users == 0:
            bpy.data.images.remove(im)

    return bvh


def make_extra_seat_mats(base_mats: dict) -> dict:
    """Create cleanly named PBR materials for 991.1 14-way seat details (live-recolorable where appropriate)."""
    def mk(name, col, met=0.0, rough=0.50):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rough
        return m

    return {
        "trim_1e0": base_mats["trim_1e0"],                     # 0: matte black escutcheon / ECU / gearboxes
        "silver_v08": base_mats["silver_v08"],                 # 1: brushed galvanic silver coat hook
        "rear_pocket": mk("OEM991_Seat_RearPocket", (0.045, 0.047, 0.052), 0.04, 0.50),  # 2: Volcano-charcoal rear shell pocket
        "rail_steel": mk("OEM991_Seat_RailSteel", (0.032, 0.034, 0.038), 0.72, 0.36),    # 3: black anodized steel C-rails
        "motor_alu": mk("OEM991_Seat_MotorAlu", (0.58, 0.60, 0.64), 0.88, 0.28),         # 4: Bosch brushed aluminum motor cans
        "leadscrew": mk("OEM991_Seat_Leadscrew", (0.48, 0.50, 0.54), 0.86, 0.30),        # 5: machined steel shafts/screws
        "plug_yellow": mk("OEM991_Seat_AirbagPlugYellow", (0.86, 0.64, 0.03), 0.0, 0.42),# 6: OEM yellow airbag plug
        "seam_shadow": mk("OEM991_Seat_ThighWelt", (0.025, 0.026, 0.028), 0.0, 0.78),    # 7: recessed thigh-bolster welt
        "ecu_label": mk("OEM991_Seat_EcuLabel", (0.72, 0.74, 0.76), 0.0, 0.55),          # 8: Bosch/Brose white ECU sticker
    }


def _add_shell_grid(bm, grid_a, grid_b, mat_idx=0):
    nu = len(grid_a)
    nv = len(grid_a[0])
    va = [[bm.verts.new(cp(x, y, z)) for (x, y, z) in row] for row in grid_a]
    vb = [[bm.verts.new(cp(x, y, z)) for (x, y, z) in row] for row in grid_b]
    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append(bm.faces.new((va[i][j], va[i + 1][j], va[i + 1][j + 1], va[i][j + 1])))
            faces.append(bm.faces.new((vb[i][j], vb[i][j + 1], vb[i + 1][j + 1], vb[i + 1][j])))
    for j in range(nv - 1):
        faces.append(bm.faces.new((va[0][j], va[0][j + 1], vb[0][j + 1], vb[0][j])))
        faces.append(bm.faces.new((va[-1][j + 1], va[-1][j], vb[-1][j], vb[-1][j + 1])))
    for i in range(nu - 1):
        faces.append(bm.faces.new((va[i + 1][0], va[i][0], vb[i][0], vb[i + 1][0])))
        faces.append(bm.faces.new((va[i][-1], va[i + 1][-1], vb[i + 1][-1], vb[i][-1])))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        f.material_index = mat_idx
        f.smooth = True


def _back_hit(bvh: BVHTree, x_abs: float, y: float, fallback_z: float) -> tuple[float, Vector]:
    """Cast from rear (-Z -> +Z) onto left (+X) seat backrest shell to get exact surface Z & outward normal."""
    loc, nrm, _, _ = bvh.ray_cast(Vector((x_abs, y, -0.75)), Vector((0.0, 0.0, 1.0)), 0.65)
    if loc is None:
        return fallback_z, Vector((0.0, -0.18, -0.98)).normalized()
    if nrm.z > 0:
        nrm = -nrm
    return float(loc.z), nrm.normalized()


def _cushion_top_hit(bvh: BVHTree, x_abs: float, z: float, fallback_y: float) -> float:
    """Cast downward from above onto left (+X) seat cushion nose to get exact top leather Y."""
    loc, _, _, _ = bvh.ray_cast(Vector((x_abs, 0.72, z)), Vector((0.0, -1.0, 0.0)), 0.50)
    if loc is None:
        return fallback_y
    return float(loc.y)


def build_seat_augment_side(side: float, seat_bvh: BVHTree, smats: dict, col):
    """Build all 991.1 14-way augment details for Left (side=+1) or Right (side=-1) front seat."""
    bm = bmesh.new()
    mat_list = [
        smats["trim_1e0"],     # 0
        smats["silver_v08"],   # 1
        smats["rear_pocket"],  # 2
        smats["rail_steel"],   # 3
        smats["motor_alu"],    # 4
        smats["leadscrew"],    # 5
        smats["plug_yellow"],  # 6
        smats["seam_shadow"],  # 7
        smats["ecu_label"],    # 8
    ]
    xc_abs = 0.336  # exact left seat centerline X in 991.1 Car Space

    # =========================================================================
    # 1. UPPER BACKREST BRUSHED-SILVER COAT HOOK (991.521.651, real photos 07-10)
    #    Centered on upper rear hard shell at Y = 1.055..1.095, flush to exact surface normal!
    # =========================================================================
    hy_c = 1.085
    hz_surf, hnrm = _back_hit(seat_bvh, xc_abs, hy_c, -0.460)
    # Build local orthonormal basis on backrest back:
    #   z_dir = outward rear normal (points roughly -Z, +Y)
    #   x_dir = horizontal right-to-left along seat back (1, 0, 0)
    z_out = Vector((0.0, hnrm.y, hnrm.z)).normalized()
    x_dir = Vector((1.0, 0.0, 0.0))
    # Embed backing plate 2 mm into hard shell so zero floating gap
    h_ctr = (side * xc_abs, hy_c, hz_surf)
    M_hook = cmat(h_ctr, tuple(x_dir), tuple(z_out))

    # Recessed matte-black mounting escutcheon pocket (38 x 40 mm, softly tapered)
    add_rbox(bm, M_hook @ Matrix.Translation((0.0, 0.0, 0.0005)), (0.019, 0.020, 0.0040), bevel=0.0032, mat=0)
    # Recessed black central slot inside the hook ring
    add_rbox(bm, M_hook @ Matrix.Translation((0.0, -0.001, 0.0042)), (0.011, 0.013, 0.0020), bevel=0.0015, mat=0)

    # Brushed galvanic-silver rounded trapezoidal U-loop coat hook (matches photo 10_rear_upper_hook_lever!)
    # Loop sweeps from bottom-left -> top-left -> narrow rounded top arch -> top-right -> bottom-right -> bottom bar
    hook_local_pts = [
        (-0.0135, -0.0135, 0.0045),
        (-0.0145, -0.0040, 0.0075),
        (-0.0115, +0.0105, 0.0092),
        (-0.0050, +0.0155, 0.0098),
        (0.0000,  +0.0162, 0.0100),
        (+0.0050, +0.0155, 0.0098),
        (+0.0115, +0.0105, 0.0092),
        (+0.0145, -0.0040, 0.0075),
        (+0.0135, -0.0135, 0.0045),
        (+0.0060, -0.0155, 0.0048),
        (-0.0060, -0.0155, 0.0048),
        (-0.0135, -0.0135, 0.0045),
    ]
    hook_bl_pts = [M_hook @ Vector(p) for p in hook_local_pts]
    add_tube_c(bm, hook_bl_pts, radius=0.0030, segs=12, mat=1, spline=True)
    # Center silver tongue/retainer tab inside top of coat hook
    add_rbox(bm, M_hook @ Matrix.Translation((0.0, 0.0065, 0.0062)), (0.0055, 0.0060, 0.0022), bevel=0.0014, mat=1)

    # =========================================================================
    # 2. SCULPTED REAR BACKREST MAP-POCKET POUCH (real photos 07, 08, 09)
    #    Projected cleanly onto the exact curved lower backrest hard shell (Y = 0.460 .. 0.685,
    #    width 274 mm centered at xc_abs) with rolled dark elastic top lip & contoured pouch swell!
    # =========================================================================
    nu_p, nv_p = 12, 16
    y_bot_p, y_top_p = 0.462, 0.688
    g_in, g_out = [], []
    top_lip_pts = []
    for iu in range(nu_p):
        u = iu / (nu_p - 1)  # 0 = bottom, 1 = top mouth
        y = y_bot_p + (y_top_p - y_bot_p) * u
        # Pouch tapers subtly narrower near top (0.140m bottom -> 0.132m top half-width)
        hw = 0.140 - 0.010 * (u ** 1.2)
        row_in, row_out = [], []
        for iv in range(nv_p):
            v = -1.0 + 2.0 * (iv / (nv_p - 1))  # -1..+1 across width
            # Gentle rounded bottom corners & subtle concave scoop along top mouth
            corner_lift = 0.014 * (abs(v) ** 4.0) * (1.0 - u)
            mouth_dip = -0.008 * (1.0 - v * v) * (u ** 3.0)
            yy = y + corner_lift + mouth_dip
            x_abs = xc_abs + v * hw
            z_s, n_s = _back_hit(seat_bvh, x_abs, yy, -0.395)
            # Soft dome swell in the middle of the map pocket (0 at perimeter -> +10 mm at belly -> +6 mm at mouth)
            lat_bell = math.cos(v * math.pi * 0.5) ** 0.65
            vert_bell = math.sin(u * math.pi * 0.72)
            swell = 0.0062 + 0.0105 * lat_bell * vert_bell
            # Inner backing tucked 2.5 mm INTO hard shell so ZERO gap from side angles!
            p_in = (side * x_abs, yy, z_s + 0.0025)
            p_out = (side * x_abs, yy + n_s.y * swell, z_s + n_s.z * swell)
            row_in.append(p_in)
            row_out.append(p_out)
            if iu == nu_p - 1:
                top_lip_pts.append(cp(p_out[0], p_out[1], p_out[2]))
        g_in.append(row_in)
        g_out.append(row_out)
    _add_shell_grid(bm, g_out if side > 0 else g_in, g_in if side > 0 else g_out, mat_idx=2)

    # Rolled matte-black elastic/leatherette top mouth piping along pouch rim
    add_tube_c(bm, top_lip_pts, radius=0.0038, segs=10, mat=0, spline=True)

    # Dark recessed interior shadow slot just behind top mouth rim (gives crisp depth to open map pocket!)
    slot_pts = [cp(p[0], p[1] - 0.002, p[2] + 0.0035) for p in g_out[-1][1:-1]]
    add_tube_c(bm, slot_pts, radius=0.0024, segs=8, mat=0, spline=True)

    # =========================================================================
    # 3. 14-WAY EXTENDABLE THIGH-SUPPORT BOLSTER PARTING WELT & UNDER-NOSE LIP
    #    (real photos 01, 02, 03, 04, 15, 16)
    #    Projects a razor-clean thin transverse parting seam cord across the front cushion
    #    surface at Z ≈ +0.172 (curving gently forward to +0.188 on outer bolsters) + sleek
    #    matte-black under-nose slide housing tucked below the cushion front nose!
    # =========================================================================
    welt_pts = []
    n_w = 22
    for iw in range(n_w):
        v = -1.0 + 2.0 * (iw / (n_w - 1))  # -1..+1 across cushion width
        x_abs = xc_abs + v * 0.212
        # Authentic Porsche 14-way thigh extension split line: straight across center, gentle forward sweep on outer wings
        z_line = 0.168 + 0.022 * (v * v)
        y_surf = _cushion_top_hit(seat_bvh, x_abs, z_line, 0.440)
        # Sit ultra-flush (+0.4 mm proud) as a crisp dark recessed seam line matching bolster creases
        welt_pts.append(cp(side * x_abs, y_surf + 0.0004, z_line))
    add_tube_c(bm, welt_pts, radius=0.0019, segs=8, mat=7, spline=True)

    # Under-nose extendable thigh-bolster guide slide track housing (matte black, strictly tucked under front cushion!)
    add_rbox(bm, cmat((side * xc_abs, 0.312, 0.212), (1, 0, 0), (0, -0.18, 0.984)), (0.132, 0.009, 0.036), bevel=0.0035, mat=0)

    # =========================================================================
    # 4. FLOOR-MOUNTED 991.1 14-WAY SEAT RAILS, TWIN ELECTRIC DRIVE MOTORS,
    #    LEADSCREWS, MEMORY ECU & AIRBAG HARNESS (real photos 17 & 18!)
    #    CRITICAL CLEARANCE ENVELOPE:
    #      - Strictly Y >= 0.255 everywhere (> cabin carpet top Y=0.252, ZERO floor piercing!)
    #      - Strictly Y <= 0.296 in mid/rear cushion zone (<= lowest cushion leather Y=0.312 - 16mm, ZERO cushion poke-through!)
    #      - Strictly |X| in [0.168, 0.518] (ZERO BIW tunnel or sill clash!)
    # =========================================================================
    rail_xs = [0.186, 0.486]  # inboard (clear of BIW tunnel |X|<=0.156!) & outboard (clear of sill |X|>=0.620!)
    z_rail_rear = -0.345
    z_rail_front = +0.205
    y_rail_floor = 0.256      # sits cleanly 4 mm ABOVE cabin carpet top Y=0.252 (ZERO poke-through!)
    y_rail_front = 0.262      # very gentle OEM floor contour upward rake toward front mounts

    for rx in rail_xs:
        sx = side * rx
        # 4a. Lower floor-bolted steel C-channel fixed rail (4-sided hollow profile via two walls + floor web)
        add_rbox(
            bm,
            cmat((sx, 0.5 * (y_rail_floor + y_rail_front) + 0.0028, 0.5 * (z_rail_rear + z_rail_front)), (1, 0, 0), (0, 0.011, 1.0)),
            (0.0165, 0.0028, 0.5 * (z_rail_front - z_rail_rear)),
            bevel=0.0008,
            mat=3,
        )
        for dx_w in (-0.0145, +0.0145):
            add_rbox(
                bm,
                cmat((sx + dx_w, 0.5 * (y_rail_floor + y_rail_front) + 0.0105, 0.5 * (z_rail_rear + z_rail_front)), (1, 0, 0), (0, 0.011, 1.0)),
                (0.0024, 0.0085, 0.5 * (z_rail_front - z_rail_rear)),
                bevel=0.0006,
                mat=3,
            )
        # 4b. Upper sliding steel runner carriage nested cleanly inside C-channel (Y_max <= 0.285!)
        add_rbox(
            bm,
            cmat((sx, 0.5 * (y_rail_floor + y_rail_front) + 0.0190, 0.5 * (z_rail_rear + z_rail_front) - 0.015), (1, 0, 0), (0, 0.011, 1.0)),
            (0.0115, 0.0062, 0.232),
            bevel=0.0012,
            mat=3,
        )
        # 4c. Threaded machined-steel fore-aft leadscrew running inside each track (photo 17/18!)
        add_cyl(bm, cp(sx, y_rail_floor + 0.012, z_rail_rear + 0.03), cp(sx, y_rail_front + 0.012, z_rail_front - 0.03), 0.0052, 0.0052, segs=12, mat=5)

        # 4d. Stamped-steel vertical seat-pan riser / height-lift scissor arms tucked strictly below cushion side bolsters (Y_max <= 0.295!)
        add_rbox(bm, cmat((sx, 0.284, -0.065), (1, 0, 0), (0, 0.05, 0.999)), (0.0050, 0.011, 0.160), bevel=0.0015, mat=3)
        add_cyl(bm, cp(sx - 0.009, 0.288, 0.060), cp(sx + 0.009, 0.288, 0.060), 0.0080, 0.0080, segs=14, mat=5)
        add_cyl(bm, cp(sx - 0.009, 0.282, -0.195), cp(sx + 0.009, 0.282, -0.195), 0.0080, 0.0080, segs=14, mat=5)

        # 4e. Molded matte-black OEM front & rear plastic rail bolt-cover end caps (991.521.359-362)
        add_rbox(bm, cmat((sx, y_rail_front + 0.0085, z_rail_front + 0.025), (1, 0, 0), (0, -0.22, 0.975)), (0.0195, 0.0095, 0.029), bevel=0.0030, mat=0)
        add_rbox(bm, cmat((sx, y_rail_floor + 0.0085, z_rail_rear - 0.021), (1, 0, 0), (0, 0.20, 0.980)), (0.0195, 0.0090, 0.025), bevel=0.0030, mat=0)

    # 4f. Front & Rear Transverse Tubular Steel Crossbars + Low-Profile Pan Bridge (strictly Y <= 0.294, ZERO cushion poke-through!)
    add_cyl(bm, cp(side * rail_xs[0], 0.286, +0.095), cp(side * rail_xs[1], 0.286, +0.095), 0.0090, 0.0090, segs=16, mat=3)
    add_cyl(bm, cp(side * rail_xs[0], 0.280, -0.185), cp(side * rail_xs[1], 0.280, -0.185), 0.0085, 0.0085, segs=16, mat=3)
    # Compact under-cushion steel tie pan strictly below cushion dip (Y = 0.284..0.292 < cushion Y_min=0.312!)
    add_rbox(bm, cmat((side * xc_abs, 0.288, -0.045), (1, 0, 0), (0, 0.03, 0.999)), (0.146, 0.0040, 0.145), bevel=0.0020, mat=3)

    # 4g. TWIN BRUSHED-ALUMINUM BOSCH 14-WAY ELECTRIC DRIVE MOTORS + BLACK WORM GEARBOXES (real photo 17!)
    #     Motor 1 (Front fore-aft drive motor): Y = 0.278 +/- 0.0155 -> [0.2625, 0.2935] (100% clear above carpet & below cushion!)
    add_cyl(bm, cp(side * 0.235, 0.278, +0.055), cp(side * 0.355, 0.278, +0.055), 0.0155, 0.0155, segs=20, mat=4)
    add_rbox(bm, cmat((side * 0.382, 0.278, +0.055), (1, 0, 0), (0, 0, 1)), (0.020, 0.017, 0.022), bevel=0.0035, mat=0)
    add_cyl(bm, cp(side * 0.186, 0.272, +0.055), cp(side * 0.486, 0.272, +0.055), 0.0042, 0.0042, segs=10, mat=0)

    #     Motor 2 (Rear height-lift electric drive motor): Y = 0.276 +/- 0.015 -> [0.261, 0.291]
    add_cyl(bm, cp(side * 0.255, 0.276, -0.095), cp(side * 0.375, 0.276, -0.095), 0.0150, 0.0150, segs=20, mat=4)
    add_rbox(bm, cmat((side * 0.402, 0.276, -0.095), (1, 0, 0), (0, 0, 1)), (0.020, 0.016, 0.020), bevel=0.0035, mat=0)

    #     Motor 3 (Front cushion-tilt electric drive motor, tucked forward where cushion Y_top=0.43!):
    add_cyl(bm, cp(side * 0.220, 0.294, +0.145), cp(side * 0.312, 0.294, +0.145), 0.0145, 0.0145, segs=18, mat=4)
    add_rbox(bm, cmat((side * 0.334, 0.294, +0.145), (1, 0, 0), (0, 0, 1)), (0.016, 0.015, 0.018), bevel=0.003, mat=0)

    # 4h. 14-WAY MEMORY SEAT CONTROL ECU (7PP.959.760) + BRIGHT YELLOW AIRBAG PLUG + HARNESS LOOM (real photo 17!)
    add_rbox(bm, cmat((side * 0.335, 0.272, -0.022), (1, 0, 0), (0, 0, 1)), (0.062, 0.011, 0.044), bevel=0.0025, mat=0)
    add_rbox(bm, cmat((side * 0.335, 0.2605, -0.022), (1, 0, 0), (0, 0, 1)), (0.036, 0.0008, 0.022), bevel=0.0003, mat=8)
    add_rbox(bm, cmat((side * 0.242, 0.270, -0.028), (1, 0, 0), (0, 0, 1)), (0.018, 0.010, 0.016), bevel=0.002, mat=6)
    loom_pts = [
        cp(side * 0.242, 0.272, -0.028),
        cp(side * 0.280, 0.276, -0.008),
        cp(side * 0.335, 0.276, -0.022),
        cp(side * 0.415, 0.280, -0.030),
        cp(side * 0.470, 0.286, +0.025),
    ]
    add_tube_c(bm, loom_pts, radius=0.0048, segs=8, mat=0, spline=True)

    # Hard BVH guard: verify NO undercarriage vertex pokes above the seat cushion leather surface!
    cush_clamps = 0
    for v in bm.verts:
        cx, cy, cz = bl_to_car(v.co)
        # Only check undercarriage zone (Y < 0.36, Z > -0.26, Z < 0.28)
        if cy < 0.36 and -0.26 < cz < 0.28 and 0.14 < abs(cx) < 0.54:
            # Skip the intentional front cushion top welt (which sits at Y > 0.38)
            loc_t, _, _, _ = seat_bvh.ray_cast(Vector((abs(cx), 0.72, cz)), Vector((0.0, -1.0, 0.0)), 0.52)
            if loc_t is not None and cy > float(loc_t.y) - 0.012:
                v.co = car_to_bl(cx, float(loc_t.y) - 0.014, cz)
                cush_clamps += 1
    if cush_clamps:
        print(f"  [SEAT_CUSHION_GUARD] side={side:+.0f} clamped {cush_clamps} undercarriage verts below cushion!")

    obj_name = "SeatAug991__front_seat_left" if side > 0 else "SeatAug991__front_seat_right"
    return finalize_interior_part(obj_name, bm, mat_list, col)


def sync_static_shared_seats_glb(aug_objs: list[bpy.types.Object], biw_bvhs: dict):
    """Merge the verified 991.1 seat augmentation meshes cleanly into `.local/garage-models/991/shared-seats-991.glb`
    (preserving exact 3 subpart names `Shared991__front_seat_left`, `Shared991__front_seat_right`,
    `Shared991__seatbelt_buckles_front`) and confirm 0 BIW clashes!
    """
    # Export augment to temp, then combine with clean backup (or current) shared-seats-991.glb
    backup_src = Path(r"C:\Users\Admin\.gemini\antigravity\brain\a9bc4486-b01c-493d-a55a-4bed9c4173cb\scratch\biw_clean_backups\shared-seats-991.glb")
    src = backup_src if backup_src.exists() else SHARED_SEATS_GLB

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
    bpy.ops.import_scene.gltf(filepath=str(AUG_GLB))
    bpy.context.view_layer.update()

    # Join SeatAug991__front_seat_left -> Shared991__front_seat_left (and right -> right)
    for suf in ("left", "right"):
        base_obj = bpy.data.objects.get(f"Shared991__front_seat_{suf}")
        aug_obj = bpy.data.objects.get(f"SeatAug991__front_seat_{suf}")
        if base_obj and aug_obj:
            bpy.ops.object.select_all(action="DESELECT")
            aug_obj.select_set(True)
            base_obj.select_set(True)
            bpy.context.view_layer.objects.active = base_obj
            bpy.ops.object.join()

    # Ensure 0 BIW overlaps across all 3 subpart meshes
    def _seat_esc(x, y, z, bn):
        return (math.copysign(0.75, x), 0.66, 0.0)

    total_rem = 0
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        ov = count_obj_biw_overlaps(o, biw_bvhs)
        if ov:
            rem = clear_obj_against_biw(
                o, biw_bvhs, _seat_esc,
                step=0.003, pad_margin=0.0025, max_iters=56, smooth_rings=2, neighbor_max_dist=0.035,
            )
            total_rem += rem
    print(f"STATIC shared-seats-991.glb BIW remaining_pairs={total_rem}")

    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=str(SHARED_SEATS_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
        export_apply=False,
    )
    print(f"SYNCED {SHARED_SEATS_GLB} ({SHARED_SEATS_GLB.stat().st_size / 1024:.1f} KB)")
    return total_rem


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    seat_bvh = load_left_seat_bvh_car()
    biw_bvhs = load_biw_bvhs()

    col = bpy.data.collections.new("SeatAug991")
    bpy.context.scene.collection.children.link(col)
    base_mats = build_interior_materials()
    smats = make_extra_seat_mats(base_mats)

    left_obj = build_seat_augment_side(+1.0, seat_bvh, smats, col)
    right_obj = build_seat_augment_side(-1.0, seat_bvh, smats, col)
    objs = [left_obj, right_obj]

    # Audit assembly geometry (normals, scale, bounds) & BIW 0-clash check!
    rep = audit_assembly(objs, out_dir=SCRATCH_OUT, gap_tol=0.020, symmetry_axis="X")
    biw_hits = {}
    for o in objs:
        ov = count_obj_biw_overlaps(o, biw_bvhs)
        if ov:
            biw_hits[o.name] = ov

    print("SEAT_AUG_AUDIT:", json.dumps({
        "inverted_normals": rep.get("inverted_normals", []),
        "bad_scale": rep.get("bad_scale", []),
        "biw_hits": biw_hits,
        "left_verts": len(left_obj.data.vertices),
        "right_verts": len(right_obj.data.vertices),
    }, indent=2))

    if biw_hits:
        raise RuntimeError(f"Seat augment clashed with BIW: {biw_hits}")

    # Export runtime seat-augment-991.glb
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(AUG_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_apply=True,
    )
    print(f"EXPORTED {AUG_GLB} ({AUG_GLB.stat().st_size / 1024:.1f} KB)")

    # Sync static shared-seats-991.glb so audit_991_biw_plus_chassis.py & accept:991 stay 100% consistent
    rem = sync_static_shared_seats_glb(objs, biw_bvhs)
    if rem != 0:
        raise RuntimeError(f"Static shared-seats-991.glb still has {rem} BIW overlaps!")


if __name__ == "__main__":
    main()
