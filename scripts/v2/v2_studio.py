"""
Character v2 — studio: cyclorama backdrop, cinematic lighting, turntable camera.
"""
import math
import bmesh
import bpy
from mathutils import Vector

from v2_common import ensure_collection, link_to_collection, mesh_from_bm, set_smooth


def build_cyclorama(cfg, lm, mats_unused=None):
    """Infinite cove: inward-facing dome + floor disc — the camera stays inside
    the backdrop at every azimuth (a rear wall blocked the 180° back view)."""
    col = ensure_collection("Studio")
    R = 5.6

    bm = bmesh.new()
    # dome (upper hemisphere, normals flipped inward)
    rings = []
    seg_u, seg_v = 32, 12
    for j in range(seg_v + 1):
        phi = (j / seg_v) * (math.pi / 2)  # 0 at zenith -> pi/2 at equator
        ring = []
        for i in range(seg_u):
            a = 2 * math.pi * i / seg_u
            ring.append(bm.verts.new((R * math.sin(phi) * math.sin(a),
                                      R * math.sin(phi) * math.cos(a),
                                      R * math.cos(phi))))
        rings.append(ring)
    for j in range(seg_v):
        for i in range(seg_u):
            ii = (i + 1) % seg_u
            bm.faces.new((rings[j][i], rings[j][ii], rings[j + 1][ii], rings[j + 1][i]))
    dome = mesh_from_bm(bm, "Studio_Cyclorama", col)
    set_smooth(dome.data)

    # floor disc
    bm = bmesh.new()
    ring = [bm.verts.new((R * math.sin(2 * math.pi * i / 48), R * math.cos(2 * math.pi * i / 48), 0))
            for i in range(48)]
    center = bm.verts.new((0, 0, 0))
    for i in range(48):
        bm.faces.new((center, ring[i], ring[(i + 1) % 48]))
    floor = mesh_from_bm(bm, "Studio_Floor", col)
    set_smooth(floor.data)
    mat = bpy_mat_floor()
    floor.data.materials.append(mat)
    dome.data.materials.append(mat)
    return dome


def bpy_mat_floor():
    import bpy
    mat = bpy.data.materials.new("MAT_Studio_Floor")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.21, 0.235, 0.285, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    return mat


def build_lighting(cfg, lm):
    s = cfg["studio"]
    k = lm["scale"]
    col = ensure_collection("Studio")

    def add_area(name, loc, target, energy, color, size):
        ld = bpy.data.lights.new(name + "_Data", type="AREA")
        ld.energy = energy * k
        ld.color = color
        ld.size = size * k
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector([c * k for c in loc])
        lo.rotation_euler = (Vector([c * k for c in target]) - lo.location).to_track_quat("-Z", "Y").to_euler()
        link_to_collection(lo, col)
        return lo

    add_area("Key_Light", (2.4, -2.6, 2.6), (0, 0, 1.1), s["key_energy"], (1.0, 0.96, 0.90), 2.2)
    add_area("Fill_Light", (-2.9, -2.0, 1.7), (0, 0, 1.0), s["fill_energy"], (0.72, 0.85, 1.0), 3.0)
    add_area("Rim_Light_L", (-1.9, 2.3, 2.2), (0, 0, 1.2), s["rim_energy"] * 0.55, (0.35, 0.78, 1.0), 1.5)
    add_area("Rim_Light_R", (2.0, 2.2, 1.9), (0, 0, 1.1), s["rim_energy"] * 0.45, (1.0, 0.62, 0.30), 1.5)
    # broad back fill so the 180° turnaround view is readable
    add_area("Back_Fill", (0.0, 3.1, 2.4), (0, 0, 1.0), s["rim_energy"] * 0.5, (0.85, 0.90, 1.0), 3.4)

    world = bpy.context.scene.world or bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.065, 0.09, 1.0)
        bg.inputs["Strength"].default_value = 0.8


def build_camera(cfg, lm):
    col = ensure_collection("Studio")
    cam_data = bpy.data.cameras.new("Pipeline_Camera_Data")
    cam = bpy.data.objects.new("Pipeline_Camera", cam_data)
    link_to_collection(cam, col)
    bpy.context.scene.camera = cam
    return cam


def aim_camera(cam, lm, view):
    """Aim the camera at the torso/head for a given view spec."""
    k = lm["scale"]
    az = math.radians(view["azimuth_deg"])
    el = math.radians(view["elevation_deg"])
    dist = view["distance_m"] * k
    closeup = "closeup" in view["file"]
    target = Vector((0, 0, (1.45 if closeup else 0.97) * k))
    cam.location = target + Vector((
        dist * math.sin(az) * math.cos(el),
        -dist * math.cos(az) * math.cos(el),
        dist * math.sin(el) + (0.25 * k if closeup else 0.18 * k),
    ))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = view["focal_mm"]
    cam.data.dof.use_dof = closeup
    if closeup:
        cam.data.dof.focus_distance = (target - cam.location).length
        cam.data.dof.aperture_fstop = 4.0


def build_studio(cfg, lm):
    build_cyclorama(cfg, lm)
    build_lighting(cfg, lm)
    cam = build_camera(cfg, lm)
    print("[v2] studio ready")
    return cam
