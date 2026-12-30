# -*- coding: utf-8 -*-
"""Audit & Cycles-render the complete 991.1 Carrera S interior (4 shared + 3 new OEM assemblies)."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from chassis991_lib import FLAT_SIX_991_DIR, cp
from refmodel_toolkit import audit_assembly, setup_cycles

OUT_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\brain\a9bc4486-b01c-493d-a55a-4bed9c4173cb")
SCRATCH = OUT_DIR / "scratch" / "int_audit"
SCRATCH.mkdir(parents=True, exist_ok=True)


def import_glb_tagged(path: Path, tag: str) -> list[bpy.types.Object]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in added:
        o["asm_tag"] = tag
    return added


def setup_studio_lights():
    world = bpy.data.worlds.new("IntStudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.21, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def area_light(name, loc_c, look_c, energy, size, color=(1.0, 0.99, 0.97)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = cp(*loc_c)
        d = cp(*look_c) - cp(*loc_c)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    area_light("KeyTop", (0.2, 2.2, 0.4), (0.0, 0.65, 0.0), 180, 2.4)
    area_light("FillFront", (-0.8, 1.6, 1.4), (0.2, 0.80, 0.35), 110, 1.8)
    area_light("FillRear", (0.5, 1.5, -1.6), (0.0, 0.65, -0.7), 90, 1.8)
    area_light("CabinSoft", (0.0, 1.15, -0.15), (0.2, 0.78, 0.45), 28, 0.65, (1.0, 0.96, 0.90))


def render_cam(cam_obj, loc_c, target_c, lens, out_png: Path, res=(960, 640)):
    sc = bpy.context.scene
    sc.render.resolution_x = res[0]
    sc.render.resolution_y = res[1]
    sc.render.filepath = str(out_png)
    cam_obj.data.lens = lens
    cam_obj.location = cp(*loc_c)
    d = cp(*target_c) - cp(*loc_c)
    cam_obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_cycles(samples=48)
    sc = bpy.context.scene
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.render.image_settings.file_format = "PNG"

    # Import all 3 new OEM interior GLBs + 4 existing shared GLBs
    dash_objs = import_glb_tagged(FLAT_SIX_991_DIR / "int-dash-upper-991.glb", "dash_upper")
    rear_objs = import_glb_tagged(FLAT_SIX_991_DIR / "int-rear-cabin-991.glb", "rear_cabin")
    liner_objs = import_glb_tagged(FLAT_SIX_991_DIR / "int-cabin-liner-991.glb", "cabin_liner")
    shared_console = import_glb_tagged(FLAT_SIX_991_DIR / "shared-console-991.glb", "shared_console")
    shared_doors = import_glb_tagged(FLAT_SIX_991_DIR / "shared-doors-991.glb", "shared_doors")
    shared_seats = import_glb_tagged(FLAT_SIX_991_DIR / "shared-seats-991.glb", "shared_seats")
    shared_frunk = import_glb_tagged(FLAT_SIX_991_DIR / "shared-frunk-trim-991.glb", "shared_frunk")

    # Run geometry audit on each new OEM assembly
    audit_summary = {}
    for slug, objs in [("dash_upper", dash_objs), ("rear_cabin", rear_objs), ("cabin_liner", liner_objs)]:
        ad = SCRATCH / f"audit_{slug}"
        ad.mkdir(exist_ok=True)
        rep = audit_assembly(objs, out_dir=ad, gap_tol=0.015, symmetry_axis=None)
        audit_summary[slug] = {
            "parts": len(objs),
            "inverted_normals": rep.get("inverted_normals", []),
            "bad_scale": rep.get("bad_scale", []),
            "floating_groups": len(rep.get("floating_groups", [])),
        }
    (SCRATCH / "interior_audit_summary.json").write_text(json.dumps(audit_summary, indent=2), encoding="utf-8")
    print("AUDIT_SUMMARY:", json.dumps(audit_summary))

    setup_studio_lights()
    cdat = bpy.data.cameras.new("AuditCam")
    cam = bpy.data.objects.new("AuditCam", cdat)
    sc.collection.objects.link(cam)
    sc.camera = cam

    views = [
        ("01_driver_5dial_chrono.png", "1. Driver POV: 5-Dial Cluster + Sport Chrono + Vents",
         (0.28, 1.02, -0.32), (0.20, 0.84, 0.52), 34),
        ("02_cabin_full_34.png", "2. Full BR/970 Cabin: Dash + Seats + 2+2 + Pillars + Sills",
         (1.45, 1.72, 0.95), (0.0, 0.62, -0.25), 36),
        ("03_rear_2plus2_cabin.png", "3. Rear 2+2 Seats + Burmester Quarters + Parcel Shelf",
         (0.25, 1.12, 0.35), (0.0, 0.62, -0.92), 30),
        ("04_frunk_145l_tub.png", "4. 991.1 145L Frunk Carpet Tub + Shared Covers",
         (0.85, 1.55, 2.35), (0.0, 0.52, 1.52), 38),
    ]

    imgs = []
    for fname, title, loc, tgt, lens in views:
        # Hide seats & doors temporarily for unobstructed rear 2+2 view; hide cabin for frunk view
        for o in shared_seats:
            o.hide_render = (fname == "03_rear_2plus2_cabin.png")
        p = SCRATCH / fname
        render_cam(cam, loc, tgt, lens, p)
        imgs.append((title, p))

    # Compose 2x2 crisp studio verification sheet
    W, H = 1920, 1340
    canvas = Image.new("RGB", (W, H), (22, 24, 28))
    draw = ImageDraw.Draw(canvas)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
        fl = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 18)
    except Exception:
        fh = fl = ImageFont.load_default()
    draw.text((20, 14), "991.1 Carrera S Complete OEM Interior Audit (No Sunroof) — Cycles AgX Studio", fill=(245, 248, 252), font=fh)
    for idx, (title, p) in enumerate(imgs):
        r, c = divmod(idx, 2)
        x0 = c * 960
        y0 = 52 + r * 644
        im = Image.open(p).convert("RGB").resize((952, 616), Image.Resampling.LANCZOS)
        canvas.paste(im, (x0 + 4, y0 + 24))
        draw.text((x0 + 12, y0 + 2), title, fill=(220, 228, 238), font=fl)

    out_jpg = OUT_DIR / "991_interior_complete_audit.jpg"
    canvas.save(out_jpg, quality=92)
    print("WROTE AUDIT SHEET:", out_jpg)


if __name__ == "__main__":
    main()
