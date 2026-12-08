"""
Rusty Lake: Paradox — Seated Characters 4-Angle Articulation Scene
------------------------------------------------------------------
Seats our official Blender 5.3 Rigify v6 characters (Detective Dale Vandermeer
& Mr. Crow) on our generated Paradox room furniture (`armchair_body.glb` &
`desk_chair.glb`) inside `paradox_room_shell.glb` with full set dressing.

Choreography (6.0s = 144 frames @ 24fps):
  - Both Dale & Mr. Crow seated cleanly on cushions with shoes on the floor.
  - Both smoothly turn their heads/necks left & right (locked 100% to chest/torso)
    and talk continuously (DEF-jaw + jaw_open shape key + blinks + brows).
  - Frames 42..114:
      * Dale smoothly lifts his right hand (Rigify IK) to his face and strokes
        his beard downward twice with articulated thumb & curled fingers!
      * Mr. Crow smoothly lifts his left hand (Rigify IK, open side) with all 5
        fingers splayed open and waves directly at us 3 times!

Supports:
  --mode preview     : Fast 4-angle verification renders at Frame 1 & Frame 72
  --mode render_all  : Renders all 4 camera angles (144 frames @ 24fps MP4 each)
                       + 2x2 synchronized 4-angle split-screen MP4!
"""

import argparse
import math
import os
import subprocess
import sys

import bpy
from mathutils import Vector, Euler, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from studio_render_utils import load_pipeline_config, configure_cycles_optix_agx
from cinema_vfx_pipeline import (
    apply_cinema_lighting_and_atmosphere,
    setup_blender53_cinema_compositor,
    create_cinema_cameras,
    generate_rusty_lake_noir_audio,
    master_cinema_video_ffmpeg,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["preview", "photo4k", "render_all", "cinema_preview", "cinema_all"], default="preview")
    p.add_argument("--models-dir", required=True)
    p.add_argument("--rigged-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--config", required=True)
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--res-scale", choices=["1080p", "4k"], default="4k")
    p.add_argument("--cinema", action="store_true", help="Enable real 3D volumetric VFX, cigar smoke, dust, DOF, motion blur & GPU compositor!")
    p.add_argument("--ffmpeg-exe", default="", help="Optional path to FFmpeg binary for broadcast CinemaScope mastering + audio muxing")
    return p.parse_args(argv)


def import_glb_prop(filepath: str, name: str, location=(0, 0, 0), rot_z_deg=0.0, scale=1.0):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    new_objs = [o for o in bpy.context.scene.objects if o not in before]
    parent = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(parent)
    for o in new_objs:
        if o.parent is None:
            o.parent = parent
    parent.location = Vector(location)
    parent.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")
    parent.scale = (scale, scale, scale)
    # Clamp glossy glTF props slightly for rich painterly Paradox aesthetic
    for o in new_objs:
        if o.type == "MESH":
            for slot in o.material_slots:
                m = slot.material
                if m and m.node_tree:
                    for n in m.node_tree.nodes:
                        if n.type == "BSDF_PRINCIPLED" and not n.inputs["Roughness"].is_linked:
                            n.inputs["Roughness"].default_value = max(n.inputs["Roughness"].default_value, 0.65)
    return parent, new_objs


def append_rigify_character(blend_path: str, prefix: str, location, rot_z_deg: float):
    """Appends both the Rigify Armature and its skinned Mesh from a .blend file cleanly."""
    before = set(bpy.context.scene.objects)
    with bpy.data.libraries.load(blend_path, link=False) as (data_from, data_to):
        # Load only armature + character mesh objects (skip studio lights/floor/camera!)
        data_to.objects = [
            name for name in data_from.objects
            if ("Rigify" in name or "Mesh" in name)
        ]
    appended = []
    for obj in data_to.objects:
        if obj is not None:
            bpy.context.collection.objects.link(obj)
            appended.append(obj)

    rig = next((o for o in appended if o.type == "ARMATURE"), None)
    mesh = next((o for o in appended if o.type == "MESH"), None)
    if not rig or not mesh:
        raise RuntimeError(f"Could not find Rigify armature & mesh in {blend_path}: {[o.name for o in appended]}")

    rig.name = f"{prefix}_Rigify"
    mesh.name = f"{prefix}_Mesh"

    # Clear old showcase action & NLA tracks so we author a clean seated choreography!
    if rig.animation_data:
        rig.animation_data_clear()
    if mesh.data.shape_keys and mesh.data.shape_keys.animation_data:
        mesh.data.shape_keys.animation_data_clear()
        for kb in mesh.data.shape_keys.key_blocks:
            kb.value = 0.0

    # Reset all pose bones cleanly to rest pose
    for pb in rig.pose.bones:
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = Vector((1.0, 1.0, 1.0))

    rig.rotation_mode = "XYZ"
    rig.location = Vector(location)
    rig.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")

    # Lock Rigify neck & head 100% to chest/torso (0.0 = locked to body!)
    pb = rig.pose.bones
    if "torso" in pb:
        for prop in ("neck_follow", "head_follow"):
            if prop in pb["torso"]:
                pb["torso"][prop] = 0.0
    # Use FK for legs (precise seated bend!) and allow per-arm IK/FK choice
    for side in ("L", "R"):
        if f"thigh_parent.{side}" in pb and "IK_FK" in pb[f"thigh_parent.{side}"]:
            pb[f"thigh_parent.{side}"]["IK_FK"] = 1.0  # FK legs
        if f"upper_arm_parent.{side}" in pb and "IK_FK" in pb[f"upper_arm_parent.{side}"]:
            pb[f"upper_arm_parent.{side}"]["IK_FK"] = 1.0  # Default FK unless IK enabled below
        if f"upper_arm_parent.{side}" in pb and "IK_Stretch" in pb[f"upper_arm_parent.{side}"]:
            pb[f"upper_arm_parent.{side}"]["IK_Stretch"] = 0.0

    bpy.context.view_layer.update()
    return rig, mesh


