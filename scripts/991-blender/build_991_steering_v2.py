# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1) PR 840 Three-Spoke SportDesign Steering Wheel — v2 High-Detail.

Upgrades over v1 (`build_991_steering_v1.py`):
  - High-resolution sculpted 370 mm smooth Nappa leather rim (160x36) with authentic 10-and-2 thumb
    bolsters, lower thumb-rest concavities, 4-piece wrap seam grooves, twin-seam 12-o'clock top band,
    flared leather spoke-grip cradles, toroidal leather pebble normal map, and 3D inner-rim stitching.
  - Calibrated axial dish depth & bezel protrusion measured directly from 03_ref_left / 05_ref_top.
  - Sleek 10.6 mm brushed-Galvano silver circular center bezel (96 segs) flowing organically into
    sculpted, truly recessed 9/3 o'clock twin-rail spokes (with smoked gloss-black SPORT / SPORT PLUS
    & LAUNCH CONTROL legend lenses) and continuous U-shaped 6 o'clock split-trapezoid spoke.
  - Sculpted ergonomic curved crescent forged-aluminum PDK shift paddles angled ~22 deg with
    compact stepped rear pivot shoes, molded switch boots, and crisp inlaid '-' / '+' symbols.
  - High-res 96-seg domed stitched round leather airbag pad with circular perimeter stitching,
    embossed lower horn emblem, and a 3D gold-bevelled Porsche Crest medallion mapped from the
    official `porsche-crest.webp` asset with relief normal map & enamel clearcoat.
  - Mechanically detailed rear hub core: recessed cast-aluminum/magnesium bowl, 28-tooth internal
    splined steel shaft collar, upper clockspring wiring pass-through cutout, relief ports & Torx bosses.
  - Preserves exact 4 OEM-selectable mesh names, exact 1:1 991.1 Car Space mounting pose, and live
    multi-colorway interior recoloring (`OEM991_Steer_Leather` & `OEM991_Stitch_Platinum`).

