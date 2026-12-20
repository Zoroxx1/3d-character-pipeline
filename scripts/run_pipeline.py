"""
Master runner for 3D Character Pipeline Blueprint (Phases 1–4).
Saves character_pipeline.blend and exports 4 verification keyframe PNGs.
"""
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import bpy
from phase1_base_rig import run_phase1
from phase2_outfit_assets import run_phase2
from phase3_animation_physics import run_phase3
from phase4_lighting_render import run_phase4


def main():
    arm_obj, _body, _cam = run_phase1()
    run_phase2(arm_obj)
    run_phase3(arm_obj)
    preview_dir = os.path.join(ROOT_DIR, "previews")
    run_phase4(out_dir=preview_dir)
    bpy.context.scene.frame_set(1)
    blend_path = os.path.join(ROOT_DIR, "character_pipeline.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"PIPELINE COMPLETE -> {blend_path}")


if __name__ == "__main__":
    main()
