"""
Character v2 — procedural PBR material library.
MAT_Leather_Heavy keeps its v1 name/contract and upgrades: two-scale grain,
clearcoat crease sheen, stitch seams, edge wear.
"""
import bpy


def _new_mat(name):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (560, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _noise(nt, loc, scale, detail=6.0, rough=0.6):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.location = loc
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    return n


def _ramp(nt, loc, p0, c0, p1, c1):
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.location = loc
    r.color_ramp.elements[0].position = p0
    r.color_ramp.elements[0].color = (*c0, 1.0)
    r.color_ramp.elements[1].position = p1
    r.color_ramp.elements[1].color = (*c1, 1.0)
    return r


def _math(nt, loc, op, v1=None):
    m = nt.nodes.new("ShaderNodeMath")
    m.location = loc
    m.operation = op
    if v1 is not None:
        m.inputs[1].default_value = v1
    return m


# ---------------------------------------------------------------- leather v2

def make_leather_v2(name="MAT_Leather_Heavy"):
    mat, nt, bsdf = _new_mat(name)
    bsdf.inputs["Metallic"].default_value = 0.05
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.22

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1100, 0)

    # wear hue variation + dynamic roughness
    wear = _noise(nt, (-820, 260), 7.5)
    nt.links.new(tc.outputs["Object"], wear.inputs["Vector"])
    wear_ramp = _ramp(nt, (-560, 300), 0.30, (0.016, 0.015, 0.020), 0.72, (0.058, 0.050, 0.046))
    nt.links.new(wear.outputs["Fac"], wear_ramp.inputs["Fac"])
    nt.links.new(wear_ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # crease sheen: roughness dips where the large-scale noise peaks
    rough_ramp = _ramp(nt, (-560, 60), 0.22, (0.24, 0.24, 0.24), 0.80, (0.62, 0.62, 0.62))
    nt.links.new(wear.outputs["Fac"], rough_ramp.inputs["Fac"])
    nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

    # two-scale leather grain into one height
    voro_fine = nt.nodes.new("ShaderNodeTexVoronoi")
    voro_fine.location = (-820, -180)
    voro_fine.inputs["Scale"].default_value = 175.0
    nt.links.new(tc.outputs["Object"], voro_fine.inputs["Vector"])
    voro_macro = nt.nodes.new("ShaderNodeTexVoronoi")
    voro_macro.location = (-820, -380)
    voro_macro.inputs["Scale"].default_value = 34.0
    nt.links.new(tc.outputs["Object"], voro_macro.inputs["Vector"])

    grain = _math(nt, (-520, -260), "MULTIPLY_ADD")
    nt.links.new(voro_fine.outputs["Distance"], grain.inputs[0])
    grain.inputs[1].default_value = 0.75
    nt.links.new(voro_macro.outputs["Distance"], grain.inputs[2])

    # stitch seams (v1 contract, tuned): groove bands + dashed thread bumps
    seam_wave = nt.nodes.new("ShaderNodeTexWave")
    seam_wave.name = seam_wave.label = "Stitch_Seam_Wave"
    seam_wave.location = (-820, -600)
    seam_wave.wave_type = "BANDS"
    seam_wave.bands_direction = "X"
    seam_wave.inputs["Scale"].default_value = 2.4
    seam_wave.inputs["Distortion"].default_value = 0.8
    nt.links.new(tc.outputs["Object"], seam_wave.inputs["Vector"])
    seam_band = _ramp(nt, (-520, -600), 0.90, (0, 0, 0), 0.99, (1, 1, 1))
    seam_band.name = seam_band.label = "Stitch_Seam_Band"
    nt.links.new(seam_wave.outputs["Fac"], seam_band.inputs["Fac"])

    dash_wave = nt.nodes.new("ShaderNodeTexWave")
    dash_wave.name = dash_wave.label = "Stitch_Dash_Wave"
    dash_wave.location = (-820, -820)
    dash_wave.wave_type = "BANDS"
    dash_wave.bands_direction = "Y"
    dash_wave.inputs["Scale"].default_value = 40.0
    nt.links.new(tc.outputs["Object"], dash_wave.inputs["Vector"])
    dash_band = _ramp(nt, (-520, -820), 0.42, (0, 0, 0), 0.58, (1, 1, 1))
    dash_band.name = dash_band.label = "Stitch_Dash_Band"
    nt.links.new(dash_wave.outputs["Fac"], dash_band.inputs["Fac"])

    stitch_mask = _math(nt, (-240, -700), "MULTIPLY")
    stitch_mask.name = stitch_mask.label = "Stitch_Mask"
    nt.links.new(seam_band.outputs["Color"], stitch_mask.inputs[0])
    nt.links.new(dash_band.outputs["Color"], stitch_mask.inputs[1])

    groove = _math(nt, (-240, -540), "MULTIPLY", 0.65)
    groove.name = groove.label = "Seam_Groove"
    nt.links.new(seam_band.outputs["Color"], groove.inputs[0])
    grain_minus_groove = _math(nt, (0, -420), "SUBTRACT")
    grain_minus_groove.name = grain_minus_groove.label = "Grain_Minus_Groove"
    nt.links.new(grain.outputs["Value"], grain_minus_groove.inputs[0])
    nt.links.new(groove.outputs["Value"], grain_minus_groove.inputs[1])
    stitch_height = _math(nt, (220, -420), "MULTIPLY_ADD", 0.8)
    stitch_height.name = stitch_height.label = "Stitch_Height"
    nt.links.new(stitch_mask.outputs["Value"], stitch_height.inputs[0])
    nt.links.new(grain_minus_groove.outputs["Value"], stitch_height.inputs[2])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (420, -300)
    bump.inputs["Strength"].default_value = 0.4
    bump.inputs["Distance"].default_value = 0.0035
    nt.links.new(stitch_height.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # edge wear: sparse noise brightens hue + drops roughness slightly
    wear2 = _noise(nt, (-820, 520), 12.0, 4.0)
    nt.links.new(tc.outputs["Object"], wear2.inputs["Vector"])
    wear2_ramp = _ramp(nt, (-560, 520), 0.62, (0, 0, 0), 0.78, (1, 1, 1))
    nt.links.new(wear2.outputs["Fac"], wear2_ramp.inputs["Fac"])
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.location = (-240, 380)
    nt.links.new(wear2_ramp.outputs["Color"], mix_col.inputs["Factor"])
    nt.links.new(wear_ramp.outputs["Color"], mix_col.inputs[6])
    mix_col.inputs[7].default_value = (0.085, 0.075, 0.068, 1.0)
    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])
    return mat


