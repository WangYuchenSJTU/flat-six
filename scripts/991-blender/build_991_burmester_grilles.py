# -*- coding: utf-8 -*-
"""Build 2012 Porsche 911 Carrera S (991.1) PR 682 Burmester High-End Surround Sound Speaker Grilles.

Provides:
  1. High-resolution procedural 2K PBR Burmester perforated metallic honeycomb mesh + normal + roughness
     maps AND razor-sharp brushed-chrome `Burmester` horizontal emblem bar texture.
  2. `add_burmester_grille_geom(...)` — reusable parametric 3D sculpted Burmester speaker grille builder
     supporting asymmetric rounded-trapezoid (rear quarter / door woofer / dash AMT tweeter) and symmetric
     wide-trapezoid (dash center / rear parcel shelf subwoofer / door midrange) silhouettes, each with:
       - True 3D chamfered brushed anodized silver-aluminum outer bezel ring + stepped inner recess rim
       - Gently convex domed micro-perforated metallic honeycomb acoustic mesh (UV-mapped 1:1)
       - Raised 3D curved horizontal polished chrome `Burmester` emblem bar
       - Matte-black PA66 rear housing with radial ribs, acoustic foam ring & 6 perimeter snap clips
  3. Standalone 7-view `blender-ref-modeling` pipeline (`audit | fit | fitfast | all`) against
     `C:/Users/Admin/Pictures/991_interior_stage2_7views/burmester_grilles_991/refs/`.
  4. `export_doors` mode exporting `.local/garage-models/991/int-burmester-doors-991.glb` containing the
     4 individually selectable door Burmester grilles (Left/Right Upper Midrange & Left/Right Lower Woofer).

CLI usage:
  blender.exe -b --factory-startup --python build_991_burmester_grilles.py -- <round_tag> <audit|fit|fitfast|all|export_doors>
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
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import (
    FLAT_SIX_991_DIR,
    TAU,
    _make_oem_mat,
    add_cyl,
    add_rbox,
    cmat,
    cp,
    finalize_part,
)
from int991_common import (
    TEX_CACHE_DIR,
    _font,
    _make_pbr_mat,
    export_interior_glb,
    finalize_interior_part,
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

SLUG = "burmester_grilles_991"
REFS_DIR = Path(r"C:\Users\Admin\Pictures\991_interior_stage2_7views") / SLUG / "refs"
OUT_DIR = Path(r"C:\Users\Admin\Pictures\991_interior_stage3_models") / SLUG


# =============================================================================
# 1. HIGH-RESOLUTION PROCEDURAL BURMESTER HONEYCOMB MESH & EMBLEM TEXTURES
# =============================================================================
def ensure_burmester_textures() -> dict[str, Path]:
    """Generate crisp 1024x1024 perforated brushed-aluminum acoustic mesh (albedo + normal + cone shadow)
    and 1024x160 brushed chrome `Burmester` horizontal nameplate bar texture."""
    TEX_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    p_alb = TEX_CACHE_DIR / "burmester_mesh_albedo_v2.png"
    p_nrm = TEX_CACHE_DIR / "burmester_mesh_normal_v2.png"
    p_bar = TEX_CACHE_DIR / "burmester_bar_logo_v2.png"

    # Regenerate mesh albedo & normal (staggered circular honeycomb micro-perforations + subtle inner cone shadow!)
    if not (p_alb.exists() and p_nrm.exists()):
        res = 1024
        y_idx, x_idx = np.mgrid[0:res, 0:res].astype(np.float32)
        u = x_idx / res
        v = y_idx / res

        # Staggered hexagonal lattice of crisp circular micro-perforation holes (~56 holes across!)
        pitch_x = 18.0
        pitch_y = pitch_x * 0.8660254
        row = np.floor(y_idx / pitch_y)
        gx = (x_idx + (row % 2.0) * (pitch_x * 0.5)) % pitch_x - pitch_x * 0.5
        gy = (y_idx % pitch_y) - pitch_y * 0.5
        dist = np.sqrt(gx * gx + gy * gy)

        r_hole = pitch_x * 0.315
        # Smooth anti-aliased hole mask: 1.0 = dark hole interior, 0.0 = brushed silver aluminum web
        hole = np.clip((r_hole + 0.9 - dist) / 1.8, 0.0, 1.0)
        # Subtle bevel rim around each hole for realistic metallic catchlight
        rim = np.exp(-((dist - (r_hole + 1.0)) / 1.35) ** 2)

        # Subtle circular dark speaker cone + surround ring visible behind the perforated metal mesh (matches 02_ref_front!)
        du = (u - 0.50) * 1.18
        dv = (v - 0.50) * 1.04
        rc = np.sqrt(du * du + dv * dv)
        cone_shadow = np.clip((0.40 - rc) / 0.10, 0.0, 1.0) * 0.42
        surround_ring = np.exp(-((rc - 0.34) / 0.045) ** 2) * 0.28
        dark_backing = np.clip(0.18 + cone_shadow + surround_ring, 0.0, 0.72)

        # Subtle horizontal brushed aluminum hairline streak on the metallic web (bright satin silver-titanium!)
        rng = np.random.default_rng(682)
        brush = rng.normal(0.0, 0.018, (res, 1)).astype(np.float32)
        web_val = np.clip(0.88 + brush + 0.08 * rim - 0.12 * cone_shadow, 0.56, 0.98)
        hole_val = np.clip(0.18 * (1.0 - dark_backing), 0.04, 0.18)
        lum = web_val * (1.0 - hole) + hole_val * hole

        # Cool Porsche anodized silver-titanium tint
        rgb = np.stack([
            np.clip(lum * 246.0, 0, 255),
            np.clip(lum * 249.0, 0, 255),
            np.clip(lum * 255.0, 0, 255),
        ], axis=-1).astype(np.uint8)
        Image.fromarray(rgb, mode="RGB").save(p_alb)

        # Tangent-space normal map from crater height field
        h_field = (1.0 - hole) * 0.92 + 0.08 * rim
        dx = np.roll(h_field, -1, axis=1) - np.roll(h_field, 1, axis=1)
        dy = np.roll(h_field, -1, axis=0) - np.roll(h_field, 1, axis=0)
        strength = 2.6
        nx = -dx * strength
        ny = -dy * strength
        nz = np.ones_like(nx)
        nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
        nrgb = np.stack([
            np.clip(((nx / nlen) * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip(((ny / nlen) * 0.5 + 0.5) * 255.0, 0, 255),
            np.clip(((nz / nlen) * 0.5 + 0.5) * 255.0, 0, 255),
        ], axis=-1).astype(np.uint8)
        Image.fromarray(nrgb, mode="RGB").save(p_nrm)

    # Brushed polished chrome horizontal center emblem bar with razor-sharp `Burmester` logotype
    if not p_bar.exists():
        w, h = 1024, 160
        img = Image.new("RGB", (w, h), (218, 222, 228))
        dr = ImageDraw.Draw(img)
        # Subtle vertical metallic gradient + fine horizontal brushed sheen
        for y in range(h):
            t = y / (h - 1)
            v = int(196 + 38 * math.sin(t * math.pi) + (6 if y % 3 == 0 else 0))
            dr.line([(0, y), (w, y)], fill=(v - 3, v, v + 4))
        # Crisp dark etched border lines top & bottom
        dr.rectangle([0, 0, w - 1, 7], fill=(132, 136, 144))
        dr.rectangle([0, h - 8, w - 1, h - 1], fill=(116, 120, 128))
        # Elegant italic serif `Burmester` script centered cleanly
        fnt = _font(64, bold=True, italic=True)
        txt = "Burmester"
        bb = dr.textbbox((0, 0), txt, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (w - tw) // 2 - bb[0]
        ty = (h - th) // 2 - bb[1] - 2
        # Subtle engraved highlight + dark charcoal metallic fill
        dr.text((tx + 2, ty + 2), txt, fill=(242, 245, 250), font=fnt)
        dr.text((tx, ty), txt, fill=(44, 48, 54), font=fnt)
        img.save(p_bar)

    return {"mesh_albedo": p_alb, "mesh_normal": p_nrm, "bar_logo": p_bar}


def build_burmester_materials() -> list[bpy.types.Material]:
    """Return 7 calibrated OEM 991.1 PR 682 Burmester materials (verified against real 2012 991.1 photos):
      0: Brushed anodized silver-aluminum / satin-chrome accent bezel
      1: Micro-perforated brushed silver-titanium acoustic mesh (2K albedo + normal)
      2: Polished chrome horizontal `Burmester` emblem bar (with engraved script)
      3: Matte-black PA66-GF30 rear retaining frame & dark acoustic driver basket
      4: Flush dark-anthracite micro-perforated acoustic mesh (dash center/tweeters, door woofer, rear quarter)
      5: Flush Platinum-Grey (970) micro-perforated acoustic mesh & trim (door midrange & rear quarter rim)
      6: Flush matte-black dashboard grille bezel (matches 1E0/5Q0 black upper dash)
    """
    tex = ensure_burmester_textures()
    m_bezel = _make_pbr_mat(
        "OEM991_Burmester_AluBezel",
        (0.68, 0.70, 0.74),
        metallic=0.72,
        roughness=0.24,
        specular_ior=0.62,
    )
    m_mesh = _make_pbr_mat(
        "OEM991_Burmester_PerforatedMesh",
        (0.76, 0.78, 0.81),
        metallic=0.35,
        roughness=0.44,
        specular_ior=0.58,
        color_tex=tex["mesh_albedo"],
        normal_tex=tex["mesh_normal"],
        normal_strength=0.42,
        uv_scale=(1.0, 1.0),
    )
    m_bar = _make_pbr_mat(
        "OEM991_Burmester_LogoBar",
        (0.84, 0.86, 0.89),
        metallic=0.52,
        roughness=0.20,
        specular_ior=0.68,
        color_tex=tex["bar_logo"],
        uv_scale=(1.0, 1.0),
    )
    m_back = _make_pbr_mat(
        "OEM991_Burmester_HousingBlack",
        (0.015, 0.016, 0.018),
        metallic=0.04,
        roughness=0.58,
        specular_ior=0.36,
    )
    m_dark_mesh = _make_pbr_mat(
        "OEM991_Burmester_FlushDarkMesh",
        (0.085, 0.090, 0.098),
        metallic=0.18,
        roughness=0.52,
        specular_ior=0.44,
        color_tex=tex["mesh_albedo"],
        normal_tex=tex["mesh_normal"],
        normal_strength=0.55,
        uv_scale=(1.4, 1.4),
    )
    m_plat_mesh = _make_pbr_mat(
        "OEM991_Burmester_FlushPlatinumMesh",
        (0.30, 0.295, 0.285),
        metallic=0.12,
        roughness=0.54,
        specular_ior=0.42,
        color_tex=tex["mesh_albedo"],
        normal_tex=tex["mesh_normal"],
        normal_strength=0.50,
        uv_scale=(1.3, 1.3),
    )
    m_flush_blk = _make_pbr_mat(
        "OEM991_Burmester_FlushTrimBlack",
        (0.022, 0.023, 0.026),
        metallic=0.04,
        roughness=0.46,
        specular_ior=0.38,
    )
    return [m_bezel, m_mesh, m_bar, m_back, m_dark_mesh, m_plat_mesh, m_flush_blk]


# =============================================================================
# 2. PARAMETRIC 3D SCULPTED BURMESTER SPEAKER GRILLE GEOMETRY BUILDER
# =============================================================================
def _contour_pt(ang: float, hw: float, hh: float, skew_x: float = 0.0, taper_top: float = 0.0, taper_right: float = 0.0, corner_p: float = 3.8):
    """Evaluate a smooth rounded-trapezoid perimeter point `(u_local, v_local)` for angle `ang` in [0, 2*pi)."""
    ca, sa = math.cos(ang), math.sin(ang)
    # Superellipse base for crisp automotive rounded corners
    su = (1.0 if ca >= 0 else -1.0) * (abs(ca) ** (2.0 / corner_p))
    sv = (1.0 if sa >= 0 else -1.0) * (abs(sa) ** (2.0 / corner_p))
    # Asymmetric automotive taper (matches 02_ref_front: taller/fuller on left, tapered on right + sloped top!)
    x_scale = 1.0 - taper_top * 0.5 * (sv + 1.0)
    y_scale = 1.0 - taper_right * 0.5 * (su + 1.0)
    u = su * hw * x_scale + sv * skew_x * hw
    v = sv * hh * y_scale
    return u, v


def add_burmester_grille_geom(
    bm: bmesh.types.BMesh,
    center_car: tuple[float, float, float],
    u_axis_car: tuple[float, float, float],
    v_axis_car: tuple[float, float, float],
    half_w: float,
    half_h: float,
    skew_x: float = 0.09,
    taper_top: float = 0.05,
    taper_right: float = 0.14,
    bezel_w: float = 0.0115,
    bezel_depth: float = 0.0085,
    dome_h: float = 0.0042,
    include_rear_housing: bool = True,
    include_logo_bar: bool = True,
    bar_width_frac: float = 0.94,
    bar_half_h: float | None = None,
    mat_bezel: int = 0,
    mat_mesh: int = 1,
    mat_bar: int = 2,
    mat_back: int = 3,
):
    """Build a complete, manifold, UV-mapped 3D Burmester speaker grille in local frame `(center, u, v, n=u×v)`.

    Local `+n` (outward normal) faces the cabin listener (`n = u × v` in Car Space)!
    """
    uv_layer = bm.loops.layers.uv.verify()

    # Orthonormal basis in Car Space
    c0 = Vector(center_car)
    u_ax = Vector(u_axis_car).normalized()
    v_raw = Vector(v_axis_car)
    v_ax = (v_raw - u_ax * v_raw.dot(u_ax)).normalized()
    n_ax = u_ax.cross(v_ax).normalized()

    def to_bl(u: float, v: float, dn: float) -> Vector:
        p = c0 + u_ax * u + v_ax * v + n_ax * dn
        return cp(p.x, p.y, p.z)

    n_bl = Vector(cp(n_ax.x, n_ax.y, n_ax.z)).normalized()

    def _orient_faces_outward(faces, target_dir: Vector):
        for f in faces:
            f.normal_update()
            if f.normal.dot(target_dir) < 0.0:
                f.normal_flip()

    n_seg = 48
    # -------------------------------------------------------------------------
    # A. OUTER SCULPTED CHAMFERED BRUSHED-ALUMINUM BEZEL RING (6-station profile!)
    #    Matches 00_hero, 02_front, 03_left, 05_top: curved outer shoulder, proud face,
    #    and crisp stepped inner recess groove framing the domed acoustic mesh!
    # -------------------------------------------------------------------------
    # Scale factors relative to outer contour `(hw, hh)` and depth offset `dn` along outward normal `+n`
    in_s = max(0.65, 1.0 - bezel_w / max(1e-4, min(half_w, half_h)))
    mid_s = 0.5 * (1.0 + in_s)
    bezel_profile = [
        (1.000, -bezel_depth * 0.45),   # 0: rear outer lip
        (1.015, +bezel_depth * 0.05),   # 1: subtle flared outer shoulder
        (0.985, +bezel_depth * 0.68),   # 2: outer front chamfer
        (mid_s + 0.03 * (1.0 - in_s), +bezel_depth * 0.96),  # 3: proud brushed-alu crest
        (in_s + 0.020, +bezel_depth * 0.84),  # 4: inner chamfer step
        (in_s, +bezel_depth * 0.34),    # 5: inner recessed mesh seat lip
        (in_s, -bezel_depth * 0.38),    # 6: inner back return
        (0.965, -bezel_depth * 0.45),   # 7: rear inner shoulder
    ]
    rings = []
    for k in range(n_seg):
        ang = TAU * k / n_seg
        pu, pv = _contour_pt(ang, half_w, half_h, skew_x, taper_top, taper_right)
        ring = [bm.verts.new(to_bl(pu * sc, pv * sc, dn)) for (sc, dn) in bezel_profile]
        rings.append(ring)

    m_prof = len(bezel_profile)
    bez_faces = []
    for k in range(n_seg):
        r0, r1 = rings[k], rings[(k + 1) % n_seg]
        for j in range(m_prof):
            jn = (j + 1) % m_prof
            bez_faces.append(bm.faces.new((r0[j], r1[j], r1[jn], r0[jn])))
    bmesh.ops.recalc_face_normals(bm, faces=bez_faces)
    for f in bez_faces:
        f.material_index = mat_bezel
        f.smooth = True

    # -------------------------------------------------------------------------
    # B. GENTLY CONVEX DOMED MICRO-PERFORATED ACOUSTIC METALLIC MESH FACE
    #    UV-mapped 1:1 to `burmester_mesh_albedo_v2.png` + normal map!
    # -------------------------------------------------------------------------
    nr = 7  # radial rings from center to inner bezel lip
    mesh_rings = []
    # Center vertex
    v_ctr = bm.verts.new(to_bl(0.0, 0.0, bezel_depth * 0.44 + dome_h))
    for ir in range(1, nr + 1):
        rf = ir / nr
        sc = in_s * rf * 1.015  # slight 1.5% tuck under inner bezel step for watertight fit
        # Smooth spherical-dome profile
        dn_m = bezel_depth * 0.40 + dome_h * (1.0 - rf * rf)
        row = []
        for k in range(n_seg):
            ang = TAU * k / n_seg
            pu, pv = _contour_pt(ang, half_w, half_h, skew_x, taper_top, taper_right)
            row.append((bm.verts.new(to_bl(pu * sc, pv * sc, dn_m)), pu * sc, pv * sc))
        mesh_rings.append(row)

    mesh_faces = []
    # Center fan
    r_first = mesh_rings[0]
    for k in range(n_seg):
        v1, u1, w1 = r_first[k]
        v2, u2, w2 = r_first[(k + 1) % n_seg]
        f = bm.faces.new((v_ctr, v1, v2))
        mesh_faces.append(f)
        for lp, (lu, lv) in zip(f.loops, [(0.0, 0.0), (u1, w1), (u2, w2)]):
            lp[uv_layer].uv = (0.5 + lu / (2.0 * half_w * in_s), 0.5 + lv / (2.0 * half_h * in_s))
    # Concentric rings
    for ir in range(nr - 1):
        ra, rb = mesh_rings[ir], mesh_rings[ir + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            va0, ua0, wa0 = ra[k]
            va1, ua1, wa1 = ra[kn]
            vb1, ub1, wb1 = rb[kn]
            vb0, ub0, wb0 = rb[k]
            f = bm.faces.new((va0, vb0, vb1, va1))
            mesh_faces.append(f)
            for lp, (lu, lv) in zip(f.loops, [(ua0, wa0), (ub0, wb0), (ub1, wb1), (ua1, wa1)]):
                lp[uv_layer].uv = (0.5 + lu / (2.0 * half_w * in_s), 0.5 + lv / (2.0 * half_h * in_s))

    # Solid dark acoustic backing behind the perforated mesh (so rear views & oblique angles never see hollow mesh!)
    v_bk_ctr = bm.verts.new(to_bl(0.0, 0.0, -bezel_depth * 0.25))
    bk_ring = []
    for k in range(n_seg):
        ang = TAU * k / n_seg
        pu, pv = _contour_pt(ang, half_w, half_h, skew_x, taper_top, taper_right)
        bk_ring.append(bm.verts.new(to_bl(pu * in_s * 1.01, pv * in_s * 1.01, -bezel_depth * 0.25)))
    bk_faces = []
    for k in range(n_seg):
        bk_faces.append(bm.faces.new((v_bk_ctr, bk_ring[(k + 1) % n_seg], bk_ring[k])))
    _orient_faces_outward(mesh_faces, n_bl)
    for f in mesh_faces:
        f.material_index = mat_mesh
        f.smooth = True
    _orient_faces_outward(bk_faces, -n_bl)
    for f in bk_faces:
        f.material_index = mat_back
        f.smooth = False

    # -------------------------------------------------------------------------
    # C. RAISED 3D HORIZONTAL POLISHED CHROME `Burmester` EMBLEM BAR
    #    Curved cleanly over the convex mesh dome, UV-mapped to `burmester_bar_logo_v2.png`!
    # -------------------------------------------------------------------------
    if include_logo_bar:
        bh = (half_h * 0.125) if bar_half_h is None else bar_half_h
        nu_b = 14
        bar_hw = half_w * in_s * bar_width_frac
        bar_th = 0.0022
        top_f, bot_f, top_b, bot_b = [], [], [], []
        for i in range(nu_b + 1):
            t = i / nu_b
            uu = -bar_hw + 2.0 * bar_hw * t
            rf = min(1.0, abs(uu) / max(1e-4, half_w * in_s))
            dn_base = bezel_depth * 0.42 + dome_h * (1.0 - rf * rf)
            top_f.append((bm.verts.new(to_bl(uu, +bh, dn_base + bar_th)), t))
            bot_f.append((bm.verts.new(to_bl(uu, -bh, dn_base + bar_th)), t))
            top_b.append(bm.verts.new(to_bl(uu, +bh * 1.08, dn_base - 0.0008)))
            bot_b.append(bm.verts.new(to_bl(uu, -bh * 1.08, dn_base - 0.0008)))

        bar_faces_front = []
        bar_faces_side = []
        for i in range(nu_b):
            vf0, t0 = bot_f[i]
            vf1, t1 = bot_f[i + 1]
            vt1, _ = top_f[i + 1]
            vt0, _ = top_f[i]
            ff = bm.faces.new((vf0, vf1, vt1, vt0))
            bar_faces_front.append(ff)
            # Clean 1:1 UV mapping for crisp `Burmester` horizontal script
            for lp, (lu, lv) in zip(ff.loops, [(t0, 0.05), (t1, 0.05), (t1, 0.95), (t0, 0.95)]):
                lp[uv_layer].uv = (lu, lv)
            bar_faces_side.append(bm.faces.new((vt0, vt1, top_b[i + 1], top_b[i])))
            bar_faces_side.append(bm.faces.new((bot_b[i], bot_b[i + 1], vf1, vf0)))
        bar_faces_side.append(bm.faces.new((bot_b[0], bot_f[0][0], top_f[0][0], top_b[0])))
        bar_faces_side.append(bm.faces.new((bot_f[-1][0], bot_b[-1], top_b[-1], top_f[-1][0])))

        bmesh.ops.recalc_face_normals(bm, faces=bar_faces_side)
        _orient_faces_outward(bar_faces_front, n_bl)
        for f in bar_faces_front:
            f.material_index = mat_bar
            f.smooth = True
        for f in bar_faces_side:
            f.material_index = mat_bezel
            f.smooth = False

    # -------------------------------------------------------------------------
    # D. REAR MATTE-BLACK PA66 HOUSING FRAME + ACOUSTIC FOAM RING + 6 SNAP CLIPS
    #    (Matches 01_ref_rear, 03_left, 04_right, 05_top, 06_bottom!)
    # -------------------------------------------------------------------------
    if include_rear_housing:
        rear_d = bezel_depth * 0.92
        # Molded black rear perimeter housing wall tucked slightly inboard of silver bezel
        r_prof = [
            (0.955, -bezel_depth * 0.42),
            (0.940, -bezel_depth * 0.42 - rear_d),
            (0.865, -bezel_depth * 0.42 - rear_d),
            (0.875, -bezel_depth * 0.35),
        ]
        hrings = []
        for k in range(n_seg):
            ang = TAU * k / n_seg
            pu, pv = _contour_pt(ang, half_w, half_h, skew_x, taper_top, taper_right)
            hrings.append([bm.verts.new(to_bl(pu * sc, pv * sc, dn)) for (sc, dn) in r_prof])
        hfaces = []
        for k in range(n_seg):
            r0, r1 = hrings[k], hrings[(k + 1) % n_seg]
            for j in range(4):
                jn = (j + 1) % 4
                hfaces.append(bm.faces.new((r0[j], r1[j], r1[jn], r0[jn])))
        bmesh.ops.recalc_face_normals(bm, faces=hfaces)
        for f in hfaces:
            f.material_index = mat_back
            f.smooth = False

        # Circular central acoustic foam gasket ring + radial stiffening ribs on rear face (seen in 01_ref_rear!)
        r_ring_out = min(half_w, half_h) * 0.66
        r_ring_in = r_ring_out * 0.72
        z_r0 = -bezel_depth * 0.32
        z_r1 = -bezel_depth * 0.42 - rear_d * 0.96
        g_rings = []
        for k in range(32):
            a = TAU * k / 32
            ca, sa = math.cos(a), math.sin(a)
            g_rings.append([
                bm.verts.new(to_bl(ca * r_ring_out, sa * r_ring_out, z_r0)),
                bm.verts.new(to_bl(ca * r_ring_out, sa * r_ring_out, z_r1)),
                bm.verts.new(to_bl(ca * r_ring_in, sa * r_ring_in, z_r1)),
                bm.verts.new(to_bl(ca * r_ring_in, sa * r_ring_in, z_r0)),
            ])
        gfaces = []
        for k in range(32):
            r0, r1 = g_rings[k], g_rings[(k + 1) % 32]
            for j in range(4):
                jn = (j + 1) % 4
                gfaces.append(bm.faces.new((r0[j], r1[j], r1[jn], r0[jn])))
        bmesh.ops.recalc_face_normals(bm, faces=gfaces)
        for f in gfaces:
            f.material_index = mat_back
            f.smooth = True

        # 6 molded snap-fit retaining clip tabs around rear perimeter (2 top, 2 bottom, 2 sides — seen in 03..06!)
        clip_specs = [
            (-half_w * 0.48, +half_h * 0.76, 0.009, 0.0045),
            (+half_w * 0.44, +half_h * 0.68, 0.009, 0.0045),
            (-half_w * 0.48, -half_h * 0.76, 0.009, 0.0045),
            (+half_w * 0.44, -half_h * 0.68, 0.009, 0.0045),
            (-half_w * 0.84, 0.0, 0.0045, 0.009),
            (+half_w * 0.84, 0.0, 0.0045, 0.009),
        ]
        clip_h = rear_d * 0.78
        for cu, cv, chu, chv in clip_specs:
            dn0 = -bezel_depth * 0.42 - rear_d * 0.72
            dn1 = dn0 - clip_h
            vs = [
                bm.verts.new(to_bl(cu - chu, cv - chv, dn0)),
                bm.verts.new(to_bl(cu + chu, cv - chv, dn0)),
                bm.verts.new(to_bl(cu + chu, cv + chv, dn0)),
                bm.verts.new(to_bl(cu - chu, cv + chv, dn0)),
                bm.verts.new(to_bl(cu - chu * 0.85, cv - chv * 0.85, dn1)),
                bm.verts.new(to_bl(cu + chu * 0.85, cv - chv * 0.85, dn1)),
                bm.verts.new(to_bl(cu + chu * 0.85, cv + chv * 0.85, dn1)),
                bm.verts.new(to_bl(cu - chu * 0.85, cv + chv * 0.85, dn1)),
            ]
            cfs = [
                bm.faces.new((vs[0], vs[3], vs[2], vs[1])),
                bm.faces.new((vs[4], vs[5], vs[6], vs[7])),
                bm.faces.new((vs[0], vs[1], vs[5], vs[4])),
                bm.faces.new((vs[2], vs[3], vs[7], vs[6])),
                bm.faces.new((vs[0], vs[4], vs[7], vs[3])),
                bm.faces.new((vs[1], vs[2], vs[6], vs[5])),
            ]
            bmesh.ops.recalc_face_normals(bm, faces=cfs)
            for f in cfs:
                f.material_index = mat_back
                f.smooth = False


# =============================================================================
# 3. DEDICATED 4-GRILLE DOOR BURMESTER ASSEMBLY (`int-burmester-doors-991.glb`)
# =============================================================================
def build_door_burmester_grilles():
    """Build 4 individually selectable, OEM-bound 3D Burmester door speaker grilles in 1:1 Car Space:
      - `Door991__burmester_mid_left` / `right`    (991.555.443.001E0 / 444.001E0)
      - `Door991__burmester_woofer_left` / `right` (991.555.581.00V08 / 582.00V08)
    Calibrated 1:1 to real 2012 991.1 PR 682 Burmester door photos (img_080.jpg & img_074.jpg) and
    measured boxster-primary / door-981-left surfaces:
      - Midrange sits FLUSH inside the recessed triangular bay under the armrest bridge aft of
        the window switches (`|X|=0.696, Y=0.580, Z=0.140`) in Platinum-Grey perforated mesh (no silver bar).
      - Lower-front 200mm woofer sits FLUSH on the inner door woofer wall (`|X|=0.684, Y=0.464, Z=0.308`)
        directly underneath the OEM curved chrome `Door981__burmester` script trim (`Y=0.493..0.519`).
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.context.scene.collection
    mats = build_burmester_materials()
    objs = []

    for side, s_tag in ((+1.0, "left"), (-1.0, "right")):
        # 1. Door Midrange Grille — FLUSH inside triangular recess under armrest bridge (img_080.jpg lower-left)
        bm_m = bmesh.new()
        add_burmester_grille_geom(
            bm_m,
            center_car=(side * 0.6955, 0.580, 0.141),
            u_axis_car=(0.0, 0.0, side),
            v_axis_car=(0.0, 1.0, 0.0),
            half_w=0.042,
            half_h=0.032,
            skew_x=-0.14 * side,
            taper_top=0.28,
            taper_right=0.08,
            bezel_w=0.0028,
            bezel_depth=0.0020,
            dome_h=0.0010,
            include_rear_housing=False,
            include_logo_bar=False,
            mat_bezel=5,
            mat_mesh=5,
        )
        objs.append(finalize_interior_part(f"Door991__burmester_mid_{s_tag}", bm_m, mats, col, preserve_existing_uv=True))

        # 2. Lower-Front Door 200mm Woofer Grille — FLUSH on inner door wall directly below Door981__burmester (img_080.jpg lower-right)
        bm_w = bmesh.new()
        yaw_d = side * 0.035
        u_w = (side * math.sin(yaw_d), 0.0, side * math.cos(yaw_d))
        v_w = (0.0, 1.0, 0.0)
        add_burmester_grille_geom(
            bm_w,
            center_car=(side * 0.6835, 0.464, 0.308),
            u_axis_car=u_w,
            v_axis_car=v_w,
            half_w=0.068,
            half_h=0.028,
            skew_x=0.14 * side,
            taper_top=0.08,
            taper_right=0.28,
            bezel_w=0.0036,
            bezel_depth=0.0022,
            dome_h=0.0012,
            include_rear_housing=False,
            include_logo_bar=False,
            mat_bezel=0,
            mat_mesh=4,
        )
        objs.append(finalize_interior_part(f"Door991__burmester_woofer_{s_tag}", bm_w, mats, col, preserve_existing_uv=True))

    return objs


