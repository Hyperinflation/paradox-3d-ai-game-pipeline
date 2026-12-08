"""
Blender 5.3 Paradox-Faithful Piece-by-Piece Character Builder (v3)
------------------------------------------------------------------
Matches the official Cube Escape: Paradox reference artwork:

1. DETECTIVE DALE VANDERMEER (12 Separate Modular GLBs + 15-Bone Rigged Assembly):
   - dale_head_skin  : Sculpted anatomical face (eye sockets, nose, nostrils, 3D lips, jaw, ears) + PIL skin
   - dale_eyes       : Glossy sclera + slate-brown iris + pupil + eyelids
   - dale_eyebrows   : 3D sculpted curved dark eyebrows
   - dale_hair       : Layered 1960s side-parted dark hair with natural temples & sideburns
   - dale_mustache   : 3D sculpted full trimmed mustache over upper lip
   - dale_beard      : 3D sculpted trimmed salt-and-pepper dark beard hugging jaw & chin
   - dale_jacket     : Seamless Subsurf Camel-Ochre (#825A2C) 1960s suit jacket (ZERO ball joints!) + notched lapels + buttons
   - dale_shirt      : Cream-beige shirt + real curved folded collar + wrist cuffs
   - dale_tie        : Charcoal-black 3D sculpted Windsor tie
   - dale_hands      : Sculpted 5-fingered hands
   - dale_trousers   : Seamless Subsurf Camel-Ochre pressed trousers
   - dale_shoes      : Dark brown sculpted Oxford leather shoes

2. MR. CROW (11 Separate Modular GLBs + 15-Bone Rigged Assembly):
   - crow_head         : Full fluffy feathered black raven skull + PIL plumage bump
   - crow_beak         : Long sculpted dual-mandible slate-black crow beak
   - crow_eyes         : Large iconic round pale-gray iris + black pupil + dark eyelids
   - crow_neck_plumage : Layered fluffy black feather mantle over collar
   - crow_jacket       : Seamless Subsurf dark brown-gray vintage tweed jacket (#3E3831) + lapels
   - crow_waistcoat    : Light silver-stone gray buttoned vest (#8F8D85)
   - crow_shirt        : Crisp white shirt + curved collar + cuffs
   - crow_bowtie       : 3D sculpted folded WHITE BOW TIE
   - crow_hands        : Ash-gray sculpted 5-fingered hands
   - crow_trousers     : Seamless Subsurf dark brown-gray tweed trousers
   - crow_shoes        : Black sculpted Oxford leather shoes
"""

