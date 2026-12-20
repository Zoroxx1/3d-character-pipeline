"""
Character v3 — studio (infinite cove, toon-friendly flat lighting) + camera rig.
"""
import math

import bpy
from mathutils import Vector

from v3_common import ensure_collection, link_to_collection


def build_cove(cfg, lm_h):
    """Inward-facing dome + floor: camera stays inside at every azimuth."""
    col = ensure_collection("Studio")
    R = cfg["studio"].get("dome_radius_m", 5.6)
    import bmesh
    bm = bmesh.new()
    seg_u, seg_v = 32, 12
    rings = []
    for j in range(seg_v + 1):
        phi = (j / seg_v) * (math.pi / 2)   # 0 zenith -> pi/2 equator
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
    for j in range(seg_v):
        for i in range(seg_u):
            pass
    me = bpy.data.meshes.new("Studio_Cove")
    bm.to_mesh(me)
    bm.free()
    dome = bpy.data.objects.new("Studio_Cove", me)
    link_to_collection(dome, col)
    for p in me.polygons:
        p.use_smooth = True

    bm = bmesh.new()
    ring = [bm.verts.new((R * math.sin(2 * math.pi * i / 48), R * math.cos(2 * math.pi * i / 48), 0))
            for i in range(48)]
    center = bm.verts.new((0, 0, 0))
    for i in range(48):
        bm.faces.new((center, ring[i], ring[(i + 1) % 48]))
    fme = bpy.data.meshes.new("Studio_Floor")
    bm.to_mesh(fme)
    bm.free()
    floor = bpy.data.objects.new("Studio_Floor", fme)
    link_to_collection(floor, col)

    mat = bpy.data.materials.new("MAT_V3_Studio")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bg = cfg["studio"]["bg_color"]
    bsdf.inputs["Base Color"].default_value = (*bg, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.9
    me.materials.append(mat)
    fme.materials.append(mat)

    world = bpy.context.scene.world or bpy.data.worlds.new("V3_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    wbg = world.node_tree.nodes.get("Background")
    if wbg:
        wbg.inputs["Color"].default_value = (*bg, 1.0)
        wbg.inputs["Strength"].default_value = cfg["studio"].get("world_strength", 1.0)
    print("[v3] studio cove ready")


def _add_area(name, loc, target, energy, color, size):
    col = ensure_collection("Studio")
    ld = bpy.data.lights.new(name + "_Data", type="AREA")
    ld.energy = energy
    ld.color = color
    ld.size = size
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
    link_to_collection(lo, col)
    return lo


def build_lighting(cfg, lm_h):
    s = cfg["studio"]
    h = lm_h
    # flat, even toon lighting (calibrated for Standard view transform — do not
    # raise without re-checking clipping: lit faces should show TEXTURE, not white)
    _add_area("V3_Key", (1.9, -2.4, 2.1), (0, 0, h * 0.62), s["key_energy"] * 85, (1.0, 0.97, 0.93), 2.6)
    _add_area("V3_Fill", (-2.2, -1.9, 1.5), (0, 0, h * 0.58), s["fill_energy"] * 60, (0.88, 0.93, 1.0), 3.2)
    _add_area("V3_Rim_L", (-1.7, 2.0, 1.9), (0, 0, h * 0.62), s["rim_energy"] * 45, (0.72, 0.85, 1.0), 1.9)
    _add_area("V3_Rim_R", (1.8, 1.9, 1.7), (0, 0, h * 0.58), s["rim_energy"] * 45, (1.0, 0.85, 0.72), 1.9)
    print("[v3] studio lighting ready")


def build_camera(cfg, lm_h):
    col = ensure_collection("Studio")
    cam_data = bpy.data.cameras.new("V3_Camera_Data")
    cam = bpy.data.objects.new("V3_Camera", cam_data)
    link_to_collection(cam, col)
    bpy.context.scene.camera = cam
    return cam


def aim_camera(cam, lm_h, view):
    h = lm_h
    az = math.radians(view["azimuth_deg"])
    el = math.radians(view["elevation_deg"])
    dist = view["distance_m"]
    target = Vector((0, 0, view.get("target_z_m", 0.86) * h / 1.65))
    cam.location = target + Vector((
        dist * math.sin(az) * math.cos(el),
        -dist * math.cos(az) * math.cos(el),
        dist * math.sin(el),
    ))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = view["focal_mm"]
    closeup = "closeup" in view["file"]
    cam.data.dof.use_dof = closeup
    if closeup:
        cam.data.dof.focus_distance = (target - cam.location).length
        cam.data.dof.aperture_fstop = 4.5


def build_studio(cfg, lm_h):
    build_cove(cfg, lm_h)
    build_lighting(cfg, lm_h)
    cam = build_camera(cfg, lm_h)
    return cam
