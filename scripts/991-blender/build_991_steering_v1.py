# -*- coding: utf-8 -*-
"""Build 2012/2013 Porsche 911 Carrera S (991.1) PR 840 Three-Spoke SportDesign Steering Wheel
with PDK Aluminum Shift Paddles (991.347.803.52 A34) & Round Leather Airbag (991.803.089.03 A34).

4 FlatSix-selectable OEM-bound objects exported in exact 1:1 991.1 Car Space (`int-steering-991.glb`),
mounted directly onto the LHD steering column axis `(0.33155, 0.820, 0.188)` at 18.0 deg tilt:
  1. `Steer991__sportdesign_rim`  (991.347.803.52 A34) : 370mm smooth black leather rim w/ 10-and-2 thumb bolsters
                                                          & rear molded hub housing / splined cast-aluminum shaft mount.
  2. `Steer991__spokes_bezel`     (991.347.803.52)     : Satin-silver 3-spoke center bezel ring, split 6-o'clock
                                                          trapezoid spoke window & recessed SPORT/SPORT PLUS display strips.
  3. `Steer991__pdk_paddles`      (991.347.803.52)     : Forged brushed-aluminum left '-' & right '+' PDK shift paddles
                                                          mounted behind the 9 & 3 o'clock spokes.
  4. `Steer991__airbag_crest`     (991.803.089.03 A34) : Round stitched black leather driver airbag pad w/ colored
                                                          recessed 3D Porsche Crest emblem & horn icon.

7-view quantitative fitting runs in canonical upright coordinates (0 deg tilt, +Z = driver front face,
-Z = rear hub face, +Y = 12 o'clock) against `13_sportdesign_steering_wheel/refs/`, then `all` mode
bakes 2K OptiX PBR textures and transforms the exported GLB to exact 1:1 991.1 Car Space!

CLI usage:
  blender.exe -b --factory-startup --python build_991_steering_v1.py -- <round_tag> <audit|fit|fitfast|all>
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
    add_lathe_c,
    add_rbox,
    cd,
    cmat,
    cp,
    finalize_part,
)
from stage3_common import (
    FLAT_SIX_991_DIR,
    STAGE2_ROOT,
    STAGE3_ROOT,
    audit_assembly,
    bake_export_and_render_7views,
    build_7view_fit_specs,
    compose_round_sheet,
    fit_views,
    gather_verts,
    setup_stage,
)

SLUG = "13_sportdesign_steering_wheel"
REFS_DIR = STAGE2_ROOT / SLUG / "refs"
OUT_DIR = STAGE3_ROOT / SLUG
EXPORT_GLB = FLAT_SIX_991_DIR / "int-steering-991.glb"
EXPORT_BLEND = BENCH_DIR / "int-steering-991-v1.blend"

# Material slot indices (0..7)
MAT_LEATHER_BLACK = 0     # Smooth matte-satin Porsche black leather (matches wheel & BR/970 upper dash)
MAT_SATIN_SILVER = 1      # Galvano brushed satin-silver spokes & bezel ring
MAT_PADDLE_ALU = 2        # Forged brushed metallic aluminum PDK shift paddles
MAT_HUB_POLYMER = 3       # Matte dark charcoal PA66 rear hub housing
MAT_GLOSS_WINDOW = 4      # Gloss black translucent SPORT / SPORT PLUS display strips
MAT_CAST_ALU = 5          # Raw cast aluminum rear splined steering shaft boss
MAT_CREST_GOLD = 6        # Porsche Crest gold frame & antlers
MAT_CREST_RED = 7         # Porsche Crest carmine red enamel stripes

# =============================================================================
# PARAMETRIC SPECIFICATION (measured from 13_sportdesign_steering_wheel/refs/
# split_manifest.json: front 300x300 -> 370mm OD; side 123x299 -> 152mm depth)
# Canonical local space: (0,0,0) = wheel rim center, +X = driver-right (-X_car),
# +Y = 12 o'clock up, +Z = driver-facing front!
# =============================================================================
P = {
    # Outer diameter 370 mm -> R_out = 0.185 m, rim radius ~16.5 mm -> R_ctr = 0.1685 m
    "rim_r": 0.1685,
    "rim_rx": 0.0160,         # Radial half-thickness (so outer radius = 0.1685 + 0.0160 = 0.1845 m)
    "rim_rz": 0.0176,         # Axial half-thickness (35.2 mm grip depth)
    "rim_z": 0.000,           # Rim plane Z = 0

    # Ergonomic Porsche 991.1 SportDesign hub vertical offset (-14 mm below rim center for unobstructed 5-dial view!)
    "hub_y": -0.014,

    # Dish & axial envelope (measured from 05_ref_top / 06_ref_bottom & 03_ref_left:
    # rim sits at ~36% from front face; bezel/airbag proud +0.046 m forward; rear hub to -0.078 m, shaft to -0.098 m)
    "bezel_r_out": 0.081,     # Outer radius of central silver bezel ring
    "bezel_r_in": 0.062,      # Inner radius framing round leather airbag
    "bezel_z_front": 0.036,   # Silver bezel front lip proud of rim plane
    "bezel_z_back": -0.008,   # Silver bezel rear transition into black hub

    "airbag_r": 0.0612,       # Circular black leather airbag pad radius
    "airbag_z_base": 0.024,
    "airbag_z_apex": 0.0465,  # Gently domed airbag front center

    # Rear matte-black hub housing (conical taper from bezel back to column interface)
    "hub_r_front": 0.082,
    "hub_r_mid": 0.070,
    "hub_r_rear": 0.056,      # Rear column shroud interface diameter ~112 mm
    "hub_z_rear": -0.078,     # Main polymer rear face
    "shaft_r": 0.016,         # Central splined steel/alu shaft collar stub
    "shaft_z_end": -0.098,    # Rearmost stub tip (total depth 0.0465 - (-0.098) = 0.1445 m!)

    # PDK forged aluminum shift paddles (behind 9 & 3 o'clock spokes)
    "pad_x_in": 0.074,        # Enters rear hub side smoothly
    "pad_x_out": 0.146,       # Outer blade tip (peeks visibly behind horizontal spokes!)
    "pad_y_lo": -0.056,       # Lower wing tip (relative to hub_y)
    "pad_y_hi": 0.052,        # Upper wing tip (relative to hub_y)
    "pad_z": -0.035,          # Behind rim & spoke plane (matches 03_left & 05_top!)

    # Exact 991.1 Car Space installation pose (console-steer-981.ts + CABIN_OFFSET (0, 0.115, -0.025))
    "car_center": (0.33155, 0.820, 0.188),
    "car_tilt_deg": 18.0,     # Steering column angle above horizontal
}


def build_steering_materials():
    """Build 8 calibrated Porsche 991.1 SportDesign interior materials (leather matches BR/970)."""
    return [
        # 0: Smooth black Porsche leather (matches existing BR/970 upper dash & steering leather)
        _make_oem_mat("Steer991_LeatherBlack", (0.024, 0.024, 0.026), (0.042, 0.043, 0.046), 0.01, 0.44, 0.56, 360.0, 0.05, 0.46),
        # 1: Satin Galvano Silver spokes & bezel ring (calibrated for Three.js studio env -> rich brushed alu, never chalky white!)
        _make_oem_mat("Steer991_SatinSilver", (0.44, 0.46, 0.49), (0.56, 0.58, 0.61), 0.84, 0.26, 0.36, 240.0, 0.03, 0.55),
        # 2: Forged brushed aluminum PDK shift paddles
        _make_oem_mat("Steer991_PaddleAlu", (0.50, 0.52, 0.55), (0.62, 0.64, 0.67), 0.86, 0.22, 0.32, 260.0, 0.03, 0.58),
        # 3: Matte dark charcoal polymer rear hub housing
        _make_oem_mat("Steer991_HubPolymer", (0.018, 0.019, 0.021), (0.030, 0.031, 0.034), 0.02, 0.52, 0.64, 280.0, 0.04, 0.45),
        # 4: Gloss black SPORT / SPORT PLUS display lens strips
        _make_oem_mat("Steer991_GlossWindow", (0.012, 0.013, 0.015), (0.020, 0.022, 0.025), 0.04, 0.12, 0.18, 120.0, 0.01, 0.62),
        # 5: Raw cast-aluminum splined rear boss
        _make_oem_mat("Steer991_CastAlu", (0.46, 0.48, 0.50), (0.58, 0.60, 0.62), 0.76, 0.34, 0.46, 200.0, 0.06, 0.52),
        # 6: Porsche Crest gold emblem frame
        _make_oem_mat("Steer991_CrestGold", (0.72, 0.54, 0.14), (0.86, 0.68, 0.22), 0.88, 0.18, 0.28, 160.0, 0.02, 0.60),
        # 7: Porsche Crest red enamel stripes
        _make_oem_mat("Steer991_CrestRed", (0.48, 0.03, 0.03), (0.62, 0.05, 0.05), 0.06, 0.16, 0.24, 120.0, 0.01, 0.58),
    ]


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _loft_closed_rings(bm, rings, mat_idx: int, close_u: bool = True, cap0: bool = False, cap1: bool = False):
    """Loft a list of vertex rings cleanly into quad faces with outward normals."""
    n_u = len(rings)
    n_v = len(rings[0])
    new_faces = []
    u_lim = n_u if close_u else n_u - 1
    for i in range(u_lim):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_u]
        for j in range(n_v):
            jn = (j + 1) % n_v
            new_faces.append(bm.faces.new((r0[j], r1[j], r1[jn], r0[jn])))
    if cap0 and not close_u:
        new_faces.append(bm.faces.new(list(reversed(rings[0]))))
    if cap1 and not close_u:
        new_faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = True
    return new_faces


def build_rim_and_rear_hub(mats):
    """Object 1: Steer991__sportdesign_rim — 370mm smooth black leather rim w/ 10-and-2 thumb bolsters,
    top 12-o'clock seam accents, sculpted rear matte-black hub housing, and cast-aluminum splined shaft boss."""
    bm = bmesh.new()
    R = P["rim_r"]
    rx0 = P["rim_rx"]
    rz0 = P["rim_rz"]
    n_theta = 96
    n_phi = 24

    # 1. Sculpted circular leather steering wheel rim with authentic 10-and-2 ergonomic thumb bolsters
    rings = []
    for i in range(n_theta):
        # theta=0 at 3 o'clock (+X), pi/2 at 12 o'clock (+Y), pi at 9 o'clock (-X), 3pi/2 at 6 o'clock (-Y)
        th = TAU * i / n_theta
        ct, st = math.cos(th), math.sin(th)

        # 10-and-2 thumb bolster swells centered at 2 o'clock (~30 deg) & 10 o'clock (~150 deg)
        deg = math.degrees(th) % 360.0
        d_2 = min(abs(deg - 30.0), 360.0 - abs(deg - 30.0))
        d_10 = min(abs(deg - 150.0), 360.0 - abs(deg - 150.0))
        bolster = math.exp(-((d_2 / 14.0) ** 2)) + math.exp(-((d_10 / 14.0) ** 2))

        # Slight subtle thickening at 9/3/6 spoke wrap zones
        d_9 = min(abs(deg - 180.0), 360.0 - abs(deg - 180.0))
        d_3 = min(abs(deg - 0.0), 360.0 - abs(deg - 0.0))
        d_6 = min(abs(deg - 270.0), 360.0 - abs(deg - 270.0))
        spoke_swell = 0.55 * (
            math.exp(-((d_3 / 11.0) ** 2))
            + math.exp(-((d_9 / 11.0) ** 2))
            + math.exp(-((d_6 / 14.0) ** 2))
        )

        # Cross-section ring: phi=0 outward (+radial), phi=pi/2 front (+Z), phi=pi inward (-radial)
        ring = []
        for j in range(n_phi):
            phi = TAU * j / n_phi
            cph, sph = math.cos(phi), math.sin(phi)
            # Thumb bolster bulges primarily INWARD (-radial, cph < 0) and slightly forward (+Z)
            inward = max(0.0, -cph)
            dr_bolster = bolster * (0.0052 * inward + 0.0012)
            dz_bolster = bolster * 0.0020 * (0.5 + 0.5 * sph)
            # Subtle inner seam recess at phi=pi (exact inner rim stitching line)
            seam = -0.0006 * math.exp(-(((phi - math.pi) / 0.22) ** 2))

            rad_off = (rx0 + 0.0014 * spoke_swell + seam) * cph - dr_bolster
            z_off = (rz0 + 0.0015 * spoke_swell) * sph + dz_bolster
            rr = R + rad_off
            ring.append(bm.verts.new(cp(rr * ct, rr * st, P["rim_z"] + z_off)))
        rings.append(ring)
    _loft_closed_rings(bm, rings, MAT_LEATHER_BLACK, close_u=True)

    # 2. Rear sculpted matte-black polymer hub shell tapering smoothly from center bezel to column collar
    hy0 = P["hub_y"]
    hub_stations = [
        (0.022, 0.077, 0.077, hy0),
        (0.004, 0.083, 0.081, hy0),
        (-0.016, 0.086, 0.079, hy0 - 0.002),
        (-0.036, 0.078, 0.072, hy0 - 0.003),
        (-0.058, 0.066, 0.063, hy0 - 0.002),
        (-0.074, 0.058, 0.056, hy0 - 0.001),
        (P["hub_z_rear"], 0.053, 0.052, hy0),
        (P["hub_z_rear"] - 0.002, 0.044, 0.044, hy0),
    ]
    n_h = 48
    h_rings = []
    for (zc, rx, ry, yc) in hub_stations:
        ring = []
        for k in range(n_h):
            ang = TAU * k / n_h
            ring.append(bm.verts.new(cp(rx * math.cos(ang), yc + ry * math.sin(ang), zc)))
        h_rings.append(ring)
    _loft_closed_rings(bm, h_rings, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)

    # 3. Rear black polymer spoke backings (solid tapered rear sleeves connecting hub -> 9/3/6 o'clock rim!)
    for sx in (-1.0, 1.0):
        sp_stations = [
            (sx * 0.062, hy0 + 0.004, -0.022, 0.034, 0.026),
            (sx * 0.095, hy0 + 0.002, -0.020, 0.028, 0.022),
            (sx * 0.126, hy0 + 0.000, -0.013, 0.023, 0.016),
            (sx * 0.154, hy0 - 0.002, -0.004, 0.018, 0.012),
            (sx * 0.166, hy0 - 0.003, -0.001, 0.015, 0.010),
        ]
        s_rings = []
        for (xc, yc, zc, hy, hz) in sp_stations:
            ring = []
            for k in range(16):
                ang = TAU * k / 16
                ca, sa = math.cos(ang), math.sin(ang)
                yy = yc + hy * math.copysign(abs(ca) ** 0.72, ca)
                zz = zc + hz * math.copysign(abs(sa) ** 0.72, sa)
                ring.append(bm.verts.new(cp(xc, yy, zz)))
            s_rings.append(ring)
        _loft_closed_rings(bm, s_rings, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)

    # Lower 6 o'clock rear spoke legs (twin struts + sculpted rear gusset framing lower trapezoid cutout!)
    # Matches 03_ref_left / 04_ref_right smooth continuous sweep from rear hub belly down to 6 o'clock rim!
    for sx in (-1.0, 1.0):
        leg_stations = [
            (sx * 0.036, hy0 - 0.052, -0.032, 0.016, 0.032),
            (sx * 0.032, hy0 - 0.088, -0.024, 0.014, 0.024),
            (sx * 0.027, hy0 - 0.122, -0.013, 0.013, 0.016),
            (sx * 0.023, -0.164,      -0.002, 0.011, 0.010),
        ]
        l_rings = []
        for (xc, yc, zc, hx, hz) in leg_stations:
            ring = []
            for k in range(14):
                ang = TAU * k / 14
                ca, sa = math.cos(ang), math.sin(ang)
                xx = xc + hx * math.copysign(abs(ca) ** 0.75, ca)
                zz = zc + hz * math.copysign(abs(sa) ** 0.75, sa)
                ring.append(bm.verts.new(cp(xx, yc, zz)))
            l_rings.append(ring)
        _loft_closed_rings(bm, l_rings, MAT_HUB_POLYMER, close_u=False, cap0=True, cap1=True)
    # Lower horizontal bridge closing rear 6-o'clock window at rim inner edge
    add_rbox(bm, 0.032, 0.011, 0.011, 0.003, cmat((0.0, -0.156, -0.005), (1, 0, 0), (0, 1, 0)), MAT_HUB_POLYMER, cuts=2)

    # 4. Rear Cast-Aluminum Splined Steering Shaft Plate & Protruding Stub Collar
    add_cyl(bm, cp(0.0, hy0, P["hub_z_rear"] + 0.004), cp(0.0, hy0, P["hub_z_rear"] - 0.005), 0.041, 0.039, MAT_CAST_ALU, nseg=36)
    add_lathe_c(
        bm,
        [
            (0.008, 0.0),
            (0.019, 0.0),
            (0.0185, 0.007),
            (0.0165, 0.011),
            (0.0160, 0.020),
            (0.0115, 0.020),
            (0.0105, 0.006),
            (0.008, 0.006),
        ],
        cp(0.0, hy0, P["hub_z_rear"] - 0.002), cd(0, 0, -1), MAT_CAST_ALU, nseg=28, closed=True,
    )
    for (bx, by) in ((-0.036, 0.034), (0.036, 0.034), (-0.036, -0.034), (0.036, -0.034)):
        add_cyl(bm, cp(bx, hy0 + by, P["hub_z_rear"] + 0.006), cp(bx, hy0 + by, P["hub_z_rear"] - 0.002), 0.0055, 0.0055, MAT_HUB_POLYMER, nseg=14)

    return finalize_part("Steer991__sportdesign_rim", bm, mats, sharp_deg=44.0)


