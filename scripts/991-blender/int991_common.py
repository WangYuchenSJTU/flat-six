# -*- coding: utf-8 -*-
"""Shared Blender 4.3 OEM material, steering-wheel-calibrated leather PBR, high-res dial graphics,
and 7-view `blender-ref-modeling` fit/audit/render pipeline for 991.1 Carrera S interior."""
import json
import math
import os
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
    FLAT_SIX_991_DIR,
    TAU,
    V,
    add_cyl as _lib_add_cyl,
    add_lathe_c,
    add_rbox as _lib_add_rbox,
    add_tube_c as _lib_add_tube_c,
    cd,
    cmat,
    cp,
)
from refmodel_toolkit import (
    audit_assembly,
    fit_views,
    gather_verts,
    load_fitted_views,
    render_view,
    setup_cycles,
    setup_stage,
)
from stage3_common import (
    build_7view_fit_specs,
    compose_final_studio_sheet,
    compose_round_sheet,
)

INT_STAGE2_ROOT = Path(r"C:\Users\Admin\Pictures\991_interior_stage2_7views")
INT_STAGE3_ROOT = Path(r"C:\Users\Admin\Pictures\991_interior_stage3_models")
INT_STAGE3_ROOT.mkdir(parents=True, exist_ok=True)

TEX_CACHE_DIR = BENCH_DIR.parents[1] / ".local" / "991-blender-work" / "interior-textures-v2"
TEX_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def add_rbox(bm, matrix: Matrix, half_extents: tuple[float, float, float], bevel: float = 0.004, mat: int = 0, cuts: int = 4):
    hx, hy, hz = half_extents
    _lib_add_rbox(bm, hx, hy, hz, bevel, matrix, mat_idx=mat, cuts=cuts)


def add_cyl(bm, p0: Vector, p1: Vector, r0: float, r1: float | None = None, segs: int = 20, mat: int = 0):
    _lib_add_cyl(bm, p0, p1, r0, r1, mat_idx=mat, nseg=segs)


def add_tube_c(bm, pts, radius: float, segs: int = 12, mat: int = 0, spline: bool = True):
    _lib_add_tube_c(bm, pts, radius, mat_idx=mat, spline=spline, nseg=segs)


