"""
Phase 1: Base rig instantiation (Mixamo-compatible humanoid armature),
clean stylized male base topology, baseline lighting, and camera setup.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(coll):
            coll.remove(item, do_unlink=True)


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_smooth(mesh):
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def create_mixamo_armature(col):
    arm_data = bpy.data.armatures.new("Hero_Rig_Mixamo_Data")
    arm_obj = bpy.data.objects.new("Hero_Rig_Mixamo", arm_data)
    link_to_collection(arm_obj, col)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent_name=None, connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent_name and parent_name in eb:
            b.parent = eb[parent_name]
            b.use_connect = connect
        return b

    # Spine & Head (total height ~1.80 m)
    add_bone("mixamorig:Hips", (0.0, 0.0, 0.96), (0.0, 0.0, 1.08))
    add_bone("mixamorig:Spine", (0.0, 0.0, 1.08), (0.0, 0.0, 1.24), "mixamorig:Hips", True)
    add_bone("mixamorig:Spine1", (0.0, 0.0, 1.24), (0.0, 0.0, 1.38), "mixamorig:Spine", True)
    add_bone("mixamorig:Spine2", (0.0, 0.0, 1.38), (0.0, 0.0, 1.50), "mixamorig:Spine1", True)
    add_bone("mixamorig:Neck", (0.0, 0.0, 1.50), (0.0, 0.0, 1.59), "mixamorig:Spine2", True)
    add_bone("mixamorig:Head", (0.0, 0.0, 1.59), (0.0, 0.0, 1.80), "mixamorig:Neck", True)

    # Arms (A-pose slight downward angle for clean deformation)
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        add_bone(f"mixamorig:{side}Shoulder", (0.05 * s, 0.0, 1.46), (0.19 * s, 0.0, 1.45), "mixamorig:Spine2", False)
        add_bone(f"mixamorig:{side}Arm", (0.19 * s, 0.0, 1.45), (0.44 * s, 0.0, 1.29), f"mixamorig:{side}Shoulder", True)
        add_bone(f"mixamorig:{side}ForeArm", (0.44 * s, 0.0, 1.29), (0.66 * s, -0.02, 1.12), f"mixamorig:{side}Arm", True)
        add_bone(f"mixamorig:{side}Hand", (0.66 * s, -0.02, 1.12), (0.76 * s, -0.03, 1.05), f"mixamorig:{side}ForeArm", True)

    # Legs
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        add_bone(f"mixamorig:{side}UpLeg", (0.10 * s, 0.0, 0.94), (0.105 * s, 0.0, 0.50), "mixamorig:Hips", False)
        add_bone(f"mixamorig:{side}Leg", (0.105 * s, 0.0, 0.50), (0.105 * s, 0.02, 0.08), f"mixamorig:{side}UpLeg", True)
        add_bone(f"mixamorig:{side}Foot", (0.105 * s, 0.02, 0.08), (0.105 * s, -0.10, 0.02), f"mixamorig:{side}Leg", True)
        add_bone(f"mixamorig:{side}ToeBase", (0.105 * s, -0.10, 0.02), (0.105 * s, -0.18, 0.015), f"mixamorig:{side}Foot", True)

    # Jacket tail bones for secondary inertia
    add_bone("jacket_tail_left", (0.15, 0.08, 0.98), (0.17, 0.11, 0.78), "mixamorig:Hips", False)
    add_bone("jacket_tail_right", (-0.15, 0.08, 0.98), (-0.17, 0.11, 0.78), "mixamorig:Hips", False)

    # Utility chain bone chains (anchored at waist/belt loops)
    for side, s in (("left", 1.0), ("right", -1.0)):
        prev = "mixamorig:Hips"
        x0 = 0.215 * s
        y0 = -0.02
        z0 = 0.97
        seg = 0.075
        for i in range(1, 5):
            head = (x0, y0, z0 - (i - 1) * seg)
            tail = (x0 + 0.008 * s, y0, z0 - i * seg)
            bname = f"chain_{side}_{i:02d}"
            add_bone(bname, head, tail, prev, i > 1)
            prev = bname

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_obj.show_in_front = True
    arm_data.display_type = "OCTAHEDRAL"
    return arm_obj


def add_capsule_part(bm, p0, p1, r0, r1, segs=16, rings=5):
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-5:
        return []
    z_dir = axis.normalized()
    ref = Vector((0.0, 1.0, 0.0)) if abs(z_dir.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring_verts = []
    for i in range(rings + 1):
        t = i / rings
        pos = v0.lerp(v1, t)
        r = r0 * (1.0 - t) + r1 * t
        row = []
        for j in range(segs):
            ang = 2.0 * math.pi * j / segs
            offset = (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * r
            row.append(bm.verts.new(pos + offset))
        ring_verts.append(row)

    for i in range(rings):
        for j in range(segs):
            jn = (j + 1) % segs
            bm.faces.new((ring_verts[i][j], ring_verts[i][jn], ring_verts[i + 1][jn], ring_verts[i + 1][j]))

    # End caps
    c0 = bm.verts.new(v0 - z_dir * (r0 * 0.35))
    c1 = bm.verts.new(v1 + z_dir * (r1 * 0.35))
    for j in range(segs):
        jn = (j + 1) % segs
        bm.faces.new((ring_verts[0][jn], ring_verts[0][j], c0))
        bm.faces.new((ring_verts[-1][j], ring_verts[-1][jn], c1))
    return ring_verts


def build_base_body(arm_obj, col):
    bm = bmesh.new()
    # Head & neck
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=0.105, matrix=Matrix(((1, 0, 0, 0), (0, 1.08, 0, -0.01), (0, 0, 1.25, 1.69), (0, 0, 0, 1))))
    add_capsule_part(bm, (0, 0, 1.49), (0, 0, 1.60), 0.062, 0.056, 16, 3)

    # Hands & wrists (exposed)
    for s in (1.0, -1.0):
        add_capsule_part(bm, (0.64 * s, -0.02, 1.135), (0.76 * s, -0.03, 1.045), 0.036, 0.030, 12, 3)
        add_capsule_part(bm, (0.44 * s, 0.0, 1.29), (0.65 * s, -0.02, 1.13), 0.044, 0.034, 14, 4)

    # Stylized hair volume
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.112, matrix=Matrix(((1, 0, 0, 0), (0, 1.14, 0, 0.01), (0, 0, 0.95, 1.75), (0, 0, 0, 1))))

    mesh = bpy.data.meshes.new("Hero_Body_Base_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)

    obj = bpy.data.objects.new("Hero_Body_Base", mesh)
    link_to_collection(obj, col)

    # Parent to armature with rigid bone grouping for head/neck/hands
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj
    vg_head = obj.vertex_groups.new(name="mixamorig:Head")
    vg_lhand = obj.vertex_groups.new(name="mixamorig:LeftHand")
    vg_rhand = obj.vertex_groups.new(name="mixamorig:RightHand")
    for v in mesh.vertices:
        if v.co.z > 1.48:
            vg_head.add([v.index], 1.0, "REPLACE")
        elif v.co.x > 0.35:
            vg_lhand.add([v.index], 1.0, "REPLACE")
        elif v.co.x < -0.35:
            vg_rhand.add([v.index], 1.0, "REPLACE")
    return obj


def setup_baseline_scene(col):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 120
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280

    # Camera framing full character (head-to-toe)
    cam_data = bpy.data.cameras.new("Pipeline_Camera_Data")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new("Pipeline_Camera", cam_data)
    cam_obj.location = Vector((1.65, -3.55, 1.18))
    target = Vector((0.0, 0.0, 0.96))
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cam_obj, col)
    scene.camera = cam_obj
    return cam_obj


def run_phase1():
    clear_scene()
    col_char = ensure_collection("Character")
    col_env = ensure_collection("Studio")
    arm_obj = create_mixamo_armature(col_char)
    body_obj = build_base_body(arm_obj, col_char)
    cam_obj = setup_baseline_scene(col_env)
    return arm_obj, body_obj, cam_obj
