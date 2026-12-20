"""
Character v2 — groomed hair (curved card strips swept back from the scalp),
eyebrow strips. Deterministic placement (fixed seed).
"""
import math
import bmesh
from mathutils import Vector

from v2_common import (
    ensure_collection, mesh_from_bm, add_surface_modifiers, eval_verts,
    seeded_rng,
)


def _scalp_points(body, lm, count, seed):
    rng = seeded_rng(seed)
    k = lm["scale"]
    crown = lm["crown_z"]
    chin = lm["chin_z"]
    # groomed swept-back style: crown cap + back + sides of the head —
    # never the face (cards over the face was the first-pass failure)
    z_min = chin + 0.125 * k
    vs = [v for v in eval_verts(body) if v.z > z_min and (v.y > -0.012 * k or v.z > crown - 0.05 * k)]
    if not vs:
        vs = [v for v in eval_verts(body) if v.z > z_min]
    pts = []
    for _ in range(count):
        p = vs[rng.randrange(len(vs))]
        pts.append(p.copy())
    return pts


def build_hair(cfg, lm, body, mats):
    hcfg = cfg["hair"]
    k = lm["scale"]
    col = ensure_collection("Groom")
    rng = seeded_rng(hcfg["seed"])
    pts = _scalp_points(body, lm, hcfg["card_count"], hcfg["seed"])
    crown = lm["crown_z"]

    cards = bmesh.new()
    head_c = Vector((0, -0.01 * k, crown - 0.095 * k))
    for i, p in enumerate(pts):
        # groomed sweep: flow direction is TANGENTIAL to the skull (the radial
        # component of the sweep is projected out), then tips lift + fall
        out_dir = (p - head_c).normalized()
        sweep = Vector((rng.uniform(-0.10, 0.10), 0.92, -0.38)).normalized()
        tang = (sweep - out_dir * sweep.dot(out_dir))
        if tang.length < 1e-4:
            tang = Vector((0, 1, 0))
        d = (tang.normalized() + out_dir * 0.30).normalized()
        length = rng.uniform(0.085, 0.135) * k
        width = hcfg["card_width_m"] * k * rng.uniform(0.8, 1.25)
        bend = Vector((rng.uniform(-0.15, 0.15), 0.10, -0.55)).normalized()
        segs = 4
        rows = []
        for s in range(segs + 1):
            t = s / segs
            center = p + d * (length * t) + bend * (length * t * t * 0.6)
            # card plane faces outward
            side = d.cross(Vector((0, 0, 1)))
            if side.length < 1e-4:
                side = Vector((1, 0, 0))
            side = side.normalized()
            rows.append((cards.verts.new(center - side * width * (1 - t * 0.35)),
                         cards.verts.new(center + side * width * (1 - t * 0.35))))
        for s in range(segs):
            cards.faces.new((rows[s][0], rows[s][1], rows[s + 1][1], rows[s + 1][0]))

    hair = mesh_from_bm(cards, "Hero_Hair", col, mats["MAT_Hair_Dark"])
    ss = hair.modifiers.new("Smooth", "SUBSURF")
    ss.levels = 1
    ss.render_levels = 1
    so = hair.modifiers.new("Body", "SOLIDIFY")
    so.thickness = 0.0016 * k

    # eyebrows: short dark strips along the brow ridge (set into the face)
    brow_z = lm["eye_z"] + 0.014 * k
    y_brow = lm["face_front_y"] + 0.018 * k
    bm = bmesh.new()
    rng2 = seeded_rng(hcfg["seed"] + 7)
    for s in (1.0, -1.0):
        for i in range(11):
            t = i / 10
            x = (0.010 + 0.052 * t) * k * s
            z = brow_z + 0.012 * k * math.sin(t * math.pi) - 0.002 * k * t
            y = y_brow + 0.006 * k * t * t
            c = Vector((x, y, z))
            w = 0.0042 * k
            d = Vector((s * 0.9, -0.15, 0.25 - 0.5 * t)).normalized() * 0.016 * k
            v0 = bm.verts.new(c - Vector((0, 0, w)))
            v1 = bm.verts.new(c + Vector((0, 0, w)))
            v2 = bm.verts.new(c + d + Vector((0, 0, w * 0.6)))
            v3 = bm.verts.new(c + d - Vector((0, 0, w * 0.6)))
            bm.faces.new((v0, v1, v2, v3))
    brows = mesh_from_bm(bm, "Hero_Brows", col, mats["MAT_Hair_Dark"])
    so = brows.modifiers.new("Body", "SOLIDIFY")
    so.thickness = 0.0012 * k
    print(f"[v2] hair cards: {len(pts)}")
    return [hair, brows]
