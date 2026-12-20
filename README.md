# 3D Character Pipeline Blueprint — Local Runtime

Deterministic, code-driven Blender 5.0 character rig and asset pipeline implemented from the Google Doc specification **3D Character Pipeline Blueprint**.

## Structure
- `config.json` — Scene, render, loop, and verification keyframe configuration.
- `manifest.json` — Canonical asset manifest detailing armature bones, meshes, PBR materials, scripts, and preview outputs.
- `character_pipeline.blend` — Generated Blender 5.0 scene with rigged character, layered heavy leather jacket, procedural PBR shaders, conical metal spikes, dangling waist utility chains (bone chains + `DAMPED_TRACK` constraints), cyclic 120-frame dance loop, and cinematic multi-point lighting.
- `scripts/`
  - `phase1_base_rig.py` — Humanoid base mesh + Mixamo-compatible armature + baseline lighting/camera.
  - `phase2_outfit_assets.py` — Layered heavy leather jacket, inner clothing, custom procedural leather PBR shader, metal spikes, and waist utility chains.
  - `phase3_animation_physics.py` — Seamless cyclic dance loop keyframes + secondary inertia on chains/jacket tails.
  - `phase4_lighting_render.py` — Cinematic 3-point + rim lighting, DOF camera, and verification keyframe PNG export.
  - `run_pipeline.py` — End-to-end deterministic runner.
- `previews/` — Exported verification PNG keyframes (`preview_01_rest.png`, `preview_02_mid.png`, `preview_03_apex.png`, `preview_04_loop.png`).

## Running Headlessly
```bash
/Applications/Blender.app/Contents/MacOS/Blender -b -P scripts/run_pipeline.py
```
