# Character v2 — Hero Character Architecture

> ⚠️ **DEPRECATED / CANCELLED (2026-12-20):** the male biker-jacket character target was
> cancelled after visual QA failed on `previews/v2/`. The pipeline is superseded by
> **`docs/CHARACTER_V3_ARCHITECTURE.md`** (anime-girl target). This document is kept
> for reference only.

**Goal:** replace the v1 primitive placeholder with a hero-grade stylized-realistic male
character (static A-pose), rigged to `Hero_Rig_Mixamo`, dressed in the hero outfit from the
*3D Character Pipeline Blueprint* (Google Doc `14WXwyDMx4lJMKL3p9KTw_c8xr5huO6lQXr380CdeOGE`).

**Status of this document:** v2 phase 1 — architecture + deterministic build scripts +
turnaround verification plan. **No dance/animation work in this phase**;
`scripts/phase3_animation_physics.py` is intentionally not invoked.

---

## 1. Core architecture decision — import vs generate

| Tier | What | Source | Where |
|------|------|--------|-------|
| **A — IMPORTED** | Base anatomy: body, head, face (jawline, nose, ears, eyes sockets), neck, hands/fingers — clean quad topology, 52-bone Mixamo rig (`mixamorig:*` names) with painted skin weights | **MPFB2** (MakeHuman Project for Blender 2, v2.0.18) — **output is CC0** ("MakeHuman project makes no claim whatsoever over output") | `assets/hero_base_body.glb` (committed, 0.9 MB) |
| **B — GENERATED** | Everything else, in deterministic Blender Python: utility rig bones, full outfit (jacket, lapels, collar, zipper, tails, shirt, trousers, boots), materials, spikes, chains, belt, zippers, charms, hair cards, brows, studio, camera, renders | `scripts/v2/*.py` | repo |
| **C — OPTIONAL EXTERNAL** | MPFB asset packs (skins, lashes, teeth) for future face upgrades | makehumancommunity.org asset packs | local only, never committed |

We do **not** fake photoreal anatomy from primitives. The CC0 base mesh carries the face,
hands and deformation topology; our scripts carry design, tailoring and micro-detail.

### Why MPFB2
- Free/open (GPL code, **CC0 assets & output**), runs inside Blender ≥ 4.2 — confirmed working on Blender 5.0.
- Parametric: athletic build, proportions, facial structure (macro + fine targets).
- Ships a **built-in `mixamo` rig preset** — the exported skeleton already uses the exact
  `mixamorig:*` naming our `Hero_Rig_Mixamo` contract (and future Mixamo/BVH mocap) requires,
  including full finger chains.
- Scriptable (`script_samples/` in the MPFB2 repo) — the base can be regenerated or
  re-parameterized headlessly.

### Provenance & license (committed asset)
`assets/hero_base_body.glb` was generated with MPFB2 2.0.18 (male, age 0.38, muscle 0.58,
weight 0.42, proportions 0.55, height 0.80; caucasian 0.75 / african 0.15 / asian 0.10),
scaled to exactly 1.82 m, rigged with `HumanService.add_builtin_rig(..., "mixamo",
import_weights=True)`, plus two procedural eyeball spheres. Per the MakeHuman project's
license statement, model output is unencumbered (CC0 basis assets); see `assets/README.md`.
This makes the pipeline reproducible **without** requiring MPFB to be installed.

---

## 2. Rig plan — `Hero_Rig_Mixamo` v2

The imported armature (52 bones) is the new skeleton core. `scripts/v2/v2_base_import.py`
appends the v1 utility bones, preserving every v1 bone name:

```
mixamorig:*          (52 — hips, spine x3, neck, head, shoulders, arms, hands + fingers,
                      legs, feet, toes — imported with painted weights)
jacket_tail_left     (new — coat-tail flap inertia)
jacket_tail_right    (new)
chain_left_01..04    (new — waist utility chain)
chain_right_01..04   (new)
```

62 bones total. This is a strict superset of the v1 manifest list — existing tooling keeps
working, and full finger chains make real Mixamo/BVH dance retargeting plug-and-play later.

**Binding rules**
- Body: imported painted weights (do not overwrite).
- Jacket shell/shirt: height-band → `Spine2 / Spine1 / Spine / Hips`.
- Coat-tail panels: blended `Hips` ↔ `jacket_tail_left/right` (top rows → Hips,
  bottom rows → tail bones) so the flaps visibly lag later.
- Sleeves: nearest-arm-chain (`Shoulder / Arm / ForeArm / Hand`) from vertex position.
- Trousers/boots: nearest-leg-chain (`UpLeg / Leg / Foot / ToeBase`).
- Spikes/chain links/charms: rigid bone-parenting with **tail-space compensation**
  (`bone_parent_inverse()` — the v1 lesson: Blender bone parenting attaches at the bone tail).

## 3. Outfit construction (generated)

All garments are **tailored panels**, not capsules:

- **Jacket shell** — cylindrical grid around the torso (radius = measured body profile +
  0.032 m), Shrinkwrap→body, Solidify 0.014, Bevel 0.0025, Subsurf 1. Waist suppression,
  hem flare. Front opening overlapped by the zipper placket.