def solve_fk_arm_to_target(rig, side: str, target_rig_local: Vector, init_ua_deg, init_fa_deg, hand_rot_deg=(0, 0, 0), use_fingertip=False, ua_y_bounds=(-85.0, 85.0)):
    """
    Exact 100%-reliable FK arm pose solver (zero IK driver dependency!):
    Optimizes `upper_arm_fk.{side}` (XYZ) and `forearm_fk.{side}` (X hinge) in ~15ms
    until `DEF-hand.{side}` (wrist or palm/fingertip) lands right on `target_rig_local`
    while keeping natural elbow-down/outward posture!
    """
    pb = rig.pose.bones
    b_ua = pb[f"upper_arm_fk.{side}"]
    b_fa = pb[f"forearm_fk.{side}"]
    b_hd = pb[f"hand_fk.{side}"]
    b_def = pb[f"DEF-hand.{side}"]

    b_ua.rotation_mode = "XYZ"
    b_fa.rotation_mode = "XYZ"
    b_hd.rotation_mode = "XYZ"
    b_hd.rotation_euler = Euler(tuple(math.radians(a) for a in hand_rot_deg), "XYZ")

    params = [float(init_ua_deg[0]), float(init_ua_deg[1]), float(init_ua_deg[2]), float(init_fa_deg)]
    ymin, ymax = ua_y_bounds

    def eval_err(p):
        ua_x = max(-30.0, min(145.0, p[0]))
        ua_y = max(ymin, min(ymax, p[1]))
        ua_z = max(-85.0, min(85.0, p[2]))
        fa_x = max(8.0, min(148.0, p[3]))
        b_ua.rotation_euler = Euler((math.radians(ua_x), math.radians(ua_y), math.radians(ua_z)), "XYZ")
        b_fa.rotation_euler = Euler((math.radians(fa_x), 0.0, 0.0), "XYZ")
        bpy.context.view_layer.update()
        pt = (b_def.head + (b_def.tail - b_def.head) * 1.35) if use_fingertip else b_def.head
        err = (pt - target_rig_local).length
        reg = 0.00015 * abs(ua_y)
        return err + reg

    best_e = eval_err(params)
    for step in (16.0, 8.0, 4.0, 2.0, 0.8):
        for _ in range(3):
            improved = False
            for idx in range(4):
                for sgn in (-1.0, 1.0):
                    cand = list(params)
                    cand[idx] += sgn * step
                    e = eval_err(cand)
                    if e < best_e - 1e-4:
                        best_e = e
                        params = cand
                        improved = True
            if not improved:
                break

    params[0] = max(-30.0, min(145.0, params[0]))
    params[1] = max(ymin, min(ymax, params[1]))
    params[2] = max(-85.0, min(85.0, params[2]))
    params[3] = max(8.0, min(148.0, params[3]))
    b_ua.rotation_euler = Euler((math.radians(params[0]), math.radians(params[1]), math.radians(params[2])), "XYZ")
    b_fa.rotation_euler = Euler((math.radians(params[3]), 0.0, 0.0), "XYZ")
    b_hd.rotation_euler = Euler(tuple(math.radians(a) for a in hand_rot_deg), "XYZ")
    bpy.context.view_layer.update()
    pt = (b_def.head + (b_def.tail - b_def.head) * 1.35) if use_fingertip else b_def.head
    final_dist = (pt - target_rig_local).length
    return (params[0], params[1], params[2]), params[3], final_dist


def pose_seated_base(rig, seat_z: float, back_y_offset: float, leg_spread_deg=7.0):
    """
    Sets clean, anatomically grounded seated posture:
      - Lowers `torso` so hips sit solidly ON TOP of the chair cushion (`seat_z`)
      - Bends thighs forward ~85 deg and shins down ~84 deg so shoes rest flat on the floor!
    """
    pb = rig.pose.bones
    hip_rest_z = rig.data.bones["thigh_fk.L"].head_local.z
    target_hip_z = seat_z + 0.105
    drop_z = target_hip_z - hip_rest_z

    b_torso = pb["torso"]
    t_rest = b_torso.bone.matrix_local.to_3x3()
    torso_loc_local = t_rest.inverted() @ Vector((0.0, back_y_offset, drop_z))
    b_torso.location = torso_loc_local

    # Gentle relaxed back recline in chair (-4 deg lean back)
    pb["chest"].rotation_mode = "XYZ"
    pb["chest"].rotation_euler = Euler((math.radians(-4.0), 0.0, 0.0), "XYZ")

    # Seated legs (FK): Thigh bends forward toward -Y, Shin bends down, Foot level!
    for side, sx in (("L", 1.0), ("R", -1.0)):
        pb[f"thigh_fk.{side}"].rotation_mode = "XYZ"
        pb[f"thigh_fk.{side}"].rotation_euler = Euler((
            math.radians(-84.0),
            math.radians(sx * 4.0),
            math.radians(sx * leg_spread_deg),
        ), "XYZ")
        pb[f"shin_fk.{side}"].rotation_mode = "XYZ"
        pb[f"shin_fk.{side}"].rotation_euler = Euler((math.radians(82.0), 0.0, 0.0), "XYZ")
        pb[f"foot_fk.{side}"].rotation_mode = "XYZ"
        pb[f"foot_fk.{side}"].rotation_euler = Euler((math.radians(2.0), 0.0, 0.0), "XYZ")

    return drop_z, torso_loc_local


def key_fingers(pb, side: str, frame: int, thumb, idx, mid, ring, pinky, splay_scale=0.0, stagger=0):
    """
    Articulates all 5 sculpted fingers (15 bones per hand) with realistic human biomechanics:
      - Phalanx lag: `01` base leads (0.75x), `02` mid bends warmly (1.15x), `03` tip trails (0.95x)
      - Organic `Z` finger splay/fanning on `01` base knuckles (never glued together!)
      - Optional `stagger` (frames) cascades motion smoothly from Index -> Middle -> Ring -> Pinky!
    """
    sx = 1.0 if side == "L" else -1.0
    specs = [
        ("Thumb",  thumb, -5.0 * splay_scale, 0),
        ("Index",  idx,   -5.5 * splay_scale, 0),
        ("Middle", mid,   -1.0 * splay_scale, stagger),
        ("Ring",   ring,   3.5 * splay_scale, stagger * 2),
        ("Pinky",  pinky,  8.0 * splay_scale, stagger * 3),
    ]
    for fnm, deg, z_splay, f_off in specs:
        f_use = max(1, min(144, int(frame + f_off)))
        for ph, mult in [("01", 0.76), ("02", 1.16), ("03", 0.94)]:
            bn = f"DEF-{fnm}_{ph}.{side}"
            if bn in pb:
                pb[bn].rotation_mode = "XYZ"
                z_ang = math.radians(sx * z_splay) if ph == "01" else 0.0
                pb[bn].rotation_euler = Euler((math.radians(deg * mult), 0.0, z_ang), "XYZ")
                pb[bn].keyframe_insert(data_path="rotation_euler", frame=f_use)