def build_spokes_bezel(mats):
    """Object 2: Steer991__spokes_bezel (991.347.803.52) — Signature 991.1 PR 840 brushed Galvano-silver
    circular center bezel ring, left/right tapered flat spokes with recessed glossy-black SPORT / SPORT PLUS
    indicator strips, and wide split-trapezoid 6 o'clock spoke with open trapezoidal cutout."""
    bm = bmesh.new()
    hy0 = P["hub_y"]
    r_out = P["bezel_r_out"]
    r_in = P["bezel_r_in"]
    zf = P["bezel_z_front"]
    zb = P["bezel_z_back"]

    # 1. Signature conical satin-silver circular bezel ring framing the round leather airbag
    add_lathe_c(
        bm,
        [
            (r_in - 0.001, zf - 0.014),
            (r_in, zf - 0.001),
            (r_in + 0.0035, zf + 0.0020),
            (r_in + 0.0135, zf - 0.0025),
            (r_out - 0.002, zf - 0.014),
            (r_out, zb + 0.004),
            (r_out - 0.004, zb),
            (r_in + 0.002, zb + 0.006),
        ],
        cp(0.0, hy0, 0.0), cd(0, 0, 1), MAT_SATIN_SILVER, nseg=64, closed=True,
    )

    # 2. Left (-X) & Right (+X) tapered satin-silver horizontal spoke plates (9 & 3 o'clock)
    for sx in (-1.0, 1.0):
        stations = [
            (0.068, hy0 + 0.004, 0.028, 0.008, 0.036),
            (0.094, hy0 + 0.002, 0.024, 0.006, 0.031),
            (0.124, hy0 + 0.000, 0.019, 0.002, 0.025),
            (0.148, hy0 - 0.002, 0.014, -0.001, 0.021),
            (0.162, hy0 - 0.003, 0.010, -0.003, 0.019),
        ]
        rings = []
        for (xa, yc, z1, z0, hy) in stations:
            x = sx * xa
            ch = 0.0028
            pts_yz = [
                (yc - hy + ch, z1),
                (yc + hy - ch, z1),
                (yc + hy, z1 - ch),
                (yc + hy, z0 + ch),
                (yc + hy - ch, z0),
                (yc - hy + ch, z0),
                (yc - hy, z0 + ch),
                (yc - hy, z1 - ch),
            ]
            if sx < 0:
                pts_yz = list(reversed(pts_yz))
            rings.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in pts_yz])
        _loft_closed_rings(bm, rings, MAT_SATIN_SILVER, close_u=False, cap0=True, cap1=True)

        # Recessed glossy-black trapezoidal SPORT / SPORT PLUS / LAUNCH CONTROL indicator strip inlay (sleek OEM proportions!)
        win_stations = [
            (0.088, hy0 + 0.003, 0.0272, 0.0215, 0.0102),
            (0.118, hy0 + 0.001, 0.0218, 0.0165, 0.0082),
            (0.145, hy0 - 0.001, 0.0165, 0.0120, 0.0066),
        ]
        w_rings = []
        for (xa, yc, z1, z0, hy) in win_stations:
            x = sx * xa
            ch = 0.0012
            pts_yz = [
                (yc - hy + ch, z1),
                (yc + hy - ch, z1),
                (yc + hy, z1 - ch),
                (yc + hy, z0),
                (yc - hy, z0),
                (yc - hy, z1 - ch),
            ]
            if sx < 0:
                pts_yz = list(reversed(pts_yz))
            w_rings.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in pts_yz])
        _loft_closed_rings(bm, w_rings, MAT_GLOSS_WINDOW, close_u=False, cap0=True, cap1=True)

    # 3. Bottom 6 o'clock Split-Trapezoid Satin-Silver Spoke with Open Trapezoidal Window Cutout!
    for sx in (-1.0, 1.0):
        leg_s = [
            (sx * 0.034, hy0 - 0.062, 0.026, 0.007, 0.0130),
            (sx * 0.030, hy0 - 0.092, 0.022, 0.004, 0.0115),
            (sx * 0.026, hy0 - 0.122, 0.017, 0.001, 0.0105),
            (sx * 0.022, -0.158,      0.011, -0.002, 0.0098),
        ]
        rings = []
        for (xc, y, z1, z0, hx) in leg_s:
            ch = 0.0022
            pts_xz = [
                (xc - hx + ch, z1),
                (xc + hx - ch, z1),
                (xc + hx, z1 - ch),
                (xc + hx, z0 + ch),
                (xc + hx - ch, z0),
                (xc - hx + ch, z0),
                (xc - hx, z0 + ch),
                (xc - hx, z1 - ch),
            ]
            rings.append([bm.verts.new(cp(px, y, pz)) for (px, pz) in pts_xz])
        _loft_closed_rings(bm, rings, MAT_SATIN_SILVER, close_u=False, cap0=True, cap1=True)

    add_rbox(bm, 0.032, 0.0075, 0.0115, 0.0028, cmat((0.0, -0.154, 0.0065), (1, 0, 0), (0, 1, 0)), MAT_SATIN_SILVER, cuts=2)
    for sx in (-1.0, 1.0):
        add_rbox(bm, 0.0032, 0.007, 0.030, 0.0012,
                 cmat((sx * 0.0165, -0.122, 0.009), (1, 0, 0), (0, 1, 0)), MAT_HUB_POLYMER, cuts=1)

    return finalize_part("Steer991__spokes_bezel", bm, mats, sharp_deg=42.0)


