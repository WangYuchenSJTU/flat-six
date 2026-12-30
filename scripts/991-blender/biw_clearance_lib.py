# -*- coding: utf-8 -*-
"""Reusable surgical BIW-clearance projection helper for 991.1 interior trim meshes.

Given any Blender mesh object(s) in 1:1 991.1 Car Space (`cp(x, y_up, z_fwd)` -> `(x, -z, y)`),
loads `biw-991.glb` once and smoothly shifts ONLY the localized vertices involved in BVH triangle
intersections along a caller-specified safe escape direction (e.g. cabin-inward, +Y above BIW floor,
or +Y clamped strictly below closed exterior hood) until `BVHTree.overlap == 0` plus a clean air gap.

Preserves 100% of UVs, materials, textures, and object names.
"""
from pathlib import Path
from typing import Callable

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

FLATSIX = Path(__file__).resolve().parents[2]
BIW_GLB = FLATSIX / ".local" / "garage-models" / "991" / "biw-991.glb"
EXT_GLB = FLATSIX / ".local" / "flat-six" / "carrera-s-991-1.glb"


def bl_to_car(v: Vector) -> tuple[float, float, float]:
    return (v.x, v.z, -v.y)


def car_to_bl(x: float, y: float, z: float) -> Vector:
    return Vector((x, -z, y))


def _obj_to_bvh_world(obj: bpy.types.Object) -> tuple[BVHTree, list[Vector], list[tuple[int, int, int]]]:
    deps = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(deps)
    me = eo.to_mesh()
    me.calc_loop_triangles()
    mw = obj.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    ts = [tuple(t.vertices) for t in me.loop_triangles]
    eo.to_mesh_clear()
    return BVHTree.FromPolygons(vs, ts), vs, ts


def load_biw_bvhs() -> dict[str, BVHTree]:
    """Load `biw-991.glb` temporarily, build world-space BVHTrees per BIW module, then remove temp objects."""
    before_objs = set(bpy.data.objects)
    before_meshes = set(bpy.data.meshes)
    before_mats = set(bpy.data.materials)
    before_imgs = set(bpy.data.images)

    bpy.ops.import_scene.gltf(filepath=str(BIW_GLB))
    added = [o for o in bpy.data.objects if o not in before_objs]
    bpy.context.view_layer.update()

    bvhs: dict[str, BVHTree] = {}
    for o in added:
        if o.type == "MESH":
            bvh, _, _ = _obj_to_bvh_world(o)
            bvhs[o.name] = bvh

    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m not in before_meshes and m.users == 0:
            bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        if m not in before_mats and m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im not in before_imgs and im.users == 0:
            bpy.data.images.remove(im)

    return bvhs


def load_ext_hood_bvh(mat_filter: str = "11Mtl") -> BVHTree:
    """Load `carrera-s-991-1.glb` normalized to 4.491m Car Space and return BVHTree of exterior skin (`11Mtl`)."""
    before_objs = set(bpy.data.objects)
    before_meshes = set(bpy.data.meshes)
    before_mats = set(bpy.data.materials)
    before_imgs = set(bpy.data.images)

    bpy.ops.import_scene.gltf(filepath=str(EXT_GLB))
    added = [o for o in bpy.data.objects if o not in before_objs]
    meshes = [o for o in added if o.type == "MESH"]
    bpy.context.view_layer.update()

    aw = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    scale = 4.491 / (max(p.y for p in aw) - min(p.y for p in aw))
    cx = 0.5 * (min(p.x for p in aw) + max(p.x for p in aw)) * scale
    cy = 0.5 * (min(p.y for p in aw) + max(p.y for p in aw)) * scale
    mz = min(p.z for p in aw) * scale
    Mn = Matrix.Translation((-cx, -cy, -mz)) @ Matrix.Scale(scale, 4)

    vs_all: list[Vector] = []
    ts_all: list[tuple[int, int, int]] = []
    offset = 0
    deps = bpy.context.evaluated_depsgraph_get()
    for o in meshes:
        if mat_filter and not any(m and m.name == mat_filter for m in o.data.materials):
            continue
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        M = Mn @ o.matrix_world
        for v in me.vertices:
            vs_all.append(M @ v.co)
        for t in me.loop_triangles:
            ts_all.append((t.vertices[0] + offset, t.vertices[1] + offset, t.vertices[2] + offset))
        offset += len(me.vertices)
        eo.to_mesh_clear()

    bvh = BVHTree.FromPolygons(vs_all, ts_all)

    for o in added:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m not in before_meshes and m.users == 0:
            bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        if m not in before_mats and m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im not in before_imgs and im.users == 0:
            bpy.data.images.remove(im)

    return bvh


