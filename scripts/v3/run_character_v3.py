"""
Character v3 — master entry point (headless or interactive).

  /Applications/Blender.app/Contents/MacOS/Blender --background \
      --python scripts/v3/run_character_v3.py

Pipeline: import anime base (.vrm/.glb/.fbx) -> normalize (1.65 m, feet on
floor, mixamorig rig contract) -> toon/cel materials + outlines -> accessory
anchoring -> studio -> save character_v3.blend -> render 5 turnaround previews
(1080x1920 EEVEE) into previews/v3/.

STATIC A-POSE ONLY — no animation work in this phase.

Env: V3_BASE_MODEL, V3_RENDER_ENGINE=CYCLES (stand-in), V3_RENDER_SAMPLES,
V3_PREVIEW_DIR, V3_RES_PERCENT, V3_FORCE_CEL=1, V3_NO_RENDER=1.
"""
import os
import sys
import time

_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_SCRIPTS, "v3"))

import bpy  # noqa: E402

from v3_common import clear_scene, load_config  # noqa: E402
import v3_import  # noqa: E402
import v3_materials  # noqa: E402
import v3_accessories  # noqa: E402
import v3_studio  # noqa: E402


def setup_render(cfg):
    sc = bpy.context.scene
    samples = int(os.environ.get("V3_RENDER_SAMPLES", 0)) or cfg["render"].get("samples", 64)
    engine = os.environ.get("V3_RENDER_ENGINE", "EEVEE").upper()
    if engine == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
    else:
        for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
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
    sc.render.resolution_percentage = int(os.environ.get("V3_RES_PERCENT", 100))
    sc.render.film_transparent = False
    # anime/toon colors are authored flat — AgX desaturates them badly
    sc.view_settings.view_transform = "Standard"


def render_previews(cfg, lm_h, cam):
    out_dir = os.environ.get("V3_PREVIEW_DIR") or os.path.join(
        os.path.dirname(_SCRIPTS), cfg["render"]["output_dir"])
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    for view in cfg["render"]["views"]:
        v3_studio.aim_camera(cam, lm_h, view)
        sc.render.filepath = os.path.join(out_dir, view["file"])
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[v3] rendered {view['file']} in {time.time() - t0:.1f}s")
    return out_dir


def main():
    t0 = time.time()
    cfg = load_config()
    clear_scene()
    setup_render(cfg)

    meshes, arm, all_objs = v3_import.import_base(cfg)
    v3_import.normalize_scale_and_ground(meshes, cfg)
    v3_import.normalize_rig(arm, meshes, cfg)
    v3_import.a_pose_report(arm)

    force_cel = os.environ.get("V3_FORCE_CEL", "") == "1"
    v3_materials.toonify_all(meshes, cfg, force_cel=force_cel)
    v3_materials.apply_outlines(meshes, cfg)
    v3_accessories.anchor_accessories(cfg, arm)

    lm_h = cfg["base_asset"]["target_height_m"]
    cam = v3_studio.build_studio(cfg, lm_h)

    root = os.path.dirname(_SCRIPTS)
    blend_path = os.path.join(root, "character_v3.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[v3] saved {blend_path}")

    if os.environ.get("V3_NO_RENDER", "") != "1":
        out_dir = render_previews(cfg, lm_h, cam)
        print(f"[v3] previews in {out_dir}")
    print(f"[v3] total {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
