"""
Character v2 — base humanoid import:
- loads the CC0 MPFB2-generated base (assets/hero_base_body.glb): body + eyes +
  52-bone mixamorig rig with painted weights
- appends utility bones (jacket tails, waist chain chains) to the armature
- assigns v2 skin / eye materials
"""
import os
import bpy
from mathutils import Vector

from v2_common import (
    ensure_collection, link_to_collection, set_smooth, body_landmarks, mesh_from_bm,
)


def import_base_body(cfg):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(root, cfg["base_asset"]["path"])
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Base body asset not found: {path}\n"
            "Generate it with MPFB2 (see docs/CHARACTER_V2_ARCHITECTURE.md §1) "
            "or restore assets/hero_base_body.glb from git."
        )
    bpy.ops.import_scene.gltf(filepath=path)
    body = arm = None
    eyes = []
    for obj in bpy.data.objects:
        if obj.type == "ARMATURE":
            arm = obj
        elif obj.type == "MESH" and obj.name.lower().startswith("hero_eye"):
            eyes.append(obj)
        elif obj.type == "MESH" and body is None:
            body = obj
    if body is None or arm is None:
        raise RuntimeError("GLB import did not produce a body mesh + armature")
    body.name = "Hero_Body_Base"
    arm.name = "Hero_Rig_Mixamo"
    arm.data.name = "Hero_Rig_Mixamo_Data"
    # push the eyeballs deeper into the sockets (first-pass render showed them
    # bulging past the brow) and fractionally down
    k = cfg["base_asset"]["target_height_m"] / 1.82
    for eye in eyes:
        eye.location.y += 0.022 * k
        eye.location.z -= 0.005 * k
    col = ensure_collection("Character")
    for obj in [body, arm] + eyes:
        link_to_collection(obj, col)
    set_smooth(body.data)
    return body, arm, eyes


def add_utility_bones(arm_obj, cfg):
    """Append jacket-tail and chain bones (names identical to the v1 contract)."""
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones

    def add_bone(name, head, tail, parent, connect=False):
        if name in eb:
            return eb[name]
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        b.parent = eb[parent]
        b.use_connect = connect
        return b

    k = cfg["base_asset"]["target_height_m"] / 1.82
    extra = cfg["armature_extra_bones"]
    for name in ("jacket_tail_left", "jacket_tail_right"):
        head, tail = extra[name]
        add_bone(name, [c * k for c in head], [c * k for c in tail], "mixamorig:Hips")

    ax, ay = extra["chain_x"] * k, extra["chain_y"] * k
    az = extra["chain_anchor_z"] * k
    seg = extra["chain_segment_len"] * k
    for side, s in (("left", 1.0), ("right", -1.0)):
        prev = "mixamorig:Hips"
        for i in range(1, 5):
            bname = f"chain_{side}_{i:02d}"
            head = (ax * s, ay, az - (i - 1) * seg)
            tail = (ax * s + 0.008 * s, ay, az - i * seg)
            add_bone(bname, head, tail, prev, i > 1)
            prev = bname
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def assign_base_materials(body, eyes, arm, mats):
    import bmesh
    from mathutils import Matrix
    body.data.materials.clear()
    body.data.materials.append(mats["MAT_Skin_Hero"])
    col = ensure_collection("Character")
    for eye in eyes:
        eye.data.materials.clear()
        eye.data.materials.append(mats["MAT_Eye_Sclera"])
        # iris + pupil discs seated on the eyeball front (-y is forward)
        xs = [v.co.x for v in eye.data.vertices]
        ys = [v.co.y for v in eye.data.vertices]
        zs = [v.co.z for v in eye.data.vertices]
        r = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) / 2
        c = eye.matrix_world @ __import__('mathutils').Vector(((max(xs) + min(xs)) / 2,
                                                              (max(ys) + min(ys)) / 2,
                                                              (max(zs) + min(zs)) / 2))
        for name, mat, rad, depth in (("Iris", mats["MAT_Eye_Iris"], r * 0.48, r * 0.92),
                                      ("Pupil", mats["MAT_Eye_Pupil"], r * 0.21, r * 1.01)):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=18, radius1=rad, radius2=rad,
                                  depth=r * 0.06,
                                  matrix=Matrix.Translation(c + (eye.matrix_world.to_3x3() @ __import__('mathutils').Vector((0, -depth, 0))))
                                  @ Matrix.Rotation(-1.5708, 4, "X"))
            disc = mesh_from_bm(bm, f"{eye.name}_{name}", col, mat)
            disc.parent = eye
            disc.matrix_parent_inverse = eye.matrix_world.inverted()
        # move the whole eye assembly with the head bone (rigid parenting)
        for obj in [eye] + [o for o in bpy.data.objects if o.name.startswith(eye.name + "_")]:
            from v2_common import parent_to_bone
            parent_to_bone(obj, arm, "mixamorig:Head")


def build_base(cfg, mats):
    body, arm, eyes = import_base_body(cfg)
    add_utility_bones(arm, cfg)
    assign_base_materials(body, eyes, arm, mats)
    lm = body_landmarks(body)
    print(f"[v2] base ready: height={lm['height']:.3f}m bones={len(arm.data.bones)}")
    return body, arm, eyes, lm
