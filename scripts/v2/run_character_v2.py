"""
Character v2 — master build & render entry point (headless or interactive).

  /Applications/Blender.app/Contents/MacOS/Blender --background \
      --python scripts/v2/run_character_v2.py

Pipeline:
  1. import CC0 base humanoid (body + eyes + mixamorig rig) from assets/
  2. utility bones (jacket tails, waist chains)
  3. procedural PBR materials (MAT_Leather_Heavy v2 ...)
  4. hero outfit, accessories, groomed hair
  5. studio cyclorama + lighting + camera
  6. save character_v2.blend + render the 5 turnaround previews (1080x1920)

Renderer: EEVEE by default (canonical, per the Blueprint); set
V2_RENDER_ENGINE=CYCLES for a CPU Cycles stand-in (e.g. in CI sandboxes).
Set V2_PREVIEW_DIR to override the output directory (default previews/v2).
"""
import os
import sys
import time

_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_SCRIPTS, "v2"))

import bpy  # noqa: E402

from v2_common import clear_scene, body_landmarks  # noqa: E402
import v2_base_import  # noqa: E402
import v2_materials  # noqa: E402
import v2_outfit  # noqa: E402
import v2_accessories  # noqa: E402
import v2_hair_cards  # noqa: E402
import v2_studio  # noqa: E402


def load_config():
    import json
    root = os.path.dirname(_SCRIPTS)
    with open(os.path.join(root, "config_v2.json")) as f:
        return json.load(f)


def setup_render(cfg):
    sc = bpy.context.scene
    samples = int(os.environ.get("V2_RENDER_SAMPLES", 0)) or cfg["render"].get("samples", 64)
    engine = os.environ.get("V2_RENDER_ENGINE", "EEVEE").upper()
    if engine == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
    else:
        # BLENDER_EEVEE_NEXT on 4.2+, BLENDER_EEVEE on older
        engines = {"BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"}
        for e in engines:
            try:
                sc.render.engine = e
                if sc.render.engine == e:
                    break
            except TypeError:
                continue
        for attr in ("taa_render_samples", "taa_samples"):
            if hasattr(sc.eevee, attr):
                setattr(sc.eevee, attr, samples)
                break
    res = cfg["render"]["resolution"]
    sc.render.resolution_x = res[0]
    sc.render.resolution_y = res[1]
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False


def render_previews(cfg, lm, cam):
    out_dir = os.environ.get("V2_PREVIEW_DIR") or os.path.join(
        os.path.dirname(_SCRIPTS), cfg["render"]["output_dir"])
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    for view in cfg["render"]["views"]:
        v2_studio.aim_camera(cam, lm, view)
        sc.render.filepath = os.path.join(out_dir, view["file"])
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[v2] rendered {view['file']} in {time.time() - t0:.1f}s")
    return out_dir


def main():
    t0 = time.time()
    cfg = load_config()
    clear_scene()
    setup_render(cfg)

    mats = v2_materials.build_materials()
    body, arm, eyes, lm = v2_base_import.build_base(cfg, mats)
    v2_outfit.build_outfit(cfg, lm, body, arm, mats)
    v2_accessories.build_accessories(cfg, lm, body, arm, mats)
    v2_hair_cards.build_hair(cfg, lm, body, mats)
    cam = v2_studio.build_studio(cfg, lm)

    root = os.path.dirname(_SCRIPTS)
    blend_path = os.path.join(root, "character_v2.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[v2] saved {blend_path}")

    out_dir = render_previews(cfg, lm, cam)
    print(f"[v2] previews in {out_dir}")
    print(f"[v2] total {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
