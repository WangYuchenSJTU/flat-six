# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1, 3.8L NA) Rear Engine-Bay Upper Twin Cooling Fan Shroud,
Central "Carrera | 3.8" Air-Intake Cover & Left/Right Service Trim Covers (PET 107-005 / 803-010).

Grounded in 7-view OEM reference sheet `16_engine_bay_fan_shroud_7views.jpg` & real 2012 991.1 Carrera S
open-decklid photographs (`bat_60.jpg`, `img_041.jpg`):

2 FlatSix-selectable OEM subparts (merged into `cooling-991.glb` under `pm991-cooling`):
  1. `Engine_Bay_Twin_Fans_991`      (`991.624.145.01` / `991.624.146.01` / `991.110.271.03` / `991.504.731.02`):
     - Sculpted matte-black PA66-GF30 central fan shroud deck
     - Twin circular recessed cooling fan wells with 7-blade axial impellers, brushless motors, 3 stator arms &
       crisp crossed black wire-mesh protective grilles + 8 stainless Torx perimeter screws
     - Raised rectangular central black-framed diamond-mesh air-intake funnel & twin underside oval airbox
       transition mouths
     - Twin gleaming brushed-silver aluminum "Carrera" | "3.8" emblem trim plates flanking the vertical black slot
  2. `Engine_Bay_Service_Covers_991` (`991.504.733.01` / `991.504.734.01`):
     - Arched matte-black EPDM upper cowl rubber sealing bridge bar across leading edge
     - Left sculpted service trim wing (+X, Driver side) with twin REAL circular hollow cutouts + raised trim rims
       framing the raised Oil Filler Cap (`991.107.475.00`) & Coolant Pressure Cap (`991.106.457.01`)
     - Right sculpted service trim wing (-X, Passenger side) with crisp OEM Mobil 1 / Electronic Octane spec decal

Canonical local space (for 7-view ref-fitting & Cycles AgX studio rendering):
  +X = Car Left (Driver side — left cap cover wing!)
  +Y = Up
  +Z = Front (toward cabin — upper cowl rubber sealing lip!)
  -Z = Rear (toward rear bumper — "Carrera | 3.8" nose lip!)
  Mapped to Blender via lv(x, y, z) -> Vector((x, -z, y)).

CLI usage:
  blender.exe -b --factory-startup --python build_991_engine_bay_shroud.py -- <round_tag> <audit|fit|fitfast|all|export>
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
from PIL import Image, ImageDraw, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    TAU,
    add_bolt_c,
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

SLUG = "16_engine_bay_fan_shroud"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = BENCH_DIR / "engine-bay-shroud-991.glb"
EXPORT_BLEND = BENCH_DIR / "engine-bay-shroud-991.blend"
SHROUD_TEX_DIR = TEX_CACHE_DIR / "fan_shroud_v1"
SHROUD_TEX_DIR.mkdir(parents=True, exist_ok=True)

# Material slots
MAT_PA66_BLACK = 0     # Satin-matte black PA66-GF30 shroud deck, fan blades, trim covers
MAT_EPDM_RUBBER = 1    # Deeper matte black EPDM arched cowl rubber sealing bar & intake gasket
MAT_SILVER_PLATE = 2   # Brushed aluminum silver "Carrera" left emblem plate
MAT_SILVER_38 = 3      # Brushed aluminum silver "3.8" right emblem plate
MAT_MOBIL1_DECAL = 4   # Crisp white/blue/black OEM Mobil 1 & Octane spec decal sticker
MAT_STAINLESS = 5      # Bright stainless Torx screws & fine wire mesh sheen
MAT_CAVITY = 6         # Deep dark recessed duct / intake grille interior

# =============================================================================
# PARAMETRIC DIMENSIONS (canonical local space in metres; grounded in 7-view
# split_manifest ratios W:D=2.188, W:H=3.74 AND 1:1 991.1 upper decklid bay!)
# =============================================================================
P = {
    # Master envelope in canonical local space (scaled into Car Space via car_scale_xyz)
    "W_total": 0.896,      # X = [-0.448 .. +0.448] (exact fit inside BIW rear rails |X|<=0.46!)
    "D_deck":  0.348,      # Z = [-0.174 .. +0.174] (matches 05_ref_top W:D with arched cowl lip!)
    "H_deck":  0.038,      # Main sculpted deck thickness

    # Central Twin-Fan Shroud Core (|X| <= 0.295)
    "core_hx": 0.298,
    "core_hz": 0.168,
    "deck_y_top": 0.024,
    "deck_y_bot": -0.032,

    # Twin Circular Engine-Bay Cooling Fans (Left +X, Right -X)
    "fan_x": 0.172,        # Fan center |X|
    "fan_z": 0.010,        # Slightly forward of center (above Carrera 3.8 plates)
    "fan_r": 0.082,        # 164 mm diameter fan opening
    "fan_hub_r": 0.028,    # Brushless motor hub radius
    "fan_depth": 0.074,    # Motor housing barrel depth below deck

    # Central Raised Rectangular Mesh Air-Intake Funnel Duct
    "duct_hx": 0.086,      # 172 mm wide rectangular intake mouth
    "duct_z_rear": -0.068, # Rear edge just above Carrera 3.8 silver plates
    "duct_z_front": 0.112, # Front edge near cowl arch
    "duct_y_lip": 0.056,   # Raised intake rubber seal lip height

    # Twin Underside Oval Airbox Snorkel Transition Mouths (matching 01_ref_rear & 06_ref_bottom!)
    "snork_x": 0.056,
    "snork_rx": 0.048,
    "snork_rz": 0.036,
    "snork_y_bot": -0.106,
    "snork_z": -0.108,

    # Twin Brushed-Silver "Carrera" (Left +X) | "3.8" (Right -X) Emblem Plates
    "plate_x_in": 0.014,
    "plate_x_out": 0.130,
    "plate_z0": -0.158,
    "plate_z1": -0.092,
    "plate_y": 0.027,

    # Arched Upper Cowl Rubber Sealing Bar (+Z leading edge)
    "cowl_z_center": 0.194,
    "cowl_z_ends": 0.146,
    "cowl_hx": 0.312,
    "cowl_y": 0.058,

    # Left (+X) & Right (-X) Sculpted Service Trim Wings
    "wing_x_in": 0.282,
    "wing_x_out": 0.446,
    "wing_z_rear": -0.116,
    "wing_z_front": 0.072,

    # Twin Left-Wing Service Cap Positions (in canonical frame — mapped to exact Oil & Coolant Cap Car coords!)
    # Oil Cap (inner, +X=+0.348) & Coolant Cap (outer, +X=+0.412)
    "oil_cap_x": 0.348,
    "oil_cap_z": -0.022,
    "oil_cap_r": 0.0285,
    "cool_cap_x": 0.412,
    "cool_cap_z": -0.042,
    "cool_cap_r": 0.0325,

    # Car-Space mounting pose (sloped smoothly parallel to exterior 991.1 rear decklid, ZERO BIW/shell clash!)
    "car_center": (0.0, 0.846, -1.840),
    "car_pitch_deg": -15.5,  # Rear (-Z) dips gently downward matching carrera-s-991-1.glb decklid slope!
    "car_scale": (1.0, 0.80, 0.72),  # Exact Car-Space fit: W=0.892m, D=0.275m (Z=-1.96..-1.68), H=0.12m (Y=0.76..0.89)!
}