- **Sleeves** — tubes swept along the arm line (shoulder→wrist landmarks), shrinkwrapped,
  solidified; elbow ease via the shrinkwrap + a soft crease ring.
- **Folded lapels** — two multi-segment strips folded outward from the front seam
  (analytic placement, slight twist), sitting on the shell.
- **High collar** — neck band, tilted up at the back, attached over the shell top.
- **Asymmetric zipper** — diagonal front closure (left chest → right hip): two tooth rows
  (instanced small boxes along a spline), slider box + pull tab.
- **Cuff straps + buckles** — wrist bands with buckle frames.
- **Coat tails** — two flared panels (waist → mid-thigh, back-sides), weights blended to
  `jacket_tail_left/right`.
- **Shirt** — inner charcoal layer with V-neck band + hem strip visible under the jacket.
- **Trousers** — hip block + leg tubes, shrinkwrapped 0.012 offset; knee/thigh fold bands
  (geometry rings + material crease bump).
- **Boots** — chunky laced engineering boots: sole slabs + heel, shrinkwrapped uppers,
  toe caps, 2×6 eyelets, crossed laces.

## 4. Materials (all procedural, generated)

- `MAT_Leather_Heavy` **v2** (same name as v1 — manifest continuity): two-scale Voronoi
  micro-grain + macro cell, wear-hue + dynamic roughness (v1), clearcoat (coat weight 0.35,
  coat roughness 0.22) with crease sheen dips, stitch-seam grooves + dashed stitch bumps
  (v1 graph, tuned), noise-masked edge wear (lightened hue, roughness drop).
- `MAT_Skin_Hero` — warm base, subtle subsurface, pore-scale noise bump, redness variation.
- `MAT_Cotton_Charcoal` v2 — woven wave×wave bump, sheen.
- `MAT_Denim_Dark` v2 — diagonal weave + knee fold band bump.
- `MAT_Boot_Leather`, `MAT_Boot_Sole` (rubber), `MAT_Lace` (braided bump).
- `MAT_Chrome_Spike` v2, `MAT_Chrome_Chain`, `MAT_Zipper_Metal`.
- `MAT_Hair_Dark` — near-black, anisotropic 0.8, strand-scale streak bump.
- `MAT_Eye_Sclera` (coat 0.6), `MAT_Eye_Iris`, `MAT_Eye_Pupil`.

## 5. Micro-details & accessories (generated)

- Flanged conical chrome spikes on shoulder pads and folded lapels — tip along the surface
  normal, base plate embedded (zero floating, zero inward flips — placement computed from
  the finished jacket geometry).
- Waist utility chains: **true interlocking torus links** (alternating 90° twist along a
  catenary), bone-parented per link; belt loops anchor the roots.
- Belt band + buckle, pocket zippers (short tooth strips), keychain charms at chain tips.
- Hair: groomed curved card strips (fixed-seed placement on the scalp), swept back;
  eyebrow strips on the brow ridge.

## 6. Verification deliverables (static, no dance)

5 × 1080×1920 EEVEE renders to `previews/v2/` on a studio cyclorama, neutral relaxed
A-pose (the MPFB base stands in a relaxed down-forward arm pose — kept as the neutral):

1. `front.png` (azimuth 0°)
2. `three_quarter.png` (azimuth 45°)
3. `side.png` (azimuth 90°)
4. `back.png` (azimuth 180°)
5. `closeup_head_jacket.png` (azimuth 25°, framed on head/hair/collar/lapel spikes/leather)

QA rules carried over from v1 Blueprint: silhouette & interpenetration, accessory binding,
visual uniformity (identical lighting/camera distance across the four turntable views).

## 7. Determinism & controls

Everything is parameterized in `config_v2.json` (heights, offsets, spike counts, chain
lengths, camera views, render settings). No randomness except `seed`-fixed hair placement.
`run_character_v2.py` is the single entry point:

```
Blender -b -P scripts/v2/run_character_v2.py
```

It builds the scene, saves `character_v2.blend`, and renders the 5 previews.
Canonical verification is EEVEE on the Mac builder (per Blueprint §3).

Environment overrides (all optional):

| Var | Effect |
|---|---|
| `V2_RENDER_ENGINE=CYCLES` | Cycles CPU stand-in (sandbox smoke tests) |
| `V2_RENDER_SAMPLES=<n>` | sample count (default 64 from config) |
| `V2_PREVIEW_DIR=<path>` | output directory (default `previews/v2`) |

`previews/v2_reference_cycles/` holds a Cycles-stand-in reference set produced in the
Linux sandbox (see its README); it is not the canonical EEVEE output.

Known first-pass follow-ups (documented, not blocking): coat-tail inertia bones are
rig-only (no cloth sim in static renders), eye/iris/pupil pieces are rigid-parented to
`mixamorig:Head`, and hair is card-based (Tier-C MPFB hair/skin packs can upgrade it).

## 8. Explicitly out of scope (this phase)

- Dance/motion (phase 3) — paused by directive.
- Facial animation shapes, teeth/tongue, fingernails.
- Photoreal skin textures (procedural now; MPFB skins are a later upgrade via tier C).
