"""
Character v2 — hero outfit: tailored layered garments fitted to a measured body
profile (no shrinkwrap — the v1 tenting artifact showed panels snap to the
nearest body surface and balloon). Folded lapels, high collar, asymmetric
zipper, cuff straps, weighted coat tails, shirt, trousers, chunky laced boots.
"""
import math
import bmesh
from mathutils import Vector, Matrix

from v2_common import (
    ensure_collection, mesh_from_bm, add_surface_modifiers, grid_bm, tube_bm,
    bind_by_height_and_side, bind_tails, eval_verts,
)

_ARM = [None]


class BodyProfile:
    """Per-height cross-sections measured from the evaluated base mesh."""

    def __init__(self, body):
        vs = eval_verts(body)
        # torso: exclude arm verts (A-pose hands sit at |x| up to 0.55)
        torso = [v for v in vs if abs(v.x) < 0.30 or v.z > 1.42]
        self.rx, self.ry_f, self.ry_b = {}, {}, {}
        step = 0.02
        for i in range(int(1.62 / step)):
            z = round(0.02 + i * step, 3)
            band = [v for v in torso if abs(v.z - z) < step * 0.6]
            if not band:
                continue
            self.rx[z] = max(abs(v.x) for v in band)
            self.ry_f[z] = abs(min(v.y for v in band))   # front is -y
            self.ry_b[z] = max(v.y for v in band)
        self._zs = sorted(self.rx)

    def _lerp(self, d, z):
        if z <= self._zs[0]:
            return d[self._zs[0]]
        if z >= self._zs[-1]:
            return d[self._zs[-1]]
        for z0, z1 in zip(self._zs, self._zs[1:]):
            if z0 <= z <= z1:
                t = (z - z0) / (z1 - z0)
                return d[z0] + (d[z1] - d[z0]) * t
        return d[self._zs[-1]]

    def torso_point(self, z, a, off):
        """Ellipse point at height z, angle a (0 = +y back), inflated by off."""
        x = (self._lerp(self.rx, z) + off) * math.sin(a)
        by = self._lerp(self.ry_b, z) + off if math.cos(a) >= 0 else self._lerp(self.ry_f, z) + off
        return Vector((x, by * math.cos(a), z))

    def leg_center(self, z, side, body):
        vs = [v for v in eval_verts(body)
              if abs(v.z - z) < 0.03 and v.x * side > 0.05 and abs(v.x) < 0.32]
        if not vs:
            return Vector((0.105 * side, 0.0, z)), 0.078
        cx = sum(v.x for v in vs) / len(vs)
        cy = sum(v.y for v in vs) / len(vs)
        r = max(max(abs(v.x - cx), abs(v.y - cy)) for v in vs)
        return Vector((cx, cy, z)), r


def measure_arm(body, lm, side):
    """(shoulder, elbow, wrist) + radius profile of one arm from evaluated verts."""
    key = "l" if side > 0 else "r"
    sh, el, wr = lm[f"shoulder_{key}"], lm[f"elbow_{key}"], lm[f"wrist_{key}"]
    return sh, el, wr


# ---------------------------------------------------------------- jacket

