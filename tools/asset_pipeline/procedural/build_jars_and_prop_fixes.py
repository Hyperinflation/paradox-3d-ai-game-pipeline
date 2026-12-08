"""
Blender 5.3 Revision Module 1 — Split Modular Jars + Specimens + Fixed Hero Props
----------------------------------------------------------------------------------
Produces 9 upgraded S24 FE assets (each with GLB + 1920x1080 PNG + 360 MP4):
  1. jar_tall           (Empty lathed apothecary jar 0.22m + removable cork + optional liquid)
  2. jar_medium         (Empty bell-shouldered jar 0.17m + removable cork + optional liquid)
  3. jar_small          (Empty stout specimen jar 0.13m + removable cork + optional liquid)
  4. specimen_eyeball   (Detailed veined eyeball + iris/pupil + wet cornea + optic nerve)
  5. specimen_brain     (Sculpted 2-hemisphere organic folded Rusty Lake brain + brainstem)
  6. specimen_mini_cube (Detailed miniature engraved black memory cube for inside jars/inventory)
  7. desk_lamp          (Fixed curved emerald banker shade + brass caps + recessed bulb + swan neck)
  8. audio_tape_paradox (Fixed windowed PIL label showing spinning toothed reels & magnetic tape!)
  9. matchbox_rusty_lake(Fixed brown phosphorus striker sides + 12 visible red-tip matches!)
"""

import argparse
import math
import os
import random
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