def _font(size: int, bold: bool = False, italic: bool = False):
    candidates = []
    if bold and italic:
        candidates += ["C:/Windows/Fonts/arialbi.ttf", "C:/Windows/Fonts/calibriz.ttf"]
    elif bold:
        candidates += ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
    elif italic:
        candidates += ["C:/Windows/Fonts/ariali.ttf", "C:/Windows/Fonts/georgiai.ttf"]
    else:
        candidates += ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _pack_image(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    return img


def _make_pbr_mat(
    name: str,
    base_color: tuple,
    metallic: float = 0.0,
    roughness: float = 0.57,
    sheen: float = 0.0,
    sheen_rough: float = 0.92,
    specular_ior: float = 0.42,
    clearcoat: float = 0.0,
    clearcoat_rough: float = 0.08,
    alpha: float = 1.0,
    color_tex: Path | None = None,
    normal_tex: Path | None = None,
    normal_strength: float = 0.24,
    bump_tex: Path | None = None,
    bump_strength: float = 0.08,
    bump_distance: float = 0.002,
    emissive_tex: Path | None = None,
    emissive_strength: float = 0.0,
    uv_scale: tuple[float, float] = (1.0, 1.0),
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = (*base_color[:3], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    if "Sheen Weight" in bsdf.inputs and sheen > 0:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        bsdf.inputs["Sheen Roughness"].default_value = sheen_rough
        if "Sheen Tint" in bsdf.inputs:
            bsdf.inputs["Sheen Tint"].default_value = (*base_color[:3], 1.0)
    if "Coat Weight" in bsdf.inputs and clearcoat > 0:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = clearcoat_rough
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    if color_tex is not None:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = _pack_image(color_tex, "sRGB")
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])

    if normal_tex is not None:
        nn = nt.nodes.new("ShaderNodeTexImage")
        nn.image = _pack_image(normal_tex, "Non-Color")
        nt.links.new(mp.outputs["Vector"], nn.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(nn.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    elif bump_tex is not None:
        bn = nt.nodes.new("ShaderNodeTexImage")
        bn.image = _pack_image(bump_tex, "Non-Color")
        nt.links.new(mp.outputs["Vector"], bn.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = bump_distance
        nt.links.new(bn.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if emissive_tex is not None and emissive_strength > 0:
        en = nt.nodes.new("ShaderNodeTexImage")
        en.image = _pack_image(emissive_tex, "sRGB")
        nt.links.new(mp.outputs["Vector"], en.inputs["Vector"])
        if "Emission Color" in bsdf.inputs:
            nt.links.new(en.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emissive_strength

    return mat


# =============================================================================
# HIGH-RESOLUTION PROCEDURAL OEM TEXTURES (STEERING-WHEEL-CALIBRATED LEATHER!)
# =============================================================================
def _height_to_normal_png(height: np.ndarray, strength: float, path: Path) -> Path:
    """Convert a tileable 2D float heightfield [0..1] into a crisp tangent-space normal map PNG."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    nx = (-gx * inv * 0.5 + 0.5) * 255.0
    ny = (-gy * inv * 0.5 + 0.5) * 255.0
    nzc = (nz * inv * 0.5 + 0.5) * 255.0
    rgb = np.stack([nx, ny, nzc], axis=-1).clip(0, 255).astype(np.uint8)
    Image.fromarray(rgb, mode="RGB").save(path)
    return path


def generate_leather_normal_map(path: Path) -> Path:
    """Tileable 512x512 organic Porsche Nappa calfskin pebble-grain tangent-space normal map."""
    if path.exists():
        return path
    W = 512
    rng = np.random.default_rng(991552)
    # Multi-scale organic cellular pebble grain (Voronoi F2-F1 approximation via tiled grid jitter)
    grid = 36
    cell = W / grid
    px = (rng.random((grid, grid)) + np.arange(grid)[None, :]) * cell
    py = (rng.random((grid, grid)) + np.arange(grid)[:, None]) * cell
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    gx_i = (xx // cell).astype(np.int32) % grid
    gy_i = (yy // cell).astype(np.int32) % grid
    d1 = np.full((W, W), 1e9, dtype=np.float32)
    d2 = np.full((W, W), 1e9, dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nx_i = (gx_i + dx) % grid
            ny_i = (gy_i + dy) % grid
            cx = px[ny_i, nx_i]
            cy = py[ny_i, nx_i]
            ddx = xx - cx
            ddx -= np.round(ddx / W) * W
            ddy = yy - cy
            ddy -= np.round(ddy / W) * W
            dist = np.sqrt(ddx * ddx + ddy * ddy)
            mask = dist < d1
            d2 = np.where(mask, d1, np.minimum(d2, dist))
            d1 = np.where(mask, dist, d1)
    # Smooth domed pebble tops with crisp narrow creases between cells
    crease = np.clip((d2 - d1) / (cell * 0.42), 0.0, 1.0)
    pebble = np.sqrt(crease) * 0.78 + rng.normal(0.0, 0.03, (W, W)).astype(np.float32)
    # Gentle 3x3 box blur for authentic soft Nappa calfskin feel (like the steering wheel!)
    h = (
        pebble
        + np.roll(pebble, 1, 0) + np.roll(pebble, -1, 0)
        + np.roll(pebble, 1, 1) + np.roll(pebble, -1, 1)
    ) / 5.0
    return _height_to_normal_png(h, strength=1.85, path=path)


def generate_carpet_normal_map(path: Path) -> Path:
    """Tileable 512x512 automotive tufted velour carpet tangent-space normal map."""
    if path.exists():
        return path
    W = 512
    rng = np.random.default_rng(991807)
    n1 = rng.random((W, W)).astype(np.float32)
    n2 = (n1 + np.roll(n1, 1, 0) + np.roll(n1, 1, 1)) / 3.0
    return _height_to_normal_png(n2, strength=3.4, path=path)


def generate_carpet_velour_albedo(path: Path) -> Path:
    """Tileable 512x512 high-value neutral tufted velour micro-fiber albedo modulation map.
    Bright range [214..255] multiplies cleanly with ANY Three.js `cal.carpetHex` across all 25
    interior colorways while adding authentic plush Porsche automotive velour pile depth."""
    if path.exists():
        return path
    W = 512
    rng = np.random.default_rng(991808)
    # Fine tufted pile micro-grain + soft broad weave/nap variation
    fine = rng.normal(0.0, 1.0, (W, W)).astype(np.float32)
    fine_s = (fine + np.roll(fine, 1, 0) + np.roll(fine, 1, 1)) / 3.0
    coarse = rng.normal(0.0, 1.0, (W // 8, W // 8)).astype(np.float32)
    im_c = Image.fromarray(np.clip((coarse * 0.25 + 0.5) * 255.0, 0, 255).astype(np.uint8), mode="L")
    im_c = im_c.resize((W, W), Image.Resampling.BILINEAR)
    c_arr = (np.asarray(im_c, dtype=np.float32) / 255.0) - 0.5
    # Subtle warm/cool heather fiber variance around 0.92 mean luminance
    lum = np.clip(0.925 + 0.052 * fine_s + 0.045 * c_arr, 0.80, 1.0)
    rgb = np.stack([
        np.clip(lum * 255.0, 0, 255),
        np.clip((lum * 0.996) * 255.0, 0, 255),
        np.clip((lum * 0.988) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(rgb, mode="RGB").save(path, "PNG")
    return path


def generate_mat_porsche_badge_tex(path: Path) -> Path:
    """512x128 embroidered 'P O R S C H E' floor-mat script texture on plush velour background."""
    if path.exists():
        return path
    W, H = 512, 128
    rng = np.random.default_rng(991809)
    bg = np.clip((0.92 + 0.045 * rng.normal(0.0, 1.0, (H, W))) * 255.0, 200, 255).astype(np.uint8)
    im = Image.fromarray(np.stack([bg, bg, bg], axis=-1), mode="RGB")
    dr = ImageDraw.Draw(im)
    fnt = _font(42, bold=True)
    letters = list("PORSCHE")
    start_x = 58
    step_x = (W - 116) / (len(letters) - 1)
    for idx, ch in enumerate(letters):
        bb = dr.textbbox((0, 0), ch, font=fnt)
        tw = bb[2] - bb[0]
        th = bb[3] - bb[1]
        cx = int(start_x + idx * step_x)
        cy = H // 2
        # Subtle shadow outline + crisp dark-charcoal/silver embroidered thread
        dr.text((cx - tw // 2 + 1, cy - th // 2 - 2), ch, fill=(78, 82, 88), font=fnt)
        dr.text((cx - tw // 2, cy - th // 2 - 3), ch, fill=(52, 55, 60), font=fnt)
    im.save(path, "PNG")
    return path


def generate_burmester_grille_tex(color_path: Path, bump_path: Path) -> tuple[Path, Path]:
    if color_path.exists() and bump_path.exists():
        return color_path, bump_path
    W = 512
    col = Image.new("RGB", (W, W), (192, 198, 206))
    bmp = Image.new("L", (W, W), 210)
    dc = ImageDraw.Draw(col)
    db = ImageDraw.Draw(bmp)
    for y in range(0, W, 2):
        shade = 186 + int(12 * math.sin(y * 0.35))
        dc.line([(0, y), (W, y)], fill=(shade, shade + 4, shade + 10))
    step_x, step_y = 14, 12
    for row in range(W // step_y + 2):
        y = row * step_y
        off = (step_x // 2) if (row % 2) else 0
        for col_i in range(W // step_x + 2):
            x = col_i * step_x + off
            r = 4
            dc.ellipse([x - r, y - r, x + r, y + r], fill=(22, 24, 28), outline=(145, 152, 160))
            db.ellipse([x - r, y - r, x + r, y + r], fill=35)
    col.save(color_path)
    bmp.save(bump_path)
    return color_path, bump_path


def generate_sill_carrera_s_tex(path: Path) -> Path:
    if path.exists():
        return path
    W, H = 1024, 256
    im = Image.new("RGB", (W, H), (176, 182, 190))
    draw = ImageDraw.Draw(im)
    seed = 991471
    for y in range(H):
        seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
        base = 172 + int(16 * math.sin(y / H * math.pi)) + (((seed >> 24) & 15) - 7)
        draw.line([(0, y), (W, y)], fill=(base, base + 3, base + 7))
    draw.rectangle([14, 14, W - 14, H - 14], outline=(38, 42, 48), width=8)
    draw.rectangle([28, 28, W - 28, H - 28], outline=(218, 224, 232), width=3)
    draw.rectangle([48, 108, 250, 148], fill=(32, 35, 40))
    draw.rectangle([774, 108, W - 48, 148], fill=(32, 35, 40))
    f_big = _font(86, bold=True, italic=True)
    text = "Carrera S"
    bb = draw.textbbox((0, 0), text, font=f_big)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = (W - tw) // 2, (H - th) // 2 - 8
    draw.text((tx + 2, ty + 2), text, fill=(235, 240, 248), font=f_big)
    draw.text((tx, ty), text, fill=(26, 28, 34), font=f_big)
    im.save(path)
    return path


def generate_dash_badge_tex(path: Path) -> Path:
    if path.exists():
        return path
    W, H = 512, 128
    # Transparent RGBA so ONLY the crisp metallic-chrome "Carrera S" script sits cleanly on Shift981__gate (0 box seam!)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    f = _font(68, bold=True, italic=True)
    txt = "Carrera S"
    bb = draw.textbbox((0, 0), txt, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = (W - tw) // 2, (H - th) // 2 - 6
    draw.text((tx + 2, ty + 2), txt, fill=(28, 30, 34, 180), font=f)
    draw.text((tx, ty), txt, fill=(228, 233, 240, 255), font=f)
    im.save(path)
    return path


def _draw_radial_ticks(
    draw, cx, cy, r_outer, a_start_deg, a_end_deg, n_major, n_sub,
    color_major, color_minor, labels=None, label_font=None, label_color=None, red_from=None,
):
    total_minor = n_major * n_sub
    for i in range(total_minor + 1):
        frac = i / max(1, total_minor)
        ang = math.radians(a_start_deg + frac * (a_end_deg - a_start_deg))
        is_maj = (i % n_sub == 0)
        in_red = red_from is not None and frac >= red_from
        col = (218, 28, 34) if in_red else (color_major if is_maj else color_minor)
        r0 = r_outer * (0.76 if is_maj else 0.85)
        r1 = r_outer * 0.94
        draw.line(
            [(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
             (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))],
            fill=col,
            width=4 if is_maj else 2,
        )
        if is_maj and labels and label_font:
            idx = i // n_sub
            if idx < len(labels) and labels[idx]:
                rl = r_outer * 0.62
                lx, ly = cx + rl * math.cos(ang), cy + rl * math.sin(ang)
                txt = labels[idx]
                bb = draw.textbbox((0, 0), txt, font=label_font)
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                lc = (218, 28, 34) if in_red else (label_color or color_major)
                draw.text((lx - tw / 2, ly - th / 2 - 2), txt, fill=lc, font=label_font)


def _draw_needle(draw, cx, cy, length, deg, color=(224, 34, 36)):
    ang = math.radians(deg)
    perp_a = ang + math.pi / 2
    p_tip = (cx + length * math.cos(ang), cy + length * math.sin(ang))
    p_back = (cx - length * 0.18 * math.cos(ang), cy - length * 0.18 * math.sin(ang))
    w = 5.5
    draw.polygon([
        p_tip,
        (p_back[0] + w * math.cos(perp_a), p_back[1] + w * math.sin(perp_a)),
        (p_back[0] - w * math.cos(perp_a), p_back[1] - w * math.sin(perp_a)),
    ], fill=color)
    draw.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=(24, 26, 30), outline=(145, 150, 158), width=3)


def generate_5dial_cluster_textures(base_dir: Path) -> list[Path]:
    """Generate crisp 1024x1024 Porsche 991.1 Carrera S 5-dial textures calibrated pixel-for-pixel
    against real 2012 991.1 macro photos (img_028.jpg & img_084.jpg):
      - Wide squared geometric Porsche/Eurostile-extended typography (Bahnschrift Bold stretched 1.26x)
      - Authentic 3-tier outer-aligned tick mark length & weight hierarchy (major / half / quarter)
      - Flush concentric circular-segment ('crescent-arch') lower LCD windows on Speedo & Tach
      - 9,000 RPM brushed titanium-silver Carrera S tachometer + vertical P/R/N/D red-LED gate
      - Full-bleed stacked dual outer dials with left-to-right 0..5 bar oil pressure matching img_028.jpg
    """
    S = 1024
    C = S / 2.0
    paths = [base_dir / f"dial_v8_{k}.png" for k in range(5)]
    if all(p.exists() for p in paths):
        return paths

    def load_porsche_font(size_px: int):
        # Bahnschrift (DIN 1451 German automotive geometric font) w/ Bold variation -> stretched wide!
        bahn = "C:/Windows/Fonts/bahnschrift.ttf"
        if os.path.exists(bahn):
            try:
                f = ImageFont.truetype(bahn, size_px)
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    try:
                        f.set_variation_by_axes([700, 100])
                    except Exception:
                        pass
                return f
            except Exception:
                pass
        return _font(size_px, bold=True)

    def draw_wide_text(
        img: Image.Image,
        cx: float,
        cy: float,
        text: str,
        size_px: int,
        fill: tuple[int, int, int],
        stretch_x: float = 1.26,
        stroke_w: int = 1,
        anchor: str = "mm",
    ):
        """Render wide square-extended Porsche gauge typography with crisp LANCZOS resampling."""
        f = load_porsche_font(size_px)
        tmp_draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        bb = tmp_draw.textbbox((0, 0), text, font=f, stroke_width=stroke_w)
        tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
        pad = 12
        tile = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
        dt = ImageDraw.Draw(tile)
        dt.text(
            (pad - bb[0], pad - bb[1]),
            text,
            font=f,
            fill=(*fill, 255),
            stroke_width=stroke_w,
            stroke_fill=(*fill, 255),
        )
        new_w = max(1, int(round(tile.width * stretch_x)))
        stretched = tile.resize((new_w, tile.height), Image.Resampling.LANCZOS)
        if anchor == "mm":
            px = int(round(cx - stretched.width / 2.0))
            py = int(round(cy - stretched.height / 2.0))
        elif anchor == "lm":
            px = int(round(cx - pad * stretch_x))
            py = int(round(cy - stretched.height / 2.0))
        elif anchor == "rm":
            px = int(round(cx - stretched.width + pad * stretch_x))
            py = int(round(cy - stretched.height / 2.0))
        else:
            px, py = int(round(cx)), int(round(cy))
        img.paste(stretched, (px, py), stretched)

    def draw_lower_crescent_lcd(img, y_top: float, r_outer: float, corner_r: float, fill_col, bevel_col):
        """Authentic 991.1 flush circular-segment lower LCD window hugging the dial inner rim."""
        mask = Image.new("L", (S, S), 0)
        dm = ImageDraw.Draw(mask)
        dy = y_top - C
        half_x = math.sqrt(max(1.0, r_outer * r_outer - dy * dy))
        a_right = math.atan2(dy, half_x)
        a_left = math.atan2(dy, -half_x)

        pts = []
        n_top = 32
        for i in range(n_top + 1):
            t = i / n_top
            x = (C - half_x) + 2.0 * half_x * t
            edge_dist = min(t, 1.0 - t)
            corner_drop = corner_r * ((max(0.0, 0.14 - edge_dist) / 0.14) ** 2.0)
            arch_lift = -10.0 * math.sin(t * math.pi)
            y = y_top + arch_lift + corner_drop
            pts.append((x, y))
        n_arc = 56
        for i in range(n_arc + 1):
            ang = a_right + (a_left - a_right) * (i / n_arc)
            pts.append((C + r_outer * math.cos(ang), C + r_outer * math.sin(ang)))

        dm.polygon(pts, fill=255)
        draw_im = ImageDraw.Draw(img)
        draw_im.line(pts[: n_top + 1], fill=bevel_col, width=7)
        layer = Image.new("RGB", (S, S), fill_col)
        img.paste(layer, (0, 0), mask)
        d_post = ImageDraw.Draw(img)
        d_post.line(pts[: n_top + 1], fill=bevel_col, width=4)

    def draw_needle_hq(draw, cx, cy, length, deg, hub_r=46, base_w=13.0, color=(238, 48, 34)):
        ang = math.radians(deg)
        perp = ang + math.pi / 2
        p_tip = (cx + length * math.cos(ang), cy + length * math.sin(ang))
        p_back = (cx - length * 0.15 * math.cos(ang), cy - length * 0.15 * math.sin(ang))
        tip_w = 3.2
        draw.polygon([
            (p_tip[0] + tip_w * math.cos(perp), p_tip[1] + tip_w * math.sin(perp)),
            (p_tip[0] - tip_w * math.cos(perp), p_tip[1] - tip_w * math.sin(perp)),
            (p_back[0] - base_w * math.cos(perp), p_back[1] - base_w * math.sin(perp)),
            (p_back[0] + base_w * math.cos(perp), p_back[1] + base_w * math.sin(perp)),
        ], fill=color)
        # Matte-black OEM circular needle cap with subtle sculpted center rib (img_028/084.jpg!)
        draw.ellipse([cx - hub_r, cy - hub_r, cx + hub_r, cy + hub_r], fill=(22, 24, 28), outline=(58, 62, 70), width=4)
        rib_r = hub_r * 0.86
        draw.line(
            [(cx - rib_r * math.cos(ang), cy - rib_r * math.sin(ang)),
             (cx + rib_r * math.cos(ang), cy + rib_r * math.sin(ang))],
            fill=(42, 45, 50),
            width=7,
        )

    def draw_oil_can_icon(draw, x, y, s=2.0):
        draw.rectangle([x - 14 * s, y - 4 * s, x + 8 * s, y + 6 * s], outline=(236, 240, 246), width=4)
        draw.line([(x + 8 * s, y - 2 * s), (x + 20 * s, y - 8 * s), (x + 22 * s, y - 5 * s)], fill=(236, 240, 246), width=4)
        draw.line([(x - 14 * s, y - 2 * s), (x - 20 * s, y - 6 * s), (x - 20 * s, y + 2 * s), (x - 14 * s, y + 4 * s)], fill=(236, 240, 246), width=4)
        draw.line([(x - 6 * s, y - 4 * s), (x - 6 * s, y - 9 * s)], fill=(236, 240, 246), width=4)
        draw.line([(x - 11 * s, y - 9 * s), (x - 1 * s, y - 9 * s)], fill=(236, 240, 246), width=4)

    def draw_thermo_icon(draw, x, y, s=2.0):
        draw.line([(x, y - 12 * s), (x, y + 6 * s)], fill=(236, 240, 246), width=5)
        draw.ellipse([x - 5 * s, y + 3 * s, x + 5 * s, y + 13 * s], fill=(236, 240, 246))
        for dy_t in (-8, -3, 2):
            draw.line([(x + 3 * s, y + dy_t * s), (x + 9 * s, y + dy_t * s)], fill=(236, 240, 246), width=4)

    def draw_fuel_icon(draw, x, y, s=2.0):
        draw.rectangle([x - 10 * s, y - 12 * s, x + 6 * s, y + 12 * s], outline=(236, 240, 246), width=4)
        draw.rectangle([x - 7 * s, y - 9 * s, x + 3 * s, y - 1 * s], fill=(236, 240, 246))
        draw.line([(x + 6 * s, y - 6 * s), (x + 13 * s, y - 2 * s), (x + 13 * s, y + 9 * s), (x + 9 * s, y + 9 * s)], fill=(236, 240, 246), width=4)

    def draw_sub_scale(
        img, cx, cy, r_out, a0_deg, a1_deg, n_maj, n_sub, labels, lbl_size,
        red_from=None, lbl_r_frac=0.66, stretch_x=1.24,
    ):
        draw = ImageDraw.Draw(img)
        tot = n_maj * n_sub
        for i in range(tot + 1):
            frac = i / max(1, tot)
            ang = math.radians(a0_deg + frac * (a1_deg - a0_deg))
            is_maj = (i % n_sub == 0)
            in_red = red_from is not None and frac >= red_from
            col = (232, 46, 36) if in_red else ((245, 248, 252) if is_maj else (190, 195, 202))
            # Distinct real-car major vs half-tick length & thickness ratio (img_028.jpg: 15% R vs 7.5% R!)
            r0 = r_out * (0.81 if is_maj else 0.885)
            r1 = r_out * 0.965
            draw.line(
                [(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
                 (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))],
                fill=col,
                width=13 if is_maj else 6,
            )
            if is_maj and labels:
                idx = i // n_sub
                if idx < len(labels) and labels[idx]:
                    rl = r_out * lbl_r_frac
                    lx, ly = cx + rl * math.cos(ang), cy + rl * math.sin(ang)
                    lc = (236, 54, 42) if in_red else (244, 248, 252)
                    draw_wide_text(img, lx, ly, labels[idx], lbl_size, lc, stretch_x=stretch_x, stroke_w=1)

    # -------------------------------------------------------------------------
    # Dial 0: Far-Left Oil Temp (Top) & Oil Pressure (Bottom) — exact img_028.jpg proportions!
    #   Notice in img_028.jpg: bottom Oil Pressure runs 0 -> 1 -> 2 -> 3 -> 4 -> 5 LEFT-TO-RIGHT!
    # -------------------------------------------------------------------------
    im = Image.new("RGB", (S, S), (14, 16, 19))
    d = ImageDraw.Draw(im)
    d.ellipse([16, 16, S - 16, S - 16], fill=(18, 20, 24), outline=(42, 46, 52), width=10)
    cx0, cy_t, cy_b = 414.0, 376.0, 654.0
    draw_sub_scale(im, cx0, cy_t, 366, 162, 286, 4, 2, ["60", "90", "120", "150", "175"], 56, red_from=0.82, lbl_r_frac=0.66)
    d = ImageDraw.Draw(im)
    draw_oil_can_icon(d, 192, 428, 2.0)
    draw_thermo_icon(d, 260, 428, 1.75)
    draw_needle_hq(d, cx0, cy_t, 304, 196, hub_r=44, base_w=12.0)

    # Bottom Oil Pressure: 0 -> 1 -> 2 -> 3 -> 4 -> 5 going counter-clockwise LEFT -> RIGHT (matches img_028.jpg!)
    draw_sub_scale(im, cx0, cy_b, 366, 192, 74, 5, 2, ["0", "1", "2", "3", "4", "5"], 62, lbl_r_frac=0.67)
    d = ImageDraw.Draw(im)
    draw_oil_can_icon(d, 190, 628, 2.0)
    draw_needle_hq(d, cx0, cy_b, 304, 152, hub_r=44, base_w=12.0)
    im.save(paths[0])

    # -------------------------------------------------------------------------
    # Dial 1: Inner-Left Speedometer (0..330 km/h) — exact img_028.jpg 3-tier outer-aligned ticks
    #   + wide Porsche numerals + flush circular-segment odometer LCD!
    # -------------------------------------------------------------------------
    im = Image.new("RGB", (S, S), (14, 16, 19))
    d = ImageDraw.Draw(im)
    d.ellipse([16, 16, S - 16, S - 16], fill=(20, 22, 26), outline=(48, 52, 58), width=10)

    # Authentic Porsche 991.1 km/h non-linear angular mapping (stops cleanly at ~326° above tach overlap, matching img_028.jpg!)
    speed_anchors = [
        (0, 134.0), (50, 170.0), (100, 204.0), (150, 236.0),
        (200, 266.0), (250, 292.0), (300, 314.0), (330, 326.0),
    ]
    def speed_to_deg(v: float) -> float:
        for k in range(len(speed_anchors) - 1):
            v0, a0 = speed_anchors[k]
            v1, a1 = speed_anchors[k + 1]
            if v0 <= v <= v1:
                return a0 + (a1 - a0) * ((v - v0) / (v1 - v0))
        return speed_anchors[-1][1]

    r_sp_out = 468.0
    for v in range(0, 331, 5):
        ang = math.radians(speed_to_deg(float(v)))
        is_major = (v % 50 == 0) or (v == 330)
        is_mid = (not is_major) and (v % 10 == 0)
        # Authentic 3-tier outer-aligned tick proportions matching img_028.jpg!
        if is_major:
            r0, w, col = r_sp_out - 58.0, 11, (246, 249, 252)
        elif is_mid:
            r0, w, col = r_sp_out - 40.0, 6, (232, 236, 242)
        else:
            r0, w, col = r_sp_out - 22.0, 3, (176, 182, 190)
        d.line(
            [(C + r0 * math.cos(ang), C + r0 * math.sin(ang)),
             (C + r_sp_out * math.cos(ang), C + r_sp_out * math.sin(ang))],
            fill=col,
            width=w,
        )
    for (v, deg) in speed_anchors:
        ang = math.radians(deg)
        r_lbl = 342.0 if v != 330 else 348.0
        draw_wide_text(
            im,
            C + r_lbl * math.cos(ang),
            C + r_lbl * math.sin(ang),
            str(v),
            56 if v < 300 else 50,
            (246, 249, 252),
            stretch_x=1.24,
            stroke_w=1,
        )
    draw_wide_text(im, C, 266, "km/h", 34, (226, 230, 236), stretch_x=1.22, stroke_w=0)

    # Flush lower circular-segment dark smoked odometer LCD (matches img_028.jpg!)
    draw_lower_crescent_lcd(im, y_top=758.0, r_outer=468.0, corner_r=28.0, fill_col=(8, 10, 13), bevel_col=(44, 48, 54))
    draw_wide_text(im, 492, 804, "33606", 62, (242, 246, 252), stretch_x=1.18, stroke_w=1)
    draw_wide_text(im, 636, 816, "km", 28, (208, 214, 224), stretch_x=1.18, stroke_w=0)
    draw_wide_text(im, 512, 872, "207.6", 50, (214, 220, 230), stretch_x=1.18, stroke_w=1)
    d = ImageDraw.Draw(im)
    draw_needle_hq(d, C, C, 404, 134, hub_r=48, base_w=13.0)
    im.save(paths[1])

    # -------------------------------------------------------------------------
    # Dial 2: CENTER HERO — 2012 991.1 Carrera S 9000 RPM Titanium-Silver Tachometer
    #   Pixel-matched to img_084.jpg: 3-tier crisp outer ticks (10%/6.5%/4.2% R),
    #   big wide squared Porsche 0..9 numerals, vertical P/R/N/D + red LED, crescent speed LCD!
    # -------------------------------------------------------------------------
    im = Image.new("RGB", (S, S), (104, 108, 114))
    d = ImageDraw.Draw(im)
    for r in range(496, 0, -4):
        v = 104 + int(10 * math.sin(r * 0.022) + 12 * (1.0 - r / 496.0))
        d.ellipse([C - r, C - r, C + r, C + r], fill=(v, v + 2, v + 5))
    d.ellipse([16, 16, S - 16, S - 16], outline=(58, 62, 68), width=14)

    n_maj, n_sub = 9, 4
    tot = n_maj * n_sub
    a0, a1 = 136.0, 404.0
    r_tc_out = 460.0
    for i in range(tot + 1):
        frac = i / tot
        rpm_val = frac * 9.0
        ang = math.radians(a0 + frac * (a1 - a0))
        is_maj = (i % n_sub == 0)
        is_half = (not is_maj) and (i % 2 == 0)
        in_red = rpm_val >= 7.45
        # Exact 3-tier tick length & weight proportions from img_084.jpg!
        if is_maj:
            r0 = r_tc_out - 48.0  # 10.4% R
            w = 15 if in_red else 11
            col = (234, 48, 34) if in_red else (246, 249, 252)
        elif is_half:
            r0 = r_tc_out - 30.0  # 6.5% R
            w = 7 if in_red else 6
            col = (234, 48, 34) if in_red else (228, 232, 238)
        else:
            r0 = r_tc_out - 19.0  # 4.1% R
            w = 5 if in_red else 4
            col = (232, 52, 36) if in_red else (196, 200, 208)
        d.line(
            [(C + r0 * math.cos(ang), C + r0 * math.sin(ang)),
             (C + r_tc_out * math.cos(ang), C + r_tc_out * math.sin(ang))],
            fill=col,
            width=w,
        )
        if is_maj:
            idx = i // n_sub
            r_lbl = 340.0  # 0.74 * R — spacious open silver center matching img_084.jpg!
            draw_wide_text(
                im,
                C + r_lbl * math.cos(ang),
                C + r_lbl * math.sin(ang),
                str(idx),
                86,
                (248, 250, 254),
                stretch_x=1.28,
                stroke_w=2,
            )

    draw_wide_text(im, C, 384, "1/MIN x 1000", 28, (238, 242, 248), stretch_x=1.24, stroke_w=0)

    # Left-of-center vertical recessed single-gear dark window (img_084.jpg!)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([416, 608, 480, 712], radius=8, fill=(14, 16, 20), outline=(66, 70, 76), width=4)

    # Right-of-center VERTICAL PDK gear gate: P / R / N / D + glowing red LED dot next to P + M (+/-)!
    px_col = 594
    py_start = 588
    py_step = 46
    d.line([(px_col - 30, py_start + 4), (px_col - 30, py_start + 3 * py_step + 4)], fill=(238, 242, 248), width=5)
    d.line([(px_col - 30, py_start + 3 * py_step + 4), (px_col - 54, py_start + 3 * py_step + 4)], fill=(238, 242, 248), width=5)
    d.line([(px_col - 54, py_start + 2 * py_step + 14), (px_col - 54, py_start + 3 * py_step + 28)], fill=(238, 242, 248), width=5)
    draw_wide_text(im, px_col - 54, py_start + 2 * py_step + 2, "+", 28, (238, 242, 248), stretch_x=1.15, stroke_w=0)
    draw_wide_text(im, px_col - 54, py_start + 3 * py_step + 38, "-", 30, (238, 242, 248), stretch_x=1.25, stroke_w=0)
    draw_wide_text(im, px_col - 82, py_start + 3 * py_step + 4, "M", 34, (240, 244, 248), stretch_x=1.18, stroke_w=1)
    for gi, glbl in enumerate(["P", "R", "N", "D"]):
        draw_wide_text(im, px_col, py_start + gi * py_step, glbl, 38, (244, 248, 252), stretch_x=1.20, stroke_w=1)
    d = ImageDraw.Draw(im)
    d.ellipse([px_col + 36, py_start - 9, px_col + 54, py_start + 9], fill=(252, 54, 38))

    # Flush lower circular-segment ('bowl/crescent') dark digital speed LCD (img_084.jpg!)
    draw_lower_crescent_lcd(im, y_top=808.0, r_outer=468.0, corner_r=30.0, fill_col=(10, 12, 16), bevel_col=(54, 58, 64))
    draw_wide_text(im, 492, 874, "0", 96, (246, 250, 254), stretch_x=1.24, stroke_w=2)
    draw_wide_text(im, 594, 892, "km/h", 30, (218, 224, 234), stretch_x=1.20, stroke_w=0)

    d = ImageDraw.Draw(im)
    draw_needle_hq(d, C, C, 418, 136, hub_r=50, base_w=14.0)
    im.save(paths[2])

    # -------------------------------------------------------------------------
    # Dial 3: Inner-Right 4.6" High-Res Color TFT Display (horizontal bar gauges — img_084.jpg!)
    # -------------------------------------------------------------------------
    im = Image.new("RGB", (S, S), (10, 14, 20))
    d = ImageDraw.Draw(im)
    d.ellipse([16, 16, S - 16, S - 16], fill=(12, 16, 24), outline=(48, 54, 64), width=10)
    d.line([(184, 268), (880, 268)], fill=(208, 46, 38), width=7)
    draw_wide_text(im, 536, 212, "VEHICLE  991.1 S", 40, (232, 238, 248), stretch_x=1.18, stroke_w=1)
    d = ImageDraw.Draw(im)
    for idx, (frac, val) in enumerate([
        (0.54, "92 °C"),
        (0.46, "90 °C"),
        (0.58, "2.9 bar"),
        (0.68, "14.1 V"),
    ]):
        yy = 352 + idx * 108
        bx0, bx1 = 224, 504
        d.rectangle([bx0, yy - 12, bx1, yy + 12], fill=(38, 46, 62))
        fill_x = int(bx0 + (bx1 - bx0) * frac)
        d.rectangle([bx0, yy - 12, fill_x, yy + 12], fill=(128, 148, 178))
        d.rectangle([fill_x - 6, yy - 20, fill_x + 6, yy + 20], fill=(238, 92, 42))
        draw_wide_text(im, 548, yy, val, 50, (242, 246, 252), stretch_x=1.16, stroke_w=1, anchor="lm")
    d = ImageDraw.Draw(im)
    d.line([(208, 776), (840, 776)], fill=(58, 66, 80), width=4)
    draw_wide_text(im, 524, 822, "12:07 PM", 44, (220, 228, 240), stretch_x=1.16, stroke_w=1)
    draw_wide_text(im, 524, 876, "21.5 °C", 38, (186, 196, 210), stretch_x=1.16, stroke_w=0)
    im.save(paths[3])

    # -------------------------------------------------------------------------
    # Dial 4: Far-Right Coolant Temp (Top) & Fuel Level (Bottom) — symmetric mirror of Dial 0!
    # -------------------------------------------------------------------------
    im = Image.new("RGB", (S, S), (14, 16, 19))
    d = ImageDraw.Draw(im)
    d.ellipse([16, 16, S - 16, S - 16], fill=(18, 20, 24), outline=(42, 46, 52), width=10)
    cx4 = 610.0
    draw_sub_scale(im, cx4, cy_t, 366, -106, 18, 3, 2, ["60", "80", "100", "120"], 58, red_from=0.82, lbl_r_frac=0.66)
    d = ImageDraw.Draw(im)
    draw_thermo_icon(d, 814, 428, 2.0)
    draw_needle_hq(d, cx4, cy_t, 304, -36, hub_r=44, base_w=12.0)

    draw_sub_scale(im, cx4, cy_b, 366, -12, 106, 4, 2, ["4/4", "3/4", "2/4", "1/4", "R"], 52, red_from=0.82, lbl_r_frac=0.66)
    d = ImageDraw.Draw(im)
    draw_fuel_icon(d, 814, 628, 2.0)
    draw_needle_hq(d, cx4, cy_b, 304, 26, hub_r=44, base_w=12.0)
    im.save(paths[4])
    return paths


def generate_sport_chrono_tex(path: Path) -> Path:
    """Generate crisp 1024x1024 2012 Porsche 991.1 Sport Chrono stopwatch dial pixel-matched to real img_031.jpg:
      - Outer 1/5th-second chronograph railway track (300 hairlines + 60 1s + 12 bold 5s bars)
      - Wide squared Porsche numerals: 60, 5, 10, 15, 20, 25, [6-o'clock sub-dial], 35, 40, 45, 50, 55 (NO '30'!)
      - Central dark guilloche / micro-diamond textured medallion framed by a delicate thin silver ring
      - UPPER rounded-capsule (stadium) smoked digital LCD window above center hub
      - LOWER 6-o'clock circular analog clock sub-dial (silver bezel, 12/3/6/9, 60 ticks, crisp white hour & minute hands)
      - Matte-black sculpted center hub & counterweight + bright red-orange tapered sweep chronograph hand
    """
    if path.exists():
        return path
    S = 1024
    C = S / 2.0
    im = Image.new("RGB", (S, S), (18, 20, 24))
    d = ImageDraw.Draw(im)

    def load_sc_font(size_px: int):
        bahn = "C:/Windows/Fonts/bahnschrift.ttf"
        if os.path.exists(bahn):
            try:
                f = ImageFont.truetype(bahn, size_px)
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    try:
                        f.set_variation_by_axes([700, 100])
                    except Exception:
                        pass
                return f
            except Exception:
                pass
        return _font(size_px, bold=True)

    def draw_wide_sc(cx: float, cy: float, text: str, size_px: int, fill, stretch_x: float = 1.26, stroke_w: int = 1):
        f = load_sc_font(size_px)
        tmp_d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        bb = tmp_d.textbbox((0, 0), text, font=f, stroke_width=stroke_w)
        tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
        pad = 10
        tile = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
        dt = ImageDraw.Draw(tile)
        dt.text((pad - bb[0], pad - bb[1]), text, font=f, fill=(*fill, 255), stroke_width=stroke_w, stroke_fill=(*fill, 255))
        nw = max(1, int(round(tile.width * stretch_x)))
        st = tile.resize((nw, tile.height), Image.Resampling.LANCZOS)
        im.paste(st, (int(round(cx - st.width / 2.0)), int(round(cy - st.height / 2.0))), st)

    # 1. Outer satin-anthracite dial face with subtle concentric brushed depth
    for r in range(504, 0, -4):
        v = 26 + int(8 * (1.0 - r / 504.0))
        d.ellipse([C - r, C - r, C + r, C + r], fill=(v, v + 2, v + 5))
    d.ellipse([10, 10, S - 10, S - 10], outline=(62, 66, 74), width=10)

    # 2. Inner dark guilloche / micro-diamond woven center medallion (r = 258 px, img_031.jpg!)
    r_med = 258.0
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dist2 = (xx - C) ** 2 + (yy - C) ** 2
    in_med = dist2 <= (r_med ** 2)
    # Fine 45-deg diamond-grid knurl texture
    pat = (np.sin((xx + yy) * 0.42) * np.sin((xx - yy) * 0.42))
    med_val = np.clip(30.0 + 9.5 * pat, 18.0, 44.0).astype(np.uint8)
    arr = np.array(im)
    arr[in_med, 0] = med_val[in_med]
    arr[in_med, 1] = np.clip(med_val[in_med].astype(np.int16) + 1, 0, 255).astype(np.uint8)
    arr[in_med, 2] = np.clip(med_val[in_med].astype(np.int16) + 4, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, mode="RGB")
    d = ImageDraw.Draw(im)
    # Delicate thin polished-silver inner medallion ring
    d.ellipse([C - r_med, C - r_med, C + r_med, C + r_med], outline=(164, 170, 180), width=4)

    # 3. Outer 1/5th-second chronograph railway track (300 divisions around full 360 deg, img_031.jpg!)
    r_trk_out = 472.0
    r_trk_in = 428.0
    d.ellipse([C - r_trk_out, C - r_trk_out, C + r_trk_out, C + r_trk_out], outline=(156, 162, 172), width=3)
    d.ellipse([C - r_trk_in, C - r_trk_in, C + r_trk_in, C + r_trk_in], outline=(132, 138, 148), width=2)
    for i in range(300):
        ang = math.radians(-90.0 + i * (360.0 / 300.0))
        is_5s = (i % 25 == 0)
        is_1s = (i % 5 == 0)
        if is_5s:
            r0, r1, w, col = r_trk_in - 6.0, r_trk_out, 11, (240, 244, 248)
        elif is_1s:
            r0, r1, w, col = r_trk_in + 6.0, r_trk_out, 5, (216, 222, 230)
        else:
            r0, r1, w, col = r_trk_in + 18.0, r_trk_out - 2.0, 2, (152, 158, 168)
        d.line(
            [(C + r0 * math.cos(ang), C + r0 * math.sin(ang)),
             (C + r1 * math.cos(ang), C + r1 * math.sin(ang))],
            fill=col,
            width=w,
        )

    # 4. Wide Porsche main numerals: 60, 5, 10, 15, 20, 25, [skip 30 for sub-dial!], 35, 40, 45, 50, 55
    labels = ["60", "5", "10", "15", "20", "25", None, "35", "40", "45", "50", "55"]
    r_num = 354.0
    for idx, txt in enumerate(labels):
        if not txt:
            continue
        ang = math.radians(-90.0 + idx * 30.0)
        lx = C + r_num * math.cos(ang)
        ly = C + r_num * math.sin(ang)
        draw_wide_sc(lx, ly, txt, 50, (244, 248, 252), stretch_x=1.28, stroke_w=1)

    d = ImageDraw.Draw(im)

    # 5. UPPER rounded-capsule (stadium) recessed smoked digital LCD window ABOVE center hub (img_031.jpg!)
    #    Centered cleanly in the upper medallion (C, C - 148), crisp smoked LCD glass with thin metallic upper rim
    lcd_x0, lcd_y0, lcd_x1, lcd_y1 = C - 148, C - 214, C + 148, C - 82
    d.rounded_rectangle([lcd_x0 - 5, lcd_y0 - 5, lcd_x1 + 5, lcd_y1 + 5], radius=71, fill=(44, 48, 54), outline=(176, 182, 192), width=3)
    d.rounded_rectangle([lcd_x0, lcd_y0, lcd_x1, lcd_y1], radius=66, fill=(24, 27, 32), outline=(14, 16, 20), width=4)
    d.rounded_rectangle([lcd_x0 + 6, lcd_y0 + 6, lcd_x1 - 6, lcd_y1 - 6], radius=60, fill=(38, 42, 48))

    # 6. LOWER 6-o'clock circular analog clock sub-dial (replaces '30', completely clear of '25' & '35'!)
    sub_cx, sub_cy = C, C + 236.0
    sub_r = 146.0
    # Crisp bright metallic-silver outer bevel ring + matte-anthracite recessed sub-dial face
    d.ellipse([sub_cx - sub_r - 7, sub_cy - sub_r - 7, sub_cx + sub_r + 7, sub_cy + sub_r + 7], fill=(176, 182, 192), outline=(54, 58, 66), width=4)
    d.ellipse([sub_cx - sub_r, sub_cy - sub_r, sub_cx + sub_r, sub_cy + sub_r], fill=(38, 42, 48), outline=(18, 20, 24), width=4)
    # 60 crisp radial ticks inside sub-dial (12 major hour ticks + 48 minute ticks)
    for k in range(60):
        ang = math.radians(-90.0 + k * 6.0)
        is_hr = (k % 5 == 0)
        r0 = sub_r - (23.0 if is_hr else 14.0)
        r1 = sub_r - 4.0
        d.line(
            [(sub_cx + r0 * math.cos(ang), sub_cy + r0 * math.sin(ang)),
             (sub_cx + r1 * math.cos(ang), sub_cy + r1 * math.sin(ang))],
            fill=(238, 242, 248) if is_hr else (168, 174, 184),
            width=5 if is_hr else 2,
        )
    # Wide Porsche numerals 12, 3, 6, 9 inside sub-dial
    for lbl, deg in [("12", -90.0), ("3", 0.0), ("6", 90.0), ("9", 180.0)]:
        ang = math.radians(deg)
        draw_wide_sc(sub_cx + 90.0 * math.cos(ang), sub_cy + 90.0 * math.sin(ang), lbl, 32, (244, 248, 252), stretch_x=1.22, stroke_w=1)

    d = ImageDraw.Draw(im)
    # Crisp WHITE analog hour & minute hands inside the 6-o'clock sub-dial (set to ~11:02 matching img_031.jpg!)
    def draw_sub_hand(deg, length, base_w, tip_w):
        ang = math.radians(deg)
        perp = ang + math.pi / 2.0
        pt = (sub_cx + length * math.cos(ang), sub_cy + length * math.sin(ang))
        pb = (sub_cx - 15.0 * math.cos(ang), sub_cy - 15.0 * math.sin(ang))
        d.polygon([
            (pt[0] + tip_w * math.cos(perp), pt[1] + tip_w * math.sin(perp)),
            (pt[0] - tip_w * math.cos(perp), pt[1] - tip_w * math.sin(perp)),
            (pb[0] - base_w * math.cos(perp), pb[1] - base_w * math.sin(perp)),
            (pb[0] + base_w * math.cos(perp), pb[1] + base_w * math.sin(perp)),
        ], fill=(242, 245, 250))

    draw_sub_hand(-120.0, 74.0, 7.0, 3.6)   # Hour hand (~11 o'clock)
    draw_sub_hand(-94.0, 108.0, 5.5, 2.5)   # Minute hand (~12 o'clock)
    d.ellipse([sub_cx - 13, sub_cy - 13, sub_cx + 13, sub_cy + 13], fill=(214, 220, 228), outline=(92, 98, 108), width=3)

    # 7. Central Sculpted Black Hub + Bright Porsche Red-Orange Tapered Sweep Chronograph Hand (img_031.jpg!)
    #    Parked crisply at ~2.5s (-75 deg) matching img_031.jpg so '60' AND upper capsule LCD read cleanly unobstructed!
    sw_deg = -75.0
    ang = math.radians(sw_deg)
    perp = ang + math.pi / 2.0
    # Bright red-orange tapered outer blade from r=62 -> r=454 (reaches straight into outer 1/5s railway track!)
    p_r0 = (C + 54.0 * math.cos(ang), C + 54.0 * math.sin(ang))
    p_tip = (C + 454.0 * math.cos(ang), C + 454.0 * math.sin(ang))
    d.polygon([
        (p_tip[0] + 2.8 * math.cos(perp), p_tip[1] + 2.8 * math.sin(perp)),
        (p_tip[0] - 2.8 * math.cos(perp), p_tip[1] - 2.8 * math.sin(perp)),
        (p_r0[0] - 11.0 * math.cos(perp), p_r0[1] - 11.0 * math.sin(perp)),
        (p_r0[0] + 11.0 * math.cos(perp), p_r0[1] + 11.0 * math.sin(perp)),
    ], fill=(238, 52, 34))
    # Matte-black teardrop base & short counterweight over center hub (authentic 991.1 Sport Chrono hand!)
    p_bk_tip = (C + 70.0 * math.cos(ang), C + 70.0 * math.sin(ang))
    p_bk_tail = (C - 56.0 * math.cos(ang), C - 56.0 * math.sin(ang))
    d.polygon([
        (p_bk_tip[0] + 11.5 * math.cos(perp), p_bk_tip[1] + 11.5 * math.sin(perp)),
        (p_bk_tip[0] - 11.5 * math.cos(perp), p_bk_tip[1] - 11.5 * math.sin(perp)),
        (p_bk_tail[0] - 14.0 * math.cos(perp), p_bk_tail[1] - 14.0 * math.sin(perp)),
        (p_bk_tail[0] + 14.0 * math.cos(perp), p_bk_tail[1] + 14.0 * math.sin(perp)),
    ], fill=(20, 22, 26))
    d.ellipse([C - 34, C - 34, C + 34, C + 34], fill=(22, 24, 28), outline=(58, 62, 70), width=4)

    im.save(path)
    return path


def build_interior_materials() -> dict[str, bpy.types.Material]:
    """Build steering-wheel-calibrated BR/970 leather, Burmester, Chrome & Carpet materials.

    Steering wheel reference (`console-steer-981.ts` + `reviewed-interior-materials.ts`):
      - Black Nappa leather: sRGB #19191b -> linear (0.0097, 0.0097, 0.0110), metalness=0.0, roughness=0.57, sheen=0.08
      - Platinum Grey BR/970 leather: sRGB #6E737B -> linear (0.156, 0.171, 0.198), metalness=0.0, roughness=0.57, sheen=0.08
      - Fine Voronoi pebble tangent-space normal map matching steering wheel grain
    """
    leather_norm = generate_leather_normal_map(TEX_CACHE_DIR / "leather_pebble_normal.png")
    carpet_norm = generate_carpet_normal_map(TEX_CACHE_DIR / "carpet_velour_normal_v2.png")
    carpet_albedo = generate_carpet_velour_albedo(TEX_CACHE_DIR / "carpet_velour_albedo_v2.png")
    mat_badge_tex = generate_mat_porsche_badge_tex(TEX_CACHE_DIR / "mat_porsche_badge_v1.png")
    burm_col, burm_bmp = generate_burmester_grille_tex(
        TEX_CACHE_DIR / "burmester_grille_col.png",
        TEX_CACHE_DIR / "burmester_grille_bmp.png",
    )
    sill_tex = generate_sill_carrera_s_tex(TEX_CACHE_DIR / "sill_carrera_s.png")
    badge_tex = generate_dash_badge_tex(TEX_CACHE_DIR / "dash_badge_carrera_s_v3.png")
    chrono_tex = generate_sport_chrono_tex(TEX_CACHE_DIR / "sport_chrono_dial_v3.png")
    dial_paths = generate_5dial_cluster_textures(TEX_CACHE_DIR)

    mats = {
        # Steering-wheel calibrated deep Porsche Black Nappa leather (#19191b sRGB, pure dielectric, zero white sheen!)
        "leather_black": _make_pbr_mat(
            "OEM991_BR_Leather_Black", (0.010, 0.010, 0.012),
            metallic=0.0, roughness=0.57, sheen=0.0, specular_ior=0.38,
            normal_tex=leather_norm, normal_strength=0.22, uv_scale=(7.0, 7.0),
        ),
        # Steering-wheel matte finish + real-photo calibrated BR/970 Platinum Grey (#454544 sRGB -> linear 0.059/0.059/0.058)
        "leather_platinum": _make_pbr_mat(
            "OEM991_BR_Leather_PlatinumGrey", (0.059, 0.059, 0.058),
            metallic=0.0, roughness=0.57, sheen=0.0, specular_ior=0.38,
            normal_tex=leather_norm, normal_strength=0.22, uv_scale=(7.0, 7.0),
        ),
        # Subtle OEM silver-platinum contrast stitching thread (fine, non-glowing)
        "stitch_light": _make_pbr_mat(
            "OEM991_Stitch_Platinum", (0.14, 0.145, 0.155),
            metallic=0.0, roughness=0.78, specular_ior=0.22,
        ),
        # Matte automotive soft-touch black polymer 1E0 (vents, bezels, visor clips)
        "trim_1e0": _make_pbr_mat(
            "OEM991_Trim_1E0_MatteBlack", (0.016, 0.017, 0.020),
            metallic=0.02, roughness=0.58, specular_ior=0.35,
            normal_tex=leather_norm, normal_strength=0.08, uv_scale=(10.0, 10.0),
        ),
        # Piano / deep gloss black inner duct & surround
        "trim_gloss_black": _make_pbr_mat(
            "OEM991_Trim_PianoBlack", (0.010, 0.011, 0.014),
            metallic=0.05, roughness=0.14, clearcoat=0.85, clearcoat_rough=0.04,
        ),
        # Galvanic Silver V08 / brushed aluminum (matches steering wheel spokes #a5a7ad!)
        "silver_v08": _make_pbr_mat(
            "OEM991_Silver_V08_Galvanic", (0.52, 0.55, 0.59),
            metallic=0.78, roughness=0.28, clearcoat=0.25, clearcoat_rough=0.08,
        ),
        # PR 682 Burmester perforated satin-brushed aluminum speaker grille
        "burmester": _make_pbr_mat(
            "OEM991_Burmester_682_Grille", (0.30, 0.32, 0.35),
            metallic=0.76, roughness=0.34, color_tex=burm_col, bump_tex=burm_bmp,
            bump_strength=0.22, uv_scale=(2.5, 2.5),
        ),
        # Coupe A/B/C pillar & visor charcoal Alcantara (#202124 sRGB, zero white sheen!)
        "alcantara_dark": _make_pbr_mat(
            "OEM991_Alcantara_Charcoal", (0.015, 0.016, 0.019),
            metallic=0.0, roughness=0.94, sheen=0.0, specular_ior=0.20,
            normal_tex=carpet_norm, normal_strength=0.18, uv_scale=(10.0, 10.0),
        ),
        # Cabin 2+2 molded velour floor carpet (plush tufted pile albedo + normal -> live-recolors cleanly!)
        "carpet_cabin": _make_pbr_mat(
            "OEM991_Carpet_Cabin_BR", (0.048, 0.046, 0.043),
            metallic=0.0, roughness=0.96, sheen=0.0, specular_ior=0.16,
            color_tex=carpet_albedo, normal_tex=carpet_norm, normal_strength=0.40, uv_scale=(5.5, 5.5),
        ),
        # Embroidered 'PORSCHE' PR 810 floor mat script patch (multiplies cleanly with live cabin carpet hue!)
        "carpet_mat_badge": _make_pbr_mat(
            "OEM991_Carpet_Cabin_MatBadge", (0.048, 0.046, 0.043),
            metallic=0.0, roughness=0.92, sheen=0.0, specular_ior=0.18,
            color_tex=mat_badge_tex, normal_tex=carpet_norm, normal_strength=0.22, uv_scale=(1.0, 1.0),
        ),
        # PR 810 dark charcoal velour rear parcel shelf & 145L frunk A31 felt (deep charcoal-black per img_046 & img_037!)
        "carpet_dark": _make_pbr_mat(
            "OEM991_Carpet_Dark_A31", (0.016, 0.017, 0.020),
            metallic=0.0, roughness=0.95, sheen=0.0, specular_ior=0.18,
            normal_tex=carpet_norm, normal_strength=0.38, uv_scale=(6.0, 6.0),
        ),
        # EPDM rubber door seals
        "rubber_seal": _make_pbr_mat(
            "OEM991_EPDM_RubberSeal", (0.012, 0.013, 0.016),
            metallic=0.0, roughness=0.76, specular_ior=0.25,
        ),
        # Woven black seatbelt webbing & red buckle press button
        "belt_webbing": _make_pbr_mat(
            "OEM991_Seatbelt_Webbing_Black", (0.014, 0.015, 0.018),
            metallic=0.0, roughness=0.88, specular_ior=0.22,
            normal_tex=carpet_norm, normal_strength=0.16, uv_scale=(16.0, 4.0),
        ),
        "buckle_red": _make_pbr_mat(
            "OEM991_Buckle_PressRed", (0.58, 0.035, 0.035),
            metallic=0.02, roughness=0.30, clearcoat=0.45,
        ),
        # Low-glare AR gauge glass
        "gauge_glass": _make_pbr_mat(
            "OEM991_Gauge_Glass", (0.04, 0.05, 0.06),
            metallic=0.04, roughness=0.06, clearcoat=0.30, clearcoat_rough=0.04, alpha=0.06,
        ),
        # Brushed stainless steel Carrera S door sill plate
        "sill_carrera_s": _make_pbr_mat(
            "OEM991_Sill_CarreraS_Steel", (0.76, 0.78, 0.82),
            metallic=0.82, roughness=0.28, clearcoat=0.30, color_tex=sill_tex,
        ),
        # 911 Carrera S console script emblem (alpha-blended chrome lettering directly on PDK gate apron)
        "badge_911s": _make_pbr_mat(
            "OEM991_Badge_911CarreraS", (0.90, 0.92, 0.96),
            metallic=0.78, roughness=0.22, color_tex=badge_tex,
        ),
        # PR 640 Sport Chrono dial
        "chrono_dial": _make_pbr_mat(
            "OEM991_SportChrono_Dial", (1.0, 1.0, 1.0),
            metallic=0.02, roughness=0.42, color_tex=chrono_tex,
            emissive_tex=chrono_tex, emissive_strength=0.06,
        ),
    }

    for idx, dp in enumerate(dial_paths):
        is_tft = (idx == 3)
        mats[f"dial_{idx}"] = _make_pbr_mat(
            f"OEM991_Cluster_Dial_{idx}", (1.0, 1.0, 1.0),
            metallic=0.18 if idx == 2 else 0.02,
            roughness=0.38 if idx == 2 else 0.45,
            color_tex=dp,
            emissive_tex=dp,
            emissive_strength=0.30 if is_tft else 0.06,
        )
    return mats


# =============================================================================
# GEOMETRY & UV HELPERS (AUTHORED DIRECTLY IN 991.1 CAR SPACE)
# =============================================================================
def assign_box_uvs(bm: bmesh.types.BMesh, scale: float = 2.0):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def add_loft_solid_c(
    bm: bmesh.types.BMesh,
    sections_car: list[list[tuple[float, float, float]]],
    mat_idx: int = 0,
    cap_ends: bool = True,
):
    rings = []
    for sec in sections_car:
        ring = [bm.verts.new(cp(x, y, z)) for (x, y, z) in sec]
        rings.append(ring)
    n_sec = len(rings)
    n_pts = len(rings[0])
    for i in range(n_sec - 1):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(n_pts):
            jn = (j + 1) % n_pts
            try:
                f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
    if cap_ends and n_pts >= 3:
        for end_ring, rev in [(rings[0], True), (rings[-1], False)]:
            verts = list(reversed(end_ring)) if rev else list(end_ring)
            try:
                f = bm.faces.new(verts)
                f.material_index = mat_idx
                f.smooth = False
            except ValueError:
                pass
    return rings


def add_textured_disc_c(bm, center_car, normal_car, up_car, radius, mat_idx, segs=40):
    uv_layer = bm.loops.layers.uv.verify()
    keep_layer = bm.faces.layers.int.get("keep_normal") or bm.faces.layers.int.new("keep_normal")
    n_b = cd(*normal_car)
    u_b = cd(*up_car)
    r_b = u_b.cross(n_b).normalized()
    u_b = n_b.cross(r_b).normalized()
    c_b = cp(*center_car)

    vc = bm.verts.new(c_b)
    ring = []
    for i in range(segs):
        a = TAU * i / segs
        ca, sa = math.cos(a), math.sin(a)
        pt = c_b + (r_b * ca + u_b * sa) * radius
        ring.append((bm.verts.new(pt), 0.5 + 0.5 * ca, 0.5 + 0.5 * sa))

    for i in range(segs):
        v0, u0, w0 = ring[i]
        v1, u1, w1 = ring[(i + 1) % segs]
        try:
            f = bm.faces.new((vc, v0, v1))
            f.material_index = mat_idx
            f.smooth = False
            f[keep_layer] = 1
            f.loops[0][uv_layer].uv = (0.5, 0.5)
            f.loops[1][uv_layer].uv = (u0, w0)
            f.loops[2][uv_layer].uv = (u1, w1)
            f.normal_update()
            if f.normal.dot(n_b) < 0.0:
                f.normal_flip()
        except ValueError:
            pass


def add_textured_quad_c(bm, p00_c, p10_c, p11_c, p01_c, mat_idx):
    uv_layer = bm.loops.layers.uv.verify()
    keep_layer = bm.faces.layers.int.get("keep_normal") or bm.faces.layers.int.new("keep_normal")
    vs = [bm.verts.new(cp(*p)) for p in (p00_c, p10_c, p11_c, p01_c)]
    f = bm.faces.new(vs)
    f.material_index = mat_idx
    f.smooth = False
    f[keep_layer] = 1
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    f.normal_update()
    return f


def add_bezel_ring_c(bm, center_car, normal_car, r_inner, r_outer, depth, mat_idx, segs=44):
    n_b = cd(*normal_car)
    ref = Vector((0, 0, 1)) if abs(n_b.z) < 0.9 else Vector((1, 0, 0))
    x_b = ref.cross(n_b).normalized()
    y_b = n_b.cross(x_b).normalized()
    c_b = cp(*center_car)
    prof = [
        (r_inner, -depth * 0.5),
        (r_outer, -depth * 0.5),
        (r_outer, depth * 0.35),
        (r_outer - (r_outer - r_inner) * 0.25, depth * 0.5),
        (r_inner + (r_outer - r_inner) * 0.22, depth * 0.5),
        (r_inner, depth * 0.30),
    ]
    rings = []
    for rad, zoff in prof:
        ring = []
        for i in range(segs):
            a = TAU * i / segs
            pt = c_b + (x_b * math.cos(a) + y_b * math.sin(a)) * rad + n_b * zoff
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    np_ = len(rings)
    for k in range(np_):
        r0, r1 = rings[k], rings[(k + 1) % np_]
        for i in range(segs):
            inxt = (i + 1) % segs
            try:
                f = bm.faces.new((r0[i], r0[inxt], r1[inxt], r1[i]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass


def finalize_interior_part(name, bm, mat_list, collection, preserve_existing_uv=False) -> bpy.types.Object:
    keep_layer = bm.faces.layers.int.get("keep_normal")
    recalc_faces = [f for f in bm.faces if not keep_layer or f[keep_layer] == 0]
    if recalc_faces:
        bmesh.ops.recalc_face_normals(bm, faces=recalc_faces)
    if not preserve_existing_uv:
        assign_box_uvs(bm, scale=2.2)
    else:
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            if all(loop[uv_layer].uv.length < 1e-6 for loop in f.loops):
                n = f.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in f.loops:
                    co = loop.vert.co
                    if az >= ax and az >= ay:
                        loop[uv_layer].uv = (co.x * 2.2, co.y * 2.2)
                    elif ax >= ay:
                        loop[uv_layer].uv = (co.y * 2.2, co.z * 2.2)
                    else:
                        loop[uv_layer].uv = (co.x * 2.2, co.z * 2.2)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mat_list:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def export_interior_glb(objs: list[bpy.types.Object], out_glb: Path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    size_kb = out_glb.stat().st_size / 1024.0
    print(f"EXPORTED {out_glb.name}: {len(objs)} meshes, {size_kb:.1f} KB")


# =============================================================================
# FULL 7-VIEW `blender-ref-modeling` CLI PIPELINE (audit | fit | fitfast | all)
# =============================================================================
def run_7view_interior_pipeline(
    slug: str,
    glb_filename: str,
    build_fn,
    context_glb: Path | None = None,
    symmetry_axis: str | None = "X",
    round_tag: str = "r1",
    hero_az_grid=None,
    hero_el_grid=(14, 24, 34),
    studio_samples: int = 64,
):
    """Standard 7-view `blender-ref-modeling` execution harness for 991.1 interior assemblies.

    CLI modes after `--`:
      audit   : runs `audit_assembly` -> `audit_report.json`
      fit     : full 2-stage coarse-to-fine 7-view `fit_views` + red/cyan diff board
      fitfast : fast 7-view local refine using cached `camera_fit.json`
      all     : audit + 7-view Cycles AgX PBR studio renders + 7-view Ref-vs-Model board + GLB export
      export  : build and export GLB only
    """
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else ["export"]
    mode = extra[0] if extra else "export"
    rtag = extra[1] if len(extra) > 1 else round_tag

    refs_dir = INT_STAGE2_ROOT / slug
    out_dir = INT_STAGE3_ROOT / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    round_dir = out_dir / f"fit_{rtag}"
    round_dir.mkdir(parents=True, exist_ok=True)
    fit_json = out_dir / "camera_fit.json"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new(f"Int991_{slug}")
    bpy.context.scene.collection.children.link(col)
    mats = build_interior_materials()
    export_objs = build_fn(mats, col)

    # Optionally load shared mating context (e.g. shared-console-991 for dash_upper 7-view fit)
    fit_objs = list(export_objs)
    if context_glb is not None and context_glb.exists() and mode in ("fit", "fitfast", "all"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(context_glb))
        ctx_objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        # Exclude overhead interior mirror so it doesn't distort dashboard 7-view bounding box!
        for o in ctx_objs:
            if "mirror" in o.name.lower() or "pedals" in o.name.lower():
                bpy.data.objects.remove(o, do_unlink=True)
            else:
                fit_objs.append(o)

    if mode == "export":
        export_interior_glb(export_objs, FLAT_SIX_991_DIR / glb_filename)
        return

    # Always run geometry audit on our authored export_objs
    rep = audit_assembly(export_objs, out_dir=out_dir, gap_tol=0.018, symmetry_axis=symmetry_axis)
    print(
        f"AUDIT {slug}: parts={len(export_objs)} "
        f"inv_norm={len(rep.get('inverted_normals', []))} "
        f"bad_scale={len(rep.get('bad_scale', []))} "
        f"floating={len(rep.get('floating_groups', []))}"
    )
    if mode == "audit":
        return

    specs = build_7view_fit_specs(refs_dir, hero_az_grid=hero_az_grid, hero_el_grid=hero_el_grid)

    if mode in ("fit", "fitfast"):
        if mode == "fitfast" and fit_json.exists():
            prev = json.loads(fit_json.read_text(encoding="utf-8"))
            for vn, spec in specs.items():
                rec = prev.get(vn)
                if rec:
                    spec["az"] = (rec["az"] - 4, rec["az"], rec["az"] + 4)
                    spec["el"] = (rec["el"] - 4, rec["el"], rec["el"] + 4)
                    spec["lens"] = (rec["lens"],)
                    spec["roll"] = (rec.get("roll", 0),)
        verts = gather_verts(fit_objs)
        stage = setup_stage(float(verts[:, 2].min()))
        fit_views(stage, verts, specs, str(round_dir), fast=(mode == "fitfast"), with_edges=True, top_k=2 if mode == "fit" else 1)
        fit_json.write_text((round_dir / "camera_fit.json").read_text(encoding="utf-8"), encoding="utf-8")
        res = json.loads(fit_json.read_text(encoding="utf-8"))
        summ = res.get("_summary", {})
        print(
            f"FIT_SUMMARY {slug} {rtag}: mean_iou={summ.get('mean_iou', 0):.4f} "
            f"min_iou={summ.get('min_iou', 0):.4f} ({summ.get('worst_view', '-')}) "
            f"edge_f1={summ.get('mean_edge_f1', 0):.4f} inner_f1={summ.get('mean_inner_edge_f1', 0):.4f}"
        )
        compose_round_sheet(slug, rtag, round_dir, out_dir / f"progress_{rtag}.jpg")
        export_interior_glb(export_objs, FLAT_SIX_991_DIR / glb_filename)
        return

    if mode == "all":
        export_interior_glb(export_objs, FLAT_SIX_991_DIR / glb_filename)
        if not fit_json.exists():
            verts = gather_verts(fit_objs)
            stage = setup_stage(float(verts[:, 2].min()))
            fit_views(stage, verts, specs, str(round_dir), fast=False, with_edges=True, top_k=2)
            fit_json.write_text((round_dir / "camera_fit.json").read_text(encoding="utf-8"), encoding="utf-8")
            compose_round_sheet(slug, rtag, round_dir, out_dir / f"progress_{rtag}.jpg")

        studio_dir = out_dir / "studio_7view"
        studio_dir.mkdir(exist_ok=True)
        verts = gather_verts(fit_objs)
        setup_cycles(studio_samples, res=(960, 720))
        stage = setup_stage(float(verts[:, 2].min()), hdri_strength=0.68)
        views = load_fitted_views(str(out_dir), {}, margin=0.05, add_missing=True)
        for vn, (d, kw) in views.items():
            render_view(stage, verts, d, str(studio_dir / f"studio_{vn}.png"), nogrid=True, **kw)
        board = out_dir / f"00_FINAL_7view_{slug}_Ref_vs_PBR.jpg"
        compose_final_studio_sheet(slug, refs_dir, studio_dir, fit_json, board)
        print("FINAL_7VIEW_BOARD:", board)
