"""
Character v3 — shared helpers. bpy is used ONLY for pipeline mechanics
(import / normalize / materials / anchoring / studio / render); never for
generating character geometry from math (iron rule #1).
"""
import json
import os

import bpy


def repo_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_config():
    with open(os.path.join(repo_root(), "config_v3.json")) as f:
        return json.load(f)


def clear_scene():
    """Manual clear — NOT read_factory_settings (that would unregister add-ons
    like the VRM importer)."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block_list in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                       bpy.data.cameras, bpy.data.lights):
        for block in list(block_list):
            if block.users == 0:
                block_list.remove(block)


def ensure_collection(name):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll


def link_to_collection(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def set_smooth(mesh):
    for poly in mesh.polygons:
        poly.use_smooth = True


def eval_verts(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    return [v.co.copy() for v in ev.to_mesh().vertices]


def bbox_world(objs):
    import mathutils
    mn = mathutils.Vector((1e9, 1e9, 1e9))
    mx = mathutils.Vector((-1e9, -1e9, -1e9))
    for obj in objs:
        for corner in obj.bound_box:
            p = obj.matrix_world @ mathutils.Vector(corner)
            mn.x, mn.y, mn.z = min(mn.x, p.x), min(mn.y, p.y), min(mn.z, p.z)
            mx.x, mx.y, mx.z = max(mx.x, p.x), max(mx.y, p.y), max(mx.z, p.z)
    return mn, mx


# ---------------------------------------------------------------- bone contract
# canonical mixamorig name -> accepted alternates (normalized: lowercase,
# non-alphanumerics stripped, common prefixes stripped)

_PREFIXES = ("mixamorig", "j_bip_c", "j_bip", "j_sec", "bip001", "bip", "bone")


def _norm(name):
    key = "".join(ch for ch in name.lower() if ch.isalnum())
    for pref in _PREFIXES:
        p = "".join(ch for ch in pref if ch.isalnum())
        if key.startswith(p) and len(key) > len(p):
            key = key[len(p):]
    # unify left/right/center markers
    key = key.replace("left", "l").replace("right", "r").replace("center", "c")
    return key


CANONICAL_BONES = {
    "Hips": ["hips", "pelvis", "c_hips"],
    "Spine": ["spine", "c_spine"],
    "Spine1": ["spine1", "chest", "spine01", "c_chest"],
    "Spine2": ["spine2", "upperchest", "spine02", "c_upperchest"],
    "Neck": ["neck", "c_neck"],
    "Head": ["head", "c_head"],
    "LeftShoulder": ["lshoulder", "shoulderl", "l_shoulder"],
    "LeftArm": ["larm", "arml", "upperarml", "l_upperarm"],
    "LeftForeArm": ["lforearm", "forearml", "lowerarml", "l_lowerarm"],
    "LeftHand": ["lhand", "handl", "l_hand"],
    "RightShoulder": ["rshoulder", "shoulderr", "r_shoulder"],
    "RightArm": ["rarm", "armr", "upperarmr", "r_upperarm"],
    "RightForeArm": ["rforearm", "forearmr", "lowerarmr", "r_lowerarm"],
    "RightHand": ["rhand", "handr", "r_hand"],
    "LeftUpLeg": ["lupleg", "uplegl", "thighl", "l_thigh", "upperlegl", "l_upperleg"],
    "LeftLeg": ["lleg", "legl", "calfl", "l_calf", "shinl", "l_shin", "lowerlegl"],
    "LeftFoot": ["lfoot", "footl", "l_foot"],
    "LeftToeBase": ["ltoebase", "toebasel", "l_toebase", "toel", "l_toe"],
    "RightUpLeg": ["rupleg", "thighr", "r_thigh", "upperlegr", "r_upperleg"],
    "RightLeg": ["rleg", "legr", "calfr", "r_calf", "shinr", "r_shin", "lowerlegr"],
    "RightFoot": ["rfoot", "footr", "r_foot"],
    "RightToeBase": ["rtoebase", "toebaser", "r_toebase", "toer", "r_toe"],
}
_FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
for _side, _s in (("Left", "l"), ("Right", "r")):
    for _f in _FINGERS:
        for _i in (1, 2, 3):
            _canon = f"{_side}Hand{_f}{_i}"
            CANONICAL_BONES[_canon] = [
                f"{_s}{_f.lower()}{_i}", f"{_f.lower()}{_i}{_s}",
                f"{_s}_{_f.lower()}{_i}", f"{_s}f{_f[0].lower()}{_i}",
                f"{_s}_{_f.lower()}_{_i}", f"{_f.lower()}{_s}{_i}",
            ]

ALIAS_TO_CANONICAL = {}
for _canon, _alts in CANONICAL_BONES.items():
    ALIAS_TO_CANONICAL[_norm(_canon)] = _canon
    for _a in _alts:
        ALIAS_TO_CANONICAL[_norm(_a)] = _canon


def canonical_for(bone_name):
    return ALIAS_TO_CANONICAL.get(_norm(bone_name))


def parent_to_bone(obj, arm_obj, bone_name, world_matrix=None):
    """Rigid bone parenting that preserves world position (tail-space safe)."""
    from mathutils import Matrix
    bone = arm_obj.data.bones.get(bone_name)
    if bone is None:
        raise KeyError(f"bone not found: {bone_name}")
    saved = obj.matrix_world.copy() if world_matrix is None else world_matrix
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    # bone parent space is the bone TAIL; compensate for it explicitly
    tail = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
    obj.matrix_parent_inverse = tail.inverted()
    obj.matrix_world = saved
