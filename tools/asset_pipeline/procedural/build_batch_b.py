"""
Blender 5.3 Batch Procedural Builder B (11 Models):
  1. lake_painting_hinged (Ornate hinged frame + PIL 'The Lake' oil painting covering safe)
  2. wall_safe            (Heavy steel recessed safe + rotating PIL dial + hinged vault door)
  3. curtained_window     (Mullioned dark wood window + BLENDED glass + draped velvet curtains)
  4. wooden_bookcase      (4-shelf walnut bookcase + 5 separate interactive PIL puzzle books)
  5. antique_globe        (Turned stand + brass meridian + PIL sepia map + openable top hemisphere)
  6. specimen_jars        (3-piece Rusty Lake glass jars + cork stoppers + eerie specimens inside)
  7. matchbox_rusty_lake  (PIL Rusty Lake crow sleeve + sliding inner tray + red-tip matches)
  8. typewriter_ribbon    (Dual vintage steel spools + black-red inked ribbon)
  9. audio_tape_paradox   (Retro cassette + BLENDED window + reels + PIL PARADOX TAPE I label)
 10. pencil_and_clue_note (Hexagonal vintage pencil + aged PIL clue paper note)
 11. memory_cubes         (Iconic Rusty Lake Black Cube & White Cube with subtle inner frames)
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
    make_wood_mat,
    make_glass_mat,
    make_image_mat,
    add_box,
    create_obj,
    apply_front_planar_uv,
    apply_top_planar_uv,
    finalize_export_and_render,
)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_lake_painting_hinged(tex_dir):
    root = bpy.data.objects.new("LakePainting_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("Painting_FrameWood", (0.20, 0.11, 0.06), (0.09, 0.05, 0.025), roughness=0.70)
    gold = make_simple_mat("Painting_Gold", (0.72, 0.56, 0.24), metallic=0.85, roughness=0.35)
    art_mat = make_image_mat("Painting_ArtMat", os.path.join(tex_dir, "lake_painting.png"), roughness=0.78)

    # Hinged on left edge so painting swings open to reveal wall safe!
    piv = bpy.data.objects.new("Painting_Pivot", None)
    bpy.context.scene.collection.objects.link(piv)
    piv.location = (-0.42, 0, 0)
    piv.parent = root

    W, H, fw = 0.84, 0.72, 0.055
    bm = bmesh.new()
    add_box(bm, (W * 0.5, 0, H * 0.5 - fw * 0.5), (W, 0.045, fw))
    add_box(bm, (W * 0.5, 0, -H * 0.5 + fw * 0.5), (W, 0.045, fw))
    add_box(bm, (fw * 0.5, 0, 0), (fw, 0.045, H - fw * 2))
    add_box(bm, (W - fw * 0.5, 0, 0), (fw, 0.045, H - fw * 2))
    create_obj("Painting_Frame", bm, wood, bevel_w=0.005, parent=piv)

    bm_g = bmesh.new()
    iw, ih = W - fw * 2, H - fw * 2
    add_box(bm_g, (W * 0.5, -0.018, ih * 0.5), (iw + 0.014, 0.012, 0.014))
    add_box(bm_g, (W * 0.5, -0.018, -ih * 0.5), (iw + 0.014, 0.012, 0.014))
    add_box(bm_g, (fw, -0.018, 0), (0.014, 0.012, ih))
    add_box(bm_g, (W - fw, -0.018, 0), (0.014, 0.012, ih))
    create_obj("Painting_GoldBead", bm_g, gold, bevel_w=0.002, parent=piv)

    bm_c = bmesh.new()
    add_box(bm_c, (W * 0.5, 0.002, 0), (iw, 0.012, ih))
    canvas = create_obj("Painting_Canvas", bm_c, art_mat, bevel_w=0.0, parent=piv)
    apply_front_planar_uv(canvas, fw, W - fw, -ih * 0.5, ih * 0.5)


def build_wall_safe(tex_dir):
    root = bpy.data.objects.new("WallSafe_Root", None)
    bpy.context.scene.collection.objects.link(root)

    steel = make_simple_mat("Safe_DarkSteel", (0.14, 0.15, 0.16), metallic=0.72, roughness=0.48)
    vault_in = make_simple_mat("Safe_VaultInner", (0.08, 0.09, 0.09), metallic=0.55, roughness=0.65)
    chrome = make_simple_mat("Safe_Chrome", (0.76, 0.78, 0.78), metallic=0.92, roughness=0.22)
    dial_mat = make_image_mat("Safe_DialMat", os.path.join(tex_dir, "safe_dial.png"), roughness=0.35)

    # Recessed hollow vault body (W=0.44, H=0.42, D=0.32)
    bm = bmesh.new()
    add_box(bm, (0, 0.14, 0.195), (0.44, 0.30, 0.03))    # Top
    add_box(bm, (0, 0.14, -0.195), (0.44, 0.30, 0.03))   # Bottom
    add_box(bm, (-0.205, 0.14, 0), (0.03, 0.30, 0.42))   # Left
    add_box(bm, (0.205, 0.14, 0), (0.03, 0.30, 0.42))    # Right
    add_box(bm, (0, 0.28, 0), (0.44, 0.025, 0.42))       # Back
    add_box(bm, (0, 0.14, -0.02), (0.38, 0.26, 0.015))   # Inner shelf
    create_obj("Safe_VaultBody", bm, vault_in, bevel_w=0.004, parent=root)

    # Hinged heavy steel safe door pivoted on right edge (X=+0.19)
    dpiv = bpy.data.objects.new("Safe_Door_Pivot", None)
    bpy.context.scene.collection.objects.link(dpiv)
    dpiv.location = (0.19, -0.01, 0)
    dpiv.parent = root

    bm_d = bmesh.new()
    add_box(bm_d, (-0.19, 0, 0), (0.39, 0.038, 0.37))
    create_obj("Safe_Door", bm_d, steel, bevel_w=0.005, parent=dpiv)

    # Rotating combination dial with crisp PIL ticks
    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.058, depth=0.026, location=(-0.19, -0.03, 0.03))
    dial = bpy.context.active_object
    dial.name = "Safe_Dial"
    dial.rotation_euler = (math.radians(90.0), 0, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    dial.data.materials.append(dial_mat)
    apply_front_planar_uv(dial, -0.058, 0.058, -0.058, 0.058)
    dial.parent = dpiv

    # Chrome 3-spoke vault handle
    bm_h = bmesh.new()
    hub = bmesh.ops.create_cone(bm_h, cap_ends=True, segments=16, radius1=0.018, radius2=0.016, depth=0.04)
    for v in hub["verts"]:
        v.co = Vector((v.co.x - 0.30, v.co.z - 0.032, v.co.y - 0.05))
    for ang in (0, 120, 240):
        rad = math.radians(ang)
        add_box(bm_h, (-0.30 + math.cos(rad) * 0.032, -0.046, -0.05 + math.sin(rad) * 0.032), (0.055 if ang == 0 else 0.012, 0.010, 0.012 if ang == 0 else 0.055))
    create_obj("Safe_Handle", bm_h, chrome, bevel_w=0.002, parent=dpiv)


def build_curtained_window(_tex_dir):
    root = bpy.data.objects.new("CurtainedWindow_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("Window_DarkWood", (0.16, 0.085, 0.055), (0.075, 0.04, 0.025), roughness=0.76)
    glass = make_glass_mat("Window_GlassMat", tint_srgb=(0.55, 0.68, 0.72), alpha=0.14, roughness=0.05)
    curtain_mat = make_simple_mat("Window_VelvetCurtain", (0.16, 0.22, 0.19), roughness=0.92, spec=0.12)
    brass = make_simple_mat("Window_RodBrass", (0.68, 0.54, 0.26), metallic=0.86, roughness=0.35)

    W, H = 1.24, 1.56
    # Outer casing + muntin crossbars
    bm = bmesh.new()
    add_box(bm, (0, 0, H * 0.5), (W + 0.14, 0.10, 0.08))    # Top
    add_box(bm, (0, -0.02, -H * 0.5), (W + 0.18, 0.16, 0.06)) # Sill
    add_box(bm, (-W * 0.5, 0, 0), (0.08, 0.10, H))          # Left
    add_box(bm, (W * 0.5, 0, 0), (0.08, 0.10, H))           # Right
    add_box(bm, (0, 0, 0), (0.045, 0.06, H))                # Vertical mullion
    add_box(bm, (0, 0, 0.08), (W, 0.06, 0.045))             # Horizontal mullion
    create_obj("Window_Frame", bm, wood, bevel_w=0.004, parent=root)

    # Glass pane
    bm_g = bmesh.new()
    add_box(bm_g, (0, 0.01, 0), (W - 0.04, 0.008, H - 0.04))
    gobj = create_obj("Window_Glass", bm_g, glass, bevel_w=0.0, parent=root)
    gobj.visible_shadow = False

    # Brass curtain rod above window
    bm_r = bmesh.new()
    rod = bmesh.ops.create_cone(bm_r, cap_ends=True, segments=14, radius1=0.012, radius2=0.012, depth=W + 0.42)
    for v in rod["verts"]:
        v.co = Vector((v.co.z, v.co.x - 0.09, v.co.y + H * 0.5 + 0.09))
    create_obj("Window_CurtainRod", bm_r, brass, bevel_w=0.0, parent=root, smooth=True)

    # Pleated left & right curtains (separate objects so Godot can slide/scale open!)
    for cname, sx in (("Curtain_Left", -0.56), ("Curtain_Right", 0.56)):
        bm_c = bmesh.new()
        for fold in range(5):
            fx = (fold - 2.0) * 0.062
            fy = -0.09 + (0.022 if fold % 2 == 0 else -0.018)
            add_box(bm_c, (fx, fy, 0.02), (0.068, 0.045, H + 0.18))
        create_obj(cname, bm_c, curtain_mat, location=(sx, 0, 0), bevel_w=0.012, parent=root, smooth=True)


def build_wooden_bookcase(tex_dir):
    root = bpy.data.objects.new("Bookcase_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("Bookcase_Walnut", (0.18, 0.095, 0.06), (0.085, 0.042, 0.028), roughness=0.76)
    book_mat = make_image_mat("Bookcase_PuzzleBooks", os.path.join(tex_dir, "book_spines.png"), roughness=0.78)
    dec_mats = [
        make_simple_mat("Book_Burgundy", (0.34, 0.11, 0.10), roughness=0.82),
        make_simple_mat("Book_Sage", (0.14, 0.24, 0.20), roughness=0.82),
        make_simple_mat("Book_Ochre", (0.42, 0.30, 0.14), roughness=0.82),
        make_simple_mat("Book_Charcoal", (0.16, 0.16, 0.17), roughness=0.84),
    ]

    # Tall 4-shelf bookcase (W=1.22, D=0.38, H=2.05)
    bm = bmesh.new()
    add_box(bm, (0, 0, 2.02), (1.28, 0.42, 0.06))     # Crown top
    add_box(bm, (0, 0, 0.04), (1.24, 0.40, 0.08))     # Base plinth
    add_box(bm, (-0.59, 0, 1.03), (0.04, 0.38, 1.94)) # Left side
    add_box(bm, (0.59, 0, 1.03), (0.04, 0.38, 1.94))  # Right side
    add_box(bm, (0, 0.175, 1.03), (1.20, 0.025, 1.94))# Backboard
    shelf_zs = (0.46, 0.88, 1.30, 1.68)
    for sz in shelf_zs:
        add_box(bm, (0, 0, sz), (1.16, 0.35, 0.032))
    create_obj("Bookcase_Frame", bm, wood, bevel_w=0.004, parent=root)

    # Decorative books on lower & top shelves
    for s_idx, sz in enumerate((0.08, 0.476, 1.316, 1.696)):
        x_cur = -0.52
        for b in range(11):
            bw = 0.042 + ((b * 7 + s_idx) % 3) * 0.012
            bh = 0.24 + ((b * 5 + s_idx) % 4) * 0.025
            if x_cur + bw > 0.48:
                break
            if (s_idx == 2 and b in (4, 5, 6)):  # Leave an open space for jars/props!
                x_cur += bw + 0.06
                continue
            bm_b = bmesh.new()
            add_box(bm_b, (x_cur + bw * 0.5, -0.02, sz + bh * 0.5), (bw - 0.004, 0.22, bh))
            create_obj(f"DecorBook_{s_idx}_{b}", bm_b, dec_mats[(b + s_idx) % len(dec_mats)], bevel_w=0.002, parent=root)
            x_cur += bw + 0.006

    # 5 SEPARATE INTERACTIVE PUZZLE BOOKS on eye-level shelf (Z=0.896m) mapped to book_spines.png!
    for i in range(5):
        bw, bh = 0.062, 0.30
        bx = -0.22 + i * 0.088
        bm_pb = bmesh.new()
        add_box(bm_pb, (0, 0, bh * 0.5), (bw, 0.24, bh))
        pb = create_obj(f"Book_Puzzle_0{i+1}", bm_pb, book_mat, location=(bx, -0.03, 0.896), bevel_w=0.002, parent=root)
        # Map spine (-Y face) to exact 1/5th column of book_spines.png
        u0, u1 = i * 0.2, (i + 1) * 0.2
        mesh = pb.data
        uv = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                co = mesh.vertices[mesh.loops[li].vertex_index].co
                u = u0 + ((co.x + bw * 0.5) / bw) * (u1 - u0)
                v = co.z / bh
                uv.data[li].uv = (u, v)


def build_antique_globe(tex_dir):
    root = bpy.data.objects.new("AntiqueGlobe_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("Globe_StandWood")
    brass = make_simple_mat("Globe_Brass", (0.72, 0.56, 0.25), metallic=0.88, roughness=0.34)
    map_mat = make_image_mat("Globe_MapMat", os.path.join(tex_dir, "globe_map.png"), roughness=0.72)

    # Turned wooden pedestal stand (total height 0.42m)
    bm = bmesh.new()
    b1 = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.095, radius2=0.082, depth=0.025)
    for v in b1["verts"]:
        v.co.z += 0.0125
    b2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.024, radius2=0.018, depth=0.095)
    for v in b2["verts"]:
        v.co.z += 0.072
    create_obj("Globe_Stand", bm, wood, bevel_w=0.0, parent=root, smooth=True)

    # Brass half-meridian arc
    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=12, major_radius=0.148, minor_radius=0.008, location=(0, 0, 0.26))
    arc = bpy.context.active_object
    arc.name = "Globe_MeridianRing"
    arc.rotation_euler = (math.radians(90.0), 0, 0)
    arc.data.materials.append(brass)
    arc.parent = root

    # Tilted sphere pivot (23.5 deg axial tilt) with separate bottom + openable top cap!
    gpiv = bpy.data.objects.new("Globe_Sphere", None)
    bpy.context.scene.collection.objects.link(gpiv)
    gpiv.location = (0, 0, 0.26)
    gpiv.rotation_euler = (0, math.radians(23.5), 0)
    gpiv.parent = root

    for part_name, z_sign in (("Globe_Bottom_Bowl", -1), ("Globe_Top_Cap", 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=18, radius=0.132, location=(0, 0, 0))
        sp = bpy.context.active_object
        sp.name = part_name
        sp.data.materials.append(map_mat)
        # Keep only upper or lower hemisphere so top cap opens cleanly in Godot!
        bm_s = bmesh.new()
        bm_s.from_mesh(sp.data)
        to_del = [f for f in bm_s.faces if (f.calc_center_median().z * z_sign) < -0.001]
        bmesh.ops.delete(bm_s, geom=to_del, context="FACES")
        bm_s.to_mesh(sp.data)
        bm_s.free()
        sp.data.polygons.foreach_set("use_smooth", [True] * len(sp.data.polygons))
        sp.parent = gpiv


def build_specimen_jars(_tex_dir):
    root = bpy.data.objects.new("SpecimenJars_Root", None)
    bpy.context.scene.collection.objects.link(root)

    glass = make_glass_mat("Jar_Glass", tint_srgb=(0.68, 0.80, 0.74), alpha=0.16, roughness=0.05)
    cork = make_simple_mat("Jar_Cork", (0.48, 0.34, 0.20), roughness=0.92)
    liquid = make_glass_mat("Jar_Liquid", tint_srgb=(0.35, 0.48, 0.36), alpha=0.28, roughness=0.08)
    eye_w = make_simple_mat("Jar_EyeWhite", (0.86, 0.84, 0.78), roughness=0.45)
    dark_m = make_simple_mat("Jar_DarkSpecimen", (0.08, 0.08, 0.09), roughness=0.55)
    gold = make_simple_mat("Jar_KeyGold", (0.76, 0.60, 0.25), metallic=0.88, roughness=0.32)

    specs = [
        ("Jar_01", -0.16, 0.048, 0.17, "eye"),
        ("Jar_02", 0.00, 0.055, 0.21, "cube"),
        ("Jar_03", 0.16, 0.044, 0.15, "key"),
    ]
    for jname, jx, jr, jh, item_type in specs:
        bm_j = bmesh.new()
        c1 = bmesh.ops.create_cone(bm_j, cap_ends=True, segments=24, radius1=jr, radius2=jr, depth=jh * 0.82)
        for v in c1["verts"]:
            v.co.z += jh * 0.41
        c2 = bmesh.ops.create_cone(bm_j, cap_ends=True, segments=24, radius1=jr * 0.68, radius2=jr * 0.68, depth=jh * 0.16)
        for v in c2["verts"]:
            v.co.z += jh * 0.88
        jobj = create_obj(jname, bm_j, glass, location=(jx, 0, 0), bevel_w=0.0, parent=root, smooth=True)
        jobj.visible_shadow = False

        # Liquid volume inside
        bm_lq = bmesh.new()
        cl = bmesh.ops.create_cone(bm_lq, cap_ends=True, segments=20, radius1=jr * 0.88, radius2=jr * 0.88, depth=jh * 0.62)
        for v in cl["verts"]:
            v.co.z += jh * 0.33
        lq = create_obj(f"{jname}_Liquid", bm_lq, liquid, location=(jx, 0, 0), bevel_w=0.0, parent=root, smooth=True)
        lq.visible_shadow = False

        # Removable cork stopper
        bm_ck = bmesh.new()
        ck = bmesh.ops.create_cone(bm_ck, cap_ends=True, segments=18, radius1=jr * 0.56, radius2=jr * 0.66, depth=0.032)
        for v in ck["verts"]:
            v.co.z += jh * 0.96
        create_obj(f"{jname}_Cork", bm_ck, cork, location=(jx, 0, 0), bevel_w=0.0, parent=root, smooth=True)

        # Surreal specimen floating inside
        bm_sp = bmesh.new()
        if item_type == "eye":
            sp = bmesh.ops.create_uvsphere(bm_sp, u_segments=16, v_segments=12, radius=0.022)
            for v in sp["verts"]:
                v.co.z += jh * 0.42
            create_obj(f"{jname}_Specimen", bm_sp, eye_w, location=(jx, 0, 0), bevel_w=0.0, parent=root, smooth=True)
        elif item_type == "cube":
            add_box(bm_sp, (0, 0, jh * 0.42), (0.042, 0.042, 0.042))
            ob = create_obj(f"{jname}_Specimen", bm_sp, dark_m, location=(jx, 0, 0), bevel_w=0.002, parent=root)
            ob.rotation_euler = (0.4, 0.5, 0.3)
        else:
            add_box(bm_sp, (0, 0, jh * 0.40), (0.010, 0.006, 0.068))
            add_box(bm_sp, (0.010, 0, jh * 0.24), (0.014, 0.006, 0.014))
            create_obj(f"{jname}_Specimen", bm_sp, gold, location=(jx, 0, 0), bevel_w=0.001, parent=root)


def build_matchbox_rusty_lake(tex_dir):
    root = bpy.data.objects.new("Matchbox_Root", None)
    bpy.context.scene.collection.objects.link(root)

    label_mat = make_image_mat("Matchbox_Label", os.path.join(tex_dir, "matchbox_cover.png"), roughness=0.86)
    strike_mat = make_simple_mat("Matchbox_Strike", (0.28, 0.14, 0.11), roughness=0.95)
    tray_mat = make_simple_mat("Matchbox_TrayPaper", (0.76, 0.68, 0.52), roughness=0.90)
    wood_s = make_simple_mat("Match_Wood", (0.78, 0.64, 0.42), roughness=0.85)
    red_tip = make_simple_mat("Match_RedTip", (0.64, 0.12, 0.10), roughness=0.65)

    # Outer sleeve (0.085 x 0.056 x 0.022m)
    bm = bmesh.new()
    add_box(bm, (0, 0, 0.011), (0.085, 0.056, 0.022))
    sleeve = create_obj("Matchbox_Sleeve", bm, label_mat, bevel_w=0.001, parent=root)
    apply_top_planar_uv(sleeve, -0.0425, 0.0425, -0.028, 0.028)

    # Slightly pulled-out sliding inner tray with matchsticks inside!
    tray_piv = bpy.data.objects.new("Matchbox_Tray", None)
    bpy.context.scene.collection.objects.link(tray_piv)
    tray_piv.location = (0.028, 0, 0.011)
    tray_piv.parent = root

    bm_t = bmesh.new()
    add_box(bm_t, (0, 0, -0.008), (0.080, 0.050, 0.003))
    add_box(bm_t, (0, -0.024, 0), (0.080, 0.003, 0.018))
    add_box(bm_t, (0, 0.024, 0), (0.080, 0.003, 0.018))
    add_box(bm_t, (0.039, 0, 0), (0.003, 0.050, 0.018))
    create_obj("Matchbox_TrayMesh", bm_t, tray_mat, bevel_w=0.0, parent=tray_piv)

    bm_m = bmesh.new()
    bm_r = bmesh.new()
    for i in range(6):
        my = -0.016 + i * 0.0064
        add_box(bm_m, (0.004, my, -0.002), (0.056, 0.0028, 0.0028))
        sp = bmesh.ops.create_uvsphere(bm_r, u_segments=8, v_segments=6, radius=0.0028)
        for v in sp["verts"]:
            v.co += Vector((0.033, my, -0.002))
    create_obj("Match_Sticks", bm_m, wood_s, bevel_w=0.0, parent=tray_piv)
    create_obj("Match_Heads", bm_r, red_tip, bevel_w=0.0, parent=tray_piv, smooth=True)


def build_typewriter_ribbon(_tex_dir):
    root = bpy.data.objects.new("TypewriterRibbon_Root", None)
    bpy.context.scene.collection.objects.link(root)

    steel = make_simple_mat("Ribbon_Steel", (0.28, 0.29, 0.30), metallic=0.82, roughness=0.38)
    ink = make_simple_mat("Ribbon_InkBand", (0.06, 0.06, 0.07), roughness=0.88)
    red_ink = make_simple_mat("Ribbon_RedBand", (0.45, 0.09, 0.08), roughness=0.86)

    for sname, sx in (("Ribbon_Spool_Left", -0.048), ("Ribbon_Spool_Right", 0.048)):
        bm = bmesh.new()
        for dz in (-0.010, 0.010):
            c = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.028, radius2=0.028, depth=0.0025)
            for v in c["verts"]:
                v.co += Vector((sx, 0, dz))
        core = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.021, radius2=0.021, depth=0.018)
        for v in core["verts"]:
            v.co += Vector((sx, 0, 0))
        create_obj(sname, bm, steel, bevel_w=0.0, parent=root, smooth=True)

    # Inked ribbon bridge connecting both spools (classic black top / red bottom!)
    bm_b = bmesh.new()
    add_box(bm_b, (0, -0.022, 0.004), (0.096, 0.0015, 0.008))
    create_obj("Ribbon_BlackStrip", bm_b, ink, bevel_w=0.0, parent=root)

    bm_r = bmesh.new()
    add_box(bm_r, (0, -0.022, -0.004), (0.096, 0.0015, 0.008))
    create_obj("Ribbon_RedStrip", bm_r, red_ink, bevel_w=0.0, parent=root)


def build_audio_tape_paradox(tex_dir):
    root = bpy.data.objects.new("AudioTape_Root", None)
    bpy.context.scene.collection.objects.link(root)

    shell_m = make_simple_mat("Tape_DarkPlastic", (0.12, 0.12, 0.13), roughness=0.52)
    label_m = make_image_mat("Tape_LabelMat", os.path.join(tex_dir, "tape_label.png"), roughness=0.78)
    reel_m = make_simple_mat("Tape_ReelCream", (0.82, 0.78, 0.68), roughness=0.55)
    glass = make_glass_mat("Tape_WindowGlass", alpha=0.14, roughness=0.06)

    # Classic compact cassette (0.102 x 0.064 x 0.012m)
    bm = bmesh.new()
    add_box(bm, (0, 0, 0), (0.102, 0.012, 0.064))
    create_obj("Tape_Shell", bm, shell_m, bevel_w=0.0015, parent=root)

    bm_l = bmesh.new()
    add_box(bm_l, (0, -0.0066, 0.004), (0.088, 0.001, 0.044))
    lbl = create_obj("Tape_Label", bm_l, label_m, bevel_w=0.0, parent=root)
    apply_front_planar_uv(lbl, -0.044, 0.044, -0.018, 0.026)

    bm_r = bmesh.new()
    for rx in (-0.022, 0.022):
        c = bmesh.ops.create_cone(bm_r, cap_ends=True, segments=18, radius1=0.011, radius2=0.011, depth=0.014)
        for v in c["verts"]:
            v.co = Vector((v.co.x + rx, v.co.z, v.co.y - 0.004))
    create_obj("Tape_Reels", bm_r, reel_m, bevel_w=0.0, parent=root, smooth=True)

    bm_g = bmesh.new()
    add_box(bm_g, (0, -0.0072, -0.004), (0.056, 0.001, 0.018))
    gl = create_obj("Tape_Window", bm_g, glass, bevel_w=0.0, parent=root)
    gl.visible_shadow = False


def build_pencil_and_clue_note(tex_dir):
    root = bpy.data.objects.new("PencilNote_Root", None)
    bpy.context.scene.collection.objects.link(root)

    note_m = make_image_mat("Note_ClueMat", os.path.join(tex_dir, "clue_note.png"), roughness=0.90)
    pencil_m = make_simple_mat("Pencil_Body", (0.72, 0.56, 0.18), roughness=0.58)
    wood_m = make_simple_mat("Pencil_WoodTip", (0.74, 0.58, 0.38), roughness=0.82)
    lead_m = make_simple_mat("Pencil_Lead", (0.10, 0.10, 0.11), roughness=0.45)
    brass = make_simple_mat("Pencil_Ferrule", (0.72, 0.56, 0.25), metallic=0.88, roughness=0.32)
    eraser = make_simple_mat("Pencil_Eraser", (0.62, 0.34, 0.34), roughness=0.88)

    bm_n = bmesh.new()
    add_box(bm_n, (0, 0, 0.0015), (0.14, 0.16, 0.003))
    note = create_obj("Clue_Note_Paper", bm_n, note_m, bevel_w=0.0, parent=root)
    apply_top_planar_uv(note, -0.07, 0.07, -0.08, 0.08)

    # Hexagonal pencil resting diagonally across the note
    ppiv = bpy.data.objects.new("Pencil_Pivot", None)
    bpy.context.scene.collection.objects.link(ppiv)
    ppiv.location = (0.04, -0.02, 0.008)
    ppiv.rotation_euler = (0, 0, math.radians(24.0))
    ppiv.parent = root

    bm_p = bmesh.new()
    c1 = bmesh.ops.create_cone(bm_p, cap_ends=True, segments=6, radius1=0.0042, radius2=0.0042, depth=0.13)
    for v in c1["verts"]:
        v.co = Vector((v.co.x, v.co.z, v.co.y))
    create_obj("Pencil_Shaft", bm_p, pencil_m, bevel_w=0.0, parent=ppiv)

    bm_t = bmesh.new()
    c2 = bmesh.ops.create_cone(bm_t, cap_ends=True, segments=12, radius1=0.0042, radius2=0.001, depth=0.018)
    for v in c2["verts"]:
        v.co = Vector((v.co.x, v.co.z + 0.074, v.co.y))
    create_obj("Pencil_WoodCone", bm_t, wood_m, bevel_w=0.0, parent=ppiv, smooth=True)

    bm_l = bmesh.new()
    c3 = bmesh.ops.create_cone(bm_l, cap_ends=True, segments=10, radius1=0.0012, radius2=0.0002, depth=0.005)
    for v in c3["verts"]:
        v.co = Vector((v.co.x, v.co.z + 0.085, v.co.y))
    create_obj("Pencil_Graphite", bm_l, lead_m, bevel_w=0.0, parent=ppiv)

    bm_f = bmesh.new()
    c4 = bmesh.ops.create_cone(bm_f, cap_ends=True, segments=14, radius1=0.0044, radius2=0.0044, depth=0.010)
    for v in c4["verts"]:
        v.co = Vector((v.co.x, v.co.z - 0.070, v.co.y))
    create_obj("Pencil_Ferrule", bm_f, brass, bevel_w=0.0, parent=ppiv, smooth=True)

    bm_e = bmesh.new()
    c5 = bmesh.ops.create_cone(bm_e, cap_ends=True, segments=14, radius1=0.0042, radius2=0.0040, depth=0.009)
    for v in c5["verts"]:
        v.co = Vector((v.co.x, v.co.z - 0.079, v.co.y))
    create_obj("Pencil_Eraser", bm_e, eraser, bevel_w=0.0, parent=ppiv, smooth=True)


def build_memory_cubes(_tex_dir):
    root = bpy.data.objects.new("MemoryCubes_Root", None)
    bpy.context.scene.collection.objects.link(root)

    black_core = make_simple_mat("Cube_BlackCore", (0.025, 0.025, 0.03), metallic=0.15, roughness=0.22)
    black_rim = make_simple_mat("Cube_BlackRim", (0.14, 0.14, 0.16), metallic=0.6, roughness=0.35)
    white_core = make_simple_mat(
        "Cube_WhiteCore", (0.94, 0.94, 0.90), roughness=0.18,
        emission_srgb=(0.95, 0.95, 0.88), emission_strength=0.95,
    )
    white_rim = make_simple_mat("Cube_WhiteRim", (0.76, 0.74, 0.68), metallic=0.35, roughness=0.30)

    # Iconic Black Memory Cube (left) + White Memory Cube (right)
    for cname, cx, core_m, rim_m, rot_z in (
        ("Black_Memory_Cube", -0.11, black_core, black_rim, -18.0),
        ("White_Memory_Cube", 0.11, white_core, white_rim, 22.0),
    ):
        piv = bpy.data.objects.new(cname, None)
        bpy.context.scene.collection.objects.link(piv)
        piv.location = (cx, 0, 0.07)
        piv.rotation_euler = (0, 0, math.radians(rot_z))
        piv.parent = root

        bm = bmesh.new()
        add_box(bm, (0, 0, 0), (0.128, 0.128, 0.128))
        create_obj(f"{cname}_Core", bm, core_m, bevel_w=0.005, parent=piv)

        # Subtle outer geometric memory frame edges
        bm_r = bmesh.new()
        s = 0.066
        for sx in (-s, s):
            for sy in (-s, s):
                add_box(bm_r, (sx, sy, 0), (0.008, 0.008, 0.138))
            for sz in (-s, s):
                add_box(bm_r, (sx, 0, sz), (0.008, 0.138, 0.008))
        for sy in (-s, s):
            for sz in (-s, s):
                add_box(bm_r, (0, sy, sz), (0.138, 0.008, 0.008))
        create_obj(f"{cname}_Frame", bm_r, rim_m, bevel_w=0.001, parent=piv)


BUILDERS = [
    ("lake_painting_hinged", build_lake_painting_hinged, 48.0),
    ("wall_safe", build_wall_safe, 50.0),
    ("curtained_window", build_curtained_window, 45.0),
    ("wooden_bookcase", build_wooden_bookcase, 45.0),
    ("antique_globe", build_antique_globe, 50.0),
    ("specimen_jars", build_specimen_jars, 52.0),
    ("matchbox_rusty_lake", build_matchbox_rusty_lake, 55.0),
    ("typewriter_ribbon", build_typewriter_ribbon, 55.0),
    ("audio_tape_paradox", build_audio_tape_paradox, 55.0),
    ("pencil_and_clue_note", build_pencil_and_clue_note, 52.0),
    ("memory_cubes", build_memory_cubes, 52.0),
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    p.add_argument("--tex-dir", required=True)
    p.add_argument("--godot-dir", required=True)
    p.add_argument("--renders-dir", required=True)
    p.add_argument("--only", default="")
    args = p.parse_args(argv)

    config = load_pipeline_config(args.config)
    for asset_id, fn, lens_mm in BUILDERS:
        if args.only and args.only != asset_id:
            continue
        reset_scene()
        fn(args.tex_dir)
        finalize_export_and_render(
            asset_id=asset_id,
            config=config,
            godot_out=os.path.join(args.godot_dir, f"{asset_id}.glb"),
            render_dir=os.path.join(args.renders_dir, asset_id),
            lens_mm=lens_mm,
        )


if __name__ == "__main__":
    main()