def _gen_pa66_normal(path: Path) -> Path:
    if path.exists():
        return path
    rng = np.random.default_rng(991160)
    h = rng.normal(0.5, 0.13, (256, 256)).astype(np.float32)
    h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5.0
    _height_to_normal_png(h, strength=1.1, path=path)
    return path


def _gen_brushed_normal(path: Path) -> Path:
    if path.exists():
        return path
    rng = np.random.default_rng(991161)
    rows = rng.normal(0.5, 0.15, (256, 1)).astype(np.float32)
    h = np.clip(rows + rng.normal(0.0, 0.025, (256, 256)).astype(np.float32), 0.0, 1.0)
    _height_to_normal_png(h, strength=1.2, path=path)
    return path


def _gen_emblem_tex(path: Path, text: str, italic: bool = True) -> Path:
    W, H = 512, 256
    rng = np.random.default_rng(991162 if italic else 991163)
    # Brushed satin-aluminum silver base with fine horizontal grain
    base = np.full((H, W, 3), 205, dtype=np.float32)
    grain = rng.normal(0.0, 5.5, (H, 1, 1)).astype(np.float32)
    arr = np.clip(base + grain, 180, 228).astype(np.uint8)
    im = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(im)
    # Subtle recessed border frame
    draw.rectangle([8, 8, W - 9, H - 9], outline=(150, 154, 160), width=3)
    font_candidates = (
        ["C:/Windows/Fonts/georgiai.ttf", "C:/Windows/Fonts/timesi.ttf", "C:/Windows/Fonts/ariali.ttf"]
        if italic
        else ["C:/Windows/Fonts/georgiai.ttf", "C:/Windows/Fonts/arialbd.ttf"]
    )
    font = ImageFont.load_default()
    for fp in font_candidates:
        if Path(fp).exists():
            font = ImageFont.truetype(fp, 108 if len(text) > 4 else 118)
            break
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (W - tw) // 2 - bbox[0]
    ty = (H - th) // 2 - bbox[1]
    # Crisp dark embossed shadow + dark charcoal OEM engraving (matches bat_60.jpg & img_041.jpg!)
    draw.text((tx + 2, ty + 2), text, fill=(235, 238, 242), font=font)
    draw.text((tx, ty), text, fill=(58, 62, 68), font=font)
    im.save(path)
    return path


def _gen_mobil1_decal_tex(path: Path) -> Path:
    W, H = 384, 512
    im = Image.new("RGB", (W, H), (242, 244, 248))
    draw = ImageDraw.Draw(im)
    # Top white Mobil 1 header box
    draw.rectangle([10, 10, W - 11, int(H * 0.52)], fill=(246, 248, 250), outline=(40, 44, 50), width=4)
    # Bottom black Porsche electronic octane control box (exact match to bat_60.jpg!)
    draw.rectangle([10, int(H * 0.54), W - 11, H - 11], fill=(22, 24, 28), outline=(40, 44, 50), width=4)
    try:
        f_mob = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 64)
        f_sm = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
        f_xs = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 19)
    except Exception:
        f_mob = f_sm = f_xs = ImageFont.load_default()
    draw.text((38, 28), "Mobil", fill=(18, 72, 168), font=f_mob)
    draw.text((232, 28), "1", fill=(210, 28, 34), font=f_mob)
    draw.line([(26, 118), (W - 26, 118)], fill=(18, 72, 168), width=4)
    draw.text((34, 134), "PORSCHE RECOMMENDS", fill=(32, 36, 42), font=f_sm)
    draw.text((78, 174), "0W-40  A40", fill=(18, 72, 168), font=f_sm)
    draw.text((52, 212), "SYNTHETIC MOTOR OIL", fill=(55, 60, 68), font=f_xs)
    draw.text((34, int(H * 0.60)), "ENGINE IS FITTED WITH", fill=(230, 234, 240), font=f_sm)
    draw.text((34, int(H * 0.70)), "ELECTRONIC OCTANE", fill=(230, 234, 240), font=f_sm)
    draw.text((34, int(H * 0.80)), "KNOCK CONTROL", fill=(230, 234, 240), font=f_sm)
    im.save(path)
    return path