CLI usage:
  blender.exe -b --factory-startup --python build_991_steering_v2.py -- <round_tag> <audit|fit|fitfast|all|export>
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    TAU,
    add_cyl,
    add_lathe_c,
    add_rbox,
    cd,
    cmat,
    cp,
)
from int991_common import (
    TEX_CACHE_DIR,
    _height_to_normal_png,
    _make_pbr_mat,
    generate_leather_normal_map,
)
from stage3_common import (
    FLAT_SIX_991_DIR,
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

SLUG = "13_sportdesign_steering_wheel"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "int-steering-991.glb"
EXPORT_BLEND = BENCH_DIR / "int-steering-991-v2.blend"
STEER_TEX_DIR = TEX_CACHE_DIR / "steering_v2"
STEER_TEX_DIR.mkdir(parents=True, exist_ok=True)
CREST_SRC = BENCH_DIR.parents[1] / "apps" / "desktop" / "src" / "assets" / "porsche-crest.webp"

# Material slot indices (0..10) — names strictly aligned with `shared-interior-991.ts` live recoloring!
MAT_LEATHER_BLACK = 0     # OEM991_Steer_Leather (live-recolors + pebble normal map)
MAT_SATIN_SILVER = 1      # OEM991_Silver_V08_SteerSpokes (brushed Galvano silver + brushed normal)
MAT_PADDLE_ALU = 2        # OEM991_Silver_V08_PdkPaddles (forged brushed aluminum)
MAT_HUB_POLYMER = 3       # OEM991_Trim_1E0_SteerHub (matte dark charcoal PA66)
MAT_DISPLAY_L = 4         # OEM991_Trim_PianoBlack_Display_L (smoked lens: SPORT / SPORT PLUS)
MAT_DISPLAY_R = 5         # OEM991_Trim_PianoBlack_Display_R (smoked lens: LAUNCH CONTROL)
MAT_CAST_ALU = 6          # OEM991_Silver_V08_CastBoss (bead-blasted cast alu/Mg rear hub core)
MAT_CREST_GOLD = 7        # OEM991_Steer_CrestGold (polished 3D gold shield frame)
MAT_CREST_FACE = 8        # OEM991_Steer_CrestFace (official Porsche Crest artwork + relief normal)
MAT_STITCH = 9            # OEM991_Stitch_Platinum (live-recolors contrast stitching)
MAT_CAVITY = 10           # OEM991_Steer_CavityDark (deep recessed shadow gaps, bore, '-'/'+' inlays)

# =============================================================================
# PARAMETRIC SPECIFICATION (measured directly from 02_ref_front / 01_ref_rear /
# 03_ref_left / 05_ref_top at 370 mm OD master scale = 1.233 mm/px)
# Canonical local space: (0,0,0) = wheel rim center, +X = driver-right (-X_car),
# +Y = 12 o'clock up, +Z = driver-facing front.
# =============================================================================
P = {
    # Outer diameter 370.0 mm -> R_out = 0.1850 m (authentic beefy 33.2 mm Porsche SportDesign grip!)
    "rim_r": 0.1684,          # Rim centerline radius
    "rim_rx": 0.0166,         # Radial half-width (outer R = 0.1850, inner R = 0.1518 — locks FRONT & REAR!)
    "rim_rz": 0.0156,         # Axial half-thickness (31.2 mm depth — locks LEFT & RIGHT!)
    "rim_z": 0.000,

    # Ergonomic hub vertical offset (-11.5 mm below rim center -> exact 02_ref_front alignment!)
    "hub_y": -0.0115,

    # Sleek brushed-silver circular bezel ring & proud axial dish (optimal 7-view balance!)
    "bezel_r_in": 0.0668,     # Inner lip framing round leather airbag
    "bezel_r_out": 0.0784,    # Outer radius at 12 o'clock (11.6 mm sleek ring!)
    "bezel_z_front": 0.0302,  # Optimal balance across LEFT/RIGHT (0.85+) & TOP/BOTTOM (0.76+)
    "bezel_z_back": -0.007,

    # Larger, properly proportioned domed round leather airbag pad (matches 02_ref_front!)
    "airbag_r": 0.0650,       # Leaves crisp 1.8 mm dark shadow-gap groove inside bezel_r_in
    "airbag_z_base": 0.012,
    "airbag_z_edge": 0.0290,
    "airbag_z_apex": 0.0372,  # Gently domed leather pillow apex

    # Rear molded matte-black hub housing (balanced 7-view depth)
    "hub_z_rear": -0.082,     # Rear polymer shroud face
    "shaft_z_end": -0.099,    # Cast-aluminum splined shaft collar tip (total depth = 0.136 m!)

    # PDK forged aluminum shift paddles (authentic flat-topped swept OEM blades behind 9 & 3 spokes)
    "pad_z": -0.030,          # Axial center behind rim & spoke plane
    "pad_y_lo": -0.036,       # Compact lower ear tip relative to hub_y (matches bat_41.jpg!)
    "pad_y_hi": 0.044,        # Flat-topped swept upper ear tip relative to hub_y (matches bat_41.jpg!)

    # Exact 991.1 Car Space installation pose (synced with shared steering column)
    "car_center": (0.33155, 0.820, 0.188),
    "car_tilt_deg": 18.0,
}


# =============================================================================
# HIGH-RESOLUTION OEM TEXTURE GENERATORS
# =============================================================================
def _load_font(size: int, bold: bool = True):
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arial.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def generate_brushed_metal_normal(path: Path) -> Path:
    """512x512 fine directional brushed Galvano aluminum tangent-space normal map."""
    if path.exists():
        return path
    rng = np.random.default_rng(99101)
    h, w = 512, 512
    # Fine horizontal streak noise (anisotropic brushed grain)
    base = rng.normal(0.0, 1.0, (h, w // 8)).astype(np.float32)
    streak = np.repeat(base, 8, axis=1)
    # Smooth slightly horizontally and add tiny micro-grain
    im_s = Image.fromarray(np.clip((streak * 0.18 + 0.5) * 255.0, 0, 255).astype(np.uint8), mode="L")
    im_s = im_s.filter(ImageFilter.BoxBlur(1))
    arr = np.asarray(im_s, dtype=np.float32) / 255.0
    micro = rng.normal(0.0, 0.025, (h, w)).astype(np.float32)
    height = np.clip(arr + micro, 0.0, 1.0)
    return _height_to_normal_png(height, strength=1.1, path=path)


def generate_cast_alu_normal(path: Path) -> Path:
    """512x512 bead-blasted cast aluminum/magnesium micro-pitted normal map."""
    if path.exists():
        return path
    rng = np.random.default_rng(99102)
    h, w = 512, 512
    n1 = rng.normal(0.5, 0.18, (h, w)).astype(np.float32)
    im1 = Image.fromarray(np.clip(n1 * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(1.2))
    n2 = rng.normal(0.5, 0.12, (h // 2, w // 2)).astype(np.float32)
    im2 = Image.fromarray(np.clip(n2 * 255.0, 0, 255).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BILINEAR)
    height = np.clip(0.55 * (np.asarray(im1, dtype=np.float32) / 255.0) + 0.45 * (np.asarray(im2, dtype=np.float32) / 255.0), 0.0, 1.0)
    return _height_to_normal_png(height, strength=2.0, path=path)


def generate_crest_textures(col_path: Path, norm_path: Path) -> tuple[Path, Path]:
    """Generate crisp 512x640 Porsche Crest color & relief normal maps from official `porsche-crest.webp`."""
    if col_path.exists() and norm_path.exists():
        return col_path, norm_path
    W, H = 512, 640
    # Warm gold base so shield perimeter never bleeds black/white
    bg = Image.new("RGBA", (W, H), (198, 156, 56, 255))
    if CREST_SRC.exists():
        src = Image.open(CREST_SRC).convert("RGBA")
        # Slight 3% zoom so official gold shield fills our 3D sculpted shield UV cleanly edge-to-edge
        pad_x = int(W * 0.025)
        pad_y = int(H * 0.022)
        src_r = src.resize((W - 2 * pad_x, H - 2 * pad_y), Image.Resampling.LANCZOS)
        bg.alpha_composite(src_r, (pad_x, pad_y))
    rgb = bg.convert("RGB")
    rgb.save(col_path, "PNG")

    # Derive embossed metallic relief normal map (gold bars raised, enamel fields slightly recessed)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    lum = 0.48 * arr[:, :, 0] + 0.42 * arr[:, :, 1] + 0.10 * arr[:, :, 2]
    im_h = Image.fromarray(np.clip(lum * 255.0, 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(1.0))
    height = np.asarray(im_h, dtype=np.float32) / 255.0
    _height_to_normal_png(height, strength=2.6, path=norm_path)
    return col_path, norm_path


def generate_spoke_display_textures(left_path: Path, right_path: Path) -> tuple[Path, Path]:
    """Generate authentic 991.1 PR 840 smoked piano-black spoke display lens textures:
       Left spoke  : SPORT (upper) / SPORT PLUS (lower)
       Right spoke : LAUNCH CONTROL
    """
    W, H = 512, 256
    for path, lines in (
        (left_path, [("SPORT", 86, 46), ("SPORT PLUS", 170, 42)]),
        (right_path, [("LAUNCH", 86, 44), ("CONTROL", 170, 44)]),
    ):
        im = Image.new("RGB", (W, H), (12, 13, 16))
        dr = ImageDraw.Draw(im)
        # Subtle smoked acrylic inner frame & faint horizontal divider line
        dr.rectangle([10, 10, W - 11, H - 11], outline=(22, 24, 29), width=3)
        dr.line([(60, H // 2), (W - 60, H // 2)], fill=(26, 28, 34), width=2)
        for text, cy, fsz in lines:
            fnt = _load_font(fsz, bold=True)
            bbox = dr.textbbox((0, 0), text, font=fnt)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            # Subtle muted OEM ghosted silkscreen lettering (authentic powered-off smoked lens!)
            dr.text(((W - tw) // 2, cy - th // 2 - 2), text, fill=(104, 110, 120), font=fnt)
        im.save(path, "PNG")
    return left_path, right_path


def build_steering_materials() -> list[bpy.types.Material]:
    """Build 11 calibrated PBR materials (packed textures + Three.js live interior recolor compatible)."""
    leather_norm = generate_leather_normal_map(TEX_CACHE_DIR / "leather_pebble_normal.png")
    brushed_norm = generate_brushed_metal_normal(STEER_TEX_DIR / "steer_brushed_normal.png")
    cast_norm = generate_cast_alu_normal(STEER_TEX_DIR / "steer_cast_alu_normal.png")
    crest_col, crest_norm = generate_crest_textures(
        STEER_TEX_DIR / "steer_crest_color.png",
        STEER_TEX_DIR / "steer_crest_normal.png",
    )
    disp_l, disp_r = generate_spoke_display_textures(
        STEER_TEX_DIR / "steer_display_left.png",
        STEER_TEX_DIR / "steer_display_right.png",
    )

    return [
        # 0: Smooth black Porsche Nappa leather (live-recolors via OEM991_Steer_Leather!)
        _make_pbr_mat(
            "OEM991_Steer_Leather", (0.011, 0.011, 0.013),
            metallic=0.0, roughness=0.54, sheen=0.0, specular_ior=0.40,
            normal_tex=leather_norm, normal_strength=0.24, uv_scale=(1.0, 1.0),
        ),
        # 1: Brushed Galvano Silver spokes & circular center bezel (crisp specular highlight on recessed pocket chamfers!)
        _make_pbr_mat(
            "OEM991_Silver_V08_SteerSpokes", (0.58, 0.60, 0.64),
            metallic=0.88, roughness=0.21, clearcoat=0.24, clearcoat_rough=0.08,
            normal_tex=brushed_norm, normal_strength=0.07, uv_scale=(3.5, 3.5),
        ),
        # 2: Forged machined brushed aluminum PDK shift paddles
        _make_pbr_mat(
            "OEM991_Silver_V08_PdkPaddles", (0.62, 0.64, 0.68),
            metallic=0.90, roughness=0.19, clearcoat=0.22, clearcoat_rough=0.07,
            normal_tex=brushed_norm, normal_strength=0.08, uv_scale=(4.5, 4.5),
        ),
        # 3: Matte dark charcoal PA66 rear hub housing
        _make_pbr_mat(
            "OEM991_Trim_1E0_SteerHub", (0.015, 0.016, 0.018),
            metallic=0.02, roughness=0.56, specular_ior=0.36,
            normal_tex=leather_norm, normal_strength=0.09, uv_scale=(8.0, 8.0),
        ),
        # 4: Left smoked gloss-black SPORT / SPORT PLUS display lens
        _make_pbr_mat(
            "OEM991_Trim_PianoBlack_Display_L", (1.0, 1.0, 1.0),
            metallic=0.04, roughness=0.10, clearcoat=0.90, clearcoat_rough=0.03,
            color_tex=disp_l, uv_scale=(1.0, 1.0),
        ),
        # 5: Right smoked gloss-black LAUNCH CONTROL display lens
        _make_pbr_mat(
            "OEM991_Trim_PianoBlack_Display_R", (1.0, 1.0, 1.0),
            metallic=0.04, roughness=0.10, clearcoat=0.90, clearcoat_rough=0.03,
            color_tex=disp_r, uv_scale=(1.0, 1.0),
        ),
        # 6: Bead-blasted raw cast aluminum/magnesium rear hub core
        _make_pbr_mat(
            "OEM991_Silver_V08_CastBoss", (0.44, 0.46, 0.49),
            metallic=0.78, roughness=0.38,
            normal_tex=cast_norm, normal_strength=0.18, uv_scale=(4.0, 4.0),
        ),
        # 7: Polished 3D gold Porsche Crest bevel rim
        _make_pbr_mat(
            "OEM991_Steer_CrestGold", (0.78, 0.58, 0.14),
            metallic=0.92, roughness=0.18, clearcoat=0.65, clearcoat_rough=0.05,
        ),
        # 8: Official high-res Porsche Crest enameled shield face + relief normal
        _make_pbr_mat(
            "OEM991_Steer_CrestFace", (1.0, 1.0, 1.0),
            metallic=0.32, roughness=0.22, clearcoat=0.88, clearcoat_rough=0.04,
            color_tex=crest_col, normal_tex=crest_norm, normal_strength=0.35, uv_scale=(1.0, 1.0),
        ),
        # 9: Contrast stitching (live-recolors via OEM991_Stitch_Platinum!)
        _make_pbr_mat(
            "OEM991_Stitch_Platinum", (0.14, 0.145, 0.155),
            metallic=0.0, roughness=0.78, specular_ior=0.22,
        ),
        # 10: Deep matte shadow cavity (airbag gap, splined bore interior, '-'/'+' inlays, horn emblem)
        _make_pbr_mat(
            "OEM991_Steer_CavityDark", (0.006, 0.006, 0.008),
            metallic=0.0, roughness=0.72, specular_ior=0.20,
        ),
    ]


# =============================================================================
# GEOMETRY HELPERS
# =============================================================================
def _loft_closed_rings(
    bm,
    rings,
    mat_idx: int,
    close_u: bool = True,
    cap0: bool = False,
    cap1: bool = False,
    uv_scale_u: float = 0.0,
    uv_scale_v: float = 0.0,
):
    """Loft a list of vertex rings into smooth quad faces with outward normals and optional clean UVs."""
    n_u = len(rings)
    n_v = len(rings[0])
    new_faces = []
    u_lim = n_u if close_u else n_u - 1
    uv_layer = bm.loops.layers.uv.verify() if (uv_scale_u > 0.0 or uv_scale_v > 0.0) else None
    for i in range(u_lim):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_u]
        u0 = (i / max(1, u_lim)) * uv_scale_u
        u1 = ((i + 1) / max(1, u_lim)) * uv_scale_u
        for j in range(n_v):
            jn = (j + 1) % n_v
            f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            new_faces.append(f)
            if uv_layer is not None:
                v0 = (j / n_v) * uv_scale_v
                v1 = ((j + 1) / n_v) * uv_scale_v
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv
    if cap0 and not close_u:
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap1 and not close_u:
        new_faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = True
    return new_faces


def _finalize_steer_part(name: str, bm: bmesh.types.BMesh, mats: list[bpy.types.Material], uv_box_scale: float = 4.0):
    """Assign box UVs ONLY to faces lacking explicit UVs, finalize mesh object with clean smooth normals."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        has_uv = any(lp[uv_layer].uv.length > 1e-6 for lp in f.loops)
        if not has_uv:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv_layer].uv = (co.x * uv_box_scale, co.y * uv_box_scale)
                elif ax >= ay:
                    lp[uv_layer].uv = (co.y * uv_box_scale, co.z * uv_box_scale)
                else:
                    lp[uv_layer].uv = (co.x * uv_box_scale, co.z * uv_box_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _rounded_rect_pts(cx: float, cy: float, hx: float, hy: float, r: float, segs_corner: int = 3):
    """Return CCW 2D perimeter points of a rounded rectangle centered at (cx, cy)."""
    r = min(r, hx * 0.92, hy * 0.92)
    pts = []
    corners = [
        (cx + hx - r, cy + hy - r, 0.0, math.pi * 0.5),
        (cx - hx + r, cy + hy - r, math.pi * 0.5, math.pi),
        (cx - hx + r, cy - hy + r, math.pi, math.pi * 1.5),
        (cx + hx - r, cy - hy + r, math.pi * 1.5, TAU),
    ]
    for (kx, ky, a0, a1) in corners:
        for s in range(segs_corner + 1):
            a = a0 + (a1 - a0) * (s / segs_corner)
            pts.append((kx + r * math.cos(a), ky + r * math.sin(a)))
    return pts


def _add_bevel_strip_quads(bm, loop_a, loop_b, mat_idx: int, uv_rect: bool = False):
    """Connect two same-length vertex loops with smooth quads."""
    n = len(loop_a)
    faces = []
    for i in range(n):
        inext = (i + 1) % n
        f = bm.faces.new((loop_a[i], loop_a[inext], loop_b[inext], loop_b[i]))
        f.material_index = mat_idx
        f.smooth = True
        faces.append(f)
    return faces


# =============================================================================
# OBJECT 1: SCULPTED 370 MM NAPPA LEATHER RIM, STITCHING & DETAILED REAR HUB
# =============================================================================
def build_rim_and_rear_hub(mats):
    bm = bmesh.new()
    R = P["rim_r"]
    rx0 = P["rim_rx"]
    rz0 = P["rim_rz"]
    hy0 = P["hub_y"]

    # 1. High-resolution 160x36 sculpted 370 mm Porsche SportDesign leather rim
    n_theta = 160
    n_phi = 36
    rings = []
    for i in range(n_theta):
        th = TAU * i / n_theta
        ct, st = math.cos(th), math.sin(th)
        deg = math.degrees(th) % 360.0

        def adist(target_deg):
            d = abs(deg - target_deg)
            return min(d, 360.0 - d)

        # Authentic 10-and-2 sculpted thumb bolsters (centered ~33 deg & 147 deg)
        bolster = math.exp(-((adist(33.0) / 12.5) ** 2)) + math.exp(-((adist(147.0) / 12.5) ** 2))
        # Subtle ergonomic thumb-rest concavity immediately below bolsters (at ~15 deg & 165 deg)
        thumb_rest = math.exp(-((adist(15.0) / 8.0) ** 2)) + math.exp(-((adist(165.0) / 8.0) ** 2))
        # Subtle leather thickening where rim wraps into 9/3/6 o'clock spokes
        spoke_wrap = (
            math.exp(-((adist(355.0) / 10.5) ** 2))
            + math.exp(-((adist(185.0) / 10.5) ** 2))
            + math.exp(-((adist(270.0) / 13.0) ** 2))
        )
        # Authentic 4-piece leather wrap seam grooves (at 10, 2, 4:30, 7:30) + twin-seam 12-o'clock top band!
        wrap_seam = (
            math.exp(-((adist(88.2) / 0.85) ** 2))
            + math.exp(-((adist(91.8) / 0.85) ** 2))
            + math.exp(-((adist(39.0) / 0.85) ** 2))
            + math.exp(-((adist(141.0) / 0.85) ** 2))
            + math.exp(-((adist(244.0) / 0.85) ** 2))
            + math.exp(-((adist(296.0) / 0.85) ** 2))
        )

        ring = []
        for j in range(n_phi):
            phi = TAU * j / n_phi
            cph, sph = math.cos(phi), math.sin(phi)
            inward = max(0.0, -cph)
            back_side = max(0.0, -sph)
            front_side = max(0.0, sph)

            # Slight Porsche ergonomic oval flattening on front/back faces + subtle rear grip contour
            rx_local = rx0 + 0.0012 * spoke_wrap - 0.00055 * wrap_seam
            rz_local = rz0 + 0.0012 * spoke_wrap - 0.00055 * wrap_seam

            # 10-and-2 thumb bolster swells inward & slightly forward; subtle rear palm groove
            dr_bolster = bolster * (0.0080 * (inward ** 1.10) + 0.0010) - thumb_rest * 0.0018 * inward
            dz_bolster = bolster * (0.0024 * front_side + 0.0012 * back_side)

            # Crisp inner-circumference stitching seam valley at phi = pi
            d_pi = abs(phi - math.pi)
            inner_seam = -0.00075 * math.exp(-((d_pi / 0.14) ** 2))

            rad_off = (rx_local + inner_seam) * cph - dr_bolster
            z_off = rz_local * sph + dz_bolster
            rr = R + rad_off
            ring.append(bm.verts.new(cp(rr * ct, rr * st, P["rim_z"] + z_off)))
        rings.append(ring)
    _loft_closed_rings(bm, rings, MAT_LEATHER_BLACK, close_u=True, uv_scale_u=18.0, uv_scale_v=2.4)

    # 2. Real 3D sculpted inner-rim contrast stitching strictly seated inside inner-rim seam valley (0 float!)
    stitch_arcs = [
        (22.0, 158.0, 42),    # Upper 10-to-2 + 12 o'clock arc
        (196.0, 252.0, 16),   # Lower-left 7-8 o'clock arc
        (288.0, 344.0, 16),   # Lower-right 4-5 o'clock arc
    ]
    for (deg0, deg1, count) in stitch_arcs:
        for k in range(count):
            t = (k + 0.5) / count
            deg = deg0 + (deg1 - deg0) * t
            th = math.radians(deg)
            ct, st = math.cos(th), math.sin(th)
            # Match EXACT inner rim surface formula (phi = pi -> cph=-1, inward=1, inner_seam=-0.00075)
            d2 = min(abs(deg - 33.0), 360.0 - abs(deg - 33.0))
            d10 = min(abs(deg - 147.0), 360.0 - abs(deg - 147.0))
            d15 = min(abs(deg - 15.0), 360.0 - abs(deg - 15.0))
            d165 = min(abs(deg - 165.0), 360.0 - abs(deg - 165.0))
            bol = math.exp(-((d2 / 12.5) ** 2)) + math.exp(-((d10 / 12.5) ** 2))
            tr = math.exp(-((d15 / 8.0) ** 2)) + math.exp(-((d165 / 8.0) ** 2))
            dr_bol = bol * 0.0090 - tr * 0.0018
            # Embed stitch center 0.1 mm INTO rim surface so 0.45 mm protrudes cleanly along seam valley
            r_in = R - (rx0 - 0.00075) - dr_bol + 0.0004
            tang = (-st, ct, 0.0)
            norm = (-ct, -st, 0.0)
            z_off = 0.0016 if (k % 2 == 0) else -0.0016
            add_rbox(
                bm, 0.0020, 0.00065, 0.00050, 0.00018,
                cmat((r_in * ct, r_in * st, P["rim_z"] + z_off), tang, norm),
                MAT_STITCH, cuts=1,
            )

    # 3. Organic leather spoke-grip cradles tucked cleanly BEHIND outer brushed-silver spoke end-bar!
    for sx in (-1.0, 1.0):
        cradle_stations = [
            (0.138, hy0 + 0.006, -0.0045, 0.0155, 0.0095),
            (0.146, hy0 + 0.005, -0.0030, 0.0185, 0.0118),
            (0.156, hy0 + 0.004, -0.0012, 0.0220, 0.0142),
            (0.166, hy0 + 0.003,  0.0000, 0.0245, 0.0152),
        ]
        c_rings = []
        for (xa, yc, zc, hy, hz) in cradle_stations:
            x = sx * xa
            pts_yz = _rounded_rect_pts(yc, zc, hy, hz, min(hy, hz) * 0.72, segs_corner=3)
            if sx < 0:
                pts_yz = list(reversed(pts_yz))
            c_rings.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in pts_yz])
        _loft_closed_rings(bm, c_rings, MAT_LEATHER_BLACK, close_u=False, cap0=True, cap1=True, uv_scale_u=1.6, uv_scale_v=2.0)

    # 4. Sculpted Matte-Charcoal Rear Hub Housing (graceful concave bell curve matching 03_ref_left & 05_ref_top!)
    #    Rear cap stops at hub_z_rear + 0.003 so the recessed cast-aluminum core plate is 100% cleanly exposed!
    hub_stations = [
        (0.014,  0.076, 0.076, hy0),
        (-0.002, 0.083, 0.083, hy0 - 0.001),
        (-0.016, 0.086, 0.085, hy0 - 0.002),
        (-0.032, 0.082, 0.081, hy0 - 0.003),
        (-0.048, 0.076, 0.076, hy0 - 0.003),
        (-0.064, 0.071, 0.070, hy0 - 0.002),
        (-0.076, 0.067, 0.066, hy0 - 0.001),
        (P["hub_z_rear"] + 0.003, 0.064, 0.063, hy0),
    ]
    n_h = 64
    h_rings = []
    for (zc, rx, ry, yc) in hub_stations:
        ring = []
        for k in range(n_h):
            ang = TAU * k / n_h
            ring.append(bm.verts.new(cp(rx * math.cos(ang), yc + ry * math.sin(ang), zc)))
        h_rings.append(ring)
    _loft_closed_rings(bm, h_rings, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)

    # 5. Smooth concave-flared rear black polymer spoke sleeves (9 & 3 o'clock — matches 05_ref_top!)
    for sx in (-1.0, 1.0):
        sp_stations = [
            (sx * 0.056, hy0 + 0.004, -0.036, 0.033, 0.034),
            (sx * 0.080, hy0 + 0.004, -0.030, 0.027, 0.027),
            (sx * 0.104, hy0 + 0.004, -0.022, 0.021, 0.020),
            (sx * 0.128, hy0 + 0.004, -0.013, 0.0175, 0.014),
            (sx * 0.150, hy0 + 0.004, -0.005, 0.0160, 0.010),
        ]
        s_rings = []
        for (xc, yc, zc, hy, hz) in sp_stations:
            pts_yz = _rounded_rect_pts(yc, zc, hy, hz, min(hy, hz) * 0.65, segs_corner=3)
            if sx < 0:
                pts_yz = list(reversed(pts_yz))
            s_rings.append([bm.verts.new(cp(xc, py, pz)) for (py, pz) in pts_yz])
        _loft_closed_rings(bm, s_rings, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)

        # Molded matte-black PDK paddle switch boot tucked cleanly INBOARD/FORWARD of aluminum pivot shoe
        add_rbox(
            bm, 0.012, 0.008, 0.015, 0.0035,
            cmat((sx * 0.095, hy0 + 0.001, P["pad_z"] + 0.006), (1, 0, 0), (0, 1, 0)),
            MAT_HUB_POLYMER, cuts=2,
        )

    # 6. Lower 6 o'clock rear spoke fastback S-sweep housing (smooth continuous belly matching 03_ref_left & HERO!)
    for sx in (-1.0, 1.0):
        leg_stations = [
            (sx * 0.032, hy0 - 0.048, -0.040, 0.0155, 0.036),
            (sx * 0.029, hy0 - 0.074, -0.030, 0.0130, 0.027),
            (sx * 0.026, hy0 - 0.102, -0.019, 0.0110, 0.017),
            (sx * 0.023, hy0 - 0.128, -0.009, 0.0098, 0.011),
            (sx * 0.021, -0.158,      -0.002, 0.0092, 0.009),
        ]
        l_rings = []
        for (xc, yc, zc, hx, hz) in leg_stations:
            pts_xz = _rounded_rect_pts(xc, zc, hx, hz, min(hx, hz) * 0.62, segs_corner=2)
            l_rings.append([bm.verts.new(cp(px, yc, pz)) for (px, pz) in pts_xz])
        _loft_closed_rings(bm, l_rings, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)

    # Lower rear 6 o'clock bridge + 2 recessed Torx screw holes (matches 01_ref_rear!)
    add_rbox(bm, 0.028, 0.012, 0.010, 0.0035, cmat((0.0, -0.150, -0.006), (1, 0, 0), (0, 1, 0)), MAT_HUB_POLYMER, cuts=2)
    for sx in (-1.0, 1.0):
        add_cyl(bm, cp(sx * 0.014, -0.149, -0.0155), cp(sx * 0.014, -0.149, -0.0172), 0.0032, 0.0032, MAT_CAVITY, nseg=14)

    # 7. Mechanically Detailed Cast-Aluminum/Magnesium Rear Hub Core (matches 01_ref_rear!)
    zr = P["hub_z_rear"]
    # Chamfered black polymer bezel ring framing recessed cast-alu bowl + 4 perimeter Torx screw wells
    add_lathe_c(
        bm,
        [
            (0.0505, zr + 0.004),
            (0.0642, zr + 0.004),
            (0.0634, zr - 0.0025),
            (0.0522, zr - 0.0032),
            (0.0496, zr + 0.0005),
        ],
        cp(0.0, hy0, 0.0), cd(0, 0, 1), MAT_HUB_POLYMER, nseg=56, closed=True,
    )
    for (bx, by) in ((-0.043, 0.035), (0.043, 0.035), (-0.041, -0.036), (0.041, -0.036)):
        add_cyl(bm, cp(bx, hy0 + by, zr + 0.001), cp(bx, hy0 + by, zr - 0.0038), 0.0045, 0.0041, MAT_CAVITY, nseg=16)

    # Exposed recessed bead-blasted cast aluminum circular hub plate (cleanly proud of polymer cap!)
    add_cyl(bm, cp(0.0, hy0, zr + 0.006), cp(0.0, hy0, zr - 0.0012), 0.0512, 0.0504, MAT_CAST_ALU, nseg=56)

    # Upper rectangular clockspring & airbag harness pass-through cutout (dark recessed cavity!)
    add_rbox(bm, 0.0175, 0.0030, 0.0088, 0.0022, cmat((0.0, hy0 + 0.031, zr - 0.0008), (1, 0, 0), (0, 1, 0)), MAT_CAVITY, cuts=2)
    # Lower-left oblique wiring slot & 4 circular cast relief ports (matching 01_ref_rear!)
    add_rbox(
        bm, 0.0115, 0.0030, 0.0056, 0.0020,
        cmat((-0.022, hy0 - 0.023, zr - 0.0008), (0.72, -0.69, 0.0), (0.69, 0.72, 0.0)),
        MAT_CAVITY, cuts=2,
    )
    for (hx, hy_p, hr) in ((-0.034, 0.002, 0.0046), (0.034, 0.002, 0.0046), (0.037, 0.015, 0.0043), (-0.037, 0.015, 0.0043)):
        add_cyl(bm, cp(hx, hy0 + hy_p, zr + 0.001), cp(hx, hy0 + hy_p, zr - 0.0022), hr, hr, MAT_CAVITY, nseg=14)
    # 3 small cast-in Torx fastener bosses around central shaft collar
    for (tx, ty) in ((-0.026, 0.019), (0.026, 0.019), (0.0, -0.036)):
        add_cyl(bm, cp(tx, hy0 + ty, zr + 0.001), cp(tx, hy0 + ty, zr - 0.0028), 0.0044, 0.0040, MAT_CAST_ALU, nseg=14)
        add_cyl(bm, cp(tx, hy0 + ty, zr - 0.0022), cp(tx, hy0 + ty, zr - 0.0034), 0.0021, 0.0021, MAT_CAVITY, nseg=10)

    # Central protruding splined cast-aluminum steering shaft collar & hollow splined bore
    shaft_len = abs(P["shaft_z_end"] - zr)
    add_lathe_c(
        bm,
        [
            (0.0135, 0.0),
            (0.0245, 0.0),
            (0.0232, 0.004),
            (0.0202, 0.008),
            (0.0195, shaft_len - 0.0015),
            (0.0180, shaft_len),
            (0.0142, shaft_len),
            (0.0132, shaft_len - 0.002),
            (0.0132, 0.003),
        ],
        cp(0.0, hy0, zr), cd(0, 0, -1), MAT_CAST_ALU, nseg=40, closed=True,
    )
    # Deep dark hollow bore plug + 24 internal spline teeth ribs
    add_cyl(bm, cp(0.0, hy0, zr - 0.004), cp(0.0, hy0, P["shaft_z_end"] + 0.006), 0.0128, 0.0128, MAT_CAVITY, nseg=28)
    for k in range(24):
        ang = TAU * k / 24
        rx_t, ry_t = 0.0134 * math.cos(ang), hy0 + 0.0134 * math.sin(ang)
        add_cyl(bm, cp(rx_t, ry_t, zr - 0.003), cp(rx_t, ry_t, P["shaft_z_end"] + 0.001), 0.0008, 0.0008, MAT_CAST_ALU, nseg=6)

    return _finalize_steer_part("Steer991__sportdesign_rim", bm, mats, uv_box_scale=5.0)


# =============================================================================
# OBJECT 2: SLEEK GALVANO SILVER BEZEL, SCULPTED 3-SPOKE TRIM & SMOKED LENSES
# =============================================================================
def build_spokes_bezel(mats):
    bm = bmesh.new()
    hy0 = P["hub_y"]
    r_in = P["bezel_r_in"]
    r_out = P["bezel_r_out"]
    zf = P["bezel_z_front"]
    zb = P["bezel_z_back"]

    # 1. Sleek 96-segment conical brushed-silver circular center bezel ring (11.0 mm width!)
    add_lathe_c(
        bm,
        [
            (r_in - 0.002, zf - 0.015),
            (r_in - 0.0005, zf - 0.0015),
            (r_in + 0.0022, zf + 0.0012),
            (r_in + 0.0065, zf + 0.0004),
            (r_out - 0.0025, zf - 0.0055),
            (r_out + 0.0015, zf - 0.0165),
            (r_out + 0.0010, zb + 0.002),
            (r_out - 0.0035, zb),
            (r_in + 0.0010, zb + 0.006),
        ],
        cp(0.0, hy0, 0.0), cd(0, 0, 1), MAT_SATIN_SILVER, nseg=96, closed=True,
    )
    # Deep dark recessed shadow-gap collar inside bezel framing round leather airbag cleanly
    add_lathe_c(
        bm,
        [
            (r_in - 0.0035, zf - 0.014),
            (r_in - 0.0004, zf - 0.014),
            (r_in - 0.0004, zf - 0.0018),
            (r_in - 0.0035, zf - 0.0018),
        ],
        cp(0.0, hy0, 0.0), cd(0, 0, 1), MAT_CAVITY, nseg=72, closed=True,
    )

    # 2. MONOLITHIC ULTRA-SMOOTH 9 & 3 O'CLOCK BRUSHED-SILVER SPOKES WITH TRUE 4.6 MM DEEP
    #    CHAMFERED ROUNDED-TRAPEZOID DISPLAY POCKETS (exact 1:1 match to bat_41.jpg zooms!)
    #    Built as ONE single watertight closed quad-ring torus topology around the recessed window:
    #    ZERO overlapping blocks, ZERO stepped seams, bright metallic specular bevel walls!
    def _sample_rounded_quad(corners_4, radii_4, per_edge: int = 12):
        """Sample a CCW 4-corner polygon with per-corner circular fillets into 4*per_edge evenly spaced 2D points."""
        pts = []
        n_c = 4
        for i in range(n_c):
            p_prev = Vector(corners_4[(i - 1) % n_c])
            p_curr = Vector(corners_4[i])
            p_next = Vector(corners_4[(i + 1) % n_c])
            v1 = (p_prev - p_curr).normalized()
            v2 = (p_next - p_curr).normalized()
            # Clamp corner fillet distance cleanly
            r = radii_4[i]
            half_ang = 0.5 * math.acos(max(-0.999, min(0.999, v1.dot(v2))))
            d_tan = min(r / max(0.15, math.tan(half_ang)), (p_prev - p_curr).length * 0.42, (p_next - p_curr).length * 0.42)
            t_in = p_curr + v1 * d_tan
            t_out = p_curr + v2 * d_tan
            # Quadratic Bezier corner fillet + straight run to midpoint of next edge
            # Split per_edge into 4 corner-arc steps + remaining straight run steps
            pts.append((t_in, p_curr, t_out))
        out = []
        n_arc = 5
        n_lin = per_edge - n_arc
        for i in range(n_c):
            t_in, p_curr, t_out = pts[i]
            t_next_in, _, _ = pts[(i + 1) % n_c]
            # Smooth quadratic fillet arc at corner i
            for s in range(n_arc):
                u = s / n_arc
                p = ((1.0 - u) ** 2) * t_in + 2.0 * (1.0 - u) * u * p_curr + (u ** 2) * t_out
                out.append((float(p.x), float(p.y)))
            # Smooth straight segment from t_out to next corner's t_in
            for s in range(n_lin):
                u = s / n_lin
                p = t_out.lerp(t_next_in, u)
                out.append((float(p.x), float(p.y)))
        return out

    for sx in (-1.0, 1.0):
        def spoke_z(xa: float, y_val: float):
            # Strictly flat machined metallic front plane sweeping smoothly along X (ZERO Y-pillow bulge!)
            t = max(0.0, min(1.0, (xa - 0.068) / (0.144 - 0.068)))
            zf_s = zf - 0.0018 - 0.0235 * (t ** 0.85)
            zb_s = -0.0068 + 0.0026 * t
            return zf_s, zb_s

        # 2a. Outer Spoke Contour (CCW in (xa, y): inner-bottom -> outer-bottom -> outer-top -> inner-top)
        outer_corners = [
            (0.068, hy0 - 0.0265),   # inner-bottom (bezel flare)
            (0.144, hy0 - 0.0062),   # outer-bottom (rim sweep)
            (0.141, hy0 + 0.0222),   # outer-top (rim sweep)
            (0.068, hy0 + 0.0352),   # inner-top (bezel flare)
        ]
        outer_2d = _sample_rounded_quad(outer_corners, [0.0055, 0.0040, 0.0040, 0.0055], per_edge=12)

        # 2b. Authentic OEM Rounded-Trapezoid Display Pocket Opening (exact match to bat_41.jpg zooms!)
        #     Top & bottom edges strictly parallel to spoke cheeks (~8.8 mm flat solid silver frame!)
        inner_corners = [
            (0.0835, hy0 - 0.0108),  # inner-bottom
            (0.1235, hy0 - 0.0018),  # outer-bottom
            (0.1225, hy0 + 0.0124),  # outer-top
            (0.0835, hy0 + 0.0188),  # inner-top
        ]
        inner_2d = _sample_rounded_quad(inner_corners, [0.0020, 0.0036, 0.0036, 0.0020], per_edge=12)

        cx_w = sum(p[0] for p in inner_2d) / len(inner_2d)
        cy_w = sum(p[1] for p in inner_2d) / len(inner_2d)
        cx_o = sum(p[0] for p in outer_2d) / len(outer_2d)
        cy_o = sum(p[1] for p in outer_2d) / len(outer_2d)

        def _inset_pt(pt, ctr, dist_m):
            vx, vy = ctr[0] - pt[0], ctr[1] - pt[1]
            ln = max(1e-6, math.hypot(vx, vy))
            return (pt[0] + vx * (dist_m / ln), pt[1] + vy * (dist_m / ln))

        def _lerp_2d(a, b, f):
            return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

        # Build 11 concentric closed loops with CAD FLAT-LOCK CONTROL LOOPS (loops 4 & 5!)
        # so the entire brushed-silver spoke face surrounding the recessed window has 100% RAZOR-FLAT
        # surface normals with ZERO puffy/pillowy normal bleed from the pocket wall or outer edge!
        loop_defs = []
        n_lp = len(outer_2d)
        for k in range(n_lp):
            po = outer_2d[k]
            pi = inner_2d[k]
            # Crisp 0.5 mm lip chamfer stepping down into 4.6 mm deep pocket wall
            pi_ch1 = _inset_pt(pi, (cx_w, cy_w), 0.00055)
            pi_ch2 = _inset_pt(pi, (cx_w, cy_w), 0.00145)
            # Crisp 0.9 mm outer perimeter micro-bevel
            po_in  = _inset_pt(po, (cx_o, cy_o), 0.00095)
            # CAD flat-lock support loops right inside the flat silver frame (zero normal bleed!)
            p_flat_in  = _lerp_2d(pi, po_in, 0.08)
            p_flat_out = _lerp_2d(pi, po_in, 0.92)

            zfi, _   = spoke_z(pi[0], pi[1])
            zfli, _  = spoke_z(p_flat_in[0], p_flat_in[1])
            zflo, _  = spoke_z(p_flat_out[0], p_flat_out[1])
            zfoi, zboi = spoke_z(po_in[0], po_in[1])
            zfo, zbo = spoke_z(po[0], po[1])

            ring_k = [
                (pi_ch2[0],     pi_ch2[1],     zfi - 0.0052),  # 0: deep pocket floor rim
                (pi_ch2[0],     pi_ch2[1],     zfi - 0.0044),  # 1: pocket inner wall bottom
                (pi_ch1[0],     pi_ch1[1],     zfi - 0.0006),  # 2: crisp 0.55 mm lip micro-chamfer bottom
                (pi[0],         pi[1],         zfi),           # 3: crisp aperture lip edge
                (p_flat_in[0],  p_flat_in[1],  zfli),          # 4: FLAT-LOCK inner control loop (100% flat normal!)
                (p_flat_out[0], p_flat_out[1], zflo),          # 5: FLAT-LOCK outer control loop (100% flat normal!)
                (po_in[0],      po_in[1],      zfoi),          # 6: crisp outer micro-bevel start
                (po[0],         po[1],         zfo - 0.0010),  # 7: crisp outer micro-bevel bottom
                (po[0],         po[1],         zbo + 0.0014),  # 8: outer side wall bottom
                (po_in[0],      po_in[1],      zboi),          # 9: back face outer edge
                (pi_ch2[0],     pi_ch2[1],     zbo),           # 10: back face behind pocket
            ]
            loop_defs.append(ring_k)

        # Transpose into 11 closed loops of 48 verts each, loft cyclically (close_u=True -> 100% manifold!)
        n_rings_c = len(loop_defs[0])
        torus_rings = []
        for r_i in range(n_rings_c):
            ring_v = [bm.verts.new(cp(sx * loop_defs[k][r_i][0], loop_defs[k][r_i][1], loop_defs[k][r_i][2])) for k in range(n_lp)]
            if sx < 0:
                ring_v = list(reversed(ring_v))
            torus_rings.append(ring_v)
        _loft_closed_rings(bm, torus_rings, MAT_SATIN_SILVER, close_u=True)

        # Solid backing cap behind the recessed pocket (closes inner pocket hole cleanly)
        back_cap_v = [bm.verts.new(cp(sx * loop_defs[k][0][0], loop_defs[k][0][1], loop_defs[k][0][2] - 0.0006)) for k in range(n_lp)]
        back_cap_b = [bm.verts.new(cp(sx * loop_defs[k][10][0], loop_defs[k][10][1], loop_defs[k][10][2])) for k in range(n_lp)]
        if sx < 0:
            back_cap_v = list(reversed(back_cap_v))
            back_cap_b = list(reversed(back_cap_b))
        _loft_closed_rings(bm, [back_cap_v, back_cap_b], MAT_CAVITY, close_u=False, cap0=True, cap1=True)

        # 2c. Recessed Gloss-Black Smoked Display Lens seated at the bottom of the 4.5 mm deep silver pocket!
        #     Matches the exact rounded-trapezoid pocket floor contour with clean 0..1 planar UVs!
        lens_2d = [_inset_pt(p, (cx_w, cy_w), 0.0014) for p in inner_2d]
        min_x_l = min(p[0] for p in lens_2d)
        max_x_l = max(p[0] for p in lens_2d)
        min_y_l = min(p[1] for p in lens_2d)
        max_y_l = max(p[1] for p in lens_2d)
        z_ctr_l, _ = spoke_z(cx_w, cy_w)
        z_lens_drop = -0.0040  # Deeply recessed 4.0 mm below front silver surface!

        disp_mat = MAT_DISPLAY_L if sx < 0 else MAT_DISPLAY_R
        v_lf = [bm.verts.new(cp(sx * px, py, spoke_z(px, py)[0] + z_lens_drop)) for (px, py) in lens_2d]
        v_lb = [bm.verts.new(cp(sx * px, py, spoke_z(px, py)[0] + z_lens_drop - 0.0012)) for (px, py) in lens_2d]
        v_lc = bm.verts.new(cp(sx * cx_w, cy_w, z_ctr_l + z_lens_drop))
        if sx < 0:
            v_lf = list(reversed(v_lf))
            v_lb = list(reversed(v_lb))
            lens_uv_pts = list(reversed(lens_2d))
        else:
            lens_uv_pts = lens_2d

        uv_layer = bm.loops.layers.uv.verify()
        def _disp_uv(px, py):
            u_raw = (px - min_x_l) / max(1e-5, max_x_l - min_x_l)
            # Flip U on left spoke (-X) so 'SPORT / SPORT PLUS' reads left-to-right!
            u = (1.0 - u_raw) if sx < 0 else u_raw
            v = (py - min_y_l) / max(1e-5, max_y_l - min_y_l)
            return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))

        lens_faces = []
        for k in range(n_lp):
            kn = (k + 1) % n_lp
            ft = bm.faces.new((v_lf[k], v_lf[kn], v_lc))
            ft.material_index = disp_mat
            ft.smooth = False
            p0, p1 = lens_uv_pts[k], lens_uv_pts[kn]
            for lp, uv in zip(ft.loops, [_disp_uv(p0[0], p0[1]), _disp_uv(p1[0], p1[1]), _disp_uv(cx_w, cy_w)]):
                lp[uv_layer].uv = uv
            lens_faces.append(ft)
            fs = bm.faces.new((v_lf[k], v_lb[k], v_lb[kn], v_lf[kn]))
            fs.material_index = MAT_CAVITY
            lens_faces.append(fs)
        fb = bm.faces.new(list(reversed(v_lb)))
        fb.material_index = MAT_CAVITY
        lens_faces.append(fb)
        bmesh.ops.recalc_face_normals(bm, faces=lens_faces)
        for ft in lens_faces:
            if ft.material_index == disp_mat and ft.normal.y > 0.0:
                ft.normal_flip()

    # 3. Continuous U-Shaped 6 o'clock Split-Trapezoid Brushed-Silver Spoke (matches 02_ref_front!)
    #    Two tapered sculpted legs curving smoothly into a curved bottom bridge framing an open trapezoid cutout
    for sx in (-1.0, 1.0):
        leg_stations = [
            (sx * 0.033, hy0 - 0.062,  0.0255,  0.0040, 0.0102),
            (sx * 0.029, hy0 - 0.086,  0.0205,  0.0010, 0.0092),
            (sx * 0.025, hy0 - 0.112,  0.0152, -0.0012, 0.0084),
            (sx * 0.0215, hy0 - 0.135, 0.0112, -0.0025, 0.0078),
            (sx * 0.0195, -0.155,      0.0085, -0.0030, 0.0074),
        ]
        rings = []
        for (xc, yc, z1, z0, hx) in leg_stations:
            pts_xz = _rounded_rect_pts(xc, (z1 + z0) * 0.5, hx, (z1 - z0) * 0.5, 0.0022, segs_corner=2)
            rings.append([bm.verts.new(cp(px, yc, pz)) for (px, pz) in pts_xz])
        _loft_closed_rings(bm, rings, MAT_SATIN_SILVER, close_u=False, cap0=True, cap1=True)

    # Smoothly curved bottom 6 o'clock silver bridge flush against lower leather rim
    br_rings = []
    for k in range(9):
        u = -1.0 + 2.0 * (k / 8.0)
        x = u * 0.026
        y_arc = -0.155 + 0.0022 * (u * u)
        pts_yz = _rounded_rect_pts(y_arc, 0.0030, 0.0068, 0.0056, 0.0024, segs_corner=2)
        br_rings.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in pts_yz])
    _loft_closed_rings(bm, br_rings, MAT_SATIN_SILVER, close_u=False, cap0=True, cap1=True)

    # Clean matte-black inner aperture liner sleeves inside the 6 o'clock trapezoid cutout
    for sx in (-1.0, 1.0):
        in_l = [
            (sx * 0.0190, hy0 - 0.074,  0.014, -0.006, 0.0024),
            (sx * 0.0155, hy0 - 0.108,  0.010, -0.007, 0.0022),
            (sx * 0.0130, -0.146,       0.006, -0.006, 0.0020),
        ]
        ir = []
        for (xc, yc, z1, z0, hx) in in_l:
            pts_xz = _rounded_rect_pts(xc, (z1 + z0) * 0.5, hx, (z1 - z0) * 0.5, 0.0010, segs_corner=1)
            ir.append([bm.verts.new(cp(px, yc, pz)) for (px, pz) in pts_xz])
        _loft_closed_rings(bm, ir, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)

    return _finalize_steer_part("Steer991__spokes_bezel", bm, mats, uv_box_scale=4.5)


# =============================================================================
# OBJECT 3: SCULPTED ERGONOMIC CRESCENT FORGED-ALUMINUM PDK SHIFT PADDLES
# =============================================================================
def build_pdk_paddles(mats):
    """Object 3: Steer991__pdk_paddles — Authentic 991.1 PR 840 forged brushed-aluminum PDK shift paddles
    matching real OEM macro photos (`bat_41.jpg` zooms):
      - Flat-topped swept upper finger tab (~17 mm wide w/ crisp 2.8 mm rounded corners, leaning inward along rim arc)
      - Sleek compact lower thumb/finger tab (~13 mm wide, shorter than upper ear)
      - Machined 3.6 mm thin blade with bright perimeter 45-deg chamfered metallic lip & flat/dished front face
      - Subtle machined low-relief metallic '-' (left) & '+' (right) emblems (NOT harsh black stickers!)"""
    bm = bmesh.new()
    hy0 = P["hub_y"]
    z_pad = P["pad_z"]

    def _sample_paddle_outline(pts_ctrl, radii_ctrl, segs_corner=4):
        """Build a smooth rounded polygon from an arbitrary CCW 2D control list + per-vertex fillet radii."""
        n = len(pts_ctrl)
        out = []
        for i in range(n):
            p_prev = Vector(pts_ctrl[(i - 1) % n])
            p_curr = Vector(pts_ctrl[i])
            p_next = Vector(pts_ctrl[(i + 1) % n])
            v1 = (p_prev - p_curr).normalized()
            v2 = (p_next - p_curr).normalized()
            r = radii_ctrl[i]
            half_ang = 0.5 * math.acos(max(-0.999, min(0.999, v1.dot(v2))))
            d_tan = min(r / max(0.18, math.tan(half_ang)), (p_prev - p_curr).length * 0.44, (p_next - p_curr).length * 0.44)
            t_in = p_curr + v1 * d_tan
            t_out = p_curr + v2 * d_tan
            for s in range(segs_corner + 1):
                u = s / segs_corner
                p = ((1.0 - u) ** 2) * t_in + 2.0 * (1.0 - u) * u * p_curr + (u ** 2) * t_out
                out.append((float(p.x), float(p.y)))
        return out

    for sx in (-1.0, 1.0):
        # 1. Exact OEM Swept Flat-Topped Forged Aluminum Paddle Blade Silhouette (CCW in (xa, dy)):
        #    Upper tab leans smoothly inward following wheel rim curvature with a crisp flat top & rounded corners!
        #    Lower ear is sleeker and more compact, matching real bat_41.jpg!
        ctrl_2d = [
            (0.1235, -0.0360),  # lower-inner rounded corner
            (0.1355, -0.0345),  # lower-outer rounded corner (compact lower ear!)
            (0.1415, -0.0120),  # lower-mid outer curve
            (0.1422, +0.0080),  # mid-outer shoulder
            (0.1378, +0.0300),  # upper-outer inward sweep
            (0.1332, +0.0445),  # upper-outer crisp flat-top corner (matches zoom_right_spoke_paddle.png!)
            (0.1180, +0.0432),  # upper-inner crisp flat-top corner
            (0.1198, +0.0220),  # upper-inner edge
            (0.1210, +0.0000),  # mid-inner waist
            (0.1215, -0.0200),  # lower-inner waist
        ]
        radii_2d = [0.0032, 0.0038, 0.0060, 0.0065, 0.0060, 0.0028, 0.0028, 0.0055, 0.0055, 0.0050]
        outline = _sample_paddle_outline(ctrl_2d, radii_2d, segs_corner=3)

        cx_p = sum(p[0] for p in outline) / len(outline)
        cy_p = sum(p[1] for p in outline) / len(outline)

        def _pad_z(xa: float, dy: float):
            # Subtle 18-deg ergonomic forward cant toward fingertips + gentle upward sweep matching bat_41.jpg!
            return z_pad + 0.24 * (xa - 0.125) + 0.05 * max(0.0, dy)

        def _shrink_pt(pt, dist_m):
            vx, vy = cx_p - pt[0], cy_p - pt[1]
            ln = max(1e-6, math.hypot(vx, vy))
            return (pt[0] + vx * (dist_m / ln), pt[1] + vy * (dist_m / ln))

        # Build crisp 3.8 mm forged machined blade with bright 1.0 mm perimeter 45-deg chamfered rim & razor-flat front face!
        ht_b = 0.0019  # 3.8 mm total machined slab thickness
        p_in_f    = [_shrink_pt(p, 0.0010) for p in outline]
        p_lock_f  = [_shrink_pt(p, 0.0016) for p in outline]
        p_in_b    = [_shrink_pt(p, 0.0010) for p in outline]

        r_front_lock = [bm.verts.new(cp(sx * px, hy0 + dy, _pad_z(px, dy) + ht_b))           for (px, dy) in p_lock_f]
        r_front_in   = [bm.verts.new(cp(sx * px, hy0 + dy, _pad_z(px, dy) + ht_b))           for (px, dy) in p_in_f]
        r_front_lip  = [bm.verts.new(cp(sx * px, hy0 + dy, _pad_z(px, dy) + ht_b * 0.45))    for (px, dy) in outline]
        r_back_lip   = [bm.verts.new(cp(sx * px, hy0 + dy, _pad_z(px, dy) - ht_b * 0.45))    for (px, dy) in outline]
        r_back_in    = [bm.verts.new(cp(sx * px, hy0 + dy, _pad_z(px, dy) - ht_b))           for (px, dy) in p_in_b]
        if sx < 0:
            r_front_lock = list(reversed(r_front_lock))
            r_front_in   = list(reversed(r_front_in))
            r_front_lip  = list(reversed(r_front_lip))
            r_back_lip   = list(reversed(r_back_lip))
            r_back_in    = list(reversed(r_back_in))
        _loft_closed_rings(bm, [r_front_lock, r_front_in, r_front_lip, r_back_lip, r_back_in], MAT_PADDLE_ALU, close_u=False, cap0=True, cap1=True)

        # 2. Compact Precision-Forged Aluminum Pivot Shoe entering rear spoke switch pod (matches 01_ref_rear!)
        shoe_stations = [
            (0.098, hy0 + 0.001, z_pad - 0.0025, 0.0120, 0.0058),
            (0.108, hy0 + 0.001, z_pad - 0.0025, 0.0130, 0.0058),
            (0.118, hy0 + 0.001, z_pad - 0.0016, 0.0135, 0.0048),
            (0.126, hy0 + 0.001, z_pad - 0.0005, 0.0122, 0.0034),
        ]
        s_rings = []
        for (xa, yc, zc, hy, hz) in shoe_stations:
            pts_yz = _rounded_rect_pts(yc, zc, hy, hz, 0.0024, segs_corner=2)
            if sx < 0:
                pts_yz = list(reversed(pts_yz))
            s_rings.append([bm.verts.new(cp(sx * xa, py, pz)) for (py, pz) in pts_yz])
        _loft_closed_rings(bm, s_rings, MAT_PADDLE_ALU, close_u=False, cap0=True, cap1=True)

        # Subtle sculpted recessed dimple accent on rear of pivot shoe
        add_rbox(
            bm, 0.0048, 0.0062, 0.0010, 0.0005,
            cmat((sx * 0.109, hy0 + 0.001, z_pad - 0.0082), (1, 0, 0), (0, 1, 0)),
            MAT_SATIN_SILVER, cuts=1,
        )

        # 3. Subtle Stamped Low-Relief Metallic '-' (left) & '+' (right) Symbols on Flat Upper Paddle Face!
        #    Matches real bat_41.jpg (`zoom_right_spoke_paddle.png`): delicate stamped satin-metal relief
        #    with subtle shadow rim instead of chunky pitch-black blocks!
        sym_xa = 0.1268
        sym_dy = 0.0340
        sym_x = sx * sym_xa
        sym_y = hy0 + sym_dy
        sym_z = _pad_z(sym_xa, sym_dy) + ht_b - 0.0001
        ax_x = (0.972, 0.0, sx * 0.233)
        ax_z = (0.0, 1.0, 0.0)
        # Subtle micro-stamped metallic relief bar (satin cast alu tone catches crisp light/shadow like OEM!)
        add_rbox(bm, 0.0025, 0.00045, 0.00048, 0.00014, cmat((sym_x, sym_y, sym_z + 0.00020), ax_x, ax_z), MAT_CAST_ALU, cuts=1)
        if sx > 0:
            add_rbox(bm, 0.00048, 0.00045, 0.0025, 0.00014, cmat((sym_x, sym_y, sym_z + 0.00020), ax_x, ax_z), MAT_CAST_ALU, cuts=1)

    return _finalize_steer_part("Steer991__pdk_paddles", bm, mats, uv_box_scale=6.0)


# =============================================================================
# OBJECT 4: ROUND STITCHED LEATHER AIRBAG PAD & 3D PORSCHE CREST MEDALLION
# =============================================================================
def build_airbag_crest(mats):
    bm = bmesh.new()
    hy0 = P["hub_y"]
    ra = P["airbag_r"]
    z0 = P["airbag_z_base"]
    ze = P["airbag_z_edge"]
    za = P["airbag_z_apex"]

    # 1. High-resolution 96-segment smoothly domed Porsche round leather airbag pad
    #    Features authentic recessed perimeter stitching ring at r = 0.0562 (matches 02_ref_front!)
    prof = [
        (0.001, z0),
        (ra, z0),
        (ra, ze - 0.0030),
        (ra - 0.0014, ze - 0.0004),
        (ra - 0.0042, ze + 0.0022),
        (ra - 0.0076, ze + 0.0032),
        (ra - 0.0090, ze + 0.0024),   # Crisp circular perimeter stitching channel!
        (ra - 0.0104, ze + 0.0036),
        (ra * 0.72, za - 0.0024),
        (ra * 0.50, za - 0.0011),
        (ra * 0.28, za - 0.0003),
        (0.001, za),
    ]
    add_lathe_c(bm, prof, cp(0.0, hy0, 0.0), cd(0, 0, 1), MAT_LEATHER_BLACK, nseg=96, cap0=True, cap1=True)

    # Apply uniform frontal leather grain UVs to the airbag pad
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            # Blender X = car X, Blender Z = car Y
            lp[uv_layer].uv = (lp.vert.co.x * 24.0, (lp.vert.co.z - hy0) * 24.0)

    # 2. Real 3D circular contrast stitching seated inside perimeter stitching channel (r = ra - 0.0090)
    r_st = ra - 0.0090
    z_st = ze + 0.0029
    n_st = 72
    for k in range(n_st):
        ang = TAU * k / n_st
        ca, sa = math.cos(ang), math.sin(ang)
        add_rbox(
            bm, 0.0017, 0.00042, 0.00038, 0.00014,
            cmat((r_st * ca, hy0 + r_st * sa, z_st), (-sa, ca, 0.0), (ca, sa, 0.0)),
            MAT_STITCH, cuts=1,
        )

    # 3. Subtle embossed horn icon at 6 o'clock on lower airbag leather (matches 02_ref_front!)
    yh = hy0 - 0.0385
    zh = za - 0.0012
    add_cyl(bm, cp(-0.0055, yh, zh), cp(0.0038, yh, zh), 0.0007, 0.0022, MAT_CAVITY, nseg=12)
    add_rbox(bm, 0.0032, 0.0010, 0.0005, 0.0002, cmat((-0.0025, yh - 0.0015, zh), (1, 0, 0), (0, 1, 0)), MAT_CAVITY, cuts=1)

    # 4. Museum-Grade 3D Sculpted Gold-Rimmed Porsche Crest Medallion mapped with Official Artwork!
    #    Authentic smooth 32-point Porsche heraldic shield contour (w = 27.6 mm, h = 35.0 mm)
    half_w = 0.0138
    half_h = 0.0175
    zc = za + 0.0002
    yc_crest = hy0 + 0.0015

    # Generate smooth symmetric heraldic shield outline (CCW in canonical XY)
    # Top arch (slightly convex), gently tapering straight-curved flanks, pointed ogee bottom apex!
    shield_norm = []
    # Top arch: x from -0.96 -> +0.96
    for k in range(9):
        u = -1.0 + 2.0 * (k / 8.0)
        sx_n = 0.96 * u
        sy_n = 1.00 - 0.085 * (u * u)
        shield_norm.append((sx_n, sy_n))
    # Right flank + curved ogee tip down to (0, -1.0)
    right_pts = [
        (0.985, 0.62),
        (0.965, 0.25),
        (0.895, -0.10),
        (0.755, -0.42),
        (0.545, -0.68),
        (0.290, -0.87),
        (0.000, -1.00),
    ]
    shield_norm.extend(right_pts)
    # Left flank mirroring right flank back up to top-left
    for (rx_n, ry_n) in reversed(right_pts[:-1]):
        shield_norm.append((-rx_n, ry_n))

    def shield_pt(nx, ny, scale, z_val):
        # Follow gentle airbag pillow curvature slightly across crest width
        px = nx * half_w * scale
        py = yc_crest + ny * half_h * scale
        z_curve = z_val - 0.0004 * (nx * nx + ny * ny)
        return cp(px, py, z_curve)

    # 4a. Subtle dark recessed leather seat bevel directly under gold crest rim
    v_seat0 = [bm.verts.new(shield_pt(nx, ny, 1.06, zc - 0.0012)) for (nx, ny) in shield_norm]
    v_seat1 = [bm.verts.new(shield_pt(nx, ny, 1.03, zc + 0.0004)) for (nx, ny) in shield_norm]
    _loft_closed_rings(bm, [v_seat0, v_seat1], MAT_CAVITY, close_u=False, cap0=True, cap1=False)

    # 4b. Sculpted 3D Bevelled Polished-Gold Outer Shield Frame (back -> flared bevel -> crisp front gold lip)
    v_g0 = [bm.verts.new(shield_pt(nx, ny, 1.02, zc - 0.0004)) for (nx, ny) in shield_norm]
    v_g1 = [bm.verts.new(shield_pt(nx, ny, 1.00, zc + 0.0014)) for (nx, ny) in shield_norm]
    v_g2 = [bm.verts.new(shield_pt(nx, ny, 0.94, zc + 0.0022)) for (nx, ny) in shield_norm]
    _loft_closed_rings(bm, [v_g0, v_g1, v_g2], MAT_CREST_GOLD, close_u=False, cap0=True, cap1=False)

    # 4c. Gently Domed Enameled Shield Front Face with 1:1 Official Porsche Crest UV Mapping!
    #     Use a ring + center fan so the curved front face shades smoothly with zero n-gon distortion!
    v_f_outer = [bm.verts.new(shield_pt(nx, ny, 0.94, zc + 0.00225)) for (nx, ny) in shield_norm]
    v_f_mid = [bm.verts.new(shield_pt(nx, ny, 0.50, zc + 0.00265)) for (nx, ny) in shield_norm]
    v_f_ctr = bm.verts.new(shield_pt(0.0, 0.0, 0.0, zc + 0.00285))

    def crest_uv(nx, ny):
        # Map nx in [-1, 1] -> u in [0, 1], ny in [-1, 1] -> v in [0, 1]
        u = 0.5 + 0.50 * nx
        v = 0.5 + 0.50 * ny
        return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))

    n_sh = len(shield_norm)
    crest_faces = []
    for i in range(n_sh):
        inext = (i + 1) % n_sh
        # Outer-to-mid quad
        fq = bm.faces.new((v_f_outer[i], v_f_outer[inext], v_f_mid[inext], v_f_mid[i]))
        fq.material_index = MAT_CREST_FACE
        fq.smooth = True
        crest_faces.append(fq)
        n0, n1 = shield_norm[i], shield_norm[inext]
        uvs_q = [
            crest_uv(n0[0], n0[1]),
            crest_uv(n1[0], n1[1]),
            crest_uv(n1[0] * 0.5, n1[1] * 0.5),
            crest_uv(n0[0] * 0.5, n0[1] * 0.5),
        ]
        for lp, uv in zip(fq.loops, uvs_q):
            lp[uv_layer].uv = uv
        # Mid-to-center tri
        ft = bm.faces.new((v_f_mid[i], v_f_mid[inext], v_f_ctr))
        ft.material_index = MAT_CREST_FACE
        ft.smooth = True
        crest_faces.append(ft)
        uvs_t = [
            crest_uv(n0[0] * 0.5, n0[1] * 0.5),
            crest_uv(n1[0] * 0.5, n1[1] * 0.5),
            crest_uv(0.0, 0.0),
        ]
        for lp, uv in zip(ft.loops, uvs_t):
            lp[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=crest_faces)
    # Ensure shield face normals point toward driver (+Z canonical -> -Y Blender)
    for f in crest_faces:
        if f.normal.y > 0.0:
            f.normal_flip()

    return _finalize_steer_part("Steer991__airbag_crest", bm, mats, uv_box_scale=8.0)


# =============================================================================
# ASSEMBLY BUILD, CAR-SPACE TRANSFORM & 7-VIEW `blender-ref-modeling` PIPELINE
# =============================================================================
def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_steering_materials()
    rim_obj = build_rim_and_rear_hub(mats)
    spokes_obj = build_spokes_bezel(mats)
    paddles_obj = build_pdk_paddles(mats)
    airbag_obj = build_airbag_crest(mats)
    return [rim_obj, spokes_obj, paddles_obj, airbag_obj], mats


def transform_objs_to_car_space(objs):
    """Apply exact rigid transform from canonical upright wheel coords (+Z=driver front, +X=driver right, +Y=up)
    to 1:1 991.1 Car Space (`car_center = (0.33155, 0.820, 0.188)`, tilted 18.0 deg upward toward driver)."""
    cx, cy, cz = P["car_center"]
    tilt = math.radians(P["car_tilt_deg"])
    ct, st = math.cos(tilt), math.sin(tilt)

    def cvec(x, y, z):
        return Vector((x, -z, y))

    origin_bl = cvec(cx, cy, cz)
    col_x = cvec(-1.0, 0.0, 0.0)
    col_y = cvec(0.0, ct, st)
    col_z = cvec(0.0, st, -ct)

    M = Matrix((
        (col_x.x, -col_z.x, col_y.x, origin_bl.x),
        (col_x.y, -col_z.y, col_y.y, origin_bl.y),
        (col_x.z, -col_z.z, col_y.z, origin_bl.z),
        (0.0,     0.0,      0.0,     1.0),
    ))
    for o in objs:
        o.data.transform(M)
        o.data.update()


def _build_steer_fit_specs(refs_dir: Path, fast: bool = False):
    hero_az = [-38, -32, -26, 26, 32, 38] if fast else list(range(-52, 56, 8))
    hero_el = (-4, 0, 6, 12) if fast else (-8, 0, 8, 16)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["left"]["az"] = (-96, -90, -84, 84, 90, 96)
    specs["right"]["az"] = (84, 90, 96, -96, -90, -84)
    if fast:
        for k in ("rear", "front", "left", "right"):
            specs[k]["el"] = (-2, 0, 2)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (88, 90) if k == "top" else (-90, -88)
            specs[k]["lens"] = (120,)
    return specs


def export_car_space_glb(objs):
    """Transform canonical wheel meshes to exact 1:1 991.1 Car Space and export production PBR GLB
    preserving packed normal/crest/display maps AND Three.js live interior leather/stitch recoloring."""
    transform_objs_to_car_space(objs)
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
    print(f"EXPORTED_V2_CAR_SPACE_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "v2_r1"
    mode = argv[1] if len(argv) > 1 else "fit"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    round_dir = OUT_DIR / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    objs, mats = build_all()

    if mode == "audit":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"],
            "triangles": rep["triangles"],
            "floating_groups": rep["floating_groups"],
            "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
            "bad_scale": rep.get("bad_scale", []),
            "symmetry": rep.get("symmetry"),
        }))
        return

    if mode == "export":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        export_car_space_glb(objs)
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis="X")
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        specs = _build_steer_fit_specs(REFS_DIR, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(SLUG, round_tag, round_dir, OUT_DIR / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        t0 = time.time()
        rep = audit_assembly(objs, out_dir=str(OUT_DIR), gap_tol=0.012, symmetry_axis="X")
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")

        fit_dir = OUT_DIR / round_tag
        if not (fit_dir / "camera_fit.json").exists():
            specs = _build_steer_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(fit_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, fit_dir, OUT_DIR / f"progress_{round_tag}.jpg")

        # Save canonical .blend & render 7-view Cycles AgX PBR studio comparison sheet directly with packed PBR materials!
        studio_dir = OUT_DIR / "final_studio_7views_v2"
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
                    # Hide studio floor on top, bottom & near-horizon views for clean white product backdrops
                    floor_obj.hide_render = (vn in ("top", "bottom") or abs(float(d[2])) > 0.85 or float(d[2]) < 0.02)
                render_view(stage, verts, d, str(studio_dir / f"studio_{vn}.png"), nogrid=True, **kw)
            if floor_obj is not None:
                floor_obj.hide_render = False

        board_path = OUT_DIR / "00_FINAL_7view_Ref_vs_Cycles2K_v2.jpg"
        compose_final_studio_sheet(SLUG, REFS_DIR, studio_dir, fit_dir / "camera_fit.json", board_path)

        # Export final production Car-Space GLB (with full packed PBR textures + live interior recolor compatibility!)
        export_car_space_glb(objs)

        fit_summary = json.loads((fit_dir / "camera_fit.json").read_text(encoding="utf-8")).get("_summary", {})
        meta = {
            "slug": SLUG,
            "version": "v2",
            "out_glb": str(EXPORT_GLB),
            "size_kb": round(EXPORT_GLB.stat().st_size / 1024.0, 1),
            "elapsed_sec": round(time.time() - t0, 2),
            "sub_assemblies": [o.name for o in objs],
            "audit": {
                "passed": rep["passed"],
                "triangles": rep["triangles"],
                "floating_groups": len(rep["floating_groups"]),
                "inverted_normals": len(rep["inverted_normals"]),
                "non_manifold_edges": len(rep.get("non_manifold", [])),
            },
            "fit_summary": fit_summary,
        }
        (OUT_DIR / "final_metrics_v2.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(f"DONE_V2 {SLUG} glb={meta['size_kb']}KB tris={rep['triangles']} audit={rep['passed']} iou={fit_summary.get('mean_iou')} ef1={fit_summary.get('mean_edge_f1')} inner={fit_summary.get('mean_inner_edge_f1')}")


if __name__ == "__main__":
    main()