import argparse
import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from proc_helpers import (
    load_pipeline_config,
    srgb_to_linear,
    make_simple_mat,
    make_image_mat,
    add_box,
    create_obj,
    compute_bounds,
    count_triangles,
    export_mobile_glb,
    configure_cycles_optix_agx,
    setup_rusty_lake_studio,
    render_preview_and_turntable,
)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_fabric_mat(name, base_srgb, dark_srgb, roughness=0.86, bump_scale=55.0, bump_str=0.09):
    """Realistic matte vintage wool / tweed / hair procedural shader with fine weave bump."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    tc = nodes.new("ShaderNodeTexCoord")
    ns = nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = bump_scale
    ns.inputs["Detail"].default_value = 8.0
    ns.inputs["Roughness"].default_value = 0.7

    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.30
    rp.color_ramp.elements[0].color = (*srgb_to_linear(dark_srgb), 1.0)
    rp.color_ramp.elements[1].position = 0.72
    rp.color_ramp.elements[1].color = (*srgb_to_linear(base_srgb), 1.0)

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.003

    links.new(tc.outputs["Object"], ns.inputs["Vector"])
    links.new(ns.outputs["Fac"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(ns.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.16
    return mat


def make_beard_hair_mat(name, dark_srgb, gray_fleck_srgb, scale=75.0):
    """Dark espresso hair / salt-and-pepper beard shader matching Paradox Dale."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.8, 1.8, 0.6)
    ns = nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = scale
    ns.inputs["Detail"].default_value = 10.0
    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.55
    rp.color_ramp.elements[0].color = (*srgb_to_linear(dark_srgb), 1.0)
    rp.color_ramp.elements[1].position = 0.88
    rp.color_ramp.elements[1].color = (*srgb_to_linear(gray_fleck_srgb), 1.0)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.004
    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    links.new(ns.outputs["Fac"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(ns.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.82
    return mat


def apply_subsurf(obj, levels=2):
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))


def add_lofted_tube(bm, sections, segs=18, cap_start=True, cap_end=True):
    rings = []
    for (cx, cy, cz), rx, ry in sections:
        ring = []
        for s in range(segs):
            ang = s * (math.tau / segs)
            ring.append(bm.verts.new((cx + math.cos(ang) * rx, cy + math.sin(ang) * ry, cz)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def add_limb_tube(bm, p0, p1, r0, r1, segs=14, oval_y=0.90):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    rot = diff.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    rings = []
    for ti in range(4):
        t = ti / 3.0
        rad = r0 + (r1 - r0) * t
        pt = v0.lerp(v1, t)
        ring = []
        for s in range(segs):
            ang = s * (math.tau / segs)
            loc = Vector((math.cos(ang) * rad, math.sin(ang) * rad * oval_y, 0.0))
            ring.append(bm.verts.new((rot @ loc) + pt))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


# ==============================================================================
# SEAMLESS SUBSURF TAILORED SUIT JACKET (ZERO BALL JOINTS!)
# ==============================================================================
def build_seamless_jacket(prefix, s, suit_mat, button_mat, pocket_sq_mat=None):
    """
    True quad-cage Subdivision tailored 1960s jacket:
    Sleeves extrude DIRECTLY out of the shoulder quad loops of the torso cage ->
    100% seamless organic sloping shoulders and natural cloth drape!
    """
    bm = bmesh.new()

    # 8-vertex ring around torso at 6 vertical Z levels (front=-Y, back=+Y)
    # Ring vertex order CCW looking down: 0:FR, 1:R_front, 2:R_back, 3:BR, 4:BL, 5:L_back, 6:L_front, 7:FL
    levels = [
        # (z,   w_out, w_mid,  y_front, y_back, v_indent)
        (0.73,  0.195, 0.085, -0.125,  0.125,  0.000),  # 0: Hem
        (0.88,  0.182, 0.080, -0.120,  0.122,  0.000),  # 1: Hip
        (1.03,  0.165, 0.074, -0.115,  0.116,  0.000),  # 2: Tapered waist
        (1.19,  0.195, 0.076, -0.128,  0.124,  0.014),  # 3: Armpit bottom / top button
        (1.37,  0.228, 0.095, -0.118,  0.116,  0.048),  # 4: Shoulder top / wide chest
        (1.44,  0.125, 0.068, -0.088,  0.092,  0.042),  # 5: Neck collar base
    ]

    rings = []
    for z, wo, wm, yf, yb, vind in levels:
        pts = [
            ( wm * s, (yf + vind) * s, z * s),  # 0: Front-Right chest
            ( wo * s, yf * 0.62 * s,   z * s),  # 1: Right-Front side
            ( wo * s, yb * 0.62 * s,   z * s),  # 2: Right-Back side
            ( wm * s, yb * s,          z * s),  # 3: Back-Right
            (-wm * s, yb * s,          z * s),  # 4: Back-Left
            (-wo * s, yb * 0.62 * s,   z * s),  # 5: Left-Back side
            (-wo * s, yf * 0.62 * s,   z * s),  # 6: Left-Front side
            (-wm * s, (yf + vind) * s, z * s),  # 7: Front-Left chest
        ]
        rings.append([bm.verts.new(p) for p in pts])

    # Build torso side quads
    shoulder_face_r = None
    shoulder_face_l = None
    for li in range(len(rings) - 1):
        r0, r1 = rings[li], rings[li + 1]
        for k in range(8):
            kn = (k + 1) % 8
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            # Record left & right armhole quads between level 3 (armpit) and level 4 (shoulder top)!
            if li == 3 and k == 1:
                shoulder_face_r = f
            elif li == 3 and k == 5:
                shoulder_face_l = f

    # Cap bottom hem and top neck ring cleanly (leave neck opening recessed slightly)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    # EXTRUDE SLEEVES DIRECTLY FROM SHOULDER QUADS -> ZERO BALL JOINTS!
    for sx, sh_face in ((1.0, shoulder_face_r), (-1.0, shoulder_face_l)):
        arm_stations = [
            (Vector((sx * 0.255 * s, 0.000, 1.295 * s)), 0.068 * s, 0.068 * s),  # Smooth shoulder slope
            (Vector((sx * 0.295 * s, 0.008 * s, 1.175 * s)), 0.060 * s, 0.062 * s),  # Upper bicep
            (Vector((sx * 0.328 * s, 0.015 * s, 1.075 * s)), 0.055 * s, 0.057 * s),  # Elbow
            (Vector((sx * 0.362 * s, -0.008 * s, 0.960 * s)), 0.049 * s, 0.051 * s), # Forearm
            (Vector((sx * 0.382 * s, -0.024 * s, 0.862 * s)), 0.044 * s, 0.046 * s), # Wrist cuff hem
        ]
        cur_face = sh_face
        for st_pos, rx, ry in arm_stations:
            ext = bmesh.ops.extrude_discrete_faces(bm, faces=[cur_face])
            new_f = ext["faces"][0]
            # Position extruded 4-vert ring neatly around the arm station perpendicular to sleeve
            verts = list(new_f.verts)
            # Sort verts around ring center to place nicely without twisting
            fc = new_f.calc_center_median()
            for v in verts:
                d = (v.co - fc)
                # Preserve existing vertical/depth orientation while reshaping smoothly
                dy = 1.0 if d.y >= 0 else -1.0
                dz = 1.0 if d.z >= 0 else -1.0
                v.co = st_pos + Vector((sx * dz * rx * 0.28, dy * ry, dz * rx))
            cur_face = new_f

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    jacket = create_obj(f"{prefix}_Jacket_Main", bm, suit_mat, bevel_w=0.0, smooth=True)
    apply_subsurf(jacket, levels=2)

    # Continuous SINGLE-PIECE 3D Folded Notched Lapels hugging the open V-chest seamlessly!
    bm_lp = bmesh.new()
    for sx in (-1.0, 1.0):
        inner = [
            Vector((sx * 0.008 * s, -0.120 * s, 1.11 * s)),
            Vector((sx * 0.036 * s, -0.126 * s, 1.21 * s)),
            Vector((sx * 0.062 * s, -0.122 * s, 1.32 * s)),
            Vector((sx * 0.072 * s, -0.100 * s, 1.40 * s)),
            Vector((sx * 0.064 * s,  0.040 * s, 1.445 * s)),
        ]
        outer = [
            Vector((sx * 0.044 * s, -0.125 * s, 1.11 * s)),
            Vector((sx * 0.088 * s, -0.132 * s, 1.22 * s)),
            Vector((sx * 0.114 * s, -0.128 * s, 1.33 * s)),
            Vector((sx * 0.116 * s, -0.104 * s, 1.395 * s)),
            Vector((sx * 0.088 * s,  0.055 * s, 1.440 * s)),
        ]
        # Share vertices continuously along the lapel strip so Subsurf stays ONE sleek piece!
        in_verts = [bm_lp.verts.new(p) for p in inner]
        out_verts = [bm_lp.verts.new(p) for p in outer]
        for i in range(len(inner) - 1):
            quad = (in_verts[i], out_verts[i], out_verts[i + 1], in_verts[i + 1])
            bm_lp.faces.new(quad if sx > 0 else list(reversed(quad)))
    bmesh.ops.recalc_face_normals(bm_lp, faces=bm_lp.faces)
    lapels = create_obj(f"{prefix}_Jacket_Lapels", bm_lp, suit_mat, bevel_w=0.0, smooth=True)
    sol_l = lapels.modifiers.new("Solidify", "SOLIDIFY")
    sol_l.thickness = 0.011 * s
    sol_l.offset = 1.0
    bpy.context.view_layer.objects.active = lapels
    lapels.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol_l.name)
    lapels.select_set(False)
    apply_subsurf(lapels, levels=1)

    # Buttons & breast welt pocket
    bm_btn = bmesh.new()
    for bz in (0.99, 1.09):
        c = bmesh.ops.create_cone(bm_btn, cap_ends=True, segments=14, radius1=0.011 * s, radius2=0.011 * s, depth=0.006 * s)
        for v in c["verts"]:
            v.co = Vector((v.co.x, v.co.z - 0.118 * s, v.co.y + bz * s))
    btns = create_obj(f"{prefix}_Jacket_Buttons", bm_btn, button_mat, bevel_w=0.0, smooth=True)

    parts = [jacket, lapels, btns]
    if pocket_sq_mat:
        bm_ps = bmesh.new()
        add_box(bm_ps, (0.098 * s, -0.123 * s, 1.245 * s), (0.048 * s, 0.007 * s, 0.011 * s))
        parts.append(create_obj(f"{prefix}_PocketWelt", bm_ps, pocket_sq_mat, bevel_w=0.001))
    return parts


def build_curved_shirt(prefix, s, shirt_mat):
    """Curved organic dress shirt chest + real wrap-around folded collar (NO floating boxes!) + wrist cuffs."""
    bm = bmesh.new()
    # Contoured shirt front filling V-chest cleanly
    add_lofted_tube(bm, [
        ((0, -0.012 * s, 1.08 * s), 0.118 * s, 0.108 * s),
        ((0, -0.012 * s, 1.25 * s), 0.128 * s, 0.114 * s),
        ((0, -0.005 * s, 1.39 * s), 0.095 * s, 0.092 * s),
        ((0,  0.002 * s, 1.455 * s), 0.068 * s, 0.070 * s),
    ], segs=22)

    # Real curved wrap-around folded dress shirt collar (310-degree arc opening cleanly at front throat!)
    arc_steps = 20
    top_in, top_out, bot_out = [], [], []
    for i in range(arc_steps + 1):
        # Angle from front-left (-112 deg) around back (+90 deg) to front-right (-68 deg)
        ang = math.radians(-64.0 + i * (308.0 / arc_steps))
        ca, sa = math.cos(ang), math.sin(ang)
        # Collar points dip lower right at the front tips (i near 0 or arc_steps)
        front_tip = max(0.0, 1.0 - min(i, arc_steps - i) / 4.5)
        top_in.append(bm.verts.new((ca * 0.062 * s, sa * 0.064 * s + 0.004 * s, 1.472 * s)))
        top_out.append(bm.verts.new((ca * 0.074 * s, sa * 0.076 * s + 0.004 * s, 1.468 * s)))
        bot_out.append(bm.verts.new((ca * 0.084 * s, sa * 0.088 * s + 0.002 * s, (1.418 - 0.026 * front_tip) * s)))

    for i in range(arc_steps):
        bm.faces.new((top_in[i], top_in[i + 1], top_out[i + 1], top_out[i]))
        bm.faces.new((top_out[i], top_out[i + 1], bot_out[i + 1], bot_out[i]))

    # White shirt cuffs peeking neatly out of jacket sleeves
    for sx in (-1.0, 1.0):
        add_limb_tube(bm, (sx * 0.378 * s, -0.022 * s, 0.870 * s), (sx * 0.392 * s, -0.028 * s, 0.832 * s), 0.038 * s, 0.035 * s, segs=16)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    shirt = create_obj(f"{prefix}_Shirt", bm, shirt_mat, bevel_w=0.0, smooth=True)
    sol = shirt.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.004 * s
    bpy.context.view_layer.objects.active = shirt
    shirt.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    shirt.select_set(False)
    return [shirt]


def build_necktie(prefix, s, tie_mat):
    """3D Sculpted Windsor knot seamlessly flowing into contoured hanging tie blade (for Detective Dale)."""
    bm = bmesh.new()
    add_lofted_tube(bm, [
        ((0, -0.086 * s, 1.442 * s), 0.022 * s, 0.012 * s),  # Top of Windsor knot
        ((0, -0.092 * s, 1.414 * s), 0.014 * s, 0.009 * s),  # Tapered knot base (seamless!)
        ((0, -0.106 * s, 1.365 * s), 0.016 * s, 0.008 * s),
        ((0, -0.119 * s, 1.280 * s), 0.022 * s, 0.008 * s),
        ((0, -0.125 * s, 1.180 * s), 0.028 * s, 0.008 * s),
        ((0, -0.122 * s, 1.095 * s), 0.030 * s, 0.008 * s),
        ((0, -0.118 * s, 1.045 * s), 0.004 * s, 0.004 * s),
    ], segs=12)
    tie = create_obj(f"{prefix}_Tie", bm, tie_mat, bevel_w=0.0, smooth=True)
    apply_subsurf(tie, levels=1)
    return [tie]


def build_white_bowtie(prefix, s, bow_mat):
    """Iconic Paradox Mr. Crow 3D Sculpted White Bow Tie (center knot + twin pleated bow wings!)."""
    bm = bmesh.new()
    # Center pinched knot
    add_box(bm, (0, -0.086 * s, 1.425 * s), (0.018 * s, 0.016 * s, 0.022 * s))
    # Left & Right flared pleated bow wings
    for sx in (-1.0, 1.0):
        wing_secs = [
            ((sx * 0.009 * s, -0.086 * s, 1.425 * s), 0.006 * s, 0.011 * s),
            ((sx * 0.028 * s, -0.089 * s, 1.425 * s), 0.010 * s, 0.022 * s),
            ((sx * 0.052 * s, -0.085 * s, 1.425 * s), 0.011 * s, 0.027 * s),
            ((sx * 0.058 * s, -0.082 * s, 1.425 * s), 0.005 * s, 0.022 * s),
        ]
        rings = []
        for (cx, cy, cz), ry, rz in wing_secs:
            ring = []
            for k in range(12):
                ang = k * (math.tau / 12)
                ring.append(bm.verts.new((cx, cy + math.cos(ang) * ry, cz + math.sin(ang) * rz)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for k in range(12):
                kn = (k + 1) % 12
                bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bow = create_obj(f"{prefix}_BowTie", bm, bow_mat, bevel_w=0.0, smooth=True)
    apply_subsurf(bow, levels=1)
    return [bow]


def build_silver_waistcoat(prefix, s, vest_mat, btn_mat):
    """Iconic Mr. Crow Light Silver-Stone Gray Buttoned Waistcoat (matches Reference Image 2!)."""
    bm = bmesh.new()
    # Contoured V-neck vest sitting cleanly over white shirt & behind tweed lapels!
    z_lvls = [
        (0.95, 0.130, -0.118, 0.00),
        (1.10, 0.132, -0.122, 0.00),
        (1.22, 0.138, -0.125, 0.012),
        (1.33, 0.135, -0.115, 0.045),
        (1.40, 0.105, -0.095, 0.055),
    ]
    rings = []
    for z, rx, yf, v_in in z_lvls:
        ring = []
        for i in range(20):
            ang = math.radians(-165.0 + i * (150.0 / 19.0))  # Front chest wrap only
            px = math.cos(ang) * rx * s
            py = math.sin(ang) * abs(yf) * s
            if abs(px) < v_in * s:
                py += 0.028 * s * (1.0 - abs(px) / max(1e-4, v_in * s))
            ring.append(bm.verts.new((px, py, z * s)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(len(rings[i]) - 1):
            bm.faces.new((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    vest = create_obj(f"{prefix}_Waistcoat", bm, vest_mat, bevel_w=0.0, smooth=True)
    sol = vest.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.008 * s
    bpy.context.view_layer.objects.active = vest
    vest.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    vest.select_set(False)

    bm_b = bmesh.new()
    for bz in (1.03, 1.09, 1.15, 1.21):
        c = bmesh.ops.create_cone(bm_b, cap_ends=True, segments=12, radius1=0.0075 * s, radius2=0.0075 * s, depth=0.006 * s)
        for v in c["verts"]:
            v.co = Vector((v.co.x, v.co.z - 0.125 * s, v.co.y + bz * s))
    btns = create_obj(f"{prefix}_WaistcoatButtons", bm_b, btn_mat, bevel_w=0.0, smooth=True)
    return [vest, btns]


def build_hands(prefix, s, hand_mat):
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        base = Vector((sx * 0.394 * s, -0.029 * s, 0.828 * s))
        add_limb_tube(bm, base, base + Vector((sx * 0.012 * s, -0.004 * s, -0.070 * s)), 0.030 * s, 0.033 * s, segs=12, oval_y=0.52)
        t0 = base + Vector((-sx * 0.013 * s, -0.010 * s, -0.020 * s))
        t1 = t0 + Vector((-sx * 0.022 * s, -0.024 * s, -0.042 * s))
        add_limb_tube(bm, t0, t1, 0.010 * s, 0.007 * s, segs=10)
        for fi, flen in enumerate((0.055, 0.063, 0.058, 0.045)):
            fy = -0.018 * s + fi * 0.012 * s
            f0 = base + Vector((sx * 0.012 * s, fy, -0.066 * s))
            f1 = f0 + Vector((sx * 0.004 * s, -0.006 * s, -flen * 0.55 * s))
            f2 = f1 + Vector((-sx * 0.008 * s, -0.010 * s, -flen * 0.45 * s))
            add_limb_tube(bm, f0, f1, 0.007 * s, 0.006 * s, segs=8)
            add_limb_tube(bm, f1, f2, 0.0058 * s, 0.0044 * s, segs=8)
    return [create_obj(f"{prefix}_Hands", bm, hand_mat, bevel_w=0.0, smooth=True)]


def build_trousers(prefix, s, trouser_mat):
    """Continuous seamless tailored 1960s trousers (single uninterrupted loft per leg — ZERO knee seam!)."""
    bm = bmesh.new()
    add_lofted_tube(bm, [
        ((0, 0, 0.78 * s), 0.164 * s, 0.116 * s),
        ((0, 0, 0.94 * s), 0.168 * s, 0.116 * s),
    ], segs=22)
    for sx in (-1.0, 1.0):
        add_lofted_tube(bm, [
            ((sx * 0.105 * s, 0.004 * s, 0.075 * s), 0.056 * s, 0.058 * s),  # Hem cuff
            ((sx * 0.105 * s, 0.004 * s, 0.110 * s), 0.054 * s, 0.056 * s),  # Ankle
            ((sx * 0.104 * s, 0.003 * s, 0.280 * s), 0.060 * s, 0.062 * s),  # Calf
            ((sx * 0.102 * s, -0.003 * s, 0.470 * s), 0.066 * s, 0.068 * s), # Knee (smooth!)
            ((sx * 0.099 * s, -0.002 * s, 0.680 * s), 0.077 * s, 0.080 * s), # Mid thigh
            ((sx * 0.096 * s, 0.000 * s, 0.870 * s), 0.086 * s, 0.088 * s),  # Hip join
        ], segs=20)
    tr = create_obj(f"{prefix}_Trousers", bm, trouser_mat, bevel_w=0.0, smooth=True)
    apply_subsurf(tr, levels=1)
    return [tr]


def build_shoes(prefix, s, shoe_mat, sole_mat):
    bm_sh, bm_sl = bmesh.new(), bmesh.new()
    for sx in (-1.0, 1.0):
        ox = sx * 0.105 * s
        shoe_secs = [
            ((ox, 0.055 * s, 0.052 * s), 0.038 * s, 0.036 * s),
            ((ox, -0.012 * s, 0.054 * s), 0.044 * s, 0.042 * s),
            ((ox, -0.088 * s, 0.036 * s), 0.042 * s, 0.025 * s),
            ((ox, -0.148 * s, 0.025 * s), 0.032 * s, 0.017 * s),
            ((ox, -0.168 * s, 0.021 * s), 0.015 * s, 0.010 * s),
        ]
        rings = []
        for (cx, cy, cz), rx, rz in shoe_secs:
            ring = []
            for k in range(14):
                ang = k * (math.tau / 14)
                ring.append(bm_sh.verts.new((cx + math.cos(ang) * rx, cy, cz + math.sin(ang) * rz)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for k in range(14):
                kn = (k + 1) % 14
                bm_sh.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
        bm_sh.faces.new(list(reversed(rings[0])))
        bm_sh.faces.new(rings[-1])
        add_box(bm_sl, (ox, 0.020 * s, 0.012 * s), (0.072 * s, 0.075 * s, 0.024 * s))
        add_box(bm_sl, (ox, -0.092 * s, 0.007 * s), (0.084 * s, 0.156 * s, 0.014 * s))
    bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
    return [
        create_obj(f"{prefix}_Shoes", bm_sh, shoe_mat, bevel_w=0.0, smooth=True),
        create_obj(f"{prefix}_ShoeSoles", bm_sl, sole_mat, bevel_w=0.002),
    ]


# ==============================================================================
# DALE VANDERMEER — SEPARATE 3D HEAD, EYES, BROWS, HAIR, MUSTACHE, BEARD
# ==============================================================================
def build_dale_modular_head_parts(tex_dir, s):
    face_mat = make_image_mat("Dale_SkinV3", os.path.join(tex_dir, "dale_skin_v3.png"), roughness=0.72, spec=0.26)
    skin_plain = make_simple_mat("Dale_NeckSkin", (0.76, 0.65, 0.56), roughness=0.76)
    hair_mat = make_beard_hair_mat("Dale_HairMat", (0.055, 0.042, 0.036), (0.16, 0.14, 0.13), scale=90.0)
    beard_mat = make_beard_hair_mat("Dale_BeardMat", (0.050, 0.040, 0.035), (0.28, 0.25, 0.23), scale=120.0)
    sclera_m = make_simple_mat("Dale_Sclera", (0.86, 0.84, 0.80), roughness=0.14, spec=0.75)
    iris_m = make_simple_mat("Dale_Iris", (0.18, 0.22, 0.20), roughness=0.12, spec=0.80)
    pupil_m = make_simple_mat("Dale_Pupil", (0.01, 0.01, 0.012), roughness=0.08)

    # 1. DALE_HEAD_SKIN (Sculpted cranial + jaw + eye sockets + nose + nostrils + 3D lips + ears + neck)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=44, ring_count=30, radius=0.104 * s, location=(0, 0, 0))
    head = bpy.context.active_object
    head.name = "Dale_HeadSkin"
    for v in head.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        z *= 1.24
        y *= 1.05
        x *= 0.86
        # Jawline & chin taper
        if z < -0.018 * s:
            t = min(1.0, (-z - 0.018 * s) / (0.115 * s))
            x *= (1.0 - 0.34 * t)
            if y < 0:
                y -= 0.010 * s * (1.0 - min(1.0, abs(x) / (0.075 * s))) * t
        if y < -0.04 * s:
            # Recessed eye sockets
            for ex in (-0.032 * s, 0.032 * s):
                de = math.hypot((x - ex) / (0.023 * s), (z - 0.014 * s) / (0.015 * s))
                if de < 1.0:
                    y += 0.015 * s * math.cos(de * math.pi * 0.5)
            # Defined brow bone above eyes
            if 0.024 * s < z < 0.045 * s and abs(x) < 0.062 * s:
                y -= 0.008 * s * math.cos((abs(x) / (0.062 * s)) * math.pi * 0.5)
            # Sculpted nose bridge + bulbous tip + subtle nostril wings
            if abs(x) < 0.018 * s and -0.036 * s < z < 0.022 * s:
                nz = (z + 0.036 * s) / (0.058 * s)
                y -= 0.027 * s * (1.0 - 0.52 * nz) * math.cos((abs(x) / (0.018 * s)) * math.pi * 0.5)
            if abs(x) < 0.024 * s and -0.040 * s < z < -0.024 * s:
                y -= 0.008 * s * math.cos((abs(x) / (0.024 * s)) * math.pi * 0.5)
            # Subtle cheekbones
            for cx in (-0.054 * s, 0.054 * s):
                dc = math.hypot((x - cx) / (0.030 * s), (z + 0.012 * s) / (0.022 * s))
                if dc < 1.0:
                    y -= 0.007 * s * math.cos(dc * math.pi * 0.5)
            # Sculpted 3D Upper & Lower Lips
            if abs(x) < 0.034 * s and -0.072 * s < z < -0.048 * s:
                lx = math.cos((abs(x) / (0.034 * s)) * math.pi * 0.5)
                lip_profile = math.sin(((z + 0.072 * s) / (0.024 * s)) * math.pi)
                y -= 0.011 * s * lx * lip_profile
        v.co = Vector((x, y, z + 1.640 * s))

    head.data.materials.append(face_mat)
    uv = head.data.uv_layers.active or head.data.uv_layers.new(name="UVMap")
    for poly in head.data.polygons:
        for li in poly.loop_indices:
            co = head.data.vertices[head.data.loops[li].vertex_index].co
            u = 0.5 + (co.x / (0.205 * s))
            w = 0.5 + ((co.z - 1.640 * s) / (0.260 * s))
            uv.data[li].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, w)))
    head.data.polygons.foreach_set("use_smooth", [True] * len(head.data.polygons))

    # Neck + Sculpted Ears
    bm_ne = bmesh.new()
    add_limb_tube(bm_ne, (0, 0.008 * s, 1.425 * s), (0, 0.006 * s, 1.545 * s), 0.056 * s, 0.050 * s, segs=18)
    for sx in (-1.0, 1.0):
        ear = bmesh.ops.create_uvsphere(bm_ne, u_segments=14, v_segments=10, radius=0.022 * s)
        for v in ear["verts"]:
            v.co = Vector((v.co.x * 0.40 + sx * 0.089 * s, v.co.y * 0.72 + 0.006 * s, v.co.z * 1.48 + 1.630 * s))
    neck_ears = create_obj("Dale_NeckEars", bm_ne, skin_plain, bevel_w=0.0, smooth=True)

    # 2. DALE_EYES (Real separate glossy 3D eyeballs + eyelids!)
    bm_sc, bm_ir, bm_pu, bm_ld = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    for sx in (-1.0, 1.0):
        ec = Vector((sx * 0.032 * s, -0.086 * s, 1.652 * s))
        for bm_t, rad, dy in ((bm_sc, 0.0125 * s, 0.0), (bm_ir, 0.0068 * s, -0.0085 * s), (bm_pu, 0.0036 * s, -0.0112 * s)):
            sp = bmesh.ops.create_uvsphere(bm_t, u_segments=14, v_segments=10, radius=rad)
            for v in sp["verts"]:
                v.co += ec + Vector((0, dy, 0))
        # Subtle upper eyelid hood (melancholic heavy-lidded gaze!)
        ld = bmesh.ops.create_uvsphere(bm_ld, u_segments=14, v_segments=10, radius=0.0145 * s)
        for v in ld["verts"]:
            if v.co.z < 0.001 * s:
                v.co.z = 0.001 * s
            v.co += ec + Vector((0, -0.001 * s, 0.002 * s))
    eyes_parts = [
        create_obj("Dale_EyeSclera", bm_sc, sclera_m, bevel_w=0.0, smooth=True),
        create_obj("Dale_EyeIris", bm_ir, iris_m, bevel_w=0.0, smooth=True),
        create_obj("Dale_EyePupil", bm_pu, pupil_m, bevel_w=0.0, smooth=True),
        create_obj("Dale_Eyelids", bm_ld, skin_plain, bevel_w=0.0, smooth=True),
    ]

    # 3. DALE_EYEBROWS (Separate 3D curved dark eyebrows!)
    bm_eb = bmesh.new()
    for sx in (-1.0, 1.0):
        eb_pts = [
            (sx * 0.012 * s, -0.098 * s, 1.674 * s),
            (sx * 0.032 * s, -0.096 * s, 1.679 * s),
            (sx * 0.054 * s, -0.085 * s, 1.672 * s),
        ]
        add_limb_tube(bm_eb, eb_pts[0], eb_pts[1], 0.0052 * s, 0.0048 * s, segs=8)
        add_limb_tube(bm_eb, eb_pts[1], eb_pts[2], 0.0048 * s, 0.0030 * s, segs=8)
    eyebrows = create_obj("Dale_Eyebrows", bm_eb, hair_mat, bevel_w=0.0, smooth=True)

    # 4. DALE_HAIR (Smooth organic 1960s side-parted hair — Smooth + Subsurf eliminates stair-stepping!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=44, ring_count=28, radius=0.111 * s, location=(0, 0, 0))
    hair = bpy.context.active_object
    hair.name = "Dale_Hair"
    bm_h = bmesh.new()
    bm_h.from_mesh(hair.data)
    to_del = []
    for f in bm_h.faces:
        c = f.calc_center_median()
        if c.y < -0.015 * s and c.z < (0.048 + 0.016 * (abs(c.x) / (0.09 * s))) * s:
            to_del.append(f)
        elif c.z < -0.046 * s:
            to_del.append(f)
    bmesh.ops.delete(bm_h, geom=to_del, context="FACES")
    for v in bm_h.verts:
        v.co.x *= 0.89
        v.co.y = v.co.y * 1.08 + 0.008 * s
        ridge = 0.010 * s if (v.co.z > 0.045 * s and v.co.x > -0.025 * s) else 0.0
        v.co.z = v.co.z * 1.22 + 1.648 * s + ridge
    bm_h.to_mesh(hair.data)
    bm_h.free()
    # Smooth jagged border edges into organic sculpted hairline BEFORE Solidify + Subsurf!
    sm_h = hair.modifiers.new("SmoothBorder", "SMOOTH")
    sm_h.factor = 0.65
    sm_h.iterations = 6
    sol = hair.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012 * s
    bpy.context.view_layer.objects.active = hair
    hair.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sm_h.name)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    hair.select_set(False)
    apply_subsurf(hair, levels=1)
    hair.data.materials.append(hair_mat)

    # 5. DALE_MUSTACHE (Smooth continuous sculpted mustache arch over upper lip!)
    bm_ms = bmesh.new()
    add_lofted_tube(bm_ms, [
        ((-0.042 * s, -0.080 * s, 1.572 * s), 0.006 * s, 0.006 * s),
        ((-0.032 * s, -0.092 * s, 1.586 * s), 0.008 * s, 0.008 * s),
        ((-0.015 * s, -0.102 * s, 1.594 * s), 0.009 * s, 0.009 * s),
        (( 0.000 * s, -0.105 * s, 1.595 * s), 0.008 * s, 0.008 * s),
        (( 0.015 * s, -0.102 * s, 1.594 * s), 0.009 * s, 0.009 * s),
        (( 0.032 * s, -0.092 * s, 1.586 * s), 0.008 * s, 0.008 * s),
        (( 0.042 * s, -0.080 * s, 1.572 * s), 0.006 * s, 0.006 * s),
    ], segs=12)
    mustache = create_obj("Dale_Mustache", bm_ms, beard_mat, bevel_w=0.0, smooth=True)
    apply_subsurf(mustache, levels=1)

    # 6. DALE_BEARD (Smooth sculpted full trimmed beard — Smooth + Subsurf removes blocky cheek edge!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=44, ring_count=28, radius=0.106 * s, location=(0, 0, 0))
    beard = bpy.context.active_object
    beard.name = "Dale_Beard"
    bm_bd = bmesh.new()
    bm_bd.from_mesh(beard.data)
    for v in bm_bd.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        z *= 1.25
        y *= 1.06
        x *= 0.875
        if z < -0.018 * s:
            t = min(1.0, (-z - 0.018 * s) / (0.115 * s))
            x *= (1.0 - 0.30 * t)
            if y < 0:
                y -= 0.014 * s * (1.0 - min(1.0, abs(x) / (0.078 * s))) * t
        v.co = Vector((x, y, z + 1.638 * s))

    del_faces = []
    for f in bm_bd.faces:
        c = f.calc_center_median()
        z_rel = c.z - 1.638 * s
        cheek_line = -0.048 * s + (abs(c.x) ** 1.3) * 0.42
        is_mouth_hole = (abs(c.x) < 0.030 * s and -0.068 * s < z_rel < -0.044 * s and c.y < -0.07 * s)
        if z_rel > cheek_line or c.y > 0.012 * s or is_mouth_hole:
            del_faces.append(f)
    bmesh.ops.delete(bm_bd, geom=del_faces, context="FACES")
    bm_bd.to_mesh(beard.data)
    bm_bd.free()
    sm_b = beard.modifiers.new("SmoothBeard", "SMOOTH")
    sm_b.factor = 0.65
    sm_b.iterations = 7
    sol_b = beard.modifiers.new("Solidify", "SOLIDIFY")
    sol_b.thickness = 0.008 * s
    sol_b.offset = 1.0
    bpy.context.view_layer.objects.active = beard
    beard.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sm_b.name)
    bpy.ops.object.modifier_apply(modifier=sol_b.name)
    beard.select_set(False)
    apply_subsurf(beard, levels=1)
    beard.data.materials.append(beard_mat)

    return {
        "head_skin": [head, neck_ears],
        "eyes": eyes_parts,
        "eyebrows": [eyebrows],
        "hair": [hair],
        "mustache": [mustache],
        "beard": [beard],
    }


# ==============================================================================
# MR. CROW — SEPARATE 3D FLUFFY HEAD, LONG DUAL BEAK, BIG EYES, NECK PLUMAGE
# ==============================================================================
def build_crow_modular_head_parts(tex_dir, s):
    plumage_mat = make_image_mat("Crow_PlumageV3", os.path.join(tex_dir, "crow_plumage_v3.png"), roughness=0.80, spec=0.22)
    beak_mat = make_fabric_mat("Crow_BeakMat", (0.14, 0.145, 0.16), (0.055, 0.058, 0.068), roughness=0.38, bump_scale=35.0, bump_str=0.05)
    eyelid_m = make_simple_mat("Crow_Eyelid", (0.035, 0.038, 0.044), roughness=0.72)
    iris_m = make_simple_mat("Crow_PaleIris", (0.76, 0.78, 0.80), roughness=0.14, spec=0.75, emission_srgb=(0.76, 0.78, 0.80), emission_strength=0.45)
    pupil_m = make_simple_mat("Crow_BlackPupil", (0.01, 0.01, 0.015), roughness=0.08)

    # 1. CROW_HEAD (Full characterful fluffy black raven head matching Reference Image 2!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=0.128 * s, location=(0, 0, 0))
    head = bpy.context.active_object
    head.name = "Crow_Head"
    for v in head.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Slightly larger, fluffier painterly crow silhouette like official Paradox poster!
        x *= 0.88
        y *= 1.15
        z *= 0.96
        # Fluffy cheek & nape feather fullness
        fluff = 0.005 * s * math.sin(x * 75.0) * math.cos(y * 65.0 + z * 80.0)
        if y > 0.02 * s:
            y += 0.018 * s * (1.0 - abs(z) / (0.13 * s))
        v.co = Vector((x + fluff, y + fluff, z + 1.638 * s + fluff))
    head.data.materials.append(plumage_mat)
    head.data.polygons.foreach_set("use_smooth", [True] * len(head.data.polygons))

    # 2. CROW_NECK_PLUMAGE (Soft organic tapered fluffy feather neck merging smoothly from head into white collar!)
    bm_np = bmesh.new()
    neck_secs = [
        ((0,  0.004 * s, 1.448 * s), 0.078 * s, 0.076 * s),  # Tucks cleanly into white collar!
        ((0,  0.006 * s, 1.485 * s), 0.094 * s, 0.092 * s),  # Soft lower throat fullness
        ((0,  0.008 * s, 1.530 * s), 0.104 * s, 0.108 * s),  # Fluffy mid-neck plumage
        ((0,  0.010 * s, 1.585 * s), 0.108 * s, 0.118 * s),  # Blends seamlessly into raven skull
    ]
    add_lofted_tube(bm_np, neck_secs, segs=28)
    for v in bm_np.verts:
        # Soft organic feathered ripple (NO spiky cones!)
        rip = 0.0045 * s * math.sin(math.atan2(v.co.y, v.co.x) * 9.0 + v.co.z * 55.0)
        v.co.x += rip
        v.co.y += rip
    neck_plumage = create_obj("Crow_NeckPlumage", bm_np, plumage_mat, bevel_w=0.0, smooth=True)
    apply_subsurf(neck_plumage, levels=1)

    # 3. CROW_BEAK (Iconic long strong dual-mandible raven beak pointing forward!)
    bm_bk = bmesh.new()
    # Upper mandible (strong tall base tapering cleanly to sharp dark tip)
    u_secs = [
        ((0, -0.102 * s, 1.632 * s), 0.044 * s, 0.040 * s),
        ((0, -0.165 * s, 1.630 * s), 0.034 * s, 0.032 * s),
        ((0, -0.235 * s, 1.622 * s), 0.021 * s, 0.022 * s),
        ((0, -0.300 * s, 1.608 * s), 0.009 * s, 0.011 * s),
        ((0, -0.332 * s, 1.598 * s), 0.002 * s, 0.003 * s),
    ]
    rings = []
    for (cx, cy, cz), rx, rz in u_secs:
        ring = []
        for k in range(16):
            ang = k * (math.tau / 16)
            dz = math.sin(ang) * rz
            if dz < 0:
                dz *= 0.18  # Crisp flat mouth seam!
            ring.append(bm_bk.verts.new((cx + math.cos(ang) * rx, cy, cz + dz)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(16):
            kn = (k + 1) % 16
            bm_bk.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm_bk.faces.new(list(reversed(rings[0])))
    bm_bk.faces.new(rings[-1])

    # Lower mandible (distinct lower jaw below the crisp mouth seam)
    l_secs = [
        ((0, -0.105 * s, 1.608 * s), 0.036 * s, 0.020 * s),
        ((0, -0.175 * s, 1.608 * s), 0.026 * s, 0.016 * s),
        ((0, -0.245 * s, 1.605 * s), 0.014 * s, 0.011 * s),
        ((0, -0.296 * s, 1.600 * s), 0.004 * s, 0.005 * s),
    ]
    l_rings = []
    for (cx, cy, cz), rx, rz in l_secs:
        ring = []
        for k in range(14):
            ang = k * (math.tau / 14)
            ring.append(bm_bk.verts.new((cx + math.cos(ang) * rx, cy, cz + math.sin(ang) * rz)))
        l_rings.append(ring)
    for i in range(len(l_rings) - 1):
        for k in range(14):
            kn = (k + 1) % 14
            bm_bk.faces.new((l_rings[i][k], l_rings[i][kn], l_rings[i + 1][kn], l_rings[i + 1][k]))
    bm_bk.faces.new(list(reversed(l_rings[0])))
    bm_bk.faces.new(l_rings[-1])
    bmesh.ops.recalc_face_normals(bm_bk, faces=bm_bk.faces)
    beak = create_obj("Crow_Beak", bm_bk, beak_mat, bevel_w=0.0, smooth=True)

    # 4. CROW_EYES (Large round expressive pale-gray iris + crisp dark pupil + dark eye ring!)
    bm_er, bm_ei, bm_ep = bmesh.new(), bmesh.new(), bmesh.new()
    for sx in (-1.0, 1.0):
        pos = Vector((sx * 0.072 * s, -0.088 * s, 1.662 * s))
        for bm_t, rad, off in (
            (bm_er, 0.024 * s, Vector((-sx * 0.004 * s, 0.004 * s, 0))),
            (bm_ei, 0.019 * s, Vector((sx * 0.002 * s, -0.003 * s, 0))),
            (bm_ep, 0.0095 * s, Vector((sx * 0.009 * s, -0.012 * s, 0))),
        ):
            sp = bmesh.ops.create_uvsphere(bm_t, u_segments=16, v_segments=12, radius=rad)
            for v in sp["verts"]:
                v.co += pos + off
    eyes_parts = [
        create_obj("Crow_EyeRings", bm_er, eyelid_m, bevel_w=0.0, smooth=True),
        create_obj("Crow_EyeIris", bm_ei, iris_m, bevel_w=0.0, smooth=True),
        create_obj("Crow_EyePupils", bm_ep, pupil_m, bevel_w=0.0, smooth=True),
    ]

    return {
        "head": [head],
        "beak": [beak],
        "eyes": eyes_parts,
        "neck_plumage": [neck_plumage],
    }


def build_armature(name, total_h):
    s = total_h / 1.80
    arm_data = bpy.data.armatures.new(f"{name}_Data")
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_b(bn, h, t, p=None):
        b = eb.new(bn)
        b.head = Vector(h) * s
        b.tail = Vector(t) * s
        if p:
            b.parent = eb[p]

    add_b("Root", (0, 0, 0.0), (0, 0, 0.16))
    add_b("Pelvis", (0, 0, 0.88), (0, 0, 1.04), "Root")
    add_b("Spine", (0, 0, 1.04), (0, 0, 1.38), "Pelvis")
    add_b("Neck", (0, 0, 1.38), (0, 0, 1.50), "Spine")
    add_b("Head", (0, 0, 1.50), (0, 0, 1.78), "Neck")
    for side, sx in (("L", -1.0), ("R", 1.0)):
        add_b(f"Shoulder_{side}", (sx * 0.06, 0, 1.35), (sx * 0.22, 0, 1.32), "Spine")
        add_b(f"UpperArm_{side}", (sx * 0.22, 0, 1.32), (sx * 0.328, 0.015, 1.075), f"Shoulder_{side}")
        add_b(f"ForeArm_{side}", (sx * 0.328, 0.015, 1.075), (sx * 0.394, -0.029, 0.828), f"UpperArm_{side}")
        add_b(f"Thigh_{side}", (sx * 0.096, 0, 0.86), (sx * 0.102, -0.004, 0.47), "Pelvis")
        add_b(f"Shin_{side}", (sx * 0.102, -0.004, 0.47), (sx * 0.105, 0.004, 0.06), f"Thigh_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def export_and_render_character(asset_id, part_dict, rig_name, total_h, config, godot_dir, render_dir):
    parts_dir = os.path.join(godot_dir, "parts", asset_id)
    os.makedirs(parts_dir, exist_ok=True)
    mob = config.get("mobile_export", {})

    # 1. Export EVERY SINGLE PART as its own clean GLB!
    all_meshes = []
    exported_parts = {}
    for pname, objs in part_dict.items():
        all_meshes.extend(objs)
        out_p = os.path.join(parts_dir, f"{asset_id}_{pname}.glb")
        kb = export_mobile_glb(objs, out_p, image_format=mob.get("image_format", "JPEG"), jpeg_quality=int(mob.get("jpeg_quality", 88)))
        exported_parts[pname] = {"glb": out_p, "kb": kb, "tris": count_triangles(objs)}

    # 2. Rig with 15-bone Armature & export complete assembled GLB
    arm = build_armature(rig_name, total_h)
    for m in all_meshes:
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        try:
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        except Exception:
            bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")

    godot_out = os.path.join(godot_dir, f"{asset_id}.glb")
    glb_kb = export_mobile_glb([arm] + all_meshes, godot_out, image_format=mob.get("image_format", "JPEG"), jpeg_quality=int(mob.get("jpeg_quality", 88)))

    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(all_meshes)
    total_tris = count_triangles(all_meshes)
    engine_str = configure_cycles_optix_agx(config)
    pivot, cam = setup_rusty_lake_studio(min_v, max_v, lens_mm=54.0)

    # Full-body beauty preview + 360 turntable MP4
    preview_png, turntable_mp4 = render_preview_and_turntable(pivot, render_dir, asset_id, config, skip_turntable=False)

    # Front-3/4 & Side-3/4 Portrait Close-ups so face, beard, mustache, beak, lapels & bow tie are crystal clear!
    s = total_h / 1.80
    scene = bpy.context.scene
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 1280

    pivot.location = Vector((0.0, -0.02 * s, 1.52 * s))
    pivot.rotation_euler = (0.0, 0.0, 0.0)
    cam.location = Vector((0.28 * s, -0.82 * s, 0.05 * s))
    closeup_png = os.path.join(render_dir, f"{asset_id}_closeup.png")
    scene.render.filepath = closeup_png
    bpy.ops.render.render(write_still=True)

    # Side 3/4 profile close-up (great for inspecting beard, nose & Mr. Crow's long beak!)
    cam.location = Vector((0.68 * s, -0.52 * s, 0.04 * s))
    profile_png = os.path.join(render_dir, f"{asset_id}_profile.png")
    scene.render.filepath = profile_png
    bpy.ops.render.render(write_still=True)

    dims = max_v - min_v
    report = {
        "asset_id": asset_id,
        "generator": "blender_5_3_modular_v3",
        "engine": engine_str,
        "total_triangles": total_tris,
        "glb_size_kb": glb_kb,
        "modular_parts_count": len(exported_parts),
        "modular_parts": exported_parts,
        "dimensions_m": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "preview_png": os.path.abspath(preview_png),
        "closeup_png": os.path.abspath(closeup_png),
        "profile_png": os.path.abspath(profile_png),
        "turntable_mp4": os.path.abspath(turntable_mp4),
        "godot_glb": os.path.abspath(godot_out),
    }
    with open(os.path.join(render_dir, f"{asset_id}_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"[CHARACTER V3 DONE] {asset_id}: {total_tris} tris | {glb_kb} KB | {len(exported_parts)} separate modular GLBs")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    p.add_argument("--tex-dir", required=True)
    p.add_argument("--godot-dir", required=True)
    p.add_argument("--renders-dir", required=True)
    args = p.parse_args(argv)
    config = load_pipeline_config(args.config)

    # ==========================================================================
    # 1. DETECTIVE DALE VANDERMEER (12 Separate Parts — Paradox Camel-Ochre Suit!)
    # ==========================================================================
    reset_scene()
    s_d = 1.0
    ochre_suit = make_fabric_mat("Dale_CamelOchreWool", (0.51, 0.35, 0.17), (0.34, 0.22, 0.10), roughness=0.86, bump_scale=55.0, bump_str=0.08)
    cream_shirt = make_fabric_mat("Dale_CreamShirt", (0.85, 0.81, 0.72), (0.76, 0.72, 0.63), roughness=0.82, bump_scale=80.0, bump_str=0.03)
    black_tie = make_fabric_mat("Dale_BlackTie", (0.06, 0.06, 0.07), (0.03, 0.03, 0.035), roughness=0.48, bump_scale=95.0, bump_str=0.04)
    horn_btn = make_simple_mat("Dale_HornBtn", (0.14, 0.09, 0.05), roughness=0.35)
    skin_hand = make_simple_mat("Dale_HandSkin", (0.76, 0.65, 0.56), roughness=0.76)
    shoe_d = make_simple_mat("Dale_LeatherShoe", (0.09, 0.06, 0.04), roughness=0.34, spec=0.52)
    sole_d = make_simple_mat("Dale_ShoeSole", (0.15, 0.10, 0.06), roughness=0.78)

    dale_parts = build_dale_modular_head_parts(args.tex_dir, s_d)
    dale_parts["jacket"] = build_seamless_jacket("Dale", s_d, ochre_suit, horn_btn, pocket_sq_mat=ochre_suit)
    dale_parts["shirt"] = build_curved_shirt("Dale", s_d, cream_shirt)
    dale_parts["tie"] = build_necktie("Dale", s_d, black_tie)
    dale_parts["hands"] = build_hands("Dale", s_d, skin_hand)
    dale_parts["trousers"] = build_trousers("Dale", s_d, ochre_suit)
    dale_parts["shoes"] = build_shoes("Dale", s_d, shoe_d, sole_d)

    export_and_render_character(
        "dale_vandermeer_bust", dale_parts, "Dale_Rig", 1.80, config,
        args.godot_dir, os.path.join(args.renders_dir, "dale_vandermeer_bust")
    )

    # ==========================================================================
    # 2. MR. CROW (11 Separate Parts — Brown-Gray Tweed + Silver Vest + WHITE BOW TIE!)
    # ==========================================================================
    reset_scene()
    s_c = 1.85 / 1.80
    tweed_suit = make_fabric_mat("Crow_BrownGrayTweed", (0.25, 0.22, 0.19), (0.14, 0.12, 0.105), roughness=0.88, bump_scale=65.0, bump_str=0.11)
    silver_vest = make_fabric_mat("Crow_SilverGrayVest", (0.56, 0.55, 0.52), (0.42, 0.41, 0.39), roughness=0.82, bump_scale=75.0, bump_str=0.06)
    white_shirt = make_fabric_mat("Crow_WhiteShirt", (0.87, 0.85, 0.80), (0.78, 0.76, 0.71), roughness=0.80, bump_scale=85.0, bump_str=0.03)
    white_bow = make_fabric_mat("Crow_WhiteBowTie", (0.90, 0.88, 0.84), (0.80, 0.78, 0.74), roughness=0.70, bump_scale=95.0, bump_str=0.03)
    dark_btn = make_simple_mat("Crow_DarkBtn", (0.12, 0.11, 0.10), roughness=0.35)
    ash_hand = make_simple_mat("Crow_AshGrayHands", (0.36, 0.35, 0.39), roughness=0.78)
    shoe_c = make_simple_mat("Crow_BlackShoe", (0.045, 0.045, 0.05), roughness=0.30, spec=0.58)
    sole_c = make_simple_mat("Crow_ShoeSole", (0.10, 0.08, 0.06), roughness=0.78)

    crow_parts = build_crow_modular_head_parts(args.tex_dir, s_c)
    crow_parts["jacket"] = build_seamless_jacket("MrCrow", s_c, tweed_suit, dark_btn, pocket_sq_mat=None)
    crow_parts["waistcoat"] = build_silver_waistcoat("MrCrow", s_c, silver_vest, dark_btn)
    crow_parts["shirt"] = build_curved_shirt("MrCrow", s_c, white_shirt)
    crow_parts["bowtie"] = build_white_bowtie("MrCrow", s_c, white_bow)
    crow_parts["hands"] = build_hands("MrCrow", s_c, ash_hand)
    crow_parts["trousers"] = build_trousers("MrCrow", s_c, tweed_suit)
    crow_parts["shoes"] = build_shoes("MrCrow", s_c, shoe_c, sole_c)

    export_and_render_character(
        "mr_crow_figure", crow_parts, "MrCrow_Rig", 1.85, config,
        args.godot_dir, os.path.join(args.renders_dir, "mr_crow_figure")
    )


if __name__ == "__main__":
    main()