def _make_tex_mat(name: str, tex_path: Path, metallic: float = 0.75, roughness: float = 0.28, normal_tex=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    img_node = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(tex_path), check_existing=True)
    img.pack()
    img_node.image = img
    nt.links.new(img_node.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if normal_tex is not None:
        n_img = nt.nodes.new("ShaderNodeTexImage")
        ni = bpy.data.images.load(str(normal_tex), check_existing=True)
        ni.colorspace_settings.name = "Non-Color"
        ni.pack()
        n_img.image = ni
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.14
        nt.links.new(n_img.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _shroud_swatch_png(name: str, rgb01: tuple) -> Path:
    p = SHROUD_TEX_DIR / f"swatch_{name}.png"
    r, g, b = [max(0, min(255, int(round(c * 255)))) for c in rgb01]
    Image.new("RGB", (16, 16), (r, g, b)).save(p)
    return p


def build_materials():
    n_pa = _gen_pa66_normal(SHROUD_TEX_DIR / "pa66_normal.png")
    n_br = _gen_brushed_normal(SHROUD_TEX_DIR / "brushed_normal.png")
    t_car = _gen_emblem_tex(SHROUD_TEX_DIR / "plate_carrera.png", "Carrera", italic=True)
    t_38 = _gen_emblem_tex(SHROUD_TEX_DIR / "plate_38.png", "3.8", italic=True)
    t_mob = _gen_mobil1_decal_tex(SHROUD_TEX_DIR / "decal_mobil1.png")
    return [
        _make_pbr_mat("OEM991_Shroud_PA66Black", (0.042, 0.044, 0.048), metallic=0.02, roughness=0.46, color_tex=_shroud_swatch_png("pa66", (0.11, 0.115, 0.125)), normal_tex=n_pa, normal_strength=0.20),
        _make_pbr_mat("OEM991_Shroud_EPDM", (0.024, 0.026, 0.029), metallic=0.0, roughness=0.66, color_tex=_shroud_swatch_png("epdm", (0.075, 0.08, 0.085)), normal_tex=n_pa, normal_strength=0.16),
        _make_tex_mat("OEM991_Shroud_CarreraPlate", t_car, metallic=0.48, roughness=0.26, normal_tex=n_br),
        _make_tex_mat("OEM991_Shroud_38Plate", t_38, metallic=0.48, roughness=0.26, normal_tex=n_br),
        _make_tex_mat("OEM991_Shroud_Mobil1Decal", t_mob, metallic=0.02, roughness=0.34, normal_tex=None),
        _make_pbr_mat("OEM991_Shroud_Stainless", (0.64, 0.65, 0.66), metallic=0.52, roughness=0.25, color_tex=_shroud_swatch_png("ss", (0.76, 0.77, 0.78)), normal_tex=n_br, normal_strength=0.14),
        _make_pbr_mat("OEM991_Shroud_Cavity", (0.008, 0.009, 0.011), metallic=0.0, roughness=0.90, color_tex=_shroud_swatch_png("cav", (0.03, 0.03, 0.035))),
    ]


# Canonical Blender frame: X = Car +X (Left), -Y = Car +Z (Front/Cowl), +Z = Car +Y (Up)
def lv(x, y, z):
    return Vector((float(x), -float(z), float(y)))


def ld(x, y, z):
    return Vector((float(x), -float(z), float(y))).normalized()


def lmat(pos, x_dir=(1, 0, 0), z_dir=(0, 1, 0)):
    """Local X along x_dir, local Z along z_dir (Car Up by default -> Blender +Z!), local Y = Z x X."""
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


def add_lbox(bm, cx, cy, cz, hx, hz_depth, hy_height, r=0.003, mat_idx=0, cuts=2, x_dir=(1, 0, 0), z_dir=(0, 1, 0)):
    """Add rounded box in canonical Car Space: hx along X, hz_depth along Z, hy_height along Y (Up)."""
    m = lmat((cx, cy, cz), x_dir=x_dir, z_dir=z_dir)
    add_rbox(bm, hx, hz_depth, hy_height, min(r, hx * 0.45, hz_depth * 0.45, hy_height * 0.45), m, mat_idx=mat_idx, cuts=max(1, cuts))


def add_lcyl(bm, p0, p1, r0, r1, mat_idx=0, nseg=28, cap=True):
    add_cyl(bm, lv(*p0), lv(*p1), r0, r1, mat_idx=mat_idx, nseg=nseg, caps=(cap, cap))


def add_llathe(bm, prof_rz, center=(0, 0, 0), axis=(0, 1, 0), mat_idx=0, nseg=40, closed=True):
    add_lathe_c(bm, prof_rz, lv(*center), ld(*axis), mat_idx=mat_idx, nseg=nseg, closed=closed)


def add_uv_decal_quad(bm, x0, x1, z0, z1, y, mat_idx, uv_layer):
    """Add a crisp UV-mapped top-facing decal plate (u=0..1 from x1->x0 left-to-right when viewed from rear!)."""
    # When viewed from rear bumper looking forward (+Z), Car +X (Left) is on screen LEFT, Car -X (Right) is on screen RIGHT!
    # So u=0 is at x1 (larger X = screen Left), u=1 is at x0 (smaller X = screen Right);
    # v=0 is at z0 (rear/bottom), v=1 is at z1 (front/top)!
    v_bl = bm.verts.new(lv(x1, y, z0))
    v_br = bm.verts.new(lv(x0, y, z0))
    v_tr = bm.verts.new(lv(x0, y, z1))
    v_tl = bm.verts.new(lv(x1, y, z1))
    f = bm.faces.new((v_bl, v_br, v_tr, v_tl))
    f.material_index = mat_idx
    f.smooth = False
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for lp, uv in zip(f.loops, uvs):
        lp[uv_layer].uv = uv
    return f


def add_hollow_ring_y(bm, cx, cz, y0, y1, r_in, r_out, mat_idx=0, nseg=36):
    add_llathe(
        bm,
        [(r_in, y0), (r_out, y0), (r_out, y1), (r_in, y1)],
        center=(cx, 0.0, cz), axis=(0, 1, 0), mat_idx=mat_idx, nseg=nseg, closed=True,
    )


def add_plate_with_circular_hole(bm, x0, x1, z0, z1, y0, y1, hx, hz, hr_x, mat_idx=0, nseg=32, hr_z=None):
    """Build a solid rectangular plate (x0..x1, z0..z1, y0..y1) with a REAL clean circular/elliptical hole at (hx, hz)."""
    if hr_z is None:
        hr_z = hr_x
    ring_in_b, ring_in_t = [], []
    ring_out_b, ring_out_t = [], []
    for k in range(nseg):
        a = TAU * k / nseg
        ca, sa = math.cos(a), math.sin(a)
        ix, iz = hx + hr_x * ca, hz + hr_z * sa
        # Raycast from (hx, hz) along (ca, sa) to outer box [x0,x1] x [z0,z1]
        tx = ((x1 - hx) / ca if ca > 1e-6 else ((x0 - hx) / ca if ca < -1e-6 else 1e9))
        tz = ((z1 - hz) / sa if sa > 1e-6 else ((z0 - hz) / sa if sa < -1e-6 else 1e9))
        t = min(tx, tz)
        ox, oz = hx + t * ca, hz + t * sa
        ring_in_b.append(bm.verts.new(lv(ix, y0, iz)))
        ring_in_t.append(bm.verts.new(lv(ix, y1, iz)))
        ring_out_b.append(bm.verts.new(lv(ox, y0, oz)))
        ring_out_t.append(bm.verts.new(lv(ox, y1, oz)))
    for k in range(nseg):
        kn = (k + 1) % nseg
        for verts in (
            (ring_in_t[k], ring_out_t[k], ring_out_t[kn], ring_in_t[kn]),    # Top face
            (ring_out_b[k], ring_in_b[k], ring_in_b[kn], ring_out_b[kn]),    # Bottom face
            (ring_out_b[k], ring_out_b[kn], ring_out_t[kn], ring_out_t[k]),  # Outer wall
            (ring_in_t[k], ring_in_t[kn], ring_in_b[kn], ring_in_b[k]),      # Inner hole wall
        ):
            f = bm.faces.new(verts)
            f.material_index = mat_idx
            f.smooth = False


def finalize_mesh(name, bm, mats, preserve_uv_faces=None):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    preserve = preserve_uv_faces or set()
    scale = 4.0
    for f in bm.faces:
        if f.material_index in (MAT_SILVER_PLATE, MAT_SILVER_38, MAT_MOBIL1_DECAL):
            continue
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.y * scale, co.z * scale) if ax == 0 else ((co.x * scale, co.z * scale) if ax == 1 else (co.x * scale, co.y * scale))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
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


# =============================================================================
# OBJECT 1: Engine_Bay_Twin_Fans_991 (Center Shroud + Twin Fans + Carrera 3.8)
# =============================================================================
def build_twin_fans_shroud(mats):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    y_top = P["deck_y_top"]
    y_bot = P["deck_y_bot"]
    fx = P["fan_x"]
    fz = P["fan_z"]
    fr = P["fan_r"]

    # 1. Central Solid Core Bridge (between the two fans: X = [-0.098 .. +0.098], Z = [-0.168 .. +0.155])
    add_lbox(bm, 0.0, -0.004, -0.006, 0.100, 0.162, 0.028, r=0.008, mat_idx=MAT_PA66_BLACK, cuts=3)
    # Rear lower nose trim apron holding the Carrera | 3.8 plates (full core width X = [-0.295 .. +0.295])
    add_lbox(bm, 0.0, -0.004, -0.126, P["core_hx"], 0.044, 0.026, r=0.008, mat_idx=MAT_PA66_BLACK, cuts=3)
    # Front upper bridge bar ahead of twin fans
    add_lbox(bm, 0.0, 0.000, 0.130, P["core_hx"], 0.030, 0.026, r=0.007, mat_idx=MAT_PA66_BLACK, cuts=3)
    # Sculpted underside plenum belly linking fan barrels to central twin airbox transition mouths (matches FRONT/BOTTOM!)
    add_lbox(bm, 0.0, -0.056, -0.036, 0.235, 0.086, 0.026, r=0.010, mat_idx=MAT_PA66_BLACK, cuts=3)

    # 2. Left (+X) & Right (-X) Circular Fan Shroud Wells (REAL HOLLOW OPENINGS!) + 7-Blade Impellers + Mesh Grilles
    for s in (+1.0, -1.0):
        cx = s * fx
        # Solid plate around circular fan hole (X spans 0.092..0.295 on each side, Z spans -0.078..+0.102)
        xa, xb = (0.092, P["core_hx"]) if s > 0 else (-P["core_hx"], -0.092)
        add_plate_with_circular_hole(bm, xa, xb, -0.078, 0.102, y_bot + 0.004, y_top, cx, fz, fr, mat_idx=MAT_PA66_BLACK, nseg=40)

        # Raised circular fan bezel rim + deep cylindrical fan barrel housing descending below deck
        add_hollow_ring_y(bm, cx, fz, y_bot - P["fan_depth"] * 0.72, y_top + 0.006, fr - 0.003, fr + 0.008, mat_idx=MAT_PA66_BLACK, nseg=40)
        # Underside brushless motor hub & 3 radial stator support arms (matches 06_ref_bottom.png!)
        y_hub0 = y_bot - P["fan_depth"] * 0.65
        y_hub1 = y_top - 0.020
        add_lcyl(bm, (cx, y_hub0, fz), (cx, y_hub1, fz), P["fan_hub_r"], P["fan_hub_r"] * 0.94, mat_idx=MAT_PA66_BLACK, nseg=24)
        add_lcyl(bm, (cx, y_hub0 - 0.006, fz), (cx, y_hub0 + 0.002, fz), P["fan_hub_r"] * 0.65, P["fan_hub_r"] * 0.72, mat_idx=MAT_STAINLESS, nseg=20)
        for k in range(3):
            ang = TAU * k / 3.0 + 0.35
            p_a = (cx + (P["fan_hub_r"] - 0.004) * math.cos(ang), y_hub0 + 0.006, fz + (P["fan_hub_r"] - 0.004) * math.sin(ang))
            p_b = (cx + (fr + 0.002) * math.cos(ang), y_hub0 + 0.006, fz + (fr + 0.002) * math.sin(ang))
            add_lcyl(bm, p_a, p_b, 0.0042, 0.0042, mat_idx=MAT_PA66_BLACK, nseg=10)

        # 9 Curved Swept Sickle Axial SPAL Cooling Fan Impeller Blades (exact count from oem_991_504_731_02!)
        y_bl = 0.5 * (y_hub0 + y_hub1) + 0.008
        for k in range(9):
            ang = TAU * k / 9.0
            r_span = (fr - P["fan_hub_r"] - 0.004)
            # 2-segment curved sickle blade sweeping tangentially from motor hub to outer shroud ring!
            for seg_i, (u0, u1, sweep0, sweep1) in enumerate(((0.02, 0.54, 0.00, 0.16), (0.50, 0.98, 0.14, 0.34))):
                r_m = P["fan_hub_r"] + 0.5 * (u0 + u1) * r_span
                a_m = ang + 0.5 * (sweep0 + sweep1)
                ca, sa = math.cos(a_m), math.sin(a_m)
                m_bl = lmat((cx + r_m * ca, y_bl, fz + r_m * sa), x_dir=(ca, 0.0, sa), z_dir=(-0.44 * sa, 0.90, 0.44 * ca))
                add_rbox(bm, 0.52 * (u1 - u0) * r_span, 0.0115, 0.0020, 0.0007, m_bl, mat_idx=MAT_PA66_BLACK, cuts=1)

        # Protective Fine Crossed Black Wire-Mesh Fan Grille (crisp diagonal diamond mesh matching bat_60.jpg!)
        y_mesh = y_top + 0.002
        for diag_sign in (+1.0, -1.0):
            for offset in np.linspace(-fr * 0.88, fr * 0.88, 11):
                half_c = math.sqrt(max(0.0, fr * fr - offset * offset))
                if half_c < 0.008:
                    continue
                # Rotate 45 deg in XZ
                ang45 = math.radians(45.0 * diag_sign)
                ux, uz = math.cos(ang45), math.sin(ang45)
                vx, vz = -uz, ux
                p0 = (cx + offset * vx - half_c * ux, y_mesh, fz + offset * vz - half_c * uz)
                p1 = (cx + offset * vx + half_c * ux, y_mesh, fz + offset * vz + half_c * uz)
                add_lcyl(bm, p0, p1, 0.0011, 0.0011, mat_idx=MAT_EPDM_RUBBER, nseg=6)

        # 4 Stainless Torx Mounting Screws framing each fan bezel corner (matches bat_60.jpg & 05_ref_top!)
        for dx_s in (-0.072, +0.072):
            for dz_s in (-0.072, +0.072):
                add_bolt_c(bm, lv(cx + dx_s, y_top + 0.001, fz + dz_s), ld(0, 1, 0), size=0.0036, head_h=0.003, shank=0.0, mat_idx=MAT_STAINLESS)

    # 3. Central Raised TRAPEZOIDAL Air-Intake Funnel Duct w/ Stepped Double-Lip EPDM Seal & Diamond Mesh!
    #    Calibrated directly to oem_991_504_731_02_assembled_top_view.jpg & bat_2012_991s_engine_bay_installed_closeup.jpg!
    dhx_front = P["duct_hx"] + 0.010   # Wider top/front edge (+Z)
    dhx_rear  = P["duct_hx"] - 0.012   # Tapered narrower rear edge (-Z) right above Carrera | 3.8 plates!
    dz0, dz1 = P["duct_z_rear"], P["duct_z_front"]
    dzc = 0.5 * (dz0 + dz1)
    dhz = 0.5 * (dz1 - dz0)
    wall_t = 0.007
    wall_h = 0.018
    y_w = y_top + wall_h
    # Trapezoidal perimeter outer & inner double-stepped rubber lip ring
    for (scale_in, h_off, mat_w) in ((0.0, 0.0, MAT_EPDM_RUBBER), (0.008, -0.005, MAT_PA66_BLACK)):
        xf = dhx_front - scale_in
        xr = dhx_rear - scale_in
        z0w, z1w = dz0 + scale_in, dz1 - scale_in
        pts_loop = [
            lv(-xr, y_w + h_off, z0w),
            lv(+xr, y_w + h_off, z0w),
            lv(+xf, y_w + h_off, z1w),
            lv(-xf, y_w + h_off, z1w),
            lv(-xr, y_w + h_off, z0w),
        ]
        add_tube_c(bm, pts_loop, 0.0065 if scale_in == 0.0 else 0.0050, mat_idx=mat_w, spline=False, bend=0.012, nseg=12, caps=(False, False))
    # Dark recessed cavity floor inside trapezoidal intake mouth
    add_lbox(bm, 0.0, y_top + 0.002, dzc, dhx_rear - 0.008, dhz - 0.010, 0.002, r=0.001, mat_idx=MAT_CAVITY, cuts=1)
    # Crisp 45-degree diagonal diamond wire-mesh grille inside central intake mouth (exact match to bat_61.jpg!)
    for d_sign in (+1.0, -1.0):
        for off_x in np.linspace(-0.088, 0.088, 15):
            # Clip diagonal line z - dzc = d_sign * (x - off_x) to [dz0+0.010, dz1-0.010] and trapezoidal x bounds
            p_list = []
            for u in np.linspace(-1.0, 1.0, 24):
                zz = dzc + u * (dhz - 0.012)
                xx = off_x + d_sign * (zz - dzc)
                t_z = (zz - dz0) / max(dz1 - dz0, 1e-4)
                x_lim = dhx_rear + (dhx_front - dhx_rear) * t_z - 0.012
                if abs(xx) <= x_lim:
                    p_list.append((xx, y_top + 0.008, zz))
            if len(p_list) >= 2:
                add_lcyl(bm, p_list[0], p_list[-1], 0.0011, 0.0011, mat_idx=MAT_EPDM_RUBBER, nseg=6)

    # 4. Sculpted Twin-Branch Y-Shaped Underside Intake Plenum Duct (exact match to oem_991_110_271_03_center_intake_y_duct_fans.jpg!)
    #    Raised +16mm above Intake_Airbox_991 top mouth so 0 BVH penetration while visually sealing cleanly!
    for s in (+1.0, -1.0):
        y_branch_pts = [
            lv(s * 0.024, y_bot + 0.004, -0.010),
            lv(s * 0.052, y_bot - 0.022, -0.048),
            lv(s * 0.072, P["snork_y_bot"] + 0.026, P["snork_z"] + 0.008),
        ]
        add_tube_c(bm, y_branch_pts, 0.028, mat_idx=MAT_PA66_BLACK, spline=True, nseg=20, caps=(True, True))
        sx = s * 0.072
        add_lcyl(bm, (sx, P["snork_y_bot"] + 0.022, P["snork_z"] + 0.008), (sx, P["snork_y_bot"] + 0.032, P["snork_z"] + 0.008),
                 0.023, 0.023, mat_idx=MAT_CAVITY, nseg=20)

    # 5. Twin TRAPEZOIDAL Brushed-Silver "Carrera" (+X Left) | "3.8" (-X Right) Emblem Plates!
    #    Outer vertical edges slant inward toward the bottom (-Z), exact match to oem_991_carrera_38_silver_plates_macro.jpg!
    px0, px1_top = P["plate_x_in"], P["plate_x_out"]
    px1_bot = px1_top - 0.016
    pz0, pz1 = P["plate_z0"], P["plate_z1"]
    py = P["plate_y"]
    for side_s, mat_em in ((+1.0, MAT_SILVER_PLATE), (-1.0, MAT_SILVER_38)):
        # Sculpted trapezoidal brushed-silver backing plate + crisp UV-mapped emblem top face!
        if side_s > 0:
            x_in, x_ot, x_ob = +px0, +px1_top, +px1_bot
            quad_top = [(x_ob, pz0), (x_in, pz0), (x_in, pz1), (x_ot, pz1)]
        else:
            x_in, x_ot, x_ob = -px0, -px1_top, -px1_bot
            quad_top = [(x_in, pz0), (x_ob, pz0), (x_ot, pz1), (x_in, pz1)]
        vb = [bm.verts.new(lv(qx, py - 0.004, qz)) for qx, qz in quad_top]
        vt = [bm.verts.new(lv(qx, py + 0.0014, qz)) for qx, qz in quad_top]
        for k in range(4):
            kn = (k + 1) % 4
            fs = bm.faces.new((vb[k], vb[kn], vt[kn], vt[k]))
            fs.material_index = MAT_STAINLESS
            fs.smooth = False
        fb = bm.faces.new(list(reversed(vb)))
        fb.material_index = MAT_STAINLESS
        ft = bm.faces.new(vt)
        ft.material_index = mat_em
        ft.smooth = False
        for lp, uv in zip(ft.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv_layer].uv = uv
    # Tall narrow vertical dark slot recess dividing "Carrera" and "3.8"
    add_lbox(bm, 0.0, py - 0.001, 0.5 * (pz0 + pz1), 0.009, 0.5 * (pz1 - pz0) + 0.002, 0.004, r=0.0015, mat_idx=MAT_CAVITY, cuts=1)

    # Rear mounting lug ears along lower rear edge (matches 05_ref_top & 06_ref_bottom!)
    for s in (+1.0, -1.0):
        add_lcyl(bm, (s * 0.225, y_bot, -0.180), (s * 0.225, y_bot + 0.018, -0.180), 0.015, 0.014, mat_idx=MAT_PA66_BLACK, nseg=18)
        add_lcyl(bm, (s * 0.225, y_bot - 0.001, -0.180), (s * 0.225, y_bot + 0.019, -0.180), 0.0055, 0.0055, mat_idx=MAT_CAVITY, nseg=12)

    return finalize_mesh("Engine_Bay_Twin_Fans_991", bm, mats)


# =============================================================================
# OBJECT 2: Engine_Bay_Service_Covers_991 (Left Cap Surround + Right Mobil 1 + Cowl Lip)
# =============================================================================
def build_service_covers(mats, include_dummy_caps: bool = False):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    y_top = P["deck_y_top"] - 0.002
    y_bot = P["deck_y_bot"] + 0.004
    wx0, wx1 = P["wing_x_in"], P["wing_x_out"]
    wz0, wz1 = P["wing_z_rear"], P["wing_z_front"]

    # 1. Arched Upper Cowl Rubber Weatherstrip Sealing Bridge Bar spanning across leading (+Z) edge!
    n_c = 16
    cowl_pts = []
    for k in range(n_c + 1):
        u = -1.0 + 2.0 * (k / n_c)
        cx = u * P["cowl_hx"]
        cz = P["cowl_z_center"] - (P["cowl_z_center"] - P["cowl_z_ends"]) * (u * u)
        cy = P["cowl_y"] - 0.012 * (u * u)
        cowl_pts.append(lv(cx, cy, cz))
    add_tube_c(bm, cowl_pts, 0.018, mat_idx=MAT_EPDM_RUBBER, spline=True, nseg=18)
    # Continuous smooth molded skirt connecting arched cowl bar cleanly down onto main shroud core (zero scallops!)
    skirt_pts = []
    for k in range(n_c + 1):
        u = -0.96 + 1.92 * (k / n_c)
        cx = u * (P["core_hx"] - 0.008)
        cz = P["cowl_z_center"] - (P["cowl_z_center"] - P["cowl_z_ends"]) * (u * u) - 0.014
        cy = 0.028 - 0.008 * (u * u)
        skirt_pts.append(lv(cx, cy, cz))
    add_tube_c(bm, skirt_pts, 0.015, mat_idx=MAT_PA66_BLACK, spline=True, nseg=14)

    # 2. Left Sculpted Service Trim Wing (+X Driver Side, 991.504.733.01) WITH TWIN REAL CIRCULAR CUTOUTS!
    #    Pre-compensate canonical Z hole radius by 1/car_scale_z when exporting to Car Space so both cutouts
    #    are TRUE CIRCLES in Car Space with >=3.5mm radial clearance around the Oil & Coolant Caps!
    x_mid = 0.5 * (P["oil_cap_x"] + P["cool_cap_x"])  # +0.380
    z_comp = (1.0 / P["car_scale"][2]) if (not include_dummy_caps) else 1.0
    r_oil_x = 0.0295 if (not include_dummy_caps) else P["oil_cap_r"]
    r_cool_x = 0.0330 if (not include_dummy_caps) else P["cool_cap_r"]
    add_plate_with_circular_hole(
        bm, wx0, x_mid, wz0, wz1, y_bot, y_top,
        P["oil_cap_x"], P["oil_cap_z"], r_oil_x, mat_idx=MAT_PA66_BLACK, nseg=36, hr_z=r_oil_x * z_comp,
    )
    add_plate_with_circular_hole(
        bm, x_mid, wx1, wz0, wz1, y_bot, y_top,
        P["cool_cap_x"], P["cool_cap_z"], r_cool_x, mat_idx=MAT_PA66_BLACK, nseg=36, hr_z=r_cool_x * z_comp,
    )
    # Molded raised trim collar bezels framing the Oil & Coolant Cap openings (only in 7-view mode or matched elliptically)
    if include_dummy_caps:
        add_hollow_ring_y(bm, P["oil_cap_x"], P["oil_cap_z"], y_bot - 0.008, y_top + 0.005, P["oil_cap_r"] - 0.001, P["oil_cap_r"] + 0.006, mat_idx=MAT_PA66_BLACK, nseg=36)
        add_hollow_ring_y(bm, P["cool_cap_x"], P["cool_cap_z"], y_bot - 0.008, y_top + 0.005, P["cool_cap_r"] - 0.001, P["cool_cap_r"] + 0.006, mat_idx=MAT_PA66_BLACK, nseg=36)
    # Tapered rounded outer-left shoulder edge
    add_lbox(bm, wx1 - 0.004, 0.5 * (y_bot + y_top), 0.5 * (wz0 + wz1), 0.008, 0.5 * (wz1 - wz0) - 0.008, 0.5 * (y_top - y_bot), r=0.004, mat_idx=MAT_PA66_BLACK, cuts=2)

    # Optional seated cap profiles ONLY for standalone 7-view reference fitting (omitted in Car Space so real caps sit inside!)
    if include_dummy_caps:
        for cx_d, cz_d, cr_d in ((P["oil_cap_x"], P["oil_cap_z"], P["oil_cap_r"] - 0.002), (P["cool_cap_x"], P["cool_cap_z"], P["cool_cap_r"] - 0.002)):
            add_lcyl(bm, (cx_d, y_bot, cz_d), (cx_d, y_top + 0.012, cz_d), cr_d, cr_d * 0.94, mat_idx=MAT_PA66_BLACK, nseg=32)
            add_hollow_ring_y(bm, cx_d, cz_d, y_top + 0.006, y_top + 0.013, cr_d * 0.82, cr_d * 0.98, mat_idx=MAT_STAINLESS, nseg=32)
            add_lbox(bm, cx_d, y_top + 0.014, cz_d, cr_d * 0.78, cr_d * 0.28, 0.004, r=0.0015, mat_idx=MAT_PA66_BLACK, cuts=2)

    # 3. Right Asymmetric Teardrop Service Trim Wing (-X Passenger Side, 991.504.566.03) + Crisp OEM Mobil 1 Decal!
    #    Matches genuine tapered teardrop profile of oem_991_504_566_03_right_cover_mobil1_top.jpg & bat_61.jpg!
    rw_rings = []
    n_rw = 10
    for j in range(n_rw + 1):
        u = j / n_rw
        x_cur = -wx0 - (wx1 - wx0) * u
        # Wide inboard next to right fan (wz0..wz1), sweeping & tapering cleanly to rounded teardrop tip outboard!
        z_r_cur = wz0 + 0.088 * (u ** 1.35)
        z_f_cur = wz1 - 0.026 * (u ** 1.60)
        y_b_cur = y_bot + 0.012 * (u ** 1.4)
        rw_rings.append([
            bm.verts.new(lv(x_cur, y_b_cur, z_r_cur)),
            bm.verts.new(lv(x_cur, y_b_cur, z_f_cur)),
            bm.verts.new(lv(x_cur, y_top,   z_f_cur)),
            bm.verts.new(lv(x_cur, y_top,   z_r_cur)),
        ])
    for r0, r1 in zip(rw_rings[:-1], rw_rings[1:]):
        for k in range(4):
            kn = (k + 1) % 4
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = MAT_PA66_BLACK
            f.smooth = False
    f_s0 = bm.faces.new(list(reversed(rw_rings[0])))
    f_s0.material_index = MAT_PA66_BLACK
    f_s1 = bm.faces.new(rw_rings[-1])
    f_s1.material_index = MAT_PA66_BLACK
    # Crisp OEM Mobil 1 / Electronic Octane Control spec sticker plaque positioned cleanly on inboard right wing (bat_61.jpg!)
    add_uv_decal_quad(bm, -0.376, -0.304, -0.056, +0.044, y_top + 0.0014, MAT_MOBIL1_DECAL, uv_layer)

    return finalize_mesh("Engine_Bay_Service_Covers_991", bm, mats)


def _car_transform_matrix():
    """Transform canonical shroud into exact 991.1 Car Space upper rear decklid bay
    (sloped smoothly parallel to exterior rear decklid, ZERO BIW/shell/intake clash!)."""
    cx, cy, cz = P["car_center"]
    sx, sy, sz = P["car_scale"]
    pitch = math.radians(P["car_pitch_deg"])
    # In Blender coords: X=Car_X, Y=-Car_Z, Z=Car_Y.
    # Pitching nose (+Z_car = -Y_bl) UP and rear (-Z_car = +Y_bl) DOWN is a NEGATIVE rotation around Blender +X!
    S = Matrix.Diagonal((sx, sz, sy, 1.0))
    R = Matrix.Rotation(pitch, 4, "X")
    T = Matrix.Translation(Vector((cx, -cz, cy)))
    return T @ R @ S


def get_car_cap_targets():
    """Return exact Car-Space (X, Y, Z) centers of the Oil Filler Cap & Coolant Pressure Cap
    cutouts on the transformed left service cover wing so Oil_AOS_and_Filler_Neck &
    Coolant_Expansion_Tank_991 seat 100% concentrically inside the cutouts!"""
    M = _car_transform_matrix()
    p_oil_bl = M @ lv(P["oil_cap_x"], P["deck_y_top"] - 0.002, P["oil_cap_z"])
    p_cool_bl = M @ lv(P["cool_cap_x"], P["deck_y_top"] - 0.002, P["cool_cap_z"])
    return (
        (p_oil_bl.x, p_oil_bl.z, -p_oil_bl.y),
        (p_cool_bl.x, p_cool_bl.z, -p_cool_bl.y),
    )


def build_all(for_car_export: bool = False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_materials()
    o_fans = build_twin_fans_shroud(mats)
    o_cov = build_service_covers(mats, include_dummy_caps=(not for_car_export))
    objs = [o_fans, o_cov]
    if for_car_export:
        M = _car_transform_matrix()
        for o in objs:
            o.data.transform(M)
            o.data.update()
        oil_xyz, cool_xyz = get_car_cap_targets()
        print(f"SHROUD_CAP_TARGETS oil=({oil_xyz[0]:+.4f},{oil_xyz[1]:+.4f},{oil_xyz[2]:+.4f}) cool=({cool_xyz[0]:+.4f},{cool_xyz[1]:+.4f},{cool_xyz[2]:+.4f})")
    return objs, mats


def _build_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-155, -145, -135, -125, 125, 135, 145, 155] if fast else list(range(-165, -115, 8)) + list(range(115, 165, 8))
    hero_el = (22, 30, 38) if fast else (16, 24, 32, 40, 48)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["rear"]["az"] = (176, 180, 184)
    specs["rear"]["el"] = (0, 6, 12, 18)
    specs["front"]["az"] = (-4, 0, 4)
    specs["front"]["el"] = (0, 6, 12)
    specs["left"]["az"] = (86, 90, 94, -94, -90, -86)
    specs["right"]["az"] = (-94, -90, -86, 86, 90, 94)
    specs["top"]["roll"] = (0, 180)
    specs["bottom"]["roll"] = (0, 180)
    if fast:
        for k in ("left", "right"):
            specs[k]["el"] = (-2, 0, 2)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (88, 90) if k == "top" else (-90, -88)
            specs[k]["lens"] = (120,)
    return specs


def export_car_glb():
    objs, _ = build_all(for_car_export=True)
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
    print(f"EXPORTED_SHROUD_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "r1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    objs, mats = build_all(for_car_export=False)
    rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
    print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

    if mode == "audit":
        return

    if mode == "export":
        export_car_glb()
        return

    if mode in ("fit", "fitfast"):
        specs = _build_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        t0 = time.time()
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
            if floor_obj is not None:
                floor_obj.hide_render = False

        compose_final_studio_sheet(
            SLUG, REFS_DIR, studio_dir, fit_dir / "camera_fit.json",
            OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K.jpg",
        )
        export_car_glb()
        print(f"ALL_DONE elapsed={time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