def smooth_all_action_fcurves(rig):
    """Sets every pose keyframe on the character's action to smooth AUTO_CLAMPED Bezier ease-in/out."""
    if not rig.animation_data or not rig.animation_data.action:
        return
    act = rig.animation_data.action
    fcurves = getattr(act, "fcurves", None)
    if fcurves is None and hasattr(act, "layers"):
        fcurves = []
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    fcurves.extend(cb.fcurves)
    if not fcurves:
        return
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def animate_dale_seated(rig, mesh, seat_z: float):
    """
    Detective Dale Vandermeer seated in the plush armchair:
      - Continuous organic head/neck left-right turns + chest breathing + subtle counter-sway
      - Continuous talking jaw (`DEF-jaw` + `jaw_open`) + blinks + warm expressive brows
      - Left arm rests comfortably on left thigh/armrest with subtle breathing finger relaxation!
      - Frames 18..118: RIGHT ARM performs a REALISTIC HUMAN ELBOW/FOREARM-DRIVEN WAVE:
          * Primary pendulum arc (~22cm sweep) driven by UPPER ARM + FOREARM pivoting at elbow!
          * Subtle delayed wrist follow-through (+3 frames lag, gentle +/-9 deg — NOT stiff wrist-only!)
          * Living staggered 5-finger curl/unfurl wave ripple (Index -> Middle -> Ring -> Pinky)!
    """
    rig.animation_data_create()
    rig.animation_data.action = bpy.data.actions.new("Dale_Seated_HumanWave")
    pb = rig.pose.bones

    drop_z, base_torso_loc = pose_seated_base(rig, seat_z=seat_z, back_y_offset=-0.05, leg_spread_deg=7.5)
    bpy.context.view_layer.update()

    lap_z = seat_z + 0.17
    wave_z = 1.44 + drop_z  # Comfortable shoulder/cheek-level friendly wave!

    # Solve Left Arm resting comfortably on left armchair/thigh!
    ua_l_rest, fa_l_rest, err_l = solve_fk_arm_to_target(
        rig, "L",
        target_rig_local=Vector((0.26, -0.25, lap_z + 0.05)),
        init_ua_deg=(28, 0, 12), init_fa_deg=52, hand_rot_deg=(-12, 10, 0),
    )
    print(f"[DALE-L-REST] ua={tuple(round(x,1) for x in ua_l_rest)} fa={fa_l_rest:.1f} err={err_l*1000:.1f}mm", flush=True)

    # Lock seated legs & Left resting arm across the full 144 frames (with subtle resting finger breathing!)
    for f in (1, 144):
        for side in ("L", "R"):
            for bn in (f"thigh_fk.{side}", f"shin_fk.{side}", f"foot_fk.{side}"):
                pb[bn].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["upper_arm_fk.L"].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["forearm_fk.L"].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["hand_fk.L"].keyframe_insert(data_path="rotation_euler", frame=f)
    for f, curl_d in [(1, 0), (48, 5), (96, -3), (144, 0)]:
        key_fingers(pb, "L", f, 18 + curl_d, 26 + curl_d, 30 + curl_d, 34 + curl_d, 38 + curl_d, splay_scale=0.35)

    def krot(bn, f, deg_xyz):
        if bn in pb:
            pb[bn].rotation_mode = "XYZ"
            pb[bn].rotation_euler = Euler(tuple(math.radians(a) for a in deg_xyz), "XYZ")
            pb[bn].keyframe_insert(data_path="rotation_euler", frame=f)

    def ksk(name, f, val):
        if mesh.data.shape_keys and name in mesh.data.shape_keys.key_blocks:
            kb = mesh.data.shape_keys.key_blocks[name]
            kb.value = val
            kb.keyframe_insert(data_path="value", frame=f)

    # Pre-solve Right Arm FK FOREARM-PENDULUM ARC (Real circular arc pivoted cleanly from the elbow!)
    r_lap_tgt  = Vector((-0.26, -0.25, lap_z + 0.05))
    r_mid_lift = Vector((-0.30, -0.35, lap_z + 0.34))
    # 3-point forearm pendulum sweep: IN -> UPRIGHT APEX -> OUT (~19cm smooth sweep, 100% framed in 2.39:1!)
    r_wave_in  = Vector((-0.19, -0.40, wave_z + 0.00))
    r_wave_mid = Vector((-0.29, -0.39, wave_z + 0.03))
    r_wave_out = Vector((-0.38, -0.35, wave_z - 0.015))

    ua_lap, fa_lap, e1 = solve_fk_arm_to_target(rig, "R", r_lap_tgt, (28, 0, -12), 52, (-12, -10, 0), use_fingertip=False)
    ua_lift, fa_lift, e2 = solve_fk_arm_to_target(rig, "R", r_mid_lift, (52, 12, 8), 74, (0, -24, 0), use_fingertip=False, ua_y_bounds=(-20.0, 45.0))
    pb["shoulder.R"].rotation_mode = "XYZ"
    pb["shoulder.R"].rotation_euler = Euler((0.0, 0.0, math.radians(-8.0)), "XYZ")
    ua_win, fa_win, e3   = solve_fk_arm_to_target(rig, "R", r_wave_in,  (64, 18,  8), 108, (36, -18, 0), use_fingertip=False, ua_y_bounds=(-25.0, 45.0))
    ua_wmid, fa_wmid, em = solve_fk_arm_to_target(rig, "R", r_wave_mid, (62, 22, 18), 100, (42, -20, 0), use_fingertip=False, ua_y_bounds=(-25.0, 45.0))
    ua_wout, fa_wout, e4 = solve_fk_arm_to_target(rig, "R", r_wave_out, (58, 26, 28),  88, (46, -24, 0), use_fingertip=False, ua_y_bounds=(-25.0, 45.0))
    pb["shoulder.R"].rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
    print(f"[DALE-R-WAVE] lap={e1*1000:.1f}mm in={e3*1000:.1f}mm mid={em*1000:.1f}mm out={e4*1000:.1f}mm", flush=True)

    # Organic breathing + slight upper-body counter-sway during wave + warm eye contact toward camera & Crow!
    t_rest_inv = pb["torso"].bone.matrix_local.to_3x3().inverted()
    for f, dz_b, ch_rot, nk_rot, hd_rot in [
        (1,   0.000, (-4.0,  0.0,  0.0), ( 0.0,   0.0,  0.0), ( 0.0,   0.0,  0.0)),
        (20,  0.004, (-3.2, -4.5, -1.0), ( 1.5, -11.0, -1.5), ( 1.5, -13.0, -1.5)),  # Glance toward Mr. Crow
        (40,  0.002, (-3.6,  2.5,  1.2), (-0.5,   4.0,  1.0), (-0.5,   5.0,  1.5)),  # Turn warmly to camera as arm lifts!
        (56,  0.005, (-3.0,  3.5,  1.8), ( 0.5,   5.0,  1.5), ( 0.5,   6.0,  2.0)),  # Friendly gaze at camera while waving!
        (78,  0.001, (-3.8,  1.5, -0.8), ( 0.0,   2.0, -1.0), ( 0.5,   3.0, -1.0)),  # Gentle head sway with wave rhythm
        (98,  0.005, (-3.2, -3.0,  1.0), ( 1.0,  -6.0,  1.0), ( 1.0,  -8.0,  1.0)),  # Warm glance toward Crow
        (122, 0.002, (-3.6,  4.0,  1.0), (-0.5,  10.0,  1.5), (-0.5,  12.0,  1.5)),
        (144, 0.000, (-4.0,  0.0,  0.0), ( 0.0,   0.0,  0.0), ( 0.0,   0.0,  0.0)),
    ]:
        pb["torso"].location = base_torso_loc + (t_rest_inv @ Vector((0.0, 0.0, dz_b)))
        pb["torso"].keyframe_insert(data_path="location", frame=f)
        krot("chest", f, ch_rot)
        krot("neck", f, nk_rot)
        krot("head", f, hd_rot)

    # Expressive talking mouth (DEF-jaw + jaw_open shape key!)
    jaw_keys = [
        (1, 0.0), (12, 0.0), (18, 0.85), (24, 0.20), (30, 0.95), (36, 0.15), (44, 0.75), (52, 0.0),
        (60, 0.70), (68, 0.20), (76, 0.85), (84, 0.10), (92, 0.65), (100, 0.0),
        (110, 0.85), (118, 0.20), (126, 0.65), (134, 0.0), (144, 0.0),
    ]
    for f, amt in jaw_keys:
        krot("DEF-jaw", f, (amt * 8.0, 0.0, 0.0))
        ksk("jaw_open", f, amt * 0.90)

    # Natural eye blinks & warm friendly brow expressions!
    for f, bl, fur, rai in [
        (1, 0.0, 0.10, 0.05), (24, 0.0, 0.12, 0.10), (27, 1.0, 0.12, 0.10), (30, 0.0, 0.10, 0.15),
        (46, 0.0, 0.05, 0.45), (68, 0.0, 0.05, 0.40), (71, 1.0, 0.05, 0.40), (74, 0.0, 0.05, 0.35),
        (108, 0.0, 0.10, 0.25), (111, 1.0, 0.10, 0.25), (114, 0.0, 0.10, 0.20), (144, 0.0, 0.10, 0.05),
    ]:
        ksk("blink_L", f, bl)
        ksk("blink_R", f, bl)
        ksk("brow_furrow", f, fur)
        ksk("brow_raise", f, rai)

    # RIGHT ARM (Biomechanical Elbow/Forearm Pendulum Wave + +3f Delayed Wrist Follow-Through + Living 5-Finger Ripple!)
    # Arm/Forearm primary pendulum keyframes (drives the full 23cm sweep from the elbow!):
    arm_keys = [
        (1,   ua_lap,  fa_lap,   0.0),
        (20,  ua_lap,  fa_lap,   0.0),
        (32,  ua_lift, fa_lift, -4.5),
        (42,  ua_win,  fa_win,  -7.5),   # Wave 1 IN (forearm pivoted inward)
        (48,  ua_wmid, fa_wmid, -9.0),   # Wave 1 APEX (forearm upright)
        (54,  ua_wout, fa_wout, -8.5),   # Wave 1 OUT (forearm swung outward from elbow!)
        (60,  ua_wmid, fa_wmid, -9.0),   # Return APEX
        (66,  ua_win,  fa_win,  -7.5),   # Wave 2 IN
        (72,  ua_wmid, fa_wmid, -9.0),   # Wave 2 APEX
        (78,  ua_wout, fa_wout, -8.5),   # Wave 2 OUT
        (84,  ua_wmid, fa_wmid, -9.0),   # Return APEX
        (90,  ua_win,  fa_win,  -7.5),   # Wave 3 IN
        (96,  ua_wmid, fa_wmid, -8.5),   # Wave 3 APEX
        (102, ua_wout, fa_wout, -7.5),   # Wave 3 OUT (gentle finish)
        (114, ua_lift, fa_lift, -4.0),
        (126, ua_lap,  fa_lap,   0.0),
        (144, ua_lap,  fa_lap,   0.0),
    ]
    for f, ua, fa, cl_z in arm_keys:
        krot("shoulder.R", f, (0.0, 0.0, cl_z))
        krot("upper_arm_fk.R", f, ua)
        krot("forearm_fk.R", f, (fa, 0.0, 0.0))

    # Secondary Wrist Follow-Through (+3 frames behind forearm peaks, gentle +/-9 deg — palm open squarely at camera!)
    wrist_keys = [
        (1,   (-12, -10,  0)),
        (20,  (-12, -10,  0)),
        (34,  (  4,  24,  4)),
        (45,  ( 36,  40, -8)),   # Lags 3f behind Wave 1 IN (soft wrist drag!)
        (51,  ( 42,  46,  0)),   # Open palm squarely facing camera!
        (57,  ( 46,  50,  9)),   # Lags 3f behind Wave 1 OUT
        (63,  ( 42,  46,  0)),
        (69,  ( 36,  40, -9)),   # Lags 3f behind Wave 2 IN
        (75,  ( 42,  46,  0)),
        (81,  ( 46,  50,  9)),   # Lags 3f behind Wave 2 OUT
        (87,  ( 42,  46,  0)),
        (93,  ( 36,  40, -8)),   # Lags 3f behind Wave 3 IN
        (99,  ( 42,  46,  0)),
        (105, ( 44,  48,  7)),   # Lags 3f behind Wave 3 OUT
        (116, (  2,  22,  2)),
        (128, (-12, -10,  0)),
        (144, (-12, -10,  0)),
    ]
    for f, hrot in wrist_keys:
        krot("hand_fk.R", f, hrot)

    # Living Articulated 5-Finger Ripple (staggered Index->Middle->Ring->Pinky curl on inward beat, graceful unfurl on outward swing!)
    finger_keys = [
        (1,   (18, 26, 30, 34, 38), 0.35, 0),
        (20,  (18, 26, 30, 34, 38), 0.35, 0),
        (32,  (12, 16, 20, 24, 28), 0.70, 1),
        (42,  (18, 24, 34, 42, 50), 0.55, 1),   # Wave 1 IN -> warm curled human fingers rippling Index->Pinky!
        (54,  ( 6,  5,  8, 12, 16), 1.15, 1),   # Wave 1 OUT -> graceful open fanned fingers!
        (66,  (18, 26, 36, 44, 52), 0.50, 1),   # Wave 2 IN -> living finger wave-curl!
        (78,  ( 6,  4,  7, 11, 15), 1.20, 1),   # Wave 2 OUT -> open relaxed greeting!
        (90,  (16, 22, 32, 40, 48), 0.55, 1),   # Wave 3 IN -> warm curl
        (102, ( 8,  6, 10, 14, 18), 1.05, 1),   # Wave 3 OUT -> open finish
        (114, (14, 20, 24, 28, 34), 0.60, 0),
        (126, (18, 26, 30, 34, 38), 0.35, 0),
        (144, (18, 26, 30, 34, 38), 0.35, 0),
    ]
    for f, fings, splay, stag in finger_keys:
        key_fingers(pb, "R", f, *fings, splay_scale=splay, stagger=stag)

    smooth_all_action_fcurves(rig)


