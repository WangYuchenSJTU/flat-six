"""Parametric Porsche 911 Carrera S (991.1) Body-in-White (BIW) builder, clearance auditor & verifier.

Single source of truth: `data/seed/xray/biw-datums-991.json`
Reference sources:
- Measured shell envelope: `.local/flat-six/carrera-s-991-1.glb` (exact `prepareCarrera991()` space)
- Porsche 911 (991) Factory Service Manual: WM 5X00IN (p.1408-1622), WM 50/51/53, WM 4495TW (p.7391-7392)
- Real 991 BIW photo references: `C:/Users/Admin/Pictures/991_biw_real_refs/`
  (Porsche Newsroom bare-metal Rohkarosserie, 991 hybrid aluminum-steel EuroCarBody,
   Zuffenhausen Rohbau line, stripped 991 rotisserie & front/rear/underbody photos)

Modes (via `-- --mode <mode>`):
- `build`  : Build BIW + run geometry & shell-clearance audit + export `.local/garage-models/991/biw-991.glb`
- `render` : Build + audit + export + render 6-view standalone & ghost-shell overlay sheets to work dir
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

REPO = Path(__file__).resolve().parents[1]
DATUM_JSON = REPO / "data" / "seed" / "xray" / "biw-datums-991.json"
SHELL_GLB = REPO / ".local" / "flat-six" / "carrera-s-991-1.glb"
OUT_GLB = REPO / ".local" / "garage-models" / "991" / "biw-991.glb"
WORK_DIR = REPO / ".local" / "991-blender-work"
OUT_BLEND = WORK_DIR / "blends" / "biw_991.blend"
OUT_DIR = WORK_DIR / "biw_991_out"
SKILL_SCRIPTS = Path(
    os.environ.get(
        "BLENDER_REF_SKILL_SCRIPTS",
        str(Path.home() / ".gemini" / "config" / "skills" / "blender-ref-modeling" / "scripts"),
    )
)

if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))
import refmodel_toolkit as tk


# ---------------------------------------------------------------------------
# Coordinate conversion: Three.js car space (+X left, +Y up, +Z front, meters)
# -> Blender space (bx=+X, by=-Z, bz=+Y) so glTF Y-up export lands at identity.
# ---------------------------------------------------------------------------
def c2b(x: float, y: float, z: float) -> Vector:
    return Vector((x, -z, y))


def b2c(v: Vector) -> tuple[float, float, float]:
    return (float(v.x), float(v.z), float(-v.y))


# ---------------------------------------------------------------------------
# Procedural Packed Metallic PBR Textures for Porsche 991.1 Hybrid BIW
# (Packing real Albedo/Roughness/Normal textures ensures both Cycles AND Three.js
#  preserve full multi-material cast/extruded/sheet-Al & 22MnB5 boron-steel depth!)
# ---------------------------------------------------------------------------
def _make_tile_noise(size: int, seed: int, freq_x: int, freq_y: int) -> np.ndarray:
    """Periodic band-limited value noise in [0, 1] via FFT filtering."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((size, size))
    F = np.fft.rfft2(white)
    ky = np.fft.fftfreq(size)[:, None] * size
    kx = np.fft.rfftfreq(size)[None, :] * size
    # Gaussian low-pass filter (anisotropic if freq_x != freq_y for brushed metal)
    filt = np.exp(-0.5 * ((kx / max(freq_x, 1)) ** 2 + (ky / max(freq_y, 1)) ** 2))
    # Suppress DC
    filt[0, 0] = 0.0
    out = np.fft.irfft2(F * filt, s=(size, size))
    std = float(out.std()) + 1e-8
    out = np.clip(0.5 + 0.18 * (out / std), 0.0, 1.0)
    return out.astype(np.float32)


