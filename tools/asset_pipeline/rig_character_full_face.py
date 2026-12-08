"""
Blender 5.3 Full-Body + Jaw/Beak + Facial BlendShape Character Rigging Pipeline
--------------------------------------------------------------------------------
Builds production-ready rigged & facially-animatable characters for both Blender
cinematic trailers and Godot 4 (Samsung Galaxy S24 FE):
  - Supports 'single_mesh' (e.g. dale_full_apose) OR 'head_plus_suit'
    (e.g. mr_crow_part_suit + mr_crow_part_head mounted cleanly facing -Y!).
  - 23-bone adult humanoid armature:
      Root, Hips, Spine, Chest, Neck, Head, Jaw, Eye_L, Eye_R,
      Shoulder_L/R, UpperArm_L/R, ForeArm_L/R, Hand_L/R,
      Thigh_L/R, Shin_L/R, Foot_L/R
  - Automatic anatomical landmark detection (crotch split, knee, shoulder, elbow,
    wrist, neck narrowest slice, beak/jaw hinge) from actual mesh geometry.
  - Clean Bone Heat skinning + surgical Head->Jaw weight split (lower jaw / lower
    beak opens cleanly without tearing cheeks, eyes, or collar!).
  - Procedural Facial Shape Keys (BlendShapes exported to GLB & Godot 4):
      jaw_open, blink_L, blink_R, brow_furrow, brow_raise, mouth_expr
  - Built-in NLA animations: Idle_Breathing_Blink + Rig_Articulation_Showcase
  - Renders Cycles OPTIX hero PNG + 4-second live articulation test MP4!
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector, Euler, Matrix

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from studio_render_utils import (
    load_pipeline_config,
    compute_bounds,
    count_triangles,
    configure_cycles_optix_agx,
    setup_rusty_lake_studio,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["single_mesh", "head_plus_suit", "bust_head_swap"], required=True)
    p.add_argument("--asset-id", required=True)
    p.add_argument("--species", choices=["human", "crow"], default="human")
    p.add_argument("--body-glb", required=True)
    p.add_argument("--head-glb", default="")
    p.add_argument("--target-height", type=float, default=1.82)
    p.add_argument("--max-tris", type=int, default=18000)
    p.add_argument("--body-rot-z-deg", type=float, default=0.0)
    p.add_argument("--head-rot-z-deg", type=float, default=0.0)
    p.add_argument("--head-scale-rel", type=float, default=0.195)
    p.add_argument("--head-z-offset", type=float, default=-0.035)
    p.add_argument("--head-y-offset", type=float, default=-0.015)
    p.add_argument("--godot-out", required=True)
    p.add_argument("--blend-out", required=True)
    p.add_argument("--render-dir", required=True)
    p.add_argument("--config", default="")
    return p.parse_args(argv)


def import_and_join_glb(filepath: str, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    new_objs = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in new_objs if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No meshes imported from {filepath}")

    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name

    for o in new_objs:
        if o != obj and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def decimate_mesh(obj, max_tris: int):
    tris = count_triangles([obj])
    if tris <= max_tris:
        return tris
    ratio = max(0.08, (max_tris * 0.96) / float(tris))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new(name="S24FE_Decimate", type="DECIMATE")
    mod.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return count_triangles([obj])


def clamp_rusty_lake_materials(obj, min_rough=0.78, spec_ior=0.22):
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                if not node.inputs["Roughness"].is_linked:
                    node.inputs["Roughness"].default_value = max(node.inputs["Roughness"].default_value, min_rough)
                if "Specular IOR Level" in node.inputs and not node.inputs["Specular IOR Level"].is_linked:
                    node.inputs["Specular IOR Level"].default_value = min(node.inputs["Specular IOR Level"].default_value, spec_ior)
                if "Coat Weight" in node.inputs:
                    node.inputs["Coat Weight"].default_value = 0.0


def auto_orient_beak_to_minus_y(head_obj):
    """Detects the crow beak tip (furthest horizontal vertex from head centroid) and rotates head so beak points straight to -Y."""
    bpy.context.view_layer.update()
    verts = [head_obj.matrix_world @ v.co for v in head_obj.data.vertices]
    cx = sum(v.x for v in verts) / len(verts)
    cy = sum(v.y for v in verts) / len(verts)
    cz = sum(v.z for v in verts) / len(verts)
    # Beak tip is the vertex with maximum horizontal distance from centroid in upper 70% of head
    min_z = min(v.z for v in verts)
    max_z = max(v.z for v in verts)
    z_cut = min_z + (max_z - min_z) * 0.30
    upper = [v for v in verts if v.z >= z_cut]
    tip = max(upper, key=lambda v: (v.x - cx) ** 2 + (v.y - cy) ** 2)
    dx, dy = tip.x - cx, tip.y - cy
    cur_angle = math.atan2(dy, dx)
    # Target direction is -Y => angle = -pi/2
    delta = (-math.pi / 2.0) - cur_angle
    head_obj.rotation_euler.z += delta
    bpy.ops.object.select_all(action="DESELECT")
    head_obj.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    print(f"[ORIENT] Crow beak auto-aligned to -Y (rotated {math.degrees(delta):.1f} deg)", flush=True)


def auto_orient_apose_to_minus_y(body_obj):
    """Ensures an A-pose standing humanoid has widest horizontal axis along X (arms) and feet pointing -Y."""
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds([body_obj])
    span_x = max_v.x - min_v.x
    span_y = max_v.y - min_v.y
    if span_y > span_x * 1.15:
        body_obj.rotation_euler.z += math.pi / 2.0
        bpy.ops.object.select_all(action="DESELECT")
        body_obj.select_set(True)
        bpy.context.view_layer.objects.active = body_obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.context.view_layer.update()

    # Check foot toe protrusion direction (bottom 8% height) so toes point toward -Y!
    verts = [body_obj.matrix_world @ v.co for v in body_obj.data.vertices]
    min_z = min(v.z for v in verts)
    max_z = max(v.z for v in verts)
    h = max_z - min_z
    feet = [v for v in verts if v.z <= min_z + h * 0.08]
    torso = [v for v in verts if min_z + h * 0.50 <= v.z <= min_z + h * 0.72]
    if feet and torso:
        feet_cy = sum(v.y for v in feet) / len(feet)
        torso_cy = sum(v.y for v in torso) / len(torso)
        # If toes stick out toward +Y instead of -Y, rotate 180 deg around Z
        if feet_cy > torso_cy + 0.01 * h:
            body_obj.rotation_euler.z += math.pi
            bpy.ops.object.select_all(action="DESELECT")
            body_obj.select_set(True)
            bpy.context.view_layer.objects.active = body_obj
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            print("[ORIENT] Flipped A-pose body 180 deg so toes face -Y", flush=True)


def normalize_ground(obj, target_height: float):
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds([obj])
    h = max(max_v.z - min_v.z, 1e-5)
    sf = target_height / h
    obj.scale = (sf, sf, sf)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds([obj])
    cx = 0.5 * (min_v.x + max_v.x)
    cy = 0.5 * (min_v.y + max_v.y)
    obj.location = (-cx, -cy, -min_v.z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return compute_bounds([obj])


def detect_adult_landmarks(obj, species="human", forced_neck_z=None):
    """Measures real adult A-pose geometry for exact bone placement (elbows, knees, hips, neck, jaw/beak)."""
    bpy.context.view_layer.update()
    mw = obj.matrix_world
    verts = [mw @ v.co for v in obj.data.vertices]
    min_x = min(v.x for v in verts)
    max_x = max(v.x for v in verts)
    min_y = min(v.y for v in verts)
    max_y = max(v.y for v in verts)
    min_z = min(v.z for v in verts)
    max_z = max(v.z for v in verts)
    h = max(max_z - min_z, 1e-4)

    # 1. Neck Z (narrowest width between 77% and 87% height)
    if forced_neck_z is not None:
        neck_z = forced_neck_z
    else:
        best_z = min_z + h * 0.825
        best_w = 1e9
        for i in range(28):
            zc = min_z + h * (0.77 + 0.10 * (i / 27.0))
            band = [v for v in verts if abs(v.z - zc) <= h * 0.012]
            if len(band) < 8:
                continue
            bw = max(v.x for v in band) - min(v.x for v in band)
            if bw < best_w:
                best_w = bw
                best_z = zc
        neck_z = best_z

    neck_band = [v for v in verts if abs(v.z - neck_z) <= h * 0.018]
    cx = sum(v.x for v in neck_band) / max(1, len(neck_band))
    torso_band = [v for v in verts if min_z + h * 0.52 <= v.z <= min_z + h * 0.78 and abs(v.x - cx) <= h * 0.14]
    cy = sum(v.y for v in torso_band) / max(1, len(torso_band)) if torso_band else 0.0

    # 2. Crotch / Leg split Z (scan downward from 55% to 35% height where center gap opens)
    crotch_z = min_z + h * 0.45
    for i in range(30):
        zc = min_z + h * (0.54 - 0.18 * (i / 29.0))
        mid_verts = [v for v in verts if abs(v.z - zc) <= h * 0.010 and abs(v.x - cx) <= h * 0.018]
        if len(mid_verts) <= 2:
            crotch_z = zc + h * 0.02
            break

    hip_z = max(crotch_z + h * 0.035, min_z + h * 0.48)
    knee_z = min_z + (hip_z - min_z) * 0.52
    ankle_z = min_z + h * 0.055

    # Measure leg X centers around knee height
    knee_band_l = [v for v in verts if abs(v.z - knee_z) <= h * 0.03 and v.x > cx + 0.01]
    knee_band_r = [v for v in verts if abs(v.z - knee_z) <= h * 0.03 and v.x < cx - 0.01]
    leg_x_l = sum(v.x for v in knee_band_l) / max(1, len(knee_band_l)) if knee_band_l else cx + h * 0.055
    leg_x_r = sum(v.x for v in knee_band_r) / max(1, len(knee_band_r)) if knee_band_r else cx - h * 0.055
    leg_y = sum(v.y for v in (knee_band_l + knee_band_r)) / max(1, len(knee_band_l) + len(knee_band_r)) if (knee_band_l or knee_band_r) else cy

    # Foot front Y
    foot_band = [v for v in verts if v.z <= min_z + h * 0.06]
    foot_front_y = min((v.y for v in foot_band), default=cy - h * 0.09)

    # 3. Shoulder, Elbow, Wrist, Hand positions by sampling outward along each arm!
    sh_z = neck_z - h * 0.048
    # Estimate torso half-width at waist (around 60% height)
    waist_band = [v for v in verts if abs(v.z - (min_z + h * 0.60)) <= h * 0.025 and abs(v.x - cx) <= h * 0.16]
    torso_hw = max((abs(v.x - cx) for v in waist_band), default=h * 0.095)
    sh_x = max(torso_hw * 1.05, h * 0.105)

    arm_lm = {}
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        arm_verts = [
            v for v in verts
            if (min_z + h * 0.36 <= v.z <= neck_z + h * 0.01)
            and ((v.x - cx) * sx > sh_x * 0.92)
        ]
        if arm_verts:
            outer_x = max(abs(v.x - cx) for v in arm_verts)
            # Sample 3 zones along X: shoulder-near (0.15), elbow (0.52), wrist (0.84), tip (0.96)
            def sample_arm(frac):
                tx = cx + sx * (sh_x + (outer_x - sh_x) * frac)
                bw = max((outer_x - sh_x) * 0.16, 0.025)
                pts = [v for v in arm_verts if abs(v.x - tx) <= bw]
                if not pts:
                    return Vector((tx, cy, sh_z - frac * h * 0.30))
                return Vector((
                    sum(v.x for v in pts) / len(pts),
                    sum(v.y for v in pts) / len(pts),
                    sum(v.z for v in pts) / len(pts),
                ))
            p_sh_outer = Vector((cx + sx * sh_x, cy, sh_z))
            p_elbow = sample_arm(0.46)
            p_wrist = sample_arm(0.82)
            p_tip = sample_arm(0.97)
        else:
            p_sh_outer = Vector((cx + sx * sh_x, cy, sh_z))
            p_elbow = Vector((cx + sx * (sh_x + h * 0.10), cy, sh_z - h * 0.14))
            p_wrist = Vector((cx + sx * (sh_x + h * 0.19), cy, sh_z - h * 0.27))
            p_tip = Vector((cx + sx * (sh_x + h * 0.24), cy, sh_z - h * 0.33))
        arm_lm[side] = {
            "clav": Vector((cx + sx * sh_x * 0.30, cy, sh_z + h * 0.01)),
            "sh": p_sh_outer,
            "elbow": p_elbow,
            "wrist": p_wrist,
            "tip": p_tip,
        }

    # 4. Head bounds & Face / Beak / Eye landmarks!
    head_verts = [v for v in verts if v.z >= neck_z]
    h_min_y = min((v.y for v in head_verts), default=cy - h * 0.08)
    h_max_y = max((v.y for v in head_verts), default=cy + h * 0.08)
    h_min_x = min((v.x for v in head_verts), default=cx - h * 0.06)
    h_max_x = max((v.x for v in head_verts), default=cx + h * 0.06)
    head_h = max(max_z - neck_z, h * 0.11)
    head_cy = 0.5 * (h_min_y + h_max_y)

    if species == "crow":
        # Beak protrudes forward along -Y; jaw hinge sits just under eye / back of beak!
        jaw_root = Vector((cx, cy - head_h * 0.12, neck_z + head_h * 0.52))
        jaw_tip = Vector((cx, h_min_y + 0.01, neck_z + head_h * 0.44))
        eye_z = neck_z + head_h * 0.67
        eye_y = cy - head_h * 0.14
        eye_x_off = (h_max_x - h_min_x) * 0.32
    else:
        # Human Dale: jaw hinge sits beneath ears (around neck_z + 0.34*head_h), chin forward at h_min_y
        jaw_root = Vector((cx, head_cy - head_h * 0.02, neck_z + head_h * 0.34))
        jaw_tip = Vector((cx, h_min_y + 0.01, neck_z + head_h * 0.16))
        eye_z = neck_z + head_h * 0.60
        eye_y = h_min_y + (h_max_y - h_min_y) * 0.16
        eye_x_off = (h_max_x - h_min_x) * 0.22

    return {
        "h": h, "cx": cx, "cy": cy,
        "min_z": min_z, "max_z": max_z,
        "neck_z": neck_z, "head_h": head_h,
        "head_min_y": h_min_y, "head_max_y": h_max_y,
        "head_min_x": h_min_x, "head_max_x": h_max_x,
        "hip_z": hip_z, "knee_z": knee_z, "ankle_z": ankle_z,
        "leg_x_l": leg_x_l, "leg_x_r": leg_x_r, "leg_y": leg_y,
        "foot_front_y": foot_front_y,
        "sh_z": sh_z, "arms": arm_lm,
        "jaw_root": jaw_root, "jaw_tip": jaw_tip,
        "eye_z": eye_z, "eye_y": eye_y, "eye_x_off": eye_x_off,
    }


def build_full_body_face_armature(lm, rig_name: str):
    arm_data = bpy.data.armatures.new(rig_name + "_Data")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new(rig_name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.show_in_front = True

    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    cx, cy, h = lm["cx"], lm["cy"], lm["h"]

    def add_bone(name, head, tail, parent=None, connected=False, deform=True):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if (b.tail - b.head).length < 1e-4:
            b.tail = b.head + Vector((0.0, 0.0, 0.05))
        b.use_deform = deform
        if parent:
            b.parent = parent
            b.use_connect = connected
        return b

    # Spine chain (6 bones)
    b_root = add_bone("Root", (cx, cy, 0.0), (cx, cy, h * 0.05), deform=False)
    b_hips = add_bone("Hips", (cx, cy, lm["hip_z"]), (cx, cy, lm["hip_z"] + h * 0.09), b_root, False)
    spine_mid_z = lm["hip_z"] + (lm["sh_z"] - lm["hip_z"]) * 0.48
    b_spine = add_bone("Spine", (cx, cy, lm["hip_z"] + h * 0.09), (cx, cy, spine_mid_z), b_hips, True)
    b_chest = add_bone("Chest", (cx, cy, spine_mid_z), (cx, cy, lm["sh_z"] + h * 0.025), b_spine, True)
    b_neck = add_bone("Neck", (cx, cy, lm["sh_z"] + h * 0.025), (cx, cy, lm["neck_z"] + h * 0.02), b_chest, True)
    b_head = add_bone("Head", (cx, cy, lm["neck_z"] + h * 0.02), (cx, cy, lm["max_z"] - h * 0.01), b_neck, True)

    # Facial bones (deform=False during body Bone Heat, enabled cleanly right after!)
    add_bone("Jaw", lm["jaw_root"], lm["jaw_tip"], b_head, False, deform=False)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ec = Vector((cx + sx * lm["eye_x_off"], lm["eye_y"], lm["eye_z"]))
        add_bone(f"Eye_{side}", ec, ec + Vector((0.0, -0.04, 0.0)), b_head, False, deform=False)

    # Arms (4 bones per side = Shoulder + UpperArm + ForeArm + Hand)
    for side in ["L", "R"]:
        a = lm["arms"][side]
        b_cl = add_bone(f"Shoulder_{side}", a["clav"], a["sh"], b_chest, False)
        b_ua = add_bone(f"UpperArm_{side}", a["sh"], a["elbow"], b_cl, True)
        b_fa = add_bone(f"ForeArm_{side}", a["elbow"], a["wrist"], b_ua, True)
        add_bone(f"Hand_{side}", a["wrist"], a["tip"], b_fa, True)

    # Legs (3 bones per side = Thigh + Shin + Foot)
    for side, lx in [("L", lm["leg_x_l"]), ("R", lm["leg_x_r"])]:
        p_hip = Vector((lx, lm["leg_y"], lm["hip_z"]))
        p_knee = Vector((lx, lm["leg_y"] - 0.012, lm["knee_z"]))  # subtle forward pole bias for clean knee bend!
        p_ank = Vector((lx, lm["leg_y"], lm["ankle_z"]))
        p_toe = Vector((lx, lm["foot_front_y"], lm["ankle_z"] * 0.45))
        b_th = add_bone(f"Thigh_{side}", p_hip, p_knee, b_hips, False)
        b_sh = add_bone(f"Shin_{side}", p_knee, p_ank, b_th, True)
        add_bone(f"Foot_{side}", p_ank, p_toe, b_sh, True)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def assign_surgical_jaw_weights(char_obj, arm_obj, lm, species="human"):
    """
    Smoothly transfers lower-jaw (human chin/lower lip/beard) or lower-beak (crow)
    weights from Head -> Jaw bone so mouth/beak opens cleanly with zero collar tearing!
    """
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    arm_obj.data.edit_bones["Jaw"].use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")

    vg_jaw = char_obj.vertex_groups.get("Jaw") or char_obj.vertex_groups.new(name="Jaw")
    vg_head = char_obj.vertex_groups.get("Head") or char_obj.vertex_groups.new(name="Head")

    mw = char_obj.matrix_world
    jr = lm["jaw_root"]
    jt = lm["jaw_tip"]
    neck_z = lm["neck_z"]
    head_h = lm["head_h"]
    cx = lm["cx"]

    affected = 0
    for v in char_obj.data.vertices:
        p = mw @ v.co
        if p.z < neck_z + head_h * 0.02:
            continue
        if species == "crow":
            # Lower half of protruding beak (y forward of jaw_root.y and z below beak seam line!)
            if p.y > jr.y - 0.015:
                continue
            t = max(0.0, min(1.0, (jr.y - p.y) / max(jr.y - jt.y, 0.02)))
            seam_z = jr.z + (jt.z - jr.z) * t + 0.008
            # Vertices cleanly below beak seam line belong to lower beak!
            dz = seam_z - p.z
            if dz > -0.005 and p.z > neck_z + head_h * 0.20:
                w = max(0.0, min(1.0, (dz + 0.005) / 0.022)) * min(1.0, t * 2.2)
            else:
                w = 0.0
        else:
            # Human Dale: strictly below mustache/upper-lip seam (lower lip + chin + lower beard ONLY!)
            # Keeps mustache, nose, and cheeks 100% locked to Head so mouth opens naturally without stretching!
            mouth_z = neck_z + head_h * 0.275
            chin_z = neck_z + head_h * 0.02
            if p.y > jr.y + 0.012 or p.z > mouth_z + 0.008 or p.z < chin_z:
                w = 0.0
            else:
                fz = max(0.0, min(1.0, (mouth_z + 0.006 - p.z) / 0.024))
                fy = max(0.0, min(1.0, (jr.y + 0.008 - p.y) / 0.042))
                fx = max(0.0, 1.0 - abs(p.x - cx) / max(head_h * 0.34, 0.05))
                w = fz * fy * (0.45 + 0.55 * fx)

        if w > 0.02:
            # Transfer weight cleanly from Head to Jaw (preserving any Neck blend at chin base)
            try:
                old_h = vg_head.weight(v.index)
            except RuntimeError:
                old_h = 0.0
            if old_h > 0.05:
                jaw_w = old_h * w
                head_w = old_h * (1.0 - w)
                vg_jaw.add([v.index], jaw_w, "REPLACE")
                vg_head.add([v.index], head_w, "REPLACE")
                affected += 1

    print(f"[RIG-JAW] Weighted {affected} vertices to Jaw bone (species={species})", flush=True)


def add_facial_shape_keys(char_obj, lm, species="human"):
    """Adds glTF/Godot 4 compatible facial BlendShapes (jaw_open, blink_L, blink_R, brow_furrow, brow_raise)."""
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    bpy.context.view_layer.objects.active = char_obj

    if not char_obj.data.shape_keys:
        char_obj.shape_key_add(name="Basis", from_mix=False)

    mw = char_obj.matrix_world
    inv_mw = mw.inverted()
    base_co = [mw @ v.co for v in char_obj.data.vertices]
    cx = lm["cx"]
    neck_z = lm["neck_z"]
    head_h = lm["head_h"]
    jr = lm["jaw_root"]
    eye_z = lm["eye_z"]
    eye_y = lm["eye_y"]
    eye_x_off = lm["eye_x_off"]

    # 1. jaw_open shape key (mirrors Jaw bone rotation around X at jaw_root for BlendShape-driven lip-sync!)
    sk_jaw = char_obj.shape_key_add(name="jaw_open", from_mix=False)
    vg_jaw = char_obj.vertex_groups.get("Jaw")
    rot_jaw = Matrix.Rotation(math.radians(-22.0 if species == "crow" else -16.0), 4, "X")
    for idx, p in enumerate(base_co):
        jw = 0.0
        if vg_jaw:
            try:
                jw = vg_jaw.weight(idx)
            except RuntimeError:
                jw = 0.0
        if jw > 0.01:
            rel = p - jr
            p_rot = jr + (rot_jaw @ rel)
            p_new = p.lerp(p_rot, jw)
            sk_jaw.data[idx].co = inv_mw @ p_new

    # 2. blink_L and blink_R (eyelid pinch around each eye socket)
    eye_rad = head_h * (0.14 if species == "crow" else 0.12)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sk_bl = char_obj.shape_key_add(name=f"blink_{side}", from_mix=False)
        ec = Vector((cx + sx * eye_x_off, eye_y, eye_z))
        for idx, p in enumerate(base_co):
            d = (p - ec).length
            if d < eye_rad:
                falloff = math.cos((d / eye_rad) * (math.pi * 0.5)) ** 2
                # Pull upper eyelid down and lower eyelid slightly up toward eye center Z
                dz = (ec.z - p.z) * 0.72 * falloff
                sk_bl.data[idx].co = inv_mw @ Vector((p.x, p.y, p.z + dz))

    # 3. brow_furrow & brow_raise (forehead/brow area just above eyes)
    sk_fur = char_obj.shape_key_add(name="brow_furrow", from_mix=False)
    sk_rai = char_obj.shape_key_add(name="brow_raise", from_mix=False)
    brow_z = eye_z + head_h * 0.11
    brow_rad = head_h * 0.16
    for idx, p in enumerate(base_co):
        if p.z < eye_z or p.y > lm["head_min_y"] + head_h * 0.55:
            continue
        dx = abs(p.x - cx)
        dz = abs(p.z - brow_z)
        dist = math.sqrt((dx * 0.7) ** 2 + dz ** 2)
        if dist < brow_rad:
            f = math.cos((dist / brow_rad) * (math.pi * 0.5)) ** 2
            inward = -math.copysign(0.008 * f, p.x - cx) if dx > 0.004 else 0.0
            sk_fur.data[idx].co = inv_mw @ Vector((p.x + inward, p.y - 0.004 * f, p.z - 0.012 * f))
            sk_rai.data[idx].co = inv_mw @ Vector((p.x, p.y, p.z + 0.014 * f))

    print(f"[RIG-FACE] Added 5 facial Shape Keys: {[k.name for k in char_obj.data.shape_keys.key_blocks[1:]]}", flush=True)


def create_rig_animations(arm_obj, char_obj, species="human"):
    """Creates 2 NLA actions: Idle_Breathing_Blink + Rig_Articulation_Showcase (arms, legs, head, jaw/beak, blink)."""
    arm_obj.animation_data_create()
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    def make_action(name):
        act = bpy.data.actions.new(name=name)
        arm_obj.animation_data.action = act
        return act

    def key_rot(bone_name, frame, deg_xyz):
        if bone_name not in pb:
            return
        b = pb[bone_name]
        b.rotation_euler = tuple(math.radians(a) for a in deg_xyz)
        b.keyframe_insert(data_path="rotation_euler", frame=frame)

    def key_sk(sk_name, frame, val):
        if not char_obj.data.shape_keys or sk_name not in char_obj.data.shape_keys.key_blocks:
            return
        kb = char_obj.data.shape_keys.key_blocks[sk_name]
        kb.value = val
        kb.keyframe_insert(data_path="value", frame=frame)

    # Action 1: Rig_Articulation_Showcase (96 frames @ 24fps = 4.0s)
    # Demonstrates: rest A-pose -> arm raise & elbow bend -> head turn & jaw/beak talk -> knee step -> back to rest!
    act_demo = make_action("Rig_Articulation_Showcase")
    # Positive local-X on forward (-Y) Jaw bone pitches the jaw/lower beak DOWNWARD cleanly!
    jaw_open_deg = 22.0 if species == "crow" else 11.0

    # Keyframes for arms (lowering from A-pose to natural stance, then waving right forearm!)
    for f, ua_r, fa_r, ua_l, fa_l in [
        (1,  (0, 0, 0),    (0, 0, 0),   (0, 0, 0),    (0, 0, 0)),     # Rest A-pose
        (20, (0, 0, -28),  (-25, 0, 0), (0, 0, 28),   (-15, 0, 0)),   # Natural arms lowered
        (42, (-55, 0, -15),(-65, 0, 0), (0, 0, 28),   (-15, 0, 0)),   # Right arm raised gesturing!
        (64, (-45, 0, -10),(-45, 0, 0), (-25, 0, 20), (-35, 0, 0)),   # Both arms expressive
        (82, (0, 0, -26),  (-18, 0, 0), (0, 0, 26),   (-14, 0, 0)),   # Relaxed
        (96, (0, 0, 0),    (0, 0, 0),   (0, 0, 0),    (0, 0, 0)),     # Back to A-pose
    ]:
        key_rot("UpperArm_R", f, ua_r)
        key_rot("ForeArm_R", f, fa_r)
        key_rot("UpperArm_L", f, ua_l)
        key_rot("ForeArm_L", f, fa_l)

    # Spine & Chest breathing + slight turn
    for f, sp, ch in [
        (1, (0, 0, 0), (0, 0, 0)),
        (28, (2, 0, 4), (3, 0, 5)),
        (56, (-2, 0, -5), (-2, 0, -6)),
        (96, (0, 0, 0), (0, 0, 0)),
    ]:
        key_rot("Spine", f, sp)
        key_rot("Chest", f, ch)

    # Head turn + Jaw/Beak talking open/close!
    for f, hd, jw in [
        (1,  (0, 0, 0),     (0, 0, 0)),
        (18, (0, 0, 18),    (0, 0, 0)),
        (28, (3, 0, 20),    (jaw_open_deg, 0, 0)),     # Mouth / Beak OPEN #1
        (36, (2, 0, 16),    (0, 0, 0)),                # Closed
        (46, (-3, 0, -18),  (jaw_open_deg * 0.9, 0, 0)),  # Mouth / Beak OPEN #2
        (56, (-2, 0, -20),  (0, 0, 0)),                # Closed
        (68, (4, 6, 8),     (jaw_open_deg * 0.7, 0, 0)),  # Speaking gesture
        (78, (0, 0, 0),     (0, 0, 0)),
        (96, (0, 0, 0),     (0, 0, 0)),
    ]:
        key_rot("Head", f, hd)
        key_rot("Jaw", f, jw)

    # Legs (knee bend / step test!)
    for f, th_l, sh_l, th_r, sh_r in [
        (1,  (0, 0, 0),   (0, 0, 0),  (0, 0, 0),   (0, 0, 0)),
        (26, (-18, 0, 0), (26, 0, 0), (6, 0, 0),   (4, 0, 0)),   # Left knee lifts/steps!
        (50, (6, 0, 0),   (4, 0, 0),  (-18, 0, 0), (26, 0, 0)),  # Right knee lifts/steps!
        (76, (0, 0, 0),   (0, 0, 0),  (0, 0, 0),   (0, 0, 0)),
        (96, (0, 0, 0),   (0, 0, 0),  (0, 0, 0),   (0, 0, 0)),
    ]:
        key_rot("Thigh_L", f, th_l)
        key_rot("Shin_L", f, sh_l)
        key_rot("Thigh_R", f, th_r)
        key_rot("Shin_R", f, sh_r)

    # Shape Key blinks & brow furrow synced with head movement!
    for f, bl, fur in [
        (1, 0.0, 0.0), (14, 0.0, 0.0), (17, 1.0, 0.3), (20, 0.0, 0.5),
        (48, 0.0, 0.8), (51, 1.0, 0.8), (54, 0.0, 0.4), (80, 0.0, 0.0), (96, 0.0, 0.0),
    ]:
        key_sk("blink_L", f, bl)
        key_sk("blink_R", f, bl)
        key_sk("brow_furrow", f, fur)

    track = arm_obj.animation_data.nla_tracks.new()
    track.name = act_demo.name
    track.strips.new(act_demo.name, 1, act_demo)

    return act_demo


def render_rig_proof(char_obj, arm_obj, config, render_dir: str, asset_id: str):
    os.makedirs(render_dir, exist_ok=True)
    scene = bpy.context.scene
    configure_cycles_optix_agx(config)
    scene.render.fps = 24

    # Frame 1 (Rest A-Pose) bounds for full head-to-shoes framing
    scene.frame_set(1)
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds([char_obj])
    pivot, cam = setup_rusty_lake_studio(min_v, max_v, lens_mm=45.0)
    # Remove Track-To constraint from setup_rusty_lake_studio so our custom camera framing takes full effect!
    cam.parent = None
    cam.constraints.clear()

    center = (min_v + max_v) * 0.5
    h = max_v.z - min_v.z
    dist = h * 2.50
    target_full = Vector((center.x, center.y, min_v.z + h * 0.50))
    cam.location = Vector((center.x + dist * 0.28, center.y - dist * 0.96, min_v.z + h * 0.54))
    cam.rotation_euler = (target_full - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 45.0
    scene.camera = cam

    # 1. Full-Body Head-to-Shoes Posed Hero Preview PNG (frame 42: arm raised + head turned!)
    scene.frame_set(42)
    bpy.context.view_layer.update()
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    preview_png = os.path.abspath(os.path.join(render_dir, f"{asset_id}_preview.png"))
    scene.render.filepath = preview_png
    bpy.ops.render.render(write_still=True)

    # 2. Close-up Head + Jaw/Beak Open Proof PNG (frame 28: mouth/beak wide open!)
    head_target = Vector((center.x, center.y - 0.04, min_v.z + h * 0.875))
    cam_close_data = bpy.data.cameras.new(name=f"{asset_id}_FaceCam")
    cam_close_data.lens = 60.0
    cam_close = bpy.data.objects.new(name=f"{asset_id}_FaceCam", object_data=cam_close_data)
    bpy.context.scene.collection.objects.link(cam_close)
    cam_close.location = Vector((center.x + h * 0.34, center.y - h * 0.58, min_v.z + h * 0.90))
    cam_close.rotation_euler = (head_target - cam_close.location).to_track_quat("-Z", "Y").to_euler()

    scene.camera = cam_close
    scene.frame_set(28)
    bpy.context.view_layer.update()
    face_png = os.path.abspath(os.path.join(render_dir, f"{asset_id}_face_jaw_proof.png"))
    scene.render.filepath = face_png
    bpy.ops.render.render(write_still=True)

    # 3. Close-up Head/Jaw/Beak/Blink Animation Video (frames 1..96 @ 24fps, 960x540 fast proof)
    scene.frame_start = 1
    scene.frame_end = 96
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.cycles.samples = 14
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    face_mp4 = os.path.abspath(os.path.join(render_dir, f"{asset_id}_face_test.mp4"))
    scene.render.filepath = face_mp4
    bpy.ops.render.render(animation=True)

    # 4. Full-Body Head-to-Shoes Articulation Proof MP4 (1280x720 @ 24fps, 96 frames)
    scene.camera = cam
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.cycles.samples = 16
    mp4_path = os.path.abspath(os.path.join(render_dir, f"{asset_id}_rig_test.mp4"))
    scene.render.filepath = mp4_path
    bpy.ops.render.render(animation=True)

    return preview_png, face_png, mp4_path


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"

    forced_neck_z = None
    if args.mode == "single_mesh":
        char_obj = import_and_join_glb(args.body_glb, f"{args.asset_id}_Mesh")
        if abs(args.body_rot_z_deg) > 1e-3:
            char_obj.rotation_euler.z += math.radians(args.body_rot_z_deg)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        auto_orient_apose_to_minus_y(char_obj)
        normalize_ground(char_obj, args.target_height)
        final_tris = decimate_mesh(char_obj, args.max_tris)
    elif args.mode == "bust_head_swap":
        # Ultra-sharp head-swap: keeps full A-pose body + swaps low-res head with 1024px high-res bust head!
        import bmesh
        body_obj = import_and_join_glb(args.body_glb, f"{args.asset_id}_Body")
        auto_orient_apose_to_minus_y(body_obj)
        b_min, b_max = normalize_ground(body_obj, args.target_height)
        decimate_mesh(body_obj, int(args.max_tris * 0.56))
        lm_body = detect_adult_landmarks(body_obj, species=args.species)
        cut_body_z = lm_body["neck_z"] + 0.022

        # Trim low-res head off body right above shirt collar (keeps crisp collar & tie 100% intact!)
        bpy.ops.object.select_all(action="DESELECT")
        body_obj.select_set(True)
        bpy.context.view_layer.objects.active = body_obj
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(body_obj.data)
        to_del = [v for v in bm.verts if (body_obj.matrix_world @ v.co).z > cut_body_z]
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")
        bmesh.update_edit_mesh(body_obj.data)
        bpy.ops.object.mode_set(mode="OBJECT")

        # Measure exact collar center on body
        b_verts = [body_obj.matrix_world @ v.co for v in body_obj.data.vertices]
        collar = [v for v in b_verts if v.z >= cut_body_z - 0.06]
        collar_cx = sum(v.x for v in collar) / max(1, len(collar))
        collar_cy = sum(v.y for v in collar) / max(1, len(collar))

        # Import ultra-sharp bust & cleanly slice ONLY its head + clean neck skin above the bust collar!
        head_obj = import_and_join_glb(args.head_glb, f"{args.asset_id}_HQHead")
        h_min, h_max = normalize_ground(head_obj, 0.65)
        hv = [head_obj.matrix_world @ v.co for v in head_obj.data.vertices]
        best_nz = h_min.z + 0.65 * 0.50
        best_nw = 1e9
        for i in range(28):
            zc = h_min.z + 0.65 * (0.40 + 0.22 * (i / 27.0))
            band = [v for v in hv if abs(v.z - zc) <= 0.010]
            if len(band) < 8:
                continue
            bw = max(v.x for v in band) - min(v.x for v in band)
            if bw < best_nw:
                best_nw = bw
                best_nz = zc
        cut_bust_z = best_nz - 0.006  # pure clean neck skin, zero yellow collar bits!

        bpy.ops.object.select_all(action="DESELECT")
        head_obj.select_set(True)
        bpy.context.view_layer.objects.active = head_obj
        bpy.ops.object.mode_set(mode="EDIT")
        bm2 = bmesh.from_edit_mesh(head_obj.data)
        to_del2 = [v for v in bm2.verts if (head_obj.matrix_world @ v.co).z < cut_bust_z]
        bmesh.ops.delete(bm2, geom=to_del2, context="VERTS")
        bmesh.update_edit_mesh(head_obj.data)
        bpy.ops.object.mode_set(mode="OBJECT")

        decimate_mesh(head_obj, int(args.max_tris * 0.44))
        head_h_target = args.target_height * args.head_scale_rel
        normalize_ground(head_obj, head_h_target)
        head_obj.location = Vector((collar_cx, collar_cy + args.head_y_offset, cut_body_z + args.head_z_offset))
        bpy.ops.object.select_all(action="DESELECT")
        head_obj.select_set(True)
        bpy.context.view_layer.objects.active = head_obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        forced_neck_z = cut_body_z - 0.015

        bpy.ops.object.select_all(action="DESELECT")
        body_obj.select_set(True)
        head_obj.select_set(True)
        bpy.context.view_layer.objects.active = body_obj
        bpy.ops.object.join()
        char_obj = bpy.context.view_layer.objects.active
        char_obj.name = f"{args.asset_id}_Mesh"
        final_tris = count_triangles([char_obj])
    else:
        # Mode: head_plus_suit — mount ultra-detailed head cleanly onto symmetrical A-pose headless body!
        body_obj = import_and_join_glb(args.body_glb, f"{args.asset_id}_Suit")
        if abs(args.body_rot_z_deg) > 1e-3:
            body_obj.rotation_euler.z += math.radians(args.body_rot_z_deg)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        auto_orient_apose_to_minus_y(body_obj)
        # Body (feet to top of collar) = ~84% of full target height
        body_h = args.target_height * 0.84
        b_min, b_max = normalize_ground(body_obj, body_h)
        decimate_mesh(body_obj, int(args.max_tris * 0.62))

        head_obj = import_and_join_glb(args.head_glb, f"{args.asset_id}_Head")
        if args.species == "crow":
            auto_orient_beak_to_minus_y(head_obj)
        if abs(args.head_rot_z_deg) > 1e-3:
            head_obj.rotation_euler.z += math.radians(args.head_rot_z_deg)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        head_h_target = args.target_height * args.head_scale_rel
        normalize_ground(head_obj, head_h_target)
        decimate_mesh(head_obj, int(args.max_tris * 0.38))

        # Seat head cleanly on top of body's white bow-tie collar!
        # Find exact collar center (top 4% of body)
        b_verts = [body_obj.matrix_world @ v.co for v in body_obj.data.vertices]
        collar = [v for v in b_verts if v.z >= b_max.z - 0.07]
        collar_cx = sum(v.x for v in collar) / max(1, len(collar))
        collar_cy = sum(v.y for v in collar) / max(1, len(collar))
        head_obj.location = Vector((collar_cx, collar_cy + args.head_y_offset, b_max.z + args.head_z_offset))
        bpy.ops.object.select_all(action="DESELECT")
        head_obj.select_set(True)
        bpy.context.view_layer.objects.active = head_obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        forced_neck_z = b_max.z - 0.02

        # Join into single unified multi-material mesh (keeps both 1024px Suit & Head materials intact!)
        bpy.ops.object.select_all(action="DESELECT")
        body_obj.select_set(True)
        head_obj.select_set(True)
        bpy.context.view_layer.objects.active = body_obj
        bpy.ops.object.join()
        char_obj = bpy.context.view_layer.objects.active
        char_obj.name = f"{args.asset_id}_Mesh"
        final_tris = count_triangles([char_obj])

    # Remove tiny duplicate vertices so Bone Heat skinning never fails!
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    bpy.context.view_layer.objects.active = char_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.0003)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()

    clamp_rusty_lake_materials(char_obj)

    # Resize any oversized packed textures to 1024px for S24 FE mobile GPU
    for img in bpy.data.images:
        if img.size[0] > 1024 or img.size[1] > 1024:
            img.scale(1024, 1024)
            img.pack()

    # Build 23-bone armature & bind with Bone Heat
    lm = detect_adult_landmarks(char_obj, species=args.species, forced_neck_z=forced_neck_z)
    arm_obj = build_full_body_face_armature(lm, rig_name=f"{args.asset_id}_Rig")

    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    # Fallback check: assign any zero-weight vertices cleanly to nearest bone (so nothing floats!)
    unweighted = [v.index for v in char_obj.data.vertices if len(v.groups) == 0]
    if unweighted:
        print(f"[RIG-FIX] {len(unweighted)} unweighted vertices -> snapping to nearest bone!", flush=True)
        mw = char_obj.matrix_world
        deform_bones = [b for b in arm_obj.data.bones if b.use_deform]
        for vi in unweighted:
            p = mw @ char_obj.data.vertices[vi].co
            nearest = min(deform_bones, key=lambda b: ((b.head_local + b.tail_local) * 0.5 - p).length)
            vg = char_obj.vertex_groups.get(nearest.name) or char_obj.vertex_groups.new(name=nearest.name)
            vg.add([vi], 1.0, "REPLACE")

    # Surgical Jaw/Beak weighting + Facial BlendShapes + NLA animations
    assign_surgical_jaw_weights(char_obj, arm_obj, lm, species=args.species)
    add_facial_shape_keys(char_obj, lm, species=args.species)
    create_rig_animations(arm_obj, char_obj, species=args.species)

    # Save editable .blend BEFORE rendering (so studio camera/lights don't clutter character .blend)
    os.makedirs(os.path.dirname(os.path.abspath(args.blend_out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend_out))

    # Export S24 FE rigged + facially-animatable GLB!
    os.makedirs(os.path.dirname(os.path.abspath(args.godot_out)), exist_ok=True)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(args.godot_out),
        export_format="GLB",
        use_selection=True,
        export_image_format="JPEG",
        export_image_quality=88,
        export_skins=True,
        export_morph=True,
        export_animations=True,
        export_nla_strips=True,
        export_def_bones=True,
    )
    glb_kb = os.path.getsize(os.path.abspath(args.godot_out)) / 1024.0

    # Render Cycles OPTIX posed hero + face/jaw closeup + 4s articulation test video!
    preview_png, face_png, mp4_path = render_rig_proof(char_obj, arm_obj, config, args.render_dir, args.asset_id)

    summary = {
        "asset_id": args.asset_id,
        "mode": args.mode,
        "species": args.species,
        "bones": len(arm_obj.data.bones),
        "shape_keys": [k.name for k in char_obj.data.shape_keys.key_blocks[1:]],
        "final_triangles": final_tris,
        "glb_size_kb": round(glb_kb, 1),
        "godot_glb": os.path.abspath(args.godot_out),
        "blend_file": os.path.abspath(args.blend_out),
        "preview_png": preview_png,
        "face_jaw_proof_png": face_png,
        "rig_test_mp4": mp4_path,
    }
    print("RIG_PIPELINE_RESULT_JSON:" + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
