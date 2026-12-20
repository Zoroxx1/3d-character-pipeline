"""
Character v3 — base-mesh import & normalization.
Accepts .vrm (VRM add-on required), .glb/.gltf (native), .fbx (native).
This module never generates character geometry; it only imports and normalizes.
"""
import os

import bpy

from v3_common import (
    repo_root, ensure_collection, link_to_collection, set_smooth, bbox_world,
    canonical_for, parent_to_bone,
)


def _import_by_ext(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".vrm":
        # VRM add-on registers import_scene.vrm (Blender 4.2+/5.x)
        if hasattr(bpy.ops.import_scene, "vrm"):
            bpy.ops.import_scene.vrm(filepath=path)
        else:
            raise RuntimeError(
                "VRM import requires the free 'VRM Add-on for Blender'. "
                "Install it (Edit > Preferences > Add-ons > Install > vrm-x.y.z.zip), "
                "or re-export the model as .glb/.fbx from VRoid Studio."
            )
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        raise ValueError(f"unsupported base-mesh format: {ext}")


def resolve_base_path(cfg):
    path = os.environ.get("V3_BASE_MODEL") or cfg["base_asset"]["path"]
    if not os.path.isabs(path):
        path = os.path.join(repo_root(), path)
    return path


def import_base(cfg):
    path = resolve_base_path(cfg)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Base anime mesh not found: {path}\n"
            "Provide an imported base (VRoid Studio .vrm export, or image-to-3D .glb) "
            "— see docs/CHARACTER_V3_ARCHITECTURE.md §2. "
            "Override path with V3_BASE_MODEL=<file>."
        )
    before_names = {o.name for o in bpy.data.objects}
    _import_by_ext(path)
    new_objs = [o for o in bpy.data.objects if o.name not in before_names]

    armatures = [o for o in new_objs if o.type == "ARMATURE"]
    meshes = [o for o in new_objs if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("base import produced no mesh objects")

    # drop non-character junk meshes (helper spheres, empties-with-geometry …)
    import re
    exclude = [p.lower() for p in cfg["base_asset"].get("exclude_mesh_patterns", [])]
    kept = []
    removed_names = set()
    for m in meshes:
        name_l = m.name.lower()
        has_vg = len(m.vertex_groups) > 0
        has_mat = len(m.material_slots) > 0 or len(m.data.materials) > 0
        explicit = any(re.search(p, name_l) for p in exclude)
        auto_junk = (not has_vg and not has_mat and len(m.data.vertices) < 100)
        if explicit or auto_junk:
            print(f"[v3] dropped junk mesh '{m.name}' (verts={len(m.data.vertices)})")
            removed_names.add(m.name)
            bpy.data.objects.remove(m, do_unlink=True)
        else:
            kept.append(m)
    meshes = kept
    # rebuild from live datablocks (never touch removed object references)
    new_objs = [o for o in bpy.data.objects if o.name not in before_names]
    if not meshes:
        raise RuntimeError("all meshes were filtered out as junk — check exclude_mesh_patterns")
    arm = armatures[0] if armatures else None
    if arm is None:
        # try a skinned parent
        for m in meshes:
            if m.parent and m.parent.type == "ARMATURE":
                arm = m.parent
                break
    if arm is None:
        raise RuntimeError("base import has no armature — a rigged humanoid is required")

    col = ensure_collection("Character")
    for obj in new_objs:
        link_to_collection(obj, col)
        if obj.type == "MESH":
            set_smooth(obj.data)
    print(f"[v3] imported {os.path.basename(path)}: {len(meshes)} meshes, "
          f"armature '{arm.name}' ({len(arm.data.bones)} bones)")
    return meshes, arm, new_objs


def normalize_scale_and_ground(meshes, cfg):
    """Scale the whole import to target height (evaluated bounds) and put feet at z=0.

    Only ROOT objects (no parent) are transformed so armature-parented meshes
    inherit exactly one copy of the scale — scaling parents and children both
    would double-transform skinned meshes."""
    target_h = cfg["base_asset"]["target_height_m"]

    def bbox_eval():
        import mathutils
        deps = bpy.context.evaluated_depsgraph_get()
        mn = mathutils.Vector((1e9, 1e9, 1e9))
        mx = mathutils.Vector((-1e9, -1e9, -1e9))
        for obj in meshes:
            ev = obj.evaluated_get(deps)
            me = ev.to_mesh()
            for v in me.vertices:
                p = ev.matrix_world @ v.co
                mn.x, mn.y, mn.z = min(mn.x, p.x), min(mn.y, p.y), min(mn.z, p.z)
                mx.x, mx.y, mx.z = max(mx.x, p.x), max(mx.y, p.y), max(mx.z, p.z)
            ev.to_mesh_clear()
        return mn, mx

    roots = [o for o in bpy.data.objects
             if o.parent is None and o.type in ("MESH", "ARMATURE", "EMPTY", "CURVE")]

    mn, mx = bbox_eval()
    height = mx.z - mn.z
    if height <= 0:
        raise RuntimeError("cannot measure base-mesh height")
    factor = target_h / height
    for obj in roots:
        obj.location = obj.location * factor
        obj.scale = obj.scale * factor

    mn, mx = bbox_eval()
    for obj in roots:
        obj.location.z -= mn.z
    mn2, mx2 = bbox_eval()
    print(f"[v3] normalized: height {height:.3f} -> {mx2.z - mn2.z:.3f} m, feet at z={mn2.z:.4f}")
    return factor


def normalize_rig(arm_obj, meshes, cfg):
    """Rename armature bones + matching vertex groups to the mixamorig contract."""
    if not cfg["rig"].get("rename_bones", True):
        print("[v3] rig rename disabled by config")
        return arm_obj
    renames = []
    kept = []
    prefix = cfg["rig"].get("canonical_prefix", "mixamorig:")
    for bone in arm_obj.data.bones:
        canon = canonical_for(bone.name)
        if canon:
            target = prefix + canon
            if target != bone.name:
                renames.append((bone.name, target))
        else:
            kept.append(bone.name)

    # two-phase rename to avoid collisions (e.g. 'Hips' <-> 'mixamorig:Hips')
    tmp = {}
    for old, new in renames:
        tmp[old] = f"__v3tmp__{new}"
        arm_obj.data.bones[old].name = tmp[old]
    for old, new in renames:
        arm_obj.data.bones[tmp[old]].name = new
        arm_obj.data.bones[new]["v3_original_name"] = old
        for mesh in meshes:
            vg = mesh.vertex_groups.get(tmp[old])
            if vg is not None:
                vg.name = new
    # vertex groups may still hold the ORIGINAL names (matched by deform name)
    for old, new in renames:
        for mesh in meshes:
            vg = mesh.vertex_groups.get(old)
            if vg is not None:
                vg.name = new

    print(f"[v3] rig: renamed {len(renames)} bones to mixamorig contract; "
          f"{len(kept)} kept as-is")
    if kept:
        print(f"[v3] kept bones: {', '.join(sorted(kept)[:12])}{' ...' if len(kept) > 12 else ''}")
    return arm_obj


def a_pose_report(arm_obj):
    """Informational check of the shoulder->arm direction (static pose only)."""
    import math
    arm_bone = arm_obj.data.bones.get("mixamorig:LeftArm") or arm_obj.data.bones.get("LeftArm")
    sh_bone = arm_obj.data.bones.get("mixamorig:LeftShoulder") or arm_obj.data.bones.get("LeftShoulder")
    if arm_bone is None:
        print("[v3] pose check: LeftArm bone not found — skipped")
        return
    head = arm_bone.head_local
    tail = arm_bone.tail_local
    d = tail - head
    if d.length < 1e-6:
        return
    drop = -d.z / d.length
    angle = math.degrees(math.asin(max(-1.0, min(1.0, drop))))
    kind = "A-pose" if 10 <= angle <= 70 else ("T-pose" if angle < 10 else "raised arms")
    print(f"[v3] pose check: upper arm drops {angle:.1f} deg from horizontal -> {kind}")