def build_pdk_paddles(mats):
    """Object 3: Steer991__pdk_paddles (991.347.803.52 · PR 840) — Forged brushed-aluminum left '-' & right '+'
    PDK shift paddles mounted behind the 9 & 3 o'clock spokes."""
    bm = bmesh.new()
    hy0 = P["hub_y"]
    z_pad = P["pad_z"]

    for sx in (-1.0, 1.0):
        blade_stations = [
            (hy0 - 0.052, 0.125, 0.136, z_pad + 0.004, z_pad - 0.003),
            (hy0 - 0.038, 0.122, 0.142, z_pad + 0.005, z_pad - 0.004),
            (hy0 - 0.016, 0.116, 0.145, z_pad + 0.006, z_pad - 0.005),
            (hy0 + 0.006, 0.114, 0.146, z_pad + 0.006, z_pad - 0.005),
            (hy0 + 0.028, 0.116, 0.146, z_pad + 0.006, z_pad - 0.005),
            (hy0 + 0.048, 0.120, 0.144, z_pad + 0.005, z_pad - 0.004),
            (hy0 + 0.060, 0.125, 0.137, z_pad + 0.004, z_pad - 0.003),
        ]
        rings = []
        for (y, xi, xo, zf, zb) in blade_stations:
            dz_out = 0.004
            pts_xz = [
                (sx * xi, zf),
                (sx * xo, zf + dz_out),
                (sx * xo, zb + dz_out),
                (sx * xi, zb),
            ]
            if sx < 0:
                pts_xz = list(reversed(pts_xz))
            rings.append([bm.verts.new(cp(px, y, pz)) for (px, pz) in pts_xz])
        _loft_closed_rings(bm, rings, MAT_PADDLE_ALU, close_u=False, cap0=True, cap1=True)

        neck_stations = [
            (0.070, hy0 + 0.002, z_pad - 0.005, 0.018, 0.011),
            (0.094, hy0 + 0.002, z_pad - 0.002, 0.018, 0.009),
            (0.118, hy0 + 0.003, z_pad + 0.001, 0.019, 0.007),
            (0.128, hy0 + 0.003, z_pad + 0.002, 0.018, 0.006),
        ]
        n_rings = []
        for (xa, yc, zc, hy, hz) in neck_stations:
            x = sx * xa
            pts_yz = [
                (yc - hy, zc + hz),
                (yc + hy, zc + hz),
                (yc + hy, zc - hz),
                (yc - hy, zc - hz),
            ]
            if sx < 0:
                pts_yz = list(reversed(pts_yz))
            n_rings.append([bm.verts.new(cp(x, py, pz)) for (py, pz) in pts_yz])
        _loft_closed_rings(bm, n_rings, MAT_PADDLE_ALU, close_u=False, cap0=True, cap1=True)

        sym_x = sx * 0.133
        sym_y = hy0 + 0.046
        sym_z = z_pad + 0.0092
        add_rbox(bm, 0.0042, 0.0009, 0.0010, 0.0002, cmat((sym_x, sym_y, sym_z), (1, 0, 0), (0, 1, 0)), MAT_HUB_POLYMER, cuts=1)
        if sx > 0:
            add_rbox(bm, 0.0010, 0.0009, 0.0042, 0.0002, cmat((sym_x, sym_y, sym_z), (1, 0, 0), (0, 1, 0)), MAT_HUB_POLYMER, cuts=1)

    return finalize_part("Steer991__pdk_paddles", bm, mats, sharp_deg=42.0)


