"""
Character v2 — micro-details & accessories:
flanged chrome spikes (shoulder pads + folded lapels), interlocking chain links,
belt with loops, pocket zippers, keychain charms. All rigid bone-parented with
tail-space compensation.
"""
import math
import bmesh
from mathutils import Vector, Matrix

from v2_common import (
    ensure_collection, mesh_from_bm, add_surface_modifiers, parent_to_bone,
)
from v2_outfit import BodyProfile

_ARM = [None]


def _flanged_spike(bm, center, direction, height, radius):
    """Cone with a base flange; +Z of the cone = tip direction."""
    quat = direction.normalized().to_track_quat("Z", "Y")
    m = Matrix.Translation(center) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14,
                          radius1=radius, radius2=0.001, depth=height, matrix=m)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14,
                          radius1=radius * 1.55, radius2=radius * 1.2, depth=height * 0.12,
                          matrix=m @ Matrix.Translation((0, 0, -height * 0.47)))


def build_spikes(cfg, lm, prof, mats, col):
    a = cfg["accessories"]
    o = cfg["outfit"]
    k = lm["scale"]
    h = a["spike_height_m"] * k
    rad = a["spike_base_radius_m"] * k
    out = []

    # shoulder pad rows (follow the shoulder slope)
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        bm = bmesh.new()
        for i in range(a["shoulder_spikes_per_side"]):
            t = i / max(a["shoulder_spikes_per_side"] - 1, 1)
            x = (0.150 + 0.115 * t) * k * s
            z = (1.515 - 0.028 * t) * k
            y = -0.010 * k * t
            d = Vector((0.32 * s, -0.12, 0.94)).normalized()
            _flanged_spike(bm, Vector((x, y, z)), d, h, rad)
        obj = mesh_from_bm(bm, f"Jacket_Shoulder_Spikes_{side}", col, mats["MAT_Chrome_Spike"])
        parent_to_bone(obj, _ARM[0], f"mixamorig:{side}Shoulder")
        out.append(obj)

    # lapel spikes — seated ON the folded lapel surface, tip along the fold normal
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        bm = bmesh.new()
        fold = math.radians(o["lapel_fold_deg"])
        w = o["lapel_width_m"] * k
        for i in range(a["lapel_spikes_per_side"]):
            v = 0.32 + 0.36 * i
            u = 0.55
            z = (1.485 - 0.155 * v) * k
            base = prof.torso_point(z, math.pi, o["jacket_offset_m"] * k + 0.012 * k)
            x = s * (0.030 * k + u * w + 0.012 * k * v)
            y = base.y + 0.004 * k + u * w * math.sin(fold) * 0.85
            zz = z + u * w * math.cos(fold) * 0.50 - 0.030 * k * v * (1 - u * 0.4)
            d = Vector((0.30 * s, -0.86, 0.42 * math.cos(fold))).normalized()
            center = Vector((x, y, zz)) + d * (h * 0.42)
            _flanged_spike(bm, center, d, h * 1.12, rad * 1.05)
        obj = mesh_from_bm(bm, f"Jacket_Lapel_Spikes_{side}", col, mats["MAT_Chrome_Spike"])
        parent_to_bone(obj, _ARM[0], f"mixamorig:{side}Shoulder")
        out.append(obj)
    return out


def _torus_bm(major, minor, seg_major=16, seg_minor=8):
    bm = bmesh.new()
    rings = []
    for i in range(seg_major):
        a = 2 * math.pi * i / seg_major
        ring = []
        for j in range(seg_minor):
            b = 2 * math.pi * j / seg_minor
            r = major + minor * math.cos(b)
            ring.append(bm.verts.new((r * math.cos(a), minor * math.sin(b), r * math.sin(a))))
        rings.append(ring)
    for i in range(seg_major):
        for j in range(seg_minor):
            jn = (j + 1) % seg_minor
            ii = (i + 1) % seg_major
            bm.faces.new((rings[i][j], rings[i][jn], rings[ii][jn], rings[ii][j]))
    return bm


