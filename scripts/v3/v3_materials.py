"""
Character v3 — anime/toon material tuning and clean outlines.
Only node graphs and modifiers are built here; character geometry is never
generated (iron rule #1). Cel shading uses the EEVEE-only `Shader to RGB`;
under Cycles the pipeline degrades gracefully to the source materials unless
V3_FORCE_CEL=1 (code-path test).
"""
import os

import bpy

_ENGINE_EEVEE = ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE_NEXT")


def _norm_key(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())


def classify_material(mat_name, cfg):
    key = _norm_key(mat_name)
    classes = cfg["materials"]["classes"]
    for cls_name, params in classes.items():
        for pat in params.get("match", []):
            if _norm_key(pat) in key:
                return cls_name, params
    return "default", classes["default"]


def _is_mtoon(mat):
    nt = mat.node_tree
    if nt is None:
        return False
    for node in nt.nodes:
        if "mtoon" in node.name.lower() or "mtoon" in node.label.lower():
            return True
        if node.bl_idname == "ShaderNodeGroup" and node.node_tree and "mtoon" in node.node_tree.name.lower():
            return True
    return False


def _find_base_color_source(nt, bsdf):
    """Return (socket_or_None, fallback_color) feeding the Base Color."""
    sock = bsdf.inputs.get("Base Color")
    if sock is None:
        return None, (1.0, 1.0, 1.0)
    if sock.links:
        return sock.links[0].from_socket, tuple(sock.default_value[:3])
    return None, tuple(sock.default_value[:3])


def build_cel_graph(mat, params):
    """Attach a cel-shading remap to an existing material (EEVEE)."""
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
        if out is None:
            out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    src_sock, src_color = _find_base_color_source(nt, bsdf)

    shadow = params["shadow_color"]
    lit = params["lit_color"]
    stops = params["stops"]

    # albedo source: existing texture if present, else the class lit color
    diffuse = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.location = (-820, 200)
    if src_sock is not None:
        nt.links.new(src_sock, diffuse.inputs["Color"])
    else:
        diffuse.inputs["Color"].default_value = (*src_color, 1.0)

    s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
    s2rgb.location = (-620, 200)
    nt.links.new(diffuse.outputs["BSDF"], s2rgb.inputs["Shader"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.name = ramp.label = "V3_CelRamp"
    ramp.location = (-420, 200)
    ramp.color_ramp.interpolation = "LINEAR"
    e0, e1 = ramp.color_ramp.elements[0], ramp.color_ramp.elements[1]
    e0.position = stops[0]
    e0.color = (*shadow, 1.0)
    e1.position = stops[1]
    e1.color = (*lit, 1.0)
    if len(stops) > 2:
        e2 = ramp.color_ramp.elements.new(stops[2])
        e2.color = (min(lit[0] * 1.18 + 0.05, 1.0), min(lit[1] * 1.18 + 0.05, 1.0),
                    min(lit[2] * 1.18 + 0.05, 1.0), 1.0)
    nt.links.new(s2rgb.outputs["Color"], ramp.inputs["Fac"])

    # facing-based rim / sheen band (crisp anime edge light)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-820, -120)
    lw.inputs["Blend"].default_value = 0.28
    band = nt.nodes.new("ShaderNodeValToRGB")
    band.name = band.label = "V3_RimRamp"
    band.location = (-620, -120)
    band.color_ramp.elements[0].position = 0.72
    band.color_ramp.elements[0].color = (0, 0, 0, 1)
    band.color_ramp.elements[1].position = 0.94
    band.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(lw.outputs["Facing"], band.inputs["Fac"])

    rim_str = params.get("rim_strength", 0.2) + params.get("sheen", 0.0)
    rim_mul = nt.nodes.new("ShaderNodeMath")
    rim_mul.location = (-420, -120)
    rim_mul.operation = "MULTIPLY"
    rim_mul.inputs[1].default_value = min(rim_str, 1.0)
    nt.links.new(band.outputs["Color"], rim_mul.inputs[0])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "ADD"
    mix.location = (-180, 120)
    mix.inputs[7].default_value = (0.85, 0.88, 1.0, 1.0)  # cool rim tint
    nt.links.new(rim_mul.outputs["Value"], mix.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])

    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.72
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = params.get("specular", 0.3)
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = params.get("specular", 0.3)
    # subtle flat emission keeps anime shading bright in the shadow band
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.06


def _has_image_texture(mat):
    nt = mat.node_tree
    return any(n.bl_idname == "ShaderNodeTexImage" for n in nt.nodes) if nt else False


def toonify_all(meshes, cfg, force_cel=False):
    engine = bpy.context.scene.render.engine
    cel_ok = engine in _ENGINE_EEVEE or force_cel
    skip = [_norm_key(p) for p in cfg["materials"].get("skip_patterns", [])]
    converted = skipped_mtoon = passthrough = 0
    for obj in meshes:
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None:
                continue
            if any(pat in _norm_key(mat.name) for pat in skip):
                continue
            if _is_mtoon(mat):
                skipped_mtoon += 1
                continue
            cls_name, params = classify_material(mat.name, cfg)
            if cel_ok:
                build_cel_graph(mat, params)
                converted += 1
            else:
                passthrough += 1
    print(f"[v3] materials: cel={converted} mtoon_kept={skipped_mtoon} "
          f"cycles_passthrough={passthrough} (engine={engine})")


def make_outline_material(cfg):
    mat = bpy.data.materials.get("MAT_V3_Outline")
    if mat is None:
        mat = bpy.data.materials.new("MAT_V3_Outline")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*cfg["materials"]["outline"]["color"], 1.0)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mat.use_backface_culling = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "OPAQUE"
    return mat


