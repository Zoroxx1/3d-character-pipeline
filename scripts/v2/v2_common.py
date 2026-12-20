"""
Character v2 — shared helpers: collections, mesh utilities, landmark measurement,
tail-space bone parenting, and deterministic binding helpers.
"""
import math
import random
import bmesh
import bpy
from mathutils import Vector, Matrix


# ---------------------------------------------------------------- collections

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                 bpy.data.cameras, bpy.data.lights, bpy.data.node_groups):
        for item in list(coll):
            try:
                coll.remove(item, do_unlink=True)
            except Exception:
                pass


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_smooth(mesh):
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


# ---------------------------------------------------------------- mesh utils

def mesh_from_bm(bm, name, col, mat=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        mesh.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def add_surface_modifiers(obj, thickness=0.012, bevel=0.0022, subsurf=1,
                          shrink_target=None, shrink_offset=0.0):
    """Standard garment stack: shrinkwrap -> solidify -> bevel -> subsurf."""
    if shrink_target is not None:
        sw = obj.modifiers.new("Fit", "SHRINKWRAP")
        sw.target = shrink_target
        sw.wrap_method = "NEAREST_SURFACEPOINT"
        sw.wrap_mode = "OUTSIDE_SURFACE"
        sw.offset = shrink_offset
    if thickness > 0:
        so = obj.modifiers.new("Thickness", "SOLIDIFY")
        so.thickness = thickness
        so.offset = -1.0
    if bevel > 0:
        bv = obj.modifiers.new("EdgeSoft", "BEVEL")
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = "ANGLE"
        bv.angle_limit = math.radians(40)
    if subsurf > 0:
        ss = obj.modifiers.new("Smooth", "SUBSURF")
        ss.levels = subsurf
        ss.render_levels = subsurf


def grid_bm(nx, ny, fn):
    """Build an open grid surface; fn(u, v) -> Vector, u,v in 0..1."""
    bm = bmesh.new()
    rows = []
    for j in range(ny + 1):
        v = j / ny
        row = [bm.verts.new(fn(i / nx, v)) for i in range(nx + 1)]
        rows.append(row)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
    return bm


def tube_bm(path, radius_fn, segs=20):
    """Closed tube swept along a polyline path; radius_fn(t) -> radius."""
    bm = bmesh.new()
    rings = []
    n = len(path) - 1
    for k, p in enumerate(path):
        t = k / n
        tangent = (path[min(k + 1, n)] - path[max(k - 1, 0)]).normalized()
        ref = Vector((0, 1, 0)) if abs(tangent.y) < 0.9 else Vector((1, 0, 0))
        x_dir = ref.cross(tangent).normalized()
        y_dir = tangent.cross(x_dir).normalized()
        r = radius_fn(t)
        ring = []
        for s in range(segs):
            a = 2 * math.pi * s / segs
            ring.append(bm.verts.new(p + (x_dir * math.cos(a) + y_dir * math.sin(a)) * r))
        rings.append(ring)
    for k in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[k][s], rings[k][sn], rings[k + 1][sn], rings[k + 1][s]))
    # end caps
    c0 = bm.verts.new(path[0] - (path[1] - path[0]).normalized() * radius_fn(0) * 0.5)
    c1 = bm.verts.new(path[-1] + (path[-1] - path[-2]).normalized() * radius_fn(1) * 0.5)
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((rings[0][sn], rings[0][s], c0))
        bm.faces.new((rings[-1][s], rings[-1][sn], c1))
    return bm


# ---------------------------------------------------------------- landmarks