def _numpy_to_packed_image(name: str, rgba: np.ndarray, colorspace: str = "sRGB"):
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _build_metal_texture_set(
    prefix: str,
    base_rgb: tuple[float, float, float],
    rough_base: float,
    rough_amp: float,
    albedo_amp: float,
    bump_strength: float,
    aniso: tuple[int, int],
    seed: int,
    size: int = 256,
):
    n_fine = _make_tile_noise(size, seed, aniso[0], aniso[1])
    n_med = _make_tile_noise(size, seed + 17, max(12, aniso[0] // 2), max(12, aniso[1] // 2))
    n_mix = 0.78 * n_fine + 0.22 * n_med
    centered = (n_mix - 0.5) * 2.0  # [-1, 1]

    # Albedo (sRGB)
    alb = np.ones((size, size, 4), dtype=np.float32)
    for c in range(3):
        alb[:, :, c] = np.clip(base_rgb[c] + albedo_amp * centered, 0.04, 0.96)
    img_alb = _numpy_to_packed_image(f"{prefix}_albedo", alb, "sRGB")

    # Roughness (Non-Color)
    rval = np.clip(rough_base + rough_amp * (-centered), 0.10, 0.80)
    r_rgba = np.ones((size, size, 4), dtype=np.float32)
    r_rgba[:, :, 0] = rval
    r_rgba[:, :, 1] = rval
    r_rgba[:, :, 2] = rval
    img_rough = _numpy_to_packed_image(f"{prefix}_rough", r_rgba, "Non-Color")

    # Tangent-space Normal map (Non-Color)
    gx = (np.roll(n_mix, -1, axis=1) - np.roll(n_mix, 1, axis=1)) * bump_strength
    gy = (np.roll(n_mix, -1, axis=0) - np.roll(n_mix, 1, axis=0)) * bump_strength
    nz = np.ones_like(gx)
    inv_len = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    n_rgba = np.ones((size, size, 4), dtype=np.float32)
    n_rgba[:, :, 0] = np.clip(0.5 - gx * inv_len * 0.5, 0.0, 1.0)
    n_rgba[:, :, 1] = np.clip(0.5 - gy * inv_len * 0.5, 0.0, 1.0)
    n_rgba[:, :, 2] = np.clip(0.5 + nz * inv_len * 0.5, 0.0, 1.0)
    img_norm = _numpy_to_packed_image(f"{prefix}_norm", n_rgba, "Non-Color")
    return img_alb, img_rough, img_norm


def build_materials():
    """Authentic Porsche 991.1 hybrid aluminum-steel bare-metal PBR materials (crisp micro-grain, zero blotch)."""
    mats = {}
    # (base_rgb, metallic, rough_base, rough_amp, albedo_amp, bump_str, (fx, fy), seed)
    specs = {
        # High-pressure die-cast Al strut towers & rear engine cradle (warm satin-pewter fine die-cast grain)
        "BIW_CastAluminum": ((0.76, 0.74, 0.70), 0.85, 0.36, 0.040, 0.022, 0.95, (84, 84), 101),
        # Extruded Al front side rails, bumper beams & rocker sills (sleek directional mill-brushed satin Al)
        "BIW_ExtrudedAluminum": ((0.82, 0.84, 0.87), 0.90, 0.25, 0.032, 0.016, 0.55, (112, 22), 202),
        # Stamped Sheet Al frunk tub, firewall plenum & front arches (clean satin rolled sheet Al)
        "BIW_SheetAluminum": ((0.75, 0.78, 0.81), 0.82, 0.31, 0.032, 0.016, 0.48, (64, 64), 303),
        # Stamped High-Strength Steel floorpan, tunnel & rear bulkhead (crisp cool electro-galvanized steel)
        "BIW_HighStrengthSteel": ((0.58, 0.62, 0.67), 0.78, 0.35, 0.038, 0.020, 0.60, (56, 56), 404),
        # Hot-Formed 22MnB5 Ultra-High-Strength Boron Steel safety cell (sleek satin dark gunmetal-slate)
        "BIW_UltraHighStrength_22MnB5": ((0.39, 0.43, 0.50), 0.74, 0.32, 0.032, 0.018, 0.52, (60, 60), 505),
        # Anchor pad accent (unused on BIW meshes, kept for parity)
        "BIW_AnchorPad": ((0.85, 0.45, 0.12), 0.40, 0.35, 0.030, 0.015, 0.45, (48, 48), 606),
    }
    for name, (rgb, met, rb, ra, aa, bs, aniso, seed) in specs.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nodes = nt.nodes
        links = nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Metallic"].default_value = met

        img_alb, img_rough, img_norm = _build_metal_texture_set(
            name, rgb, rb, ra, aa, bs, aniso, seed, size=256
        )

        # Direct Principled BSDF wiring (glTF 2.0 exporter friendly, zero intermediate Mix nodes)
        tex_alb = nodes.new("ShaderNodeTexImage")
        tex_alb.image = img_alb
        links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

        tex_rough = nodes.new("ShaderNodeTexImage")
        tex_rough.image = img_rough
        links.new(tex_rough.outputs["Color"], bsdf.inputs["Roughness"])

        tex_norm = nodes.new("ShaderNodeTexImage")
        tex_norm.image = img_norm
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.16
        links.new(tex_norm.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mats[name] = m
    return mats


# ---------------------------------------------------------------------------
# Solid bmesh geometry primitives (always closed manifold, outward normals,
# triplanar UVs, and crisp angle-based smooth/sharp shading!)
# ---------------------------------------------------------------------------
def apply_box_uvs(bm: bmesh.types.BMesh, scale: float = 2.2):
    """Assign clean world-scale triplanar box-projected UVs to every loop."""
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def finalize_bmesh(bm: bmesh.types.BMesh, name: str, mat, col, smooth_deg: float = 34.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    apply_box_uvs(bm, scale=3.6)

    # Mark smooth vs sharp edges cleanly (keeps 100% manifold topology while exporting crisp normals!)
    thresh = math.radians(smooth_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = ang < thresh
        else:
            e.smooth = False
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def catmull_chain(pts_car: list[tuple[float, float, float]], segs_per_span: int = 4) -> list[tuple[float, float, float]]:
    """Centripetal-style smooth Catmull-Rom interpolation through 3D car-space control points."""
    n = len(pts_car)
    if n < 3 or segs_per_span <= 1:
        return list(pts_car)
    P = [Vector(p) for p in pts_car]
    ext = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(n - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        steps = segs_per_span if i < n - 2 else segs_per_span
        for s in range(steps):
            t = s / segs_per_span
            t2 = t * t
            t3 = t2 * t
            q = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append((float(q.x), float(q.y), float(q.z)))
    out.append(pts_car[-1])
    return out


def add_lofted_sections(
    bm: bmesh.types.BMesh,
    rings_car: list[list[tuple[float, float, float]]],
    cap_ends: bool = True,
):
    """Loft a closed solid along a sequence of ordered 3D cross-section rings (in car coords)."""
    n = len(rings_car[0])
    vert_rings = []
    for ring in rings_car:
        assert len(ring) == n
        vert_rings.append([bm.verts.new(c2b(*pt)) for pt in ring])
    bm.verts.ensure_lookup_table()
    for i in range(len(vert_rings) - 1):
        r0, r1 = vert_rings[i], vert_rings[i + 1]
        for j in range(n):
            jn = (j + 1) % n
            try:
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            except ValueError:
                pass
    if cap_ends and len(vert_rings) >= 2:
        try:
            bm.faces.new(list(reversed(vert_rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(vert_rings[-1])
        except ValueError:
            pass


def add_box_car(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    bevel: float = 0.0,
):
    """Add an axis-aligned solid box in car space [x0,x1] x [y0,y1] x [z0,z1]."""
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    if z0 > z1:
        z0, z1 = z1, z0
    if bevel > 0:
        b = min(bevel, abs(x1 - x0) * 0.3, abs(y1 - y0) * 0.3)

        def oct_ring(z):
            return [
                (x0 + b, y0, z),
                (x1 - b, y0, z),
                (x1, y0 + b, z),
                (x1, y1 - b, z),
                (x1 - b, y1, z),
                (x0 + b, y1, z),
                (x0, y1 - b, z),
                (x0, y0 + b, z),
            ]

        add_lofted_sections(bm, [oct_ring(z0), oct_ring(z1)], cap_ends=True)
    else:
        ring0 = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
        ring1 = [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        add_lofted_sections(bm, [ring0, ring1], cap_ends=True)


def add_trapezoid_bead_z(
    bm: bmesh.types.BMesh,
    cx: float,
    y_base: float,
    y_top: float,
    z0: float,
    z1: float,
    w_base: float,
    w_top: float,
    taper_z: float = 0.018,
):
    """Stamped longitudinal trapezoidal stiffening bead running along Z with smooth end ramps."""
    tz = min(taper_z, abs(z1 - z0) * 0.28)
    hb0, ht0 = w_base * 0.5, w_top * 0.5
    # 4 rings: z0 ramp start -> z0+tz full -> z1-tz full -> z1 ramp end
    y_mid = y_base + (y_top - y_base) * 0.15

    def ring(z, hb, ht, yt):
        return [
            (cx - hb, y_base, z),
            (cx + hb, y_base, z),
            (cx + ht, yt, z),
            (cx - ht, yt, z),
        ]

    rings = [
        ring(z0, hb0 * 0.82, ht0 * 0.72, y_mid),
        ring(z0 + tz, hb0, ht0, y_top),
        ring(z1 - tz, hb0, ht0, y_top),
        ring(z1, hb0 * 0.82, ht0 * 0.72, y_mid),
    ]
    add_lofted_sections(bm, rings, cap_ends=True)


def add_trapezoid_bead_x(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    cy: float,
    z_base: float,
    z_top: float,
    h_base: float,
    h_top: float,
    taper_x: float = 0.018,
):
    """Stamped horizontal stiffening bead running along X on a vertical (XY) bulkhead wall."""
    if x0 > x1:
        x0, x1 = x1, x0
    tx = min(taper_x, abs(x1 - x0) * 0.25)
    hb, ht = h_base * 0.5, h_top * 0.5
    z_mid = z_base + (z_top - z_base) * 0.15

    def ring(x, h0, h1, zt):
        return [
            (x, cy - h0, z_base),
            (x, cy + h0, z_base),
            (x, cy + h1, zt),
            (x, cy - h1, zt),
        ]

    rings = [
        ring(x0, hb * 0.8, ht * 0.7, z_mid),
        ring(x0 + tx, hb, ht, z_top),
        ring(x1 - tx, hb, ht, z_top),
        ring(x1, hb * 0.8, ht * 0.7, z_mid),
    ]
    add_lofted_sections(bm, rings, cap_ends=True)


def add_trapezoid_bead_y(
    bm: bmesh.types.BMesh,
    cx: float,
    y0: float,
    y1: float,
    z_base: float,
    z_top: float,
    w_base: float,
    w_top: float,
    taper_y: float = 0.016,
):
    """Stamped vertical stiffening bead running along Y on a vertical (XY) bulkhead wall."""
    if y0 > y1:
        y0, y1 = y1, y0
    ty = min(taper_y, abs(y1 - y0) * 0.25)
    wb, wt = w_base * 0.5, w_top * 0.5
    z_mid = z_base + (z_top - z_base) * 0.15

    def ring(y, w0, w1, zt):
        return [
            (cx - w0, y, z_base),
            (cx + w0, y, z_base),
            (cx + w1, y, zt),
            (cx - w1, y, zt),
        ]

    rings = [
        ring(y0, wb * 0.8, wt * 0.7, z_mid),
        ring(y0 + ty, wb, wt, z_top),
        ring(y1 - ty, wb, wt, z_top),
        ring(y1, wb * 0.8, wt * 0.7, z_mid),
    ]
    add_lofted_sections(bm, rings, cap_ends=True)


def rect_ring_xy(cx: float, cy: float, z: float, hx: float, hy: float, ch: float = 0.008):
    """Chamfered rectangular ring perpendicular to Z at (cx, cy, z)."""
    c = min(ch, hx * 0.4, hy * 0.4)
    return [
        (cx - hx + c, cy - hy, z),
        (cx + hx - c, cy - hy, z),
        (cx + hx, cy - hy + c, z),
        (cx + hx, cy + hy - c, z),
        (cx + hx - c, cy + hy, z),
        (cx - hx + c, cy + hy, z),
        (cx - hx, cy + hy - c, z),
        (cx - hx, cy - hy + c, z),
    ]


def _profile_oct(w: float, h: float, ch: float) -> list[tuple[float, float]]:
    hx, hy = w * 0.5, h * 0.5
    c = min(ch, hx * 0.4, hy * 0.4)
    return [
        (-hx + c, -hy),
        (hx - c, -hy),
        (hx, -hy + c),
        (hx, hy - c),
        (hx - c, hy),
        (-hx + c, hy),
        (-hx, hy - c),
        (-hx, -hy + c),
    ]


def _profile_channel(w: float, h: float, flute_depth: float = 0.010) -> list[tuple[float, float]]:
    """Extruded twin-ribbed aluminum impact beam cross-section (12 pts, concave front & rear flutes)."""
    hx, hy = w * 0.5, h * 0.5
    fd = min(flute_depth, hx * 0.38)
    fy = hy * 0.44
    return [
        (-hx * 0.82, -hy),
        (hx * 0.82, -hy),
        (hx, -hy * 0.78),
        (hx, -fy),
        (hx - fd, -fy * 0.65),
        (hx - fd, fy * 0.65),
        (hx, fy),
        (hx, hy * 0.78),
        (hx * 0.82, hy),
        (-hx * 0.82, hy),
        (-hx, hy * 0.78),
        (-hx, -hy * 0.78),
    ]


def _profile_hat(w: float, h: float, flange_w: float = 0.012, flange_t: float = 0.006) -> list[tuple[float, float]]:
    """Stamped hat-section cross-member profile (10 pts, wide spot-weld base flanges)."""
    hx, hy = w * 0.5, h * 0.5
    fw = flange_w
    ft = min(flange_t, h * 0.35)
    top_hx = max(hx * 0.68, 0.006)
    return [
        (-hx - fw, -hy),
        (hx + fw, -hy),
        (hx + fw, -hy + ft),
        (hx, -hy + ft),
        (top_hx, hy),
        (-top_hx, hy),
        (-hx, -hy + ft),
        (-hx - fw, -hy + ft),
    ]


def _profile_stepped_rail(w: float, h: float, flip_x: float = 1.0) -> list[tuple[float, float]]:
    """Stepped window-flange cant-rail / A-pillar structural cross-section (10 pts)."""
    hx, hy = w * 0.5, h * 0.5
    s = flip_x
    pts = [
        (-hx * 0.80, -hy),
        (hx * 0.88, -hy),
        (hx, -hy * 0.55),
        (hx, hy * 0.25),
        (hx * 0.52, hy * 0.48),
        (hx * 0.45, hy),
        (-hx * 0.62, hy),
        (-hx, hy * 0.55),
        (-hx, -hy * 0.55),
    ]
    if s < 0:
        pts = [(-u, v) for u, v in reversed(pts)]
    return pts


def swept_profile_var(
    bm: bmesh.types.BMesh,
    stations_car: list[tuple[float, float, float, float, float]],
    profile_fn,
    up_hint=(0.0, 1.0, 0.0),
    cap_ends: bool = True,
):
    """Sweep a parametric 2D profile (w, h) along 3D stations [(x, y, z, w, h), ...]."""
    pts = [Vector((s[0], s[1], s[2])) for s in stations_car]
    n_pts = len(pts)
    up = Vector(up_hint).normalized()
    rings = []
    for i, st in enumerate(stations_car):
        p = pts[i]
        w, h = st[3], st[4]
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = ((pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()).normalized()
        side = t.cross(up)
        if side.length < 1e-4:
            side = t.cross(Vector((1.0, 0.0, 0.0)))
        side.normalize()
        bn = side.cross(t).normalized()
        local_2d = profile_fn(w, h)
        ring = []
        for u, v in local_2d:
            q = p + side * u + bn * v
            ring.append((float(q.x), float(q.y), float(q.z)))
        rings.append(ring)
    add_lofted_sections(bm, rings, cap_ends=cap_ends)


def swept_beam(
    bm: bmesh.types.BMesh,
    centerline_car: list[tuple[float, float, float]],
    w: float,
    h: float,
    ch: float = 0.006,
    up_hint=(0.0, 1.0, 0.0),
):
    """Sweep a chamfered octagonal box beam along a 3D polyline in car coords."""
    stations = [(p[0], p[1], p[2], w, h) for p in centerline_car]
    swept_profile_var(bm, stations, lambda ww, hh: _profile_oct(ww, hh, ch), up_hint=up_hint)


def add_cylinder_y(bm: bmesh.types.BMesh, cx: float, cz: float, y0: float, y1: float, r: float, segs: int = 16):
    rb, rt = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        rb.append(bm.verts.new(c2b(cx + r * ca, y0, cz + r * sa)))
        rt.append(bm.verts.new(c2b(cx + r * ca, y1, cz + r * sa)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((rb[k], rb[kn], rt[kn], rt[k]))
    bm.faces.new(list(reversed(rb)))
    bm.faces.new(rt)


def add_cylinder_z(bm: bmesh.types.BMesh, cx: float, cy: float, z0: float, z1: float, r: float, segs: int = 12):
    if z0 > z1:
        z0, z1 = z1, z0
    r0, r1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        r0.append(bm.verts.new(c2b(cx + r * ca, cy + r * sa, z0)))
        r1.append(bm.verts.new(c2b(cx + r * ca, cy + r * sa, z1)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new(list(reversed(r0)))
    bm.faces.new(r1)


def add_cylinder_x(bm: bmesh.types.BMesh, x0: float, x1: float, cy: float, cz: float, r: float, segs: int = 12):
    if x0 > x1:
        x0, x1 = x1, x0
    r0, r1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        r0.append(bm.verts.new(c2b(x0, cy + r * ca, cz + r * sa)))
        r1.append(bm.verts.new(c2b(x1, cy + r * ca, cz + r * sa)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm.faces.new(list(reversed(r0)))
    bm.faces.new(r1)


def add_hollow_cylinder_y(
    bm: bmesh.types.BMesh,
    cx: float,
    cz: float,
    y0: float,
    y1: float,
    r_outer: float,
    r_inner: float,
    segs: int = 28,
):
    outer_b, outer_t, inner_b, inner_t = [], [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        outer_b.append(bm.verts.new(c2b(cx + r_outer * ca, y0, cz + r_outer * sa)))
        outer_t.append(bm.verts.new(c2b(cx + r_outer * ca, y1, cz + r_outer * sa)))
        inner_b.append(bm.verts.new(c2b(cx + r_inner * ca, y0, cz + r_inner * sa)))
        inner_t.append(bm.verts.new(c2b(cx + r_inner * ca, y1, cz + r_inner * sa)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((outer_b[k], outer_b[kn], outer_t[kn], outer_t[k]))
        bm.faces.new((inner_b[kn], inner_b[k], inner_t[k], inner_t[kn]))
        bm.faces.new((outer_t[k], outer_t[kn], inner_t[kn], inner_t[k]))
        bm.faces.new((inner_b[k], inner_b[kn], outer_b[kn], outer_b[k]))


def add_hollow_cylinder_z(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    r_outer: float,
    r_inner: float,
    segs: int = 24,
):
    if z0 > z1:
        z0, z1 = z1, z0
    ob, ot, ib, it = [], [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        ob.append(bm.verts.new(c2b(cx + r_outer * ca, cy + r_outer * sa, z0)))
        ot.append(bm.verts.new(c2b(cx + r_outer * ca, cy + r_outer * sa, z1)))
        ib.append(bm.verts.new(c2b(cx + r_inner * ca, cy + r_inner * sa, z0)))
        it.append(bm.verts.new(c2b(cx + r_inner * ca, cy + r_inner * sa, z1)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((ob[k], ob[kn], ot[kn], ot[k]))
        bm.faces.new((ib[kn], ib[k], it[k], it[kn]))
        bm.faces.new((ot[k], ot[kn], it[kn], it[k]))
        bm.faces.new((ib[k], ib[kn], ob[kn], ob[k]))


def add_hollow_lofted_shell(bm: bmesh.types.BMesh, outer_rings: list, inner_rings: list):
    """Build a watertight hollow tubular/conical shell between outer_rings[0..K] and inner_rings[0..K]."""
    n = len(outer_rings[0])
    orings = [[bm.verts.new(c2b(*pt)) for pt in r] for r in outer_rings]
    irings = [[bm.verts.new(c2b(*pt)) for pt in r] for r in inner_rings]
    for a, b in zip(orings[:-1], orings[1:]):
        for k in range(n):
            kn = (k + 1) % n
            bm.faces.new((a[k], a[kn], b[kn], b[k]))
    for a, b in zip(irings[:-1], irings[1:]):
        for k in range(n):
            kn = (k + 1) % n
            bm.faces.new((a[kn], a[k], b[k], b[kn]))
    for k in range(n):
        kn = (k + 1) % n
        bm.faces.new((orings[0][k], irings[0][k], irings[0][kn], orings[0][kn]))
        bm.faces.new((orings[-1][kn], irings[-1][kn], irings[-1][k], orings[-1][k]))


def add_bolted_flange_z(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    z_back: float,
    z_front: float,
    hx: float,
    hy: float,
    bolt_dir: float = 1.0,
):
    """Chamfered cast/stamped flange plate normal to Z with 4 corner hex flange bolts + washers."""
    add_box_car(bm, cx - hx, cx + hx, cy - hy, cy + hy, z_back, z_front, bevel=0.010)
    z_face = z_front if bolt_dir > 0 else z_back
    bx_off = hx * 0.68
    by_off = hy * 0.66
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx, by = cx + sx * bx_off, cy + sy * by_off
            # Washer collar
            add_cylinder_z(bm, bx, by, z_face, z_face + bolt_dir * 0.004, r=0.011, segs=12)
            # Hex bolt head
            add_cylinder_z(bm, bx, by, z_face + bolt_dir * 0.004, z_face + bolt_dir * 0.012, r=0.0075, segs=6)


def add_corrugated_arch_shell(
    bm: bmesh.types.BMesh,
    side: int,
    x_in: float,
    x_out: float,
    cz: float,
    cy: float,
    r_in: float,
    r_out: float,
    a_start_deg: float,
    a_end_deg: float,
    steps: int = 24,
    n_ribs: int = 7,
):
    """Stamped Porsche inner wheel-housing arch with rolled perimeter flanges & radial stiffening ribs."""
    rings = []
    for i in range(steps + 1):
        t = i / steps
        ang = math.radians(a_start_deg + (a_end_deg - a_start_deg) * t)
        ca, sa = math.cos(ang), math.sin(ang)
        z_i, y_i = cz + r_in * ca, cy + r_in * sa
        z_o, y_o = cz + r_out * ca, cy + r_out * sa
        # Slightly taper outer X near top so arch stays strictly inside curved fender shoulder
        x_o_eff = x_out - 0.048 * (sa ** 2)
        if side > 0:
            ring = [(x_in, y_i, z_i), (x_o_eff, y_i, z_i), (x_o_eff, y_o, z_o), (x_in, y_o, z_o)]
        else:
            ring = [(-x_o_eff, y_i, z_i), (-x_in, y_i, z_i), (-x_in, y_o, z_o), (-x_o_eff, y_o, z_o)]
        rings.append(ring)
    add_lofted_sections(bm, rings, cap_ends=True)

    # Rolled stiffening flange lip along inner & outer arch margins (stays inside envelope!)
    for is_inner in (True, False):
        lip_rings = []
        for i in range(steps + 1):
            t = i / steps
            ang = math.radians(a_start_deg + (a_end_deg - a_start_deg) * t)
            ca, sa = math.cos(ang), math.sin(ang)
            r0 = r_out - 0.002
            r1 = r_out + (0.011 if is_inner else 0.007)
            x_o_eff = x_out - 0.048 * (sa ** 2)
            if is_inner:
                xa, xb = x_in, x_in + 0.014
            else:
                xa, xb = x_o_eff - 0.014, x_o_eff
            z0, y0 = cz + r0 * ca, cy + r0 * sa
            z1, y1 = cz + r1 * ca, cy + r1 * sa
            if side > 0:
                ring = [(xa, y0, z0), (xb, y0, z0), (xb, y1, z1), (xa, y1, z1)]
            else:
                ring = [(-xb, y0, z0), (-xa, y0, z0), (-xa, y1, z1), (-xb, y1, z1)]
            lip_rings.append(ring)
        add_lofted_sections(bm, lip_rings, cap_ends=True)

    # Radial stamped stiffening ribs across the outer arch crown
    for k in range(n_ribs):
        u = (k + 0.5) / n_ribs
        ang_c = math.radians(a_start_deg + 8.0 + (a_end_deg - a_start_deg - 16.0) * u)
        da = math.radians(2.1)
        ca, sa = math.cos(ang_c), math.sin(ang_c)
        x_o_eff = x_out - 0.048 * (sa ** 2) - 0.016
        rib_rings = []
        for x_frac, r_bump in [(0.0, 0.003), (0.14, 0.009), (0.86, 0.009), (1.0, 0.003)]:
            xv = x_in + 0.016 + (x_o_eff - (x_in + 0.016)) * x_frac
            z_a0, y_a0 = cz + (r_out - 0.002) * math.cos(ang_c - da), cy + (r_out - 0.002) * math.sin(ang_c - da)
            z_a1, y_a1 = cz + (r_out - 0.002) * math.cos(ang_c + da), cy + (r_out - 0.002) * math.sin(ang_c + da)
            z_b1, y_b1 = cz + (r_out + r_bump) * math.cos(ang_c + da * 0.55), cy + (r_out + r_bump) * math.sin(ang_c + da * 0.55)
            z_b0, y_b0 = cz + (r_out + r_bump) * math.cos(ang_c - da * 0.55), cy + (r_out + r_bump) * math.sin(ang_c - da * 0.55)
            ring = [
                (side * xv, y_a0, z_a0),
                (side * xv, y_a1, z_a1),
                (side * xv, y_b1, z_b1),
                (side * xv, y_b0, z_b0),
            ]
            if side < 0:
                ring = list(reversed(ring))
            rib_rings.append(ring)
        add_lofted_sections(bm, rib_rings, cap_ends=True)


# ---------------------------------------------------------------------------
# Modular 991.1 BIW Builders (PET 801-* & WM 50/51/53/5X)
# ---------------------------------------------------------------------------
def build_front_side_members(col, mats, datums):
    """PET 801-010 / WM 507955: Extruded aluminum twin front longitudinal rails,
    crush-initiator beads, bolted crash boxes, twin-channel bumper beam & lock-carrier."""
    bm = bmesh.new()
    for s in (+1, -1):
        # Main extruded front longitudinal side member with crush-initiator convolutions (Z=1.985..0.720)
        # Keep exact envelope inside wheel/subframe/radiator clearance corridors!
        rail_stations = [
            (0.440, 0.425, 1.985, 0.044, 0.056),
            (0.440, 0.425, 1.930, 0.044, 0.056),
            (0.440, 0.425, 1.908, 0.039, 0.050),  # crush initiator bead 1
            (0.440, 0.425, 1.886, 0.044, 0.057),
            (0.440, 0.425, 1.825, 0.044, 0.058),
            (0.441, 0.421, 1.798, 0.039, 0.052),  # crush initiator bead 2
            (0.442, 0.417, 1.772, 0.045, 0.059),
            (0.444, 0.405, 1.685, 0.045, 0.060),
            (0.445, 0.400, 1.655, 0.040, 0.054),  # crush initiator bead 3
            (0.445, 0.395, 1.560, 0.046, 0.060),
            (0.445, 0.352, 1.385, 0.048, 0.050),  # front subframe FL/FR mount
            (0.445, 0.336, 1.045, 0.048, 0.050),  # front subframe RL/RR mount
            (0.460, 0.285, 0.855, 0.050, 0.054),  # firewall torque-box knee
            (0.505, 0.258, 0.720, 0.052, 0.044),  # floorpan torque-box tie-in
        ]
        rings = [rect_ring_xy(s * x, y, z, hx, hy, ch=0.009) for x, y, z, hx, hy in rail_stations]
        add_lofted_sections(bm, rings, cap_ends=True)

        # Raised outer stamped reinforcement bosses along rail side (clear of front side radiators Z>1.72!)
        for bz in (1.625, 1.505):
            add_cylinder_x(bm, s * 0.482, s * 0.489, 0.395 if bz > 1.55 else 0.380, bz, r=0.020, segs=16)

        # Diagonal torque-box outrigger tying front side member to rocker sill + gusset web
        swept_beam(
            bm,
            [
                (s * 0.465, 0.275, 0.845),
                (s * 0.610, 0.265, 0.800),
                (s * 0.745, 0.265, 0.760),
            ],
            w=0.074,
            h=0.076,
            ch=0.008,
        )
        # Upper diagonal torque-box gusset flange
        swept_beam(
            bm,
            [
                (s * 0.475, 0.312, 0.848),
                (s * 0.610, 0.305, 0.805),
                (s * 0.735, 0.305, 0.772),
            ],
            w=0.042,
            h=0.022,
            ch=0.004,
        )

        # Bolted Crash-Box Flange Plate at Z=1.985..2.005 + 4 hex flange bolts
        add_bolted_flange_z(bm, s * 0.440, 0.415, 1.985, 2.005, 0.062, 0.075, bolt_dir=+1.0)
        # Short extruded crash-box can connecting flange plate seamlessly to front bumper beam
        add_lofted_sections(
            bm,
            [
                rect_ring_xy(s * 0.440, 0.415, 2.004, 0.040, 0.046, ch=0.008),
                rect_ring_xy(s * 0.440, 0.415, 2.028, 0.038, 0.044, ch=0.008),
            ],
            cap_ends=True,
        )

        # Front subframe chassis drop pedestals & machined mating bosses (mated 1:1 to Front_Subframe_Steering OEM eyes!)
        # 1) Rear trailing-leg terminal bushing eye (X=±0.425, Z=+0.865, Y_sub_top=0.2063 -> boss bottom Y=0.209, +2.7mm gap)
        # 2) Mid-rail outer vertical bolt boss      (X=±0.432, Z=+1.118, Y_sub_top=0.2040 -> boss bottom Y=0.207, +3.0mm gap)
        for rx_rail, ry_rail, x_m, z_m, y_m in [
            (0.455, 0.275, 0.425, 0.865, 0.209),
            (0.445, 0.322, 0.432, 1.118, 0.207),
        ]:
            swept_beam(
                bm,
                [
                    (s * rx_rail, ry_rail, z_m),
                    (s * x_m, y_m + 0.032, z_m),
                ],
                w=0.036,
                h=0.038,
                ch=0.005,
            )
            add_cylinder_y(bm, s * x_m, z_m, y_m + 0.012, y_m + 0.044, r=0.027, segs=18)
            add_cylinder_y(bm, s * x_m, z_m, y_m, y_m + 0.014, r=0.021, segs=18)

        # 3) Front elastomer body-mount cantilevered arm + drop pedestal at Z=+1.500 (X=±0.168, Y_sub_top=0.1992 -> Y_bot=0.202!)
        # Sweeps cleanly outboard from rail (X=±0.445) to pedestal (X=±0.168), staying strictly outboard of coolant lines (|X|=0.148)!
        swept_beam(
            bm,
            [
                (s * 0.445, 0.365, 1.500),
                (s * 0.365, 0.285, 1.500),
                (s * 0.188, 0.258, 1.500),
                (s * 0.168, 0.232, 1.500),
            ],
            w=0.034,
            h=0.032,
            ch=0.005,
        )
        add_cylinder_y(bm, s * 0.168, 1.500, 0.214, 0.248, r=0.026, segs=18)
        add_cylinder_y(bm, s * 0.168, 1.500, 0.202, 0.216, r=0.021, segs=18)

        # Twin vertical radiator/lock-carrier uprights with stamped reinforcement ribs & lower gussets
        # Terminate cleanly beneath GT3 Shared991__frunk_lock_trim (Y<=0.554, Z=1.895..1.935 -> ZERO protrusion into frunk opening!)
        add_box_car(bm, s * 0.440 - 0.026, s * 0.440 + 0.026, 0.450, 0.552, 1.895, 1.935, bevel=0.005)
        add_trapezoid_bead_y(bm, s * 0.440, 0.464, 0.540, 1.934, 1.942, 0.028, 0.016)
        # Diagonal brace from lock-carrier upright down to front rail
        swept_beam(
            bm,
            [
                (s * 0.440, 0.540, 1.915),
                (s * 0.440, 0.452, 1.968),
            ],
            w=0.022,
            h=0.024,
            ch=0.004,
        )

    # Sculpted Twin-Channel Extruded Aluminum Front Bumper Cross-Beam (smooth Catmull-Rom)
    bumper_ctrl = [
        (-0.620, 0.415, 1.965),
        (-0.440, 0.415, 2.025),
        (-0.220, 0.415, 2.060),
        (0.000, 0.415, 2.070),
        (0.220, 0.415, 2.060),
        (0.440, 0.415, 2.025),
        (0.620, 0.415, 1.965),
    ]
    bumper_pts = catmull_chain(bumper_ctrl, segs_per_span=3)
    swept_profile_var(
        bm,
        [(p[0], p[1], p[2], 0.056, 0.100) for p in bumper_pts],
        lambda ww, hh: _profile_channel(ww, hh, flute_depth=0.011),
    )
    # Right-side threaded Tow-Hook Receiver Boss on front bumper beam (Porsche OEM front-right X=-0.32!)
    add_hollow_cylinder_z(bm, -0.320, 0.415, 2.042, 2.084, r_outer=0.019, r_inner=0.010, segs=18)

    # Lower front closing cross-member tying twin front rails right beneath the full-length frunk front bulkhead (Z=1.916..1.954)
    add_box_car(bm, -0.450, 0.450, 0.318, 0.368, 1.916, 1.954, bevel=0.008)
    add_trapezoid_bead_x(bm, -0.380, 0.380, 0.343, 1.952, 1.961, 0.024, 0.012)

    # Curved Front Upper Lock-Carrier Slam Panel (strictly forward of 145L frunk opening Z>=1.908 &
    # strictly beneath Shared991__frunk_lock_trim Y<=0.556 so ZERO bare BIW metal ever peeks into the frunk tub!)
    slam_pts = catmull_chain(
        [
            (-0.485, 0.540, 1.904),
            (-0.250, 0.542, 1.922),
            (0.000, 0.544, 1.928),
            (0.250, 0.542, 1.922),
            (0.485, 0.540, 1.904),
        ],
        segs_per_span=3,
    )
    swept_profile_var(
        bm,
        [(p[0], p[1], p[2], 0.038, 0.026) for p in slam_pts],
        lambda ww, hh: _profile_hat(ww, hh, flange_w=0.006, flange_t=0.004),
        up_hint=(0.0, 0.0, -1.0),
    )
    # Central Front Hood-Latch Striker Box & Bolt Bosses on upper lock-carrier (strictly beneath lock trim Y<=0.556!)
    add_box_car(bm, -0.064, 0.064, 0.514, 0.554, 1.908, 1.944, bevel=0.005)
    for sx in (-1, 1):
        add_cylinder_y(bm, sx * 0.044, 1.926, 0.552, 0.558, r=0.0065, segs=6)

    return finalize_bmesh(bm, "BIW991__801_010__front_side_members", mats["BIW_ExtrudedAluminum"], col)


def build_front_strut_towers(col, mats, datums):
    """PET 801-010 / WM 503955 + WM 507255: High-pressure die-cast Al ribbed front strut towers,
    3-stud machined top mounts, cast triangulation webs & sculpted upper fender apron rails."""
    bm = bmesh.new()
    for s in (+1, -1):
        # Mated 1:1 to Front_Suspension_Left/Right coaxial strut top mount (strut_top_x=±0.555, strut_top_z=+1.179, Y_max=0.7405)
        tx, ty, tz = s * 0.555, 0.770, 1.179

        # Stepped machined cast-aluminum top mount collar (lower seat Y=0.743 -> +2.5mm mating gap!)
        add_hollow_cylinder_y(bm, tx, tz, ty - 0.027, ty - 0.004, r_outer=0.088, r_inner=0.044, segs=28)
        add_hollow_cylinder_y(bm, tx, tz, ty - 0.005, ty + 0.003, r_outer=0.076, r_inner=0.045, segs=28)

        # 3 raised cast stud-boss pads + M8 threaded studs + hex flanged nuts (120 deg apart)
        for k in range(3):
            a = math.radians(30 + k * 120)
            sx_b, sz_b = tx + 0.062 * math.cos(a), tz + 0.062 * math.sin(a)
            add_cylinder_y(bm, sx_b, sz_b, ty - 0.012, ty + 0.003, r=0.014, segs=12)
            add_cylinder_y(bm, sx_b, sz_b, ty + 0.003, ty + 0.010, r=0.009, segs=6)
            add_cylinder_y(bm, sx_b, sz_b, ty + 0.010, ty + 0.016, r=0.005, segs=10)

        # Hollow cast-aluminum strut tower dome descending from Y=0.748 to Y=0.520 (clears tire & coilover top plate r=0.074!)
        outer_rings, inner_rings = [], []
        wall_t = 0.009
        dome_levels = [
            (0.748, 0.088, 0.090, 0.000),
            (0.700, 0.090, 0.099, 0.001),
            (0.640, 0.092, 0.109, 0.003),
            (0.580, 0.092, 0.118, 0.005),
            (0.520, 0.090, 0.122, 0.006),
        ]
        for y_lvl, rx, rz, cx_off in dome_levels:
            cx = tx + s * cx_off
            ro, ri = [], []
            for k in range(28):
                a = 2.0 * math.pi * k / 28
                ca, sa = math.cos(a), math.sin(a)
                ro.append((cx + rx * ca, y_lvl, tz + rz * sa))
                ri.append((cx + (rx - wall_t) * ca, y_lvl, tz + (rz - wall_t) * sa))
            outer_rings.append(ro)
            inner_rings.append(ri)
        add_hollow_lofted_shell(bm, outer_rings, inner_rings)

        # 8 external radial die-cast stiffening ribs sweeping down the strut tower barrel!
        # Keep outboard rib projection conservative (+6mm) so zero protrusion or tire clearance loss!
        for k in range(8):
            ang = math.radians(22.5 + k * 45.0)
            ca, sa = math.cos(ang), math.sin(ang)
            # Reduce radial protrusion slightly on far outboard (+X*s) side
            outboard_fac = 0.65 if (ca * s > 0.35) else 1.0
            rib_rings = []
            for y_lvl, rx, rz, cx_off, proj in [
                (0.768, 0.083, 0.087, 0.000, 0.005 * outboard_fac),
                (0.720, 0.086, 0.094, 0.001, 0.009 * outboard_fac),
                (0.630, 0.089, 0.110, 0.003, 0.010 * outboard_fac),
                (0.535, 0.088, 0.121, 0.006, 0.004 * outboard_fac),
            ]:
                cx = tx + s * cx_off
                # Tangential width +/- 6mm
                tx_v, tz_v = -sa * 0.0055, ca * 0.0055
                r_in_x, r_in_z = cx + (rx - 0.003) * ca, tz + (rz - 0.003) * sa
                r_out_x, r_out_z = cx + (rx + proj) * ca, tz + (rz + proj) * sa
                rib_rings.append(
                    [
                        (r_in_x - tx_v, y_lvl, r_in_z - tz_v),
                        (r_in_x + tx_v, y_lvl, r_in_z + tz_v),
                        (r_out_x + tx_v * 0.55, y_lvl, r_out_z + tz_v * 0.55),
                        (r_out_x - tx_v * 0.55, y_lvl, r_out_z - tz_v * 0.55),
                    ]
                )
            add_lofted_sections(bm, rib_rings, cap_ends=True)

        # Cast reinforcing webs tying inner flank of tower cleanly to front side member (clear of coilover!)
        for z_off in (-0.125, 0.125):
            swept_beam(
                bm,
                [
                    (tx - s * 0.072, 0.720, tz + z_off * 0.72),
                    (s * 0.470, 0.525, tz + z_off * 0.88),
                    (s * 0.455, 0.365, tz + z_off),
                ],
                w=0.026,
                h=0.038,
                ch=0.005,
            )
            # Secondary cast triangulation strut from tower mid-flank to side rail
            swept_beam(
                bm,
                [
                    (tx - s * 0.078, 0.595, tz + z_off * 0.85),
                    (s * 0.455, 0.415, tz + z_off * 1.15),
                ],
                w=0.020,
                h=0.026,
                ch=0.004,
            )

        # Sculpted Upper Wheel-Housing / Fender Apron Rail (WM 507255, smooth Catmull-Rom!)
        # Stays cleanly outboard & beneath GT3 frunk fender trim, meeting relocated lock-carrier slam panel at Z=1.904!
        apron_ctrl = [
            (s * 0.630, 0.805, 0.840),
            (s * 0.635, 0.790, 1.020),
            (s * 0.625, 0.780, 1.180),
            (s * 0.622, 0.742, 1.380),
            (s * 0.598, 0.678, 1.590),
            (s * 0.545, 0.608, 1.775),
            (s * 0.482, 0.544, 1.904),
        ]
        apron_pts = catmull_chain(apron_ctrl, segs_per_span=3)
        swept_profile_var(
            bm,
            [(p[0], p[1], p[2], 0.048, 0.052) for p in apron_pts],
            lambda ww, hh: _profile_stepped_rail(ww, hh, flip_x=s),
        )

        # Fender mounting bolt bosses along upper apron flange (matches biw_991_front_tower_01.png!)
        for idx in (2, 5, 8, 11, 13):
            px, py, pz = apron_pts[idx]
            add_cylinder_y(bm, px, pz, py + 0.020, py + 0.029, r=0.0085, segs=10)

        # Forward headlamp-tray structural support gusset tying upper apron to side member (Z=1.62..1.83)
        swept_beam(
            bm,
            [
                (s * 0.585, 0.668, 1.630),
                (s * 0.450, 0.460, 1.710),
            ],
            w=0.026,
            h=0.032,
            ch=0.005,
        )

        # Stamped fender-apron reinforcement web tying cast strut tower -> firewall plenum -> A-pillar hinge box!
        # Matches biw_991_front_tower_01.png front upper cowl corner (strictly behind front wheelhouse & above fuel tank!)
        apron_web_rings = [
            [(s * 0.592, 0.625, 0.840), (s * 0.618, 0.625, 0.840), (s * 0.628, 0.802, 0.840), (s * 0.602, 0.802, 0.840)],
            [(s * 0.592, 0.630, 0.960), (s * 0.618, 0.630, 0.960), (s * 0.630, 0.794, 0.960), (s * 0.604, 0.794, 0.960)],
            [(s * 0.585, 0.640, 1.075), (s * 0.610, 0.640, 1.075), (s * 0.626, 0.785, 1.075), (s * 0.600, 0.785, 1.075)],
        ]
        if s < 0:
            apron_web_rings = [list(reversed(r)) for r in apron_web_rings]
        add_lofted_sections(bm, apron_web_rings, cap_ends=True)

        # Sculpted cast strut-tower to cowl diagonal brace + gusset rib
        swept_beam(
            bm,
            [
                (tx, 0.758, tz - 0.055),
                (s * 0.558, 0.763, 1.050),
                (s * 0.560, 0.768, 0.945),
            ],
            w=0.048,
            h=0.038,
            ch=0.006,
        )
        # Cast bridge from strut tower top outboard to upper fender apron rail
        swept_beam(
            bm,
            [
                (tx + s * 0.055, 0.768, tz),
                (s * 0.625, 0.778, tz),
            ],
            w=0.068,
            h=0.032,
            ch=0.005,
            up_hint=(0.0, 0.0, 1.0),
        )

    return finalize_bmesh(bm, "BIW991__801_010__front_strut_towers", mats["BIW_CastAluminum"], col)


def build_front_frunk_and_wheel_housings(col, mats, datums):
    """PET 801-005 / 801-010 / WM 502055 & 507455: Full-size 145L Sheet-Al front luggage tub
    (matched 1:1 to interior Frunk991__main_carpet_tub_145l Z=[1.485,1.895], X=[-0.347,+0.369], Y>=0.321
    and OEM GT3 frunk surround Z=[1.495,1.876]), corrugated front/rear bulkheads & corrugated front wheel housings."""
    bm = bmesh.new()

    # Full-length front luggage compartment floor (Z=1.440..1.922, X=[-0.392,+0.392], Y=[0.300,0.315])
    # Wraps cleanly 6-20mm outside interior carpet tub (Z=[1.485,1.895], Y>=0.321) & lock trim (Z<=1.907)!
    floor_rings = [
        [(-0.392, 0.300, 1.440), (0.392, 0.300, 1.440), (0.392, 0.315, 1.440), (-0.392, 0.315, 1.440)],
        [(-0.392, 0.302, 1.600), (0.392, 0.302, 1.600), (0.392, 0.317, 1.600), (-0.392, 0.317, 1.600)],
        [(-0.390, 0.304, 1.760), (0.390, 0.304, 1.760), (0.390, 0.319, 1.760), (-0.390, 0.319, 1.760)],
        [(-0.386, 0.306, 1.922), (0.386, 0.306, 1.922), (0.386, 0.321, 1.922), (-0.386, 0.321, 1.922)],
    ]
    add_lofted_sections(bm, floor_rings, cap_ends=True)

    # 5 full-length longitudinal stamped stiffening beads embossed downward on frunk floor underside
    # (Y=0.292..0.304 so ZERO clash with interior carpet floor Y>=0.321, matching biw_991_stripped_04.jpg!)
    for rx in (-0.28, -0.14, 0.0, 0.14, 0.28):
        add_trapezoid_bead_z(bm, rx, 0.304, 0.292, 1.465, 1.895, 0.044, 0.024, taper_z=0.022)

    # Vertical rear dividing bulkhead of front luggage tub (strictly in Z=1.424..1.438 corridor between
    # rear EVAP/fuel hoses Z<=1.419 and front EVAP canister Z>=1.445 -> 0 clash with both!)
    # VERIFIED against real 991 BIW (biw_991_rohkar_01.jpg, biw_991_stripped_04.jpg, Pelican Parts 991 Fuel Pump guide):
    # The fuel tank bay behind Z=1.424 (Z=0.94..1.42) is COMPLETELY OPEN from above — ZERO horizontal BIW sheet metal over the 64L tank!
    rear_wall_rings = [
        [(-0.392, 0.300, 1.455), (0.392, 0.300, 1.455), (0.392, 0.300, 1.440), (-0.392, 0.300, 1.440)],
        [(-0.405, 0.455, 1.438), (0.405, 0.455, 1.438), (0.405, 0.455, 1.424), (-0.405, 0.455, 1.424)],
        [(-0.412, 0.638, 1.438), (0.412, 0.638, 1.438), (0.412, 0.638, 1.424), (-0.412, 0.638, 1.424)],
    ]
    add_lofted_sections(bm, rear_wall_rings, cap_ends=True)

    # Top rolled transverse flange beam capping the frunk rear dividing wall (tucked cleanly beneath GT3 frunk trim!)
    add_box_car(bm, -0.506, 0.506, 0.626, 0.646, 1.422, 1.444, bevel=0.005)

    # 3 iconic horizontal stamped stiffening ribs across frunk rear vertical bulkhead (biw_991_stripped_04.jpg!)
    # Placed strictly inside Z<=1.443 so ZERO clash with EVAP canister or hoses!
    for y_rib in (0.470, 0.535, 0.600):
        add_trapezoid_bead_x(bm, -0.355, 0.355, y_rib, 1.436, 1.443, 0.028, 0.014, taper_x=0.024)

    # Full-forward Front Closing Bulkhead (WM 501055 / 501455) at Z=1.912..1.930 rising cleanly into
    # the relocated upper lock-carrier slam panel (Z=1.912..1.932, Y=0.546) — strictly beneath Shared991__frunk_lock_trim!
    front_wall_rings = [
        [(-0.388, 0.306, 1.912), (0.388, 0.306, 1.912), (0.388, 0.306, 1.932), (-0.388, 0.306, 1.932)],
        [(-0.392, 0.460, 1.912), (0.392, 0.460, 1.912), (0.392, 0.460, 1.932), (-0.392, 0.460, 1.932)],
        [(-0.440, 0.546, 1.912), (0.440, 0.546, 1.912), (0.440, 0.546, 1.932), (-0.440, 0.546, 1.932)],
    ]
    add_lofted_sections(bm, front_wall_rings, cap_ends=True)
    # 3 horizontal stamped stiffening ribs + vertical frame + twin tooling collars on front closing bulkhead
    for y_rib in (0.358, 0.418, 0.478):
        add_trapezoid_bead_x(bm, -0.335, 0.335, y_rib, 1.930, 1.942, 0.030, 0.015, taper_x=0.024)
    for sx in (-1, 1):
        add_trapezoid_bead_y(bm, sx * 0.220, 0.338, 0.495, 1.930, 1.941, 0.024, 0.012, taper_y=0.014)
        add_hollow_cylinder_z(bm, sx * 0.285, 0.512, 1.928, 1.940, r_outer=0.017, r_inner=0.009, segs=16)

    # Frunk left & right inner side walls running the FULL length Z=1.438..1.912 (tucked cleanly BENEATH GT3 frunk trim
    # so ZERO crinkling or BIW clash with Shared991__frunk_fender_cover_left/right!)
    for s in (+1, -1):
        wall_lower = [
            [(s * 0.384, 0.304, 1.438), (s * 0.400, 0.304, 1.438), (s * 0.464, 0.525, 1.438), (s * 0.448, 0.525, 1.438)],
            [(s * 0.384, 0.306, 1.600), (s * 0.400, 0.306, 1.600), (s * 0.460, 0.515, 1.600), (s * 0.444, 0.515, 1.600)],
            [(s * 0.382, 0.308, 1.760), (s * 0.398, 0.308, 1.760), (s * 0.452, 0.505, 1.760), (s * 0.436, 0.505, 1.760)],
            [(s * 0.380, 0.310, 1.912), (s * 0.396, 0.310, 1.912), (s * 0.444, 0.495, 1.912), (s * 0.428, 0.495, 1.912)],
        ]
        wall_upper = [
            [(s * 0.448, 0.520, 1.438), (s * 0.464, 0.520, 1.438), (s * 0.464, 0.625, 1.438), (s * 0.448, 0.625, 1.438)],
            [(s * 0.444, 0.510, 1.600), (s * 0.460, 0.510, 1.600), (s * 0.460, 0.588, 1.600), (s * 0.444, 0.588, 1.600)],
            [(s * 0.436, 0.500, 1.760), (s * 0.452, 0.500, 1.760), (s * 0.452, 0.558, 1.760), (s * 0.436, 0.558, 1.760)],
            [(s * 0.428, 0.492, 1.912), (s * 0.444, 0.492, 1.912), (s * 0.444, 0.542, 1.912), (s * 0.428, 0.542, 1.912)],
        ]
        if s < 0:
            wall_lower = [list(reversed(r)) for r in wall_lower]
            wall_upper = [list(reversed(r)) for r in wall_upper]
        add_lofted_sections(bm, wall_lower, cap_ends=True)
        add_lofted_sections(bm, wall_upper, cap_ends=True)

        # Continuous rolled top weatherstrip flange along full-length frunk side rim (cleanly below GT3 fender trim!)
        swept_beam(
            bm,
            [
                (s * 0.436, 0.540, 1.912),
                (s * 0.444, 0.558, 1.760),
                (s * 0.452, 0.588, 1.600),
                (s * 0.456, 0.624, 1.436),
            ],
            w=0.024,
            h=0.014,
            ch=0.004,
        )

        # Vertical stamped stiffening ribs along full-length inner side walls of frunk tub
        for z_rib in (1.585, 1.705, 1.825):
            swept_beam(
                bm,
                [
                    (s * 0.398, 0.355, z_rib),
                    (s * 0.438, 0.505, z_rib),
                ],
                w=0.016,
                h=0.009,
                ch=0.003,
            )

        # Stamped Aft Front-Wheelhouse Closing Bulkhead tying rear of front arch -> A-pillar hinge box & torque-box!
        # Strictly aft of front tire (Z=0.82..0.88, tire rear edge Z>=0.883 -> keeps >=38mm tire clearance!)
        aft_wh_rings = [
            [(s * 0.608, 0.295, 0.822), (s * 0.728, 0.295, 0.822), (s * 0.728, 0.295, 0.840), (s * 0.608, 0.295, 0.840)],
            [(s * 0.612, 0.535, 0.826), (s * 0.715, 0.535, 0.826), (s * 0.715, 0.535, 0.844), (s * 0.612, 0.535, 0.844)],
            [(s * 0.618, 0.785, 0.830), (s * 0.662, 0.785, 0.830), (s * 0.662, 0.785, 0.848), (s * 0.618, 0.785, 0.848)],
        ]
        if s < 0:
            aft_wh_rings = [list(reversed(r)) for r in aft_wh_rings]
        add_lofted_sections(bm, aft_wh_rings, cap_ends=True)

        # Corrugated Front Inner Wheel Housing Arch (WM 507455): clears front tire & strut coilover!
        add_corrugated_arch_shell(
            bm,
            s,
            x_in=0.635,
            x_out=0.775,
            cz=1.2391,
            cy=0.3565,
            r_in=0.398,
            r_out=0.414,
            a_start_deg=26,
            a_end_deg=154,
            steps=24,
            n_ribs=7,
        )

    # Top rolled perimeter flange across front closing panel meeting relocated lock-carrier (Z=1.918, Y=0.544)
    add_box_car(bm, -0.444, 0.444, 0.534, 0.550, 1.908, 1.934, bevel=0.004)

    return finalize_bmesh(bm, "BIW991__801_005__front_frunk_wheel_housings", mats["BIW_SheetAluminum"], col)


def build_front_firewall_plenum(col, mats, datums):
    """PET 801-010 / WM 509555: Embossed firewall toe-board, plenum waterbox,
    ribbed central battery console, brake-booster flange collar & curved cowl beam."""
    bm = bmesh.new()

    # Lower cabin firewall / toe-board sloping from floor (Z=0.745, Y=0.212) to plenum floor (Z=0.935, Y=0.625)
    # WITH REAL LHD Ø72mm CIRCULAR STEERING-SHAFT PASS-THROUGH HOLE centered at (X=+0.314, Y=+0.550, Z=+0.904)
    # so the intermediate steering shaft & firewall sealing bellows boot (991.347.037.02) pass cleanly with ZERO BIW clash!
    # Lower solid toe-board band (Y=0.206..0.420)
    fw_lo_rings = [
        [(-0.670, 0.206, 0.745), (0.670, 0.206, 0.745), (0.670, 0.222, 0.745), (-0.670, 0.222, 0.745)],
        [(-0.605, 0.420, 0.865), (0.605, 0.420, 0.865), (0.605, 0.436, 0.880), (-0.605, 0.436, 0.880)],
    ]
    add_lofted_sections(bm, fw_lo_rings, cap_ends=True)

    # Upper sloped toe-board band (Y=0.420..0.625) split cleanly around LHD steering pass-through panel X=[+0.230..+0.400]
    def _fw_hi_strip(x_a: float, x_b: float):
        add_lofted_sections(
            bm,
            [
                [(x_a, 0.420, 0.865), (x_b, 0.420, 0.865), (x_b, 0.436, 0.880), (x_a, 0.436, 0.880)],
                [(x_a, 0.625, 0.935), (x_b, 0.625, 0.935), (x_b, 0.642, 0.952), (x_a, 0.642, 0.952)],
            ],
            cap_ends=True,
        )
    _fw_hi_strip(-0.605, 0.230)
    _fw_hi_strip(0.400, 0.605)

    # Seamless radial quad-fan circular Ø74mm steering-shaft hole in sloped LHD firewall panel X=[+0.230..+0.400], Y=[0.420..0.625]!
    # Linear interpolation on sloped firewall plane: t in [0,1] maps y=0.420+0.205*t, z_rear=0.865+0.070*t, z_fwd=0.880+0.072*t
    st_cx, st_cy = 0.314, 0.546
    st_r = 0.037  # Ø74mm clear bore -> generous clearance for Ø24mm shaft + rubber bellows collar!
    px0, px1, py0, py1 = 0.230, 0.400, 0.420, 0.625
    def _fw_pt(px, py, front=False):
        t = (py - py0) / (py1 - py0)
        if not front:
            return c2b(px, py, 0.865 + 0.070 * t)
        return c2b(px, py + 0.016, 0.880 + 0.072 * t)
    def _ray_rect_fw(ca, sa):
        ts = []
        if abs(ca) > 1e-8:
            t = (px1 - st_cx) / ca if ca > 0 else (px0 - st_cx) / ca
            if t > 0: ts.append(t)
        if abs(sa) > 1e-8:
            t = (py1 - st_cy) / sa if sa > 0 else (py0 - st_cy) / sa
            if t > 0: ts.append(t)
        tm = min(ts)
        return st_cx + ca * tm, st_cy + sa * tm
    nseg_fw = 36
    in_r, in_f, out_r, out_f = [], [], [], []
    for k in range(nseg_fw):
        a = 2.0 * math.pi * k / nseg_fw
        ca, sa = math.cos(a), math.sin(a)
        ix, iy = st_cx + st_r * ca, st_cy + st_r * sa
        ox, oy = _ray_rect_fw(ca, sa)
        in_r.append(bm.verts.new(_fw_pt(ix, iy, False)))
        in_f.append(bm.verts.new(_fw_pt(ix, iy, True)))
        out_r.append(bm.verts.new(_fw_pt(ox, oy, False)))
        out_f.append(bm.verts.new(_fw_pt(ox, oy, True)))
    for k in range(nseg_fw):
        kn = (k + 1) % nseg_fw
        bm.faces.new((in_f[k], out_f[k], out_f[kn], in_f[kn]))
        bm.faces.new((out_r[k], in_r[k], in_r[kn], out_r[kn]))
        bm.faces.new((in_r[k], in_f[k], in_f[kn], in_r[kn]))
        bm.faces.new((out_f[k], out_r[k], out_r[kn], out_f[kn]))

    # Embossed stiffening ribs along sloped lower firewall toe-board (front face, shifted +0.26 -> +0.20 to frame LHD steering hole!)
    for rx in (-0.46, -0.26, 0.0, 0.20, 0.46):
        swept_beam(
            bm,
            [
                (rx, 0.245, 0.770),
                (rx, 0.435, 0.882),
                (rx, 0.605, 0.946),
            ],
            w=0.026,
            h=0.014,
            ch=0.003,
            up_hint=(0.0, 0.0, 1.0),
        )

    # Upper firewall bulkhead separating plenum waterbox from cabin dash (Z=0.935..0.855, Y=0.625..0.795)
    # Tucked strictly BELOW the PORSCHE battery cover & full-width matte-black windshield cowl panel (991.572.517.00)
    # so ZERO bare white/silver BIW sheet metal is EVER visible when the frunk lid is open!
    ufw_rings = [
        [(-0.605, 0.625, 0.935), (0.605, 0.625, 0.935), (0.605, 0.625, 0.955), (-0.605, 0.625, 0.955)],
        [(-0.610, 0.796, 0.856), (0.610, 0.796, 0.856), (0.610, 0.796, 0.876), (-0.610, 0.796, 0.876)],
    ]
    add_lofted_sections(bm, ufw_rings, cap_ends=True)

    # Vertical embossed ribs across upper firewall plenum wall (matches biw_991_stripped_04.jpg, tucked strictly below battery cover!)
    for rx in (-0.48, -0.22, 0.0, 0.16, 0.48):
        swept_beam(
            bm,
            [
                (rx, 0.652, 0.942),
                (rx, 0.784, 0.882),
            ],
            w=0.024,
            h=0.012,
            ch=0.003,
            up_hint=(0.0, 0.0, 1.0),
        )

    # Open fuel-tank / battery / brake-booster compartment (Z=0.94..1.40):
    # VERIFIED against real 991 BIW (biw_991_rohkar_01.jpg, tank_991_bay_01/02.jpg, tank_991_pump_01.jpg):
    # NO solid horizontal BIW sheet metal over the 64L fuel tank and NO second welded vertical plenum wall!
    # Only the two stamped rear-firewall battery-tray mounting brackets (tank_991_bay_02.jpg red circles) on the firewall!
    for sx in (-1, 1):
        add_box_car(bm, sx * 0.165 - 0.028, sx * 0.165 + 0.028, 0.635, 0.662, 0.922, 0.968, bevel=0.004)

    # Curved Cowl Windshield Base Cross-Beam (tucked cleanly underneath black cowl water-deflector grille Y<=0.822!)
    cowl_pts = catmull_chain(
        [
            (-0.618, 0.796, 0.812),
            (-0.330, 0.808, 0.844),
            (0.000, 0.814, 0.856),
            (0.330, 0.808, 0.844),
            (0.618, 0.796, 0.812),
        ],
        segs_per_span=4,
    )
    cowl_stations = []
    for i, p in enumerate(cowl_pts):
        u = i / max(1, len(cowl_pts) - 1)
        end_taper = 0.68 + 0.32 * math.sin(math.pi * u)
        cowl_stations.append((p[0], p[1], p[2], 0.042 * end_taper, 0.024 * end_taper))
    swept_profile_var(
        bm,
        cowl_stations,
        lambda ww, hh: _profile_hat(ww, hh, flange_w=0.007, flange_t=0.005),
        up_hint=(0.0, 0.85, 0.52),
    )
    # Wiper-pivot mounting bosses tucked cleanly beneath black cowl water-deflector grommets (Y<=0.832, zero white poke-through!)
    for wx in (0.310, -0.055):
        add_cylinder_y(bm, wx, 0.855, 0.806, 0.832, r=0.014, segs=14)

    # LHD Brake-Booster Reinforcement Flange + Circular Stepped Collar & 4 Mounting Studs (+X left)
    add_box_car(bm, 0.255, 0.415, 0.640, 0.790, 0.942, 0.958, bevel=0.006)
    add_hollow_cylinder_z(bm, 0.335, 0.715, 0.955, 0.968, r_outer=0.068, r_inner=0.036, segs=24)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_cylinder_z(bm, 0.335 + sx * 0.052, 0.715 + sy * 0.052, 0.955, 0.972, r=0.0055, segs=8)

    return finalize_bmesh(bm, "BIW991__801_010__front_firewall_plenum", mats["BIW_SheetAluminum"], col)


def build_floorpan_and_tunnel(col, mats, datums):
    """PET 801-020 / WM 517355 & 518755: Stamped multi-ribbed main floorpan,
    flanged hat-section seat cross-members with bolt bosses, and ribbed curved central tunnel."""
    bm = bmesh.new()

    # Left & Right main floorpan slabs (Z=-0.810..+0.748, Y=0.200..0.212 — strictly below Sw1Mtl Y=0.2147!)
    for s in (+1, -1):
        x_in, x_out = 0.140, 0.712
        x0, x1 = (x_in, x_out) if s > 0 else (-x_out, -x_in)
        add_box_car(bm, x0, x1, 0.200, 0.212, -0.810, 0.748, bevel=0.002)

        # Underfloor longitudinal trapezoidal stiffening channels (5 ribs per side, matches p1594 & stripped_01!)
        for rx in (0.215, 0.320, 0.425, 0.530, 0.635):
            add_trapezoid_bead_z(bm, s * rx, 0.202, 0.193, -0.745, 0.675, 0.038, 0.020, taper_z=0.022)

        # Transverse stamped footwell & rear-footwell stiffening beads (underside, stays Y>=0.194!)
        for rz in (0.520, 0.025, -0.490):
            add_box_car(bm, x0 + 0.045, x1 - 0.045, 0.194, 0.202, rz - 0.024, rz + 0.024, bevel=0.004)

        # Circular stamped floorpan drain/tooling dimples (matches biw_991_rohkar_01.jpg!)
        for dx, dz in [(0.38, 0.41), (0.54, 0.06), (0.38, -0.42), (0.54, -0.58)]:
            add_cylinder_y(bm, s * dx, dz, 0.194, 0.202, r=0.026, segs=16)

        # Flanged Hat-Section Front Seat Mounting Cross-Members (WM 518755, Y=0.210..0.236)
        for z_cm in (0.260, -0.195):
            swept_profile_var(
                bm,
                [
                    (s * (x_in + 0.002), 0.223, z_cm, 0.064, 0.026),
                    (s * (x_out - 0.002), 0.223, z_cm, 0.064, 0.026),
                ],
                lambda ww, hh: _profile_hat(ww, hh, flange_w=0.014, flange_t=0.005),
                up_hint=(0.0, 1.0, 0.0),
            )
            # 2 raised seat-rail bolt mounting bosses per cross-member (4 per seat!)
            for bx in (0.265, 0.585):
                add_cylinder_y(bm, s * bx, z_cm, 0.232, 0.239, r=0.015, segs=14)
                add_cylinder_y(bm, s * bx, z_cm, 0.238, 0.242, r=0.007, segs=6)

        # Stamped sill-to-floorpan inner corner closing flange running along Z=-0.78..+0.72
        add_box_car(bm, s * 0.696 - 0.016, s * 0.696 + 0.016, 0.208, 0.224, -0.780, 0.720, bevel=0.003)

    # Sculpted SLIM OEM 991.1 Central Backbone Tunnel (smooth chamfered inverted-U channel, Z=+0.755..-0.820!)
    # Verified against biw_991_stripped_04.jpg & real BR/970 img_036.jpg: stays razor-slim (~21-24cm wide!)
    # at visible cabin crown while using a hidden lower PDK bellhousing knee (Y=0.398, |X|=0.172) at Z<=-0.625
    # to guarantee ZERO clash with PDK_Transaxle_Housing (|X|<=0.151, Y<=0.386) underneath the rear cushions!
    # Tuple: (z, xb_floor, x_knee, y_knee, xt_crown, yt_crown)
    tunnel_stations = [
        (0.755, 0.135, 0.122, 0.285, 0.105, 0.345),
        (0.420, 0.135, 0.120, 0.285, 0.102, 0.345),
        (0.050, 0.138, 0.122, 0.288, 0.102, 0.348),
        (-0.260, 0.140, 0.124, 0.295, 0.102, 0.358),
        (-0.560, 0.146, 0.132, 0.335, 0.104, 0.415),
        (-0.625, 0.172, 0.170, 0.398, 0.108, 0.452),
        (-0.700, 0.174, 0.172, 0.404, 0.114, 0.492),
        (-0.765, 0.174, 0.172, 0.408, 0.124, 0.528),
        (-0.820, 0.174, 0.172, 0.408, 0.124, 0.528),
    ]
    wall_t = 0.011
    # Build continuous curved-crown hollow inverted-U cross-section with hidden lower PDK clearance knee (16 verts/station!)
    u_rings = []
    for z, xb, xk, yk, xt, yt in tunnel_stations:
        sh = 0.016
        outer = [
            (-xb, 0.202, z),
            (-xk, yk, z),
            (-xt - (xk - xt) * 0.12, yt - sh, z),
            (-xt + sh, yt, z),
            (xt - sh, yt, z),
            (xt + (xk - xt) * 0.12, yt - sh, z),
            (xk, yk, z),
            (xb, 0.202, z),
        ]
        inner = [
            (xb - wall_t, 0.202, z),
            (xk - wall_t, yk - 0.002, z),
            (xt + (xk - xt) * 0.12 - wall_t, yt - sh - 0.003, z),
            (xt - sh, yt - wall_t, z),
            (-xt + sh, yt - wall_t, z),
            (-xt - (xk - xt) * 0.12 + wall_t, yt - sh - 0.003, z),
            (-xk + wall_t, yk - 0.002, z),
            (-xb + wall_t, 0.202, z),
        ]
        u_rings.append(outer + inner)
    add_lofted_sections(bm, u_rings, cap_ends=True)

    # Stamped lateral stiffening flutes along both central tunnel flanks (matches biw_991_stripped_04.jpg!)
    for s in (+1, -1):
        for tz_f in (0.58, 0.38, 0.18, -0.02, -0.22, -0.44):
            if tz_f >= -0.26:
                xb_l, xt_l, yt_l = 0.136, 0.102, 0.348
            else:
                xb_l, xt_l, yt_l = 0.142, 0.103, 0.390
            swept_beam(
                bm,
                [
                    (s * (xb_l + 0.002), 0.222, tz_f),
                    (s * (xt_l + 0.004), yt_l - 0.024, tz_f),
                ],
                w=0.024,
                h=0.009,
                ch=0.003,
                up_hint=(0.0, 0.0, 1.0),
            )

    # Top Shifter-Console Mounting Flange Collar on central tunnel crown (Z=+0.02..+0.32)
    add_box_car(bm, -0.088, 0.088, 0.342, 0.354, 0.020, 0.320, bevel=0.004)
    for sx in (-1, 1):
        for sz in (0.045, 0.295):
            add_cylinder_y(bm, sx * 0.072, sz, 0.352, 0.360, r=0.007, segs=8)

    # 4 Stamped Under-Tunnel Shear Tie-Brackets (OEM 991.504.477, strictly below tunnel lines at Y=0.193..0.198!)
    for z_br, x_span in [(0.500, 0.165), (0.160, 0.165), (-0.180, 0.168), (-0.500, 0.172)]:
        add_box_car(bm, -x_span, x_span, 0.193, 0.198, z_br - 0.022, z_br + 0.022, bevel=0.003)
        # Flanged bolt bosses on left & right floorpan lip
        for sx in (-1, 1):
            add_cylinder_y(bm, sx * (x_span - 0.014), z_br, 0.189, 0.195, r=0.007, segs=6)

    # Rear heelboard / cross-member kick-up ahead of rear axle (split L & R around slim PDK tunnel!
    # Positioned strictly forward of PDK_Oil_Pan_Cooler Z<=-0.808 -> Z=-0.802..-0.768 gives +6mm clearance!)
    for s in (+1, -1):
        x0, x1 = (0.172, 0.600) if s > 0 else (-0.600, -0.172)
        add_box_car(bm, x0, x1, 0.204, 0.255, -0.802, -0.764, bevel=0.006)
        add_box_car(bm, x0, x1, 0.240, 0.375, -0.802, -0.772, bevel=0.005)
        # Vertical stamped stiffening ribs on rear heelboard face
        for rx in (0.285, 0.400, 0.515):
            add_trapezoid_bead_y(bm, s * rx, 0.252, 0.362, -0.773, -0.764, 0.028, 0.014, taper_y=0.014)

    return finalize_bmesh(bm, "BIW991__801_020__floorpan_tunnel", mats["BIW_HighStrengthSteel"], col)


def build_rocker_sills(col, mats, datums):
    """PET 801-035 / WM 514555 & 514955: Multi-step extruded aluminum outer sills,
    lower pinch-weld seam flange with drain/tooling collars & 4 contoured jacking pads."""
    bm = bmesh.new()

    def sill_profile(side: int, z: float, sx_c: float, hx: float, hy: float):
        """12-point stepped extruded aluminum sill cross-section (strictly inside outer paint & outside Sw1Mtl)."""
        cy = 0.268
        # Local offsets (du outward along side, dv upward)
        pts_uv = [
            (-hx, -hy + 0.008),       # inner bottom chamfer
            (-hx + 0.012, -hy),       # inner bottom
            (hx - 0.022, -hy),        # outer bottom before pinch-weld step
            (hx - 0.008, -hy + 0.012),# lower rocker bevel
            (hx, -hy + 0.032),        # outer vertical wall lower
            (hx, hy - 0.024),         # outer vertical wall upper
            (hx - 0.018, hy - 0.010), # upper door-sill step ledge outer
            (hx * 0.25, hy - 0.008),  # door-sill flat ledge
            (hx * 0.15, hy),          # inner weatherstrip lip outer
            (-hx + 0.012, hy),        # inner weatherstrip lip top
            (-hx, hy - 0.012),        # inner wall top
        ]
        ring = [(side * (sx_c + du), cy + dv, z) for du, dv in pts_uv]
        if side < 0:
            ring = list(reversed(ring))
        return ring

    for s in (+1, -1):
        rings = [
            sill_profile(s, 0.835, 0.758, 0.048, 0.068),
            sill_profile(s, 0.500, 0.762, 0.052, 0.070),
            sill_profile(s, 0.000, 0.762, 0.052, 0.070),
            sill_profile(s, -0.500, 0.762, 0.052, 0.070),
            sill_profile(s, -0.805, 0.758, 0.048, 0.068),
        ]
        add_lofted_sections(bm, rings, cap_ends=True)

        # Lower pinch-weld seam flange along bottom outer margin (matches biw_991_front_tower_01.png!)
        add_box_car(bm, s * 0.782 - 0.006, s * 0.782 + 0.006, 0.196, 0.214, -0.785, 0.815, bevel=0.002)

        # Periodic circular drain / tooling boss collars along outer sill face (10 per side!)
        for k in range(10):
            pz = -0.700 + k * (1.420 / 9.0)
            add_cylinder_x(bm, s * 0.806, s * 0.815, 0.238, pz, r=0.011, segs=12)

        # Front & Rear contoured cast-aluminum underbody jacking pads (4 lifting points)
        for jz in (0.680, -0.680):
            add_box_car(bm, s * 0.745 - 0.034, s * 0.745 + 0.034, 0.194, 0.205, jz - 0.048, jz + 0.048, bevel=0.006)
            # Raised centering rim around lifting pad
            add_box_car(bm, s * 0.745 - 0.022, s * 0.745 + 0.022, 0.191, 0.196, jz - 0.032, jz + 0.032, bevel=0.004)

    return finalize_bmesh(bm, "BIW991__801_035__rocker_sills", mats["BIW_ExtrudedAluminum"], col)


def build_greenhouse_pillars(col, mats, datums):
    """PET 801-040 / 801-050 / WM 510555-514255: 22MnB5 hot-formed boron-steel safety cell —
    sculpted A-pillar hinge boxes, smooth Catmull-Rom cant-rail arch, flared B-pillar gussets,
    C-pillar sail webs, seamless roof headers & PR 651 sunroof aperture frame."""
    bm = bmesh.new()

    for s in (+1, -1):
        # 1. Sculpted Stamped A-Pillar Hinge Pillar Box (flared base -> cowl, with door-hinge pads!)
        a_hinge_stations = [
            (s * 0.735, 0.305, 0.795, 0.064, 0.088),
            (s * 0.722, 0.450, 0.800, 0.062, 0.082),
            (s * 0.700, 0.610, 0.805, 0.060, 0.078),
            (s * 0.665, 0.750, 0.808, 0.056, 0.074),
            (s * 0.625, 0.868, 0.810, 0.052, 0.068),
        ]
        swept_profile_var(
            bm,
            a_hinge_stations,
            lambda ww, hh: _profile_oct(ww, hh, 0.008),
            up_hint=(0.0, 0.0, 1.0),
        )
        # Upper & Lower Door-Hinge Mounting Pads + Bolt Bosses on A-pillar hinge box
        for hy, hx in [(0.420, 0.754), (0.710, 0.706)]:
            add_box_car(bm, s * (hx - 0.010), s * (hx + 0.010), hy - 0.036, hy + 0.036, 0.772, 0.824, bevel=0.004)
            for dy in (-0.020, 0.020):
                add_cylinder_x(bm, s * hx, s * (hx + 0.014), hy + dy, 0.798, r=0.0065, segs=6)

        # 2. Iconic 911 A-Pillar -> Roof Cant-Rail -> C-Pillar Continuous Arch (Smooth Catmull-Rom!)
        # Starts cleanly inside A-pillar cowl box (Z=0.805) and extends continuously to C-pillar/rear-rail node (Z=-1.565)!
        cant_ctrl = [
            (s * 0.625, 0.868, 0.798),   # A-pillar / cowl hinge-box seamless junction
            (s * 0.640, 0.885, 0.715),   # A-pillar base
            (s * 0.620, 0.980, 0.525),   # A-pillar mid-low
            (s * 0.584, 1.084, 0.370),   # A-pillar mid-high
            (s * 0.522, 1.192, 0.195),   # A-pillar / windshield header corner (strictly inside 11Mtl!)
            (s * 0.521, 1.242, 0.000),   # Roof cant-rail front
            (s * 0.524, 1.256, -0.220),  # Roof apex (strictly inside 11Mtl & above side glass!)
            (s * 0.524, 1.244, -0.440),  # B-pillar header junction
            (s * 0.522, 1.208, -0.680),  # Rear quarter cant-rail
            (s * 0.514, 1.167, -0.905),  # Rear glass header junction
            (s * 0.524, 1.074, -1.120),  # C-pillar upper
            (s * 0.534, 0.978, -1.335),  # C-pillar mid
            (s * 0.546, 0.902, -1.525),  # C-pillar lower
            (s * 0.550, 0.898, -1.568),  # Seamless overlap into rear engine-bay perimeter rail (ZERO GAP!)
        ]
        cant_pts = catmull_chain(cant_ctrl, segs_per_span=3)
        # Slightly wider/flatter in roof cant-rail, crisp stepped window flange throughout
        cant_stations = []
        for idx, (px, py, pz) in enumerate(cant_pts):
            # Wider C-pillar sail near rear (-1.57 <= pz <= -0.95)
            if -1.57 <= pz <= -0.95:
                w_loc, h_loc = 0.042, 0.030
            elif -0.95 < pz <= 0.20:
                w_loc, h_loc = 0.036, 0.028
            else:
                w_loc, h_loc = 0.034, 0.028
            cant_stations.append((px, py, pz, w_loc, h_loc))
        swept_profile_var(
            bm,
            cant_stations,
            lambda ww, hh: _profile_stepped_rail(ww, hh, flip_x=s),
            up_hint=(0.0, 1.0, 0.0),
        )

        # 3. Sculpted Flared 22MnB5 B-Pillar (matches biw_991_eurocarbody_01.jpg & biw_991_cutaway_02.jpg!)
        # Flares dramatically at sill base (156mm fore-aft), then rakes cleanly REARWARD above beltline
        # (Z=-0.552 @ Y=0.865 -> Z=-0.625 @ Y=1.210) to align 1:1 with the real 991.1 Coupe exterior B-pillar!
        b_stations = [
            (s * 0.742, 0.305, -0.515, 0.044, 0.156),  # flared sill torque base
            (s * 0.735, 0.450, -0.520, 0.042, 0.118),  # lower B-pillar retractor pocket zone
            (s * 0.720, 0.620, -0.530, 0.040, 0.092),  # mid-low
            (s * 0.680, 0.865, -0.552, 0.036, 0.064),  # beltline latch-striker zone (aligned w/ ext B-pillar!)
            (s * 0.612, 1.055, -0.588, 0.030, 0.044),  # upper glass-frame column (tucked strictly inside Alcantara trim!)
            (s * 0.522, 1.210, -0.620, 0.028, 0.044),  # strictly nested inside cant-rail at Z=-0.620 (zero top/rear poke!)
        ]
        swept_profile_var(
            bm,
            b_stations,
            lambda ww, hh: _profile_oct(ww, hh, 0.007),
            up_hint=(0.0, 0.0, 1.0),
        )
        # Curved forward B-pillar-to-sill concave gusset wing (matches biw_991_eurocarbody_01.jpg!)
        b_wing = [
            [(s * 0.722, 0.305, -0.445), (s * 0.760, 0.305, -0.445), (s * 0.760, 0.305, -0.380), (s * 0.722, 0.305, -0.380)],
            [(s * 0.720, 0.355, -0.453), (s * 0.758, 0.355, -0.453), (s * 0.758, 0.355, -0.420), (s * 0.720, 0.355, -0.420)],
            [(s * 0.716, 0.435, -0.464), (s * 0.754, 0.435, -0.464), (s * 0.754, 0.435, -0.448), (s * 0.716, 0.435, -0.448)],
        ]
        if s < 0:
            b_wing = [list(reversed(r)) for r in b_wing]
        add_lofted_sections(bm, b_wing, cap_ends=True)

        # B-pillar upper T-gusset nested flush inside cant-rail around Z=-0.55..-0.69
        swept_beam(
            bm,
            [
                (s * 0.522, 1.224, -0.550),
                (s * 0.521, 1.214, -0.625),
                (s * 0.520, 1.204, -0.695),
            ],
            w=0.032,
            h=0.022,
            ch=0.004,
        )
        # Door latch striker boss on B-pillar at beltline (Y=0.735)
        add_box_car(bm, s * 0.708 - 0.010, s * 0.708 + 0.010, 0.705, 0.775, -0.570, -0.508, bevel=0.004)

        # 4. Rear Quarter Waist/Beltline Beam + Sculpted Stamped C-Pillar Inner Sail Panel
        waist_pts = catmull_chain(
            [
                (s * 0.680, 0.865, -0.552),
                (s * 0.684, 0.865, -0.800),
                (s * 0.662, 0.870, -1.120),
                (s * 0.605, 0.885, -1.350),
                (s * 0.548, 0.900, -1.562),  # seamlessly meets C-pillar base & rear upper rail!
            ],
            segs_per_span=3,
        )
        swept_profile_var(
            bm,
            [(p[0], p[1], p[2], 0.040, 0.044) for p in waist_pts],
            lambda ww, hh: _profile_oct(ww, hh, 0.006),
        )

        # Sculpted Stamped C-Pillar Inner Sail Web (curved solid stamped sheet filling rear quarter sail,
        # matching biw_991_rohkar_01.jpg & biw_991_eurocarbody_01.jpg, strictly inside 11Mtl!)
        sail_rings = []
        sail_stations = [
            # (z, x_bot, y_bot, x_top, y_top)
            (-1.140, 0.648, 0.872, 0.526, 1.064),
            (-1.240, 0.628, 0.878, 0.530, 1.018),
            (-1.345, 0.602, 0.885, 0.535, 0.974),
            (-1.445, 0.574, 0.893, 0.541, 0.935),
            (-1.535, 0.552, 0.900, 0.546, 0.906),
        ]
        wt_sail = 0.014
        for z_s, xb, yb, xt, yt in sail_stations:
            r = [
                (s * (xb - wt_sail), yb, z_s),
                (s * xb, yb, z_s),
                (s * xt, yt, z_s),
                (s * (xt - wt_sail), yt, z_s),
            ]
            if s < 0:
                r = list(reversed(r))
            sail_rings.append(r)
        add_lofted_sections(bm, sail_rings, cap_ends=True)

        # Raised structural stiffening flange bordering the rear quarter-window trailing edge (Z=-1.14)
        swept_beam(
            bm,
            [
                (s * 0.646, 0.874, -1.140),
                (s * 0.586, 0.968, -1.140),
                (s * 0.526, 1.064, -1.140),
            ],
            w=0.024,
            h=0.024,
            ch=0.004,
            up_hint=(0.0, 0.0, 1.0),
        )

    # 5. Flush Tangent-Pitched Roof Cross-Bows (strictly nested inside cant-rails at ±xw -> ZERO edge step!)
    def add_flush_roof_bow(ctrl_pts, w_mid: float, h_mid: float, flange_w: float, up_hint=(0.0, 1.0, 0.0)):
        pts = catmull_chain(ctrl_pts, segs_per_span=4)
        st = []
        n = len(pts)
        for i, (px, py, pz) in enumerate(pts):
            u = i / max(1, n - 1)
            # Smoothly taper height/width at the left & right cant-rail junctions so bow sits 100% flush!
            k_end = 0.56 + 0.44 * math.sin(math.pi * u)
            st.append((px, py, pz, w_mid * k_end, h_mid * k_end))
        swept_profile_var(
            bm,
            st,
            lambda ww, hh: _profile_hat(ww, hh, flange_w=flange_w, flange_t=0.004),
            up_hint=up_hint,
        )

    # Front windshield header (pitched 26 deg forward to match exact 911 roofline/windshield tangent!)
    add_flush_roof_bow(
        [
            (-0.522, 1.190, 0.195),
            (-0.350, 1.219, 0.203),
            (0.000, 1.235, 0.208),
            (0.350, 1.219, 0.203),
            (0.522, 1.190, 0.195),
        ],
        w_mid=0.056,
        h_mid=0.018,
        flange_w=0.009,
        up_hint=(0.0, 0.90, 0.44),
    )

    # B-pillar roof cross-bow (Z=-0.440, flush into cant-rail at (±0.522, 1.241, -0.440)!)
    add_flush_roof_bow(
        [
            (-0.522, 1.241, -0.440),
            (-0.270, 1.264, -0.440),
            (0.000, 1.272, -0.440),
            (0.270, 1.264, -0.440),
            (0.522, 1.241, -0.440),
        ],
        w_mid=0.044,
        h_mid=0.018,
        flange_w=0.008,
        up_hint=(0.0, 1.0, 0.0),
    )

    # Rear glass upper header bow (pitched 23 deg rearward to match fastback rear-glass roofline tangent!)
    add_flush_roof_bow(
        [
            (-0.512, 1.164, -0.905),
            (-0.260, 1.192, -0.905),
            (0.000, 1.201, -0.905),
            (0.260, 1.192, -0.905),
            (0.512, 1.164, -0.905),
        ],
        w_mid=0.046,
        h_mid=0.018,
        flange_w=0.008,
        up_hint=(0.0, 0.92, -0.39),
    )

    # 6. PR 651 Sunroof Opening Longitudinal Reinforcement Frame Rails (exact flush Y matching front & B-pillar bows!)
    for s in (+1, -1):
        sr_pts = catmull_chain(
            [
                (s * 0.415, 1.208, 0.198),
                (s * 0.415, 1.245, 0.000),
                (s * 0.415, 1.255, -0.220),
                (s * 0.415, 1.249, -0.440),
            ],
            segs_per_span=4,
        )
        swept_beam(bm, sr_pts, w=0.024, h=0.013, ch=0.003)
    # Sunroof rear transverse reinforcement bow at Z=-0.260 (flush with sunroof rails!)
    sr_cross = catmull_chain(
        [
            (-0.416, 1.254, -0.260),
            (-0.210, 1.268, -0.260),
            (0.000, 1.272, -0.260),
            (0.210, 1.268, -0.260),
            (0.416, 1.254, -0.260),
        ],
        segs_per_span=4,
    )
    swept_beam(bm, sr_cross, w=0.026, h=0.013, ch=0.003)

    return finalize_bmesh(bm, "BIW991__801_040__greenhouse_pillars_22MnB5", mats["BIW_UltraHighStrength_22MnB5"], col)


def build_rear_bulkhead_towers_arches(col, mats, datums):
    """PET 801-070 / WM 536155 & 536855: Stamped corrugated rear cabin bulkhead,
    arched PDK collar, ribbed acoustic deck, die-cast ribbed rear damper towers & corrugated rear wheelhouses."""
    bm_steel = bmesh.new()
    bm_cast = bmesh.new()

    # 1. Rear cabin bulkhead / rear seat pan & firewall (clears driveline Y<=0.624 & Rear991 parcel shelf Y>=0.780!)
    for s in (+1, -1):
        x0, x1 = (0.235, 0.590) if s > 0 else (-0.590, -0.235)
        add_box_car(bm_steel, x0, x1, 0.435, 0.755, -1.065, -1.042, bevel=0.004)
        # Vertical stamped stiffening beads on rear firewall cabin face (+Z side, clear of rear seatback!)
        for rx in (0.315, 0.415, 0.515):
            add_trapezoid_bead_y(bm_steel, s * rx, 0.465, 0.725, -1.043, -1.032, 0.032, 0.016, taper_y=0.018)

        # Rear seat pan horizontal bridge (Z=-1.060..-0.820, Y=0.435..0.452 -> cleanly above rear subframe clevis!)
        add_box_car(bm_steel, x0, x1, 0.435, 0.452, -1.060, -0.820, bevel=0.004)
        # Stamped longitudinal seat-pan stiffening beads (top side Y=0.450..0.460)
        for rx in (0.320, 0.415, 0.510):
            add_trapezoid_bead_z(bm_steel, s * rx, 0.450, 0.460, -1.035, -0.840, 0.034, 0.018, taper_z=0.016)

    # Central arched bulkhead bridge over PDK transaxle (Y=0.640..0.770, Z=-1.065..-1.042)
    add_box_car(bm_steel, -0.250, 0.250, 0.640, 0.770, -1.065, -1.042, bevel=0.004)
    # Sculpted arched PDK transaxle tunnel stiffening collar framing the arch cleanly (|X|>=0.250 clears EVAP & coolant lines!)
    swept_beam(
        bm_steel,
        [
            (-0.262, 0.448, -1.044),
            (-0.260, 0.654, -1.044),
            (-0.150, 0.668, -1.044),
            (0.000, 0.674, -1.044),
            (0.150, 0.668, -1.044),
            (0.260, 0.654, -1.044),
            (0.262, 0.448, -1.044),
        ],
        w=0.018,
        h=0.018,
        ch=0.003,
        up_hint=(0.0, 0.0, 1.0),
    )

    # Upper rear firewall shelf cross-beam (Z=-1.075..-1.035, Y=0.758..0.786, strictly below Rear991 shelf Y>=0.790!)
    add_box_car(bm_steel, -0.620, 0.620, 0.758, 0.786, -1.075, -1.035, bevel=0.005)

    # Helper: seamless single-piece horizontal stamped plate with a true circular hole (ZERO seam bevels around the hole!)
    def add_plate_with_circular_hole_y(bm_t, x0, x1, y0, y1, z0, z1, cx, cz, r_hole, nseg=32):
        # Outer boundary points projected radially onto rectangle [x0,x1] x [z0,z1] from (cx, cz)
        # Ensure clean radial quads from inner circle -> outer rectangle!
        def ray_rect_hit(ca, sa):
            ts = []
            if abs(ca) > 1e-8:
                t = (x1 - cx) / ca if ca > 0 else (x0 - cx) / ca
                if t > 0:
                    ts.append(t)
            if abs(sa) > 1e-8:
                t = (z1 - cz) / sa if sa > 0 else (z0 - cz) / sa
                if t > 0:
                    ts.append(t)
            tmin = min(ts)
            return cx + ca * tmin, cz + sa * tmin

        in_bot, in_top, out_bot, out_top = [], [], [], []
        for k in range(nseg):
            a = 2.0 * math.pi * k / nseg
            ca, sa = math.cos(a), math.sin(a)
            ix, iz = cx + r_hole * ca, cz + r_hole * sa
            ox, oz = ray_rect_hit(ca, sa)
            in_bot.append(bm_t.verts.new(c2b(ix, y0, iz)))
            in_top.append(bm_t.verts.new(c2b(ix, y1, iz)))
            out_bot.append(bm_t.verts.new(c2b(ox, y0, oz)))
            out_top.append(bm_t.verts.new(c2b(ox, y1, oz)))
        for k in range(nseg):
            kn = (k + 1) % nseg
            # Top face (+Y), Bottom face (-Y), Inner bore wall, Outer perimeter wall
            bm_t.faces.new((in_top[k], out_top[k], out_top[kn], in_top[kn]))
            bm_t.faces.new((out_bot[k], in_bot[k], in_bot[kn], out_bot[kn]))
            bm_t.faces.new((in_bot[k], in_top[k], in_top[kn], in_bot[kn]))
            bm_t.faces.new((out_top[k], out_bot[k], out_bot[kn], out_top[kn]))

    # Rear parcel-shelf / upper engine-bay acoustic firewall deck (Z=-1.675..-1.045, Y=0.764..0.784)
    # Extends rearward to Z=-1.675 (completely shielding lowered intake plenum Y<=0.745 from rear glass!)
    # WITH REAL SEAMLESS Ø52mm Sound Symposer pass-through hole at (X=+0.265, Z=-1.485)!
    sh_x, sh_z = 0.265, -1.485
    z_deck_rear = -1.675
    add_box_car(bm_steel, -0.520, 0.145, 0.764, 0.784, z_deck_rear, -1.045, bevel=0.003)
    add_box_car(bm_steel, 0.385, 0.520, 0.764, 0.784, z_deck_rear, -1.045, bevel=0.003)
    add_box_car(bm_steel, 0.145, 0.385, 0.764, 0.784, z_deck_rear, -1.560, bevel=0.002)
    add_box_car(bm_steel, 0.145, 0.385, 0.764, 0.784, -1.410, -1.045, bevel=0.002)
    add_plate_with_circular_hole_y(bm_steel, 0.145, 0.385, 0.764, 0.784, -1.560, -1.410, sh_x, sh_z, r_hole=0.026, nseg=36)
    # Rolled rear engine-bay forward closing flange cross-beam framing the rear decklid opening (Z=-1.682..-1.652)
    add_box_car(bm_steel, -0.530, 0.530, 0.760, 0.790, -1.682, -1.652, bevel=0.005)
    # 5 stamped longitudinal stiffening flutes on top of lower rear firewall deck (stop cleanly before stepped rear ledge Z=-1.440!)
    for rx in (-0.36, -0.18, 0.0, 0.18, 0.36):
        add_trapezoid_bead_z(bm_steel, rx, 0.782, 0.790, -1.430, -1.070, 0.044, 0.024, taper_z=0.020)

    # OEM 991.1 Stamped BIW Rear-Window Lower Cross-Member & Continuous Stepped Sound-Symposer Shelf Ledge
    # (Grounded directly in real 991.1 rear-window disassembly photos!)
    # 1) Full-span arched upper rear-window lower glass-bonding cross-member spanning X=[-0.548..+0.548]
    #    Welds seamlessly into left/right C-pillar base & waist rails (±0.548, 0.900, -1.562) with ZERO shell protrusion!
    rw_xs = [-0.548, -0.460, -0.350, -0.220, -0.110, 0.000, 0.110, 0.220, 0.350, 0.460, 0.548]
    rw_beam_rings = []
    rw_lip_rings = []
    rear_rise_rings = []
    for xi in rw_xs:
        u = (xi / 0.548) ** 2
        y_drop = 0.056 * u
        z_fwd = 0.012 * u
        y_bot = 0.924 - y_drop * 0.68
        y_top = 0.986 - y_drop
        z_r = -1.568 + z_fwd
        z_f = -1.522 + z_fwd * 0.55
        rw_beam_rings.append(
            [
                (xi, y_bot, z_f),
                (xi, y_bot, z_r),
                (xi, y_top, z_r),
                (xi, y_top, z_f),
            ]
        )
        # Upper glass-bonding flange lip behind cross-member
        yl_bot = 0.970 - y_drop
        yl_top = 0.986 - y_drop
        zl_r = -1.592 + z_fwd * 1.15
        zl_f = -1.552 + z_fwd * 0.85
        rw_lip_rings.append(
            [
                (xi, yl_bot, zl_f),
                (xi, yl_bot, zl_r),
                (xi, yl_top, zl_r),
                (xi, yl_top, zl_f),
            ]
        )
        # Rear sloped closing bulkhead connecting lower firewall deck (Z=-1.668, Y=0.780) up to arched beam
        x_base = max(-0.518, min(0.518, xi))
        rear_rise_rings.append(
            [
                (x_base, 0.780, -1.668),
                (x_base, 0.780, -1.646),
                (xi, y_bot + 0.014, z_r + 0.014),
                (xi, y_bot + 0.014, z_r - 0.008),
            ]
        )
    add_lofted_sections(bm_steel, rw_beam_rings, cap_ends=True)
    add_lofted_sections(bm_steel, rw_lip_rings, cap_ends=True)
    add_lofted_sections(bm_steel, rear_rise_rings, cap_ends=True)

    # 2) Continuous Full-Width Stepped BIW Rear Shelf Ledge (X=[-0.515..+0.515], Z=[-1.560..-1.440], Y=0.780..0.854)
    #    Vertical stamped front riser wall seals seamlessly to lower firewall deck (NO floating diving-board plate!)
    add_box_car(bm_steel, -0.515, 0.515, 0.780, 0.852, -1.448, -1.438, bevel=0.002)
    #    Flush horizontal top deck with ONE seamless circular Ø46mm hole at (X=+0.265, Z=-1.485) (zero seam lines!)
    add_box_car(bm_steel, -0.515, 0.145, 0.844, 0.854, -1.560, -1.440, bevel=0.002)
    add_box_car(bm_steel, 0.385, 0.515, 0.844, 0.854, -1.560, -1.440, bevel=0.002)
    add_plate_with_circular_hole_y(bm_steel, 0.145, 0.385, 0.844, 0.854, -1.560, -1.440, sh_x, sh_z, r_hole=0.023, nseg=36)

    # 3) 3 Stamped Downward Mounting Gusset Tabs on forward cabin face of rear-window cross-member (exact match to Photo 1!)
    #    Outer two tabs weld cleanly down onto the stepped BIW shelf ledge (Y=0.854), framing the driver-side
    #    Sound Symposer acoustic pocket X=[+0.16..+0.32]!
    for gx, ghw, y_lo in ((-0.26, 0.048, 0.852), (0.04, 0.044, 0.882), (0.37, 0.042, 0.852)):
        u = (gx / 0.548) ** 2
        y_hi = 0.928 - 0.056 * 0.68 * u
        z_f = -1.522 + 0.012 * 0.55 * u
        add_box_car(bm_steel, gx - ghw, gx + ghw, y_lo, y_hi, z_f - 0.014, z_f, bevel=0.003)
        # Subtle stamped perimeter emboss rib on each downward gusset tab
        add_box_car(bm_steel, gx - ghw * 0.55, gx + ghw * 0.55, y_lo + 0.010, y_hi - 0.010, z_f - 0.002, z_f + 0.003, bevel=0.0015)
    # 4 stamped horizontal clip-boss emboss pads along the cabin face of the rear-window cross-member (matches Photo 1!)
    for ex in (-0.34, -0.14, 0.06, 0.28):
        u = (ex / 0.548) ** 2
        yc = 0.954 - 0.056 * 0.82 * u
        z_f = -1.522 + 0.012 * 0.55 * u
        add_box_car(bm_steel, ex - 0.022, ex + 0.022, yc - 0.011, yc + 0.011, z_f - 0.002, z_f + 0.004, bevel=0.002)

    # Rear corrugated inner wheel housings + die-cast ribbed rear damper towers
    for s in (+1, -1):
        # Mated 1:1 to Rear_5Link_Left/Right damper top plate (strut_top_x=±0.528, strut_top_z=-1.148, Y_max=0.7373)
        tx, ty, tz = s * 0.528, 0.768, -1.148

        # Stepped machined cast-Al rear damper top mount ring (lower seat Y=0.740 -> +2.7mm mating gap!)
        add_hollow_cylinder_y(bm_cast, tx, tz, ty - 0.028, ty - 0.004, r_outer=0.078, r_inner=0.042, segs=28)
        add_hollow_cylinder_y(bm_cast, tx, tz, ty - 0.005, ty + 0.002, r_outer=0.068, r_inner=0.043, segs=28)
        for k in range(3):
            a = math.radians(30 + k * 120)
            sx_b, sz_b = tx + 0.056 * math.cos(a), tz + 0.056 * math.sin(a)
            add_cylinder_y(bm_cast, sx_b, sz_b, ty - 0.012, ty + 0.002, r=0.013, segs=12)
            add_cylinder_y(bm_cast, sx_b, sz_b, ty + 0.002, ty + 0.009, r=0.008, segs=6)
            add_cylinder_y(bm_cast, sx_b, sz_b, ty + 0.009, ty + 0.014, r=0.0045, segs=10)

        # Hollow cast-aluminum rear damper tower (open bottom at Y=0.460 clears rear CV axle & coilover!)
        outer_rings, inner_rings = [], []
        wall_t = 0.010
        for y_lvl, rx, rz, cx_off in [
            (0.746, 0.078, 0.088, 0.000),
            (0.680, 0.082, 0.098, 0.002),
            (0.600, 0.085, 0.111, 0.005),
            (0.530, 0.085, 0.120, 0.007),
            (0.460, 0.082, 0.125, 0.008),
        ]:
            cx = tx + s * cx_off
            ro, ri = [], []
            for k in range(28):
                a = 2.0 * math.pi * k / 28
                ca, sa = math.cos(a), math.sin(a)
                ro.append((cx + rx * ca, y_lvl, tz + rz * sa))
                ri.append((cx + (rx - wall_t) * ca, y_lvl, tz + (rz - wall_t) * sa))
            outer_rings.append(ro)
            inner_rings.append(ri)
        add_hollow_lofted_shell(bm_cast, outer_rings, inner_rings)

        # 8 external radial die-cast stiffening ribs along rear damper tower barrel!
        for k in range(8):
            ang = math.radians(22.5 + k * 45.0)
            ca, sa = math.cos(ang), math.sin(ang)
            outboard_fac = 0.65 if (ca * s > 0.35) else 1.0
            rib_rings = []
            for y_lvl, rx, rz, cx_off, proj in [
                (0.764, 0.077, 0.086, 0.000, 0.005 * outboard_fac),
                (0.700, 0.081, 0.095, 0.002, 0.009 * outboard_fac),
                (0.590, 0.085, 0.112, 0.005, 0.009 * outboard_fac),
                (0.475, 0.082, 0.124, 0.008, 0.004 * outboard_fac),
            ]:
                cx = tx + s * cx_off
                tx_v, tz_v = -sa * 0.005, ca * 0.005
                r_in_x, r_in_z = cx + (rx - 0.003) * ca, tz + (rz - 0.003) * sa
                r_out_x, r_out_z = cx + (rx + proj) * ca, tz + (rz + proj) * sa
                rib_rings.append(
                    [
                        (r_in_x - tx_v, y_lvl, r_in_z - tz_v),
                        (r_in_x + tx_v, y_lvl, r_in_z + tz_v),
                        (r_out_x + tx_v * 0.55, y_lvl, r_out_z + tz_v * 0.55),
                        (r_out_x - tx_v * 0.55, y_lvl, r_out_z - tz_v * 0.55),
                    ]
                )
            add_lofted_sections(bm_cast, rib_rings, cap_ends=True)

        # Horizontal cast reinforcement shelf bridging rear damper tower top -> inner wheelhouse arch crown (NO upward stub!)
        swept_beam(
            bm_cast,
            [
                (tx + s * 0.050, 0.758, tz),
                (s * 0.642, 0.764, tz),
            ],
            w=0.072,
            h=0.026,
            ch=0.005,
            up_hint=(0.0, 0.0, 1.0),
        )

        # Forward Rear-Wheelhouse Closing Bulkhead tying sill torque-box -> B-pillar rear -> rear wheelhouse arch!
        # Stays strictly forward of rear tire (Z=-0.815..-0.795; rear tire front edge is Z=-0.854 -> >=40mm tire clearance!)
        fwd_rwh_rings = [
            [(s * 0.595, 0.295, -0.818), (s * 0.738, 0.295, -0.818), (s * 0.738, 0.295, -0.800), (s * 0.595, 0.295, -0.800)],
            [(s * 0.595, 0.555, -0.818), (s * 0.722, 0.555, -0.818), (s * 0.722, 0.555, -0.800), (s * 0.595, 0.555, -0.800)],
            [(s * 0.598, 0.852, -0.818), (s * 0.678, 0.852, -0.818), (s * 0.678, 0.852, -0.800), (s * 0.598, 0.852, -0.800)],
        ]
        if s < 0:
            fwd_rwh_rings = [list(reversed(r)) for r in fwd_rwh_rings]
        add_lofted_sections(bm_steel, fwd_rwh_rings, cap_ends=True)

        # Contoured Rear Quarter Inner Side Panel bridging B-pillar (Z=-0.52) -> Rear Wheelhouse Bulkhead (Z=-0.81)!
        # Matches Porsche 991 stamped rear quarter structure (biw_991_eurocarbody_01.jpg & rohkar_01.jpg)!
        rq_side_rings = [
            [(s * 0.716, 0.315, -0.525), (s * 0.732, 0.315, -0.525), (s * 0.732, 0.315, -0.808), (s * 0.716, 0.315, -0.808)],
            [(s * 0.706, 0.560, -0.525), (s * 0.722, 0.560, -0.525), (s * 0.722, 0.560, -0.808), (s * 0.706, 0.560, -0.808)],
            [(s * 0.668, 0.858, -0.525), (s * 0.684, 0.858, -0.525), (s * 0.684, 0.858, -0.808), (s * 0.668, 0.858, -0.808)],
        ]
        if s < 0:
            rq_side_rings = [list(reversed(r)) for r in rq_side_rings]
        add_lofted_sections(bm_steel, rq_side_rings, cap_ends=True)
        # 2 horizontal stamped stiffening ribs along outer face of rear-quarter inner side panel
        for y_rib, x_rib in [(0.480, 0.725), (0.680, 0.706)]:
            swept_beam(
                bm_steel,
                [(s * x_rib, y_rib, -0.555), (s * x_rib, y_rib, -0.785)],
                w=0.012,
                h=0.032,
                ch=0.004,
            )

        # Rear Quarter Inner Wheelhouse Upper Dome Web smoothly bridging fwd_rwh_rings (Z=-0.81) -> arch crown -> C-pillar base (Z=-1.52)!
        # Matches Porsche 991 iconic stamped rear inner quarter structure (biw_991_eurocarbody_01.jpg & rohkar_01.jpg)!
        rwh_top_rings = []
        for z_w, y_arch, x_w, y_top in [
            (-0.815, 0.455, 0.678, 0.858),
            (-0.920, 0.640, 0.674, 0.862),
            (-1.050, 0.735, 0.665, 0.865),
            (-1.212, 0.768, 0.652, 0.868),
            (-1.360, 0.738, 0.625, 0.878),
            (-1.495, 0.665, 0.578, 0.892),
        ]:
            r = [
                (s * (x_w - 0.014), y_arch, z_w),
                (s * x_w, y_arch, z_w),
                (s * (x_w - 0.006), y_top, z_w),
                (s * (x_w - 0.020), y_top, z_w),
            ]
            if s < 0:
                r = list(reversed(r))
            rwh_top_rings.append(r)
        add_lofted_sections(bm_steel, rwh_top_rings, cap_ends=True)

        # Corrugated Rear Inner Wheel Housing Arch (WM 536855): clears rear tire & PASM coilover!
        add_corrugated_arch_shell(
            bm_steel,
            s,
            x_in=0.635,
            x_out=0.775,
            cz=-1.2124,
            cy=0.3585,
            r_in=0.402,
            r_out=0.418,
            a_start_deg=26,
            a_end_deg=154,
            steps=24,
            n_ribs=7,
        )

    o_steel = finalize_bmesh(bm_steel, "BIW991__801_070__rear_bulkhead_wheel_housings", mats["BIW_HighStrengthSteel"], col)
    o_cast = finalize_bmesh(bm_cast, "BIW991__801_070__rear_strut_towers", mats["BIW_CastAluminum"], col)
    return o_steel, o_cast


def build_rear_engine_cradle_frame(col, mats, datums):
    """PET 801-075 / 801-090 / WM 530255 & 534455: Cast/extruded rear side members,
    ribbed rear subframe pads, cast PADM engine mounts, bolted rear crash boxes,
    twin-channel rear bumper beam & continuous C-pillar-to-tail engine-bay frame."""
    bm = bmesh.new()

    for s in (+1, -1):
        # Twin rear longitudinal side members (cleanly outboard of engine-991 & inboard of rear tire/coilover!)
        rings = [
            rect_ring_xy(s * 0.560, 0.275, -0.785, 0.048, 0.052, ch=0.009),  # floor/sill torque box
            rect_ring_xy(s * 0.450, 0.465, -0.960, 0.038, 0.048, ch=0.008),  # inboard of rear PASM coilover
            rect_ring_xy(s * 0.446, 0.525, -1.212, 0.038, 0.048, ch=0.008),  # arched over rear CV axle
            rect_ring_xy(s * 0.485, 0.515, -1.495, 0.044, 0.050, ch=0.009),  # rear subframe aft mount
            rect_ring_xy(s * 0.488, 0.495, -1.650, 0.045, 0.054, ch=0.009),  # mid engine bay
            rect_ring_xy(s * 0.490, 0.485, -1.780, 0.046, 0.056, ch=0.009),  # PADM engine-mount rail
            rect_ring_xy(s * 0.495, 0.485, -1.965, 0.046, 0.060, ch=0.009),  # rear crash-box mount face
        ]
        add_lofted_sections(bm, rings, cap_ends=True)

        # Cast reinforcement web bosses along outer flank of rear longitudinal rail (matches stripped_03!)
        for bz in (-1.58, -1.72, -1.87):
            add_cylinder_x(bm, s * 0.534, s * 0.544, 0.490, bz, r=0.022, segs=16)

        # Diagonal torque-box outrigger tying rocker sill into rear side member + upper gusset
        swept_beam(
            bm,
            [
                (s * 0.745, 0.265, -0.785),
                (s * 0.560, 0.275, -0.815),
            ],
            w=0.082,
            h=0.086,
            ch=0.008,
        )
        swept_beam(
            bm,
            [
                (s * 0.735, 0.308, -0.788),
                (s * 0.565, 0.315, -0.815),
            ],
            w=0.044,
            h=0.024,
            ch=0.004,
        )

        # Bolted Rear Bumper Crash-Box Flange Plate (distinctive square flange in p1586 & stripped_03!)
        add_bolted_flange_z(bm, s * 0.495, 0.485, -1.985, -1.965, 0.064, 0.070, bolt_dir=-1.0)
        # Extruded rear crash-box crush tube bridging flange plate smoothly into rear bumper beam
        add_lofted_sections(
            bm,
            [
                rect_ring_xy(s * 0.495, 0.485, -1.984, 0.038, 0.044, ch=0.008),
                rect_ring_xy(s * 0.495, 0.485, -2.015, 0.036, 0.042, ch=0.008),
            ],
            cap_ends=True,
        )

        # Rear axle-carrier (subframe) 4 cast drop pedestals & machined mating bosses (mated 1:1 to Rear_Subframe_Cradle OEM eyes!)
        # Forward sweeping-arm bushing barrel (X=±0.455, Z=-0.885, Y_sub_top=0.257 -> boss bottom Y=0.260, +3mm gap)
        # Rear cantilevered tower arm ear     (X=±0.450, Z=-1.322, Y_sub_top=0.419 -> boss bottom Y=0.422, +3mm gap)
        for rx_rail, ry_rail, x_m, z_m, y_m in [
            (0.492, 0.375, 0.455, -0.885, 0.260),
            (0.460, 0.505, 0.450, -1.322, 0.422),
        ]:
            swept_beam(
                bm,
                [
                    (s * rx_rail, ry_rail, z_m),
                    (s * x_m, y_m + 0.032, z_m),
                ],
                w=0.044,
                h=0.044,
                ch=0.006,
            )
            add_cylinder_y(bm, s * x_m, z_m, y_m + 0.012, y_m + 0.044, r=0.028, segs=18)
            add_cylinder_y(bm, s * x_m, z_m, y_m, y_m + 0.014, r=0.022, segs=18)

        # Ribbed Cast PADM Dynamic Engine Mount Cantilever Bracket (X=±0.385, Y=0.565, Z=-1.800)
        swept_beam(
            bm,
            [
                (s * 0.490, 0.495, -1.800),
                (s * 0.385, 0.565, -1.800),
            ],
            w=0.064,
            h=0.046,
            ch=0.006,
        )
        # Fore & aft triangular cast gusset webs flanking the PADM cantilever
        for dz_g in (-0.036, 0.036):
            swept_beam(
                bm,
                [
                    (s * 0.488, 0.525, -1.800 + dz_g),
                    (s * 0.402, 0.568, -1.800 + dz_g * 0.55),
                ],
                w=0.014,
                h=0.022,
                ch=0.003,
            )
        # Machined PADM circular mounting cup & top flange stud
        add_cylinder_y(bm, s * 0.385, -1.800, 0.545, 0.585, r=0.028, segs=20)
        add_cylinder_y(bm, s * 0.385, -1.800, 0.584, 0.594, r=0.012, segs=6)

        # Continuous Rear Engine-Bay Upper Perimeter Rail — starts RIGHT AT C-pillar base (Z=-1.525) for ZERO GAP!
        upper_ctrl = [
            (s * 0.546, 0.902, -1.525),  # seamless overlap with C-pillar base & waist beam!
            (s * 0.550, 0.896, -1.585),
            (s * 0.532, 0.836, -1.780),
            (s * 0.500, 0.752, -1.975),
        ]
        upper_pts = catmull_chain(upper_ctrl, segs_per_span=3)
        swept_profile_var(
            bm,
            [(p[0], p[1], p[2], 0.046, 0.044) for p in upper_pts],
            lambda ww, hh: _profile_stepped_rail(ww, hh, flip_x=s),
        )
        # Rear decklid-hinge cast mounting pad along upper perimeter rail (Z=-1.64)
        add_box_car(bm, s * 0.540 - 0.024, s * 0.540 + 0.024, 0.855, 0.885, -1.685, -1.605, bevel=0.004)

        # Vertical rear corner post connecting lower crash-box flange to upper decklid frame + diagonal brace
        add_box_car(bm, s * 0.500 - 0.028, s * 0.500 + 0.028, 0.530, 0.755, -1.982, -1.940, bevel=0.006)
        add_trapezoid_bead_y(bm, s * 0.500, 0.555, 0.735, -1.981, -1.990, 0.028, 0.014, taper_y=0.014)
        # Forward diagonal shear brace from upper rear corner down to side rail (Z=-1.82..-1.96)
        swept_beam(
            bm,
            [
                (s * 0.505, 0.742, -1.955),
                (s * 0.492, 0.530, -1.845),
            ],
            w=0.024,
            h=0.026,
            ch=0.004,
        )

    # Sculpted Rear Engine-Bay Upper Lock-Carrier Cross-Member (smooth Catmull-Rom hat-section!)
    lock_pts = catmull_chain(
        [
            (-0.520, 0.755, -1.975),
            (-0.260, 0.770, -2.015),
            (0.000, 0.775, -2.025),
            (0.260, 0.770, -2.015),
            (0.520, 0.755, -1.975),
        ],
        segs_per_span=3,
    )
    swept_profile_var(
        bm,
        [(p[0], p[1], p[2], 0.054, 0.042) for p in lock_pts],
        lambda ww, hh: _profile_hat(ww, hh, flange_w=0.008, flange_t=0.005),
        up_hint=(0.0, 0.0, 1.0),
    )
    # Central Rear Decklid Latch Striker Pocket & 2 Bolt Bosses
    add_box_car(bm, -0.068, 0.068, 0.738, 0.782, -2.042, -1.998, bevel=0.005)
    for sx in (-1, 1):
        add_cylinder_y(bm, sx * 0.045, -2.022, 0.780, 0.787, r=0.0065, segs=6)

    # Sculpted Twin-Channel Rear Aluminum Bumper Impact Cross-Beam (clears exhaust tips Y<=0.43!)
    rbumper_pts = catmull_chain(
        [
            (-0.625, 0.485, -1.955),
            (-0.495, 0.485, -2.015),
            (-0.250, 0.485, -2.045),
            (0.000, 0.485, -2.055),
            (0.250, 0.485, -2.045),
            (0.495, 0.485, -2.015),
            (0.625, 0.485, -1.955),
        ],
        segs_per_span=3,
    )
    swept_profile_var(
        bm,
        [(p[0], p[1], p[2], 0.054, 0.094) for p in rbumper_pts],
        lambda ww, hh: _profile_channel(ww, hh, flute_depth=0.010),
    )
    # Rear right threaded Tow-Hook Receiver Boss (X=-0.34, Z=-2.03..-2.07)
    add_hollow_cylinder_z(bm, -0.340, 0.485, -2.070, -2.030, r_outer=0.018, r_inner=0.0095, segs=18)

    # Ribbed Rear Cross-Member Bridge (WM 534455) tying rear damper towers across top of engine bay (Z=-1.148)
    swept_profile_var(
        bm,
        [
            (-0.535, 0.760, -1.148, 0.066, 0.028),
            (0.000, 0.760, -1.148, 0.066, 0.028),
            (0.535, 0.760, -1.148, 0.066, 0.028),
        ],
        lambda ww, hh: _profile_hat(ww, hh, flange_w=0.012, flange_t=0.005),
        up_hint=(0.0, 1.0, 0.0),
    )

    return finalize_bmesh(bm, "BIW991__801_090__rear_engine_cradle_frame", mats["BIW_CastAluminum"], col)


def add_anchor_empties(col, datums):
    """Create named Empty nodes (`Anchor991__*`) for every hardpoint in `biw-datums-991.json`."""
    created = []
    for key, spec in datums["anchors"].items():
        emp = bpy.data.objects.new(f"Anchor991__{key}", None)
        emp.empty_display_type = "PLAIN_AXES"
        emp.empty_display_size = 0.06
        emp.location = c2b(*spec["pos"])
        emp["pet"] = spec.get("pet", "")
        emp["note"] = spec.get("note", "")
        col.objects.link(emp)
        created.append(emp)
    return created


# ---------------------------------------------------------------------------
# Shell Import (normalized to exact `prepareCarrera991()` space) & Clearance Audit
# ---------------------------------------------------------------------------
def import_normalized_shell(col_name: str = "RefShell991"):
    shell_col = bpy.data.collections.new(col_name)
    bpy.context.scene.collection.children.link(shell_col)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SHELL_GLB))
    imported = [o for o in bpy.data.objects if o not in before]
    for o in imported:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        shell_col.objects.link(o)

    root = bpy.data.objects.new("RefShell991__Root", None)
    shell_col.objects.link(root)
    for o in imported:
        if o.parent is None:
            o.parent = root

    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    meshes = [o for o in imported if o.type == "MESH"]
    for o in meshes:
        mw = o.matrix_world
        for v in o.data.vertices:
            gx, gy, gz = b2c(mw @ v.co)
            xs.append(gx)
            ys.append(gy)
            zs.append(gz)
    sx, sy, sz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    length_axis = sz if sz > sx else max(sx, sy, sz)
    sf = 4.491 / length_axis

    root.scale = (sf, sf, sf)
    bpy.context.view_layer.update()

    xs2, ys2, zs2 = [], [], []
    for o in meshes:
        mw = o.matrix_world
        for v in o.data.vertices:
            gx, gy, gz = b2c(mw @ v.co)
            xs2.append(gx)
            ys2.append(gy)
            zs2.append(gz)
    cx = 0.5 * (min(xs2) + max(xs2))
    cy_min = min(ys2)
    cz = 0.5 * (min(zs2) + max(zs2))
    root.location = c2b(-cx, -cy_min, -cz)
    bpy.context.view_layer.update()
    return shell_col, root, meshes


def build_bvh_for_meshes(objs):
    bm = bmesh.new()
    for o in objs:
        me = o.data
        mw = o.matrix_world
        vmap = [bm.verts.new(mw @ v.co) for v in me.vertices]
        for poly in me.polygons:
            vs = [vmap[i] for i in poly.vertices]
            try:
                bm.faces.new(vs)
            except ValueError:
                pass
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def audit_biw_against_shell(biw_objs, shell_meshes):
    """Quantitative clearance & penetration audit of every BIW module against outer shell, tires & interior."""
    def by_mat(mat_names):
        out = []
        for o in shell_meshes:
            ms = [m.name for m in o.data.materials if m]
            if any(n in ms for n in mat_names):
                out.append(o)
        return out

    body_objs = by_mat({"11Mtl"})
    tire_objs = by_mat({"T1Mtl"})
    int_objs = by_mat({"Sw1Mtl"})

    bvh_tire = build_bvh_for_meshes(tire_objs) if tire_objs else None
    bvh_int = build_bvh_for_meshes(int_objs) if int_objs else None
    bvh_body = build_bvh_for_meshes(body_objs) if body_objs else None

    results = {}
    for o in biw_objs:
        mw = o.matrix_world
        verts_bl = [mw @ v.co for v in o.data.vertices]
        verts_car = [b2c(v) for v in verts_bl]

        min_tire_mm = 9999.0
        if bvh_tire:
            for v in verts_bl:
                _, _, _, d = bvh_tire.find_nearest(v)
                if d is not None and d * 1000 < min_tire_mm:
                    min_tire_mm = d * 1000

        min_int_mm = 9999.0
        if bvh_int:
            for v in verts_bl:
                _, _, _, d = bvh_int.find_nearest(v)
                if d is not None and d * 1000 < min_int_mm:
                    min_int_mm = d * 1000

        protrusions = []
        if bvh_body:
            for v_bl, (gx, gy, gz) in zip(verts_bl, verts_car):
                if abs(gx) > 0.25:
                    origin = c2b(0.0, gy, gz)
                    direction = (v_bl - origin).normalized()
                    hit, _, _, dist = bvh_body.ray_cast(origin, direction, abs(gx) + 0.5)
                    if hit is not None and dist < abs(gx) - 0.005:
                        out_origin = c2b(math.copysign(1.2, gx), gy, gz)
                        in_dir = (origin - out_origin).normalized()
                        hit_out, _, _, _ = bvh_body.ray_cast(out_origin, in_dir, 1.2)
                        if hit_out is not None:
                            skin_x = abs(b2c(hit_out)[0])
                            if abs(gx) > skin_x + 0.004:
                                protrusions.append(
                                    (
                                        round(gx * 1000, 1),
                                        round(gy * 1000, 1),
                                        round(gz * 1000, 1),
                                        round((abs(gx) - skin_x) * 1000, 1),
                                    )
                                )
                if gy > 0.55:
                    top_origin = c2b(gx, 1.8, gz)
                    down_dir = c2b(0, -1, 0).normalized()
                    hit_top, _, _, _ = bvh_body.ray_cast(top_origin, down_dir, 1.5)
                    if hit_top is not None:
                        skin_y = b2c(hit_top)[1]
                        if gy > skin_y + 0.004:
                            protrusions.append(
                                (
                                    round(gx * 1000, 1),
                                    round(gy * 1000, 1),
                                    round(gz * 1000, 1),
                                    round((gy - skin_y) * 1000, 1),
                                )
                            )

        xs = [p[0] * 1000 for p in verts_car]
        ys = [p[1] * 1000 for p in verts_car]
        zs = [p[2] * 1000 for p in verts_car]
        results[o.name] = {
            "bbox_mm": {
                "x": [round(min(xs), 1), round(max(xs), 1)],
                "y": [round(min(ys), 1), round(max(ys), 1)],
                "z": [round(min(zs), 1), round(max(zs), 1)],
            },
            "tris": sum(max(1, len(p.vertices) - 2) for p in o.data.polygons),
            "min_tire_clearance_mm": round(min_tire_mm, 1),
            "min_interior_dist_mm": round(min_int_mm, 1),
            "skin_protrusion_count": len(protrusions),
            "worst_protrusions_mm": sorted(protrusions, key=lambda p: -p[3])[:5],
        }
    return results


# ---------------------------------------------------------------------------
# Studio & Ghost-Shell Verification Renders
# ---------------------------------------------------------------------------
def make_ghost_material(name: str, rgba, alpha: float):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Alpha"].default_value = alpha
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    return m


def render_verification_views(biw_objs, shell_meshes, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    tk.setup_cycles(samples=48, res=(1024, 640))
    verts_biw = tk.gather_verts(biw_objs)
    zmin = float(verts_biw[:, 2].min())
    stage = tk.setup_stage(zmin - 0.02, hdri="studio.exr", hdri_strength=0.65)

    for o in shell_meshes:
        o.hide_render = True
        o.hide_viewport = True

    standalone_views = [
        ("biw_front34", 42, 24, 52, False),
        ("biw_rear34", 138, 24, 52, False),
        ("biw_side", 90, 2, 85, True),
        ("biw_top", 90, 89, 85, True),
        ("biw_bottom", 90, -89, 85, True),
    ]
    for name, az, el, lens, ortho in standalone_views:
        tk.render_view(
            stage,
            verts_biw,
            tk.sph(az, el),
            str(out_dir / f"{name}.png"),
            lens=lens,
            ortho=ortho,
            margin=0.08,
        )

    m_ghost_body = make_ghost_material("GhostBody", (0.18, 0.52, 0.90, 1.0), 0.14)
    m_ghost_glass = make_ghost_material("GhostGlass", (0.55, 0.80, 0.95, 1.0), 0.10)
    m_ghost_tire = make_ghost_material("GhostTire", (0.06, 0.06, 0.07, 1.0), 0.35)
    m_ghost_int = make_ghost_material("GhostInt", (0.70, 0.35, 0.22, 1.0), 0.14)

    visible_shell = []
    for o in shell_meshes:
        ms = [m.name for m in o.data.materials if m]
        if "11Mtl" in ms:
            o.data.materials.clear()
            o.data.materials.append(m_ghost_body)
            o.hide_render = False
            visible_shell.append(o)
        elif "Window1Mtl" in ms:
            o.data.materials.clear()
            o.data.materials.append(m_ghost_glass)
            o.hide_render = False
            visible_shell.append(o)
        elif "T1Mtl" in ms or "Ri1Mtl" in ms:
            o.data.materials.clear()
            o.data.materials.append(m_ghost_tire)
            o.hide_render = False
            visible_shell.append(o)
        elif "Sw1Mtl" in ms:
            o.data.materials.clear()
            o.data.materials.append(m_ghost_int)
            o.hide_render = False
            visible_shell.append(o)
        else:
            o.hide_render = True

    verts_all = tk.gather_verts(biw_objs + visible_shell)
    for obj in list(bpy.data.objects):
        if obj.name.lower() in ("floor", "grid", "shadowcatcher", "stage_floor"):
            obj.location.z = 0.0
    stage_ground = tk.setup_stage(0.0, hdri="studio.exr", hdri_strength=0.65)
    overlay_views = [
        ("overlay_side", 90, 2, 100, True),
        ("overlay_front34", 42, 22, 55, False),
        ("overlay_rear34", 138, 22, 55, False),
        ("overlay_top", 90, 89, 85, True),
    ]
    for name, az, el, lens, ortho in overlay_views:
        tk.render_view(
            stage_ground,
            verts_all,
            tk.sph(az, el),
            str(out_dir / f"{name}.png"),
            lens=lens,
            ortho=ortho,
            margin=0.06,
        )


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["build", "render"], default="render")
    args = ap.parse_args(argv)

    datums = json.loads(DATUM_JSON.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_materials()

    biw_col = bpy.data.collections.new("BIW_991_1_C2S")
    bpy.context.scene.collection.children.link(biw_col)

    biw_objs = []
    biw_objs.append(build_front_side_members(biw_col, mats, datums))
    biw_objs.append(build_front_strut_towers(biw_col, mats, datums))
    biw_objs.append(build_front_frunk_and_wheel_housings(biw_col, mats, datums))
    biw_objs.append(build_front_firewall_plenum(biw_col, mats, datums))
    biw_objs.append(build_floorpan_and_tunnel(biw_col, mats, datums))
    biw_objs.append(build_rocker_sills(biw_col, mats, datums))
    biw_objs.append(build_greenhouse_pillars(biw_col, mats, datums))
    o_rb, o_rt = build_rear_bulkhead_towers_arches(biw_col, mats, datums)
    biw_objs.extend([o_rb, o_rt])
    biw_objs.append(build_rear_engine_cradle_frame(biw_col, mats, datums))
    anchors = add_anchor_empties(biw_col, datums)

    bpy.context.view_layer.update()

    # 1. Export clean BIW GLB (ONLY BIW meshes + Anchor empties, before importing ref shell!)
    OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in biw_objs + anchors:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_extras=True,
        export_normals=True,
        export_texcoords=True,
    )
    total_tris = sum(sum(max(1, len(p.vertices) - 2) for p in o.data.polygons) for o in biw_objs)
    print(f"Exported BIW GLB -> {OUT_GLB} ({OUT_GLB.stat().st_size / 1024:.1f} KB, {total_tris:,} tris)")

    # 2. Assembly geometry audit (refmodel_toolkit)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    asm_audit = tk.audit_assembly(biw_objs, out_dir=OUT_DIR, gap_tol=0.015, symmetry_axis="X")
    print("\n=== ASSEMBLY AUDIT ===")
    print(
        json.dumps(
            {
                "floating_groups": asm_audit.get("floating_groups"),
                "inverted_normals": asm_audit.get("inverted_normals"),
                "bad_scale": asm_audit.get("bad_scale"),
                "symmetry": asm_audit.get("symmetry"),
            },
            indent=2,
        )
    )

    # 3. Shell / Tire / Interior Clearance Audit
    _, _, shell_meshes = import_normalized_shell()
    clearance = audit_biw_against_shell(biw_objs, shell_meshes)
    (OUT_DIR / "clearance_audit.json").write_text(json.dumps(clearance, indent=2), encoding="utf-8")
    print("\n=== SHELL / TIRE / INTERIOR CLEARANCE AUDIT ===")
    for name, c in clearance.items():
        print(
            f"  {name:46s} tris={c['tris']:5d}  tire>={c['min_tire_clearance_mm']:5.1f}mm  int>={c['min_interior_dist_mm']:5.1f}mm  protrusions={c['skin_protrusion_count']:3d}  worst={c['worst_protrusions_mm'][:2]}"
        )

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    if args.mode == "render":
        render_verification_views(biw_objs, shell_meshes, OUT_DIR)
        print(f"\nRendered verification views -> {OUT_DIR}")


if __name__ == "__main__":
    main()
