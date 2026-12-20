# Character v3 — ANIME GIRL Pipeline Architecture (v2 CANCELLED)

> **Status:** v2 (male biker-jacket character) is CANCELLED — visual QA on `previews/v2/`
> failed (giant bucket collar, detached tube sleeves, sphere shoulders, thin zipper,
> porcupine hair, stepped eyebrows, boxy boots with toes poking through). Those
> failure modes are now hard constraints for v3.

## 0. Iron rules (from the pivot directive)

1. **NO character geometry from raw `bpy`/bmesh math** — no cylinders/lofts/spheres for
   hair, face, clothes, skirts/pants or shoes. It always looks broken.
2. Target character = **the anime girl in the reference image** (exact face, eyes, hair
   style/color, outfit, colors, proportions, accessories).
3. `bpy` code is allowed **only** for: import, scale/rig normalization, anime/toon
   material tuning (cel shading, crisp skin/eye/hair highlights, clean outlines),
   accessory anchoring, studio lighting, camera rig, rendering.
4. **STATIC A-POSE ONLY** — no dance, no animation.
5. Verification = the same 5 × 1080×1920 EEVEE turnaround into `previews/v3/`:
   `front.png`, `three_quarter.png`, `side.png`, `back.png`, `closeup_face_outfit.png`.

## 1. Reference image — STATUS: **NOT RECEIVED** (as of 2026-12-20)

The reference image did not arrive with the pivot message (no chat attachment), is not
in the workspace, and is not among the 30 most recent images in the connected Google
Drive. The image-dependent work (exact color extraction, accessory list, VRoid slider
mapping, likeness verdict) is blocked until it arrives.

**Where to put it:** `assets/reference/character_reference.png` (or just attach it in
chat — either works).

### Clearness checklist (how the image will be assessed for image-to-3D / VRoid matching)

| Criterion | Good | Risky |
|---|---|---|
| Resolution | ≥ 1024 px on the character's longest side | < 512 px, heavy JPEG mush |
| Angle | front or slight ¾, face clearly visible | strong perspective, back view only |
| Coverage | full body **or** bust + full outfit visible | cropped outfit details |
| Occlusion | hands/hair/accessories visible | props covering the body |
| Lighting | flat/even | heavy shadow, blown highlights |
| Color | distinct palette per garment | monochrome / extreme filter |
| Detail | hair strands, accessory shapes, shoe/sock edges readable | blur, watermarks over the design |
| Extra views | optional: back view / detail shots | single tiny thumbnail |

If the image is borderline we can still proceed **VRoid-first** (VRoid Studio sliders
matched by eye) and use image-to-3D only for accessory shapes.

## 2. Base-mesh sourcing decision (Tier A — IMPORTED, never generated from math)

| Option | How | Pros | Cons | Verdict |
|---|---|---|---|---|
| **A. VRoid Studio export** | Free VRoid Studio → style to match reference → export `.vrm` | Real anime topology + blendshapes, toon-ready textures (MToon), clean humanoid rig, you own the model | Likeness depends on slider matching | **RECOMMENDED primary** |
| **B. Image-to-3D** | Tripo/Meshy/etc. (external service) with the reference → `.glb` | Direct likeness from the image | Topology/rig quality varies; must verify rig; texture quality varies | Use for accessories or if likeness is critical |
| **C. Pre-made CC base** | CC-licensed anime base mesh | Fast | License homework; likeness low | Fallback only |

The pipeline accepts **`.vrm` / `.glb` / `.gltf` / `.fbx`** interchangeably
(`V3_BASE_MODEL` env or `config_v3.json → base_asset.path`). `.vrm` needs the free
**VRM Add-on for Blender** (supports Blender 4.2+ / 5.x) on the builder machine.

Normalization (code): evaluated-bounds height → **1.65 m**, feet on `z=0`, face
direction forced to **−Y**, A-pose sanity report.

## 3. Rig — Mixamo-compatible humanoid contract

`scripts/v3/v3_import.py` renames armature bones **and their matching vertex groups**
to the canonical `mixamorig:*` set (Hips, Spine×3, Neck, Head, Shoulders/Arms/
ForeArms/Hands, 3-segment fingers, UpLeg/Leg/Foot/ToeBase) from any of:

