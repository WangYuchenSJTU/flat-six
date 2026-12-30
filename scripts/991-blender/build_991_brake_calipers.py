# -*- coding: utf-8 -*-
"""Build Ultra-Crisp High-Detail 2012/2013 Porsche 911 Carrera S (991.1, Cast-Iron Non-PCCB)
Mirror-Gloss Guards Red Brembo Monobloc Brake Calipers (Front 6-Piston & Rear 4-Piston) — V3 Factory CAD Detail:

Rebuilt to eliminate rounded/blobby shading and capture crisp multi-plane cast/machined OEM architecture
directly from archived real OEM photographs (`991_chassis_raw_refs/22_front_caliper_6pot_991` & `23_rear_caliper_4pot_991`):
  - Separate sharp-beveled raised outer crescent PORSCHE faceplate shield (+6.5mm proud of recessed end-wings)
    with razor-crisp 42-deg upper character-line chamfer ridge & taut planar outboard fascia
  - Deeply sculpted 3-dome (Front 6-pot) / 2-dome (Rear 4-pot) upper piston housings separated by crisp V-valleys
  - Architectural 2-tier contoured top cross-bridges (wide beveled window walls + raised flat-topped central spine
    plateaus carrying embossed `991.351.423` / `970.352.425` & `brembo` cast relief) framing 3 sharp-walled windows
  - Corner recessed dimples, triangular end-cap cast flutes, central wear-sensor V-slot w/ twin raised guard bosses,
    two-tone machined steel radial mounting bolt sleeves, & protruding `MADE IN ITALY` cast pad
  - Deep crimson counterbored corner wells housing sharp 12-point flanged star-fluted red spline bolts
  - Front 6-pot folded-hook `+` bronze spring plates w/ rivets + wide silver center latch clip;
    Rear 4-pot authentic H/butterfly gunmetal center retaining plate w/ twin stamped slots;
    detailed brake pads w/ backing ears + 6/4 stepped aluminum pistons w/ pleated black EPDM dust boots
  - Crisp inner face horizontal fluid-gallery rib, flat-machined fluid inlet boss w/ steel threaded seat,
    chamfered angular mounting legs, hex bleed nipples w/ ribbed EPDM tether caps & tightly bent red crossover pipe
  - Mirror-wet Porsche Guards Red clearcoat + subtle cast-aluminum orange-peel micro-bump & 30-deg sharp edge splits!

CLI usage:
  blender.exe -b --factory-startup --python build_991_brake_calipers.py -- <front|rear> <round_tag> <audit|fit|fitfast|all>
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

from chassis991_lib import (
    MAT_BRASS,
    MAT_CAST_ALU,
    MAT_CAVITY,
    MAT_DARK_STEEL,
    MAT_FORGED_ALU,
    MAT_HARDWARE,
    MAT_RUBBER,
    MAT_STAINLESS,
    TAU,
    _make_oem_mat,
    add_cyl,
    add_rbox,
    add_tube_c,
    build_oem_materials,
    finalize_part,
)
from stage3_common import (
    STAGE2_ROOT,
    STAGE3_ROOT,
    audit_assembly,
    compose_round_sheet,
    fit_views,
    gather_verts,
    gpu_lock,
    load_fitted_views,
    render_view,
    setup_cycles,
    setup_stage,
)

# Material slot indices compatible with build_991_brakes_v2.py master wheel material table!
MAT_CALIPER_RED   = 16   # Mirror-gloss Porsche Guards Red clearcoated cast-alu Brembo paint
MAT_PORSCHE_LOGO  = 17   # Transparent-alpha crisp wide geometric white "PORSCHE" lettering
MAT_PAD_FRICTION  = 18   # Dark charcoal brake pad friction compound & steel backing
MAT_SPRING_BRONZE = 19   # Anodized gold/bronze folded-hook `+` Brembo pad retaining spring plates
MAT_BLEED_BLACK   = 20   # Matte black EPDM bleed-nipple dust caps & pleated piston dust boots
MAT_BRIDGE_STAMP  = 21   # Glossy Guards Red top-bridge embossed cast relief (`991.351.423` / `brembo`)
MAT_WELL_CRIMSON  = 22   # Deep shadowed crimson Guards Red inside corner 12-pt spline pockets

# =============================================================================
# PARAMETRIC SPECIFICATIONS (verified against real OEM photos in
# Pictures/991_chassis_raw_refs/22_front_caliper_6pot_991 & 23_rear_caliper_4pot_991!)
# =============================================================================
FRONT_CAL_P = {
    "n_pistons_side": 3,      # 6-piston (3 per side)
    "r_inner": 0.111,         # Inner throat radius clearing front rotor hat
    "r_outer": 0.179,         # Outer arch radius matching 2.55:1 outer silhouette
    "arc_deg": 48.0,          # Half-angle along rotor arc (chord ~262 mm)
    "rotor_half_t": 0.0195,   # 39 mm open rotor slot clearing 34 mm front rotor
    "jaw_out_t": 0.049,       # Meaty Brembo 6-pot outer jaw (+Z)
    "jaw_in_t":  0.059,       # Meaty Brembo 6-pot inner jaw (-Z)
    "bridge_w":  0.026,       # Sculpted filleted 2-tier cross-bridges framing wide pill windows
    "bridge_s":  0.244,       # Exact 3-window spacing from 03_left_top_3windows.jpg
    "ear_drop":  0.018,       # Asymmetric tall vertical radial mounting foot on -X*side_sign
    "asymmetric_ear": True,
    "crossover_sign": 1.0,    # Crossover pipe on +X end (right side in outer photo!)
    "piston_r":  0.0155,      # Opposing Brembo aluminum piston radius
    "logo_w":    0.096,       # Exact pixel-measured OEM width (w/cal=0.413, 8:1 aspect!)
    "logo_h":    0.0120,      # Exact pixel-measured OEM height
}

REAR_CAL_P = {
    "n_pistons_side": 2,      # 4-piston (2 per side)
    "r_inner": 0.111,         # Inner throat radius clearing rear 200 mm EPB drum hat
    "r_outer": 0.168,         # Compact 4-pot arch radius matching 2.62:1 outer silhouette
    "arc_deg": 42.0,          # Half-angle along rear rotor arc (chord ~215 mm)
    "rotor_half_t": 0.0165,   # 33 mm open rotor slot clearing 28 mm rear rotor
    "jaw_out_t": 0.047,       # Meaty Brembo 4-pot outer jaw (+Z)
    "jaw_in_t":  0.057,       # Meaty Brembo 4-pot inner jaw (-Z)
    "bridge_w":  0.023,       # Sculpted filleted 2-tier bridges forming 3 pill-rounded windows
    "bridge_s":  0.236,
    "ear_drop":  0.018,       # Symmetric twin vertical chamfered radial mounting feet
    "asymmetric_ear": False,
    "crossover_sign": -1.0,   # Crossover pipe on -X end (matching 23_rear_caliper_4pot!)
    "piston_r":  0.0155,
    "logo_w":    0.080,       # Exact pixel-measured OEM width (w/cal=0.380, 8:1 aspect!)
    "logo_h":    0.0100,
}


def _rr_poly(x0: float, y0: float, x1: float, y1: float,
             r_tl: float = 0.0, r_tr: float = 0.0, r_br: float = 0.0, r_bl: float = 0.0, n_arc: int = 10):
    """Build a crisp clockwise polygon for a rectangle with per-corner circular radii."""
    pts = []
    corners = [
        (x0 + r_tl, y0 + r_tl, r_tl, math.pi, 1.5 * math.pi),
        (x1 - r_tr, y0 + r_tr, r_tr, 1.5 * math.pi, 2.0 * math.pi),
        (x1 - r_br, y1 - r_br, r_br, 0.0, 0.5 * math.pi),
        (x0 + r_bl, y1 - r_bl, r_bl, 0.5 * math.pi, math.pi),
    ]
    for cx, cy, r, a0, a1 in corners:
        if r <= 0.5:
            pts.append((cx, cy))
        else:
            for k in range(n_arc + 1):
                a = a0 + (a1 - a0) * (k / n_arc)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _draw_porsche_wordmark_pil(W: int = 1024, H: int = 128, bg_rgba=(252, 252, 250, 0)):
    """Draw the exact OEM Porsche geometric caliper typeface (P O R S C H E) via 4x supersampled
    vector geometry calibrated directly against genuine 991.1 Brembo factory caliper photos:
      - Ultra-wide squarish capsules (total W/H ≈ 11.4 : 1, matching OEM 991.1 caliper silkscreen!)
      - Authentic Porsche horizontal bar weight (sh = 0.215 H) vs crisp vertical stems (sv = 0.152 H)
      - Tight outer squircle radii (ro = 0.145 H), sharp-left P/R/E, stepped curved R leg,
        flat-barred geometric S, open sharp-ended C, shared aligned midbar across P/R/S/H/E!
    """
    SS = 4
    SW, SH = W * SS, H * SS
    mask = Image.new("L", (SW, SH), 0)
    dr = ImageDraw.Draw(mask)

    margin_x = SW * 0.030
    avail_w = SW - 2.0 * margin_x
    widths = [1.54, 1.58, 1.56, 1.56, 1.52, 1.52, 1.46]
    gap_u = 0.225
    total_u = sum(widths) + 6.0 * gap_u
    h = min(SH * 0.62, avail_w / total_u)
    word_w = total_u * h
    x_cur = 0.5 * (SW - word_w)
    y0 = 0.5 * (SH - h)
    y1 = y0 + h

    sh = 0.172 * h      # Crisp refined OEM horizontal bar weight (white fill ≈ 0.34 matching real photo!)
    sv = 0.124 * h      # Crisp refined OEM vertical stem weight
    ro = 0.145 * h      # Crisp Porsche outer corner radius
    ri = 0.032 * h      # Crisp inner corner radius
    ym0 = y0 + 0.420 * h
    ym1 = ym0 + sh

    def draw_P(x, w):
        dr.polygon(_rr_poly(x, y0, x + w, ym1, 0, ro, ro, 0), fill=255)
        dr.rectangle([x, y0, x + sv, y1], fill=255)
        dr.polygon(_rr_poly(x + sv, y0 + sh, x + w - sv, ym0, 0, ri, ri, 0), fill=0)

    def draw_O(x, w):
        dr.polygon(_rr_poly(x, y0, x + w, y1, ro, ro, ro, ro), fill=255)
        dr.polygon(_rr_poly(x + sv, y0 + sh, x + w - sv, y1 - sh, ri, ri, ri, ri), fill=0)

    def draw_R(x, w):
        dr.polygon(_rr_poly(x, y0, x + w, ym1, 0, ro, ro, 0), fill=255)
        dr.rectangle([x, y0, x + sv, y1], fill=255)
        dr.polygon(_rr_poly(x + sv, y0 + sh, x + w - sv, ym0, 0, ri, ri, 0), fill=0)
        # Signature Porsche R leg descending smoothly from the mid-right bowl corner to baseline (x+w, y1)
        leg_x0 = x + w - 0.44 * h
        dr.polygon(_rr_poly(leg_x0, ym0 + 0.04 * h, x + w, y1, 0, 0.24 * h, 0, 0), fill=255)
        dr.polygon(_rr_poly(x + sv, ym1, x + w - sv, y1 + 0.25 * h, 0, 0.16 * h, 0, 0), fill=0)

    def draw_S(x, w):
        dr.polygon(_rr_poly(x, y0, x + w, ym1, ro, 0, 0, ro), fill=255)
        dr.polygon(_rr_poly(x + sv, y0 + sh, x + w + 4, ym0, ri, 0, 0, ri), fill=0)
        dr.polygon(_rr_poly(x, ym0, x + w, y1, 0, ro, ro, 0), fill=255)
        dr.polygon(_rr_poly(x - 4, ym1, x + w - sv, y1 - sh, 0, ri, ri, 0), fill=0)

    def draw_C(x, w):
        dr.polygon(_rr_poly(x, y0, x + w, y1, ro, 0, 0, ro), fill=255)
        dr.polygon(_rr_poly(x + sv, y0 + sh, x + w + 4, y1 - sh, ri, 0, 0, ri), fill=0)

    def draw_H(x, w):
        dr.rectangle([x, y0, x + sv, y1], fill=255)
        dr.rectangle([x + w - sv, y0, x + w, y1], fill=255)
        dr.rectangle([x, ym0, x + w, ym1], fill=255)

    def draw_E(x, w):
        dr.rectangle([x, y0, x + sv, y1], fill=255)
        dr.rectangle([x, y0, x + w, y0 + sh], fill=255)
        dr.rectangle([x, ym0, x + w, ym1], fill=255)
        dr.rectangle([x, y1 - sh, x + w, y1], fill=255)

    for fn, w_u in zip((draw_P, draw_O, draw_R, draw_S, draw_C, draw_H, draw_E), widths):
        fn(x_cur, w_u * h)
        x_cur += (w_u + gap_u) * h

    mask_ds = mask.resize((W, H), Image.Resampling.LANCZOS)
    im = Image.new("RGBA", (W, H), bg_rgba)
    white = Image.new("RGBA", (W, H), (252, 252, 250, 255))
    white.putalpha(mask_ds)
    return Image.alpha_composite(im, white)


def _make_cast_orange_peel_normal_img(name: str = "Caliper991_CastPeel_nrm", N: int = 256):
    """Generate a subtle fine cast-aluminum powdercoat orange-peel normal map (packed non-color)
    matching real glossy Brembo sand-cast painted calipers in oem_front_6pot_02 & oem_rear_4pot_01!"""
    if name in bpy.data.images:
        return bpy.data.images[name]
    rng = np.random.default_rng(991351)
    h = rng.normal(0.5, 0.16, (N, N)).astype(np.float32)
    # 2-pass smooth for realistic fine powdercoat cast-aluminum pebble grain
    for _ in range(2):
        h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5.0
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 2.2
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 2.2
    nx = -gx
    ny = -gy
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    arr = np.zeros((N, N, 4), dtype=np.float32)
    arr[:, :, 0] = np.clip(nx * inv * 0.5 + 0.5, 0.0, 1.0)
    arr[:, :, 1] = np.clip(ny * inv * 0.5 + 0.5, 0.0, 1.0)
    arr[:, :, 2] = np.clip(nz * inv * 0.5 + 0.5, 0.0, 1.0)
    arr[:, :, 3] = 1.0
    img = bpy.data.images.new(name=name, width=N, height=N, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(arr.ravel())
    img.pack()
    return img


def _make_porsche_caliper_logo_mat():
    W, H = 1024, 128
    im = _draw_porsche_wordmark_pil(W, H, bg_rgba=(252, 252, 250, 0))
    arr = np.asarray(im.transpose(Image.FLIP_TOP_BOTTOM), dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name="Caliper991_PorscheLogoV3_img", width=W, height=H, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    mat = bpy.data.materials.new("Brake991_CaliperLogoRed")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = b_img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.12
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.90
        bsdf.inputs["Coat Roughness"].default_value = 0.04
    return mat


def _make_bridge_stamp_mat():
    """Transparent-alpha red-on-red cast embossed `991.351.423` / `brembo` relief for top bridge spines
    (ZERO rectangular patch seam!)."""
    W, H = 512, 128
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    try:
        f_txt = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 38)
    except Exception:
        f_txt = ImageFont.load_default()
    for (x0, txt) in ((20, "991.351.423"), (292, "brembo")):
        dr.text((x0 + 3, 47), txt, fill=(68, 2, 2, 235), font=f_txt)
        dr.text((x0 - 1, 43), txt, fill=(255, 118, 102, 225), font=f_txt)
        dr.text((x0, 44), txt, fill=(195, 14, 12, 245), font=f_txt)
    arr = np.asarray(im.transpose(Image.FLIP_TOP_BOTTOM), dtype=np.float32) / 255.0
    b_img = bpy.data.images.new(name="Caliper991_BridgeStampV3b_img", width=W, height=H, alpha=True)
    b_img.colorspace_settings.name = "sRGB"
    b_img.pixels.foreach_set(arr.ravel())
    b_img.pack()

    mat = bpy.data.materials.new("Brake991_BridgeStampRed")
    mat.use_nodes = True
    nt = mat.node_tree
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
    return mat


def build_caliper_materials():
    mats = build_oem_materials()
    while len(mats) < 23:
        mats.append(mats[0])
    # Rich saturated Porsche Guards Red (low Specular IOR Level 0.35 + focused clearcoat prevents milky pink washout!)
    m_red = _make_oem_mat("Brake991_CaliperRed", (0.44, 0.0018, 0.0016), (0.56, 0.0032, 0.0028), 0.06, 0.13, 0.18, 160.0, 0.008, 0.36)
    nt = m_red.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.85
            bsdf.inputs["Coat Roughness"].default_value = 0.05
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.image = _make_cast_orange_peel_normal_img()
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.09
        nt.links.new(n_tex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    mats[MAT_CALIPER_RED]   = m_red
    mats[MAT_PORSCHE_LOGO]  = _make_porsche_caliper_logo_mat()
    mats[MAT_PAD_FRICTION]  = _make_oem_mat("Brake991_PadCompound", (0.030, 0.032, 0.036), (0.058, 0.062, 0.068), 0.16, 0.58, 0.70, 240.0, 0.06, 0.44)
    mats[MAT_SPRING_BRONZE] = _make_oem_mat("Brake991_SpringBronze", (0.54, 0.45, 0.24), (0.68, 0.58, 0.34), 0.84, 0.24, 0.34, 160.0, 0.03, 0.58)
    mats[MAT_BLEED_BLACK]   = _make_oem_mat("Brake991_BleedCap", (0.012, 0.013, 0.015), (0.022, 0.024, 0.027), 0.00, 0.46, 0.58, 180.0, 0.04, 0.45)
    mats[MAT_BRIDGE_STAMP]  = _make_bridge_stamp_mat()
    mats[MAT_WELL_CRIMSON]  = _make_oem_mat("Brake991_WellCrimson", (0.09, 0.001, 0.001), (0.14, 0.002, 0.002), 0.08, 0.22, 0.32, 140.0, 0.02, 0.50)
    return mats


def _loft_closed_xform(bm, rings_local, mat_idx: int, transform: Matrix, smooth: bool = True):
    vrings = [[bm.verts.new(transform @ Vector(pt)) for pt in ring] for ring in rings_local]
    n = len(vrings[0])
    for r0, r1 in zip(vrings[:-1], vrings[1:]):
        for k in range(n):
            kn = (k + 1) % n
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = smooth
    f0 = bm.faces.new(list(reversed(vrings[0])))
    f0.material_index = mat_idx
    f0.smooth = False
    f1 = bm.faces.new(vrings[-1])
    f1.material_index = mat_idx
    f1.smooth = False


def _local_box(bm, cx, cy, cz, hx, hy, hz, r, mat_idx, transform: Matrix, cuts=1, rot_z: float = 0.0):
    M_loc = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot_z, 4, "Z")
    add_rbox(bm, hx, hy, hz, r, transform @ M_loc, mat_idx, cuts=cuts)


def _cyl_xform(bm, p0, p1, r0, r1, mat_idx, transform: Matrix, nseg=20):
    add_cyl(bm, transform @ Vector(p0), transform @ Vector(p1), r0, r1, mat_idx, nseg=nseg)


def _add_12pt_spline_bolt(bm, center_local, axis_sign: float, r_well: float, r_bolt: float,
                          mat_red: int, mat_well: int, transform: Matrix):
    """Build a razor-crisp counterbored red corner pocket with sharp chamfered collar, deep crimson
    annular bore wall, flanged washer shoulder, 12-point star-fluted red spline teeth & center dimple."""
    cx, cy, cz = center_local
    s = axis_sign  # +1 on outer (+Z) face, -1 on inner (-Z) face
    # 1. Sharp beveled outer boss ring (2-step chamfered collar framing the deep bolt pocket!)
    _cyl_xform(bm, (cx, cy, cz - s * 0.011), (cx, cy, cz + s * 0.0012), r_well * 1.04, r_well * 1.02, mat_red, transform, nseg=28)
    _cyl_xform(bm, (cx, cy, cz + s * 0.0010), (cx, cy, cz + s * 0.0030), r_well * 1.00, r_well * 0.88, mat_red, transform, nseg=28)
    # 2. Deep shadowed crimson cylindrical counterbore cavity floor
    _cyl_xform(bm, (cx, cy, cz + s * 0.0005), (cx, cy, cz + s * 0.0033), r_well * 0.78, r_well * 0.78, mat_well, transform, nseg=24)
    # 3. Flanged circular washer base of Brembo 12-point bolt
    _cyl_xform(bm, (cx, cy, cz + s * 0.0012), (cx, cy, cz + s * 0.0044), r_bolt * 1.18, r_bolt * 1.12, mat_red, transform, nseg=24)
    # 4. Razor-sharp 12-point star-fluted spline head (24 alternating outer/inner crests, smooth=False!)
    n_pts = 24
    ring0, ring1, ring2 = [], [], []
    for k in range(n_pts):
        a = TAU * k / n_pts
        rad = r_bolt * (1.08 if (k % 2 == 0) else 0.78)
        ca, sa = math.cos(a), math.sin(a)
        ring0.append((cx + rad * ca, cy + rad * sa, cz + s * 0.0036))
        ring1.append((cx + rad * ca, cy + rad * sa, cz + s * 0.0080))
        ring2.append((cx + (rad * 0.78) * ca, cy + (rad * 0.78) * sa, cz + s * 0.0092))
    rings = [ring0, ring1, ring2] if s > 0 else [ring2, ring1, ring0]
    _loft_closed_xform(bm, rings, mat_red, transform, smooth=False)
    # 5. Subtle dimpled center recess on bolt crown
    _cyl_xform(bm, (cx, cy, cz + s * 0.0086), (cx, cy, cz + s * 0.0096), r_bolt * 0.34, r_bolt * 0.34, mat_well, transform, nseg=14)


def _add_cast_piston_housing(bm, cx: float, cy: float, z_root: float, z_cap: float,
                             r_cyl: float, mat_red: int, transform: Matrix, nseg: int = 36):
    """Build a smoothly filleted circular cast Brembo piston cylinder housing along local +-Z!
    Creates unmistakable round cylindrical piston drum contours (3 per side = 6 on Front, 2 per side = 4 on Rear)
    with a flared cast root skirt, crisp circular barrel wall, and smooth 4-ring dome fillet that catches
    the iconic Porsche circular specular highlight rings without looking like a blocky stuck-on cylinder!"""
    dz = z_cap - z_root
    sgn = 1.0 if dz >= 0.0 else -1.0
    h = abs(dz)
    # 7-ring broad, liquid-blended low-profile OEM cast boss revolution profile (r_frac, z_frac)
    # Flows smoothly out of surrounding caliper casting (+4mm relief) with circular highlight ring, never bulbous!
    profile = [
        (1.24, 0.00),     # Broad cast skirt blending seamlessly into caliper jaw body
        (1.12, 0.26),
        (1.03, 0.56),     # Subtle crisp circular piston cylinder shoulder
        (0.96, 0.80),
        (0.86, 0.94),     # Smooth circular cast fillet catching the exact oval OEM highlight ring!
        (0.68, 0.992),
        (0.30, 1.004),    # Sleek flat-crowned circular cast end face
    ]
    rings = []
    for rf, zf in profile:
        rr = r_cyl * rf
        zz = z_root + sgn * h * zf
        ring = []
        for k in range(nseg):
            a = TAU * k / nseg
            ring.append((cx + rr * math.cos(a), cy + rr * math.sin(a), zz))
        rings.append(ring)
    if sgn < 0.0:
        rings = list(reversed(rings))
    _loft_closed_xform(bm, rings, mat_red, transform, smooth=True)


def _crescent_r_hi(s: float, r_mid: float, r_out: float, n_pist: int) -> float:
    """Exact upper character-line radius of the raised PORSCHE crescent shield (~68-70% of caliper height,
    measured directly from oem_front_6pot_02 & oem_rear_4pot_01!) — shared analytically by both
    `_add_outer_crescent_fascia` and the 6/4 circular piston boss placement so the exposed arc is exact!"""
    s_cl = max(-0.81, min(0.81, s))
    t_end = min(1.0, (0.81 - abs(s_cl)) / 0.09)
    end_h = math.sin(0.5 * math.pi * max(0.0, t_end))
    if n_pist == 3:
        r_hi_raw = r_mid + (r_out - r_mid) * (0.20 + 0.19 * math.cos(0.5 * math.pi * (s_cl / 0.81)))
    else:
        r_hi_raw = r_mid + (r_out - r_mid) * (0.19 + 0.17 * math.cos(0.5 * math.pi * (s_cl / 0.81)))
    return r_hi_raw if end_h >= 0.999 else (r_mid + (r_hi_raw - r_mid) * (0.56 + 0.44 * end_h))


def _add_outer_crescent_fascia(bm, r_in: float, r_out: float, arc: float, zh_slot: float,
                               jaw_out_t: float, mat_red: int, transform: Matrix, n_pist: int = 3):
    """Build the iconic PORSCHE Brembo RAISED OUTER CRESCENT SHIELD PLATE with SMOOTH CAST-METAL FILLETS!
    Upper character line sits at exact factory ~68-70% height (`_crescent_r_hi`), so each circular piston
    housing exposes an exact ~64-68 degree arc sliver (~4.0mm tall x ~26mm wide) right above the shield!"""
    r_mid = 0.5 * (r_in + r_out)
    n_u = 56
    rings = []
    for i in range(n_u + 1):
        u = i / n_u
        s = -0.81 + 1.62 * u
        th = s * arc
        t_end = min(1.0, (0.81 - abs(s)) / 0.09)
        end_h = math.sin(0.5 * math.pi * max(0.0, t_end))

        bolt_lobe = 0.0155 * math.exp(-((abs(s) - 0.74) / 0.15) ** 2)
        if n_pist == 3:
            r_hi = r_mid + (r_out - r_mid) * (0.20 + 0.19 * math.cos(0.5 * math.pi * (s / 0.81)))
            center_cut = 0.0075 * math.exp(-((s) / 0.44) ** 2)
            r_lo = r_in + 0.004 + center_cut - bolt_lobe
        else:
            r_hi = r_mid + (r_out - r_mid) * (0.19 + 0.17 * math.cos(0.5 * math.pi * (s / 0.81)))
            r_lo = r_in + 0.0038 + 0.0115 * ((s / 0.81) ** 2) - 0.0145 * math.exp(-((abs(s) - 0.74) / 0.14) ** 2)

        r_c = 0.5 * (r_hi + r_lo)
        hr = 0.5 * (r_hi - r_lo) * (0.56 + 0.44 * end_h)
        r_hi = r_c + hr
        r_lo = r_c - hr

        z_back = zh_slot + jaw_out_t * 0.46
        z_shld = zh_slot + jaw_out_t * (0.76 + 0.14 * end_h)
        z_face = zh_slot + jaw_out_t * (0.96 + 0.08 * math.cos(0.5 * math.pi * (s / 0.84))) * (0.86 + 0.14 * end_h)
        # Tight 3.6 mm smooth 3-segment cast fillet on both upper character line and lower arch lip!
        f = 0.0036
        dz = z_face - z_shld
        sec = [
            (r_lo,             z_back),
            (r_hi,             z_back),
            (r_hi,             z_shld),
            (r_hi - 0.30 * f,  z_shld + 0.55 * dz),
            (r_hi - 0.72 * f,  z_shld + 0.90 * dz),
            (r_hi - 1.15 * f,  z_face),                # Smooth-filleted razor highlight shoulder!
            (r_c + 0.25 * hr,  z_face + 0.0008),
            (r_c - 0.25 * hr,  z_face + 0.0008),
            (r_lo + 1.15 * f,  z_face),                # Smooth-filleted lower arch lip!
            (r_lo + 0.72 * f,  z_shld + 0.90 * dz),
            (r_lo + 0.30 * f,  z_shld + 0.55 * dz),
            (r_lo,             z_shld),
        ]
        st_th, ct_th = math.sin(th), math.cos(th)
        rings.append([(rr * st_th, rr * ct_th, zz) for (rr, zz) in sec])

    _loft_closed_xform(bm, rings, mat_red, transform, smooth=True)


def _rounded_rect_loop_2d(hx: float, hz: float, rc: float, bow_x: float = 0.0, n_per_corner: int = 8):
    """Return a clean CCW 2D closed loop of (x, z) points for a rounded rectangle / stadium / barrel-oval!
    When rc ≈ hx, produces an exact full-semicircle stadium pill slot (`oem_rear_4pot_03`);
    when bow_x > 0, adds subtle Brembo center-window barrel flare (`oem_front_6pot_03`)!"""
    rc = min(rc, hx - 1e-4, hz - 1e-4)
    pts = []
    # 4 corner quarter-arcs in CCW order in (x, z): (+x,+z), (-x,+z), (-x,-z), (+x,-z)
    corners = [
        (+(hx - rc), +(hz - rc), 0.0,           0.5 * math.pi),
        (-(hx - rc), +(hz - rc), 0.5 * math.pi, math.pi),
        (-(hx - rc), -(hz - rc), math.pi,       1.5 * math.pi),
        (+(hx - rc), -(hz - rc), 1.5 * math.pi, 2.0 * math.pi),
    ]
    for cx, cz, a0, a1 in corners:
        for k in range(n_per_corner + 1):
            a = a0 + (a1 - a0) * (k / n_per_corner)
            px = cx + rc * math.cos(a)
            pz = cz + rc * math.sin(a)
            if bow_x > 0.0:
                # Subtle outward barrel swell along mid-Z sides (exact oem_front_6pot_03 center window!)
                swell = bow_x * math.cos(0.5 * math.pi * min(1.0, abs(pz) / max(hz, 1e-4)))
                px += math.copysign(swell, px) if abs(px) > 1e-5 else 0.0
            pts.append((px, pz))
    # Deduplicate any overlapping corner endpoints
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-5:
        clean.pop()
    return clean


def _add_curved_window_collar(
    bm,
    th_center: float,
    r_bot_w: float,
    r_top_w: float,
    hx_in: float,
    hz_in: float,
    rc_in: float,
    hx_out: float,
    hz_out: float,
    mat_red: int,
    transform: Matrix,
    bow_x: float = 0.0,
    z_center: float = 0.0,
):
    """Build a 100% watertight, smoothly beveled cast-aluminum annular window collar around a true
    stadium / barrel-oval cutout, replacing sharp 90-degree rectangular bridge corners with genuine
    generous Brembo curved cast window walls & glossy 3mm filleted top rims!"""
    inner_2d = _rounded_rect_loop_2d(hx_in, hz_in, rc_in, bow_x=bow_x, n_per_corner=7)
    n_loop = len(inner_2d)
    outer_2d = []
    for ix, iz in inner_2d:
        # Project ray from (0, 0) through (ix, iz) onto surrounding rectangle [-hx_out, hx_out] x [-hz_out, hz_out]
        tx = hx_out / abs(ix) if abs(ix) > 1e-6 else 1e9
        tz = hz_out / abs(iz) if abs(iz) > 1e-6 else 1e9
        t_hit = max(1.02, min(tx, tz))
        outer_2d.append((ix * t_hit, iz * t_hit))

    # 8-point watertight annular cross-section (f=0 at curved hole wall, f=1 embedded inside adjacent bridges/jaws)
    sec_fr = [
        (0.00, r_bot_w + 0.0016),   # Lower inner throat chamfer
        (0.00, r_top_w - 0.0032),   # Crisp smooth curved window cutout wall!
        (0.08, r_top_w - 0.0010),   # Glossy cast-aluminum top lip fillet
        (0.22, r_top_w),            # Smooth flat top bridge lip
        (1.00, r_top_w - 0.0010),   # Outer perimeter embedded seamlessly inside bridges & jaws
        (1.00, r_bot_w),
        (0.16, r_bot_w),
        (0.04, r_bot_w + 0.0005),
    ]
    n_sec = len(sec_fr)
    r_mid_arc = 0.5 * (r_bot_w + r_top_w)
    rings = []
    for (ix, iz), (ox, oz) in zip(inner_2d, outer_2d):
        ring = []
        for f_blend, r_val in sec_fr:
            px = ix + f_blend * (ox - ix)
            pz = z_center + iz + f_blend * (oz - iz)
            # Map local tangent offset px cleanly onto cylindrical caliper arch around th_center!
            th = th_center + px / max(r_mid_arc, 0.08)
            # Subtle crown arch toward z=0 matching adjacent bridges
            z_frac = min(1.0, abs(pz) / max(hz_out, 1e-4))
            r_cur = r_val + 0.0014 * (1.0 - z_frac * z_frac)
            pt = (r_cur * math.sin(th), r_cur * math.cos(th), pz)
            ring.append(bm.verts.new(transform @ Vector(pt)))
        rings.append(ring)

    new_faces = []
    for k in range(n_loop):
        kn = (k + 1) % n_loop
        r0, r1 = rings[k], rings[kn]
        for j in range(n_sec):
            jn = (j + 1) % n_sec
            f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            f.material_index = mat_red
            f.smooth = True
            new_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def _add_extruded_2d_boss(bm, loop_2d, cx: float, cy: float, z0: float, z1: float,
                          mat_red: int, transform: Matrix, bevel_r: float = 0.0032):
    """Extrude any smooth 2D closed profile (x, y) around (cx, cy) along local Z from z0 to z1
    with a crisp 3-step smooth cast-metal fillet bevel on the z1 face (0 sharp LEGO box edges!)."""
    dz = z1 - z0
    sgn = 1.0 if dz >= 0.0 else -1.0
    h = abs(dz)
    br = min(bevel_r, h * 0.48)
    # 5-ring smooth beveled extrusion (base -> shoulder -> 2 fillet steps -> flat face)
    steps = [
        (1.04, 0.00),
        (1.00, max(0.25, 1.0 - br / max(h, 1e-4))),
        (0.95, 1.0 - 0.55 * br / max(h, 1e-4)),
        (0.86, 1.0 - 0.14 * br / max(h, 1e-4)),
        (0.76, 1.00),
    ]
    rings = []
    for sc, zf in steps:
        zz = z0 + sgn * h * zf
        rings.append([(cx + px * sc, cy + py * sc, zz) for px, py in loop_2d])
    if sgn < 0.0:
        rings = list(reversed(rings))
    _loft_closed_xform(bm, rings, mat_red, transform, smooth=True)


def _add_architectural_bridge(bm, th_b: float, r_top: float, z_in: float, z_out: float,
                              half_w: float, half_h: float, mat_red: int, transform: Matrix,
                              is_end: bool = False):
    """Build a smoothly filleted 2-tier Brembo architectural cast cross-bridge (smooth=True with
    generous root pill-fillets framing smooth stadium-rounded pad windows + crisp filleted central spine!)."""
    n_z = 12
    n_ring = 16
    rings_base = []
    rings_spine = []
    ct, st = math.cos(th_b), math.sin(th_b)

    for j in range(n_z + 1):
        u = j / n_z
        z = z_in + (z_out - z_in) * u
        # Generous curved pill-corner root flare where bridges blend into inner & outer jaws (03_left_top!)
        # Taper radially DOWN into the curved jaw shoulders at ends so ZERO rectangular horn pokes out!
        edge_flare = ((2.0 * u - 1.0) ** 4)
        w_cur = half_w * (1.0 + (0.34 if not is_end else 0.16) * edge_flare)
        h_cur = half_h * (1.0 - 0.14 * edge_flare)
        arch_r = r_top + (0.0018 if not is_end else 0.0) * math.sin(math.pi * u) - 0.0030 * edge_flare

        # Tier 1: Smoothly filleted superellipse bridge beam (crisp tight corners exp=0.52, smooth shading!)
        ring1 = []
        for k in range(n_ring):
            a = TAU * k / n_ring
            ca, sa = math.cos(a), math.sin(a)
            dx = math.copysign(abs(ca) ** 0.50, ca) * w_cur
            dy = math.copysign(abs(sa) ** 0.50, sa) * h_cur
            ring1.append((arch_r * st + dx * ct + dy * st, arch_r * ct - dx * st + dy * ct, z))
        rings_base.append(ring1)

        if not is_end:
            # Tier 2: Smoothly filleted raised central cast spine plateau tapering cleanly at jaw ends!
            sw = half_w * 0.50 * (1.0 + 0.14 * edge_flare)
            sh0 = h_cur * 0.72
            sh1 = h_cur + 0.0026 * (1.0 - 0.85 * edge_flare)
            sec2 = [
                (-sw, sh0), (sw, sh0),
                (sw * 0.90, sh0 + 0.55 * (sh1 - sh0)),
                (sw * 0.74, sh1),
                (-sw * 0.74, sh1),
                (-sw * 0.90, sh0 + 0.55 * (sh1 - sh0)),
            ]
            rings_spine.append([(arch_r * st + dx * ct + dy * st, arch_r * ct - dx * st + dy * ct, z) for dx, dy in sec2])

    _loft_closed_xform(bm, rings_base, mat_red, transform, smooth=True)
    if rings_spine:
        _loft_closed_xform(bm, rings_spine, mat_red, transform, smooth=True)


def build_brake_caliper_into(
    bm: bmesh.types.BMesh,
    spec: dict,
    transform: Matrix,
    side_sign: float = 1.0,
    mat_red: int = MAT_CALIPER_RED,
    mat_logo: int = MAT_PORSCHE_LOGO,
    mat_pad: int = MAT_PAD_FRICTION,
    mat_bronze: int = MAT_SPRING_BRONZE,
    mat_bleed: int = MAT_BLEED_BLACK,
    mat_stamp: int | None = None,
    mat_well: int = MAT_WELL_CRIMSON,
):
    """Build an ultra-crisp, high-detail sculpted Porsche 991.1 Brembo Monobloc brake caliper
    in local wheel-hub polar coordinates:
      - Origin (0,0,0) = wheel hub center
      - local +Y = radially OUTWARD along caliper crown
      - local +X = tangent along arc
      - local +Z = axially OUTBOARD (outer PORSCHE face)
    """
    r_in = spec["r_inner"]
    r_out = spec["r_outer"]
    r_mid = 0.5 * (r_in + r_out)
    arc = math.radians(spec["arc_deg"])
    zh_slot = spec["rotor_half_t"]
    z_out_max = zh_slot + spec["jaw_out_t"]
    z_in_min = -(zh_slot + spec["jaw_in_t"])
    n_pist = spec["n_pistons_side"]
    r_clear = spec.get("r_rotor_clear", 0.0)
    uv_layer = bm.loops.layers.uv.verify()

    def arc_pt(theta: float, rad: float, z: float):
        return (rad * math.sin(theta), rad * math.cos(theta), z)

    def piston_dome(s: float) -> float:
        if n_pist == 3:
            # Subtle streamlined upper arch modulation (never Mickey-Mouse humps!)
            d = (
                0.88 * math.exp(-((s + 0.52) / 0.18) ** 2)
                + 1.00 * math.exp(-(s / 0.20) ** 2)
                + 0.88 * math.exp(-((s - 0.52) / 0.18) ** 2)
            )
            return 0.0042 * d
        # Subtle streamlined twin-lobe upper arch matching oem_rear_4pot_01!
        d = math.exp(-((s + 0.35) / 0.21) ** 2) + math.exp(-((s - 0.35) / 0.21) ** 2)
        return 0.0045 * d

    # -------------------------------------------------------------------------
    # 1. CRISP MULTI-PLANE SCULPTED OUTER & INNER MONOBLOC CASTING ARCS
    #    Streamlined cohesive body arch with subtle integrated 6/4 circular piston
    #    cast reliefs (+4mm proud, smoothly blended) matching real OEM photos!
    # -------------------------------------------------------------------------
    n_u = 64
    dip_amp = 0.011 if spec["ear_drop"] > 0.001 else 0.004

    for is_outer in (True, False):
        rings = []
        for i in range(n_u + 1):
            u = i / n_u
            s = 2.0 * u - 1.0
            th = s * arc
            end_env = max(0.0, 1.0 - (s ** 4)) ** 0.42
            # Sharp wing step drop-off beyond |s| > 0.80 so end-wings sit distinctly recessed!
            wing_step = 1.0 / (1.0 + math.exp((abs(s) - 0.80) * 26.0))
            axial_env = (0.48 + 0.34 * end_env + 0.18 * wing_step)
            dome = piston_dome(s)

            # Deep sharp central wear-sensor V-notch on inner jaw crown at s ~ 0!
            u_notch = 0.0075 * math.exp(-(s / 0.036) ** 2) if (not is_outer) else 0.0
            # Gentle subtle inter-piston saddle (keeps unified streamlined top silhouette!)
            center_dip = (0.0022 * math.exp(-(s / 0.14) ** 2)) if n_pist == 2 else (
                0.0018 * math.exp(-((abs(s) - 0.27) / 0.11) ** 2)
            )
            # Authentic stepped inner-face silhouette matching oem_front_6pot_04_left_inner_mount_ears:
            # Flat horizontal wing shelves on far left/right (|s| > 0.62) stepping sharply UP into a
            # taller sculpted central mechanical crown (|s| < 0.55)!
            inner_wing_drop = 0.0
            inner_crown_boost = 0.0
            if (not is_outer) and spec["asymmetric_ear"]:
                inner_wing_drop = 0.0115 / (1.0 + math.exp((0.60 - abs(s)) * 22.0))
                inner_crown_boost = 0.0045 * math.exp(-(s / 0.42) ** 2)
            # Keep far-left/right inner wings fuller in height (flat shelf instead of pointed egg!)
            end_env_top = (max(0.0, 1.0 - (s ** 6)) ** 0.28) if ((not is_outer) and spec["asymmetric_ear"]) else end_env
            r_top = r_mid + (r_out - r_mid) * (0.48 + 0.52 * end_env_top) + dome + inner_crown_boost - u_notch - center_dip - inner_wing_drop
            boss_dip = dip_amp * math.exp(-((abs(s) - 0.75) / 0.14) ** 2)
            # Subtle Rear lower tuck so twin circular piston bell bottoms peek cleanly by ~4.5mm
            rear_bot_lift = (0.0048 * math.exp(-(s / 0.55) ** 2)) if n_pist == 2 else 0.0
            r_bot = r_in + (r_mid - r_in) * (1.0 - end_env) * 0.28 - boss_dip + rear_bot_lift

            # Open up the UPPER jaw throat edge (near r_top, |s| < 0.76) wider than the rotor slot
            # so our curved stadium/barrel-oval 3-window collars are 100% EXPOSED from Top view (ZERO straight-wall occlusion!)
            win_open = 1.0 / (1.0 + math.exp((abs(s) - 0.75) * 28.0))
            dz_top_open = (0.0115 if n_pist == 3 else 0.0105) * win_open

            if is_outer:
                z_slot_w = zh_slot + 0.003
                z_slot_top = z_slot_w + dz_top_open
                # Taut, meaty outer body core (0.76x) so the 3/2 circular cast piston bosses sit subtly +4.2mm proud!
                z_out_w = zh_slot + spec["jaw_out_t"] * (0.76 * axial_env) + dome * 0.22
                z_crown = z_out_w - 0.0055
                sec = [
                    (r_bot + 0.003, z_slot_w),
                    (r_mid + 0.006, z_slot_w),
                    (r_top - 0.005, z_slot_top),
                    (r_top,         z_slot_top + 0.004),
                    (r_top + 0.001, 0.5 * (z_slot_top + max(z_slot_top + 0.006, z_crown))),
                    (r_top - 0.004, max(z_slot_top + 0.005, z_crown)),
                    (r_mid + (r_top - r_mid) * 0.42, z_out_w),
                    (r_mid + (r_top - r_mid) * 0.12, z_out_w - 0.0032 * wing_step),
                    (r_bot + 0.006, z_out_w - 0.002),
                    (r_bot,         z_out_w - 0.010),
                    (r_bot,         z_slot_w + 0.004),
                ]
            else:
                z_slot_w = -(zh_slot + 0.003)
                z_slot_top = z_slot_w - dz_top_open
                # Solid inner body (0.49 + 0.40) so inner circular piston bosses sit subtly +3.8mm proud!
                z_in_w = -(zh_slot + spec["jaw_in_t"] * (0.49 + 0.40 * (max(0.0, 1.0 - (s ** 4)) ** 0.48)) + dome * 0.22)
                z_crown = z_in_w + 0.0065
                sec = [
                    (r_bot + 0.003, z_slot_w),
                    (r_bot,         z_slot_w - 0.004),
                    (r_bot,         z_in_w + 0.012),
                    (r_bot + 0.006, z_in_w + 0.003),
                    (r_mid - 0.002, z_in_w),
                    (r_mid + (r_top - r_mid) * 0.45, z_in_w + 0.002),
                    (r_top - 0.004, min(z_slot_top - 0.005, z_crown)),
                    (r_top + 0.001, 0.5 * (z_slot_top + min(z_slot_top - 0.006, z_crown))),
                    (r_top,         z_slot_top - 0.004),
                    (r_top - 0.005, z_slot_top),
                    (r_mid + 0.006, z_slot_w),
                ]
            rings.append([arc_pt(th, rr, zz) for (rr, zz) in sec])
        _loft_closed_xform(bm, rings, mat_red, transform, smooth=True)

    # -------------------------------------------------------------------------
    # 1A. EXACT ~65-DEGREE EXPOSED CIRCULAR CAST PISTON BOSSES (6 FRONT / 4 REAR!)
    #     Analytically positioned relative to `_crescent_r_hi(s)` using:
    #       r_center = r_hi(s) - rcyl * cos(theta_exp / 2)
    #     Measured directly on oem_front_6pot_02 & oem_rear_4pot_01 pixel grids:
    #       - Front 6-pot: center theta=66 deg (R=24.5mm, h=4.0mm, w=26.7mm),
    #                      flanks theta=62 deg (R=22.0mm, h=3.1mm, w=22.7mm)
    #       - Rear 4-pot : left/right theta=66 deg (R=23.2mm, h=3.7mm, w=25.3mm),
    #                      plus ~3.8mm twin lower semicircular bell arcs peeking under shield!
    # -------------------------------------------------------------------------
    if n_pist == 3:
        cyl_specs = (
            (-0.52, 0.0220, 62.0),
            ( 0.00, 0.0245, 66.0),
            (+0.52, 0.0220, 62.0),
        )
    else:
        cyl_specs = (
            (-0.34, 0.0232, 66.0),
            (+0.34, 0.0232, 66.0),
        )
    z_cyl_out_root = zh_slot + spec["jaw_out_t"] * 0.56
    # Crisp +4.8mm sculpted relief above outer shoulder (0.76x), cleanly behind PORSCHE face (0.96..1.04x)!
    z_cyl_out_cap  = zh_slot + spec["jaw_out_t"] * 0.87
    z_cyl_in_root  = -(zh_slot + spec["jaw_in_t"] * 0.62)
    z_cyl_in_cap   = -(zh_slot + spec["jaw_in_t"] * 0.93)
    for cs_p, rcyl, theta_exp_deg in cyl_specs:
        r_hi_at_p = _crescent_r_hi(cs_p, r_mid, r_out, n_pist)
        # Note: outer crescent upper fillet pulls the visible bright crease line ~1.2mm radially inward of r_hi_at_p
        r_edge_vis = r_hi_at_p - 0.0012
        rp_c = r_edge_vis - rcyl * math.cos(math.radians(theta_exp_deg * 0.5))
        cx_p, cy_p, _ = arc_pt(cs_p * arc, rp_c, 0.0)
        _add_cast_piston_housing(bm, cx_p, cy_p, z_cyl_out_root, z_cyl_out_cap, rcyl, mat_red, transform, nseg=40)
        # Inner jaw face uses slightly higher center matching oem_front_6pot_04 / oem_rear_4pot_02!
        cx_pi, cy_pi, _ = arc_pt(cs_p * arc, rp_c + 0.0045, 0.0)
        _add_cast_piston_housing(bm, cx_pi, cy_pi, z_cyl_in_root, z_cyl_in_cap, rcyl * 1.03, mat_red, transform, nseg=40)

    # -------------------------------------------------------------------------
    # 1B. SEPARATE SMOOTH-FILLETED RAISED OUTER CRESCENT "PORSCHE" SHIELD PLATE!
    # -------------------------------------------------------------------------
    _add_outer_crescent_fascia(bm, r_in, r_out, arc, zh_slot, spec["jaw_out_t"], mat_red, transform, n_pist=n_pist)

    # 1C. CLEAN DEAD-HORIZONTAL CONTINUOUS CAST FLUID-GALLERY WEB ALONG INNER FACE (`oem_front_6pot_04`!)
    #     Runs horizontally in Cartesian (x, y) — NOT sloping diagonally along the polar arc!
    if spec["asymmetric_ear"]:
        x_gal_max = r_mid * math.sin(0.72 * arc)
        y_gal_base = r_mid * math.cos(0.32 * arc) - 0.011
        rib_rings = []
        for j in range(29):
            u_g = j / 28.0
            s_g = 2.0 * u_g - 1.0
            x_g = s_g * x_gal_max
            # Smooth gentle horizontal wave peaking slightly over the center arch (matching oem_front_6pot_04!)
            y_gc = y_gal_base + 0.0055 * math.exp(-(s_g / 0.45) ** 2)
            t_end_g = min(1.0, (1.0 - abs(s_g)) / 0.12)
            end_g = math.sin(0.5 * math.pi * max(0.0, t_end_g))
            half_h_g = 0.0095 * (0.55 + 0.45 * end_g)
            z_r0 = z_in_min + 0.014
            z_r1 = z_in_min - 0.0025 * end_g
            sec_r = [
                (x_g, y_gc - half_h_g, z_r0),
                (x_g, y_gc + half_h_g, z_r0),
                (x_g, y_gc + half_h_g * 0.84, 0.5 * (z_r0 + z_r1)),
                (x_g, y_gc + half_h_g * 0.56, z_r1),
                (x_g, y_gc - half_h_g * 0.56, z_r1),
                (x_g, y_gc - half_h_g * 0.84, 0.5 * (z_r0 + z_r1)),
            ]
            rib_rings.append(sec_r)
        _loft_closed_xform(bm, rib_rings, mat_red, transform, smooth=True)

    # -------------------------------------------------------------------------
    # 2. ARCHITECTURAL 2-TIER CROSS-BRIDGES + TRUE ROUNDED STADIUM/OVAL 3-WINDOW COLLARS!
    #    Eliminates sharp 90-degree rectangular holes completely:
    #      - Front 6-pot: wide barrel-oval center window + rounded D-stadium outer windows (`03_left_top_3windows`)
    #      - Rear 4-pot : tall narrow semicircular pill center window + rounded stadium outer windows (`03_top_3windows`)
    # -------------------------------------------------------------------------
    bs_mid = spec["bridge_s"]
    bridge_cfg = (
        (-0.85, True,  None),
        (-bs_mid, False, (0.0, 0.5)),    # Left bridge spine: "991.351.423" cast relief
        (+bs_mid, False, (0.5, 1.0)),    # Right bridge spine: "brembo" cast relief
        (+0.85, True,  None),
    )
    z_bridge_in = z_in_min + 0.011
    z_bridge_out = zh_slot + spec["jaw_out_t"] * 0.56

    r_b_central = max(r_out - 0.0125, r_clear + 0.0088 + 0.0015) if r_clear > 0.0 else (r_out - 0.0125)
    for bs, is_end, stamp_uv in bridge_cfg:
        th_b = bs * arc
        bh = (0.010 if r_clear > 0.0 else 0.0155) if is_end else 0.0088
        r_b_raw = r_out - ((0.015 if r_clear > 0.0 else 0.021) if is_end else 0.0125)
        r_b = max(r_b_raw, r_clear + bh + 0.0015) if r_clear > 0.0 else r_b_raw
        bw = (0.022 if is_end else (spec["bridge_w"] * 0.78)) * 0.5
        zb0 = z_bridge_in + (0.009 if is_end else 0.0)
        zb1 = z_bridge_out - (0.008 if is_end else 0.0)
        _add_architectural_bridge(bm, th_b, r_b, zb0, zb1, bw, bh, mat_red, transform, is_end=is_end)

        # Crisp embossed cast relief strip along flat top of central bridge spine!
        if stamp_uv is not None and mat_stamp is not None:
            u_s0, u_s1 = stamp_uv
            r_st = r_b + bh + 0.0046
            hw_st = bw * 0.38
            ct, st = math.cos(th_b), math.sin(th_b)
            z_s0 = zb0 + (zb1 - zb0) * 0.14
            z_s1 = zb0 + (zb1 - zb0) * 0.86
            p00 = (r_st * st - hw_st * ct, r_st * ct + hw_st * st, z_s0)
            p10 = (r_st * st - hw_st * ct, r_st * ct + hw_st * st, z_s1)
            p11 = (r_st * st + hw_st * ct, r_st * ct - hw_st * st, z_s1)
            p01 = (r_st * st + hw_st * ct, r_st * ct - hw_st * st, z_s0)
            vs = [bm.verts.new(transform @ Vector(pt)) for pt in (p00, p10, p11, p01)]
            f_st = bm.faces.new(vs)
            f_st.material_index = mat_stamp
            f_st.smooth = False
            for lp, uv in zip(f_st.loops, ((u_s0, 0.0), (u_s1, 0.0), (u_s1, 1.0), (u_s0, 1.0))):
                lp[uv_layer].uv = uv

        # End-cap sculptural details (corner dimples & crisp wedge flutes seen in 03_top_3windows.jpg!)
        if is_end:
            for z_dim in (zb0 + 0.012, zb1 - 0.012):
                p_d0 = arc_pt(th_b + (0.05 if bs > 0 else -0.05), r_b + bh - 0.002, z_dim)
                p_d1 = arc_pt(th_b + (0.05 if bs > 0 else -0.05), r_b + bh + 0.002, z_dim)
                _cyl_xform(bm, p_d0, p_d1, 0.0052, 0.0044, mat_well, transform, nseg=14)
            px_f, py_f, _ = arc_pt(th_b + (0.03 if bs > 0 else -0.03), r_b + bh + 0.001, 0.0)
            _local_box(bm, px_f, py_f, 0.0, 0.009, 0.0032, 0.0085, 0.0010, mat_red, transform, cuts=1, rot_z=-th_b)

    # 2B. TRUE CURVED STADIUM / BARREL-OVAL CAST WINDOW COLLARS FRAMING ALL 3 PAD CUTOUTS!
    #     Now 100% EXPOSED inside the opened upper jaw throat (z_slot_top = ±31..34mm) so EVERY corner
    #     is a bold, glossy, unmistakable curved stadium/oval cast rim matching real OEM Top photos!
    r_w_bot = r_b_central - 0.0080
    r_w_top = r_b_central + 0.0090
    hz_open = zh_slot + (0.0145 if n_pist == 3 else 0.0135)
    if n_pist == 3:
        # Front 6-pot (`oem_front_6pot_03_left_top_3windows`):
        #   - Center window: wide barrel-oval (hx=20mm, hz=30.5mm, BIG r=14.5mm corner curves + outward bow!)
        #   - Outer windows: rounded D-stadium cutouts (hx=15.5mm, hz=27.5mm, r=11.0mm corner curves!)
        c_hx_out = bs_mid * arc * r_b_central + 0.003
        _add_curved_window_collar(
            bm, 0.0, r_w_bot, r_w_top,
            hx_in=0.0195, hz_in=hz_open - 0.0035, rc_in=0.0145,
            hx_out=c_hx_out, hz_out=hz_open + 0.014,
            mat_red=mat_red, transform=transform, bow_x=0.0042,
        )
        for s_ow in (-0.545, +0.545):
            o_hx_out = 0.30 * arc * r_b_central
            _add_curved_window_collar(
                bm, s_ow * arc, r_w_bot, r_w_top - 0.0012,
                hx_in=0.0155, hz_in=hz_open - 0.0055, rc_in=0.0110,
                hx_out=o_hx_out, hz_out=hz_open + 0.013,
                mat_red=mat_red, transform=transform, bow_x=0.0012,
            )
    else:
        # Rear 4-pot (`oem_rear_4pot_03_top_3windows`):
        #   - Center window: tall narrow FULL-SEMICIRCLE PILL SLOT (hx=10.8mm, hz=28.0mm, rc=10.4mm!)
        #   - Outer windows: tall rounded-stadium slots (hx=13.5mm, hz=25.5mm, rc=9.8mm!)
        c_hx_out = bs_mid * arc * r_b_central + 0.003
        _add_curved_window_collar(
            bm, 0.0, r_w_bot, r_w_top,
            hx_in=0.0108, hz_in=hz_open - 0.0020, rc_in=0.0104,
            hx_out=c_hx_out, hz_out=hz_open + 0.014,
            mat_red=mat_red, transform=transform, bow_x=0.0,
        )
        for s_ow in (-0.54, +0.54):
            o_hx_out = 0.295 * arc * r_b_central
            _add_curved_window_collar(
                bm, s_ow * arc, r_w_bot, r_w_top - 0.0010,
                hx_in=0.0135, hz_in=hz_open - 0.0040, rc_in=0.0098,
                hx_out=o_hx_out, hz_out=hz_open + 0.013,
                mat_red=mat_red, transform=transform, bow_x=0.0,
            )

    # Subtle smoothly-rounded wear-sensor V-notch lip strictly flush along top inner rail (no protruding LEGO teeth!)
    for d_sn in (-0.0072, +0.0072):
        _local_box(bm, d_sn, r_w_top - 0.001, z_bridge_in + 0.002, 0.0032, 0.0032, 0.0042, 0.0014, mat_red, transform, cuts=2)

    # -------------------------------------------------------------------------
    # 3. CLEAN SCULPTED RADIAL MOUNTING LEGS, TWO-TONE STEEL BOLT BORES & FLUSH TOP `MADE IN ITALY` TAB
    # -------------------------------------------------------------------------
    if spec["asymmetric_ear"]:
        ear_specs = [
            (-0.74 * side_sign, spec["ear_drop"], True),
            (+0.28 * side_sign, 0.004, False),
        ]
    else:
        ear_specs = [
            (-0.62 * side_sign, spec["ear_drop"], True),
            (+0.62 * side_sign, spec["ear_drop"], True),
        ]
    for es, edrop, is_tall in ear_specs:
        th_e = es * arc
        ex_e = r_in * math.sin(th_e)
        ey_top = r_out * math.cos(th_e) - 0.010
        ey_bot = r_in * math.cos(th_e) - edrop
        ez_m = z_in_min + 0.011
        if is_tall and edrop > 0.001:
            # Smooth-tapered cast mounting pillar leg (no clunky stacked boxes!) + flat machined foot pad!
            leg_h = max(0.018, (r_mid * math.cos(th_e) - 0.010) - ey_bot)
            _local_box(bm, ex_e, ey_bot + 0.5 * leg_h, ez_m + 0.002, 0.0155, 0.5 * leg_h, 0.0150,
                       0.0062, mat_red, transform, cuts=3, rot_z=0.0)
            _local_box(bm, ex_e, ey_bot + 0.0015, ez_m + 0.002, 0.0142, 0.0018, 0.0140, 0.0008, MAT_FORGED_ALU, transform, cuts=1)
        # Prominent machined two-tone steel radial mounting bolt sleeve visible from top view (`03_left_top_3windows`!)
        _cyl_xform(bm, (ex_e, ey_top - 0.018, ez_m - 0.003), (ex_e, ey_top + 0.0038, ez_m - 0.003),
                   0.0135, 0.0128, mat_red, transform, nseg=24)
        _cyl_xform(bm, (ex_e, ey_top + 0.001, ez_m - 0.003), (ex_e, ey_top + 0.0056, ez_m - 0.003),
                   0.0102, 0.0096, MAT_DARK_STEEL, transform, nseg=22)
        _cyl_xform(bm, (ex_e, ey_top + 0.003, ez_m - 0.003), (ex_e, ey_top + 0.0064, ez_m - 0.003),
                   0.0078, 0.0078, MAT_FORGED_ALU, transform, nseg=20)
        _cyl_xform(bm, (ex_e, ey_top + 0.004, ez_m - 0.003), (ex_e, ey_top + 0.0072, ez_m - 0.003),
                   0.0056, 0.0056, MAT_CAVITY, transform, nseg=18)

    # Flush top-edge `MADE IN ITALY` cast rim tab behind bolt bore (clean in Top view, zero floating block in Rear view!)
    if spec["asymmetric_ear"]:
        th_it = (+0.28 * side_sign) * arc
        ix_it = r_in * math.sin(th_it)
        iy_it = r_out * math.cos(th_it) - 0.013
        _local_box(bm, ix_it, iy_it, z_in_min + 0.001, 0.0155, 0.0052, 0.0072, 0.0024, mat_red, transform, cuts=2)
    else:
        _local_box(bm, 0.0, r_out - 0.011, z_in_min + 0.001, 0.0125, 0.0055, 0.0060, 0.0024, mat_red, transform, cuts=2)

    # -------------------------------------------------------------------------
    # 4. DEAD-HORIZONTAL CRISP WHITE "PORSCHE" WORDMARK CENTERED ON TAUT CRESCENT SHIELD (+Z)
    # -------------------------------------------------------------------------
    lw_half = spec["logo_w"] * 0.5
    lh_half = spec["logo_h"] * 0.5
    y_logo_c = r_mid - (0.0068 if n_pist == 3 else 0.0052)
    n_lg = 16
    v_bot, v_top = [], []
    for j in range(n_lg + 1):
        u = j / n_lg
        x_cur = -lw_half + 2.0 * lw_half * u
        th_loc = math.atan2(x_cur, y_logo_c)
        s_loc = max(-0.79, min(0.79, th_loc / arc))
        t_end = min(1.0, (0.81 - abs(s_loc)) / 0.09)
        end_h = math.sin(0.5 * math.pi * max(0.0, t_end))
        # Exact surface Z of our crisp raised crescent shield + 1.8mm clean proud offset (0 Z-fighting!)
        z_surf = zh_slot + spec["jaw_out_t"] * (0.96 + 0.08 * math.cos(0.5 * math.pi * (s_loc / 0.84))) * (0.86 + 0.14 * end_h) + 0.0018
        v_bot.append(bm.verts.new(transform @ Vector((x_cur, y_logo_c - lh_half, z_surf))))
        v_top.append(bm.verts.new(transform @ Vector((x_cur, y_logo_c + lh_half, z_surf))))
    for j in range(n_lg):
        u0, u1 = j / n_lg, (j + 1) / n_lg
        f = bm.faces.new((v_bot[j], v_bot[j + 1], v_top[j + 1], v_top[j]))
        f.material_index = mat_logo
        f.smooth = True
        for lp, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            lp[uv_layer].uv = uv

    # -------------------------------------------------------------------------
    # 5. RAZOR-CRISP COUNTERBORED 12-POINT FLANGED RED SPLINE BOLTS AT ALL 4 LOWER CORNERS
    # -------------------------------------------------------------------------
    for cs in (-0.75, +0.75):
        th_c = cs * arc
        r_c_b = r_in + 0.0065
        t_ec = min(1.0, (0.82 - abs(cs)) / 0.075)
        end_hc = math.sqrt(max(0.0, t_ec))
        z_out_c = zh_slot + spec["jaw_out_t"] * (0.94 + 0.11 * math.cos(0.5 * math.pi * (cs / 0.85))) * (0.84 + 0.16 * end_hc)
        ax_in = 0.50 + 0.50 * (max(0.0, 1.0 - (cs ** 4)) ** 0.48)
        z_in_c = -(zh_slot + spec["jaw_in_t"] * ax_in)
        _add_12pt_spline_bolt(bm, arc_pt(th_c, r_c_b, z_out_c), +1.0, 0.0148, 0.0076, mat_red, mat_well, transform)
        _add_12pt_spline_bolt(bm, arc_pt(th_c, r_c_b, z_in_c), -1.0, 0.0148, 0.0076, mat_red, mat_well, transform)

    # -------------------------------------------------------------------------
    # 6. CLEAN SCULPTED INNER FACE HYDRAULIC INLET BOSS & MACHINED THREAD SEAT (ZERO EXTRA BOXES!)
    # -------------------------------------------------------------------------
    inlet_s = +0.26 * side_sign if spec["asymmetric_ear"] else 0.0
    th_in = inlet_s * arc
    ix, iy, _ = arc_pt(th_in, r_mid - 0.006, 0.0)
    if spec["asymmetric_ear"]:
        # Authentic U-shaped rounded-bottom hydraulic inlet boss (`oem_front_6pot_04_left_inner_mount_ears`!)
        # Flat rounded top, full semicircular bottom wrapping the grey steel port ring — NO disconnected boxes!
        u_boss = []
        hw_u, hy_top = 0.0190, 0.0165
        for k in range(17):
            a = math.pi + math.pi * (k / 16.0)    # Semicircular bottom arc (-hw_u -> bottom -> +hw_u)
            u_boss.append((hw_u * math.cos(a), -0.0035 + hw_u * math.sin(a)))
        u_boss.extend([(hw_u, hy_top - 0.004), (hw_u - 0.004, hy_top), (-(hw_u - 0.004), hy_top), (-hw_u, hy_top - 0.004)])
        _add_extruded_2d_boss(bm, u_boss, ix, iy, z_in_min + 0.010, z_in_min - 0.0075, mat_red, transform, bevel_r=0.0036)
    else:
        # Rear 4-pot clean sculpted tapered-shield central hydraulic inlet boss (`oem_rear_4pot_02`!)
        # Smooth rounded-wing cross + softly tapered rounded tongue to lower M6 bore — ZERO blocky boxes!
        shield_2d = []
        # Bottom rounded tongue tip around lower bore (y = -0.025)
        for k in range(11):
            a = math.pi + math.pi * (k / 10.0)
            shield_2d.append((0.0095 * math.cos(a), -0.0215 + 0.0095 * math.sin(a)))
        # Right wing lobe -> top shoulder -> left wing lobe (CCW)
        shield_2d.extend([
            (0.0145, -0.004), (0.0285, -0.003), (0.0305, 0.003), (0.0285, 0.0095), (0.0165, 0.0110),
            (0.0155, 0.0195), (0.0115, 0.0235), (-0.0115, 0.0235), (-0.0155, 0.0195),
            (-0.0165, 0.0110), (-0.0285, 0.0095), (-0.0305, 0.003), (-0.0285, -0.003), (-0.0145, -0.004),
        ])
        _add_extruded_2d_boss(bm, shield_2d, ix, iy, z_in_min + 0.010, z_in_min - 0.0075, mat_red, transform, bevel_r=0.0034)
        _cyl_xform(bm, (ix, iy - 0.021, z_in_min - 0.004), (ix, iy - 0.021, z_in_min - 0.0092),
                   0.0042, 0.0042, MAT_CAVITY, transform, nseg=14)

    # Machined steel hydraulic fluid port insert (dark chamfered collar + bright machined seat + black bore)
    _cyl_xform(bm, (ix, iy, z_in_min - 0.003), (ix, iy, z_in_min - 0.0096), 0.0118, 0.0110, MAT_DARK_STEEL, transform, nseg=24)
    _cyl_xform(bm, (ix, iy, z_in_min - 0.007), (ix, iy, z_in_min - 0.0104), 0.0076, 0.0076, MAT_FORGED_ALU, transform, nseg=20)
    _cyl_xform(bm, (ix, iy, z_in_min - 0.008), (ix, iy, z_in_min - 0.0110), 0.0044, 0.0044, MAT_CAVITY, transform, nseg=16)

    # -------------------------------------------------------------------------
    # 7. DETAILED BRAKE PADS, 6/4 STEPPED ALUMINUM PISTONS W/ PLEATED DUST BOOTS,
    #    FOLDED-HOOK `+` BRONZE SPRINGS (FRONT) & H-BUTTERFLY CENTER PLATE (REAR)!
    # -------------------------------------------------------------------------
    pad_arc = arc * 0.68
    for z_pad_sign in (-1.0, +1.0):
        z_pad_c = z_pad_sign * (zh_slot + 0.0052)
        p_rings = []
        for j in range(13):
            th = -pad_arc + 2.0 * pad_arc * (j / 12.0)
            p_rings.append([
                arc_pt(th, r_in + 0.006, z_pad_c - 0.0038),
                arc_pt(th, r_out - 0.016, z_pad_c - 0.0038),
                arc_pt(th, r_out - 0.016, z_pad_c + 0.0038),
                arc_pt(th, r_in + 0.006, z_pad_c + 0.0038),
            ])
        _loft_closed_xform(bm, p_rings, mat_pad, transform, smooth=False)
        # Backing plate steel guide ears protruding into outer windows (`03_left_top_3windows`!)
        for ear_s in (-0.56, +0.56):
            ex_p, ey_p, _ = arc_pt(ear_s * arc, r_out - 0.015, 0.0)
            _local_box(bm, ex_p, ey_p, z_pad_sign * (zh_slot + 0.0075), 0.012, 0.0045, 0.0022, 0.0005, MAT_DARK_STEEL, transform, cuts=1, rot_z=-ear_s * arc)

        # Opposing stepped CNC aluminum pistons + twin-pleat black EPDM dust boots (coaxial with 6/4 housings!)
        pist_s = (-0.51, 0.0, +0.51) if n_pist == 3 else (-0.34, +0.34)
        for ps in pist_s:
            th_p = ps * arc
            r_p = (r_mid + 0.0065) if n_pist == 3 else (r_mid - 0.0008)
            p0 = arc_pt(th_p, r_p, z_pad_sign * (zh_slot + 0.004))
            p1 = arc_pt(th_p, r_p, z_pad_sign * (zh_slot + 0.010))
            p2 = arc_pt(th_p, r_p, z_pad_sign * (zh_slot + 0.014))
            p3 = arc_pt(th_p, r_p, z_pad_sign * (zh_slot + 0.019))
            _cyl_xform(bm, p0, p3, spec["piston_r"] * 0.88, spec["piston_r"] * 0.88, MAT_FORGED_ALU, transform, nseg=24)
            _cyl_xform(bm, p1, p2, spec["piston_r"] * 1.14, spec["piston_r"] * 1.00, mat_bleed, transform, nseg=24)
            _cyl_xform(bm, p2, p3, spec["piston_r"] * 1.10, spec["piston_r"] * 1.10, mat_bleed, transform, nseg=24)

    r_spr = max(r_out - 0.013, r_clear + 0.006) if r_clear > 0.0 else (r_out - 0.013)
    cx_s, cy_s, _ = arc_pt(0.0, r_spr, 0.0)
    if n_pist == 3:
        # Front 6-pot (`oem_front_6pot_03_left_top_3windows`): HORIZONTAL brushed-silver center anti-rattle
        # spring strap spanning LEFT-TO-RIGHT across the barrel-oval center window (wide open cavity above & below!)
        _local_box(bm, cx_s, cy_s, 0.0, 0.0255, 0.0018, 0.0068, 0.0005, MAT_STAINLESS, transform, cuts=1)
        for dt_x, dt_z in ((-0.0032, -0.0028), (+0.0032, +0.0028)):
            _local_box(bm, cx_s + dt_x, cy_s + 0.0026, dt_z, 0.0048, 0.0024, 0.0022, 0.0004, MAT_STAINLESS, transform, cuts=1)
        # Two outer folded-hook cross-shaped (`+`) brushed-bronze spring plates + domed rivet + pad guide pin!
        for ws in (-0.545, +0.545):
            th_w = ws * arc
            rw = r_spr + (0.002 if r_clear > 0.0 else -0.0015)
            wx, wy, _ = arc_pt(th_w, rw, 0.0)
            _local_box(bm, wx, wy, 0.0, 0.0068, 0.0018, zh_slot + 0.009, 0.0005, mat_bronze, transform, cuts=1, rot_z=-th_w)
            _local_box(bm, wx, wy, 0.0, 0.0185, 0.0018, 0.0066, 0.0005, mat_bronze, transform, cuts=1, rot_z=-th_w)
            # Downward folded retention hook tabs gripping outer & inner brake pad ears!
            for zs_h in (-(zh_slot + 0.0075), +(zh_slot + 0.0075)):
                hx_p, hy_p, _ = arc_pt(th_w, rw - 0.0050, 0.0)
                _local_box(bm, hx_p, hy_p, zs_h, 0.0066, 0.0052, 0.0015, 0.0004, mat_bronze, transform, cuts=1, rot_z=-th_w)
            _cyl_xform(bm, arc_pt(th_w, rw, 0.0), arc_pt(th_w, rw + 0.0038, 0.0), 0.0026, 0.0020, MAT_HARDWARE, transform, nseg=14)
            _cyl_xform(bm, arc_pt(th_w, rw + 0.002, -(zh_slot + 0.011)), arc_pt(th_w, rw + 0.002, +(zh_slot + 0.011)),
                       0.0022, 0.0022, MAT_HARDWARE, transform, nseg=12)
    else:
        # Rear 4-pot (`oem_rear_4pot_03`): sculpted butterfly H-clip w/ V-notched top & bottom ends!
        _local_box(bm, cx_s, cy_s, 0.0, 0.0096, 0.0018, 0.0115, 0.0005, MAT_DARK_STEEL, transform, cuts=1)
        for sx_b in (-0.0052, +0.0052):
            for sz_b in (-0.0135, +0.0135):
                _local_box(bm, cx_s + sx_b, cy_s, sz_b, 0.0042, 0.0018, 0.0052, 0.0008, MAT_DARK_STEEL, transform, cuts=1)
        for sx_sl, sz_sl in ((-0.0028, -0.0032), (+0.0028, +0.0032)):
            _local_box(bm, cx_s + sx_sl, cy_s + 0.0012, sz_sl, 0.0018, 0.0014, 0.0048, 0.0002, MAT_CAVITY, transform, cuts=1)

    # -------------------------------------------------------------------------
    # 8. MACHINED HEX BLEED NIPPLES W/ RIBBED RUBBER TETHER CAPS & TIGHT BENT CROSSOVER PIPE
    # -------------------------------------------------------------------------
    x_dir = spec["crossover_sign"] * side_sign
    th_bleed = -x_dir * arc * 0.85
    for z_bn in (zh_slot + 0.015, -(zh_slot + 0.017)):
        # Flat cast bleed-boss seating pad
        pbx, pby, _ = arc_pt(th_bleed, r_mid + 0.011, 0.0)
        _local_box(bm, pbx, pby, z_bn, 0.0085, 0.0085, 0.0075, 0.0015, mat_red, transform, cuts=1, rot_z=-th_bleed)
        p_b0 = arc_pt(th_bleed, r_mid + 0.012, z_bn)
        p_b1 = arc_pt(th_bleed - x_dir * 0.058, r_mid + 0.020, z_bn)
        p_b2 = arc_pt(th_bleed - x_dir * 0.105, r_mid + 0.028, z_bn)
        # Sharp 6-sided machined hex bleed screw base + collar
        _cyl_xform(bm, p_b0, p_b1, 0.0062, 0.0062, MAT_HARDWARE, transform, nseg=6)
        # Ribbed black EPDM dust boot + retention tether strap loop (`02_left_outer_porsche.jpg`!)
        _cyl_xform(bm, p_b1, p_b2, 0.0068, 0.0044, mat_bleed, transform, nseg=16)
        tether_pts = [
            transform @ Vector(arc_pt(th_bleed - x_dir * 0.032, r_mid + 0.016, z_bn)),
            transform @ Vector(arc_pt(th_bleed - x_dir * 0.020, r_mid + 0.030, z_bn)),
            transform @ Vector(arc_pt(th_bleed - x_dir * 0.055, r_mid + 0.032, z_bn)),
            transform @ Vector(arc_pt(th_bleed - x_dir * 0.068, r_mid + 0.022, z_bn)),
        ]
        add_tube_c(bm, tether_pts, 0.0018, mat_bleed, spline=True, nseg=8, caps=(True, True))

    # Crisp tightly bent glossy-red rigid steel crossover pipe + sharp hex flare nuts on flat bosses!
    th_x0 = x_dir * arc * 0.85
    th_x1 = x_dir * arc * 1.035
    r_pipe_mid = max(r_mid - 0.003, r_clear + 0.007) if r_clear > 0.0 else (r_mid - 0.003)
    pipe_pts = [
        transform @ Vector(arc_pt(th_x0, r_pipe_mid, zh_slot + 0.015)),
        transform @ Vector(arc_pt(th_x1, r_pipe_mid + 0.001, zh_slot + 0.014)),
        transform @ Vector(arc_pt(th_x1 + x_dir * 0.030, r_pipe_mid + 0.003, 0.0)),
        transform @ Vector(arc_pt(th_x1, r_pipe_mid + 0.001, -(zh_slot + 0.016))),
        transform @ Vector(arc_pt(th_x0, r_pipe_mid, -(zh_slot + 0.017))),
    ]
    add_tube_c(bm, pipe_pts, 0.0035, mat_red, spline=False, bend=0.007, nseg=16, caps=(True, True))
    for z_fn in (zh_slot + 0.015, -(zh_slot + 0.017)):
        _cyl_xform(bm, arc_pt(th_x0, r_pipe_mid, z_fn), arc_pt(th_x0 + x_dir * 0.060, r_pipe_mid, z_fn),
                   0.0064, 0.0064, MAT_HARDWARE, transform, nseg=6)


def build_canonical_caliper(kind: str, mats):
    spec = FRONT_CAL_P if kind == "front" else REAR_CAL_P
    bm = bmesh.new()
    r_c = 0.5 * (spec["r_inner"] + spec["r_outer"])
    M = Matrix((
        (1.0,  0.0,  0.0, 0.0),
        (0.0,  0.0, -1.0, 0.0),
        (0.0,  1.0,  0.0, -r_c),
        (0.0,  0.0,  0.0, 1.0),
    ))
    build_brake_caliper_into(bm, spec, M, side_sign=1.0, mat_stamp=MAT_BRIDGE_STAMP)
    nm = "Brake991__front_caliper_6pot_canonical" if kind == "front" else "Brake991__rear_caliper_4pot_canonical"
    # sharp_deg = 36.0 balances smooth liquid cast-metal fillets with razor-crisp machined hardware!
    return [finalize_part(nm, bm, mats, sharp_deg=36.0)]


def _build_real_3view_fit_specs(refs_dir: Path, fast: bool = False):
    specs = {
        "front": {
            "ref": str(refs_dir / "02_ref_front.png"),
            "az": (-6, -3, 0, 3, 6),
            "el": (4,) if fast else (0, 4, 8),
            "lens": (120,) if fast else (90, 120),
            "roll": (0,),
            "res": (320, 240),
        },
        "rear": {
            "ref": str(refs_dir / "01_ref_rear.png"),
            "az": (174, 177, 180, 183, 186),
            "el": (4,) if fast else (0, 4, 8),
            "lens": (120,) if fast else (90, 120),
            "roll": (0,),
            "res": (320, 240),
        },
        "top": {
            "ref": str(refs_dir / "05_ref_top.png"),
            "az": (0,),
            "el": (90,),
            "lens": (120,),
            "roll": (0, 90, 180, 270),
            "res": (320, 240),
        },
    }
    return specs


def _compose_caliper_studio_sheet(slug: str, refs_dir: Path, studio_dir: Path, fit_json: Path, out_jpg: Path):
    data = json.loads(fit_json.read_text(encoding="utf-8")) if fit_json.exists() else {}
    summ = data.get("_summary", {})
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)
        font_h = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
    except Exception:
        font = font_h = ImageFont.load_default()
    pairs = [
        ("front", "02_ref_front.png", "OUTER FACE (PORSCHE)"),
        ("rear",  "01_ref_rear.png",  "INNER MOUNTING FACE"),
        ("top",   "05_ref_top.png",   "TOP 3-WINDOW BRIDGES"),
    ]
    cw, ch = 480, 340
    pad, hdr_h = 12, 56
    W = len(pairs) * cw + (len(pairs) + 1) * pad
    H = hdr_h + 2 * (ch + 32) + 3 * pad
    canvas = Image.new("RGB", (W, H), (242, 244, 248))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, hdr_h], fill=(20, 24, 30))
    title = (
        f"FINAL V7 {slug} — Genuine OEM Real Photos (Top) vs Blender 4.3 Cycles AgX V7 (Bottom) | "
        f"mean_iou={summ.get('mean_iou', 0):.4f}  edge_f1={summ.get('mean_edge_f1', 0):.4f}"
    )
    draw.text((16, 15), title, fill=(255, 255, 255), font=font_h)
    for c, (vn, ref_fn, lbl) in enumerate(pairs):
        rec = data.get(vn, {})
        x0 = pad + c * (cw + pad)
        for row_idx, (img_p, caption, bg_col) in enumerate([
            (refs_dir / ref_fn, f"REAL OEM {lbl}", (234, 241, 250)),
            (studio_dir / f"studio_{vn}.png", f"MODEL V7 {lbl} | IoU={rec.get('iou', 0):.3f} EF1={rec.get('edge_f1', 0):.3f}", (232, 246, 236)),
        ]):
            y0 = hdr_h + pad + row_idx * (ch + 32 + pad)
            draw.rectangle([x0, y0, x0 + cw, y0 + ch + 30], fill=(255, 255, 255), outline=(195, 202, 212), width=2)
            if img_p.exists():
                im_raw = Image.open(img_p).convert("RGBA")
                bg_im = Image.new("RGBA", im_raw.size, (255, 255, 255, 255))
                im = Image.alpha_composite(bg_im, im_raw).convert("RGB")
                im_raw.close()
                im.thumbnail((cw - 12, ch - 10), Image.Resampling.LANCZOS)
                canvas.paste(im, (x0 + (cw - im.width) // 2, y0 + 5 + (ch - 10 - im.height) // 2))
                im.close()
            draw.rectangle([x0 + 1, y0 + ch, x0 + cw - 1, y0 + ch + 29], fill=bg_col)
            draw.text((x0 + 10, y0 + ch + 6), caption, fill=(22, 26, 32), font=font)
    canvas.save(out_jpg, quality=93)
    print("FINAL_CALIPER_STUDIO_SHEET", out_jpg)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    kind = argv[0] if len(argv) > 0 else "front"
    round_tag = argv[1] if len(argv) > 1 else "round_6_v3"
    mode = argv[2] if len(argv) > 2 else "all"

    slug = "22_front_caliper_6pot_991" if kind == "front" else "23_rear_caliper_4pot_991"
    refs_dir = STAGE2_ROOT / slug / "refs"
    out_dir = STAGE3_ROOT / slug
    round_dir = out_dir / round_tag
    round_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_caliper_materials()
    objs = build_canonical_caliper(kind, mats)

    if mode == "audit":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print("AUDIT_RESULT", json.dumps({
            "passed": rep["passed"], "triangles": rep["triangles"], "size_mm": rep["size_mm"],
            "floating_groups": rep["floating_groups"], "inverted_normals": rep["inverted_normals"],
            "non_manifold": rep.get("non_manifold", []),
        }))
        return

    if mode in ("fit", "fitfast"):
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} size_mm={rep['size_mm']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        specs = _build_real_3view_fit_specs(refs_dir, fast=(mode == "fitfast"))
        verts = gather_verts(objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"))
        compose_round_sheet(slug, round_tag, round_dir, out_dir / f"progress_{round_tag}.jpg")
        return

    if mode == "all":
        rep = audit_assembly(objs, out_dir=str(round_dir), gap_tol=0.012, symmetry_axis=None)
        print(f"AUDIT passed={rep['passed']} tris={rep['triangles']} size_mm={rep['size_mm']} floating={len(rep['floating_groups'])} inv={len(rep['inverted_normals'])} nm={len(rep.get('non_manifold', []))}")
        fit_json = round_dir / "camera_fit.json"
        if not fit_json.exists():
            specs = _build_real_3view_fit_specs(refs_dir, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=False)
            compose_round_sheet(slug, round_tag, round_dir, out_dir / f"progress_{round_tag}.jpg")
        studio_dir = out_dir / "final_studio_views_v7"
        studio_dir.mkdir(parents=True, exist_ok=True)
        with gpu_lock():
            verts = gather_verts(objs)
            setup_cycles(96, res=(960, 720))
            stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.68)
            views = load_fitted_views(str(round_dir), {}, margin=0.05, add_missing=True)
            floor_obj = bpy.data.objects.get("Floor")
            grid_obj = bpy.data.objects.get("Grid")
            for vn, (d, kw) in views.items():
                hide_bg = (vn in ("top", "bottom") or abs(float(d[2])) > 0.85 or float(d[2]) < 0.02)
                if floor_obj is not None:
                    floor_obj.hide_render = hide_bg
                if grid_obj is not None:
                    grid_obj.hide_render = hide_bg
                out_png = studio_dir / f"studio_{vn}.png"
                render_view(stage, verts, d, str(out_png), nogrid=True, **kw)
            if floor_obj is not None:
                floor_obj.hide_render = False
            if grid_obj is not None:
                grid_obj.hide_render = False
        _compose_caliper_studio_sheet(
            slug, refs_dir, studio_dir, round_dir / "camera_fit.json",
            out_dir / "00_FINAL_3view_Ref_vs_Cycles2K_V7.jpg",
        )
        print("RENDERED_CALIPER_STUDIO_V7", studio_dir)


if __name__ == "__main__":
    main()
