# Assets

## `hero_base_body.glb` (committed, 940 KB)

The Tier-A base humanoid for the v2 hero character: CC0, fully reproducible.

| Property | Value |
|---|---|
| Contents | `Hero_Body_Base`-equivalent body mesh (19,158 verts, full head/face/hands/feet), `Hero_Eye_Left/Right` spheres, armature `Human.rig` |
| Rig | 52 bones named `mixamorig:*` (Mixamo/BVH contract: Hips, Spine×3, Neck, Head, Shoulders/Arms/ForeArms/Hands, 3-segment fingers, UpLeg/Leg/Foot/ToeBase) with painted skin weights |
| Height | 1.82 m (scaled from 1.851 m evaluated) |
| Face direction | −Y |
| Generator | MPFB 2.0.18 (`HumanService.create_human` + `add_builtin_rig(human, "mixamo", import_weights=True)`), headless Blender (bpy 5.0) |

### Provenance & license

- MPFB2 is GPL-3.0-or-later (code), MakeHuman is AGPL; **all MakeHuman/MPFB core assets are CC0** and the MakeHuman project explicitly claims **no rights over generated output** ("exports, generated data, saved models … are your data").
- Therefore this generated mesh is safe to commit and to use in the pipeline. No third-party skin/eye/teeth asset packs were used (those are optional Tier-C packs, never committed).

### Macro parameters (used at generation)

`gender 0.0, age 0.38, muscle 0.58, weight 0.42, proportions 0.55, height 0.80, cupsize 0.25, firmness 0.6; ethnicity caucasian 0.75 / african 0.15 / asian 0.10` → scaled by `1.82 / evaluated_height`; eye spheres r=0.0128 m at `(±0.0325, face_front + 0.026, crown − 0.112)`.

### Regenerating (only if needed)

1. `pip install bpy` (Blender ≥ 4.2; validated on 5.0).
2. Fetch MPFB2 source: `https://codeload.github.com/makehumancommunity/mpfb2/zip/refs/heads/master`, extract, add `<extract>/src` to `sys.path`.
3. Register headlessly with two shims (see `docs/CHARACTER_V2_ARCHITECTURE.md` §1): wrap `bpy.utils.extension_path_user` (fallback to a writable dir on ValueError), set `mpfb.get_preference = lambda key, default=None: default`, then `mpfb.register()`.
4. `HumanService.create_human()` → set the macro values above via `HumanObjectProperties.set_value(...)` + `TargetService.reapply_macro_details(human)` → `HumanService.add_builtin_rig(human, "mixamo", import_weights=True)` → add the eye spheres → `bpy.ops.export_scene.gltf(export_format='GLB', export_apply=True, export_yup=True)`.

The v2 pipeline (`scripts/v2/run_character_v2.py`) imports this GLB and dresses it programmatically — the builder never needs MPFB installed.