- `mixamorig:*` (already canonical — idempotent)
- VRoid / Blender VRM: `J_Bip_C_Hips`, `J_Bip_L_Shoulder`, `J_Bip_L_FThumb1`, …
- Unity humanoid / generic: `Hips`, `Spine`, `LeftShoulder`, `L_Shoulder`, …
- `Bip001_*`

Unknown bones are kept as-is and reported. Original names are preserved in
`bone["v3_original_name"]`. This keeps the existing `Hero_Rig_Mixamo` contract so BVH
mocap can plug in later.

## 4. Toon / cel materials (`scripts/v3/v3_materials.py`)

Per-material class (auto-classified by name: `skin / hair / eyes / cloth / shoes /
accessory`, config-tunable):

- **Cel diffuse:** `Diffuse → Shader to RGB → ColorRamp` (2–3 near-hard stops:
  shadow tint → lit color), multiplied by the base texture when one exists (VRoid
  texture grids survive). EEVEE-only node (`Shader to RGB`); in Cycles the pipeline
  auto-falls back to plain Principled so smoke tests still run.
- **Crisp highlights:** face/eye/hair sheen band via `Layer Weight (facing) → ramp`;
  eye materials keep high specular.
- **Clean outlines:** inverted-hull `Solidify` modifier (`use_flip_normals`,
  `material_offset → MAT_V3_Outline` black emission + backface culling), width
  per class (thin on hair/face, heavier on cloth). Skipped on alpha-blended materials
  (eyelashes/eyeline) and eyes. Modifier order is forced *after* the Armature.

## 5. Accessories (`scripts/v3/v3_accessories.py`) — anchor, don't sculpt

Config-driven list: `{name, source_file?, target_object?, bone, location, rotation,
scale}`. The code imports accessory meshes (if provided as `.glb/.fbx/.obj`) or finds
them among imported objects, then rigid-bone-parents them with world-position
preservation. Nothing about an accessory is ever generated from math.

## 6. Studio & camera (`scripts/v3/v3_studio.py`)

- Infinite cove (inward dome + floor) — camera stays inside at every azimuth (the v2
  wall blocked the 180° view).
- Toon-friendly flat lighting: soft key + fill + two rims + bright neutral world.
- 5 views × 1080×1920 @ EEVEE into `previews/v3/`:
  `front` (0°), `three_quarter` (45°), `side` (90°), `back` (180°),
  `closeup_face_outfit` (25°, tight on face + upper outfit).

## 7. Entry point & environment

```
/Applications/Blender.app/Contents/MacOS/Blender --background \
    --python scripts/v3/run_character_v3.py
```

| Env var | Effect |
|---|---|
| `V3_BASE_MODEL` | override base-mesh path (`.vrm/.glb/.gltf/.fbx`) |
| `V3_RENDER_ENGINE=CYCLES` | CPU stand-in (sandbox); cel shading auto-degrades |
| `V3_RENDER_SAMPLES` | sample count (default 64) |
| `V3_PREVIEW_DIR` | output dir (default `previews/v3`) |
| `V3_RES_PERCENT` | resolution percentage for smoke tests |
| `V3_FORCE_CEL=1` | build cel node graphs even in Cycles (code-path test) |
| `V3_NO_RENDER=1` | build + save `.blend` only |

Output: `character_v3.blend` + the 5 previews.

## 8. Status update (2026-12-20 — reference received)

The reference sheets arrived in chat (5 unique sheets, now in `assets/reference/`).
Clarity verdict: **EXCELLENT** — full analysis, palette, proportions, inventory and the
VRoid build guide are in **`docs/CHARACTER_V3_SPEC.md`**. Resolved: palette →
`config_v3.json → materials.classes`, hair/outfit/accessory inventory → `config_v3.json →
accessories` + SPEC §3, VRoid slider guide → SPEC §5.

Still pending (not blocked on the image):

- `assets/hero_anime_base.vrm` — VRoid Studio export on the Mac (SPEC §5)
- Accessory/clothing meshes in `assets/accessories/` (jacket, gloves, belt, harness,
  boots, necklace, ear cuffs) — image-to-3D from the sheet-06 callouts or free packs
  (SPEC §6); all entries in `config_v3.json → accessories` are pre-wired and optional
  (`required: false` warns and skips)
- The 5 EEVEE renders → `previews/v3/` (Mac builder), then the likeness verdict
