# -*- coding: utf-8 -*-
"""Surgically clear the 6 minor BIW edge overlaps in the 3 pre-sliced shared 981<->991.1 interior GLBs:
  1. shared-console-991.glb (4 BIW clashes: Shared991__pedals_pdk, Shared991__dash_lower_glovebox)
  2. shared-doors-991.glb   (1 BIW clash:   Shared991__door_hinges_hardware, Shared991__door_panel_left/right)
  3. shared-seats-991.glb   (1 BIW clash:   Shared991__front_seat_left/right, Shared991__seatbelt_buckles_front)

Reads clean backups from `BACKUP_DIR` (if present, else live `.local/garage-models/991/`), shifts ONLY
the localized overlapping vertices along safe cabin-side directions with smooth 2-ring falloff, preserves
100% of UVs, materials, textures, and `Shared991__*` object names, and re-exports cleanly to `.local/garage-models/991/`.

Run:
  blender -b --factory-startup --python scripts/991-blender/clean_shared_interior_biw_clashes.py
"""
import math
import sys
from pathlib import Path

import bpy

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from biw_clearance_lib import clear_obj_against_biw, count_obj_biw_overlaps, load_biw_bvhs

FLATSIX = BENCH_DIR.parents[1]
GLB_DIR = FLATSIX / ".local" / "garage-models" / "991"
BACKUP_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\brain\a9bc4486-b01c-493d-a55a-4bed9c4173cb\scratch\biw_clean_backups")


def clean_shared_glb(filename: str, rules: dict, biw_bvhs: dict):
    src = (BACKUP_DIR / filename) if (BACKUP_DIR / filename).exists() else (GLB_DIR / filename)
    dst = GLB_DIR / filename
    print(f"\n=== CLEANING {filename} (from {src}) ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
    bpy.context.view_layer.update()

    # Preserve exact meshes & hierarchy, clean target meshes in-place
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    total_rem = 0
    for o in mesh_objs:
        if o.name in rules:
            esc_fn, step, pad, iters, rings = rules[o.name]
            rem = clear_obj_against_biw(
                o, biw_bvhs, esc_fn,
                step=step, pad_margin=pad, max_iters=iters, smooth_rings=rings,
                neighbor_max_dist=0.035,
            )
            total_rem += rem
        else:
            ov = count_obj_biw_overlaps(o, biw_bvhs)
            if ov:
                print(f"  [UNEXPECTED HIT] {o.name}: {ov}")
                total_rem += sum(ov.values())

    # Pack any unpacked images so export_scene.gltf embeds 100% of textures faithfully
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass

    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=str(dst),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_texcoords=True,
        export_normals=True,
        export_apply=False,
    )
    print(f"  EXPORTED {dst.name} ({dst.stat().st_size / 1024:.1f} KB) | remaining_biw_pairs={total_rem}")
    return total_rem


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    biw_bvhs = load_biw_bvhs()

    # 1. shared-console-991.glb
    def _pedals_esc(x, y, z, bn):
        if "floorpan" in bn:
            return (0.0, 0.90, -0.44)
        if "side_members" in bn:
            return (-math.copysign(0.35, x), 0.35, -0.87)
        return (0.0, 0.20, -0.98)

    def _dash_lo_esc(x, y, z, bn):
        if "greenhouse" in bn:
            return (-math.copysign(0.70, x), 0.0, -0.71)
        return (-math.copysign(0.45, x), 0.35, -0.82)

    r1 = clean_shared_glb(
        "shared-console-991.glb",
        {
            "Shared991__pedals_pdk": (_pedals_esc, 0.003, 0.0025, 36, 2),
            "Shared991__dash_lower_glovebox": (_dash_lo_esc, 0.003, 0.0025, 36, 2),
        },
        biw_bvhs,
    )

    # 2. shared-doors-991.glb (rear door jamb / latch edge grazing BIW B-pillar Z_max=-0.453)
    def _door_esc(x, y, z, bn):
        return (-math.copysign(0.18, x), 0.0, 0.98)

    r2 = clean_shared_glb(
        "shared-doors-991.glb",
        {
            "Shared991__door_hinges_hardware": (_door_esc, 0.003, 0.0025, 36, 2),
            "Shared991__door_panel_left": (_door_esc, 0.0025, 0.0025, 28, 2),
            "Shared991__door_panel_right": (_door_esc, 0.0025, 0.0025, 28, 2),
        },
        biw_bvhs,
    )

    # 3. shared-seats-991.glb (inner lower seat-rail/skirt & seatbelt buckle stalk grazing BIW tunnel)
    def _seat_esc(x, y, z, bn):
        # Push inner rail/skirt outboard away from BIW tunnel (+sign(x)) & gently upward (+Y)
        return (math.copysign(0.75, x), 0.66, 0.0)

    def _buckle_esc(x, y, z, bn):
        return (math.copysign(0.78, x), 0.62, 0.0)

    r3 = clean_shared_glb(
        "shared-seats-991.glb",
        {
            "Shared991__front_seat_left": (_seat_esc, 0.003, 0.0025, 56, 2),
            "Shared991__front_seat_right": (_seat_esc, 0.003, 0.0025, 56, 2),
            "Shared991__seatbelt_buckles_front": (_buckle_esc, 0.003, 0.0025, 36, 1),
        },
        biw_bvhs,
    )

    print(f"\nSHARED_GLB_CLEAN_DONE | remaining_pairs_total={r1 + r2 + r3}")


if __name__ == "__main__":
    main()