def hood_max_y_at(ext_bvh: BVHTree, x_car: float, z_car: float, default_y: float = 1.50) -> float:
    """Raycast downward from Y=2.0 at (x_car, z_car) onto exterior hood/roof BVH, returning Car-Space Y."""
    origin = car_to_bl(x_car, 2.0, z_car)
    direction = Vector((0.0, 0.0, -1.0))  # -Y_car == -Z_bl
    loc, _, _, _ = ext_bvh.ray_cast(origin, direction, 2.5)
    if loc is None:
        return default_y
    return loc.z  # Z_bl == Y_car


def count_obj_biw_overlaps(obj: bpy.types.Object, biw_bvhs: dict[str, BVHTree]) -> dict[str, int]:
    bvh, _, _ = _obj_to_bvh_world(obj)
    out = {}
    for bn, bb in biw_bvhs.items():
        ov = bvh.overlap(bb)
        if ov:
            out[bn] = len(ov)
    return out


def clear_obj_against_biw(
    obj: bpy.types.Object,
    biw_bvhs: dict[str, BVHTree],
    escape_dir_car_fn: Callable[[float, float, float, str], tuple[float, float, float]],
    step: float = 0.0035,
    pad_margin: float = 0.0025,
    max_iters: int = 36,
    smooth_rings: int = 2,
    neighbor_max_dist: float = 0.045,
    clamp_car_fn: Callable[[float, float, float], tuple[float, float, float]] | None = None,
    target_modules: set[str] | None = None,
    verbose: bool = True,
) -> int:
    """Iteratively project overlapping vertices of `obj` along `escape_dir_car_fn` until 0 BVH overlaps with BIW.
    Preserves UVs, materials, vertex colors, and topology identically. Returns remaining total overlap pairs.
    """
    me = obj.data
    mw = obj.matrix_world.copy()
    mw_inv = mw.inverted()

    # Precompute vertex adjacency list on mesh topology + spatial proximity for smooth localized falloff
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    n_verts = len(bm.verts)
    adj: list[list[int]] = [[] for _ in range(n_verts)]
    for e in bm.edges:
        a, b = e.verts[0].index, e.verts[1].index
        if (bm.verts[a].co - bm.verts[b].co).length <= neighbor_max_dist:
            adj[a].append(b)
            adj[b].append(a)
    # Also weld spatially coincident UV-seam vertices so split seams move together with zero cracks!
    pos_groups: dict[tuple[int, int, int], list[int]] = {}
    for v in bm.verts:
        w = mw @ v.co
        key = (round(w.x * 2000), round(w.y * 2000), round(w.z * 2000))
        pos_groups.setdefault(key, []).append(v.index)
    coincident_peers: list[list[int]] = [[] for _ in range(n_verts)]
    for grp in pos_groups.values():
        if len(grp) > 1:
            for vi in grp:
                coincident_peers[vi] = [vj for vj in grp if vj != vi]
    bm.free()

    mods = {k: v for k, v in biw_bvhs.items() if target_modules is None or k in target_modules}
    ever_moved: dict[int, Vector] = {}  # vi -> last normalized escape vector in Blender space
    total_before = -1

    for it in range(max_iters):
        me.calc_loop_triangles()
        vs_w = [mw @ v.co for v in me.vertices]
        ts = [tuple(t.vertices) for t in me.loop_triangles]
        obj_bvh = BVHTree.FromPolygons(vs_w, ts)

        # Accumulate per-vertex escape direction from every overlapping triangle
        vert_dirs: dict[int, Vector] = {}
        total_pairs = 0
        for bn, bb in mods.items():
            ov = obj_bvh.overlap(bb)
            if not ov:
                continue
            total_pairs += len(ov)
            for tri_i, _ in ov:
                for vi in ts[tri_i]:
                    w = vs_w[vi]
                    cx, cy, cz = bl_to_car(w)
                    dx, dy, dz = escape_dir_car_fn(cx, cy, cz, bn)
                    dv_bl = car_to_bl(dx, dy, dz)
                    if dv_bl.length > 1e-8:
                        dv_bl.normalize()
                    if vi in vert_dirs:
                        vert_dirs[vi] += dv_bl
                    else:
                        vert_dirs[vi] = dv_bl.copy()

        if total_before < 0:
            total_before = total_pairs

        if total_pairs == 0:
            # Apply one final clean air-gap pad along ever_moved directions so we aren't 0.01mm grazing!
            if ever_moved and pad_margin > 0.0:
                for vi, d_bl in ever_moved.items():
                    w_new = (mw @ me.vertices[vi].co) + d_bl * pad_margin
                    if clamp_car_fn is not None:
                        cx, cy, cz = clamp_car_fn(*bl_to_car(w_new))
                        w_new = car_to_bl(cx, cy, cz)
                    me.vertices[vi].co = mw_inv @ w_new
                me.update()
            break

        # Propagate hit directions across coincident UV-seam vertices so seams NEVER split apart!
        for vi in list(vert_dirs.keys()):
            for pj in coincident_peers[vi]:
                if pj in vert_dirs:
                    vert_dirs[pj] += vert_dirs[vi]
                else:
                    vert_dirs[pj] = vert_dirs[vi].copy()

        # Normalize direct hit directions
        move_vec: dict[int, tuple[Vector, float]] = {}
        for vi, d in vert_dirs.items():
            if d.length > 1e-8:
                dn = d.normalized()
                move_vec[vi] = (dn, 1.0)
                ever_moved[vi] = dn

        # Smooth 1..smooth_rings topological falloff so surfaces stay smooth & crease-free
        frontier = set(move_vec.keys())
        ring_weights = [0.45, 0.16, 0.06]
        for r in range(min(smooth_rings, len(ring_weights))):
            rw = ring_weights[r]
            next_frontier = set()
            for vi in frontier:
                d_src, _ = move_vec[vi]
                for nb in adj[vi]:
                    if nb not in move_vec:
                        next_frontier.add(nb)
            for nb in next_frontier:
                acc = Vector((0.0, 0.0, 0.0))
                cnt = 0
                for prev in adj[nb]:
                    if prev in move_vec:
                        acc += move_vec[prev][0]
                        cnt += 1
                if cnt > 0 and acc.length > 1e-8:
                    dn = acc.normalized()
                    move_vec[nb] = (dn, rw)
                    for pj in coincident_peers[nb]:
                        if pj not in move_vec:
                            move_vec[pj] = (dn, rw)
            frontier = next_frontier

        # Apply displacement
        for vi, (d_bl, wt) in move_vec.items():
            w_new = (mw @ me.vertices[vi].co) + d_bl * (step * wt)
            if clamp_car_fn is not None:
                cx, cy, cz = clamp_car_fn(*bl_to_car(w_new))
                w_new = car_to_bl(cx, cy, cz)
            me.vertices[vi].co = mw_inv @ w_new
        me.update()

    # Final exact recount
    final_ov = count_obj_biw_overlaps(obj, mods)
    rem = sum(final_ov.values())
    if verbose and (total_before > 0 or rem > 0):
        print(f"  [BIW_CLEAR] {obj.name:40s} | before={total_before:5d} -> after={rem:4d} (moved_verts={len(ever_moved)})")
        for bn, cnt in final_ov.items():
            print(f"     REMAINING: {bn} pairs={cnt}")
    return rem
