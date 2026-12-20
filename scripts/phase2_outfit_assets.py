"""
Phase 2: Layered outfit & micro-details:
- Structural inner shirt, slim trousers, heavy boots
- Heavy leather jacket layered over inner clothing (preventing clipping)
- Custom procedural PBR leather shader (wear color variation, dynamic roughness,
  micro-grain normal bump + stitch-seam groove/stitch bumps)
- Rigidly parented conical chrome spikes on shoulder pads & lapels
  (surface-anchored, tips facing outward; tail-space bone-parent compensation)
- Dangling waist utility chains with bone chains + DAMPED_TRACK constraints
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix
from phase1_base_rig import ensure_collection, link_to_collection, set_smooth, add_capsule_part


def make_leather_material(name="MAT_Leather_Heavy"):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)
    bsdf.inputs["Metallic"].default_value = 0.05
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.28
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.32
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 0)

    # Macro wear noise for subtle hue/value variation across creases
    wear_noise = nt.nodes.new("ShaderNodeTexNoise")
    wear_noise.location = (-480, 220)
    wear_noise.inputs["Scale"].default_value = 7.5
    wear_noise.inputs["Detail"].default_value = 6.0
    wear_noise.inputs["Roughness"].default_value = 0.6
    nt.links.new(tex_coord.outputs["Object"], wear_noise.inputs["Vector"])

    color_ramp = nt.nodes.new("ShaderNodeValToRGB")
    color_ramp.location = (-160, 240)
    color_ramp.color_ramp.elements[0].position = 0.32
    color_ramp.color_ramp.elements[0].color = (0.018, 0.018, 0.022, 1.0)
    color_ramp.color_ramp.elements[1].position = 0.72
    color_ramp.color_ramp.elements[1].color = (0.055, 0.048, 0.045, 1.0)
    nt.links.new(wear_noise.outputs["Fac"], color_ramp.inputs["Fac"])
    nt.links.new(color_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Dynamic roughness map (sheen across creases)
    rough_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rough_ramp.location = (-160, 10)
    rough_ramp.color_ramp.elements[0].position = 0.25
    rough_ramp.color_ramp.elements[0].color = (0.28, 0.28, 0.28, 1.0)
    rough_ramp.color_ramp.elements[1].position = 0.78
    rough_ramp.color_ramp.elements[1].color = (0.60, 0.60, 0.60, 1.0)
    nt.links.new(wear_noise.outputs["Fac"], rough_ramp.inputs["Fac"])
    nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    # Micro-grain Voronoi for tangent-space leather grain
    voronoi = nt.nodes.new("ShaderNodeTexVoronoi")
    voronoi.location = (-480, -210)
    voronoi.inputs["Scale"].default_value = 145.0
    nt.links.new(tex_coord.outputs["Object"], voronoi.inputs["Vector"])

    # Stitch seam grooves (thin band per wave cycle) ...
    seam_wave = nt.nodes.new("ShaderNodeTexWave")
    seam_wave.name = seam_wave.label = "Stitch_Seam_Wave"
    seam_wave.location = (-480, -430)
    seam_wave.wave_type = "BANDS"
    seam_wave.bands_direction = "X"
    seam_wave.inputs["Scale"].default_value = 2.4
    seam_wave.inputs["Distortion"].default_value = 0.8
    seam_wave.inputs["Detail"].default_value = 1.0
    nt.links.new(tex_coord.outputs["Object"], seam_wave.inputs["Vector"])

    seam_band = nt.nodes.new("ShaderNodeValToRGB")
    seam_band.name = seam_band.label = "Stitch_Seam_Band"
    seam_band.location = (-160, -430)
    seam_band.color_ramp.elements[0].position = 0.90
    seam_band.color_ramp.elements[1].position = 0.99
    nt.links.new(seam_wave.outputs["Fac"], seam_band.inputs["Fac"])

    # ... plus dashed stitch bumps running along each seam
    dash_wave = nt.nodes.new("ShaderNodeTexWave")
    dash_wave.name = dash_wave.label = "Stitch_Dash_Wave"
    dash_wave.location = (-480, -650)
    dash_wave.wave_type = "BANDS"
    dash_wave.bands_direction = "Y"
    dash_wave.inputs["Scale"].default_value = 40.0
    dash_wave.inputs["Distortion"].default_value = 0.0
    nt.links.new(tex_coord.outputs["Object"], dash_wave.inputs["Vector"])

    dash_band = nt.nodes.new("ShaderNodeValToRGB")
    dash_band.name = dash_band.label = "Stitch_Dash_Band"
    dash_band.location = (-160, -650)
    dash_band.color_ramp.elements[0].position = 0.42
    dash_band.color_ramp.elements[1].position = 0.58
    nt.links.new(dash_wave.outputs["Fac"], dash_band.inputs["Fac"])

    stitch_mask = nt.nodes.new("ShaderNodeMath")
    stitch_mask.name = stitch_mask.label = "Stitch_Mask"
    stitch_mask.operation = "MULTIPLY"
    stitch_mask.location = (60, -560)
    nt.links.new(seam_band.outputs["Color"], stitch_mask.inputs[0])
    nt.links.new(dash_band.outputs["Color"], stitch_mask.inputs[1])

    # Height = grain - seam groove + stitch thread
    groove = nt.nodes.new("ShaderNodeMath")
    groove.name = groove.label = "Seam_Groove"
    groove.operation = "MULTIPLY"
    groove.inputs[1].default_value = 0.65
    groove.location = (60, -430)
    nt.links.new(seam_band.outputs["Color"], groove.inputs[0])

    grain_minus_groove = nt.nodes.new("ShaderNodeMath")
    grain_minus_groove.name = grain_minus_groove.label = "Grain_Minus_Groove"
    grain_minus_groove.operation = "SUBTRACT"
    grain_minus_groove.location = (220, -320)
    nt.links.new(voronoi.outputs["Distance"], grain_minus_groove.inputs[0])
    nt.links.new(groove.outputs["Value"], grain_minus_groove.inputs[1])

    stitch_height = nt.nodes.new("ShaderNodeMath")
    stitch_height.name = stitch_height.label = "Stitch_Height"
    stitch_height.operation = "MULTIPLY_ADD"
    stitch_height.location = (380, -320)
    nt.links.new(stitch_mask.outputs["Value"], stitch_height.inputs[0])
    stitch_height.inputs[1].default_value = 0.8
    nt.links.new(grain_minus_groove.outputs["Value"], stitch_height.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (540, -260)
    bump.inputs["Strength"].default_value = 0.38
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(stitch_height.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_simple_pbr(name, color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def bind_by_height_and_side(obj, arm_obj):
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


def create_mesh_obj(name, bm, mat, col, arm_obj=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_to_collection(obj, col)
    if arm_obj is not None:
        bind_by_height_and_side(obj, arm_obj)
    return obj


def bone_parent_inverse(arm_obj, bone):
    """Inverse of the bone *tail* space.

    Blender bone parenting attaches children to the bone tail, so compensating
    with only (arm.matrix_world @ bone.matrix_local) leaves a constant residual
    offset equal to the bone vector. Including the tail translation keeps the
    child at its modeled world coordinates at rest.
    """
    tail_space = arm_obj.matrix_world @ bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0))
    return tail_space.inverted()


def build_outfit_and_accessories(arm_obj):
    col_outfit = ensure_collection("Outfit")
    col_acc = ensure_collection("Accessories")

    mat_skin = make_simple_pbr("MAT_Skin_Stylized", (0.76, 0.56, 0.44), 0.0, 0.45)
    mat_shirt = make_simple_pbr("MAT_Cotton_Charcoal", (0.09, 0.10, 0.12), 0.0, 0.85)
    mat_denim = make_simple_pbr("MAT_Denim_Dark", (0.05, 0.06, 0.09), 0.0, 0.88)
    mat_leather = make_leather_material("MAT_Leather_Heavy")
    mat_spike = make_simple_pbr("MAT_Chrome_Spike", (0.90, 0.92, 0.96), 1.0, 0.08)
    mat_chain = make_simple_pbr("MAT_Chrome_Chain", (0.82, 0.84, 0.89), 0.98, 0.14)

    body = bpy.data.objects.get("Hero_Body_Base")
    if body:
        body.data.materials.clear()
        body.data.materials.append(mat_skin)

    # 1. Inner structural shirt
    bm = bmesh.new()
    add_capsule_part(bm, (0, 0, 0.96), (0, 0, 1.48), 0.155, 0.175, 20, 6)
    create_mesh_obj("Hero_Inner_Shirt", bm, mat_shirt, col_outfit, arm_obj)

    # 2. Slim dark trousers
    bm = bmesh.new()
    add_capsule_part(bm, (0, 0, 0.90), (0, 0, 1.02), 0.165, 0.168, 20, 4)
    for s in (1.0, -1.0):
        add_capsule_part(bm, (0.10 * s, 0, 0.92), (0.105 * s, 0, 0.50), 0.088, 0.066, 16, 5)
        add_capsule_part(bm, (0.105 * s, 0, 0.50), (0.105 * s, 0.01, 0.13), 0.065, 0.052, 16, 5)
    create_mesh_obj("Hero_Trousers", bm, mat_denim, col_outfit, arm_obj)

    # 3. Heavy leather boots
    bm = bmesh.new()
    for s in (1.0, -1.0):
        add_capsule_part(bm, (0.105 * s, 0.01, 0.14), (0.105 * s, 0.015, 0.03), 0.058, 0.056, 16, 3)
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.105 * s, -0.055, 0.04)) @ Matrix.Diagonal((0.105, 0.25, 0.075, 1.0)))
    create_mesh_obj("Hero_Boots", bm, mat_leather, col_outfit, arm_obj)

    # 4. Heavy leather jacket (layered +0.022m outside inner shirt)
    bm = bmesh.new()
    add_capsule_part(bm, (0, 0.0, 0.92), (0, 0.0, 1.49), 0.188, 0.212, 24, 7)
    # Shoulder pads
    for s in (1.0, -1.0):
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.095, matrix=Matrix.Translation((0.205 * s, 0.0, 1.455)) @ Matrix.Diagonal((1.15, 1.10, 0.72, 1.0)))
        add_capsule_part(bm, (0.19 * s, 0.0, 1.45), (0.44 * s, 0.0, 1.29), 0.068, 0.058, 16, 5)
        add_capsule_part(bm, (0.44 * s, 0.0, 1.29), (0.64 * s, -0.02, 1.135), 0.056, 0.046, 16, 4)
    # Raised collar / lapels
    add_capsule_part(bm, (-0.11, -0.14, 1.40), (-0.07, -0.08, 1.54), 0.032, 0.028, 10, 3)
    add_capsule_part(bm, (0.11, -0.14, 1.40), (0.07, -0.08, 1.54), 0.032, 0.028, 10, 3)
    # Belt at waist
    add_capsule_part(bm, (0, 0, 0.96), (0, 0, 1.00), 0.198, 0.198, 24, 2)
    create_mesh_obj("Hero_Leather_Jacket", bm, mat_leather, col_outfit, arm_obj)

    # 5. Conical metallic spikes rigidly parented to shoulder & lapel bones
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        bm_s = bmesh.new()
        for i in range(4):
            off_x = (0.145 + i * 0.038) * s
            off_z = 1.505 - i * 0.012
            bmesh.ops.create_cone(
                bm_s,
                cap_ends=True,
                cap_tris=False,
                segments=12,
                radius1=0.014,
                radius2=0.001,
                depth=0.055,
                matrix=Matrix.Translation((off_x, 0.0, off_z + 0.02)) @ Matrix.Rotation(math.radians(-22 * s), 4, "Y"),
            )
        # Lapel spikes (surface-anchored on the jacket lapel line, tips facing outward)
        for i in range(2):
            lz = 1.44 + i * 0.035
            off_x = 0.095 * s
            r_j = 0.188 + (lz - 0.92) / 0.57 * (0.212 - 0.188)
            off_y = -math.sqrt(max(r_j * r_j - off_x * off_x, 0.0)) - 0.010
            bmesh.ops.create_cone(
                bm_s,
                cap_ends=True,
                cap_tris=False,
                segments=10,
                radius1=0.010,
                radius2=0.001,
                depth=0.036,
                matrix=Matrix.Translation((off_x, off_y, lz)) @ Matrix.Rotation(math.radians(78), 4, "X"),
            )
        sp_obj = create_mesh_obj(f"Jacket_Spikes_{side}", bm_s, mat_spike, col_acc)
        sp_obj.parent = arm_obj
        sp_obj.parent_type = "BONE"
        sp_obj.parent_bone = f"mixamorig:{side}Shoulder"
        sp_obj.matrix_parent_inverse = bone_parent_inverse(
            arm_obj, arm_obj.data.bones[f"mixamorig:{side}Shoulder"])

    # 6. Dangling utility chains anchored to bone chains (chain_left_01..04, chain_right_01..04)
    for side, s in (("left", 1.0), ("right", -1.0)):
        for i in range(1, 5):
            bname = f"chain_{side}_{i:02d}"
            bone = arm_obj.data.bones[bname]
            bm_c = bmesh.new()
            # Interlocking torus-like link approximated by stretched ring/capsule
            rot = Matrix.Rotation(math.radians(90 if i % 2 == 0 else 0), 4, "Z")
            bmesh.ops.create_cube(bm_c, size=1.0, matrix=rot @ Matrix.Diagonal((0.024, 0.011, 0.072, 1.0)))
            c_obj = create_mesh_obj(f"Utility_Chain_{side}_{i:02d}", bm_c, mat_chain, col_acc)
            c_obj.parent = arm_obj
            c_obj.parent_type = "BONE"
            c_obj.parent_bone = bname
            c_obj.matrix_parent_inverse = bone_parent_inverse(arm_obj, bone)
            # Position at bone midpoint
            mid = (bone.head_local + bone.tail_local) * 0.5
            c_obj.location = mid

        # Add small keychain charm at bottom link
        tip_bone = arm_obj.data.bones[f"chain_{side}_04"]
        bm_k = bmesh.new()
        bmesh.ops.create_uvsphere(bm_k, u_segments=12, v_segments=10, radius=0.022, matrix=Matrix.Translation(tip_bone.tail_local))
        k_obj = create_mesh_obj(f"Keychain_Charm_{side}", bm_k, mat_spike, col_acc)
        k_obj.parent = arm_obj
        k_obj.parent_type = "BONE"
        k_obj.parent_bone = f"chain_{side}_04"
        k_obj.matrix_parent_inverse = bone_parent_inverse(arm_obj, tip_bone)


def run_phase2(arm_obj):
    build_outfit_and_accessories(arm_obj)
