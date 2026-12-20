# v2 Reference Renders (Cycles stand-in)

These five 1080×1920 images were produced by `scripts/v2/run_character_v2.py` in a
headless Linux sandbox with `V2_RENDER_ENGINE=CYCLES` (16 samples, denoised). They
are a **code-validation reference only**.

The canonical previews are EEVEE, rendered on the builder machine into
`previews/v2/` per the Blueprint (front / three_quarter / side / back /
closeup_head_jacket). EEVEE adds the clearcoat crease sheen on the leather and
material preview shading that Cycles-stand-in does not fully match.

To regenerate the reference set:

```bash
V2_RENDER_ENGINE=CYCLES V2_RENDER_SAMPLES=16 V2_PREVIEW_DIR=previews/v2_reference_cycles \
  blender --background --python scripts/v2/run_character_v2.py
```
