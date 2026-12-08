"""
Official Blender 5.3 Rigify v7 Character Builder
------------------------------------------------
Combines:
  1. Pure-Quad Tailored Suit Bodies (`build_quad_suit_body.py`):
     - Watertight quad topology with dense circular joint edge loops at every
       Shoulder, Elbow, Wrist, Hip, Knee, and Ankle (ZERO cracks, ZERO tearing!)
     - True 50/50 human arm proportions (28.5cm upper arm + 26.5cm forearm!)
     - Zero-bleed analytical Rigify weights + Dual Quaternion `use_deform_preserve_volume = True`!
  2. High-Detail Sculpted TRELLIS.2 Hero Heads:
     - Detective Dale: Modular bare face + slicked hair + hollow-mouth beard
     - Mr. Crow: 3-axis leveled raven head with detailed feathers & beak
  3. Separated 3-Phalanx 5-Finger Articulated Hands (`build_articulated_hands.py`, 30 finger bones)
  4. Official Blender 5.3 Rigify (`basic_human` 222+ IK/FK Controls + Twist + `DEF-jaw` + 5 Shape Keys)
"""

import argparse
import json
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector, Matrix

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
from build_quad_suit_body import build_quad_suit_body
from build_articulated_hands import build_and_attach_5finger_hands
from rigify_assemble_characters import (
    import_clean_glb,
    decimate_to,
    apply_xform,
    normalize_to_height,
    clamp_matte_materials,
    orient_part_front_by_opening,
    apply_seamless_neck_collar_blend,
    create_rigify_collision_free_animation,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--character", choices=["dale_modular", "mr_crow"], required=True)
    p.add_argument("--raw-dir", required=True)
    p.add_argument("--godot-out", required=True)
    p.add_argument("--blend-out", required=True)
    p.add_argument("--render-dir", required=True)
    p.add_argument("--config", required=True)
    return p.parse_args(argv)


def attach_dale_trellis_head(raw_dir: str, neck_z: float):
    """Imports & aligns Dale's modular TRELLIS.2 BareFace + Hair + Beard directly onto the quad suit collar!"""
    collar_cx, collar_cy = 0.0, 0.005

    # 1. Bare bald clean-shaven head (`dale_part_face_nano_raw.glb`) bisected cleanly at neck base
    face = import_clean_glb(os.path.join(raw_dir, "dale_part_face_nano_raw.glb"), "Dale_BareFace")
    f_min0, f_max0 = normalize_to_height(face, 0.34)
    face_cut_z = f_min0.z + (f_max0.z - f_min0.z) * 0.17
    bpy.ops.object.select_all(action="DESELECT")
    face.select_set(True)
    bpy.context.view_layer.objects.active = face
    bpy.ops.object.mode_set(mode="EDIT")
    bm_f = bmesh.from_edit_mesh(face.data)
    bmesh.ops.bisect_plane(
        bm_f,
        geom=list(bm_f.verts) + list(bm_f.edges) + list(bm_f.faces),
        dist=0.0005,
        plane_co=Vector((0.0, 0.0, face_cut_z)),
        plane_no=Vector((0.0, 0.0, -1.0)),
        use_snap_center=False,
        clear_outer=True,
        clear_inner=False,
    )
    bmesh.update_edit_mesh(face.data)
    bpy.ops.object.mode_set(mode="OBJECT")

    decimate_to(face, 5500)
    f_min, f_max = normalize_to_height(face, 0.300)
    fv = [face.matrix_world @ v.co for v in face.data.vertices]
    neck_plug = [v for v in fv if v.z <= f_min.z + (f_max.z - f_min.z) * 0.16]
    np_cx = sum(v.x for v in neck_plug) / max(1, len(neck_plug))
    np_cy = sum(v.y for v in neck_plug) / max(1, len(neck_plug))
    # Tuck bare neck 1.8cm neatly inside the sculpted folded off-white dress-shirt collar!
    face.location = Vector((collar_cx - np_cx, collar_cy - np_cy - 0.006, neck_z - 0.018))
    apply_xform(face)

    f_min, f_max = compute_bounds([face])
    fh = f_max.z - f_min.z
    fw = f_max.x - f_min.x
    fd = f_max.y - f_min.y
    fcx = 0.5 * (f_min.x + f_max.x)
    fv_w = [face.matrix_world @ v.co for v in face.data.vertices]
    skull_pts = [v for v in fv_w if v.z >= f_min.z + fh * 0.65]
    skull_w = (max(v.x for v in skull_pts) - min(v.x for v in skull_pts)) if skull_pts else fw * 0.86
    skull_d = (max(v.y for v in skull_pts) - min(v.y for v in skull_pts)) if skull_pts else fd * 0.90
    skull_max_y = max((v.y for v in skull_pts), default=f_max.y)
    skull_top_z = f_max.z

    # 2. Isolated slicked hair (`dale_part_hair_nano_raw.glb`)
    hair = import_clean_glb(os.path.join(raw_dir, "dale_part_hair_nano_raw.glb"), "Dale_Hair")
    decimate_to(hair, 2800)
    hair.rotation_euler.z += math.radians(178.0)
    apply_xform(hair)
    hair.rotation_euler.x += math.radians(18.0)
    apply_xform(hair)
    h_mn, h_mx = compute_bounds([hair])
    sx_h = (skull_w * 1.15) / max(h_mx.x - h_mn.x, 1e-5)
    sy_h = (skull_d * (1.15 * 1.06)) / max(h_mx.y - h_mn.y, 1e-5)
    sz_h = sx_h * 0.96
    hair.scale = (sx_h, sy_h, sz_h)
    apply_xform(hair)
    h_mn, h_mx = compute_bounds([hair])
    hair.location = Vector((
        fcx - 0.5 * (h_mn.x + h_mx.x),
        (skull_max_y + 0.022) - h_mx.y,
        (skull_top_z + 0.024) - h_mx.z,
    ))
    apply_xform(hair)

    # 3. Isolated hollow-mouth beard (`dale_part_beard_nano_raw.glb`)
    beard = import_clean_glb(os.path.join(raw_dir, "dale_part_beard_nano_raw.glb"), "Dale_Beard")
    decimate_to(beard, 2400)
    orient_part_front_by_opening(beard, expected_front_is_hollow=False)
    jaw_pts = [v for v in fv_w if f_min.z + fh * 0.22 <= v.z <= f_min.z + fh * 0.52]
    jaw_w = (max(v.x for v in jaw_pts) - min(v.x for v in jaw_pts)) if jaw_pts else skull_w * 0.92
    chin_front_y = min((v.y for v in jaw_pts), default=f_min.y)
    chin_bot_z = min((v.z for v in jaw_pts), default=f_min.z + fh * 0.24)
    bd_mn, bd_mx = compute_bounds([beard])
    beard_sf = (jaw_w * 1.03) / max(bd_mx.x - bd_mn.x, 1e-5)
    beard.scale = (beard_sf, beard_sf, beard_sf)
    apply_xform(beard)
    bd_mn, bd_mx = compute_bounds([beard])
    beard.location = Vector((
        fcx - 0.5 * (bd_mn.x + bd_mx.x),
        (chin_front_y + 0.006) - bd_mn.y,
        (chin_bot_z - 0.014) - bd_mn.z,
    ))
    apply_xform(beard)

    clamp_matte_materials([face, hair, beard])
    for dark_obj in (hair, beard):
        for slot in dark_obj.material_slots:
            mat = slot.material
            if mat and mat.node_tree:
                for n in mat.node_tree.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        if not n.inputs["Roughness"].is_linked:
                            n.inputs["Roughness"].default_value = 0.92
                        if "Specular IOR Level" in n.inputs:
                            n.inputs["Specular IOR Level"].default_value = 0.08
    return [face, hair, beard]


def attach_crow_trellis_head(raw_dir: str, neck_z: float):
    """Imports & 3-axis levels Mr. Crow's TRELLIS.2 raven head cleanly onto the Victorian bow-tie collar!"""
    collar_cx, collar_cy = 0.0, 0.004
    head = import_clean_glb(os.path.join(raw_dir, "mr_crow_part_head_nano_raw.glb"), "MrCrow_Head")
    decimate_to(head, 6500)

    hv = [head.matrix_world @ v.co for v in head.data.vertices]
    h_min_z, h_max_z = min(v.z for v in hv), max(v.z for v in hv)
    upper = [v for v in hv if v.z >= h_min_z + (h_max_z - h_min_z) * 0.35]
    ux = sum(v.x for v in upper) / len(upper)
    uy = sum(v.y for v in upper) / len(upper)
    tip = max(upper, key=lambda v: (v.x - ux) ** 2 + (v.y - uy) ** 2)
    cur_yaw = math.atan2(tip.y - uy, tip.x - ux)
    head.rotation_euler.z += (-math.pi / 2.0) - cur_yaw
    apply_xform(head)

    h_mn, h_mx = normalize_to_height(head, 0.365)
    hv2 = [head.matrix_world @ v.co for v in head.data.vertices]
    neck_ring = [v for v in hv2 if v.z <= h_mn.z + (h_mx.z - h_mn.z) * 0.22]
    nr_cx = sum(v.x for v in neck_ring) / max(1, len(neck_ring))
    nr_cy = sum(v.y for v in neck_ring) / max(1, len(neck_ring))
    # Drape raven neck feathers neatly right over the top of Mr. Crow's white Victorian bow-tie collar!
    head.location = Vector((
        collar_cx - nr_cx,
        collar_cy - nr_cy - 0.012,
        neck_z - 0.045,
    ))
    apply_xform(head)
    clamp_matte_materials([head])
    return [head]


def build_rigify_from_canonical_lm(body_lm: dict, head_objs: list, species="human"):
    """
    Enables Official Blender 5.3 Rigify (`basic_human`), snaps EVERY metarig bone
    precisely to our canonical 50/50 pure-quad suit landmarks (28.5cm upper arm +
    26.5cm forearm, exact knees, hips, ankles, neck, head!), runs `rigify_generate()`,
    and adds `DEF-jaw` + `DEF-eye.L/R`!
    """
    bpy.ops.preferences.addon_enable(module="rigify")

    h_mn, h_mx = compute_bounds(head_objs)
    cx = body_lm["cx"]
    cy = body_lm["cy"]
    min_z = body_lm["min_z"]
    max_z = h_mx.z
    neck_z = body_lm["neck_z"]
    head_h = max(max_z - neck_z, 0.22)
    head_min_y = h_mn.y
    head_max_y = h_mx.y

    hip_z = body_lm["hip_z"]
    knee_z = body_lm["knee_z"]
    ankle_z = body_lm["ankle_z"]
    leg_x = body_lm["leg_x"]
    toe_y = body_lm["toe_y"]
    heel_y = body_lm["heel_y"]
    arms = body_lm["arms"]

    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.armature_basic_human_metarig_add()
    meta = bpy.context.active_object
    meta.name = "Paradox_MetaRig"
    bpy.ops.object.mode_set(mode="EDIT")
    eb = meta.data.edit_bones

    def setb(name, head, tail, roll=None):
        if name not in eb:
            return
        b = eb[name]
        b.head = Vector(head)
        b.tail = Vector(tail)
        if roll is not None:
            b.roll = roll

    # Spine chain matched 1:1 with `_spine_weights_for_z` in `build_quad_suit_body.py`!
    sp_z = [
        0.855,  # spine head (pelvis)
        1.010,  # spine.001 (lower belly)
        1.165,  # spine.002 (mid ribcage)
        1.320,  # spine.003 (upper chest)
        neck_z, # spine.004 (lower neck)
        neck_z + head_h * 0.26,  # spine.005 (upper neck)
        neck_z + head_h * 0.44,  # spine.006 (head)
        max_z,
    ]
    for idx, bn in enumerate(["spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006"]):
        setb(bn, (cx, cy, sp_z[idx]), (cx, cy, sp_z[idx + 1]), roll=0.0)

    if "pelvis.L" in eb:
        setb("pelvis.L", (cx, cy, sp_z[0]), (cx + leg_x * 1.15, cy - 0.03, sp_z[0] + 0.05))
    if "pelvis.R" in eb:
        setb("pelvis.R", (cx, cy, sp_z[0]), (cx - leg_x * 1.15, cy - 0.03, sp_z[0] + 0.05))

    # Legs (exact knee forward-pole bias -0.012m!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        lx = cx + sx * leg_x
        setb(f"thigh.{side}", (lx, cy, hip_z), (lx, cy - 0.012, knee_z), roll=0.0)
        setb(f"shin.{side}", (lx, cy - 0.012, knee_z), (lx, cy, ankle_z), roll=0.0)
        setb(f"foot.{side}", (lx, cy, ankle_z), (lx, toe_y * 0.72, min_z + 0.025), roll=0.0)
        setb(f"toe.{side}", (lx, toe_y * 0.72, min_z + 0.025), (lx, toe_y, min_z + 0.015), roll=0.0)
        if f"heel.02.{side}" in eb:
            setb(f"heel.02.{side}", (lx - 0.035 * sx, heel_y, min_z + 0.004), (lx + 0.035 * sx, heel_y, min_z + 0.004))

    # Arms (TRUE 50/50 HUMAN ANATOMY: 28.5cm Upper Arm + 26.5cm Forearm!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        p_cl, p_sh, p_el, p_wr, p_ht = arms[side]
        setb(f"shoulder.{side}", p_cl, p_sh)
        setb(f"upper_arm.{side}", p_sh, p_el)
        setb(f"forearm.{side}", p_el, p_wr)
        setb(f"hand.{side}", p_wr, p_ht)
        for bn in (f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"):
            if bn in eb:
                eb[bn].align_roll(Vector((0.0, 0.0, 1.0)))

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.pose.rigify_generate()

    rig = bpy.context.active_object
    if not rig or rig.type != "ARMATURE" or rig == meta:
        rig = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE" and o != meta), None)
    bpy.data.objects.remove(meta, do_unlink=True)

    # Add DEF-jaw + DEF-eye.L/R parented cleanly to DEF-spine.006 (Head)!
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb_r = rig.data.edit_bones
    b_head_def = eb_r["DEF-spine.006"]

    if species == "crow":
        # Measure Crow beak seam strictly from MrCrow_Head's actual vertical span (h_mn.z..h_mx.z)!
        ch = max(h_mx.z - h_mn.z, 0.24)
        jaw_root = Vector((cx, head_min_y + (head_max_y - head_min_y) * 0.45, h_mn.z + ch * 0.56))
        jaw_tip  = Vector((cx, head_min_y + 0.005, h_mn.z + ch * 0.52))
        eye_z = h_mn.z + ch * 0.68
        eye_x_off = ch * 0.14
        eye_y = head_min_y + (head_max_y - head_min_y) * 0.40
    else:
        jaw_root = Vector((cx, cy - 0.015, neck_z + head_h * 0.42))
        jaw_tip  = Vector((cx, head_min_y + 0.006, neck_z + head_h * 0.25))
        eye_z = neck_z + head_h * 0.62
        eye_x_off = head_h * 0.13
        eye_y = head_min_y + (head_max_y - head_min_y) * 0.24

    b_jaw = eb_r.new("DEF-jaw")
    b_jaw.head, b_jaw.tail = jaw_root, jaw_tip
    b_jaw.parent, b_jaw.use_connect, b_jaw.use_deform = b_head_def, False, True
    b_jaw.align_roll(Vector((0.0, 0.0, 1.0)))

    for side, sx in (("L", 1.0), ("R", -1.0)):
        be = eb_r.new(f"DEF-eye.{side}")
        be.head = Vector((cx + sx * eye_x_off, eye_y, eye_z))
        be.tail = Vector((cx + sx * eye_x_off, eye_y - 0.035, eye_z))
        be.parent, be.use_connect, be.use_deform = b_head_def, False, False

    bpy.ops.object.mode_set(mode="OBJECT")

    lm = {
        "cx": cx, "cy": cy, "min_z": min_z, "max_z": max_z, "h": max_z - min_z,
        "neck_z": neck_z, "head_h": head_h, "head_min_y": head_min_y, "head_max_y": head_max_y,
        "jaw_root": jaw_root, "jaw_tip": jaw_tip,
        "eye_z": eye_z, "eye_x_off": eye_x_off, "eye_y": eye_y,
        "arms": arms,
    }
    return rig, lm


def skin_heads_and_finalize(body_obj, head_objs, rig, lm, species="human"):
    """
    1. Analytically skins TRELLIS.2 head parts (Head / Neck / Jaw — ZERO Bone Heat!)
    2. Builds & attaches separated 30-bone 5-finger hands coaxially inside our quad sleeves!
    3. Joins Body + Head Parts + Hands into ONE clean mesh & binds to Rigify with
       `use_deform_preserve_volume = True` (Dual Quaternion volume preservation!).
    4. Applies smooth 4-bone neck/collar feather/skin blend + 5 Facial Shape Keys!
    """
    jr, jt = lm["jaw_root"], lm["jaw_tip"]
    neck_z, head_h, cx = lm["neck_z"], lm["head_h"], lm["cx"]
    mouth_z = neck_z + head_h * 0.245
    jaw_total = 0

    for part in head_objs:
        part.vertex_groups.clear()
        vg_head = part.vertex_groups.new(name="DEF-spine.006")
        vg_neck = part.vertex_groups.new(name="DEF-spine.005")
        vg_jaw  = part.vertex_groups.new(name="DEF-jaw")
        mw = part.matrix_world
        is_hair = "Hair" in part.name
        is_beard = "Beard" in part.name

        for v in part.data.vertices:
            p = mw @ v.co
            if species == "crow":
                # Crow beak lower-jaw surgical skinning + head/neck blend!
                jw = 0.0
                if p.y <= jr.y - 0.015 and p.z > neck_z + head_h * 0.22:
                    t = max(0.0, min(1.0, (jr.y - p.y) / max(jr.y - jt.y, 0.02)))
                    seam_z = jr.z + (jt.z - jr.z) * t + 0.004
                    dz = seam_z - p.z
                    if dz > -0.004:
                        jw = max(0.0, min(1.0, (dz + 0.004) / 0.020)) * min(1.0, t * 2.2)
                if jw > 0.02:
                    vg_jaw.add([v.index], jw, "REPLACE")
                    vg_head.add([v.index], 1.0 - jw, "REPLACE")
                    jaw_total += 1
                else:
                    vg_head.add([v.index], 1.0, "REPLACE")
            elif is_hair:
                vg_head.add([v.index], 1.0, "REPLACE")
            elif is_beard:
                if p.z < mouth_z and p.y < jr.y + 0.015:
                    fz = max(0.0, min(1.0, (mouth_z - p.z) / 0.025))
                    fy = max(0.0, min(1.0, (jr.y + 0.012 - p.y) / 0.040))
                    jw = fz * fy
                    vg_jaw.add([v.index], jw, "REPLACE")
                    vg_head.add([v.index], 1.0 - jw, "REPLACE")
                    if jw > 0.05:
                        jaw_total += 1
                else:
                    vg_head.add([v.index], 1.0, "REPLACE")
            else:
                if p.z < neck_z + 0.035:
                    nw = max(0.0, min(1.0, (neck_z + 0.035 - p.z) / 0.045))
                    vg_neck.add([v.index], nw, "REPLACE")
                    vg_head.add([v.index], 1.0 - nw, "REPLACE")
                elif p.z < mouth_z and p.y < jr.y + 0.008:
                    fz = max(0.0, min(1.0, (mouth_z - p.z) / 0.024))
                    fy = max(0.0, min(1.0, (jr.y + 0.006 - p.y) / 0.038))
                    fx = max(0.0, 1.0 - abs(p.x - cx) / max(head_h * 0.34, 0.05))
                    jw = fz * fy * (0.45 + 0.55 * fx)
                    vg_jaw.add([v.index], jw, "REPLACE")
                    vg_head.add([v.index], 1.0 - jw, "REPLACE")
                    if jw > 0.05:
                        jaw_total += 1
                else:
                    vg_head.add([v.index], 1.0, "REPLACE")

    # Build separated 30-bone 5-finger hands fitted coaxially into our exact 43mm quad sleeve cuffs!
    sleeve_fit = {}
    for side in ("L", "R"):
        b_h = rig.data.bones[f"DEF-hand.{side}"]
        p_wr = b_h.head_local.copy()
        d_hand = (b_h.tail_local - b_h.head_local).normalized()
        sleeve_fit[side] = (p_wr - d_hand * 0.022, 0.043, p_wr, d_hand)

    hand_objs, _ = build_and_attach_5finger_hands(rig, lm, species=species, sleeve_fit=sleeve_fit)

    # Join Body + Head Parts + Hands into ONE clean mesh!
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    for ho in head_objs:
        ho.select_set(True)
    for ha in hand_objs:
        ha.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    # Bind to Official Rigify Armature with Dual Quaternion Volume Preservation (`use_deform_preserve_volume = True`)!
    body_obj.parent = rig
    mod = body_obj.modifiers.new("RigifyArmature", "ARMATURE")
    mod.object = rig
    mod.use_vertex_groups = True
    mod.use_deform_preserve_volume = True  # CRITICAL: Eliminates elbow/knee volume crush!

    # Smooth 4-bone neck/nape/collar anchor!
    apply_seamless_neck_collar_blend(body_obj, lm, species=species)

    # Add 5 Facial Shape Keys (jaw_open, blink_L, blink_R, brow_furrow, brow_raise)!
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    body_obj.shape_key_add(name="Basis", from_mix=False)
    mw = body_obj.matrix_world
    inv_mw = mw.inverted()
    base_co = [mw @ v.co for v in body_obj.data.vertices]
    vg_jaw = body_obj.vertex_groups.get("DEF-jaw")

    sk_jaw = body_obj.shape_key_add(name="jaw_open", from_mix=False)
    rot_j = Matrix.Rotation(math.radians(20.0 if species == "crow" else 11.0), 4, "X")
    for i, p in enumerate(base_co):
        try:
            jw = vg_jaw.weight(i)
        except RuntimeError:
            jw = 0.0
        if jw > 0.01:
            sk_jaw.data[i].co = inv_mw @ p.lerp(jr + (rot_j @ (p - jr)), jw)

    eye_rad = head_h * (0.14 if species == "crow" else 0.12)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sk_b = body_obj.shape_key_add(name=f"blink_{side}", from_mix=False)
        ec = Vector((cx + sx * lm["eye_x_off"], lm["eye_y"], lm["eye_z"]))
        for i, p in enumerate(base_co):
            d = (p - ec).length
            if d < eye_rad:
                f = math.cos((d / eye_rad) * (math.pi * 0.5)) ** 2
                sk_b.data[i].co = inv_mw @ Vector((p.x, p.y, p.z + (ec.z - p.z) * 0.72 * f))

    sk_fur = body_obj.shape_key_add(name="brow_furrow", from_mix=False)
    sk_rai = body_obj.shape_key_add(name="brow_raise", from_mix=False)
    brow_z = lm["eye_z"] + head_h * 0.11
    brow_rad = head_h * 0.16
    for i, p in enumerate(base_co):
        if p.z < lm["eye_z"] or p.y > lm["head_min_y"] + head_h * 0.55:
            continue
        dx = abs(p.x - cx)
        dist = math.sqrt((dx * 0.7) ** 2 + (p.z - brow_z) ** 2)
        if dist < brow_rad:
            f = math.cos((dist / brow_rad) * (math.pi * 0.5)) ** 2
            inw = -math.copysign(0.007 * f, p.x - cx) if dx > 0.004 else 0.0
            sk_fur.data[i].co = inv_mw @ Vector((p.x + inw, p.y - 0.003 * f, p.z - 0.010 * f))
            sk_rai.data[i].co = inv_mw @ Vector((p.x, p.y, p.z + 0.012 * f))

    body_obj.active_shape_key_index = 0
    print(f"[RIGIFY-v7] Finalized {body_obj.name} ({count_triangles([body_obj])} tris, {jaw_total} jaw verts, PreserveVolume=ON, 30 finger bones, 5 Shape Keys!)", flush=True)
    return body_obj


def render_v7_still_proof(char_obj, rig, config, render_dir: str, asset_id: str):
    os.makedirs(render_dir, exist_ok=True)
    scene = bpy.context.scene
    configure_cycles_optix_agx(config)
    scene.cycles.samples = 16
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"

    scene.frame_set(44)
    bpy.context.view_layer.update()
    mn, mx = compute_bounds([char_obj])
    pivot, cam = setup_rusty_lake_studio(mn, mx)
    cam.parent = None
    cam.constraints.clear()
    h = mx.z - mn.z
    center = (mn + mx) * 0.5
    cam.location = Vector((center.x + h * 0.46, center.y - h * 2.15, mn.z + h * 0.56))
    cam.rotation_euler = (Vector((center.x, center.y, mn.z + h * 0.52)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_png = os.path.abspath(os.path.join(render_dir, f"{asset_id}_rigify_v7_proof.png"))
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    return out_png


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"

    species = "human" if args.character == "dale_modular" else "crow"
    asset_id = "dale_vandermeer_full" if species == "human" else "mr_crow_figure"

    # 1. Build clean watertight pure-quad suit body (50/50 arms, dense joint loops, zero-bleed weights!)
    body_obj, body_lm = build_quad_suit_body(species=species, name=f"{asset_id}_QuadBody")

    # 2. Attach our high-detail sculpted TRELLIS.2 hero head(s) cleanly onto the collar!
    if species == "human":
        head_objs = attach_dale_trellis_head(args.raw_dir, body_lm["neck_z"])
    else:
        head_objs = attach_crow_trellis_head(args.raw_dir, body_lm["neck_z"])

    # 3. Generate Official Blender 5.3 Rigify snapped to exact 50/50 canonical landmarks!
    rig, lm = build_rigify_from_canonical_lm(body_lm, head_objs, species=species)
    rig.name = f"{asset_id}_Rigify"

    # 4. Skin head + attach 30-bone 5-finger hands + Dual Quaternion Preserve Volume + 5 Shape Keys!
    char_obj = skin_heads_and_finalize(body_obj, head_objs, rig, lm, species=species)
    char_obj.name = f"{asset_id}_Mesh"

    for img in bpy.data.images:
        if img.size[0] > 1024 or img.size[1] > 1024:
            img.scale(1024, 1024)
            img.pack()

    create_rigify_collision_free_animation(rig, char_obj, species=species)

    # Save full editable Rigify v7 .blend (used by our seated 4-angle scene!)
    os.makedirs(os.path.dirname(os.path.abspath(args.blend_out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend_out))

    # Export clean S24 FE Godot 4 .glb!
    os.makedirs(os.path.dirname(os.path.abspath(args.godot_out)), exist_ok=True)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    rig.select_set(True)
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

    proof_png = render_v7_still_proof(char_obj, rig, config, args.render_dir, asset_id)
    print("RIGIFY_V7_JSON:" + json.dumps({
        "asset_id": asset_id,
        "triangles": count_triangles([char_obj]),
        "glb_kb": round(os.path.getsize(os.path.abspath(args.godot_out)) / 1024.0, 1),
        "proof_png": proof_png,
    }), flush=True)


if __name__ == "__main__":
    main()
