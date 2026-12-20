"""
Phase 4: Cinematic multi-point lighting, studio backdrop, DOF camera tuning,
and verification keyframe PNG export (Frames 1, 30, 60, 120).
"""
import os
import bpy
import bmesh
from mathutils import Vector, Matrix
from phase1_base_rig import ensure_collection, link_to_collection, set_smooth


def build_studio_lighting_and_backdrop():
    col = ensure_collection("Studio")

    # Dark studio world for leather specular sheen & spike rim highlights
    world = bpy.context.scene.world or bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.052, 0.070, 1.0)
        bg.inputs["Strength"].default_value = 0.7

    # Floor disc
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=6.0, segments=48)
    floor_mesh = bpy.data.meshes.new("Studio_Floor_Mesh")
    bm.to_mesh(floor_mesh)
    bm.free()
    set_smooth(floor_mesh)
    floor_obj = bpy.data.objects.new("Studio_Floor", floor_mesh)
    mat_f = bpy.data.materials.new("MAT_Studio_Floor")
    mat_f.use_nodes = True
    bsdf = mat_f.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.08, 0.09, 0.11, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    floor_obj.data.materials.append(mat_f)
    link_to_collection(floor_obj, col)

    def add_area(name, loc, target, energy, color, size):
        ld = bpy.data.lights.new(name + "_Data", type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        link_to_collection(lo, col)
        return lo

    # Three-point + cyan/amber rim setup
    add_area("Key_Light", (2.6, -2.8, 2.7), (0, 0, 1.1), 220.0, (1.0, 0.96, 0.90), 2.0)
    add_area("Fill_Light", (-3.0, -2.1, 1.8), (0, 0, 1.0), 85.0, (0.72, 0.85, 1.0), 2.8)
    add_area("Rim_Light_L", (-1.8, 2.4, 2.2), (0, 0, 1.2), 190.0, (0.35, 0.78, 1.0), 1.4)
    add_area("Rim_Light_R", (1.9, 2.3, 1.9), (0, 0, 1.1), 160.0, (1.0, 0.62, 0.30), 1.4)

    # Enable subtle DOF on camera
    cam = bpy.context.scene.camera
    if cam and cam.type == "CAMERA":
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = (Vector((0, 0, 1.05)) - cam.location).length
        cam.data.dof.aperture_fstop = 4.0


def export_verification_previews(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 540
    scene.render.resolution_y = 960

    targets = [
        (1, "preview_01_rest.png"),
        (30, "preview_02_mid.png"),
        (60, "preview_03_apex.png"),
        (120, "preview_04_loop.png"),
    ]
    for frame, fname in targets:
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)


def run_phase4(out_dir=None):
    build_studio_lighting_and_backdrop()
    if out_dir:
        export_verification_previews(out_dir)