def build_airbag_crest(mats):
    """Object 4: Steer991__airbag_crest (991.803.089.03 A34) — Round stitched black leather driver airbag pad
    with subtle perimeter stitching groove & recessed 3D colored Porsche Crest emblem in the center."""
    bm = bmesh.new()
    hy0 = P["hub_y"]
    ra = P["airbag_r"]
    z0 = P["airbag_z_base"]
    za = P["airbag_z_apex"]

    prof = [
        (0.001, z0),
        (ra, z0),
        (ra, z0 + 0.008),
        (ra - 0.0015, z0 + 0.013),
        (ra - 0.0055, za - 0.0045),
        (ra - 0.0075, za - 0.0052),
        (ra - 0.0095, za - 0.0036),
        (ra * 0.65, za - 0.0015),
        (ra * 0.30, za - 0.0003),
        (0.001, za),
    ]
    add_lathe_c(bm, prof, cp(0.0, hy0, 0.0), cd(0, 0, 1), MAT_LEATHER_BLACK, nseg=64, cap0=True, cap1=True)

    zc = za + 0.0004
    shield_2d = [
        (-0.0125,  0.0165),
        ( 0.0000,  0.0175),
        ( 0.0125,  0.0165),
        ( 0.0132,  0.0040),
        ( 0.0112, -0.0065),
        ( 0.0062, -0.0138),
        ( 0.0000, -0.0178),
        (-0.0062, -0.0138),
        (-0.0112, -0.0065),
        (-0.0132,  0.0040),
    ]
    s_back = [bm.verts.new(cp(px, hy0 + py, zc - 0.0012)) for (px, py) in shield_2d]
    s_front = [bm.verts.new(cp(px * 0.94, hy0 + py * 0.94, zc + 0.0022)) for (px, py) in shield_2d]
    _loft_closed_rings(bm, [s_back, s_front], MAT_CREST_GOLD, close_u=False, cap0=True, cap1=True)

    for sy in (0.0092, 0.0042):
        add_rbox(bm, 0.0048, 0.0008, 0.0018, 0.0002, cmat((0.0056, hy0 + sy, zc + 0.0024), (1, 0, 0), (0, 1, 0)), MAT_CREST_RED, cuts=1)
    for sy in (-0.0022, -0.0072):
        add_rbox(bm, 0.0046, 0.0008, 0.0018, 0.0002, cmat((-0.0054, hy0 + sy, zc + 0.0024), (1, 0, 0), (0, 1, 0)), MAT_CREST_RED, cuts=1)
    add_rbox(bm, 0.0048, 0.0008, 0.0012, 0.0002, cmat((0.0056, hy0 + 0.0067, zc + 0.0024), (1, 0, 0), (0, 1, 0)), MAT_GLOSS_WINDOW, cuts=1)
    add_rbox(bm, 0.0046, 0.0008, 0.0012, 0.0002, cmat((-0.0054, hy0 - 0.0047, zc + 0.0024), (1, 0, 0), (0, 1, 0)), MAT_GLOSS_WINDOW, cuts=1)
    add_rbox(bm, 0.0036, 0.0010, 0.0048, 0.0004, cmat((0.0, hy0 + 0.0005, zc + 0.0026), (1, 0, 0), (0, 1, 0)), MAT_CREST_GOLD, cuts=1)
    add_rbox(bm, 0.0020, 0.0008, 0.0030, 0.0003, cmat((0.0, hy0 + 0.0005, zc + 0.0030), (1, 0, 0), (0, 1, 0)), MAT_GLOSS_WINDOW, cuts=1)
    add_rbox(bm, 0.0102, 0.0010, 0.0022, 0.0003, cmat((0.0, hy0 + 0.0134, zc + 0.0024), (1, 0, 0), (0, 1, 0)), MAT_CREST_GOLD, cuts=1)

    return finalize_part("Steer991__airbag_crest", bm, mats, sharp_deg=42.0)