def eval_verts(obj):
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    me = ev.to_mesh()
    verts = [obj.matrix_world @ v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    return verts


def body_landmarks(body):
    """Measure key body anchors from the evaluated base mesh. Height-normalized."""
    vs = eval_verts(body)
    zs = [v.z for v in vs]
    h = max(zs) - min(zs)
    k = h / 1.82  # scale factor vs nominal
    lm = {"height": h, "scale": k, "zmin": min(zs), "zmax": max(zs)}

    def band_stats(z_lo, z_hi, name):
        sel = [v for v in vs if z_lo <= v.z <= z_hi]
        if not sel:
            return None
        xs = [abs(v.x) for v in sel]
        ys = [v.y for v in sel]
        lm[name + "_r"] = max(xs) if xs else 0.0
        lm[name + "_yfront"] = min(ys) if ys else 0.0
        lm[name + "_yback"] = max(ys) if ys else 0.0

    band_stats(1.38 * k, 1.46 * k, "chest")
    band_stats(1.16 * k, 1.24 * k, "mid")
    band_stats(1.02 * k, 1.10 * k, "waist")
    band_stats(0.88 * k, 0.96 * k, "hip")
    band_stats(1.52 * k, 1.60 * k, "neck")
    band_stats(0.02 * k, 0.10 * k, "ankle")

    lm["crown_z"] = max(zs)
    lm["eye_z"] = lm["crown_z"] - 0.112 * k
    lm["chin_z"] = lm["crown_z"] - 0.235 * k
    lm["shoulder_z"] = 1.44 * k
    lm["waist_z"] = 1.06 * k
    lm["hip_z"] = 0.94 * k
    lm["knee_z"] = 0.50 * k

    head = [v for v in vs if v.z > lm["chin_z"]]
    lm["face_front_y"] = min(v.y for v in head)

    # arm line per side: hand centroid -> shoulder anchor
    for side, s in (("l", 1.0), ("r", -1.0)):
        arm_vs = [v for v in vs if v.x * s > 0.20 * k]
        hand_vs = [v for v in arm_vs if v.x * s > 0.42 * k]
        hand = sum((v for v in hand_vs), Vector()) / max(len(hand_vs), 1)
        lm["hand_" + side] = hand
        lm["shoulder_" + side] = Vector((0.175 * k * s, 0.0, lm["shoulder_z"]))
        d = (hand - lm["shoulder_" + side])
        lm["elbow_" + side] = lm["shoulder_" + side] + d * 0.48
        lm["wrist_" + side] = lm["shoulder_" + side] + d * 0.86

    # feet
    for side, s in (("l", 1.0), ("r", -1.0)):
        foot = [v for v in vs if v.z < 0.09 * k and v.x * s > 0.02]
        if foot:
            lm["foot_" + side] = sum((v for v in foot), Vector()) / len(foot)
            lm["foot_len_" + side] = max(v.y for v in foot) - min(v.y for v in foot)
        else:
            lm["foot_" + side] = Vector((0.105 * k * s, -0.04, 0.05))
            lm["foot_len_" + side] = 0.26 * k
    return lm


# ---------------------------------------------------------------- rig utils

def bone_parent_inverse(arm_obj, bone):
    """Inverse of the bone *tail* space (Blender bone parenting attaches at the tail)."""
    tail_space = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
    return tail_space.inverted()


def parent_to_bone(obj, arm_obj, bone_name, world_matrix=None):
    bone = arm_obj.data.bones[bone_name]
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = bone_parent_inverse(arm_obj, bone)
    if world_matrix is not None:
        obj.matrix_world = world_matrix


def bind_by_height_and_side(obj, arm_obj):
    """Fallback weight scheme for garment pieces (v1 proven)."""
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj
    bone_names = [b.name for b in arm_obj.data.bones]
    groups = {n: obj.vertex_groups.new(name=n) for n in bone_names}
    for v in obj.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        if abs(x) > 0.20 and z > 1.02:
            side = "Left" if x > 0 else "Right"
            if abs(x) < 0.44:
                groups[f"mixamorig:{side}Arm"].add([v.index], 1.0, "REPLACE")
            else:
                groups[f"mixamorig:{side}ForeArm"].add([v.index], 1.0, "REPLACE")
        elif z >= 1.38:
            groups["mixamorig:Spine2"].add([v.index], 1.0, "REPLACE")
        elif z >= 1.22:
            groups["mixamorig:Spine1"].add([v.index], 1.0, "REPLACE")
        elif z >= 1.06:
            groups["mixamorig:Spine"].add([v.index], 1.0, "REPLACE")
        elif z >= 0.90:
            groups["mixamorig:Hips"].add([v.index], 1.0, "REPLACE")
        else:
            side = "Left" if x >= 0 else "Right"
            if z >= 0.50:
                groups[f"mixamorig:{side}UpLeg"].add([v.index], 1.0, "REPLACE")
            elif z >= 0.12:
                groups[f"mixamorig:{side}Leg"].add([v.index], 1.0, "REPLACE")
            else:
                groups[f"mixamorig:{side}Foot"].add([v.index], 1.0, "REPLACE")


def bind_tails(obj, arm_obj, blend_z=(1.02, 0.90)):
    """Coat-tail panels: bottom rows -> jacket_tail bones, blending up to Hips."""
    bind_by_height_and_side(obj, arm_obj)
    for name in ("jacket_tail_left", "jacket_tail_right"):
        if name not in obj.vertex_groups:
            obj.vertex_groups.new(name=name)
    top_z, bot_z = blend_z
    for v in obj.data.vertices:
        t = max(0.0, min(1.0, (top_z - v.co.z) / (top_z - bot_z)))
        if t <= 0:
            continue
        name = "jacket_tail_left" if v.co.x >= 0 else "jacket_tail_right"
        obj.vertex_groups[name].add([v.index], t * 0.9, "REPLACE")
        for gname in ("mixamorig:Hips",):
            vg = obj.vertex_groups.get(gname)
            if vg:
                vg.add([v.index], 1.0 - t * 0.9, "REPLACE")


def seeded_rng(seed):
    return random.Random(seed)