def apply_outlines(meshes, cfg):
    ocfg = cfg["materials"]["outline"]
    if not ocfg.get("enabled", True):
        print("[v3] outlines disabled")
        return
    exclude = [_norm_key(p) for p in ocfg.get("exclude_patterns", [])]
    outline_mat = make_outline_material(cfg)
    scale = ocfg.get("width_scale", 1.0)
    added = 0
    for obj in meshes:
        mats = [s.material for s in obj.material_slots if s.material]
        if not mats:
            continue
        if any(pat in _norm_key(m.name) for pat in exclude for m in mats):
            continue
        # skip genuinely transparent surfaces (eyelashes / alpha-cut cards).
        # NOTE: Blender 5.0 defaults new materials to blend_method='HASHED',
        # so only explicit BLEND/CLIP or a linked Alpha input counts.
        transparent = False
        for m in mats:
            if getattr(m, "blend_method", "OPAQUE") in ("BLEND", "CLIP"):
                transparent = True
            nt = m.node_tree
            if nt:
                for n in nt.nodes:
                    if n.bl_idname == "ShaderNodeBsdfPrincipled" and n.inputs["Alpha"].links:
                        transparent = True
        if transparent:
            continue
        cls_w = []
        for m in mats:
            _, params = classify_material(m.name, cfg)
            cls_w.append(params.get("outline_width", 0.002))
        width = (sum(cls_w) / len(cls_w)) * scale
        if width <= 0:
            continue
        obj.data.materials.append(outline_mat)
        sol = obj.modifiers.new("V3_Outline", "SOLIDIFY")
        sol.thickness = width
        sol.offset = 1.0
        sol.use_flip_normals = True
        sol.use_rim = False
        # shell faces clamp to the last slot (the outline material)
        sol.material_offset = len(obj.data.materials)
        sol.material_offset_rim = len(obj.data.materials)
        # inverted hull needs EEVEE backface culling — keep modifiers built but
        # unrendered under Cycles so stand-in renders stay readable
        eevee = bpy.context.scene.render.engine in _ENGINE_EEVEE
        sol.show_render = eevee
        sol.show_viewport = eevee
        added += 1
    print(f"[v3] outlines added to {added} meshes")
