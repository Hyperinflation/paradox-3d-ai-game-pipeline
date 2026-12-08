"""
Blender 5.3 Batch Procedural Builder A (10 Models):
  1. paradox_room_shell   (5x5x3.2m detective room, PIL sage wallpaper, parquet floor, moldings)
  2. ceiling_lamp         (Brass chain, frosted BLENDED glass shade, warm glowing filament)
  3. exit_door            (Hinged mahogany paneled door, handle pivot, brass keyhole, peephole)
  4. light_switch         (Bakelite/brass wall plate + separate toggle switch)
  5. photo_frame_puzzle   (Frame + glass + hidden 04:25 clue back + 4 exact-fit PIL puzzle pieces)
  6. side_table_north     (Mahogany side table + hollow sliding drawer)
  7. desk_lamp            (Classic emerald glass banker lamp + brass stand + pull chain)
  8. desk_dossier_notes   (Manila folder + crisp PIL CASE 23 PARADOX pages)
  9. tv_stand_cabinet     (2-door mahogany cabinet with hinged doors + inner shelf)
 10. filing_cabinet       (Muted olive-gray steel 3-drawer cabinet + sliding hollow drawers)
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
    apply_box_uv,
    apply_front_planar_uv,
    apply_top_planar_uv,
    finalize_export_and_render,
)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_paradox_room_shell(tex_dir):
    root = bpy.data.objects.new("ParadoxRoom_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wall_mat = make_image_mat("Room_Wallpaper", os.path.join(tex_dir, "room_wallpaper.png"), roughness=0.88, repeat=(1.6, 1.0))
    floor_mat = make_image_mat("Room_Parquet", os.path.join(tex_dir, "room_parquet.png"), roughness=0.72, repeat=(2.5, 2.5))
    trim_mat = make_wood_mat("Room_TrimWood", (0.16, 0.085, 0.055), (0.075, 0.038, 0.024), roughness=0.76, vertical=False)
    ceil_mat = make_simple_mat("Room_Ceiling", (0.24, 0.25, 0.22), roughness=0.92)

    W, D, H = 5.0, 5.0, 3.2
    hw, hd = W * 0.5, D * 0.5

    # Floor
    bm = bmesh.new()
    add_box(bm, (0, 0, -0.04), (W + 0.2, D + 0.2, 0.08))
    fl = create_obj("Room_Floor", bm, floor_mat, bevel_w=0.0, parent=root)
    apply_box_uv(fl, scale=0.4)

    # Ceiling
    bm = bmesh.new()
    add_box(bm, (0, 0, H + 0.04), (W + 0.2, D + 0.2, 0.08))
    create_obj("Room_Ceiling", bm, ceil_mat, bevel_w=0.0, parent=root)

    # 4 Walls (North +Y, South -Y, East +X, West -X)
    walls = [
        ("Room_Wall_North", (0, hd + 0.06, H * 0.5), (W + 0.24, 0.12, H)),
        ("Room_Wall_South", (0, -hd - 0.06, H * 0.5), (W + 0.24, 0.12, H)),
        ("Room_Wall_East", (hw + 0.06, 0, H * 0.5), (0.12, D + 0.24, H)),
        ("Room_Wall_West", (-hw - 0.06, 0, H * 0.5), (0.12, D + 0.24, H)),
    ]
    for wname, pos, sz in walls:
        bm = bmesh.new()
        add_box(bm, pos, sz)
        wobj = create_obj(wname, bm, wall_mat, bevel_w=0.0, parent=root)
        apply_box_uv(wobj, scale=0.35)

    # Baseboards, chair rail wainscoting, & crown molding around all 4 walls
    bm_t = bmesh.new()
    for zc, zh, thick in ((0.08, 0.16, 0.03), (0.95, 0.06, 0.035), (H - 0.06, 0.12, 0.05)):
        add_box(bm_t, (0, hd - thick * 0.5, zc), (W, thick, zh))
        add_box(bm_t, (0, -hd + thick * 0.5, zc), (W, thick, zh))
        add_box(bm_t, (hw - thick * 0.5, 0, zc), (thick, D, zh))
        add_box(bm_t, (-hw + thick * 0.5, 0, zc), (thick, D, zh))
    # Lower wainscoting wood band (0.16 -> 0.92m)
    for pos, sz in (
        ((0, hd - 0.01, 0.54), (W, 0.02, 0.76)),
        ((0, -hd + 0.01, 0.54), (W, 0.02, 0.76)),
        ((hw - 0.01, 0, 0.54), (0.02, D, 0.76)),
        ((-hw + 0.01, 0, 0.54), (0.02, D, 0.76)),
    ):
        add_box(bm_t, pos, sz)
    create_obj("Room_Wood_Moldings", bm_t, trim_mat, bevel_w=0.004, parent=root)


def build_ceiling_lamp(_tex_dir):
    root = bpy.data.objects.new("CeilingLamp_Root", None)
    bpy.context.scene.collection.objects.link(root)

    brass = make_simple_mat("Lamp_Brass", (0.68, 0.53, 0.24), metallic=0.88, roughness=0.36)
    glass = make_glass_mat("Lamp_FrostedGlass", tint_srgb=(0.95, 0.88, 0.72), alpha=0.28, roughness=0.22)
    bulb = make_simple_mat("Lamp_Bulb", (1.0, 0.86, 0.58), roughness=0.2, emission_srgb=(1.0, 0.82, 0.50), emission_strength=4.5)

    # Canopy + rod + shade holder (height 0.65m hanging from Z=0.65 down to Z=0.0)
    bm = bmesh.new()
    c1 = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.085, radius2=0.04, depth=0.05)
    for v in c1["verts"]:
        v.co.z += 0.625
    c2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.010, radius2=0.010, depth=0.38)
    for v in c2["verts"]:
        v.co.z += 0.42
    c3 = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.19, radius2=0.06, depth=0.07)
    for v in c3["verts"]:
        v.co.z += 0.21
    create_obj("CeilingLamp_BrassBody", bm, brass, bevel_w=0.0, parent=root, smooth=True)

    # Frosted vintage bell globe
    bm_g = bmesh.new()
    sp = bmesh.ops.create_uvsphere(bm_g, u_segments=24, v_segments=14, radius=0.14)
    for v in sp["verts"]:
        v.co.z = v.co.z * 0.92 + 0.13
    g_obj = create_obj("CeilingLamp_GlassShade", bm_g, glass, bevel_w=0.0, parent=root, smooth=True)
    g_obj.visible_shadow = False

    bm_b = bmesh.new()
    sp2 = bmesh.ops.create_uvsphere(bm_b, u_segments=14, v_segments=10, radius=0.042)
    for v in sp2["verts"]:
        v.co.z += 0.14
    create_obj("CeilingLamp_Bulb", bm_b, bulb, bevel_w=0.0, parent=root, smooth=True)


def build_exit_door(_tex_dir):
    root = bpy.data.objects.new("ExitDoor_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("Door_Mahogany", (0.20, 0.10, 0.068), (0.09, 0.045, 0.03), roughness=0.74)
    frame_w = make_wood_mat("Door_FrameWood", (0.14, 0.07, 0.048), (0.06, 0.03, 0.02), roughness=0.78)
    brass = make_simple_mat("Door_Brass", (0.72, 0.56, 0.25), metallic=0.88, roughness=0.34)
    iron = make_simple_mat("Door_Iron", (0.08, 0.08, 0.09), metallic=0.78, roughness=0.45)

    # Outer door jamb / casing (W=1.04, H=2.12)
    bm_f = bmesh.new()
    add_box(bm_f, (-0.49, 0, 1.06), (0.08, 0.14, 2.12))  # Left jamb
    add_box(bm_f, (0.49, 0, 1.06), (0.08, 0.14, 2.12))   # Right jamb
    add_box(bm_f, (0, 0, 2.08), (1.06, 0.15, 0.09))      # Top lintel
    create_obj("Door_Frame", bm_f, frame_w, bevel_w=0.004, parent=root)

    # Hinged door leaf pivoted on left edge (X=-0.445)
    leaf_pivot = bpy.data.objects.new("Door_Leaf_Pivot", None)
    bpy.context.scene.collection.objects.link(leaf_pivot)
    leaf_pivot.location = (-0.445, -0.02, 0.0)
    leaf_pivot.parent = root

    bm_l = bmesh.new()
    add_box(bm_l, (0.445, 0, 1.015), (0.88, 0.052, 2.02))
    # 4 recessed/raised classic detective door panels (front & back)
    for px in (0.25, 0.64):
        for pz, ph in ((0.52, 0.68), (1.46, 0.72)):
            add_box(bm_l, (px, -0.029, pz), (0.28, 0.012, ph))
            add_box(bm_l, (px, 0.029, pz), (0.28, 0.012, ph))
    create_obj("Door_Leaf", bm_l, wood, bevel_w=0.004, parent=leaf_pivot)

    # Brass keyhole backplate + peephole
    bm_hw = bmesh.new()
    add_box(bm_hw, (0.80, -0.032, 0.98), (0.052, 0.008, 0.20))  # Escutcheon
    c_peep = bmesh.ops.create_cone(bm_hw, cap_ends=True, segments=16, radius1=0.018, radius2=0.015, depth=0.068)
    for v in c_peep["verts"]:
        v.co = Vector((v.co.x + 0.445, v.co.z, v.co.y + 1.56))
    create_obj("Door_Peephole_And_Plate", bm_hw, brass, bevel_w=0.002, parent=leaf_pivot)

    # Separate rotating handle pivot
    h_pivot = bpy.data.objects.new("Door_Handle_Pivot", None)
    bpy.context.scene.collection.objects.link(h_pivot)
    h_pivot.location = (0.80, -0.042, 1.02)
    h_pivot.parent = leaf_pivot

    bm_h = bmesh.new()
    add_box(bm_h, (0.0, -0.02, 0.0), (0.022, 0.045, 0.022))
    add_box(bm_h, (-0.055, -0.044, 0.0), (0.125, 0.018, 0.020))
    create_obj("Door_Handle", bm_h, brass, bevel_w=0.003, parent=h_pivot)

    # Iron hinges on left edge
    bm_hg = bmesh.new()
    for hz in (0.35, 1.02, 1.70):
        add_box(bm_hg, (0.006, -0.028, hz), (0.02, 0.014, 0.085))
    create_obj("Door_Hinges", bm_hg, iron, bevel_w=0.002, parent=leaf_pivot)


def build_light_switch(_tex_dir):
    root = bpy.data.objects.new("LightSwitch_Root", None)
    bpy.context.scene.collection.objects.link(root)

    plate_m = make_simple_mat("Switch_PlateMat", (0.66, 0.52, 0.25), metallic=0.82, roughness=0.40)
    bakelite = make_simple_mat("Switch_Bakelite", (0.10, 0.09, 0.08), metallic=0.05, roughness=0.45)

    bm = bmesh.new()
    add_box(bm, (0, 0, 0), (0.078, 0.012, 0.12))
    create_obj("Switch_Plate", bm, plate_m, bevel_w=0.003, parent=root)

    tog = bpy.data.objects.new("Switch_Toggle", None)
    bpy.context.scene.collection.objects.link(tog)
    tog.location = (0, -0.008, 0)
    tog.rotation_euler = (math.radians(-22.0), 0, 0)
    tog.parent = root

    bm_t = bmesh.new()
    add_box(bm_t, (0, -0.012, 0), (0.014, 0.028, 0.024))
    create_obj("Switch_Lever", bm_t, bakelite, bevel_w=0.002, parent=tog)


def build_photo_frame_puzzle(tex_dir):
    root = bpy.data.objects.new("PhotoFramePuzzle_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("Frame_DarkWood", (0.18, 0.095, 0.06), (0.08, 0.04, 0.025), roughness=0.72)
    gold_trim = make_simple_mat("Frame_GoldTrim", (0.68, 0.54, 0.26), metallic=0.82, roughness=0.38)
    glass = make_glass_mat("Frame_GlassMat", alpha=0.08, roughness=0.04)
    clue_mat = make_image_mat("Frame_ClueBackMat", os.path.join(tex_dir, "photo_clue_back.png"), roughness=0.88)
    photo_mat = make_image_mat("Frame_PhotoMat", os.path.join(tex_dir, "photo_puzzle.png"), roughness=0.82)

    W, H = 0.46, 0.54
    fw = 0.042
    # Outer ornate frame
    bm = bmesh.new()
    add_box(bm, (0, 0, H * 0.5 - fw * 0.5), (W, 0.036, fw))
    add_box(bm, (0, 0, -H * 0.5 + fw * 0.5), (W, 0.036, fw))
    add_box(bm, (-W * 0.5 + fw * 0.5, 0, 0), (fw, 0.036, H - fw * 2))
    add_box(bm, (W * 0.5 - fw * 0.5, 0, 0), (fw, 0.036, H - fw * 2))
    add_box(bm, (0, 0.014, 0), (W - 0.02, 0.008, H - 0.02))  # Solid back
    create_obj("Frame_Outer", bm, wood, bevel_w=0.004, parent=root)

    # Inner gold lip
    bm_g = bmesh.new()
    iw, ih = W - fw * 2, H - fw * 2
    add_box(bm_g, (0, -0.014, ih * 0.5), (iw + 0.012, 0.01, 0.01))
    add_box(bm_g, (0, -0.014, -ih * 0.5), (iw + 0.012, 0.01, 0.01))
    add_box(bm_g, (-iw * 0.5, -0.014, 0), (0.01, 0.01, ih))
    add_box(bm_g, (iw * 0.5, -0.014, 0), (0.01, 0.01, ih))
    create_obj("Frame_InnerLip", bm_g, gold_trim, bevel_w=0.001, parent=root)

    # Hidden clue backing board (04:25!)
    bm_c = bmesh.new()
    add_box(bm_c, (0, 0.004, 0), (iw, 0.004, ih))
    clue_obj = create_obj("Frame_Back_Clue", bm_c, clue_mat, bevel_w=0.0, parent=root)
    apply_front_planar_uv(clue_obj, -iw * 0.5, iw * 0.5, -ih * 0.5, ih * 0.5)

    # 4 separate removable puzzle pieces (exact quadrants mapped to photo_puzzle.png!)
    quads = [
        ("Photo_Piece_01", -iw * 0.25, ih * 0.25, -iw * 0.5, 0.0, 0.0, ih * 0.5),
        ("Photo_Piece_02", iw * 0.25, ih * 0.25, 0.0, iw * 0.5, 0.0, ih * 0.5),
        ("Photo_Piece_03", -iw * 0.25, -ih * 0.25, -iw * 0.5, 0.0, -ih * 0.5, 0.0),
        ("Photo_Piece_04", iw * 0.25, -ih * 0.25, 0.0, iw * 0.5, -ih * 0.5, 0.0),
    ]
    for pname, cx, cz, x0, x1, z0, z1 in quads:
        bm_p = bmesh.new()
        add_box(bm_p, (0, 0, 0), (iw * 0.492, 0.003, ih * 0.492))
        pobj = create_obj(pname, bm_p, photo_mat, location=(cx, -0.003, cz), bevel_w=0.0, parent=root)
        # Map each piece to its exact quadrant of the full image
        mesh = pobj.data
        uv = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                co = mesh.vertices[mesh.loops[li].vertex_index].co
                wx, wz = co.x + cx, co.z + cz
                uv.data[li].uv = ((wx + iw * 0.5) / iw, (wz + ih * 0.5) / ih)

    # Crystal glass cover
    bm_gl = bmesh.new()
    add_box(bm_gl, (0, -0.013, 0), (iw, 0.003, ih))
    gl_obj = create_obj("Frame_Glass", bm_gl, glass, bevel_w=0.0, parent=root)
    gl_obj.visible_shadow = False


def build_side_table_north(_tex_dir):
    root = bpy.data.objects.new("SideTableNorth_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("SideTable_Wood")
    wood_in = make_wood_mat("SideTable_Inner", (0.28, 0.19, 0.12), (0.16, 0.10, 0.06), roughness=0.84)
    brass = make_simple_mat("SideTable_Brass", (0.70, 0.55, 0.24), metallic=0.88, roughness=0.35)

    bm = bmesh.new()
    add_box(bm, (0, 0, 0.665), (0.56, 0.44, 0.03))     # Top
    add_box(bm, (0, 0, 0.18), (0.48, 0.36, 0.025))     # Lower shelf
    add_box(bm, (0, 0.18, 0.55), (0.48, 0.025, 0.20))  # Back apron
    add_box(bm, (-0.23, 0, 0.55), (0.025, 0.38, 0.20)) # Left apron
    add_box(bm, (0.23, 0, 0.55), (0.025, 0.38, 0.20))  # Right apron
    add_box(bm, (0, 0, 0.455), (0.48, 0.38, 0.02))     # Drawer floor
    for lx in (-0.23, 0.23):
        for ly in (-0.17, 0.17):
            add_box(bm, (lx, ly, 0.325), (0.042, 0.042, 0.65))
    create_obj("Table_Body", bm, wood, bevel_w=0.004, parent=root)

    # Sliding hollow drawer
    dp = bpy.data.objects.new("Table_Drawer", None)
    bpy.context.scene.collection.objects.link(dp)
    dp.location = (0, -0.19, 0.55)
    dp.parent = root

    bm_df = bmesh.new()
    add_box(bm_df, (0, 0, 0), (0.43, 0.024, 0.16))
    create_obj("Table_Drawer_Front", bm_df, wood, bevel_w=0.003, parent=dp)

    bm_dt = bmesh.new()
    add_box(bm_dt, (0, 0.17, -0.065), (0.40, 0.34, 0.014))
    add_box(bm_dt, (-0.19, 0.17, 0), (0.015, 0.34, 0.13))
    add_box(bm_dt, (0.19, 0.17, 0), (0.015, 0.34, 0.13))
    add_box(bm_dt, (0, 0.335, 0), (0.40, 0.015, 0.13))
    create_obj("Table_Drawer_Tray", bm_dt, wood_in, bevel_w=0.002, parent=dp)

    bm_dk = bmesh.new()
    sp = bmesh.ops.create_uvsphere(bm_dk, u_segments=14, v_segments=10, radius=0.015)
    for v in sp["verts"]:
        v.co += Vector((0, -0.025, 0))
    create_obj("Table_Drawer_Knob", bm_dk, brass, bevel_w=0.0, parent=dp, smooth=True)


def build_desk_lamp(_tex_dir):
    root = bpy.data.objects.new("DeskLamp_Root", None)
    bpy.context.scene.collection.objects.link(root)

    brass = make_simple_mat("Banker_Brass", (0.72, 0.56, 0.25), metallic=0.88, roughness=0.32)
    green_glass = make_glass_mat("Banker_EmeraldGlass", tint_srgb=(0.06, 0.38, 0.20), alpha=0.72, roughness=0.14)
    bulb = make_simple_mat("Banker_Bulb", (1.0, 0.88, 0.62), roughness=0.2, emission_srgb=(1.0, 0.82, 0.46), emission_strength=4.0)

    # Stepped brass base + curved stem
    bm = bmesh.new()
    b1 = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.088, radius2=0.075, depth=0.026)
    for v in b1["verts"]:
        v.co.z += 0.013
    b2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.06, radius2=0.022, depth=0.03)
    for v in b2["verts"]:
        v.co.z += 0.04
    stem = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.011, radius2=0.009, depth=0.25)
    for v in stem["verts"]:
        v.co += Vector((0, 0.02, 0.175))
    # Side yoke arms holding green shade
    add_box(bm, (0, 0.0, 0.305), (0.24, 0.016, 0.014))
    create_obj("DeskLamp_BrassBase", bm, brass, bevel_w=0.002, parent=root, smooth=True)

    # Iconic emerald glass arched banker shade
    bm_s = bmesh.new()
    cyl = bmesh.ops.create_cone(bm_s, cap_ends=True, segments=24, radius1=0.072, radius2=0.072, depth=0.22)
    for v in cyl["verts"]:
        # Rotate cylinder horizontally along X, keep upper arch only
        nx, ny, nz = v.co.z, v.co.x, max(-0.012, v.co.y)
        v.co = Vector((nx, ny - 0.02, nz + 0.30))
    sh = create_obj("DeskLamp_EmeraldShade", bm_s, green_glass, bevel_w=0.0, parent=root, smooth=True)
    sh.visible_shadow = False

    # Warm bulb + brass pull chain
    bm_bl = bmesh.new()
    sp = bmesh.ops.create_uvsphere(bm_bl, u_segments=14, v_segments=10, radius=0.024)
    for v in sp["verts"]:
        v.co += Vector((0, -0.02, 0.29))
    create_obj("DeskLamp_Bulb", bm_bl, bulb, bevel_w=0.0, parent=root, smooth=True)

    bm_ch = bmesh.new()
    for i in range(6):
        sp2 = bmesh.ops.create_uvsphere(bm_ch, u_segments=8, v_segments=6, radius=0.004)
        for v in sp2["verts"]:
            v.co += Vector((0.045, -0.01, 0.27 - i * 0.016))
    create_obj("Lamp_Chain", bm_ch, brass, bevel_w=0.0, parent=root, smooth=True)


def build_desk_dossier_notes(tex_dir):
    root = bpy.data.objects.new("DeskDossier_Root", None)
    bpy.context.scene.collection.objects.link(root)

    manila = make_simple_mat("Dossier_Manila", (0.64, 0.54, 0.36), roughness=0.88)
    page_mat = make_image_mat("Dossier_PageMat", os.path.join(tex_dir, "dossier_pages.png"), roughness=0.86)
    red_tab = make_simple_mat("Dossier_RedMark", (0.52, 0.14, 0.12), roughness=0.80)

    # Open manila folder base
    bm = bmesh.new()
    add_box(bm, (0, 0, 0.005), (0.34, 0.26, 0.010))
    add_box(bm, (-0.11, 0.135, 0.005), (0.09, 0.022, 0.010))  # Folder tab
    create_obj("Dossier_Folder", bm, manila, bevel_w=0.001, parent=root)

    # Crisp printed CASE 23 PARADOX page slightly angled on top
    bm_p = bmesh.new()
    add_box(bm_p, (0, 0, 0), (0.28, 0.22, 0.004))
    page = create_obj("Dossier_Page_Top", bm_p, page_mat, location=(0.008, -0.004, 0.013), bevel_w=0.0, parent=root)
    page.rotation_euler = (0, 0, math.radians(-3.5))
    apply_top_planar_uv(page, -0.14, 0.14, -0.11, 0.11)

    # Red wax seal / confidential marker
    bm_s = bmesh.new()
    add_box(bm_s, (-0.11, 0.135, 0.011), (0.06, 0.012, 0.003))
    create_obj("Dossier_Tab_Strip", bm_s, red_tab, bevel_w=0.0, parent=root)


def build_tv_stand_cabinet(_tex_dir):
    root = bpy.data.objects.new("TVStandCabinet_Root", None)
    bpy.context.scene.collection.objects.link(root)

    wood = make_wood_mat("TVStand_Wood")
    wood_in = make_wood_mat("TVStand_Inner", (0.14, 0.075, 0.048), (0.07, 0.038, 0.025), roughness=0.86)
    brass = make_simple_mat("TVStand_Brass", (0.70, 0.55, 0.25), metallic=0.88, roughness=0.35)

    # Hollow 2-door cabinet (W=0.88, D=0.46, H=0.62)
    bm = bmesh.new()
    add_box(bm, (0, 0, 0.605), (0.90, 0.48, 0.03))     # Top
    add_box(bm, (0, 0, 0.10), (0.86, 0.44, 0.03))      # Bottom
    add_box(bm, (0, 0.01, 0.35), (0.82, 0.40, 0.02))   # Inner shelf
    add_box(bm, (0, 0.21, 0.35), (0.86, 0.025, 0.50))  # Back
    add_box(bm, (-0.42, 0, 0.35), (0.03, 0.44, 0.50))  # Left wall
    add_box(bm, (0.42, 0, 0.35), (0.03, 0.44, 0.50))   # Right wall
    for lx in (-0.38, 0.38):
        for ly in (-0.18, 0.18):
            add_box(bm, (lx, ly, 0.045), (0.05, 0.05, 0.09))
    create_obj("TVStand_Body", bm, wood, bevel_w=0.004, parent=root)

    # Left & Right hinged doors
    for dname, hx, dir_x in (("TVStand_Door_L", -0.40, 1.0), ("TVStand_Door_R", 0.40, -1.0)):
        piv = bpy.data.objects.new(dname, None)
        bpy.context.scene.collection.objects.link(piv)
        piv.location = (hx, -0.22, 0.35)
        piv.parent = root
        bm_d = bmesh.new()
        add_box(bm_d, (dir_x * 0.195, 0, 0), (0.385, 0.024, 0.465))
        create_obj(f"{dname}_Panel", bm_d, wood_in, bevel_w=0.003, parent=piv)
        bm_k = bmesh.new()
        sp = bmesh.ops.create_uvsphere(bm_k, u_segments=12, v_segments=10, radius=0.014)
        for v in sp["verts"]:
            v.co += Vector((dir_x * 0.34, -0.024, 0.02))
        create_obj(f"{dname}_Knob", bm_k, brass, bevel_w=0.0, parent=piv, smooth=True)


def build_filing_cabinet(_tex_dir):
    root = bpy.data.objects.new("FilingCabinet_Root", None)
    bpy.context.scene.collection.objects.link(root)

    steel = make_simple_mat("Cabinet_OliveSteel", (0.24, 0.27, 0.24), metallic=0.42, roughness=0.58)
    steel_in = make_simple_mat("Cabinet_InnerSteel", (0.16, 0.18, 0.16), metallic=0.35, roughness=0.68)
    brass = make_simple_mat("Cabinet_Brass", (0.72, 0.56, 0.26), metallic=0.88, roughness=0.34)

    # Outer 3-drawer metal shell (W=0.48, D=0.60, H=1.25)
    bm = bmesh.new()
    add_box(bm, (0, 0, 1.235), (0.48, 0.60, 0.03))     # Top
    add_box(bm, (0, 0, 0.02), (0.48, 0.60, 0.04))      # Bottom
    add_box(bm, (0, 0.285, 0.625), (0.48, 0.03, 1.21)) # Back
    add_box(bm, (-0.225, 0, 0.625), (0.03, 0.60, 1.21))# Left
    add_box(bm, (0.225, 0, 0.625), (0.03, 0.60, 1.21)) # Right
    create_obj("Cabinet_Shell", bm, steel, bevel_w=0.004, parent=root)

    for dname, cz in (("Cabinet_Drawer_Bot", 0.24), ("Cabinet_Drawer_Mid", 0.63), ("Cabinet_Drawer_Top", 1.02)):
        piv = bpy.data.objects.new(dname, None)
        bpy.context.scene.collection.objects.link(piv)
        piv.location = (0, -0.295, cz)
        piv.parent = root

        bm_f = bmesh.new()
        add_box(bm_f, (0, 0, 0), (0.415, 0.022, 0.365))
        create_obj(f"{dname}_Front", bm_f, steel, bevel_w=0.003, parent=piv)

        bm_t = bmesh.new()
        add_box(bm_t, (0, 0.26, -0.15), (0.39, 0.50, 0.014))
        add_box(bm_t, (-0.19, 0.26, -0.02), (0.012, 0.50, 0.26))
        add_box(bm_t, (0.19, 0.26, -0.02), (0.012, 0.50, 0.26))
        add_box(bm_t, (0, 0.50, -0.02), (0.39, 0.012, 0.26))
        create_obj(f"{dname}_Tray", bm_t, steel_in, bevel_w=0.002, parent=piv)

        bm_h = bmesh.new()
        add_box(bm_h, (0, -0.022, 0.01), (0.11, 0.012, 0.016))    # Pull handle
        add_box(bm_h, (0, -0.014, 0.10), (0.095, 0.006, 0.052))   # Label holder
        create_obj(f"{dname}_Hardware", bm_h, brass, bevel_w=0.002, parent=piv)


BUILDERS = [
    ("paradox_room_shell", build_paradox_room_shell, 24.0, True),
    ("ceiling_lamp", build_ceiling_lamp, 48.0, False),
    ("exit_door", build_exit_door, 45.0, False),
    ("light_switch", build_light_switch, 55.0, False),
    ("photo_frame_puzzle", build_photo_frame_puzzle, 50.0, False),
    ("side_table_north", build_side_table_north, 48.0, False),
    ("desk_lamp", build_desk_lamp, 50.0, False),
    ("desk_dossier_notes", build_desk_dossier_notes, 50.0, False),
    ("tv_stand_cabinet", build_tv_stand_cabinet, 48.0, False),
    ("filing_cabinet", build_filing_cabinet, 45.0, False),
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
    for asset_id, fn, lens_mm, is_interior in BUILDERS:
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
            interior_cam=is_interior,
        )


if __name__ == "__main__":
    main()
