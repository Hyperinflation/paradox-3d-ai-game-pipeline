"""
Blender 5.3 Stylized Rigged Characters (15-Bone Humanoid Armature):
  1. dale_vandermeer_bust  (Detective Dale Vandermeer — 1960s charcoal suit, tie, pale stylized Rusty Lake look)
  2. mr_crow_figure        (Mr. Crow — iconic surreal crow-headed gentleman in vintage dark 3-piece suit)

Both include a clean 15-bone humanoid Armature (Root -> Pelvis -> Spine -> Chest -> Neck -> Head + Arms/Legs),
real-world heights (1.80m / 1.85m), S24 FE JPEG-88 mobile GLB export, and Cycles OPTIX AgX preview + turntable.
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from proc_helpers import (
    load_pipeline_config,
    make_simple_mat,
    add_box,
    create_obj,
    finalize_export_and_render,
)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_capsule(bm, p0, p1, r0, r1, segs=14):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    mid = (v0 + v1) * 0.5
    rot = diff.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=length)
    for v in res["verts"]:
        v.co = (rot @ v.co) + mid
    for pt, rad in ((v0, r0), (v1, r1)):
        sp = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=8, radius=rad * 0.98)
        for v in sp["verts"]:
            v.co += pt


def build_humanoid_armature(name, total_h=1.80):
    s = total_h / 1.80
    arm_data = bpy.data.armatures.new(f"{name}_ArmatureData")
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones
    def add_bone(bname, head, tail, parent_name=None):
        b = eb.new(bname)
        b.head = Vector(head) * s
        b.tail = Vector(tail) * s
        if parent_name:
            b.parent = eb[parent_name]
        return b

    add_bone("Root", (0, 0, 0.0), (0, 0, 0.15))
    add_bone("Pelvis", (0, 0, 0.92), (0, 0, 1.06), "Root")
    add_bone("Spine", (0, 0, 1.06), (0, 0, 1.38), "Pelvis")
    add_bone("Neck", (0, 0, 1.38), (0, 0, 1.50), "Spine")
    add_bone("Head", (0, 0, 1.50), (0, 0, 1.78), "Neck")

    for side, sx in (("L", -1.0), ("R", 1.0)):
        add_bone(f"Shoulder_{side}", (sx * 0.06, 0, 1.36), (sx * 0.20, 0, 1.36), "Spine")
        add_bone(f"UpperArm_{side}", (sx * 0.20, 0, 1.36), (sx * 0.34, 0, 1.12), f"Shoulder_{side}")
        add_bone(f"ForeArm_{side}", (sx * 0.34, 0, 1.12), (sx * 0.44, 0, 0.88), f"UpperArm_{side}")
        add_bone(f"Thigh_{side}", (sx * 0.10, 0, 0.92), (sx * 0.12, 0, 0.48), "Pelvis")
        add_bone(f"Shin_{side}", (sx * 0.12, 0, 0.48), (sx * 0.12, 0, 0.06), f"Thigh_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def build_suited_body(prefix, scale, suit_mat, shirt_mat, tie_mat, skin_or_feather_mat, shoe_mat):
    s = scale
    meshes = []

    # Suit torso, lapels, sleeves, trousers
    bm_s = bmesh.new()
    # Pelvis & waist jacket taper
    add_capsule(bm_s, (0, 0, 0.94 * s), (0, 0, 1.36 * s), 0.155 * s, 0.185 * s, segs=18)
    # Tailored jacket skirt slightly flared
    c_sk = bmesh.ops.create_cone(bm_s, cap_ends=True, segments=18, radius1=0.18 * s, radius2=0.155 * s, depth=0.22 * s)
    for v in c_sk["verts"]:
        v.co.y *= 0.68
        v.co.z += 0.84 * s
    # Flatten torso slightly front-to-back for crisp silhouette
    for v in bm_s.verts:
        v.co.y *= 0.68
    # Broad 1960s shoulders & A-pose arms
    for sx in (-1.0, 1.0):
        add_capsule(bm_s, (sx * 0.19 * s, 0, 1.36 * s), (sx * 0.34 * s, 0, 1.11 * s), 0.064 * s, 0.052 * s)
        add_capsule(bm_s, (sx * 0.34 * s, 0, 1.11 * s), (sx * 0.44 * s, 0, 0.87 * s), 0.050 * s, 0.042 * s)
        # Straight pressed suit trousers
        add_capsule(bm_s, (sx * 0.105 * s, 0, 0.90 * s), (sx * 0.12 * s, 0, 0.48 * s), 0.076 * s, 0.060 * s)
        add_capsule(bm_s, (sx * 0.12 * s, 0, 0.48 * s), (sx * 0.12 * s, 0, 0.09 * s), 0.058 * s, 0.046 * s)
    meshes.append(create_obj(f"{prefix}_Suit", bm_s, suit_mat, bevel_w=0.0, smooth=True))

    # Crisp white collared shirt V-front
    bm_sh = bmesh.new()
    add_box(bm_sh, (0, -0.115 * s, 1.32 * s), (0.11 * s, 0.03 * s, 0.18 * s))
    add_capsule(bm_sh, (0, 0, 1.39 * s), (0, 0, 1.47 * s), 0.068 * s, 0.062 * s)
    meshes.append(create_obj(f"{prefix}_Shirt", bm_sh, shirt_mat, bevel_w=0.002, smooth=True))

    # Thin 1960s black tie
    bm_t = bmesh.new()
    add_box(bm_t, (0, -0.132 * s, 1.38 * s), (0.026 * s, 0.014 * s, 0.026 * s))  # Knot
    add_box(bm_t, (0, -0.131 * s, 1.24 * s), (0.030 * s, 0.008 * s, 0.25 * s))   # Blade
    meshes.append(create_obj(f"{prefix}_Tie", bm_t, tie_mat, bevel_w=0.002))

    # Hands + Neck
    bm_h = bmesh.new()
    add_capsule(bm_h, (0, 0, 1.44 * s), (0, 0, 1.54 * s), 0.055 * s, 0.052 * s)
    for sx in (-1.0, 1.0):
        add_capsule(bm_h, (sx * 0.44 * s, 0, 0.87 * s), (sx * 0.48 * s, 0, 0.77 * s), 0.036 * s, 0.026 * s)
    meshes.append(create_obj(f"{prefix}_HandsNeck", bm_h, skin_or_feather_mat, bevel_w=0.0, smooth=True))

    # Vintage dress shoes
    bm_f = bmesh.new()
    for sx in (-1.0, 1.0):
        add_box(bm_f, (sx * 0.12 * s, -0.045 * s, 0.042 * s), (0.088 * s, 0.22 * s, 0.082 * s))
    meshes.append(create_obj(f"{prefix}_Shoes", bm_f, shoe_mat, bevel_w=0.010, smooth=True))

    return meshes


def bind_meshes_to_armature(meshes, arm_obj):
    # Join body parts cleanly preserving material slots, then bind with automatic weights
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    char_mesh = bpy.context.view_layer.objects.active
    char_mesh.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except Exception:
        bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")
    return char_mesh


def build_dale_vandermeer():
    scale = 1.0  # 1.80m
    suit = make_simple_mat("Dale_CharcoalSuit", (0.13, 0.14, 0.15), roughness=0.84)
    shirt = make_simple_mat("Dale_WhiteShirt", (0.82, 0.80, 0.75), roughness=0.82)
    tie = make_simple_mat("Dale_BlackTie", (0.05, 0.05, 0.06), roughness=0.72)
    skin = make_simple_mat("Dale_PaleSkin", (0.76, 0.65, 0.56), roughness=0.80)
    hair = make_simple_mat("Dale_DarkHair", (0.09, 0.07, 0.06), roughness=0.86)
    eyes = make_simple_mat("Dale_Eyes", (0.06, 0.07, 0.08), roughness=0.25)
    shoes = make_simple_mat("Dale_Shoes", (0.07, 0.06, 0.06), roughness=0.45)

    meshes = build_suited_body("Dale", scale, suit, shirt, tie, skin, shoes)

    # Stylized melancholic Rusty Lake head + parted 1960s detective hair + subtle brow/eyes
    bm_hd = bmesh.new()
    sp = bmesh.ops.create_uvsphere(bm_hd, u_segments=24, v_segments=16, radius=0.112)
    for v in sp["verts"]:
        v.co.x *= 0.82
        v.co.y *= 0.92
        v.co.z = v.co.z * 1.18 + 1.63
    # Nose bridge
    add_box(bm_hd, (0, -0.102, 1.62), (0.018, 0.032, 0.044))
    meshes.append(create_obj("Dale_Head", bm_hd, skin, bevel_w=0.0, smooth=True))

    bm_hr = bmesh.new()
    sp2 = bmesh.ops.create_uvsphere(bm_hr, u_segments=22, v_segments=14, radius=0.118)
    for v in sp2["verts"]:
        if v.co.z < -0.02 and v.co.y < 0.02:
            v.co.z = -0.02
        v.co.x *= 0.85
        v.co.y = v.co.y * 0.96 + 0.012
        v.co.z = v.co.z * 1.12 + 1.66
    meshes.append(create_obj("Dale_Hair", bm_hr, hair, bevel_w=0.0, smooth=True))

    bm_ey = bmesh.new()
    for ex in (-0.034, 0.034):
        e = bmesh.ops.create_uvsphere(bm_ey, u_segments=12, v_segments=8, radius=0.011)
        for v in e["verts"]:
            v.co += Vector((ex, -0.094, 1.64))
    meshes.append(create_obj("Dale_Eyes", bm_ey, eyes, bevel_w=0.0, smooth=True))

    arm = build_humanoid_armature("Dale_Rig", total_h=1.80)
    mesh = bind_meshes_to_armature(meshes, arm)
    mesh.name = "Dale_Vandermeer_Mesh"


def build_mr_crow():
    scale = 1.85 / 1.80
    suit = make_simple_mat("Crow_DarkSuit", (0.09, 0.10, 0.11), roughness=0.84)
    shirt = make_simple_mat("Crow_Shirt", (0.80, 0.78, 0.72), roughness=0.82)
    tie = make_simple_mat("Crow_Tie", (0.36, 0.09, 0.09), roughness=0.74)  # Deep burgundy-black tie
    feathers = make_simple_mat("Crow_BlackFeathers", (0.045, 0.048, 0.055), roughness=0.78)
    beak_m = make_simple_mat("Crow_Beak", (0.11, 0.11, 0.12), metallic=0.18, roughness=0.45)
    eyes_m = make_simple_mat("Crow_GlowingEyes", (0.94, 0.94, 0.88), roughness=0.2, emission_srgb=(0.95, 0.95, 0.86), emission_strength=2.2)
    shoes = make_simple_mat("Crow_Shoes", (0.05, 0.05, 0.055), roughness=0.42)

    meshes = build_suited_body("MrCrow", scale, suit, shirt, tie, feathers, shoes)

    # Iconic surreal Black Crow Head + sharp tapered beak + pale glowing eyes!
    s = scale
    bm_ch = bmesh.new()
    sp = bmesh.ops.create_uvsphere(bm_ch, u_segments=24, v_segments=16, radius=0.115 * s)
    for v in sp["verts"]:
        v.co.x *= 0.84
        v.co.y *= 1.10
        v.co.z = v.co.z * 1.05 + 1.63 * s
    # Subtle feathered neck ruff
    rf = bmesh.ops.create_cone(bm_ch, cap_ends=True, segments=18, radius1=0.095 * s, radius2=0.068 * s, depth=0.10 * s)
    for v in rf["verts"]:
        v.co.z += 1.50 * s
    meshes.append(create_obj("MrCrow_Head", bm_ch, feathers, bevel_w=0.0, smooth=True))

    # Sharp curved crow beak pointing forward (-Y)
    bm_bk = bmesh.new()
    bk = bmesh.ops.create_cone(bm_bk, cap_ends=True, segments=16, radius1=0.042 * s, radius2=0.005 * s, depth=0.19 * s)
    for v in bk["verts"]:
        # Point along -Y with slight downward hook at tip
        ny = -v.co.z - 0.175 * s
        nz = v.co.y * 0.88 + 1.615 * s - max(0.0, (v.co.z + 0.095 * s)) * 0.12
        v.co = Vector((v.co.x * 0.72, ny, nz))
    meshes.append(create_obj("MrCrow_Beak", bm_bk, beak_m, bevel_w=0.0, smooth=True))

    # Eerie pale Rusty Lake crow eyes on sides of head
    bm_ce = bmesh.new()
    for ex in (-0.062 * s, 0.062 * s):
        e = bmesh.ops.create_uvsphere(bm_ce, u_segments=12, v_segments=8, radius=0.015 * s)
        for v in e["verts"]:
            v.co += Vector((ex, -0.072 * s, 1.655 * s))
    meshes.append(create_obj("MrCrow_Eyes", bm_ce, eyes_m, bevel_w=0.0, smooth=True))

    arm = build_humanoid_armature("MrCrow_Rig", total_h=1.85)
    mesh = bind_meshes_to_armature(meshes, arm)
    mesh.name = "Mr_Crow_Mesh"


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    p.add_argument("--godot-dir", required=True)
    p.add_argument("--renders-dir", required=True)
    args = p.parse_args(argv)

    config = load_pipeline_config(args.config)
    for aid, fn in (("dale_vandermeer_bust", build_dale_vandermeer), ("mr_crow_figure", build_mr_crow)):
        reset_scene()
        fn()
        finalize_export_and_render(
            asset_id=aid,
            config=config,
            godot_out=os.path.join(args.godot_dir, f"{aid}.glb"),
            render_dir=os.path.join(args.renders_dir, aid),
            lens_mm=45.0,
        )


if __name__ == "__main__":
    main()
