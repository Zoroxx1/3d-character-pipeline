"""
Character v3 — accessory anchoring (config-driven). Accessories are IMPORTED
assets or objects already present in the base model; this module only parents
them to rig bones. Nothing is sculpted from math.
"""
import os

import bpy

from v3_common import repo_root, ensure_collection, link_to_collection, parent_to_bone, canonical_for


def _import_file(path):
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        raise ValueError(f"unsupported accessory format: {ext}")
    return [o for o in bpy.data.objects if o not in before]


def anchor_accessories(cfg, arm_obj):
    items = cfg.get("accessories", [])
    if not items:
        print("[v3] accessories: none configured (fill config_v3.json after reference review)")
        return []
    col = ensure_collection("Accessories")
    done = []
    for item in items:
        objs = []
        if item.get("source_file"):
            path = item["source_file"]
            if not os.path.isabs(path):
                path = os.path.join(repo_root(), path)
            objs = _import_file(path)
            for o in objs:
                link_to_collection(o, col)
        elif item.get("target_object"):
            found = bpy.data.objects.get(item["target_object"])
            if found is None:
                print(f"[v3] accessory '{item.get('name')}': target object "
                      f"'{item['target_object']}' not found — skipped")
                continue
            objs = [found]

        bone_name = item.get("bone", "mixamorig:Head")
        canon = canonical_for(bone_name) or bone_name
        if arm_obj.data.bones.get(canon) is None:
            # allow raw names too
            canon = bone_name if arm_obj.data.bones.get(bone_name) else None
            if canon is None:
                print(f"[v3] accessory '{item.get('name')}': bone '{item['bone']}' not found — skipped")
                continue

        from mathutils import Matrix, Vector, Euler
        loc = Vector(item.get("location", [0, 0, 0]))
        rot = Euler([float(a) for a in item.get("rotation_euler", [0, 0, 0])])
        scl = item.get("scale", 1.0)
        extra = Matrix.Translation(loc) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal((scl, scl, scl, 1.0))
        for o in objs:
            world = arm_obj.matrix_world @ arm_obj.data.bones[canon].matrix_local @ extra
            parent_to_bone(o, arm_obj, canon, world_matrix=world)
        done.append(item.get("name", "?"))
    print(f"[v3] accessories anchored: {', '.join(done) if done else 'none'}")
    return done