def build_chains(cfg, lm, mats, col):
    a = cfg["accessories"]
    k = lm["scale"]
    major = a["chain_link_major_r"] * k
    minor = a["chain_link_minor_r"] * k
    n_links = a["chain_links_per_chain"]
    seg = cfg["armature_extra_bones"]["chain_segment_len"] * k
    ax = cfg["armature_extra_bones"]["chain_x"] * k
    ay = cfg["armature_extra_bones"]["chain_y"] * k
    az = cfg["armature_extra_bones"]["chain_anchor_z"] * k
    out = []
    link_step = major * 1.35  # < link diameter -> true interlocking
    for side, s in (("left", 1.0), ("right", -1.0)):
        for i in range(n_links):
            t = i / max(n_links - 1, 1)
            x = ax * s + 0.018 * k * s * math.sin(t * math.pi) * 0.5
            y = ay - 0.010 * k * math.sin(t * math.pi * 0.8)
            z = az + 0.012 * k - i * link_step
            bm = _torus_bm(major, minor, 16, 8)
            # ring plane always contains the chain direction (-Z); alternate 90°
            # about Z so consecutive links interlock
            rot = Matrix.Rotation(math.radians(90 if i % 2 else 0), 4, "Z")
            tilt = Matrix.Rotation(math.radians(8 * math.sin(t * math.pi)), 4, "X")
            link = mesh_from_bm(bm, f"Utility_Chain_{side}_{i:02d}", col, mats["MAT_Chrome_Chain"])
            link.matrix_world = Matrix.Translation((x, y, z)) @ tilt @ rot
            bone_idx = min(i * 4 // n_links + 1, 4)
            parent_to_bone(link, _ARM[0], f"chain_{side}_{bone_idx:02d}", world_matrix=link.matrix_world.copy())
            out.append(link)
        # keychain charm hanging at the chain tip
        zc = az + 0.012 * k - (n_links - 1) * link_step - 0.020 * k
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.014 * k, radius2=0.001,
                              depth=0.034 * k,
                              matrix=Matrix.Translation((ax * s + 0.010 * k * s, ay - 0.006 * k, zc))
                              @ Matrix.Rotation(math.radians(180), 4, "X"))
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.009 * k,
                                  matrix=Matrix.Translation((ax * s + 0.010 * k * s, ay - 0.006 * k, zc + 0.021 * k)))
        charm = mesh_from_bm(bm, f"Keychain_Charm_{side}", col, mats["MAT_Chrome_Spike"])
        parent_to_bone(charm, _ARM[0], f"chain_{side}_04")
        out.append(charm)
    return out


def build_belt_and_loops(cfg, lm, prof, mats, col):
    a = cfg["accessories"]
    o = cfg["outfit"]
    k = lm["scale"]
    bw = a["belt_width_m"] * k
    zc = 0.995 * k
    off = o["jacket_offset_m"] * k * 1.12 + 0.012 * k
    bm = bmesh.new()
    segs = 40
    ring = []
    for i in range(segs):
        a0 = 2 * math.pi * i / segs
        p0 = prof.torso_point(zc - bw / 2, a0, off)
        p1 = prof.torso_point(zc + bw / 2, a0, off)
        ring.append((bm.verts.new(p0), bm.verts.new(p1)))
    for i in range(segs):
        ii = (i + 1) % segs
        bm.faces.new((ring[i][0], ring[ii][0], ring[ii][1], ring[i][1]))
    belt = mesh_from_bm(bm, "Hero_Belt", col, mats["MAT_Belt_Leather"])
    add_surface_modifiers(belt, thickness=0.007 * k, bevel=0.0015 * k, subsurf=1)
    from v2_common import bind_by_height_and_side
    bind_by_height_and_side(belt, _ARM[0])

    out = [belt]
    # buckle at the front (angle pi = -y)
    bpos = prof.torso_point(zc, math.pi, off + 0.008 * k)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(bpos)
                          @ Matrix.Diagonal((0.050 * k, 0.010 * k, 0.046 * k, 1.0)))
    out.append(mesh_from_bm(bm, "Belt_Buckle", col, mats["MAT_Zipper_Metal"]))
    # belt loops
    for ang in (0.45, 1.15, 2.0, 2.7, 3.6, 4.4, 5.2, 5.9):
        lp = prof.torso_point(zc, ang, off + 0.006 * k)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation(lp)
                              @ Matrix.Rotation(ang, 4, "Z")
                              @ Matrix.Diagonal((0.015 * k, 0.012 * k, bw * 1.7, 1.0)))
        out.append(mesh_from_bm(bm, f"Belt_Loop_{ang:.2f}", col, mats["MAT_Belt_Leather"]))
    return out


def build_pocket_zippers(cfg, lm, prof, mats, col):
    k = lm["scale"]
    o = cfg["outfit"]
    out = []
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        n = 10
        bm = bmesh.new()
        for i in range(n):
            t = i / (n - 1)
            z = (1.115 - 0.085 * t) * k
            a = math.pi - s * (0.62 + 0.10 * t)
            p = prof.torso_point(z, a, o["jacket_offset_m"] * k + 0.012 * k)
            bmesh.ops.create_cube(bm, size=1.0,
                                  matrix=Matrix.Translation(p)
                                  @ Matrix.Rotation(-s * 0.55, 4, "Y")
                                  @ Matrix.Diagonal((0.005 * k, 0.006 * k, 0.0055 * k, 1.0)))
        out.append(mesh_from_bm(bm, f"Pocket_Zip_{side}", col, mats["MAT_Zipper_Metal"]))
    return out


def build_accessories(cfg, lm, body, arm, mats):
    _ARM[0] = arm
    prof = BodyProfile(body)
    col = ensure_collection("Accessories")
    out = []
    out += build_spikes(cfg, lm, prof, mats, col)
    out += build_chains(cfg, lm, mats, col)
    out += build_belt_and_loops(cfg, lm, prof, mats, col)
    out += build_pocket_zippers(cfg, lm, prof, mats, col)
    print(f"[v2] accessory objects: {len(out)}")
    return out
