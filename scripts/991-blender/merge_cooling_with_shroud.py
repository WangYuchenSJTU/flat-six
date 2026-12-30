# -*- coding: utf-8 -*-
"""Merge dedicated OEM engine-bay upper twin fan shroud & service covers (`engine-bay-shroud-991.glb`)
cleanly into `.local/garage-models/991/cooling-991.glb` preserving all baked 2K PBR & decal textures."""
from pathlib import Path
import bpy

BENCH = Path(__file__).resolve().parent
COOLING_GLB = BENCH.parents[1] / ".local" / "garage-models" / "991" / "cooling-991.glb"
SHROUD_GLB = BENCH / "engine-bay-shroud-991.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(COOLING_GLB))
for o in list(bpy.data.objects):
    if o.name.startswith("Engine_Bay_Twin_Fans_991") or o.name.startswith("Engine_Bay_Service_Covers_991"):
        bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if (m.name.startswith("Engine_Bay_Twin_Fans_991") or m.name.startswith("Engine_Bay_Service_Covers_991")) and m.users == 0:
        bpy.data.meshes.remove(m)

bpy.ops.import_scene.gltf(filepath=str(SHROUD_GLB))

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print("MERGED_COOLING_MESHES:", [o.name for o in meshes])
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.export_scene.gltf(
    filepath=str(COOLING_GLB),
    export_format="GLB",
    use_selection=True,
    export_yup=True,
    export_apply=True,
    export_normals=True,
    export_texcoords=True,
    export_materials="EXPORT",
    export_image_format="AUTO",
)
print(f"MERGED_COOLING_SAVED {COOLING_GLB} ({COOLING_GLB.stat().st_size / 1024:.1f} KB)")