def build_jacket_shell(cfg, lm, prof, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    off = o["jacket_offset_m"] * k
    z0, z1 = o["jacket_hem_z"] * k, o["jacket_shoulder_z"] * k

    def fn(u, v):
        z = z0 + (z1 - z0) * v
        a = 2 * math.pi * u
        extra = 0.0
        if z < 1.02 * k:            # slight hem flare
            extra = 0.014 * k * (1.02 * k - z) / (0.12 * k)
        if z > 1.32 * k:            # shoulder ease
            extra = 0.012 * k * (z - 1.32 * k) / (0.16 * k)
        return prof.torso_point(z, a, off + extra)

    bm = grid_bm(56, 16, fn)
    shell = mesh_from_bm(bm, "Hero_Leather_Jacket", col, mats["MAT_Leather_Heavy"])
    add_surface_modifiers(shell, thickness=o["jacket_thickness_m"] * k, bevel=0.0025 * k, subsurf=1)
    bind_by_height_and_side(shell, _ARM[0])
    return shell


def build_sleeves(cfg, lm, prof, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    sleeves = []
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        sh, el, wr = measure_arm(None, lm, s)
        # start well inside the jacket shell so shoulder/sleeve merge seamlessly;
        # extend past the wrist so no forearm skin shows at the cuff
        d = (wr - el).normalized()
        path = [sh * 0.74, sh * 0.92, (sh + el) / 2, el, (el + wr) / 2, wr, wr + d * 0.022 * k]
        n = 22
        dense = []
        for i in range(n + 1):
            t = i / n
            f = t * (len(path) - 1)
            seg = min(int(f), len(path) - 2)
            dense.append(path[seg].lerp(path[seg + 1], f - seg))
        bm = tube_bm(dense, lambda t: (0.082 - 0.032 * min(t * 1.45, 1.0)) * k + o["jacket_offset_m"] * k * 0.75, segs=18)
        obj = mesh_from_bm(bm, f"Hero_Jacket_Sleeve_{side}", col, mats["MAT_Leather_Heavy"])
        add_surface_modifiers(obj, thickness=o["jacket_thickness_m"] * k * 0.8, bevel=0.002 * k, subsurf=1)
        bind_by_height_and_side(obj, _ARM[0])
        sleeves.append(obj)

        # deltoid yoke: rounded shoulder cap in the same leather
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0,
                                  matrix=Matrix.Translation((0.238 * k * s, 0.0, 1.432 * k))
                                  @ Matrix.Diagonal((0.105 * k, 0.098 * k, 0.082 * k, 1.0)))
        yoke = mesh_from_bm(bm, f"Jacket_Shoulder_Yoke_{side}", col, mats["MAT_Leather_Heavy"])
        add_surface_modifiers(yoke, thickness=0.006 * k, bevel=0.0, subsurf=1)
        from v2_common import parent_to_bone
        parent_to_bone(yoke, _ARM[0], f"mixamorig:{side}Shoulder")
        sleeves.append(yoke)
    return sleeves


def build_lapels(cfg, lm, prof, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    w = o["lapel_width_m"] * k * 1.30
    fold = math.radians(o["lapel_fold_deg"])
    lapels = []
    for side, s in (("Left", 1.0), ("Right", -1.0)):

        def fn(u, v, s=s):
            z = (1.485 - 0.155 * v) * k
            # sit on the jacket front, slightly off-center; tapered: narrow at
            # the collar (v=0), wide at the chest tip (v=1)
            base = prof.torso_point(z, math.pi, o["jacket_offset_m"] * k + 0.012 * k)
            width = w * (0.62 + 0.38 * v)
            x = s * (0.026 * k + u * width + 0.012 * k * v)
            y = base.y - u * width * math.sin(fold) * 0.75   # fold toward viewer
            zz = z + u * width * math.cos(fold) * 0.30 - 0.035 * k * v * (1 - u * 0.4)
            return Vector((x, y, zz))

        bm = grid_bm(3, 8, fn)
        obj = mesh_from_bm(bm, f"Jacket_Lapel_{side}", col, mats["MAT_Leather_Heavy"])
        add_surface_modifiers(obj, thickness=0.011 * k, bevel=0.0018 * k, subsurf=1)
        bind_by_height_and_side(obj, _ARM[0])
        lapels.append(obj)
    return lapels


def build_collar(cfg, lm, prof, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    zc = 1.462 * k
    # the collar hugs the NECK (measured landmark — profile bands here pick up
    # the jaw/trapezius and overestimate), not the shoulders
    neck_r = lm.get("neck_r", 0.058) + 0.018 * k

    def fn(u, v):
        a = 2 * math.pi * u
        lift = 0.022 * k * max(0.0, math.cos(a))       # taller at the back
        rr = neck_r * (1.12 + 0.06 * v)                 # upright collar, slight flare
        y_scale = 0.88 if math.cos(a) < 0 else 1.0
        return Vector((rr * math.sin(a), rr * y_scale * math.cos(a), zc + v * (o["collar_height_m"] * k * 1.18 + lift)))

    bm = grid_bm(32, 4, fn)
    obj = mesh_from_bm(bm, "Jacket_Collar", col, mats["MAT_Leather_Heavy"])
    add_surface_modifiers(obj, thickness=0.010 * k, bevel=0.002 * k, subsurf=1)
    bind_by_height_and_side(obj, _ARM[0])
    return obj


def build_zipper(cfg, lm, prof, mats, col):
    """Asymmetric biker zip: left chest -> right hip."""
    o = cfg["outfit"]
    k = lm["scale"]
    tooth = o["zipper_tooth_m"] * k * 0.42
    p0 = prof.torso_point(1.40 * k, math.pi, o["jacket_offset_m"] * k + 0.010 * k) + Vector((0.115 * k, 0, 0))
    p1 = prof.torso_point(0.965 * k, math.pi, o["jacket_offset_m"] * k + 0.010 * k) + Vector((-0.185 * k, 0, 0))
    n_teeth = 30
    parts = []
    for i in range(n_teeth):
        t = i / (n_teeth - 1)
        p = p0.lerp(p1, t)
        for off in (-0.005 * k, 0.005 * k):
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0,
                                  matrix=Matrix.Translation(p + Vector((off, 0, 0)))
                                  @ Matrix.Diagonal((tooth * 0.7, tooth * 1.3, tooth * 1.1, 1.0)))
            parts.append(mesh_from_bm(bm, f"zip_tooth_{i}_{off > 0}", col, mats["MAT_Zipper_Metal"]))
    # slider + pull (small)
    bm = bmesh.new()
    mid = p0.lerp(p1, 0.12)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(mid)
                          @ Matrix.Diagonal((0.012 * k, 0.007 * k, 0.019 * k, 1.0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(mid + Vector((0, -0.008 * k, -0.014 * k)))
                          @ Matrix.Diagonal((0.006 * k, 0.003 * k, 0.013 * k, 1.0)))
    parts.append(mesh_from_bm(bm, "Jacket_Zip_Slider", col, mats["MAT_Zipper_Metal"]))
    # tape strips behind the teeth
    for off in (-0.008 * k, 0.008 * k):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Diagonal((0.007 * k, 0.004 * k, (p0 - p1).length * 1.02, 1.0)))
        tape = mesh_from_bm(bm, f"zip_tape_{off > 0}", col, mats["MAT_Leather_Heavy"])
        tape.location = (p0 + p1) / 2 + Vector((off, 0.005 * k, 0))
        tape.rotation_euler = (math.atan2(p1.x - p0.x, p0.z - p1.z), 0, 0)
        parts.append(tape)
    return parts


def build_cuffs(cfg, lm, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    bw = o["cuff_strap_width_m"] * k
    parts = []
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        key = "l" if s > 0 else "r"
        wrist, elbow = lm[f"wrist_{key}"], lm[f"elbow_{key}"]
        d = (wrist - elbow).normalized()
        quat = d.to_track_quat("Z", "Y")
        center = wrist - d * 0.025 * k

        def fn(u, v):
            a = 2 * math.pi * u
            rr = 0.050 * k
            local = Vector((rr * math.cos(a), rr * math.sin(a), (v - 0.5) * bw))
            return center + quat @ local

        bm = grid_bm(20, 2, fn)
        strap = mesh_from_bm(bm, f"Jacket_Cuff_{side}", col, mats["MAT_Leather_Heavy"])
        add_surface_modifiers(strap, thickness=0.007 * k, bevel=0.0015 * k, subsurf=1)
        bind_by_height_and_side(strap, _ARM[0])
        parts.append(strap)
        # buckle frame
        bm = bmesh.new()
        bpos = center + quat @ Vector((0, -0.052 * k, 0))
        for dx in (-0.012, 0.012):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(bpos + quat @ Vector((dx * k, 0, 0)))
                                  @ quat.to_matrix().to_4x4() @ Matrix.Diagonal((0.004 * k, 0.004 * k, 0.022 * k, 1.0)))
        for dz in (-0.009, 0.009):
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(bpos + quat @ Vector((0, 0, dz * k)))
                                  @ quat.to_matrix().to_4x4() @ Matrix.Diagonal((0.028 * k, 0.004 * k, 0.004 * k, 1.0)))
        parts.append(mesh_from_bm(bm, f"Cuff_Buckle_{side}", col, mats["MAT_Zipper_Metal"]))
    return parts


def build_coat_tails(cfg, lm, prof, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    # hang CLEAR of the jacket hem (an intersecting surface read as armor panels)
    z_top = (o["jacket_hem_z"] + 0.03) * k
    z_bot = z_top - o["tail_length_m"] * k
    tails = []
    for side, s in (("Left", 1.0), ("Right", -1.0)):

        def fn(u, v, s=s):
            z = z_top + (z_bot - z_top) * v
            # classic trench: two flaps split at the center BACK (a=0 is +y back)
            a_center = s * math.radians(34)
            a = a_center + (u - 0.5) * math.radians(74)
            extra = o["jacket_offset_m"] * k * 1.18 + 0.016 * k + 0.012 * k * v
            return prof.torso_point(z, a, extra)

        bm = grid_bm(10, 10, fn)
        tail = mesh_from_bm(bm, f"Jacket_Tail_{'Left' if s > 0 else 'Right'}", col,
                            mats["MAT_Leather_Heavy"])
        add_surface_modifiers(tail, thickness=o["jacket_thickness_m"] * k * 0.9,
                              bevel=0.0022 * k, subsurf=1)
        bind_tails(tail, _ARM[0], blend_z=(z_top, z_bot + 0.04 * k))
        tails.append(tail)
    return tails


# ---------------------------------------------------------------- shirt / trousers / boots

def build_shirt(cfg, lm, prof, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    off = o["shirt_offset_m"] * k

    def fn(u, v):
        z = (0.94 + 0.50 * v) * k   # top ends inside the jacket shell (no rim ring at the neck)
        return prof.torso_point(z, 2 * math.pi * u, off)

    bm = grid_bm(36, 10, fn)
    shirt = mesh_from_bm(bm, "Hero_Inner_Shirt", col, mats["MAT_Cotton_Charcoal"])
    add_surface_modifiers(shirt, thickness=0.008 * k, bevel=0.0015 * k, subsurf=1)
    bind_by_height_and_side(shirt, _ARM[0])

    # V-neck band (peeks at the collar opening — small, tucked below the collar)
    neck_r = lm.get("neck_r", 0.058) * 1.14

    def neck_fn(u, v):
        a = math.radians(-70 + 260 * u)
        dip = 0.055 * k * max(0.0, -math.cos(a))
        rr = neck_r * (1.0 + 0.08 * v)
        return Vector((rr * math.sin(a), rr * math.cos(a) * 0.92, 1.418 * k - dip - v * 0.024 * k))

    bm = grid_bm(22, 2, neck_fn)
    neck = mesh_from_bm(bm, "Shirt_Neckline", col, mats["MAT_Cotton_Charcoal"])
    add_surface_modifiers(neck, thickness=0.006 * k, bevel=0.0012 * k, subsurf=1)
    bind_by_height_and_side(neck, _ARM[0])
    return [shirt, neck]


def build_trousers(cfg, lm, prof, body, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    off = o["trouser_offset_m"] * k

    # hip block (crotch to waist)
    def fn(u, v):
        z = (1.03 - 0.19 * v) * k
        return prof.torso_point(z, 2 * math.pi * u, off * 1.15)

    bm = grid_bm(36, 8, fn)
    hips = mesh_from_bm(bm, "Hero_Trousers_Hips", col, mats["MAT_Denim_Dark"])
    add_surface_modifiers(hips, thickness=0.010 * k, bevel=0.0018 * k, subsurf=1)
    bind_by_height_and_side(hips, _ARM[0])
    parts = [hips]

    # crotch gusset — closes the notch between the two leg tubes
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0,
                          matrix=Matrix.Translation((0, 0, 0.855 * k))
                          @ Matrix.Diagonal((0.115 * k, 0.150 * k, 0.100 * k, 1.0)))
    gusset = mesh_from_bm(bm, "Hero_Trousers_Crotch", col, mats["MAT_Denim_Dark"])
    add_surface_modifiers(gusset, thickness=0.006 * k, bevel=0.025 * k, subsurf=1)
    bind_by_height_and_side(gusset, _ARM[0])
    parts.append(gusset)

    # two separate leg tubes (a single merged shell was the "skirt" failure)
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        c0, r0 = prof.leg_center(0.84, s, body)
        c1, r1 = prof.leg_center(0.30, s, body)
        c2, r2 = prof.leg_center(0.10, s, body)
        path = [Vector((c0.x, c0.y, 0.92 * k)), Vector((c0.x, c0.y, 0.72 * k)),
                Vector((c1.x, c1.y, 0.42 * k)), Vector((c2.x, c2.y, 0.14 * k))]
        n = 14
        dense = []
        for i in range(n + 1):
            t = i / n
            f = t * 3
            seg = min(int(f), 2)
            dense.append(path[seg].lerp(path[seg + 1], f - seg))
        radii = [r0 + off + 0.012 * k, (r0 + r1) / 2 + off, r1 + off, r2 + off]
        bm = tube_bm(dense, lambda t: radii[min(int(t * 3), 3)] if t < 1 else radii[3], segs=16)
        leg = mesh_from_bm(bm, f"Hero_Trouser_Leg_{side}", col, mats["MAT_Denim_Dark"])
        add_surface_modifiers(leg, thickness=0.009 * k, bevel=0.0018 * k, subsurf=1)
        bind_by_height_and_side(leg, _ARM[0])
        parts.append(leg)
    return parts


def build_boots(cfg, lm, mats, col):
    o = cfg["outfit"]
    k = lm["scale"]
    sole_t = o["boot_sole_thickness_m"] * k
    parts = []
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        key = "l" if s > 0 else "r"
        foot = lm[f"foot_{key}"]
        fx = foot.x if abs(foot.x) > 0.02 else 0.105 * k * s
        # sole slab + heel block
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((fx, -0.072 * k, sole_t * 0.5))
                              @ Matrix.Diagonal((0.098 * k, 0.300 * k, sole_t, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((fx, 0.075 * k, sole_t * 1.15))
                              @ Matrix.Diagonal((0.094 * k, 0.080 * k, sole_t * 1.35, 1.0)))
        sole = mesh_from_bm(bm, f"Boot_Sole_{side}", col, mats["MAT_Boot_Sole"])
        add_surface_modifiers(sole, thickness=0, bevel=0.009 * k, subsurf=1)
        bind_by_height_and_side(sole, _ARM[0])
        parts.append(sole)

        # upper: shoe last — rounded box covering the whole foot (toes included)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0,
                              matrix=Matrix.Translation((fx, -0.075 * k, 0.077 * k))
                              @ Matrix.Diagonal((0.100 * k, 0.310 * k, 0.130 * k, 1.0)))
        upper = mesh_from_bm(bm, f"Boot_Upper_{side}", col, mats["MAT_Boot_Leather"])
        add_surface_modifiers(upper, thickness=0.005 * k, bevel=0.020 * k, subsurf=1)
        bind_by_height_and_side(upper, _ARM[0])
        parts.append(upper)
        # ankle shaft
        path = [Vector((fx, 0.015 * k, 0.075 * k)), Vector((fx, 0.012 * k, 0.16 * k)),
                Vector((fx, 0.010 * k, o["boot_shaft_z"] * k))]
        n = 10
        dense = []
        for i in range(n + 1):
            t = i / n
            f = t * 2
            seg = min(int(f), 1)
            dense.append(path[seg].lerp(path[seg + 1], f - seg))
        bm = tube_bm(dense, lambda t: (0.058 + 0.014 * t) * k, segs=16)
        shaft = mesh_from_bm(bm, f"Boot_Shaft_{side}", col, mats["MAT_Boot_Leather"])
        add_surface_modifiers(shaft, thickness=0.009 * k, bevel=0.002 * k, subsurf=1)
        bind_by_height_and_side(shaft, _ARM[0])
        parts.append(shaft)

        # eyelets + laces along the instep
        eyelets = o["eyelets_per_side"]
        for i in range(eyelets):
            t = i / (eyelets - 1)
            z = (0.075 + t * (o["boot_shaft_z"] * 0.5)) * k
            for lr_ in (-1, 1):
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.0055 * k,
                                      radius2=0.0055 * k, depth=0.004 * k,
                                      matrix=Matrix.Translation((fx + lr_ * 0.034 * k, -0.115 * k + t * 0.030 * k, z))
                                      @ Matrix.Rotation(math.radians(90), 4, "Y"))
                parts.append(mesh_from_bm(bm, f"eyelet_{side}_{i}_{lr_ > 0}", col, mats["MAT_Zipper_Metal"]))
        for i in range(eyelets - 1):
            t0, t1 = i / (eyelets - 1), (i + 1) / (eyelets - 1)
            z0 = (0.075 + t0 * (o["boot_shaft_z"] * 0.5)) * k
            z1 = (0.075 + t1 * (o["boot_shaft_z"] * 0.5)) * k
            for lr_ in (-1, 1):
                p0 = Vector((fx + lr_ * 0.034 * k, -0.115 * k + t0 * 0.030 * k, z0))
                p1 = Vector((fx - lr_ * 0.034 * k, -0.115 * k + t1 * 0.030 * k, z1))
                mid = (p0 + p1) / 2 + Vector((0, -0.007 * k, 0))
                d = p1 - p0
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0042 * k,
                                      radius2=0.0042 * k, depth=d.length,
                                      matrix=Matrix.Translation(mid)
                                      @ d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4())
                parts.append(mesh_from_bm(bm, f"lace_{side}_{i}_{lr_ > 0}", col, mats["MAT_Lace"]))
    return parts


# ---------------------------------------------------------------- orchestration

def build_outfit(cfg, lm, body, arm, mats):
    _ARM[0] = arm
    prof = BodyProfile(body)
    col = ensure_collection("Outfit")
    parts = []
    parts.append(build_jacket_shell(cfg, lm, prof, mats, col))
    parts += build_sleeves(cfg, lm, prof, mats, col)
    parts += build_lapels(cfg, lm, prof, mats, col)
    parts.append(build_collar(cfg, lm, prof, mats, col))
    parts += build_zipper(cfg, lm, prof, mats, col)
    parts += build_cuffs(cfg, lm, mats, col)
    parts += build_coat_tails(cfg, lm, prof, mats, col)
    parts += build_shirt(cfg, lm, prof, mats, col)
    parts.append(build_trousers(cfg, lm, prof, body, mats, col))
    parts += build_boots(cfg, lm, mats, col)
    print(f"[v2] outfit pieces: {len(parts)}")
    return parts