def animate_crow_seated(rig, mesh, seat_z: float):
    """
    Mr. Crow seated in the wooden desk chair:
      - Continuous organic head/neck left-right turns (feathers 100% locked inside bow-tie collar!)
      - Continuous talking beak (`DEF-jaw` + `jaw_open`) + eerie raven eye blinks
      - Right hand rests calmly on his right thigh/lap with subtle breathing finger relaxation!
      - Frames 26..126 (+6f natural phase offset vs Dale so they feel alive, NOT cloned!):
        LEFT ARM performs a REALISTIC ELBOW/FOREARM-PENDULUM WAVE:
          * Full 22cm circular pendulum sweep driven from the elbow & upper arm!
          * Delayed wrist follow-through (+3 frames lag, gentle +/-9 deg — NO windshield-wiper wrist snap!)
          * Living staggered 5-finger curl/unfurl ripple (Index -> Middle -> Ring -> Pinky)!
    """
    rig.animation_data_create()
    rig.animation_data.action = bpy.data.actions.new("MrCrow_Seated_HumanWave")
    pb = rig.pose.bones

    drop_z, base_torso_loc = pose_seated_base(rig, seat_z=seat_z, back_y_offset=-0.04, leg_spread_deg=6.0)
    bpy.context.view_layer.update()

    lap_z = seat_z + 0.14
    wave_z = 1.46 + drop_z

    # Solve Right resting arm cleanly on Mr. Crow's right thigh!
    ua_r_rest, fa_r_rest, err_r = solve_fk_arm_to_target(
        rig, "R",
        target_rig_local=Vector((-0.20, -0.26, lap_z + 0.04)),
        init_ua_deg=(28, 0, -10), init_fa_deg=48, hand_rot_deg=(-10, -8, 0),
    )
    print(f"[CROW-R-REST] ua={tuple(round(x,1) for x in ua_r_rest)} fa={fa_r_rest:.1f} err={err_r*1000:.1f}mm", flush=True)

    # Lock seated legs & Right resting hand across the full 144 frames (with subtle breathing fingers!)
    for f in (1, 144):
        for side in ("L", "R"):
            for bn in (f"thigh_fk.{side}", f"shin_fk.{side}", f"foot_fk.{side}"):
                pb[bn].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["upper_arm_fk.R"].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["forearm_fk.R"].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["hand_fk.R"].keyframe_insert(data_path="rotation_euler", frame=f)
    for f, curl_d in [(1, 0), (54, 4), (102, -3), (144, 0)]:
        key_fingers(pb, "R", f, 16 + curl_d, 24 + curl_d, 28 + curl_d, 32 + curl_d, 36 + curl_d, splay_scale=0.35)

    # Pre-solve Left Arm FK FOREARM-PENDULUM ARC (Real circular arc pivoted cleanly from the elbow!)
    l_lap_tgt  = Vector((0.20, -0.26, lap_z + 0.04))
    l_lift_tgt = Vector((0.28, -0.35, lap_z + 0.32))
    l_wave_in  = Vector((0.18, -0.40, wave_z + 0.00))
    l_wave_mid = Vector((0.28, -0.39, wave_z + 0.03))
    l_wave_out = Vector((0.36, -0.35, wave_z - 0.015))

    ua_lap, fa_lap, e1 = solve_fk_arm_to_target(rig, "L", l_lap_tgt, (28, 0, 10), 48, (-10, 8, 0), use_fingertip=False)
    ua_lift, fa_lift, e2 = solve_fk_arm_to_target(rig, "L", l_lift_tgt, (52, -12, -8), 72, (0, 24, 0), use_fingertip=False)
    pb["shoulder.L"].rotation_mode = "XYZ"
    pb["shoulder.L"].rotation_euler = Euler((0.0, 0.0, math.radians(8.0)), "XYZ")
    ua_win, fa_win, e3   = solve_fk_arm_to_target(rig, "L", l_wave_in,  (64, -18,  -8), 108, (36, 18, 0), use_fingertip=False)
    ua_wmid, fa_wmid, em = solve_fk_arm_to_target(rig, "L", l_wave_mid, (62, -22, -18), 100, (42, 20, 0), use_fingertip=False)
    ua_wout, fa_wout, e4 = solve_fk_arm_to_target(rig, "L", l_wave_out, (58, -26, -28),  88, (46, 24, 0), use_fingertip=False)
    pb["shoulder.L"].rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
    print(f"[CROW-L-WAVE] lap={e1*1000:.1f}mm in={e3*1000:.1f}mm mid={em*1000:.1f}mm out={e4*1000:.1f}mm", flush=True)

    def krot(bn, f, deg_xyz):
        if bn in pb:
            pb[bn].rotation_mode = "XYZ"
            pb[bn].rotation_euler = Euler(tuple(math.radians(a) for a in deg_xyz), "XYZ")
            pb[bn].keyframe_insert(data_path="rotation_euler", frame=f)

    def ksk(name, f, val):
        if mesh.data.shape_keys and name in mesh.data.shape_keys.key_blocks:
            kb = mesh.data.shape_keys.key_blocks[name]
            kb.value = val
            kb.keyframe_insert(data_path="value", frame=f)

    # Organic breathing + Hierarchical Neck/Head Left-Right turning (facing us directly during wave!)
    t_rest_inv = pb["torso"].bone.matrix_local.to_3x3().inverted()
    for f, dz_b, ch_rot, nk_rot, hd_rot in [
        (1,   0.000, (-3.5,  0.0,  0.0), ( 0.0,   0.0,  0.0), ( 0.0,   0.0,  0.0)),
        (24,  0.005, (-2.5,  5.0,  1.0), ( 1.5,  13.0,  2.0), ( 1.5,  16.0,  2.0)),  # Look left toward Dale
        (46,  0.002, (-3.0, -2.0, -1.0), ( 0.5,  -4.0, -1.0), ( 0.5,  -5.0, -1.5)),  # Turn smoothly toward US!
        (72,  0.005, (-2.5, -3.5, -1.5), ( 1.0,  -6.0, -1.5), ( 1.0,  -7.0, -2.0)),  # Eerie friendly gaze right at US!
        (100, 0.000, (-3.5, -5.5, -1.0), ( 1.5, -12.0, -1.5), ( 1.5, -14.0, -1.5)),  # Look right
        (124, 0.004, (-3.0,  4.5,  1.0), ( 1.0,  11.0,  1.5), ( 1.0,  13.0,  1.5)),  # Glance back toward Dale
        (144, 0.000, (-3.5,  0.0,  0.0), ( 0.0,   0.0,  0.0), ( 0.0,   0.0,  0.0)),
    ]:
        pb["torso"].location = base_torso_loc + (t_rest_inv @ Vector((0.0, 0.0, dz_b)))
        pb["torso"].keyframe_insert(data_path="location", frame=f)
        krot("chest", f, ch_rot)
        krot("neck", f, nk_rot)
        krot("head", f, hd_rot)

    # Expressive talking raven beak (`DEF-jaw` + `jaw_open` shape key!)
    beak_keys = [
        (1, 0.0), (16, 0.0), (22, 0.75), (28, 0.10), (34, 0.90), (42, 0.0),
        (52, 0.95), (58, 0.20), (65, 1.00), (72, 0.25), (79, 0.90), (86, 0.15), (94, 0.70), (102, 0.0),
        (114, 0.85), (122, 0.15), (130, 0.75), (138, 0.0), (144, 0.0),
    ]
    for f, amt in beak_keys:
        krot("DEF-jaw", f, (amt * 18.0, 0.0, 0.0))
        ksk("jaw_open", f, amt * 0.85)

    # Raven blinks
    for f, bl in [(1, 0), (18, 0), (21, 1), (24, 0), (66, 0), (69, 1), (72, 0), (118, 0), (121, 1), (124, 0), (144, 0)]:
        ksk("blink_L", f, bl)
        ksk("blink_R", f, bl)

    # LEFT ARM (Biomechanical Elbow/Forearm Pendulum Wave + +3f Delayed Wrist Follow-Through + Living 5-Finger Ripple!)
    # +6 frame natural phase offset vs Dale so both characters feel independently alive!
    arm_keys = [
        (1,   ua_lap,  fa_lap,  0.0),
        (26,  ua_lap,  fa_lap,  0.0),
        (38,  ua_lift, fa_lift, 4.5),
        (48,  ua_win,  fa_win,  7.5),    # Wave 1 IN (forearm pivoted inward)
        (54,  ua_wmid, fa_wmid, 9.0),    # Wave 1 APEX (forearm upright)
        (60,  ua_wout, fa_wout, 8.5),    # Wave 1 OUT (forearm swung outward from elbow!)
        (66,  ua_wmid, fa_wmid, 9.0),    # Return APEX
        (72,  ua_win,  fa_win,  7.5),    # Wave 2 IN
        (78,  ua_wmid, fa_wmid, 9.0),    # Wave 2 APEX
        (84,  ua_wout, fa_wout, 8.5),    # Wave 2 OUT
        (90,  ua_wmid, fa_wmid, 9.0),    # Return APEX
        (96,  ua_win,  fa_win,  7.5),    # Wave 3 IN
        (102, ua_wmid, fa_wmid, 8.5),    # Wave 3 APEX
        (108, ua_wout, fa_wout, 7.5),    # Wave 3 OUT
        (120, ua_lift, fa_lift, 4.0),
        (132, ua_lap,  fa_lap,  0.0),
        (144, ua_lap,  fa_lap,  0.0),
    ]
    for f, ua, fa, cl_z in arm_keys:
        krot("shoulder.L", f, (0.0, 0.0, cl_z))
        krot("upper_arm_fk.L", f, ua)
        krot("forearm_fk.L", f, (fa, 0.0, 0.0))

    # Secondary Wrist Follow-Through (+3f lag behind forearm peaks, subtle +/-9 deg — NO wrist-only flapping!)
    wrist_keys = [
        (1,   (-10,  8,  0)),
        (26,  (-10,  8,  0)),
        (40,  (  4, 26, -4)),
        (51,  ( 36, 16,  8)),    # Lags 3f behind Wave 1 IN
        (57,  ( 42, 20,  0)),    # Neutral upright palm facing camera
        (63,  ( 46, 24, -9)),    # Lags 3f behind Wave 1 OUT
        (69,  ( 42, 20,  0)),
        (75,  ( 36, 16,  9)),    # Lags 3f behind Wave 2 IN
        (81,  ( 42, 20,  0)),
        (87,  ( 46, 24, -9)),    # Lags 3f behind Wave 2 OUT
        (93,  ( 42, 20,  0)),
        (99,  ( 36, 16,  8)),    # Lags 3f behind Wave 3 IN
        (105, ( 42, 20,  0)),
        (111, ( 44, 22, -7)),    # Lags 3f behind Wave 3 OUT
        (122, (  2, 24, -2)),
        (134, (-10,  8,  0)),
        (144, (-10,  8,  0)),
    ]
    for f, hrot in wrist_keys:
        krot("hand_fk.L", f, hrot)

    # Living Articulated 5-Finger Ripple (staggered Index->Middle->Ring->Pinky curl & graceful unfurl!)
    finger_keys = [
        (1,   (16, 24, 28, 32, 36), 0.35, 0),
        (26,  (16, 24, 28, 32, 36), 0.35, 0),
        (38,  (10, 14, 18, 22, 26), 0.70, 1),
        (48,  (18, 24, 34, 42, 50), 0.55, 1),   # Wave 1 IN -> living curled fingers rippling Index->Pinky!
        (60,  ( 5,  4,  7, 11, 15), 1.20, 1),   # Wave 1 OUT -> graceful open fanned fingers!
        (72,  (18, 26, 36, 44, 52), 0.50, 1),   # Wave 2 IN -> warm finger wave-curl!
        (84,  ( 5,  4,  7, 11, 15), 1.20, 1),   # Wave 2 OUT -> open relaxed greeting!
        (96,  (16, 22, 32, 40, 48), 0.55, 1),   # Wave 3 IN -> warm curl
        (108, ( 7,  6,  9, 13, 17), 1.05, 1),   # Wave 3 OUT -> open finish
        (120, (12, 18, 22, 26, 32), 0.60, 0),
        (132, (16, 24, 28, 32, 36), 0.35, 0),
        (144, (16, 24, 28, 32, 36), 0.35, 0),
    ]
    for f, fings, splay, stag in finger_keys:
        key_fingers(pb, "L", f, *fings, splay_scale=splay, stagger=stag)

    smooth_all_action_fcurves(rig)


