# Character v3 — Reference Analysis & Character Spec

**Reference:** 5 unique sheets received 2026-12-20 in chat, stored in `assets/reference/`
(`sheet_05` was a byte-identical duplicate of `sheet_02`, md5-verified and removed).
**Clarity verdict: EXCELLENT — clear enough for both workflows** (details in §1).
**Chosen base route (user decision): VRoid Studio export (.vrm)** — see §4.

---

## 1. Reference clarity assessment (per-sheet)

| Sheet | Content | VRoid matching | Image-to-3D |
|---|---|---|---|
| `sheet_01_turnaround_exploded.png` | FRONT/SIDE/BACK + head-unit axis + exploded clothing layers | **Excellent** — orthographic-style 3-view with 7.5-head proportion axis | Good (multi-view, but stylized 2D shading) |
| `sheet_02_face_expressions.png` | 6 expressions (neutral/smirk/angry/surprised/laugh/wink) + ear cuffs + necklaces | **Excellent** — face slider target + accessory counts | Good |
| `sheet_03_hero_pose.png` | 3/4 pose, jacket slung off right shoulder | Good | **Excellent** — best single-image I23D input |
| `sheet_04_turnaround_palette.png` | FRONT/SIDE/BACK in jacket + DETAIL head + **PALETTE chips** | **Excellent** — canonical colors + jacket-worn state | Good |
| `sheet_06_prop_material_spec.png` | Prop callouts (jacket/boot/glove/harness/jewelry) + 7 PBR material spheres | **Excellent** — accessory inventory + material specs | Excellent per-prop (each prop = separate I23D input) |

**Caveats:** (a) all sheets are stylized 2D-shaded renders, not photos — fine detail
(ribbing pitch, leather grain) is implied, not measured; (b) the jacket has two wearing
states (worn vs off-shoulder) — **canonical for the A-pose turnaround = WORN** (sheet 04);
(c) prop details vary slightly between sheets — **sheet 06 callout is authoritative**;
(d) expression sheet is for later shape-key work (animation paused).

## 2. Proportions (from sheet 01/04 axis, 7.5 heads total)

| Marker | Head units | Fraction of height | At 1.65 m |
|---|---|---|---|
| top of head | 0 | 0 % | 1.65 m |
| chin (1 head) | 1.0 | 13.3 % | 22.0 cm head height |
| shoulder | ≈ 1.75 | 23.3 % | 1.27 m |
| waist | 3.0 | 40.0 % | 0.99 m |
| hip | 4.0 | 53.3 % | 0.77 m |
| knee | ≈ 5.5 | 73.3 % | 0.44 m |
| floor | 7.5 | 100 % | 0.00 m |

Body build: slim-toned — visible collarbones, subtle abs, toned arms; narrow waist,
straight legs. Anime-stylized face (large almond eyes, small nose/lips, pointed chin).

## 3. Character inventory

**Face / head**
- Hair: black (cool blue-sheen) short choppy **wolf-cut** — layered, spiky tips, split
  curtain bangs sweeping across forehead, nape-length, ears partially exposed.
- Eyes: large almond, amber-brown iris (`#8A5A32`-ish), strong dark upper lash line,
  crisp lower lid; thin straight dark brows; small nose; neutral small lips, soft tint.
- Ears: silver jewelry — 2–3 helix cuffs + lobe studs per ear (sheet 02 close-up).
- Skin: light warm peach (chip `#E1B9A0`).

**Outfit (canonical = sheets 04/06)**
1. **Black ribbed crop tank** — scoop neck, wide straps, ends above navel (ribbed cotton).
2. **Cropped biker jacket** (worn) — black worn leather, wide lapels, asymmetric zip,
   zip cuffs, buckled side tabs at hem, chest/shoulder seams (sheet 06 callout).
3. **Cargo pants** — dark blue-charcoal, high-waisted, tapered, flap cargo pockets both
   thighs, slight stacking at boot tops (canvas).
4. **Belt** — black, brushed-steel rectangular tactical quick-release buckle.
5. **Thigh harness** — dual straps + hanging strap w/ clips (right side), tactical buckle
   (worn over pants, sheet 03/04/06).
6. **Combat boots** — black, lace-up + top buckle strap, 3–4 cm lug sole (rubber).
7. **Fingerless gloves** — black, wrist strap, padded palm/knuckle dots.

**Jewelry:** layered silver chain necklaces ×2–3 (one small pendant), silver ear cuffs.

## 4. Canonical palette (sampled from sheet 04 PALETTE chips)

| Item | Hex | Notes |
|---|---|---|
| Skin | `#E1B9A0` | shade ≈ `#C08D72` |
| Hair base | `#2A2C31` | sheen/highlight `#565E6B` (cool blue-gray) |
| Jacket leather | `#232323` | worn-biker; low-mid sheen |
| Tank ribbed cotton | `#3E3E40` | |
| Pants cargo | `#3A3E47` | |
| Boots / gloves | `#26262A` | |
| Hardware (buckles, chains, zips) | `#B4B5B7` | brushed steel, keep metallic |
| Eye iris | `#8A5A32` | amber-brown (from face sheets) |

Material specs (sheet 06): skin SSS → toon skin (soft ramp); hair aniso → toon hair +
sheen band; leather → toon, subtle sheen; ribbed cotton → matte cloth; cargo canvas →
matte cloth; brushed steel → metallic hardware; rubber sole → matte dark.

## 5. VRoid Studio build guide (chosen route)

1. **Body:** slim female, height normalized later to 1.65 m; proportions per §2
   (7.5 heads; waist high, legs straight). Skin tone `#E1B9A0`.
2. **Face:** eye size ↑, iris amber-brown, thick dark lash line; thin straight brows;
   small nose/mouth; pointed chin; neutral expression (smirk only as a later blendshape).
3. **Hair:** short — *wolf cut / messy short* preset base; spiky layered ends, split
   curtain bangs, sideburn wisps; black `#2A2C31` with blue-gray sheen highlight band.
4. **Clothes in VRoid:** crop-tank via texture/outfit layer (ribbed charcoal `#3E3E40`);
   leave legs/hands bare — pants, boots, gloves, jacket, harness come in as **anchored
   imported meshes** (§6). Export → `assets/hero_anime_base.vrm`.

## 6. Accessory/clothing meshes (imported — never generated by bpy)

Source each via image-to-3D of the sheet-06 callout (jacket, boot, glove, harness,
necklace, ear cuffs) or free anime clothing packs; drop into `assets/accessories/` and
fill `config_v3.json → accessories[]` (anchor bones are pre-wired there). For the
static A-pose renders, rigid bone anchoring is sufficient (no deformation needed).

## 7. v3 QA gates (all five renders)

1. Face/eyes/hair vs sheets 01/02/04 (style + color).
2. Outfit inventory §3 complete (7 items + jewelry), jacket **worn**.
3. Palette §4 match within a shade.
4. Proportions §2 within ±0.1 head.
5. Crisp cel highlights + clean outlines; 5 outputs in `previews/v3/`.