def lathe_profile(name, profile_rz, segments=32, mat=None, parent=None, cap_bottom=True, cap_top=False):
    """Creates a smooth lathed revolution mesh from a list of (radius, z) points."""
    bm = bmesh.new()
    rings = []
    for rad, z in profile_rz:
        ring = []
        for s in range(segments):
            ang = s * (math.tau / segments)
            ring.append(bm.verts.new((math.cos(ang) * rad, math.sin(ang) * rad, z)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    if cap_bottom and len(rings) > 0:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings) > 0:
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_obj(name, bm, mat, bevel_w=0.0, parent=parent, smooth=True)


def build_apothecary_jar(root_name, radius, height, neck_ratio=0.64):
    root = bpy.data.objects.new(root_name, None)
    bpy.context.scene.collection.objects.link(root)

    glass = make_glass_mat("Apothecary_Glass", tint_srgb=(0.68, 0.82, 0.76), alpha=0.14, roughness=0.04)
    liquid = make_glass_mat("Apothecary_Liquid", tint_srgb=(0.30, 0.48, 0.36), alpha=0.22, roughness=0.06)
    cork_mat = make_simple_mat("Apothecary_Cork", (0.50, 0.36, 0.21), roughness=0.92, spec=0.10)

    r = radius
    nr = radius * neck_ratio
    h = height
    # Smooth curved apothecary jar silhouette (base foot -> body -> curved shoulder -> neck -> rolled lip!)
    profile = [
        (r * 0.90, 0.000),
        (r * 1.00, h * 0.03),
        (r * 1.00, h * 0.68),
        (r * 0.96, h * 0.74),
        (nr * 1.15, h * 0.81),
        (nr * 1.00, h * 0.85),
        (nr * 1.00, h * 0.93),
        (nr * 1.16, h * 0.955),
        (nr * 1.16, h * 0.990),
        (nr * 0.92, h * 1.000),
        (nr * 0.88, h * 0.86),
    ]
    jar_obj = lathe_profile("Jar_Glass", profile, segments=32, mat=glass, parent=root, cap_bottom=True, cap_top=False)
    jar_obj.visible_shadow = False

    # Separate preservative liquid mesh inside (can be toggled/hidden in Godot if jar is empty!)
    lq_prof = [
        (r * 0.88, h * 0.025),
        (r * 0.92, h * 0.045),
        (r * 0.92, h * 0.64),
        (r * 0.86, h * 0.66),
    ]
    lq_obj = lathe_profile("Jar_Liquid", lq_prof, segments=28, mat=liquid, parent=root, cap_bottom=True, cap_top=True)
    lq_obj.visible_shadow = False

    # Separate tapered vintage cork stopper (removable in Godot!)
    ck_prof = [
        (nr * 0.78, h * 0.88),
        (nr * 0.90, h * 1.01),
        (nr * 0.94, h * 1.12),
        (nr * 0.86, h * 1.14),
    ]
    lathe_profile("Jar_Cork", ck_prof, segments=24, mat=cork_mat, parent=root, cap_bottom=True, cap_top=True)


def build_specimen_eyeball(tex_dir):
    root = bpy.data.objects.new("SpecimenEyeball_Root", None)
    bpy.context.scene.collection.objects.link(root)

    eye_mat = make_image_mat("Eyeball_ScleraIris", os.path.join(tex_dir, "eyeball_tex.png"), roughness=0.22, spec=0.65)
    cornea_mat = make_glass_mat("Eyeball_WetCornea", tint_srgb=(0.95, 0.98, 0.96), alpha=0.10, roughness=0.02)
    nerve_mat = make_simple_mat("Eyeball_OpticNerve", (0.64, 0.36, 0.34), roughness=0.68)

    # Inner detailed eyeball sphere (radius = 0.028m -> 5.6cm collectible/jar eyeball)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=20, radius=0.028, location=(0, 0, 0.028))
    eye = bpy.context.active_object
    eye.name = "Eyeball_Globe"
    eye.data.materials.append(eye_mat)
    eye.data.polygons.foreach_set("use_smooth", [True] * len(eye.data.polygons))
    # Map equirectangular UV so U=0.5, V=0.5 points straight forward (-Y)!
    uv = eye.data.uv_layers.active or eye.data.uv_layers.new(name="UVMap")
    for poly in eye.data.polygons:
        for li in poly.loop_indices:
            v = eye.data.vertices[eye.data.loops[li].vertex_index].co
            vn = v.normalized()
            lon = math.atan2(vn.x, -vn.y)  # 0 at -Y front!
            lat = math.asin(max(-1.0, min(1.0, vn.z)))
            u = 0.5 + (lon / math.tau)
            w = 0.5 + (lat / math.pi)
            uv.data[li].uv = (u, w)
    eye.parent = root

    # Slightly proud transparent cornea dome over front
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=0.0292, location=(0, -0.001, 0.028))
    cornea = bpy.context.active_object
    cornea.name = "Eyeball_Cornea"
    cornea.data.materials.append(cornea_mat)
    cornea.data.polygons.foreach_set("use_smooth", [True] * len(cornea.data.polygons))
    cornea.visible_shadow = False
    cornea.parent = root

    # Organic curved optic nerve stalk extending out the back (+Y)
    bm_n = bmesh.new()
    segs = 14
    rings = []
    for i in range(9):
        t = i / 8.0
        rad = 0.0085 * (1.0 - 0.55 * t)
        cy = 0.024 + t * 0.038
        cz = 0.028 - math.sin(t * 1.7) * 0.007
        cx = math.sin(t * 2.4) * 0.005
        ring = []
        for s in range(segs):
            ang = s * (math.tau / segs)
            ring.append(bm_n.verts.new((cx + math.cos(ang) * rad, cy, cz + math.sin(ang) * rad)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm_n.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm_n.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)
    create_obj("Eyeball_OpticNerve", bm_n, nerve_mat, bevel_w=0.0, parent=root, smooth=True)


def build_specimen_brain(_tex_dir):
    root = bpy.data.objects.new("SpecimenBrain_Root", None)
    bpy.context.scene.collection.objects.link(root)

    # Preserved muted formaldehyde dusty-rose brain material with procedural gyri bump
    mat = bpy.data.materials.new("Brain_PreservedMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tc = nodes.new("ShaderNodeTexCoord")
    ns = nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 18.0
    ns.inputs["Detail"].default_value = 8.0
    ns.inputs["Distortion"].default_value = 2.6
    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.35
    rp.color_ramp.elements[0].color = (0.14, 0.075, 0.075, 1.0)
    rp.color_ramp.elements[1].position = 0.65
    rp.color_ramp.elements[1].color = (0.46, 0.32, 0.30, 1.0)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.008
    links.new(tc.outputs["Object"], ns.inputs["Vector"])
    links.new(ns.outputs["Fac"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(ns.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.42

    # Sculpted Left & Right cerebral hemispheres with displaced organic cortical folds!
    for side, sx in (("Brain_Hemi_L", -1.0), ("Brain_Hemi_R", 1.0)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.036, location=(0, 0, 0))
        hemi = bpy.context.active_object
        hemi.name = side
        for v in hemi.data.vertices:
            x, y, z = v.co.x, v.co.y, v.co.z
            # Flatten medial fissure face
            if x * sx < 0:
                x *= 0.28
            # Elongate front-to-back & slightly arch
            y *= 1.38
            z *= 0.96
            # Organic wavy cortical gyri displacement
            fold = 0.0032 * math.sin(x * 160.0 + math.sin(y * 110.0) * 2.0) * math.cos(z * 140.0 + y * 90.0)
            v.co = Vector((x + sx * 0.017 + fold * sx, y + fold, z + 0.044 + fold))
        hemi.data.materials.append(mat)
        hemi.data.polygons.foreach_set("use_smooth", [True] * len(hemi.data.polygons))
        hemi.parent = root

    # Cerebellum + Brainstem beneath
    bm_st = bmesh.new()
    cb = bmesh.ops.create_uvsphere(bm_st, u_segments=20, v_segments=12, radius=0.020)
    for v in cb["verts"]:
        v.co.x *= 1.35
        v.co.y = v.co.y * 0.9 + 0.022
        v.co.z = v.co.z * 0.72 + 0.022
    st = bmesh.ops.create_cone(bm_st, cap_ends=True, segments=14, radius1=0.009, radius2=0.013, depth=0.034)
    for v in st["verts"]:
        v.co += Vector((0, 0.006, 0.016))
    create_obj("Brain_Stem", bm_st, mat, bevel_w=0.0, parent=root, smooth=True)


def build_specimen_mini_cube(_tex_dir):
    root = bpy.data.objects.new("SpecimenMiniCube_Root", None)
    bpy.context.scene.collection.objects.link(root)

    obsidian = make_simple_mat("MiniCube_Obsidian", (0.02, 0.022, 0.028), metallic=0.22, roughness=0.18, spec=0.7)
    brass = make_simple_mat("MiniCube_BrassFrame", (0.62, 0.48, 0.22), metallic=0.88, roughness=0.32)

    bm = bmesh.new()
    add_box(bm, (0, 0, 0.026), (0.048, 0.048, 0.048))
    create_obj("MiniCube_Core", bm, obsidian, bevel_w=0.003, parent=root)

    bm_f = bmesh.new()
    s = 0.025
    for sx in (-s, s):
        for sy in (-s, s):
            add_box(bm_f, (sx, sy, 0.026), (0.005, 0.005, 0.052))
        for sz in (0.026 - s, 0.026 + s):
            add_box(bm_f, (sx, 0, sz), (0.005, 0.052, 0.005))
    for sy in (-s, s):
        for sz in (0.026 - s, 0.026 + s):
            add_box(bm_f, (0, sy, sz), (0.052, 0.005, 0.005))
    create_obj("MiniCube_Frame", bm_f, brass, bevel_w=0.001, parent=root)


def build_desk_lamp_v2(_tex_dir):
    """Fixed antique banker lamp: curved emerald shade, brass end-caps, recessed bulb (ZERO clipping!), swan-neck stem."""
    root = bpy.data.objects.new("DeskLamp_Root", None)
    bpy.context.scene.collection.objects.link(root)

    brass = make_simple_mat("Banker_Brass", (0.72, 0.56, 0.25), metallic=0.88, roughness=0.30)
    green_glass = make_glass_mat("Banker_EmeraldGlass", tint_srgb=(0.04, 0.34, 0.16), alpha=0.82, roughness=0.12)
    white_liner = make_simple_mat("Banker_WhiteInner", (0.94, 0.90, 0.78), roughness=0.45, emission_srgb=(1.0, 0.85, 0.55), emission_strength=0.6)
    bulb = make_simple_mat("Banker_Bulb", (1.0, 0.88, 0.60), roughness=0.2, emission_srgb=(1.0, 0.80, 0.44), emission_strength=5.0)

    # Stepped antique lathed brass base
    base_prof = [
        (0.088, 0.000), (0.090, 0.012), (0.078, 0.022), (0.072, 0.032),
        (0.042, 0.044), (0.026, 0.058), (0.014, 0.070),
    ]
    lathe_profile("DeskLamp_Base", base_prof, segments=32, mat=brass, parent=root, cap_bottom=True, cap_top=True)

    # Graceful S-curved swan-neck brass stem rising behind the shade
    bm_st = bmesh.new()
    segs = 14
    rings = []
    pts = [
        (0.0, 0.000, 0.068), (0.0, 0.025, 0.125), (0.0, 0.048, 0.195),
        (0.0, 0.052, 0.265), (0.0, 0.028, 0.312), (0.0, -0.005, 0.326),
    ]
    for i, p in enumerate(pts):
        rad = 0.010 if i < 4 else 0.009
        ring = []
        for s in range(segs):
            ang = s * (math.tau / segs)
            ring.append(bm_st.verts.new((p[0] + math.cos(ang) * rad, p[1] + math.sin(ang) * rad, p[2])))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm_st.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    create_obj("DeskLamp_Stem", bm_st, brass, bevel_w=0.0, parent=root, smooth=True)

    # Side brass yoke arms + knurled end caps holding the shade
    bm_yk = bmesh.new()
    add_box(bm_yk, (0.0, -0.005, 0.326), (0.235, 0.014, 0.014))
    for sx in (-0.116, 0.116):
        add_box(bm_yk, (sx, -0.018, 0.308), (0.012, 0.014, 0.045))
        cap = bmesh.ops.create_cone(bm_yk, cap_ends=True, segments=18, radius1=0.016, radius2=0.012, depth=0.018)
        for v in cap["verts"]:
            v.co = Vector((v.co.z + sx * 1.04, v.co.x - 0.022, v.co.y + 0.292))
    create_obj("DeskLamp_Yoke", bm_yk, brass, bevel_w=0.002, parent=root, smooth=True)

    # Classic curved emerald banker glass hood (open downward hood, slightly tilted forward!)
    def make_hood(name, rad_y, rad_z, width, mat, thick=0.005):
        bm_h = bmesh.new()
        arc_steps = 18
        outer_l, outer_r, inner_l, inner_r = [], [], [], []
        for i in range(arc_steps + 1):
            ang = math.radians(-18.0 + i * (216.0 / arc_steps))  # Arched hood from front-bottom over top to back-bottom
            oy = -math.cos(ang) * rad_y
            oz = math.sin(ang) * rad_z
            iy = -math.cos(ang) * (rad_y - thick)
            iz = math.sin(ang) * (rad_z - thick)
            outer_l.append(bm_h.verts.new((-width * 0.5, oy, oz)))
            outer_r.append(bm_h.verts.new((width * 0.5, oy, oz)))
            inner_l.append(bm_h.verts.new((-width * 0.5, iy, iz)))
            inner_r.append(bm_h.verts.new((width * 0.5, iy, iz)))
        for i in range(arc_steps):
            bm_h.faces.new((outer_l[i], outer_r[i], outer_r[i + 1], outer_l[i + 1]))
            bm_h.faces.new((inner_r[i], inner_l[i], inner_l[i + 1], inner_r[i + 1]))
            bm_h.faces.new((outer_l[i], outer_l[i + 1], inner_l[i + 1], inner_l[i]))
            bm_h.faces.new((outer_r[i + 1], outer_r[i], inner_r[i], inner_r[i + 1]))
        bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
        obj = create_obj(name, bm_h, mat, location=(0.0, -0.022, 0.290), bevel_w=0.0, parent=root, smooth=True)
        obj.rotation_euler = (math.radians(-12.0), 0.0, 0.0)
        return obj

    shade = make_hood("DeskLamp_EmeraldShade", 0.072, 0.064, 0.222, green_glass, thick=0.006)
    shade.visible_shadow = False

    # Warm bulb cleanly recessed INSIDE the emerald hood (zero protrusion!)
    bm_bl = bmesh.new()
    sp = bmesh.ops.create_uvsphere(bm_bl, u_segments=14, v_segments=10, radius=0.019)
    for v in sp["verts"]:
        v.co += Vector((0.0, -0.015, 0.302))
    create_obj("DeskLamp_Bulb", bm_bl, bulb, bevel_w=0.0, parent=root, smooth=True)

    # Beaded brass pull chain with teardrop acorn pull
    bm_ch = bmesh.new()
    for i in range(7):
        b = bmesh.ops.create_uvsphere(bm_ch, u_segments=8, v_segments=6, radius=0.0032)
        for v in b["verts"]:
            v.co += Vector((0.048, -0.005, 0.278 - i * 0.014))
    acorn = bmesh.ops.create_uvsphere(bm_ch, u_segments=10, v_segments=8, radius=0.0065)
    for v in acorn["verts"]:
        v.co.z *= 1.4
        v.co += Vector((0.048, -0.005, 0.176))
    create_obj("Lamp_Chain", bm_ch, brass, bevel_w=0.0, parent=root, smooth=True)


def build_audio_tape_v2(tex_dir):
    """Fixed retro cassette: transparent center cutout window clearly showing dual toothed reels & dark magnetic tape!"""
    root = bpy.data.objects.new("AudioTape_Root", None)
    bpy.context.scene.collection.objects.link(root)

    shell_m = make_simple_mat("Tape_Shell", (0.11, 0.11, 0.12), roughness=0.48)
    bay_m = make_simple_mat("Tape_DarkBay", (0.04, 0.04, 0.045), roughness=0.72)
    tape_m = make_simple_mat("Tape_MagneticSpool", (0.16, 0.09, 0.05), roughness=0.40)
    reel_m = make_simple_mat("Tape_ReelCream", (0.86, 0.82, 0.72), roughness=0.52)
    glass = make_glass_mat("Tape_WindowGlass", alpha=0.12, roughness=0.04)

    # RGBA alpha-cutout label material so the center window is genuinely open!
    label_m = bpy.data.materials.new("Tape_WindowedLabelMat")
    label_m.use_nodes = True
    nodes = label_m.node_tree.nodes
    links = label_m.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(os.path.abspath(os.path.join(tex_dir, "tape_label_win.png")), check_existing=True)
    img.pack()
    tex.image = img
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.76
    if hasattr(label_m, "blend_method"):
        label_m.blend_method = "CLIP"
    if hasattr(label_m, "surface_render_method"):
        label_m.surface_render_method = "DITHERED"

    # Outer cassette body (0.102 x 0.012 x 0.064m) with recessed front window bay!
    bm = bmesh.new()
    add_box(bm, (0, 0.002, 0), (0.102, 0.008, 0.064))             # Back half
    add_box(bm, (0, -0.004, 0.022), (0.102, 0.004, 0.020))        # Front top bar
    add_box(bm, (0, -0.004, -0.022), (0.102, 0.004, 0.020))       # Front bottom bar
    add_box(bm, (-0.042, -0.004, 0), (0.018, 0.004, 0.026))       # Front left pillar
    add_box(bm, (0.042, -0.004, 0), (0.018, 0.004, 0.026))        # Front right pillar
    add_box(bm, (0, -0.002, -0.028), (0.066, 0.014, 0.010))       # Bottom trapezoidal head bridge
    create_obj("Tape_Shell", bm, shell_m, bevel_w=0.0012, parent=root)

    # Dark recessed interior behind reels
    bm_b = bmesh.new()
    add_box(bm_b, (0, 0.0022, 0), (0.070, 0.002, 0.026))
    create_obj("Tape_InteriorBay", bm_b, bay_m, bevel_w=0.0, parent=root)

    # Wound brown magnetic tape packs + toothed white reel hubs clearly visible INSIDE the window!
    bm_tp = bmesh.new()
    bm_rl = bmesh.new()
    for rx, tape_rad in ((-0.021, 0.0170), (0.021, 0.0140)):
        c_tp = bmesh.ops.create_cone(bm_tp, cap_ends=True, segments=24, radius1=tape_rad, radius2=tape_rad, depth=0.004)
        for v in c_tp["verts"]:
            v.co = Vector((v.co.x + rx, v.co.z - 0.0015, v.co.y + 0.001))
        c_rl = bmesh.ops.create_cone(bm_rl, cap_ends=True, segments=18, radius1=0.0085, radius2=0.0085, depth=0.0045)
        for v in c_rl["verts"]:
            v.co = Vector((v.co.x + rx, v.co.z - 0.0025, v.co.y + 0.001))
        for t in range(6):
            ang = t * (math.tau / 6.0)
            add_box(bm_rl, (rx + math.cos(ang) * 0.0052, -0.0048, 0.001 + math.sin(ang) * 0.0052), (0.0022, 0.0015, 0.0022))
    create_obj("Tape_MagneticPacks", bm_tp, tape_m, bevel_w=0.0, parent=root, smooth=True)
    create_obj("Tape_Reels", bm_rl, reel_m, bevel_w=0.0, parent=root, smooth=True)

    # Windowed PARADOX label sitting cleanly on front face (with real center cutout!)
    bm_l = bmesh.new()
    add_box(bm_l, (0, -0.0065, 0.003), (0.090, 0.0008, 0.048))
    lbl = create_obj("Tape_Label", bm_l, label_m, bevel_w=0.0, parent=root)
    apply_front_planar_uv(lbl, -0.045, 0.045, -0.021, 0.027)

    # Clear glass window pane over the reels
    bm_g = bmesh.new()
    add_box(bm_g, (0, -0.0056, 0.001), (0.064, 0.0006, 0.017))
    gl = create_obj("Tape_Window", bm_g, glass, bevel_w=0.0, parent=root)
    gl.visible_shadow = False


def build_matchbox_v2(tex_dir):
    """Fixed matchbox: brown textured striker strips on BOTH sides + 12 clearly visible red-tip matches in pulled tray!"""
    root = bpy.data.objects.new("Matchbox_Root", None)
    bpy.context.scene.collection.objects.link(root)

    label_mat = make_image_mat("Matchbox_Label", os.path.join(tex_dir, "matchbox_cover.png"), roughness=0.84)
    striker_mat = make_image_mat("Matchbox_Striker", os.path.join(tex_dir, "matchbox_striker.png"), roughness=0.95)
    tray_mat = make_simple_mat("Matchbox_TrayPaper", (0.76, 0.68, 0.52), roughness=0.88)
    wood_s = make_simple_mat("Match_Wood", (0.78, 0.62, 0.40), roughness=0.82)
    red_tip = make_simple_mat("Match_RedTip", (0.68, 0.11, 0.09), roughness=0.45)

    # Outer sleeve (0.086 x 0.056 x 0.022m)
    bm = bmesh.new()
    add_box(bm, (0, 0, 0.011), (0.086, 0.056, 0.022))
    sleeve = create_obj("Matchbox_Sleeve", bm, label_mat, bevel_w=0.001, parent=root)
    apply_top_planar_uv(sleeve, -0.043, 0.043, -0.028, 0.028)

    # Dark brown phosphorus striker strips on front & back long sides!
    for sname, sy in (("Matchbox_Striker_Front", -0.0284), ("Matchbox_Striker_Back", 0.0284)):
        bm_s = bmesh.new()
        add_box(bm_s, (0, sy, 0.011), (0.082, 0.001, 0.017))
        sobj = create_obj(sname, bm_s, striker_mat, bevel_w=0.0, parent=root)
        apply_front_planar_uv(sobj, -0.041, 0.041, 0.0025, 0.0195)

    # Pulled-out inner tray with 12 layered wooden matchsticks visibly peeking out!
    tray_piv = bpy.data.objects.new("Matchbox_Tray", None)
    bpy.context.scene.collection.objects.link(tray_piv)
    tray_piv.location = (0.036, 0, 0.011)
    tray_piv.parent = root

    bm_t = bmesh.new()
    add_box(bm_t, (0, 0, -0.0085), (0.080, 0.050, 0.0025))
    add_box(bm_t, (0, -0.024, -0.001), (0.080, 0.0025, 0.016))
    add_box(bm_t, (0, 0.024, -0.001), (0.080, 0.0025, 0.016))
    add_box(bm_t, (0.039, 0, -0.001), (0.0025, 0.050, 0.016))
    create_obj("Matchbox_TrayMesh", bm_t, tray_mat, bevel_w=0.0, parent=tray_piv)

    # 2 neat layers of wooden matchsticks (12 total, safely INSIDE tray wall!) + 1 hero match on top!
    bm_m = bmesh.new()
    bm_r = bmesh.new()
    rng = random.Random(77)
    for layer, lz in ((0, -0.004), (1, 0.0015)):
        for i in range(6):
            my = -0.0175 + i * 0.0070 + rng.uniform(-0.0005, 0.0005)
            mx = -0.004 + rng.uniform(-0.0015, 0.0015)
            add_box(bm_m, (mx, my, lz), (0.056, 0.0032, 0.0032))
            sp = bmesh.ops.create_uvsphere(bm_r, u_segments=10, v_segments=8, radius=0.0034)
            for v in sp["verts"]:
                v.co.x *= 1.35
                v.co += Vector((mx + 0.029, my, lz))
    # One hero match resting cleanly over the open tray edge!
    add_box(bm_m, (0.010, 0.002, 0.0092), (0.058, 0.0034, 0.0034))
    sp = bmesh.ops.create_uvsphere(bm_r, u_segments=10, v_segments=8, radius=0.0038)
    for v in sp["verts"]:
        v.co.x *= 1.35
        v.co += Vector((0.041, 0.002, 0.0092))

    create_obj("Match_Sticks", bm_m, wood_s, bevel_w=0.0, parent=tray_piv)
    create_obj("Match_Heads", bm_r, red_tip, bevel_w=0.0, parent=tray_piv, smooth=True)


TASKS = [
    ("jar_tall", lambda td: build_apothecary_jar("JarTall_Root", 0.056, 0.22, 0.62), 50.0),
    ("jar_medium", lambda td: build_apothecary_jar("JarMedium_Root", 0.050, 0.17, 0.66), 50.0),
    ("jar_small", lambda td: build_apothecary_jar("JarSmall_Root", 0.046, 0.13, 0.72), 52.0),
    ("specimen_eyeball", build_specimen_eyeball, 55.0),
    ("specimen_brain", build_specimen_brain, 55.0),
    ("specimen_mini_cube", build_specimen_mini_cube, 55.0),
    ("desk_lamp", build_desk_lamp_v2, 50.0),
    ("audio_tape_paradox", build_audio_tape_v2, 55.0),
    ("matchbox_rusty_lake", build_matchbox_v2, 52.0),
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
    for aid, fn, lens_mm in TASKS:
        if args.only and aid not in args.only.split(","):
            continue
        reset_scene()
        fn(args.tex_dir)
        finalize_export_and_render(
            asset_id=aid,
            config=config,
            godot_out=os.path.join(args.godot_dir, f"{aid}.glb"),
            render_dir=os.path.join(args.renders_dir, aid),
            lens_mm=lens_mm,
        )


if __name__ == "__main__":
    main()