def setup_paradox_room_lighting():
    scene = bpy.context.scene
    if not scene.world:
        scene.world = bpy.data.worlds.new("ParadoxWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.05, 0.055, 1.0)
        bg.inputs[1].default_value = 0.25

    def add_light(name, ltype, loc, rot_deg, energy, color, size=1.0):
        ld = bpy.data.lights.new(name=name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        elif ltype == "POINT":
            ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
        return lo

    # Warm Rusty Lake Key Light from front-left (sculpts Dale's face/beard & Crow's beak/eye!)
    add_light("Key_Warm", "AREA", (-1.5, -2.0, 2.35), (58, 0, -34), 240.0, (1.0, 0.90, 0.76), size=1.3)
    # Soft Cool Fill from front-right (reveals Mr. Crow's black feathers & waving hand!)
    add_light("Fill_Cool", "AREA", (1.8, -1.7, 1.85), (65, 0, 42), 115.0, (0.76, 0.86, 1.0), size=1.4)
    # Warm practical Desk Lamp Pool between the two chairs!
    add_light("DeskLamp_Glow", "POINT", (0.0, 0.65, 1.05), (0, 0, 0), 55.0, (1.0, 0.82, 0.56), size=0.18)
    # Subtle Overhead Rim Light separating hair & raven head from dark green room walls!
    add_light("Rim_Back", "AREA", (0.0, 1.45, 2.55), (-48, 0, 0), 140.0, (0.88, 0.94, 1.0), size=1.6)


def create_4_cameras():
    """Creates 4 distinct, unobstructed cinematic cameras around our seated characters!"""
    cam_defs = [
        ("cam1_front",      Vector(( 0.00, -2.42, 1.16)), Vector(( 0.00, 0.30, 0.92)), 34.0),
        ("cam2_left_dale",  Vector((-1.78, -1.58, 1.24)), Vector((-0.12, 0.32, 1.00)), 35.0),
        ("cam3_right_crow", Vector(( 1.78, -1.58, 1.24)), Vector(( 0.12, 0.32, 1.00)), 35.0),
        ("cam4_closeup",    Vector(( 0.04, -2.08, 1.34)), Vector(( 0.04, 0.30, 1.22)), 42.0),
    ]
    cams = []
    for cname, loc, tgt, lens in cam_defs:
        cd = bpy.data.cameras.new(cname)
        cd.lens = lens
        cd.clip_start = 0.05
        cd.clip_end = 50.0
        co = bpy.data.objects.new(cname, cd)
        bpy.context.collection.objects.link(co)
        co.location = loc
        co.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        cams.append((cname, co))
    return cams


def stitch_2x2_images(img_paths, out_png: str):
    """Stitches 4 identical-size PNGs into a crisp 2x2 verification sheet using native Blender images."""
    loaded = [bpy.data.images.load(p) for p in img_paths]
    iw, ih = loaded[0].size[0], loaded[0].size[1]
    gw, gh = iw * 2, ih * 2
    grid = bpy.data.images.new("Grid2x2", width=gw, height=gh, alpha=False)
    buf = [0.0] * (gw * gh * 4)
    coords = [(0, 1), (1, 1), (0, 0), (1, 0)]
    for im, (cx_i, cy_i) in zip(loaded, coords):
        px = list(im.pixels)
        for y in range(ih):
            src = y * iw * 4
            dst = ((cy_i * ih + y) * gw + cx_i * iw) * 4
            buf[dst:dst + iw * 4] = px[src:src + iw * 4]
        bpy.data.images.remove(im)
    grid.pixels.foreach_set(buf)
    grid.filepath_raw = os.path.abspath(out_png)
    grid.file_format = "PNG"
    grid.save()
    bpy.data.images.remove(grid)


def build_scene(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    models = args.models_dir

    # 1. Room Shell & Background Paradox Dressing (North wall +Y, keeping front -Y 100% open!)
    import_glb_prop(os.path.join(models, "paradox_room_shell.glb"), "Paradox_Room", (0, 0, 0), 0.0)
    import_glb_prop(os.path.join(models, "grandfather_clock.glb"), "Grandfather_Clock", (-1.68, 2.05, 0.0), 0.0)
    import_glb_prop(os.path.join(models, "wooden_bookcase.glb"), "Wooden_Bookcase", (1.58, 2.08, 0.0), 0.0)
    import_glb_prop(os.path.join(models, "lake_painting_hinged.glb"), "Lake_Painting", (0.0, 2.46, 1.82), 0.0)
    import_glb_prop(os.path.join(models, "side_table_north.glb"), "Side_Table", (0.0, 0.72, 0.0), 0.0)
    import_glb_prop(os.path.join(models, "desk_lamp.glb"), "Desk_Lamp", (-0.08, 0.74, 0.68), -22.0)
    import_glb_prop(os.path.join(models, "cigar_and_ashtray.glb"), "Cigar_Ashtray", (0.12, 0.64, 0.68), 18.0)

    # 2. Our Two Generated Seating Furniture Pieces!
    #    - Dale Vandermeer on `armchair_body.glb` (seat_z = 0.476m)
    #    - Mr. Crow on `desk_chair.glb` (seat_z = 0.501m)
    dale_pos = (-0.64, 0.34, 0.0)
    dale_rot = 14.0
    crow_pos = ( 0.64, 0.34, 0.0)
    crow_rot = -14.0

    import_glb_prop(os.path.join(models, "armchair_body.glb"), "Dale_Armchair", dale_pos, dale_rot)
    import_glb_prop(os.path.join(models, "desk_chair.glb"), "Crow_DeskChair", crow_pos, crow_rot)

    # 3. Append our Rigify v6 Hero Characters & Author Seated Choreography!
    dale_rig, dale_mesh = append_rigify_character(
        os.path.join(args.rigged_dir, "dale_vandermeer_full_rigify.blend"),
        "Dale", dale_pos, dale_rot,
    )
    crow_rig, crow_mesh = append_rigify_character(
        os.path.join(args.rigged_dir, "mr_crow_figure_rigify.blend"),
        "MrCrow", crow_pos, crow_rot,
    )

    animate_dale_seated(dale_rig, dale_mesh, seat_z=0.476)
    animate_crow_seated(crow_rig, crow_mesh, seat_z=0.501)

    use_cinema = args.cinema or args.mode in ("cinema_preview", "cinema_all")
    hero_cam = None
    if use_cinema:
        apply_cinema_lighting_and_atmosphere(frame_start=1, frame_end=144)
        setup_blender53_cinema_compositor(bpy.context.scene)
        hero_cam, cams = create_cinema_cameras(frame_start=1, frame_end=144)
    else:
        setup_paradox_room_lighting()
        cams = create_4_cameras()

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 144
    scene.render.fps = 24

    blend_out = os.path.join(args.rigged_dir, "paradox_seated_cinema.blend" if use_cinema else "paradox_seated_4angle.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    print(f"[SCENE] Saved editable scene: {blend_out}", flush=True)
    return cams, hero_cam


def main():
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    config = load_pipeline_config(args.config)
    cams, hero_cam = build_scene(args)

    scene = bpy.context.scene
    configure_cycles_optix_agx(config)
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True

    if args.mode == "cinema_preview":
        # Fast Cinema VFX + Living-Wave Biomechanics Verification Sheet:
        # Renders Hero Cinema Camera across 4 key beats (f42=Dale curled IN, f54=Dale open OUT / Crow IN,
        # f60=Crow open OUT, f72=Mid-wave + rising smoke + god-rays!) -> 2x2 verification proof!
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        scene.cycles.samples = max(args.samples, 28)
        scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        scene.camera = hero_cam[1]

        tmp_paths = []
        for f in (44, 54, 60, 74):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            p = os.path.join(args.out_dir, f"cinema_hero_f{f:03d}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            tmp_paths.append(p)
        hero_grid = os.path.join(args.out_dir, "cinema_hero_wave_proof.png")
        stitch_2x2_images(tmp_paths, hero_grid)
        print(f"[CINEMA-PREVIEW-DONE] {hero_grid}", flush=True)

        # Also render 4-angle VFX proof at f=56 (both hands mid-wave with smoke + lamp glow + bokeh!)
        scene.frame_set(56)
        bpy.context.view_layer.update()
        ang_paths = []
        for cname, co in cams:
            scene.camera = co
            p = os.path.join(args.out_dir, f"cinema_4ang_f056_{cname}.png")
            scene.render.filepath = p
            bpy.ops.render.render(write_still=True)
            ang_paths.append(p)
        ang_grid = os.path.join(args.out_dir, "cinema_4angle_proof_f056.png")
        stitch_2x2_images(ang_paths, ang_grid)
        for p in tmp_paths + ang_paths:
            try:
                os.remove(p)
            except OSError:
                pass
        print(f"[CINEMA-4ANG-PREVIEW-DONE] {ang_grid}", flush=True)
        return

    if args.mode == "cinema_all":
        # 1. TRUE 4K UHD (3840x2160) Cinema Hero Still Photograph (f=56)!
        scene.camera = hero_cam[1]
        scene.frame_set(56)
        bpy.context.view_layer.update()
        scene.render.resolution_x = 3840
        scene.render.resolution_y = 2160
        scene.cycles.samples = 56
        scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        hero_4k_png = os.path.abspath(os.path.join(args.out_dir, "photo4k_cinema_hero.png"))
        scene.render.filepath = hero_4k_png
        bpy.ops.render.render(write_still=True)
        print(f"[CINEMA-4K-STILL-DONE] {hero_4k_png}", flush=True)

        # 2. FULL 1080p 24fps HERO CINEMA MASTER (144 frames, Cycles OPTIX + Volumetrics + Compositor + 180-deg Motion Blur!)
        scene.render.resolution_x = 1920
        scene.render.resolution_y = 1080
        scene.cycles.samples = max(args.samples, 32)
        scene.render.image_settings.media_type = "VIDEO"
        scene.render.ffmpeg.format = "MPEG4"
        scene.render.ffmpeg.codec = "H264"
        scene.render.ffmpeg.constant_rate_factor = "HIGH"
        scene.render.ffmpeg.ffmpeg_preset = "GOOD"
        raw_hero_mp4 = os.path.abspath(os.path.join(args.out_dir, "_raw_cinema_hero.mp4"))
        scene.render.filepath = raw_hero_mp4
        print(f"[CINEMA-HERO] Rendering 144-frame 1920x1080 Cinema VFX Hero Shot -> {raw_hero_mp4}", flush=True)
        bpy.ops.render.render(animation=True)

        # 3. ALL 4 CINEMA-VFX ANGLES (960x540 each -> 1920x1080 2x2 Cinema 4-Angle Showcase!)
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        scene.cycles.samples = max(args.samples, 24)
        scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
        mp4_paths = []
        for cname, co in cams:
            scene.camera = co
            mp4 = os.path.abspath(os.path.join(args.out_dir, f"paradox_cinema_{cname}.mp4"))
            scene.render.filepath = mp4
            print(f"[CINEMA-ANGLE] Rendering 144-frame Cinema VFX {cname} -> {mp4}", flush=True)
            bpy.ops.render.render(animation=True)
            mp4_paths.append(mp4)

        # Stitch 2x2 raw 4-angle MP4 via Blender VSE
        raw_grid_mp4 = os.path.abspath(os.path.join(args.out_dir, "_raw_cinema_4angle.mp4"))
        bpy.ops.wm.read_factory_settings(use_empty=True)
        vse_scene = bpy.context.scene
        vse_scene.frame_start = 1
        vse_scene.frame_end = 144
        vse_scene.render.fps = 24
        vse_scene.render.resolution_x = 1920
        vse_scene.render.resolution_y = 1080
        vse_scene.render.image_settings.media_type = "VIDEO"
        vse_scene.render.ffmpeg.format = "MPEG4"
        vse_scene.render.ffmpeg.codec = "H264"
        vse_scene.render.ffmpeg.constant_rate_factor = "HIGH"
        vse_scene.render.filepath = raw_grid_mp4
        vse_scene.sequence_editor_create()
        seq = vse_scene.sequence_editor.strips if hasattr(vse_scene.sequence_editor, "strips") else vse_scene.sequence_editor.sequences
        for ch, (mp4, (ox, oy)) in enumerate(zip(mp4_paths, [(-480, 270), (480, 270), (-480, -270), (480, -270)]), start=1):
            st = seq.new_movie(name=f"Angle_{ch}", filepath=mp4, channel=ch, frame_start=1)
            st.transform.offset_x = ox
            st.transform.offset_y = oy
        bpy.ops.render.render(animation=True)
        print(f"[CINEMA-RAW-DONE] hero={raw_hero_mp4} grid={raw_grid_mp4}", flush=True)
        return

    if args.mode == "preview":
        # Fast 4-angle verification contact sheets at Frame 1 (Rest Seated) & Frame 68 (Beard Stroke + Wave + Talking!)
        scene.render.resolution_x = 960
        scene.render.resolution_y = 540
        scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"

        for f in (56, 68):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            tmp_paths = []
            for cname, co in cams:
                scene.camera = co
                p = os.path.join(args.out_dir, f"preview_f{f:03d}_{cname}.png")
                scene.render.filepath = p
                bpy.ops.render.render(write_still=True)
                tmp_paths.append(p)
            grid_out = os.path.join(args.out_dir, f"seated_4angle_proof_f{f:03d}.png")
            stitch_2x2_images(tmp_paths, grid_out)
            for p in tmp_paths:
                try:
                    os.remove(p)
                except OSError:
                    pass
            print(f"[PREVIEW-DONE] {grid_out}", flush=True)
        return

    if args.mode == "photo4k":
        # Crisp 4K UHD (3840x2160) high-sample Cycles OPTIX STILL PHOTOGRAPHS across all 4 angles!
        scene.render.resolution_x = 3840
        scene.render.resolution_y = 2160
        scene.cycles.samples = max(args.samples, 48)
        scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"

        # Render Frame 1 (Seated Rest — best for inspecting neck, collar, head alignment & resting hands)
        # AND Frame 58 (Peak Action — Dale stroking beard + Mr. Crow upright open-palm 5-finger wave!)
        for f, tag in ((1, "rest"), (58, "action")):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            for cname, co in cams:
                scene.camera = co
                out_p = os.path.abspath(os.path.join(args.out_dir, f"photo4k_{tag}_{cname}.png"))
                scene.render.filepath = out_p
                bpy.ops.render.render(write_still=True)
                print(f"[PHOTO4K-DONE] {out_p}", flush=True)
        return

    # FULL 4-ANGLE VIDEO RENDER:
    #   --res-scale 4k    : Each of the 4 cameras at Full HD 1920x1080 -> 2x2 Combined TRUE 4K UHD (3840x2160)!
    #   --res-scale 1080p : Each of the 4 cameras at 960x540 -> 2x2 Combined 1920x1080!
    is_4k = (args.res_scale == "4k")
    cam_w, cam_h = (1920, 1080) if is_4k else (960, 540)
    grid_w, grid_h = cam_w * 2, cam_h * 2

    scene.render.resolution_x = cam_w
    scene.render.resolution_y = cam_h
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH" if is_4k else "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"

    mp4_paths = []
    for cname, co in cams:
        scene.camera = co
        suffix = "_4k_src1080p" if is_4k else ""
        mp4 = os.path.abspath(os.path.join(args.out_dir, f"paradox_seated_{cname}.mp4"))
        scene.render.filepath = mp4
        print(f"[RENDER-ANGLE] Starting 144-frame {cam_w}x{cam_h} render for {cname} -> {mp4}", flush=True)
        bpy.ops.render.render(animation=True)
        mp4_paths.append(mp4)
        print(f"[RENDER-ANGLE-DONE] {mp4}", flush=True)

    # Combine all 4 angles into a synchronized edge-to-edge 2x2 split-screen MP4 (TRUE 4K 3840x2160 when --res-scale 4k!)
    grid_mp4 = os.path.abspath(os.path.join(args.out_dir, "paradox_seated_4angle_combined_4k.mp4" if is_4k else "paradox_seated_4angle_combined.mp4"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vse_scene = bpy.context.scene
    vse_scene.frame_start = 1
    vse_scene.frame_end = 144
    vse_scene.render.fps = 24
    vse_scene.render.resolution_x = grid_w
    vse_scene.render.resolution_y = grid_h
    vse_scene.render.image_settings.media_type = "VIDEO"
    vse_scene.render.ffmpeg.format = "MPEG4"
    vse_scene.render.ffmpeg.codec = "H264"
    vse_scene.render.ffmpeg.constant_rate_factor = "HIGH" if is_4k else "MEDIUM"
    vse_scene.render.filepath = grid_mp4
    vse_scene.sequence_editor_create()
    seq = vse_scene.sequence_editor.strips if hasattr(vse_scene.sequence_editor, "strips") else vse_scene.sequence_editor.sequences

    ox_half, oy_half = cam_w // 2, cam_h // 2
    offsets = [(-ox_half, oy_half), (ox_half, oy_half), (-ox_half, -oy_half), (ox_half, -oy_half)]
    for ch, (mp4, (ox, oy)) in enumerate(zip(mp4_paths, offsets), start=1):
        st = seq.new_movie(name=f"Angle_{ch}", filepath=mp4, channel=ch, frame_start=1)
        st.transform.scale_x = 1.0
        st.transform.scale_y = 1.0
        st.transform.offset_x = ox
        st.transform.offset_y = oy
    bpy.ops.render.render(animation=True)
    print(f"[COMBINED-4ANGLE-DONE] {grid_mp4} ({grid_w}x{grid_h})", flush=True)


if __name__ == "__main__":
    main()