def build_all():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_steering_materials()
    rim_obj = build_rim_and_rear_hub(mats)
    spokes_obj = build_spokes_bezel(mats)
    paddles_obj = build_pdk_paddles(mats)
    airbag_obj = build_airbag_crest(mats)
    return [rim_obj, spokes_obj, paddles_obj, airbag_obj], mats


def transform_objs_to_car_space(objs):
    """Apply rigid transform from canonical upright wheel coords (+Z=driver face, +X=driver right, +Y=up)
    to exact 1:1 991.1 Car Space (`car_center = (0.33155, 0.820, 0.188)`, tilted 18.0 deg upward toward driver)."""
    cx, cy, cz = P["car_center"]
    tilt = math.radians(P["car_tilt_deg"])
    ct, st = math.cos(tilt), math.sin(tilt)
    # In Car Space (+X Left, +Y Up, +Z Front):
    #   Canonical +X (driver's right, '+' paddle) -> Car (-1, 0, 0)
    #   Canonical +Y (12 o'clock up)              -> Car (0, +cos(18°), +sin(18°))
    #   Canonical +Z (toward driver front face)   -> Car (0, +sin(18°), -cos(18°))
    # Note: verify det([(-1,0,0), (0,ct,st), (0,st,-ct)]) = (-1)*(-ct^2 - st^2) = +1 (pure rigid rotation!)
    # Convert Car-space columns to Blender World via cp(x,y,z) = (x, -z, y):
    def cvec(x, y, z):
        return Vector((x, -z, y))

    # Canonical Blender coordinates used during build were also mapped via cp(xc, yc, zc) = (xc, -zc, yc),
    # so canonical (xc, yc, zc) = (bx, bz, -by)!
    # Thus for any vertex currently at Blender (bx, by, bz):
    #   xc = bx, yc = bz, zc = -by
    #   car_p = (cx, cy, cz) + xc*(-1,0,0) + yc*(0,ct,st) + zc*(0,st,-ct)
    #   bl_new = (car_p.x, -car_p.z, car_p.y)
    origin_bl = cvec(cx, cy, cz)
    col_x = cvec(-1.0, 0.0, 0.0)       # for xc = bx
    col_y = cvec(0.0, ct, st)          # for yc = bz
    col_z = cvec(0.0, st, -ct)         # for zc = -by

    # Build 4x4 matrix M such that M @ (bx, by, bz, 1) = origin_bl + bx*col_x + (-by)*col_z + bz*col_y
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
    """7-view fit specs matching 13_sportdesign_steering_wheel/refs/:
      - 02_ref_front.png : driver front view (+Z_car, az~0)
      - 01_ref_rear.png  : rear hub view (-Z_car, az~180)
      - 03_ref_left.png  : profile with rim on right, rear hub on left (az~-90)
      - 04_ref_right.png : profile with rim on left, rear hub on right (az~+90)
      - 05_ref_top.png   : top-down (el=+90, roll auto)
      - 06_ref_bottom.png: bottom-up (el=-90, roll auto)
      - 00_ref_45deg_hero.png: front-left 3/4 oblique (az~-45..+45)
    """
    hero_az = [-42, -34, -26, 26, 34, 42] if fast else list(range(-56, 60, 8))
    hero_el = (-6, 0, 8, 16) if fast else (-8, 0, 8, 16, 24)
    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az, hero_el_grid=hero_el)
    specs["left"]["az"] = (-96, -90, -84, 84, 90, 96)
    specs["right"]["az"] = (84, 90, 96, -96, -90, -84)
    if fast:
        for k in ("rear", "front", "left", "right"):
            specs[k]["el"] = (0,)
            specs[k]["lens"] = (120,)
        for k in ("top", "bottom"):
            specs[k]["el"] = (90,) if k == "top" else (-90,)
            specs[k]["lens"] = (120,)
    return specs


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    round_tag = argv[0] if len(argv) > 0 else "round_1"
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
            "symmetry": rep.get("symmetry"),
        }))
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

    if mode == "fast_export":
        # Export direct multi-material PBR GLB in exact 1:1 991.1 Car Space with a dedicated
        # recolorable `OEM991_Steer_Leather` slot on the rim & round airbag pad so Three.js can
        # dynamically match Luxor Beige, Espresso, Carrera Red, Yachting Blue, Agate Grey, etc.
        # while keeping the Galvano silver spokes, forged alu paddles, and colored Porsche Crest untouched!
        def _make_clean_pbr(name, base_rgba, metallic, roughness, clearcoat=0.0):
            m = bpy.data.materials.new(name=name)
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bsdf.inputs["Base Color"].default_value = base_rgba
            bsdf.inputs["Metallic"].default_value = metallic
            bsdf.inputs["Roughness"].default_value = roughness
            if "Coat Weight" in bsdf.inputs and clearcoat > 0.0:
                bsdf.inputs["Coat Weight"].default_value = clearcoat
                bsdf.inputs["Coat Roughness"].default_value = 0.06
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            return m

        clean_mats = [
            _make_clean_pbr("OEM991_Steer_Leather", (0.014, 0.014, 0.016, 1.0), 0.0, 0.54),
            _make_clean_pbr("OEM991_Silver_V08_SteerSpokes", (0.50, 0.52, 0.56, 1.0), 0.84, 0.28),
            _make_clean_pbr("OEM991_Silver_V08_PdkPaddles", (0.56, 0.58, 0.62, 1.0), 0.86, 0.24),
            _make_clean_pbr("OEM991_Trim_1E0_SteerHub", (0.015, 0.016, 0.018, 1.0), 0.02, 0.56),
            _make_clean_pbr("OEM991_Trim_PianoBlack_Display", (0.010, 0.011, 0.013, 1.0), 0.04, 0.14, clearcoat=0.8),
            _make_clean_pbr("OEM991_Silver_V08_CastBoss", (0.48, 0.50, 0.53, 1.0), 0.78, 0.36),
            _make_clean_pbr("OEM991_Steer_CrestGold", (0.76, 0.58, 0.15, 1.0), 0.88, 0.20, clearcoat=0.7),
            _make_clean_pbr("OEM991_Steer_CrestRed", (0.52, 0.03, 0.03, 1.0), 0.06, 0.18, clearcoat=0.9),
        ]
        for o in objs:
            while len(o.data.materials) < len(clean_mats):
                o.data.materials.append(None)
            for idx, cm in enumerate(clean_mats):
                o.data.materials[idx] = cm
        transform_objs_to_car_space(objs)
        EXPORT_GLB.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=str(EXPORT_GLB),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
        )
        print(f"EXPORTED_RECOLORABLE_STEER_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")
        return

    if mode == "all":
        fit_dir = OUT_DIR / round_tag
        if not (fit_dir / "camera_fit.json").exists():
            specs = _build_steer_fit_specs(REFS_DIR, fast=False)
            verts = gather_verts(objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(fit_dir), fast=False)
            compose_round_sheet(SLUG, round_tag, fit_dir, OUT_DIR / f"progress_{round_tag}.jpg")

        # 1. Bake 2K OptiX PBR textures & render 7-view canonical studio sheet (un-tilted)
        temp_glb = OUT_DIR / "int-steering-991-canonical.glb"
        bake_export_and_render_7views(
            slug=SLUG,
            objs=objs,
            proc_mats=mats,
            refs_dir=REFS_DIR,
            out_dir=OUT_DIR,
            fit_dir=fit_dir,
            export_glb_path=temp_glb,
            export_blend_path=EXPORT_BLEND,
            bake_res=2048,
            samples=96,
            symmetry_axis="X",
            gap_tol=0.012,
        )

        # 2. Re-open baked canonical GLB, apply exact 1:1 991.1 Car Space transform, and export production GLB!
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(temp_glb))
        imported = [o for o in bpy.data.objects if o.type == "MESH"]
        # Apply object transforms cleanly first, then transform mesh data to exact Car Space
        for o in imported:
            if o.matrix_world != Matrix.Identity(4):
                o.data.transform(o.matrix_world)
                o.matrix_world = Matrix.Identity(4)
                o.data.update()
        transform_objs_to_car_space(imported)
        EXPORT_GLB.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in imported:
            o.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=str(EXPORT_GLB),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
        )
        print(f"EXPORTED_CAR_SPACE_GLB {EXPORT_GLB} ({EXPORT_GLB.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
