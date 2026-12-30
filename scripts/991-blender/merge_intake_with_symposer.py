# -*- coding: utf-8 -*-
"""Merge dedicated 5th OEM subpart `Intake_Sound_Symposer` (`sound-symposer-991.glb`)
cleanly into `.local/garage-models/991/intake-991.glb` preserving all 2K baked PBR textures."""
from pathlib import Path
import bpy

BENCH = Path(__file__).resolve().parent
INTAKE_GLB = BENCH.parents[1] / ".local" / "garage-models" / "991" / "intake-991.glb"
SYMPOSER_GLB = BENCH / "sound-symposer-991.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(INTAKE_GLB))
# Remove any previous Intake_Sound_Symposer node & orphan mesh datablock if re-running
for o in list(bpy.data.objects):
    if o.name.startswith("Intake_Sound_Symposer"):
        bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("Intake_Sound_Symposer") and m.users == 0:
        bpy.data.meshes.remove(m)

bpy.ops.import_scene.gltf(filepath=str(SYMPOSER_GLB))

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
print("MERGED_INTAKE_MESHES:", [o.name for o in meshes])
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.export_scene.gltf(
    filepath=str(INTAKE_GLB),
    export_format="GLB",
    use_selection=True,
    export_yup=True,
    export_apply=True,
    export_normals=True,
    export_texcoords=True,
    export_materials="EXPORT",
    export_image_format="AUTO",
)
print(f"MERGED_GLB_SAVED {INTAKE_GLB} ({INTAKE_GLB.stat().st_size / 1024:.1f} KB)")