# ---------------------------------------------------------------- others

def make_simple(name, color, metallic=0.0, roughness=0.5, coat=0.0, coat_r=0.25):
    mat, nt, bsdf = _new_mat(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs and coat > 0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_r
    return mat, nt, bsdf


def make_skin():
    mat, nt, bsdf = _new_mat("MAT_Skin_Hero")
    bsdf.inputs["Base Color"].default_value = (0.71, 0.51, 0.41, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.48
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.08
        bsdf.inputs["Subsurface Radius"].default_value = (0.36, 0.16, 0.09)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, 0)
    pores = _noise(nt, (-460, -120), 190.0, 3.0, 0.55)
    nt.links.new(tc.outputs["Object"], pores.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-160, -120)
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(pores.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    red = _noise(nt, (-460, 160), 5.0)
    nt.links.new(tc.outputs["Object"], red.inputs["Vector"])
    red_ramp = _ramp(nt, (-160, 160), 0.35, (0.66, 0.44, 0.36), 0.75, (0.76, 0.55, 0.45))
    nt.links.new(red.outputs["Fac"], red_ramp.inputs["Fac"])
    nt.links.new(red_ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def make_fabric(name, color, roughness=0.85, weave_scale=180.0, sheen=0.15):
    mat, nt, bsdf = _new_mat(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, 0)
    w1 = nt.nodes.new("ShaderNodeTexWave")
    w1.location = (-460, -100)
    w1.inputs["Scale"].default_value = weave_scale
    w1.bands_direction = "X"
    nt.links.new(tc.outputs["Object"], w1.inputs["Vector"])
    w2 = nt.nodes.new("ShaderNodeTexWave")
    w2.location = (-460, -320)
    w2.inputs["Scale"].default_value = weave_scale
    w2.bands_direction = "Y"
    nt.links.new(tc.outputs["Object"], w2.inputs["Vector"])
    mul = _math(nt, (-220, -200), "MULTIPLY")
    nt.links.new(w1.outputs["Fac"], mul.inputs[0])
    nt.links.new(w2.outputs["Fac"], mul.inputs[1])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (0, -200)
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.0012
    nt.links.new(mul.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat, nt, bsdf, tc


def make_denim():
    mat, nt, bsdf, tc = make_fabric("MAT_Denim_Dark", (0.055, 0.065, 0.095), 0.86, 240.0, 0.1)
    # knee/thigh fold bands: horizontal wave masked to the knee zone
    fold = nt.nodes.new("ShaderNodeTexWave")
    fold.location = (-460, -540)
    fold.wave_type = "BANDS"
    fold.bands_direction = "Z"
    fold.inputs["Scale"].default_value = 22.0
    fold.inputs["Distortion"].default_value = 2.5
    nt.links.new(tc.outputs["Object"], fold.inputs["Vector"])
    fold_bump = nt.nodes.new("ShaderNodeBump")
    fold_bump.location = (240, -320)
    fold_bump.inputs["Strength"].default_value = 0.22
    fold_bump.inputs["Distance"].default_value = 0.002
    nt.links.new(fold.outputs["Fac"], fold_bump.inputs["Height"])
    # chain the weave bump normal into the fold bump
    weave_bump = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBump" and n != fold_bump][0]
    nt.links.new(weave_bump.outputs["Normal"], fold_bump.inputs["Normal"])
    nt.links.new(fold_bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_hair():
    mat, nt, bsdf = make_simple("MAT_Hair_Dark", (0.022, 0.019, 0.022), 0.0, 0.38)
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = 0.8
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.15
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-700, 0)
    streak = _noise(nt, (-460, -150), 40.0, 2.0, 0.5)
    nt.links.new(tc.outputs["Object"], streak.inputs["Vector"])
    ramp = _ramp(nt, (-220, -150), 0.35, (0.012, 0.010, 0.013), 0.7, (0.045, 0.04, 0.05))
    nt.links.new(streak.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def make_eye_materials():
    sclera, nt, bsdf = make_simple("MAT_Eye_Sclera", (0.88, 0.87, 0.85), 0.0, 0.22, coat=0.6, coat_r=0.06)
    iris, nt2, b2 = make_simple("MAT_Eye_Iris", (0.11, 0.16, 0.13), 0.0, 0.18, coat=0.6, coat_r=0.06)
    pupil, nt3, b3 = make_simple("MAT_Eye_Pupil", (0.008, 0.008, 0.01), 0.0, 0.12, coat=0.6, coat_r=0.06)
    return sclera, iris, pupil


def build_materials():
    mats = {}
    mats["MAT_Leather_Heavy"] = make_leather_v2()
    mats["MAT_Skin_Hero"] = make_skin()
    shirt, *_ = make_fabric("MAT_Cotton_Charcoal", (0.085, 0.095, 0.115), 0.85, 170.0, 0.22)
    mats["MAT_Cotton_Charcoal"] = shirt
    mats["MAT_Denim_Dark"] = make_denim()
    boot, *_ = make_simple("MAT_Boot_Leather", (0.035, 0.028, 0.026), 0.0, 0.5, coat=0.18, coat_r=0.3)
    mats["MAT_Boot_Leather"] = boot
    sole, *_ = make_simple("MAT_Boot_Sole", (0.018, 0.018, 0.02), 0.0, 0.62)
    mats["MAT_Boot_Sole"] = sole
    lace, *_ = make_simple("MAT_Lace", (0.055, 0.05, 0.045), 0.0, 0.7)
    mats["MAT_Lace"] = lace
    spike, *_ = make_simple("MAT_Chrome_Spike", (0.9, 0.92, 0.96), 1.0, 0.07)
    mats["MAT_Chrome_Spike"] = spike
    chain, *_ = make_simple("MAT_Chrome_Chain", (0.82, 0.84, 0.89), 0.98, 0.14)
    mats["MAT_Chrome_Chain"] = chain
    zipm, *_ = make_simple("MAT_Zipper_Metal", (0.62, 0.63, 0.66), 0.95, 0.28)
    mats["MAT_Zipper_Metal"] = zipm
    mats["MAT_Hair_Dark"] = make_hair()
    sclera, iris, pupil = make_eye_materials()
    mats["MAT_Eye_Sclera"] = sclera
    mats["MAT_Eye_Iris"] = iris
    mats["MAT_Eye_Pupil"] = pupil
    belt, *_ = make_simple("MAT_Belt_Leather", (0.03, 0.024, 0.022), 0.0, 0.45, coat=0.2)
    mats["MAT_Belt_Leather"] = belt
    print(f"[v2] materials: {len(mats)}")
    return mats