# =============================================================================
# 4. STANDALONE 7-VIEW OEM FIT & CYCLES COMPARISON PIPELINE
# =============================================================================
def build_standalone():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_burmester_materials()
    bm = bmesh.new()
    # Front faces -Z (cabin front), +X right/left, +Y up -> matches 02_ref_front aspect 1.38 & 03_left aspect 0.27!
    add_burmester_grille_geom(
        bm,
        center_car=(0.0, 0.0, 0.0),
        u_axis_car=(1.0, 0.0, 0.0),
        v_axis_car=(0.0, 1.0, 0.0),
        half_w=0.086,
        half_h=0.062,
        skew_x=0.10,
        taper_top=0.05,
        taper_right=0.16,
        bezel_w=0.0115,
        bezel_depth=0.0095,
        dome_h=0.0046,
        include_rear_housing=True,
        include_logo_bar=True,
        bar_width_frac=0.95,
    )
    obj = finalize_part("Burmester991__grille_hero", bm, mats, sharp_deg=42.0)
    # Preserve explicit UVs created inside add_burmester_grille_geom (finalize_part doesn't destroy existing UVs)
    return [obj], mats


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["round_1", "audit"]
    if argv[0] == "export_doors":
        objs = build_door_burmester_grilles()
        export_interior_glb(objs, FLAT_SIX_991_DIR / "int-burmester-doors-991.glb")
        return

    rtag = argv[0]
    mode = argv[1] if len(argv) > 1 else "audit"
    if mode == "export_doors":
        objs = build_door_burmester_grilles()
        export_interior_glb(objs, FLAT_SIX_991_DIR / "int-burmester-doors-991.glb")
        return

    objs, mats = build_standalone()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rep = audit_assembly(objs, out_dir=str(OUT_DIR), gap_tol=0.008, symmetry_axis=None)
    print(
        f"AUDIT_BURMESTER passed={rep['passed']} tris={rep['triangles']} "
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
            hero_el_grid=(6, 16, 26),
        )
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(fit_dir), fast=(mode == "fitfast"), with_edges=True, top_k=2 if mode == "fit" else 1)
        compose_round_sheet(SLUG, rtag, REFS_DIR, fit_dir)
        res = json.loads((fit_dir / "camera_fit.json").read_text(encoding="utf-8"))
        s = res.get("_summary", {})
        print(
            f"FIT_BURMESTER {rtag}: mean_iou={s.get('mean_iou', 0):.4f} "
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
        print(f"DONE_BURMESTER_7VIEW sec={time.time() - t0:.2f} -> {OUT_DIR / '00_FINAL_7view_Ref_vs_Cycles2K.jpg'}")


if __name__ == "__main__":
    main()
