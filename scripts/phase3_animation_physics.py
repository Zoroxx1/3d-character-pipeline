"""
Phase 3: Seamless cyclic 120-frame dance loop keyframes +
DAMPED_TRACK constraints and procedural secondary inertia on dangling chains & jacket tails.
"""
import math
import bpy
from mathutils import Vector
from phase1_base_rig import ensure_collection, link_to_collection


def setup_chain_damped_track_constraints(arm_obj):
    col_ctrl = ensure_collection("Rig_Controls")
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    for side, s in (("left", 1.0), ("right", -1.0)):
        tgt_name = f"Chain_Target_{side}"
        tgt = bpy.data.objects.get(tgt_name) or bpy.data.objects.new(tgt_name, None)
        tgt.empty_display_type = "PLAIN_AXES"
        tgt.empty_display_size = 0.08
        tgt.location = Vector((0.24 * s, -0.02, 0.42))
        link_to_collection(tgt, col_ctrl)

        # Animate inertia target with slight phase lag for deterministic swing
        tgt.animation_data_clear()
        for f in range(1, 122, 6):
            ph = 2.0 * math.pi * (f - 1) / 120.0
            sway_x = 0.24 * s + math.sin(ph * 2.0 - 0.8) * 0.14
            sway_y = -0.02 + math.cos(ph * 2.0 - 0.6) * 0.09
            tgt.location = Vector((sway_x, sway_y, 0.42))
            tgt.keyframe_insert(data_path="location", frame=f)

        # Apply DAMPED_TRACK to chain bones
        for i in range(1, 5):
            pb = arm_obj.pose.bones.get(f"chain_{side}_{i:02d}")
            if pb:
                for c in list(pb.constraints):
                    if c.type == "DAMPED_TRACK":
                        pb.constraints.remove(c)
                dt = pb.constraints.new("DAMPED_TRACK")
                dt.target = tgt
                dt.track_axis = "TRACK_Y"
                dt.influence = 0.22 + i * 0.12

    bpy.ops.object.mode_set(mode="OBJECT")


def keyframe_dance_loop(arm_obj):
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    arm_obj.animation_data_clear()

    def set_rot(bname, rx, ry, rz, frame):
        pb = arm_obj.pose.bones.get(bname)
        if not pb:
            return
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)

    def set_loc(bname, lx, ly, lz, frame):
        pb = arm_obj.pose.bones.get(bname)
        if not pb:
            return
        pb.location = (lx, ly, lz)
        pb.keyframe_insert(data_path="location", frame=frame)

    frames = list(range(1, 121, 5)) + [121]
    for f in frames:
        t = (f - 1) / 120.0
        ph = 2.0 * math.pi * t
        bounce = abs(math.sin(ph * 2.0)) * -0.045
        sway = math.sin(ph * 2.0)

        # Hips bounce + groove
        set_loc("mixamorig:Hips", sway * 0.06, 0.0, bounce, f)
        set_rot("mixamorig:Hips", math.sin(ph * 2.0) * 6.0, sway * 14.0, sway * 8.0, f)

        # Spine counter-twist
        set_rot("mixamorig:Spine", 4.0 * math.cos(ph * 2.0), -sway * 10.0, -sway * 5.0, f)
        set_rot("mixamorig:Spine2", 3.0 * math.sin(ph * 2.0), -sway * 6.0, 0.0, f)
        set_rot("mixamorig:Head", -3.0 * math.sin(ph * 2.0), sway * 9.0, 0.0, f)

        # Arms groove
        set_rot("mixamorig:LeftArm", 18.0 * math.sin(ph * 2.0) - 10.0, 0.0, -14.0 + 18.0 * sway, f)
        set_rot("mixamorig:LeftForeArm", 28.0 + 16.0 * math.cos(ph * 2.0), 0.0, 0.0, f)
        set_rot("mixamorig:RightArm", -18.0 * math.sin(ph * 2.0) - 10.0, 0.0, 14.0 + 18.0 * sway, f)
        set_rot("mixamorig:RightForeArm", 28.0 - 16.0 * math.cos(ph * 2.0), 0.0, 0.0, f)

        # Legs subtle knee bend on bounce
        knee = abs(math.sin(ph * 2.0)) * 12.0
        set_rot("mixamorig:LeftUpLeg", -knee * 0.5, 0.0, sway * 4.0, f)
        set_rot("mixamorig:LeftLeg", knee, 0.0, 0.0, f)
        set_rot("mixamorig:RightUpLeg", -knee * 0.5, 0.0, sway * 4.0, f)
        set_rot("mixamorig:RightLeg", knee, 0.0, 0.0, f)

        # Jacket tail secondary lag
        lag = math.sin(ph * 2.0 - 0.55)
        set_rot("jacket_tail_left", 6.0 * lag, 0.0, 8.0 * lag, f)
        set_rot("jacket_tail_right", -6.0 * lag, 0.0, 8.0 * lag, f)

    bpy.ops.object.mode_set(mode="OBJECT")


def run_phase3(arm_obj):
    setup_chain_damped_track_constraints(arm_obj)
    keyframe_dance_loop(arm_obj)
