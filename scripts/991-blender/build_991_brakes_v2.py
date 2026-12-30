# -*- coding: utf-8 -*-
"""Build Complete 2012/2013 Porsche 911 Carrera S (991.1, LHD, Cast-Iron Non-PCCB Red Calipers)
Full Brake System Master Assembly (`brakes-991.glb`, 12 OEM-Bound FlatSix Objects):

Under-Hood & Chassis Hydraulics (Objects 1..6, exact verified zero-clash geometry from v1):
  1. `Brake991__vacuum_booster`        (991.355.125.28) : Tandem stamped-aluminum vacuum booster
  2. `Brake991__master_cylinder`       (991.355.130.29) : Cast-aluminum tandem master cylinder
  3. `Brake991__fluid_reservoir`       (991.355.013.02) : Translucent milky reservoir + yellow DOT4 cap
  4. `Brake991__psm_abs_hydraulic_unit`(991.355.955.01) : Bosch 9.0 PSM/ABS valve block & motor
  5. `Brake991__vacuum_line_front`     (991.355.577.10) : Formed PA12 booster vacuum line + check valve
  6. `Brake991__hydraulic_hardlines`   (991.355.171.00) : 4 formed steel chassis hardlines

Wheel-End Braking System (Objects 7..12, calibrated directly to user's uploaded 991.351.404.01 photos
and real OEM 991.1 caliper / rotor / shield / EPB photographs!):
  7. `Brake991__front_rotors_340`      (991.351.403.01 / 404.01) : FL & FR 340x34mm cross-drilled vented discs
  8. `Brake991__rear_rotors_330`       (991.352.403.01 / 404.01) : RL & RR 330x28mm drum-in-hat cross-drilled discs
  9. `Brake991__front_calipers_6pot`   (991.351.423.15 / 424.15) : FL & FR red 6-piston Brembo monoblocs (trailing -Z)
 10. `Brake991__rear_calipers_4pot`    (991.352.423.14 / 424.14) : RL & RR red 4-piston Brembo monoblocs (leading +Z)
 11. `Brake991__splash_shields_epb`    (991.351.801.02 / 991.352.801.01 / 991.352.097.01 / 991.352.993.00) :
                                       Stamped Al front/rear backing shields + Rear EPB drum shoes & AlSi7Mg actuators
 12. `Brake991__flex_hoses_sensors`    (991.355.631.02 / 632.02 / 635.01 / 991.609.163.00 / 165.00) :
                                       Rear subframe branch hardlines, 4 braided/EPDM flex hoses & pad wear sensors

CLI usage:
  blender.exe -b --factory-startup --python build_991_brakes_v2.py -- <audit|export>
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from build_991_brake_calipers import (
    FRONT_CAL_P,
    REAR_CAL_P,
    _make_cast_orange_peel_normal_img,
    build_brake_caliper_into,
)
from build_991_brake_rotors import (
    FRONT_P,
    REAR_P,
    build_brake_rotor_into,
)
import build_991_brakes_v1 as brk_v1
from chassis991_lib import (
    TAU,
    add_cyl,
    add_rbox,
    add_tube_c,
    cp,
    cmat,
    finalize_part,
)
from stage3_common import (
    FLAT_SIX_991_DIR,
    _bake_atlas,
    audit_assembly,
    gpu_lock,
)

EXPORT_GLB = FLAT_SIX_991_DIR / "brakes-991.glb"
EXPORT_BLEND = BENCH_DIR / "brakes-991-v2.blend"

# =============================================================================
# GLTF-NATIVE PBR WHEEL-END MATERIAL TABLE (indices 0..23)
# Uses pure Principled BSDF + packed crisp image textures so Three.js renders
# glossy clearcoat Guards Red, razor-sharp PORSCHE & MADE IN GERMANY markings,
# metallic CNC cross-hatched iron discs, matte Geomet grey hats, bronze springs,
# and metallic blue EPB shoes with ZERO UV-atlas blurring!
# =============================================================================
W_CAST_ALU      = 0
W_FORGED_ALU    = 1
W_STAINLESS     = 2
W_DARK_STEEL    = 3
W_HARDWARE      = 4
W_BRASS         = 5
W_RUBBER        = 6
W_CAVITY        = 7
W_SHIELD_ALU    = 8
W_EPB_SHOE_BLUE = 9
W_EPB_MOTOR_BLK = 10
W_BRAKE_LINE    = 11
W_ROTOR_IRON    = 12
W_GEOMET_GREY   = 13
W_HOLE_DARK     = 14
W_DECAL_ROTOR   = 15
W_CALIPER_RED   = 16
W_PORSCHE_LOGO  = 17
W_PAD_FRICTION  = 18
W_SPRING_BRONZE = 19
W_BLEED_BLACK   = 20
W_SENSOR_WIRE   = 21
W_BRIDGE_STAMP  = 22
W_WELL_CRIMSON  = 23


def _gltf_mat(name: str, srgb255, metallic: float, roughness: float, coat: float = 0.0, coat_r: float = 0.10):
    """Create a glTF-native Principled BSDF material with a packed 16x16 sRGB swatch texture
    (> 4x4 px so FlatSix's LocatorGlbViewer preserves exact PBR colors instead of replacing
    non-textured meshes with generic dark grey!)."""
    W = 16
    r0, g0, b0 = srgb255
    rng = np.random.default_rng(abs(hash(name)) % (2**31))
    arr = np.zeros((W, W, 4), dtype=np.float32)
    jitter = rng.uniform(-3.0, 3.0, size=(W, W, 1))
    arr[:, :, 0] = np.clip((r0 + jitter[:, :, 0]) / 255.0, 0.0, 1.0)
    arr[:, :, 1] = np.clip((g0 + jitter[:, :, 0]) / 255.0, 0.0, 1.0)
    arr[:, :, 2] = np.clip((b0 + jitter[:, :, 0]) / 255.0, 0.0, 1.0)
    arr[:, :, 3] = 1.0
    b_img = bpy.data.images.new(name=f"{name}_tex", width=W, height=W, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_r
    return m


def _make_gltf_rotor_iron_mat():
    """256x256 genuine SHW/Brembo CNC cross-hatched machined cast-iron friction face texture!"""
    N = 256
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    dx = (xx - N * 0.5) / (N * 0.5)
    dy = (yy - N * 0.5) / (N * 0.5)
    rad = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    # Fine concentric CNC lathe grooves + signature Porsche SHW radial cross-hatch grind sheen!
    lathe = np.sin(rad * 145.0) * 6.0
    hatch1 = np.sin((dx * 0.8 + dy * 0.6) * 85.0) * 5.0
    hatch2 = np.sin((dx * 0.6 - dy * 0.8) * 85.0) * 5.0
    aniso = np.cos(2.0 * ang + 0.6) * 14.0
    base = 204.0 + lathe + hatch1 + hatch2 + aniso
    arr = np.zeros((N, N, 4), dtype=np.float32)
    arr[:, :, 0] = np.clip((base + 1.0) / 255.0, 0.0, 1.0)
    arr[:, :, 1] = np.clip((base + 2.0) / 255.0, 0.0, 1.0)
    arr[:, :, 2] = np.clip((base + 4.0) / 255.0, 0.0, 1.0)
    arr[:, :, 3] = 1.0
    b_img = bpy.data.images.new(name="Wheel991_RotorIronCNC_img", width=N, height=N, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    m = bpy.data.materials.new("Wheel991_RotorIron")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    # Calibrated for Three.js dark-bg X-Ray scene (Metallic 0.42 catches directional lights brightly!)
    bsdf.inputs["Metallic"].default_value = 0.42
    bsdf.inputs["Roughness"].default_value = 0.28
    return m


def _make_gltf_porsche_logo_mat():
    from build_991_brake_calipers import _draw_porsche_wordmark_pil
    W, H = 1024, 128
    # Transparent alpha decal: exact 4x supersampled OEM Porsche geometric typeface (11.4:1)
    # floating cleanly over the glossy Guards Red fascia with ZERO rectangular edge seam in Three.js!
    im = _draw_porsche_wordmark_pil(W, H, bg_rgba=(252, 252, 250, 0))
    arr = np.asarray(im.transpose(Image.FLIP_TOP_BOTTOM), dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name="Wheel991_PorscheCaliper_img", width=W, height=H, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    m = bpy.data.materials.new("Wheel991_CaliperLogoRed")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.18
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.55
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    return m


def _make_gltf_bridge_stamp_mat():
    W, H = 512, 128
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    try:
        f_txt = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 38)
    except Exception:
        f_txt = ImageFont.load_default()
    for (x0, txt) in ((20, "991.351.423"), (292, "brembo")):
        dr.text((x0 + 3, 47), txt, fill=(72, 2, 2, 235), font=f_txt)
        dr.text((x0 - 1, 43), txt, fill=(255, 118, 102, 225), font=f_txt)
        dr.text((x0, 44), txt, fill=(198, 14, 12, 245), font=f_txt)
    arr = np.asarray(im.transpose(Image.FLIP_TOP_BOTTOM), dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name="Wheel991_BridgeStampV3_img", width=W, height=H, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    m = bpy.data.materials.new("Wheel991_BridgeStampRed")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.14
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    return m


def _make_gltf_germany_sticker_mat():
    im = Image.new("RGBA", (256, 128), (238, 238, 234, 255))
    dr = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 28)
    except Exception:
        f = ImageFont.load_default()
    dr.rectangle([4, 4, 251, 123], outline=(180, 180, 175, 255), width=3)
    dr.text((54, 24), "MADE IN", fill=(26, 28, 32, 255), font=f)
    dr.text((38, 66), "GERMANY", fill=(26, 28, 32, 255), font=f)
    arr = np.asarray(im.transpose(Image.FLIP_TOP_BOTTOM), dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name="Wheel991_MadeInGermany_img", width=256, height=128, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    m = bpy.data.materials.new("Wheel991_RotorSticker")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.35
    return m


def build_wheel_materials():
    """All 22 wheel-end materials carry packed sRGB textures (> 4x4 px) calibrated specifically for
    FlatSix's Three.js X-Ray lighting (balanced Metallic 0.12..0.48 so silver cast-iron rotors,
    matte Geomet grey hats, glossy Guards Red Brembo calipers, bronze springs & blue EPB shoes shine!)"""
    mats = [None] * 24
    mats[W_CAST_ALU]      = _gltf_mat("Wheel991_CastAlu",      (176, 180, 186), 0.38, 0.38)
    mats[W_FORGED_ALU]    = _gltf_mat("Wheel991_ForgedAlu",    (204, 208, 214), 0.45, 0.28)
    mats[W_STAINLESS]     = _gltf_mat("Wheel991_Stainless",    (198, 202, 206), 0.48, 0.28)
    mats[W_DARK_STEEL]    = _gltf_mat("Wheel991_DarkSteel",    (82,  86,  92),  0.35, 0.44)
    mats[W_HARDWARE]      = _gltf_mat("Wheel991_Hardware",     (168, 172, 178), 0.44, 0.32)
    mats[W_BRASS]         = _gltf_mat("Wheel991_Brass",        (206, 174, 88),  0.42, 0.30)
    mats[W_RUBBER]        = _gltf_mat("Wheel991_FlexHoseEPDM", (40,  42,  46),  0.02, 0.72)
    mats[W_CAVITY]        = _gltf_mat("Wheel991_Cavity",       (18,  20,  22),  0.05, 0.85)
    # Stamped raw brushed aluminum splash shield (matches real_front_shield & real_rear_shield!)
    mats[W_SHIELD_ALU]    = _gltf_mat("Wheel991_SplashShield", (184, 188, 194), 0.40, 0.36)
    # Genuine Porsche metallic-blue EPB drum shoe steel backing plate (matches real_rear_epb_shoes!)
    mats[W_EPB_SHOE_BLUE] = _gltf_mat("Wheel991_EpbShoeBlue",  (54,  118, 192), 0.32, 0.34)
    # Matte black PA66/steel EPB cylindrical electric actuator motor housing
    mats[W_EPB_MOTOR_BLK] = _gltf_mat("Wheel991_EpbMotorBlk",  (44,  46,  52),  0.08, 0.54)
    # Olive-grey zinc-coated steel hydraulic brake hardline (matching Brake991__hydraulic_hardlines)
    mats[W_BRAKE_LINE]    = _gltf_mat("Wheel991_RearHardline", (134, 142, 136), 0.38, 0.36)
    # Bright 256x256 CNC cross-hatched machined cast-iron rotor friction face (user Photos #1 & #2!)
    mats[W_ROTOR_IRON]    = _make_gltf_rotor_iron_mat()
    # Matte cool silver-grey Geomet/Coat-Z anti-corrosion rotor hat & rim coating!
    mats[W_GEOMET_GREY]   = _gltf_mat("Wheel991_GeometGrey",   (144, 147, 145), 0.16, 0.60)
    # Deep dark cross-drilled ventilation bore interior & lug bore shadow (high contrast against bright iron!)
    mats[W_HOLE_DARK]     = _gltf_mat("Wheel991_DrillDark",    (20,  22,  25),  0.10, 0.78)
    # Crisp "MADE IN GERMANY" hat wall sticker
    mats[W_DECAL_ROTOR]   = _make_gltf_germany_sticker_mat()
    # Vivid mirror-gloss Porsche Guards Red clearcoated cast-aluminum Brembo monobloc paint + micro-peel normal!
    m_red = _gltf_mat("Wheel991_CaliperRed", (196, 8, 8), 0.08, 0.17, coat=0.86, coat_r=0.05)
    nt_r = m_red.node_tree
    bsdf_r = nt_r.nodes.get("Principled BSDF")
    if bsdf_r:
        if "Specular IOR Level" in bsdf_r.inputs:
            bsdf_r.inputs["Specular IOR Level"].default_value = 0.38
        ntex_r = nt_r.nodes.new("ShaderNodeTexImage")
        ntex_r.image = _make_cast_orange_peel_normal_img("Wheel991_CastPeel_nrm")
        nmap_r = nt_r.nodes.new("ShaderNodeNormalMap")
        nmap_r.inputs["Strength"].default_value = 0.08
        nt_r.links.new(ntex_r.outputs["Color"], nmap_r.inputs["Color"])
        nt_r.links.new(nmap_r.outputs["Normal"], bsdf_r.inputs["Normal"])
    mats[W_CALIPER_RED]   = m_red
    # Crisp white "PORSCHE" script on matching Guards Red
    mats[W_PORSCHE_LOGO]  = _make_gltf_porsche_logo_mat()
    # Dark graphite brake pad friction material & backing plate
    mats[W_PAD_FRICTION]  = _gltf_mat("Wheel991_PadCompound",  (62,  65,  70),  0.10, 0.68)
    # Anodized gold/bronze Brembo X-shaped pad retaining spring plates
    mats[W_SPRING_BRONZE] = _gltf_mat("Wheel991_SpringBronze", (202, 170, 92),  0.42, 0.32)
    # Matte black EPDM bleed-nipple dust caps
    mats[W_BLEED_BLACK]   = _gltf_mat("Wheel991_BleedCap",     (34,  36,  40),  0.02, 0.58)
    # Dark insulated pad wear-sensor wire jacket
    mats[W_SENSOR_WIRE]   = _gltf_mat("Wheel991_WearSensor",   (52,  54,  60),  0.04, 0.58)
    # Embossed red top-bridge markings (991.351.423 / brembo) & deep crimson counterbore wells
    mats[W_BRIDGE_STAMP]  = _make_gltf_bridge_stamp_mat()
    mats[W_WELL_CRIMSON]  = _gltf_mat("Wheel991_WellCrimson",  (118, 12,  10),  0.08, 0.30)
    return mats


# =============================================================================
# CAR-SPACE EXACT WHEEL-END ANCHOR COORDINATES (Verified dead-concentric with
# exterior 20" Carrera S wheels AND zero-clash against front/rear uprights & spokes!)
#   Car Space -> Blender Space via cp(x, y_up, z_fwd) = (x, -z_fwd, y_up)
# =============================================================================
FRONT_HUB_Y = 0.3565         # Dead-concentric with exterior 20" Carrera S front wheel center (0.3568)!
FRONT_HUB_Z = +1.2391
FRONT_ROTOR_X0 = 0.751       # Inner friction face (+1.5mm outboard of FrontSusp flange 0.7495; hat 0.819 clears wheel hub 0.8248!)
FRONT_ROTOR_XC = 0.768       # Rotor centerline (0.751 + 0.034/2; caliper outer 0.8295 clears 20" Carrera S spokes 0.8466!)

REAR_HUB_Y = 0.3585          # Dead-concentric with exterior 20" Carrera S rear wheel center (0.3588)!
REAR_HUB_Z = -1.2124
REAR_ROTOR_X0 = 0.726        # Inner friction face (hat flange at 0.782 clears rear hub 0.751; caliper outer 0.804 clears 11J spokes 0.8525!)
REAR_ROTOR_XC = 0.740        # Rotor centerline (0.726 + 0.028/2)


def _basis_mat(origin_b: Vector, ex: Vector, ey: Vector, ez: Vector) -> Matrix:
    """Build 4x4 right-handed transform matrix mapping local (x, y, z) -> origin_b + x*ex + y*ey + z*ez."""
    M = Matrix((
        (ex.x, ey.x, ez.x, origin_b.x),
        (ex.y, ey.y, ez.y, origin_b.y),
        (ex.z, ey.z, ez.z, origin_b.z),
        (0.0,  0.0,  0.0,  1.0),
    ))
    assert M.determinant() > 0.99, f"Expected det=+1, got {M.determinant()}"
    return M


def _rotor_xform(side: float, x_inner_abs: float, y_hub: float, z_hub: float) -> Matrix:
    """Right-handed (det=+1) rotor frame: local +Z points OUTBOARD (Car s*+X)."""
    org = cp(side * x_inner_abs, y_hub, z_hub)
    ez = Vector((side, 0.0, 0.0))        # Outboard along Car +-X
    ey = Vector((0.0, 0.0, 1.0))         # Upward along Car +Y (Blender +Z)
    ex = ey.cross(ez)                    # Wait: ex x ey = ez -> ex = ey x ez! Check: (0,0,1)x(1,0,0)=(0,1,0); (0,1,0)x(0,0,1)=(1,0,0)=ez!
    return _basis_mat(org, ex, ey, ez)


def _caliper_xform(side: float, x_ctr_abs: float, y_hub: float, z_hub: float, trailing: bool) -> Matrix:
    """Right-handed (det=+1) caliper polar frame centered at wheel hub:
      - local +Z = OUTBOARD (Car s*+X, outer PORSCHE face)
      - local +Y = Radially outward toward trailing (-Z_car = +Y_b) for Front,
                   or leading (+Z_car = -Y_b) for Rear!
      - local +X = ey x ez (guarantees det=+1 and authentic upright PORSCHE reading order!).
    """
    org = cp(side * x_ctr_abs, y_hub, z_hub)
    ez = Vector((side, 0.0, 0.0))
    ey = Vector((0.0, 1.0 if trailing else -1.0, 0.0))   # Blender +Y = Car -Z (trailing); Blender -Y = Car +Z (leading)
    ex = ey.cross(ez)
    return _basis_mat(org, ex, ey, ez)


def build_front_rotors_340(mats):
    """Object 7: Brake991__front_rotors_340 (991.351.403.01 / 991.351.404.01) — FL & FR 340x34mm discs."""
    bm = bmesh.new()
    for side in (+1.0, -1.0):
        M = _rotor_xform(side, FRONT_ROTOR_X0, FRONT_HUB_Y, FRONT_HUB_Z)
        # side=+1 (FL) -> side_sign=-1.0 ('L'); side=-1 (FR) -> side_sign=+1.0 ('R')
        build_brake_rotor_into(
            bm, FRONT_P, M, side_sign=-side,
            mat_iron=W_ROTOR_IRON, mat_grey=W_GEOMET_GREY, mat_dark=W_HOLE_DARK, mat_decal=W_DECAL_ROTOR,
        )
    return finalize_part("Brake991__front_rotors_340", bm, mats, sharp_deg=42.0)


def build_rear_rotors_330(mats):
    """Object 8: Brake991__rear_rotors_330 (991.352.403.01 / 991.352.404.01) — RL & RR 330x28mm drum-in-hat discs."""
    bm = bmesh.new()
    # Hat height 56mm -> inner mounting flange at 0.700+0.056-0.0085=0.7475 (+16.5mm clear outboard of 0.731 rear hub flange!)
    for side in (+1.0, -1.0):
        M = _rotor_xform(side, REAR_ROTOR_X0, REAR_HUB_Y, REAR_HUB_Z)
        build_brake_rotor_into(
            bm, REAR_P, M, side_sign=-side,
            mat_iron=W_ROTOR_IRON, mat_grey=W_GEOMET_GREY, mat_dark=W_HOLE_DARK, mat_decal=W_DECAL_ROTOR,
            hat_h_override=0.056,
        )
    return finalize_part("Brake991__rear_rotors_330", bm, mats, sharp_deg=42.0)


def build_front_calipers_6pot(mats):
    """Object 9: Brake991__front_calipers_6pot (991.351.423.15 / 991.351.424.15) — FL & FR 6-piston red monoblocs."""
    bm = bmesh.new()
    # Mates cleanly flush against Front_Suspension cast upright radial caliper ears + strictly clears 340mm rotor rim!
    spec_car = dict(FRONT_CAL_P)
    spec_car["r_inner"] = 0.129
    spec_car["r_outer"] = 0.199
    spec_car["r_rotor_clear"] = 0.1715
    spec_car["jaw_in_t"] = 0.032
    spec_car["ear_drop"] = 0.0
    for side in (+1.0, -1.0):
        M = _caliper_xform(side, FRONT_ROTOR_XC, FRONT_HUB_Y, FRONT_HUB_Z, trailing=True)
        # side_sign = side puts bleed nipples AT TOP (+Y_car) & crossover pipe AT BOTTOM (-Y_car) on both FL & FR!
        build_brake_caliper_into(
            bm, spec_car, M, side_sign=side,
            mat_red=W_CALIPER_RED, mat_logo=W_PORSCHE_LOGO, mat_pad=W_PAD_FRICTION,
            mat_bronze=W_SPRING_BRONZE, mat_bleed=W_BLEED_BLACK,
            mat_stamp=W_BRIDGE_STAMP, mat_well=W_WELL_CRIMSON,
        )
    return finalize_part("Brake991__front_calipers_6pot", bm, mats, sharp_deg=36.0)


def build_rear_calipers_4pot(mats):
    """Object 10: Brake991__rear_calipers_4pot (991.352.423.14 / 991.352.424.14) — RL & RR 4-piston red monoblocs."""
    bm = bmesh.new()
    # Mates cleanly flush against Rear_5Link cast upright leading caliper ears + strictly clears 330mm rotor rim!
    spec_car = dict(REAR_CAL_P)
    spec_car["r_inner"] = 0.128
    spec_car["r_outer"] = 0.193
    spec_car["r_rotor_clear"] = 0.1665
    spec_car["jaw_in_t"] = 0.031
    spec_car["ear_drop"] = 0.0
    for side in (+1.0, -1.0):
        M = _caliper_xform(side, REAR_ROTOR_XC, REAR_HUB_Y, REAR_HUB_Z, trailing=False)
        # side_sign = side puts bleed nipples AT TOP (+Y_car) & crossover pipe AT BOTTOM (-Y_car) on both RL & RR!
        build_brake_caliper_into(
            bm, spec_car, M, side_sign=side,
            mat_red=W_CALIPER_RED, mat_logo=W_PORSCHE_LOGO, mat_pad=W_PAD_FRICTION,
            mat_bronze=W_SPRING_BRONZE, mat_bleed=W_BLEED_BLACK,
            mat_stamp=W_BRIDGE_STAMP, mat_well=W_WELL_CRIMSON,
        )
    return finalize_part("Brake991__rear_calipers_4pot", bm, mats, sharp_deg=36.0)


def _add_arc_plate(bm, transform: Matrix, r_in: float, r_out: float, z0: float, z1: float,
                   deg_start: float, deg_end: float, nseg: int, mat_idx: int, lip_z: float = 0.003):
    """Build a stamped thin curved aluminum splash-shield arc with folded perimeter lip in rotor local frame."""
    rings = []
    for i in range(nseg + 1):
        u = i / nseg
        a = math.radians(deg_start + (deg_end - deg_start) * u)
        ca, sa = math.cos(a), math.sin(a)
        # Subtle stamped stiffening rib bead midway across shield radial span!
        r_mid = 0.5 * (r_in + r_out)
        rib = 0.0018 * math.sin(math.pi * u)
        # 6-point cross-section (inner edge -> mid -> outer lip -> outer back -> mid back -> inner back)
        pts = [
            (r_in * ca, r_in * sa, z0),
            (r_mid * ca, r_mid * sa, z0 - rib),
            ((r_out - 0.004) * ca, (r_out - 0.004) * sa, z0),
            (r_out * ca, r_out * sa, z0 + lip_z),
            (r_out * ca, r_out * sa, z1 + lip_z),
            ((r_out - 0.004) * ca, (r_out - 0.004) * sa, z1),
            (r_mid * ca, r_mid * sa, z1 - rib),
            (r_in * ca, r_in * sa, z1),
        ]
        rings.append([bm.verts.new(transform @ Vector(pt)) for pt in pts])
    np_len = len(rings[0])
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(np_len):
            kn = (k + 1) % np_len
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = True
    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_idx
    f1 = bm.faces.new(rings[-1])
    f1.material_index = mat_idx


def build_splash_shields_and_epb(mats):
    """Object 11: Brake991__splash_shields_epb —
      - Front stamped aluminum splash shields (`991.351.801.02` / `802.02`) clearing trailing 6-pot caliper
      - Rear C-shaped stamped aluminum splash shields (`991.352.801.01` / `802.01`) clearing leading 4-pot caliper
      - Rear EPB metallic-blue drum parking brake shoes (`991.352.993.00`) tucked inside 200mm rear drum-in-hat
      - Rear EPB `>AlSi7Mg<` cast-aluminum T-head + matte-black cylindrical electric actuator motors (`991.352.097/098.01`)
    """
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    # 1. FRONT LEFT & RIGHT STAMPED ALUMINUM SPLASH SHIELDS (991.351.801.02 / 802.02)
    #    Positioned cleanly inboard of front rotor (FRONT_ROTOR_X0 - 0.005 = 0.746) with r_in=0.103 clearing FrontSusp flange (0.1015)!
    for side in (+1.0, -1.0):
        M_f = _rotor_xform(side, FRONT_ROTOR_X0 - 0.005, FRONT_HUB_Y, FRONT_HUB_Z)
        # In _rotor_xform:
        #   FL (side=+1): local +X = Car -Z (trailing caliper!), local -X = Car +Z (leading), local +Y = Car +Y (up)
        #   FR (side=-1): local +X = Car +Z (leading), local -X = Car -Z (trailing caliper!), local +Y = Car +Y (up)
        if side > 0:
            # Leave trailing +X (-58..+58 deg) open for 6-pot caliper; shield wraps 62..298 deg!
            deg0, deg1 = 62.0, 298.0
        else:
            # Leave trailing -X (122..238 deg) open for 6-pot caliper; shield wraps -118..+118 deg!
            deg0, deg1 = -118.0, 118.0
        _add_arc_plate(bm, M_f, r_in=0.103, r_out=0.175, z0=0.0, z1=0.0020,
                       deg_start=deg0, deg_end=deg1, nseg=28, mat_idx=W_SHIELD_ALU, lip_z=0.0025)
        # Lower forward cooling air deflector scoop vane along bottom leading rim (matches real_front_shield!)
        a_scoop = math.radians(235.0 if side > 0 else -55.0)
        sx, sy = 0.140 * math.cos(a_scoop), 0.140 * math.sin(a_scoop)
        M_sc = M_f @ Matrix.Translation((sx, sy, -0.001)) @ Matrix.Rotation(a_scoop, 4, "Z")
        add_rbox(bm, 0.022, 0.014, 0.0020, 0.0006, M_sc, W_SHIELD_ALU, cuts=1)

    # 2. REAR LEFT & RIGHT C-SHAPED STAMPED ALUMINUM SPLASH SHIELDS (991.352.801.01 / 802.01)
    #    Positioned cleanly inboard of rear rotor (REAR_ROTOR_X0 - 0.004 = 0.722)!
    for side in (+1.0, -1.0):
        M_r = _rotor_xform(side, REAR_ROTOR_X0 - 0.004, REAR_HUB_Y, REAR_HUB_Z)
        # Leading +Z caliper is at local -X for RL (side=+1) and local +X for RR (side=-1)!
        if side > 0:
            # Leave leading -X (122..238 deg) open for 4-pot caliper; C-shield wraps -118..+118 deg!
            deg0, deg1 = -118.0, 118.0
        else:
            # Leave leading +X (-58..+58 deg) open for 4-pot caliper; C-shield wraps 62..298 deg!
            deg0, deg1 = 62.0, 298.0
        _add_arc_plate(bm, M_r, r_in=0.106, r_out=0.170, z0=0.0, z1=0.0016,
                       deg_start=deg0, deg_end=deg1, nseg=26, mat_idx=W_SHIELD_ALU, lip_z=0.0018)

    # 3. REAR EPB METALLIC-BLUE DRUM PARKING BRAKE SHOES (991.352.993.00)
    #    Tucked cleanly INSIDE rear 200mm rotor drum cavity (r=[0.0815, 0.0885], |X|=[0.738, 0.766]),
    #    clearing Rear_5Link hub flange (<=0.731) AND inner drum wall (r=0.0905, |X|<=0.7735)!
    for side in (+1.0, -1.0):
        M_d = _rotor_xform(side, REAR_ROTOR_X0 + 0.012, REAR_HUB_Y, REAR_HUB_Z)
        # Upper & lower curved metallic-blue steel shoes + dark friction linings (matches real_rear_epb_shoes!)
        for a0, a1 in ((18.0, 162.0), (198.0, 342.0)):
            _add_arc_plate(bm, M_d, r_in=0.0815, r_out=0.0858, z0=0.0, z1=0.028,
                           deg_start=a0, deg_end=a1, nseg=14, mat_idx=W_EPB_SHOE_BLUE, lip_z=0.0)
            _add_arc_plate(bm, M_d, r_in=0.0858, r_out=0.0885, z0=0.002, z1=0.026,
                           deg_start=a0 + 6.0, deg_end=a1 - 6.0, nseg=12, mat_idx=W_PAD_FRICTION, lip_z=0.0)
        # Star-wheel adjuster barrel at top (+Y) & spreader cam at bottom (-Y) + twin stainless return springs
        # Strictly inside r=[0.0810, 0.0885] clearing BOTH hub flange (0.0790) AND inner drum wall (0.0905)!
        for sy_adj in (+0.0846, -0.0846):
            add_cyl(bm, M_d @ Vector((-0.012, sy_adj, 0.014)), M_d @ Vector((+0.012, sy_adj, 0.014)),
                    0.0034, 0.0034, W_HARDWARE, nseg=12)
        for sy_spr in (+0.0842, -0.0842):
            add_cyl(bm, M_d @ Vector((-0.014, sy_spr, 0.021)), M_d @ Vector((+0.014, sy_spr, 0.021)),
                    0.0022, 0.0022, W_STAINLESS, nseg=10)

    # 4. REAR EPB ELECTRIC ACTUATOR MOTORS + >AlSi7Mg< T-HEADS (991.352.097.01 / 098.01)
    #    Positioned cleanly on the open trailing-rear pocket inboard of rear upright (verified 0 clash vs Rear_5Link!):
    #    Matches standalone OEM photo `real_rear_epb_motor.png` (step_89/91)!
    for side in (+1.0, -1.0):
        # Cast aluminum >AlSi7Mg< T-shaped mounting head + steel pushrod collar
        epb_x = side * 0.642
        epb_y = 0.258
        epb_z = -1.326
        add_rbox(bm, 0.016, 0.024, 0.018, 0.004, cmat((epb_x, epb_y, epb_z), (1, 0, 0), (0, 1, 0)), W_CAST_ALU, cuts=2)
        # Cylindrical cast aluminum actuator neck reaching toward rear drum backing plate
        add_cyl(bm, cp(epb_x, epb_y, epb_z), cp(side * 0.672, epb_y + 0.012, epb_z + 0.022),
                0.013, 0.011, W_CAST_ALU, nseg=18)
        # Matte-black cylindrical electric drive motor barrel + ribbed gearbox cap extending inboard/aft!
        add_cyl(bm, cp(epb_x - side * 0.010, epb_y, epb_z - 0.006), cp(epb_x - side * 0.068, epb_y - 0.012, epb_z - 0.044),
                0.020, 0.019, W_EPB_MOTOR_BLK, nseg=22)
        add_cyl(bm, cp(epb_x - side * 0.066, epb_y - 0.012, epb_z - 0.043), cp(epb_x - side * 0.074, epb_y - 0.014, epb_z - 0.048),
                0.018, 0.014, W_EPB_MOTOR_BLK, nseg=18)
        # 2-pin waterproof electrical connector boss on EPB motor housing
        add_rbox(bm, 0.010, 0.012, 0.009, 0.002,
                 cmat((epb_x - side * 0.044, epb_y + 0.016, epb_z - 0.026), (1, 0, 0), (0, 1, 0)), W_EPB_MOTOR_BLK, cuts=1)

    return finalize_part("Brake991__splash_shields_epb", bm, mats, sharp_deg=42.0)


def build_flex_hoses_and_sensors(mats):
    """Object 12: Brake991__flex_hoses_sensors —
      - Front Left & Right flexible EPDM/braided wheel-well hoses (`991.355.631.02` / `632.02`) connecting
        existing `Brake991__hydraulic_hardlines` wheel-well ports `(±0.585, 0.440, +1.365)` straight into
        Front 6-pot caliper inner inlet bosses, plus pad wear-sensor leads (`991.609.163.00`)!
      - Rear Left & Right subframe branch hardlines (`991.355.177.00` / `178.00`) + flex hoses (`991.355.635.01`)
        connecting existing rear tunnel tee `(±0.008, 0.215, -0.760)` cleanly around the rear subframe out to
        Rear 4-pot caliper inner inlet bosses, plus rear pad wear-sensor leads (`991.609.165.00`)!
    """
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    # 1. FRONT FLEX HOSES + BRACKETS + WEAR SENSORS (FL & FR)
    for side in (+1.0, -1.0):
        # Bracket & steel crimp collar at existing hardline end (side*0.585, 0.440, 1.365)
        p_hl = cp(side * 0.585, 0.440, 1.365)
        add_rbox(bm, 0.012, 0.010, 0.012, 0.002, cmat((side * 0.585, 0.440, 1.365), (1, 0, 0), (0, 1, 0)), W_DARK_STEEL, cuts=1)
        # Smooth flexible brake hose arching cleanly outside the MacPherson strut (X=0.632 > 0.609 at Y=0.495!)
        # and dropping behind the strut (Z=1.078 < 1.10) straight into the trailing front 6-pot caliper inlet!
        p_inlet = cp(side * 0.696, 0.350, 1.078)
        hose_pts = [
            p_hl,
            cp(side * 0.618, 0.485, 1.340),
            cp(side * 0.638, 0.502, 1.220),
            cp(side * 0.642, 0.455, 1.095),
            cp(side * 0.664, 0.372, 1.078),
            p_inlet,
        ]
        add_tube_c(bm, hose_pts, 0.0052, W_RUBBER, spline=True, nseg=12, caps=(True, True))
        # Steel crimp collars at both hose ends + brass banjo bolt at caliper inlet (clears inner inlet boss 0.7005!)
        add_cyl(bm, p_hl, cp(side * 0.600, 0.460, 1.354), 0.0074, 0.0074, W_HARDWARE, nseg=12)
        add_cyl(bm, cp(side * 0.678, 0.356, 1.078), p_inlet, 0.0074, 0.0074, W_HARDWARE, nseg=12)
        add_cyl(bm, cp(side * 0.690, 0.350, 1.078), cp(side * 0.6985, 0.350, 1.078), 0.0085, 0.0085, W_BRASS, nseg=6)
        # Thin black pad wear-sensor lead clipping along hose to upper caliper pad bridge
        ws_pts = [
            cp(side * 0.590, 0.448, 1.362),
            cp(side * 0.645, 0.510, 1.220),
            cp(side * 0.650, 0.460, 1.090),
            cp(side * 0.697, 0.398, 1.076),
        ]
        add_tube_c(bm, ws_pts, 0.0024, W_SENSOR_WIRE, spline=True, nseg=8, caps=(True, True))

    # 2. REAR SUBFRAME BRANCH HARDLINES + FLEX HOSES + WEAR SENSORS (RL & RR)
    #    Drops to Y=0.182 (below BIW floor >=0.200 & Coolant_Hardlines >=0.215), traverses laterally AHEAD of
    #    Rear_Subframe_Cradle (Z=-0.815 > -0.838) out to X=±0.565 (outside cradle X<=0.501), then runs aft to
    #    Z=-0.985 (behind BIW engine cradle Z>=-0.960) and rises cleanly in the open rear wheel well!
    for side in (+1.0, -1.0):
        hl_r_pts = [
            cp(side * 0.008, 0.215, -0.760),
            cp(side * 0.008, 0.182, -0.760),
            cp(side * 0.008, 0.182, -0.815),
            cp(side * 0.565, 0.182, -0.815),
            cp(side * 0.565, 0.182, -0.985),
            cp(side * 0.585, 0.365, -0.985),
        ]
        add_tube_c(bm, hl_r_pts, 0.0028, W_BRAKE_LINE, spline=False, bend=0.012, nseg=10, caps=(True, True))
        # Wheel-well bracket & crimp union
        p_r_brk = hl_r_pts[-1]
        add_rbox(bm, 0.012, 0.010, 0.012, 0.002, cmat((side * 0.585, 0.365, -0.985), (1, 0, 0), (0, 1, 0)), W_DARK_STEEL, cuts=1)
        # Flexible black rubber rear brake hose sweeping cleanly into Rear 4-pot leading caliper inner inlet!
        p_r_inlet = cp(side * 0.675, 0.358, -1.056)
        rhose_pts = [
            p_r_brk,
            cp(side * 0.606, 0.366, -1.012),
            cp(side * 0.634, 0.362, -1.044),
            cp(side * 0.658, 0.359, -1.056),
            p_r_inlet,
        ]
        add_tube_c(bm, rhose_pts, 0.0050, W_RUBBER, spline=True, nseg=12, caps=(True, True))
        add_cyl(bm, p_r_brk, cp(side * 0.592, 0.364, -0.998), 0.0072, 0.0072, W_HARDWARE, nseg=12)
        add_cyl(bm, cp(side * 0.660, 0.359, -1.056), p_r_inlet, 0.0072, 0.0072, W_HARDWARE, nseg=12)
        add_cyl(bm, cp(side * 0.669, 0.358, -1.056), cp(side * 0.678, 0.358, -1.056), 0.0082, 0.0082, W_BRASS, nseg=6)
        # Rear pad wear-sensor lead (clears rear caliper inner inlet boss 0.6800!)
        rws_pts = [
            cp(side * 0.588, 0.374, -0.988),
            cp(side * 0.632, 0.380, -1.038),
            cp(side * 0.676, 0.386, -1.054),
        ]
        add_tube_c(bm, rws_pts, 0.0024, W_SENSOR_WIRE, spline=True, nseg=8, caps=(True, True))

    return finalize_part("Brake991__flex_hoses_sensors", bm, mats, sharp_deg=42.0)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = argv[0] if len(argv) > 0 else "export"

    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Build existing 6 under-hood & chassis brake objects (exact zero-clash v1 geometry!)
    v1_mats = brk_v1.build_brake_materials()
    v1_objs = [
        brk_v1.build_vacuum_booster(v1_mats, flush_firewall=True),
        brk_v1.build_master_cylinder(v1_mats),
        brk_v1.build_fluid_reservoir(v1_mats),
        brk_v1.build_psm_abs_unit(v1_mats),
        brk_v1.build_vacuum_line_front(v1_mats),
        brk_v1.build_hydraulic_hardlines(v1_mats),
    ]

    # 2. Build 6 new wheel-end OEM brake objects with glTF-native PBR + crisp packed image textures!
    wheel_mats = build_wheel_materials()
    wheel_objs = [
        build_front_rotors_340(wheel_mats),
        build_rear_rotors_330(wheel_mats),
        build_front_calipers_6pot(wheel_mats),
        build_rear_calipers_4pot(wheel_mats),
        build_splash_shields_and_epb(wheel_mats),
        build_flex_hoses_and_sensors(wheel_mats),
    ]
    all_objs = v1_objs + wheel_objs

    # Audit each wheel-end object individually for inverted normals / non-manifold / bad scale
    for o in wheel_objs:
        rep = audit_assembly([o], gap_tol=0.015, symmetry_axis=None)
        print(f"AUDIT_WHEEL {o.name:30s} tris={rep['triangles']:6d} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))} bad_scale={len(rep.get('bad_scale', []))}")

    if mode == "audit":
        return

    # Bake the 6 under-hood procedural objects to crisp 2K PBR (identical to v1),
    # while preserving glTF-native Principled BSDF + packed razor-sharp PORSCHE / MADE IN GERMANY textures on wheel_objs!
    tex_dir = BENCH_DIR / "textures_10_brake_booster_abs_v2"
    with gpu_lock():
        bake_sec = _bake_atlas(v1_objs, v1_mats, brk_v1.SLUG, tex_dir, res=2048)
        print(f"BAKED_UNDERHOOD_BRAKES_2K_PBR sec={bake_sec:.2f}")

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(EXPORT_BLEND))

    bpy.ops.object.select_all(action="DESELECT")
    for o in all_objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(EXPORT_GLB),
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    print(f"EXPORTED_FULL_BRAKES_V2 {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB, {len(all_objs)} objects)")


if __name__ == "__main__":
    main()
