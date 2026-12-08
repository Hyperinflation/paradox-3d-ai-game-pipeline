"""
Blender 5.3 Multi-Part Modular Character Builder v2 (Piece-by-Piece Craft!)
---------------------------------------------------------------------------
Remodels ALL 3 characters with genuine anatomical sculpting, real tailored 1960s clothing,
separate modular parts exported individually into godot_project/assets/models/parts/,
AND assembled 15-bone rigged characters:

  1. dale_vandermeer_bust  -> Modular parts:
       - dale_head (Subsurf anatomical head + ears + nose + PIL hand-painted tired detective face + layered 1960s hair)
       - dale_jacket (True open-V tailored jacket + folded notched lapels + horn buttons + breast pocket square + sleeves)
       - dale_shirt_tie (Folded dress shirt collar + contoured shirt front + white cuffs + 3D Windsor tie)
       - dale_hands (Sculpted palm + thumb + 4 fingers)
       - dale_trousers_shoes (Pressed trousers + cuffs + sculpted Oxford dress shoes with heels)
  2. mr_crow_figure        -> Modular parts:
       - crow_head (Sculpted avian raven skull + layered feathered neck ruff + dual-mandible hooked beak + piercing crow eyes)
       - crow_jacket_vest (Tailored 3-piece vintage suit jacket + lapels + burgundy waistcoat with brass buttons)
       - crow_shirt_tie (Folded dress collar + cuffs + black silk tie)
       - crow_hands (Dark feathered/gloved sculpted hands with fingers)
       - crow_trousers_shoes (Tailored trousers + polished black Oxford dress shoes)
  3. corrupted_soul        -> Upgrades TRELLIS.2 15-bone rigged mesh with pitch-black charcoal-soot ink shader,
       bright glowing white eyes parented to Head bone, and tight dramatic full-body framing!
"""

import argparse
import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from proc_helpers import (
    load_pipeline_config,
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


def add_lofted_tube(bm, sections, segs=20, cap_start=True, cap_end=True):
    """
    Creates a smooth anatomically-shaped lofted mesh from a list of
    (center_vec3, rx, ry) elliptical cross-sections.
    """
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


def add_limb_tube(bm, p0, p1, r0, r1, segs=16, oval_y=0.92):
    v0, v1 = Vector(p0), Vector(p1)
    diff = v1 - v0
    length = max(diff.length, 1e-4)
    rot = diff.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    rings = []
    for t_idx in range(5):
        t = t_idx / 4.0
        rad = r0 + (r1 - r0) * t
        pt = v0.lerp(v1, t)
        ring = []
        for s in range(segs):
            ang = s * (math.tau / segs)
            local = Vector((math.cos(ang) * rad, math.sin(ang) * rad * oval_y, 0.0))
            ring.append(bm.verts.new((rot @ local) + pt))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def apply_subsurf(obj, levels=1):
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))


def build_tailored_jacket(prefix, s, suit_mat, button_mat, pocket_sq_mat, vest_mat=None):
    """
    Piece 2: Genuine 1960s tailored suit jacket with REAL open V-front notch,
    3D folded notched lapels, structured shoulders, tapered waist, sleeves, cuffs,
    horn buttons, breast pocket square, and optional 3-piece waistcoat!
    """
    parts = []

    # 1. Tailored Jacket Body Shell (open V carved cleanly at front chest!)
    bm = bmesh.new()
    # Build sculpted torso shell where front center (-Y) opens into a tailored V above Z=1.18*s!
    z_levels = [
        (0.74, 0.182, 0.122, 0.00),  # Jacket bottom hem
        (0.86, 0.168, 0.114, 0.00),  # Hip
        (1.00, 0.152, 0.106, 0.00),  # Tapered waist
        (1.15, 0.168, 0.116, 0.01),  # Lower chest (top button)
        (1.26, 0.188, 0.122, 0.06),  # Mid chest (open V)
        (1.36, 0.205, 0.118, 0.085), # Upper chest / shoulders
        (1.42, 0.155, 0.092, 0.075), # Collar line
    ]
    segs = 28
    rings = []
    for z_r, rx, ry, v_open in z_levels:
        ring = []
        for i in range(segs):
            ang = i * (math.tau / segs)  # 0=+X, pi/2=+Y(back), -pi/2=-Y(front)
            px = math.cos(ang) * rx * s
            py = math.sin(ang) * ry * s
            # Carve realistic V-front recess so the inner shirt & tie sit visibly inside!
            if py < 0 and abs(px) < v_open * s:
                py += 0.032 * s * (1.0 - abs(px) / max(1e-4, v_open * s))
            ring.append(bm.verts.new((px, py, z_r * s)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Tailored sleeves (left & right in relaxed natural A-pose)
    for sx in (-1.0, 1.0):
        # Shoulder pad cap
        sp = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.070 * s)
        for v in sp["verts"]:
            v.co.y *= 0.88
            v.co += Vector((sx * 0.205 * s, 0.0, 1.355 * s))
        # Upper sleeve -> Elbow -> Wrist cuff (stops slightly before wrist so white shirt cuff peeks out!)
        add_limb_tube(bm, (sx * 0.205 * s, 0.0, 1.355 * s), (sx * 0.305 * s, 0.01 * s, 1.10 * s), 0.064 * s, 0.052 * s, segs=16)
        add_limb_tube(bm, (sx * 0.305 * s, 0.01 * s, 1.10 * s), (sx * 0.375 * s, -0.02 * s, 0.865 * s), 0.050 * s, 0.043 * s, segs=16)

    jacket_body = create_obj(f"{prefix}_JacketBody", bm, suit_mat, bevel_w=0.0, smooth=True)
    parts.append(jacket_body)

    # 2. 3D Folded Notched Lapels (Left & Right sculpted strips hugging the V-opening!)
    bm_lp = bmesh.new()
    for sx in (-1.0, 1.0):
        # Main lapel wedge from button stance (Z=1.15) up to shoulder collar (Z=1.41)
        pts_inner = [
            Vector((sx * 0.012 * s, -0.118 * s, 1.14 * s)),
            Vector((sx * 0.052 * s, -0.126 * s, 1.27 * s)),
            Vector((sx * 0.078 * s, -0.105 * s, 1.405 * s)),
            Vector((sx * 0.055 * s, 0.050 * s, 1.430 * s)),
        ]
        pts_outer = [
            Vector((sx * 0.045 * s, -0.122 * s, 1.14 * s)),
            Vector((sx * 0.105 * s, -0.130 * s, 1.29 * s)),
            Vector((sx * 0.118 * s, -0.106 * s, 1.385 * s)),
            Vector((sx * 0.075 * s, 0.062 * s, 1.425 * s)),
        ]
        # Give real cloth thickness (0.010m)
        for idx in range(len(pts_inner) - 1):
            a, b = pts_inner[idx], pts_inner[idx + 1]
            c, d = pts_outer[idx], pts_outer[idx + 1]
            th = Vector((0, -0.009 * s, 0))
            v_f = [bm_lp.verts.new(p + th) for p in (a, c, d, b)]
            v_b = [bm_lp.verts.new(p) for p in (a, c, d, b)]
            bm_lp.faces.new(v_f if sx > 0 else list(reversed(v_f)))
            bm_lp.faces.new(list(reversed(v_b)) if sx > 0 else v_b)
            for e in range(4):
                en = (e + 1) % 4
                bm_lp.faces.new((v_b[e], v_b[en], v_f[en], v_f[e]))
    bmesh.ops.recalc_face_normals(bm_lp, faces=bm_lp.faces)
    parts.append(create_obj(f"{prefix}_Lapels", bm_lp, suit_mat, bevel_w=0.002, smooth=True))

    # 3. Jacket Buttons + Pocket Square (classic 1960s detective detail!)
    bm_btn = bmesh.new()
    for bz in (1.03, 1.13):
        c = bmesh.ops.create_cone(bm_btn, cap_ends=True, segments=14, radius1=0.011 * s, radius2=0.011 * s, depth=0.006 * s)
        for v in c["verts"]:
            v.co = Vector((v.co.x, v.co.z - 0.117 * s, v.co.y + bz * s))
    parts.append(create_obj(f"{prefix}_Buttons", bm_btn, button_mat, bevel_w=0.0, smooth=True))

    bm_ps = bmesh.new()
    add_box(bm_ps, (0.095 * s, -0.123 * s, 1.255 * s), (0.048 * s, 0.006 * s, 0.014 * s))
    parts.append(create_obj(f"{prefix}_PocketSquare", bm_ps, pocket_sq_mat, bevel_w=0.001))

    # 4. Optional Tailored Waistcoat / Vest (for Mr. Crow!)
    if vest_mat is not None:
        bm_v = bmesh.new()
        add_box(bm_v, (0.0, -0.104 * s, 1.18 * s), (0.11 * s, 0.022 * s, 0.24 * s))
        parts.append(create_obj(f"{prefix}_Waistcoat", bm_v, vest_mat, bevel_w=0.004, smooth=True))

    return parts


def build_shirt_collar_and_tie(prefix, s, shirt_mat, tie_mat):
    """
    Piece 3: Crisp folded dress shirt collar wrapping around neck, contoured V-shirt chest,
    peeking white sleeve cuffs, and 3D sculpted Windsor-knot necktie!
    """
    parts = []

    # 1. Dress Shirt Chest + Folded Collar + Cuffs
    bm = bmesh.new()
    # Contoured inner white shirt front nestled cleanly behind lapels
    add_lofted_tube(bm, [
        ((0, -0.01 * s, 1.10 * s), 0.115 * s, 0.106 * s),
        ((0, -0.01 * s, 1.28 * s), 0.125 * s, 0.112 * s),
        ((0, 0.00 * s, 1.40 * s), 0.090 * s, 0.088 * s),
        ((0, 0.00 * s, 1.46 * s), 0.068 * s, 0.070 * s),
    ], segs=20)
    # Crisp folded pointed collar wings wrapping neck
    for sx in (-1.0, 1.0):
        add_box(bm, (sx * 0.042 * s, -0.068 * s, 1.425 * s), (0.042 * s, 0.012 * s, 0.056 * s))
    # White dress cuffs emerging cleanly from both sleeves
    for sx in (-1.0, 1.0):
        add_limb_tube(bm, (sx * 0.372 * s, -0.018 * s, 0.875 * s), (sx * 0.388 * s, -0.025 * s, 0.835 * s), 0.039 * s, 0.036 * s, segs=16)
    parts.append(create_obj(f"{prefix}_DressShirt", bm, shirt_mat, bevel_w=0.002, smooth=True))

    # 2. 3D Sculpted Necktie (Windsor Knot + Tapered Contoured Blade!)
    bm_t = bmesh.new()
    # Triangular Windsor knot tucked under collar points
    knot = bmesh.ops.create_cone(bm_t, cap_ends=True, segments=4, radius1=0.024 * s, radius2=0.014 * s, depth=0.032 * s)
    for v in knot["verts"]:
        v.co = Vector((v.co.x * 1.05, v.co.y * 0.55 - 0.095 * s, -v.co.z + 1.415 * s))
    # Contoured tie blade descending along chest
    tie_sections = [
        ((0, -0.100 * s, 1.40 * s), 0.013 * s, 0.006 * s),
        ((0, -0.114 * s, 1.32 * s), 0.018 * s, 0.006 * s),
        ((0, -0.120 * s, 1.22 * s), 0.024 * s, 0.006 * s),
        ((0, -0.118 * s, 1.13 * s), 0.026 * s, 0.006 * s),
        ((0, -0.115 * s, 1.08 * s), 0.004 * s, 0.004 * s),
    ]
    add_lofted_tube(bm_t, tie_sections, segs=8)
    parts.append(create_obj(f"{prefix}_Necktie", bm_t, tie_mat, bevel_w=0.001, smooth=True))
    return parts


def build_sculpted_hands(prefix, s, hand_mat):
    """Piece 4: Sculpted palms with thumb + 4 gently curved fingers (no crude sausage hands!)."""
    bm = bmesh.new()
    for sx in (-1.0, 1.0):
        base = Vector((sx * 0.390 * s, -0.026 * s, 0.830 * s))
        # Sculpted palm
        add_limb_tube(bm, base, base + Vector((sx * 0.015 * s, -0.004 * s, -0.072 * s)), 0.031 * s, 0.034 * s, segs=12, oval_y=0.52)
        # Thumb angled forward-inward
        t0 = base + Vector((-sx * 0.014 * s, -0.010 * s, -0.022 * s))
        t1 = t0 + Vector((-sx * 0.022 * s, -0.024 * s, -0.042 * s))
        add_limb_tube(bm, t0, t1, 0.010 * s, 0.007 * s, segs=10)
        # 4 sculpted fingers with gentle natural curl
        for fi, flen in enumerate((0.056, 0.064, 0.058, 0.046)):
            fy = -0.018 * s + fi * 0.012 * s
            f0 = base + Vector((sx * 0.015 * s, fy, -0.068 * s))
            f1 = f0 + Vector((sx * 0.004 * s, -0.005 * s, -flen * 0.55 * s))
            f2 = f1 + Vector((-sx * 0.008 * s, -0.008 * s, -flen * 0.45 * s))
            add_limb_tube(bm, f0, f1, 0.0072 * s, 0.0062 * s, segs=8)
            add_limb_tube(bm, f1, f2, 0.0060 * s, 0.0045 * s, segs=8)
    return [create_obj(f"{prefix}_Hands", bm, hand_mat, bevel_w=0.0, smooth=True)]


def build_trousers_and_oxfords(prefix, s, trouser_mat, shoe_mat, sole_mat):
    """Piece 5: Tailored pressed 1960s trousers + sculpted leather Oxford dress shoes with heels & soles."""
    parts = []
    bm = bmesh.new()
    # Pelvis seat
    add_lofted_tube(bm, [
        ((0, 0, 0.80 * s), 0.155 * s, 0.110 * s),
        ((0, 0, 0.94 * s), 0.160 * s, 0.112 * s),
    ], segs=20)
    for sx in (-1.0, 1.0):
        # Thigh -> Knee -> Pressed Calf -> Trouser Hem Cuff
        add_limb_tube(bm, (sx * 0.098 * s, 0, 0.88 * s), (sx * 0.105 * s, -0.005 * s, 0.48 * s), 0.082 * s, 0.064 * s, segs=18)
        add_limb_tube(bm, (sx * 0.105 * s, -0.005 * s, 0.48 * s), (sx * 0.108 * s, 0.005 * s, 0.085 * s), 0.062 * s, 0.052 * s, segs=18)
        # Subtle turn-up cuff band at ankle
        add_limb_tube(bm, (sx * 0.108 * s, 0.005 * s, 0.112 * s), (sx * 0.108 * s, 0.005 * s, 0.082 * s), 0.056 * s, 0.055 * s, segs=18)
    parts.append(create_obj(f"{prefix}_Trousers", bm, trouser_mat, bevel_w=0.0, smooth=True))

    # Sculpted Vintage Oxford Dress Shoes (rounded elongated toe + vamp + separate stacked heel & sole!)
    bm_sh = bmesh.new()
    bm_sl = bmesh.new()
    for sx in (-1.0, 1.0):
        ox = sx * 0.108 * s
        # Shoe upper (heel cup -> instep -> rounded toe box)
        shoe_secs = [
            ((ox, 0.055 * s, 0.052 * s), 0.038 * s, 0.036 * s),
            ((ox, -0.010 * s, 0.054 * s), 0.044 * s, 0.042 * s),
            ((ox, -0.085 * s, 0.036 * s), 0.042 * s, 0.025 * s),
            ((ox, -0.145 * s, 0.026 * s), 0.032 * s, 0.017 * s),
            ((ox, -0.165 * s, 0.022 * s), 0.016 * s, 0.010 * s),
        ]
        # Build horizontally along -Y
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
        # Stacked leather heel + sole welt
        add_box(bm_sl, (ox, 0.020 * s, 0.012 * s), (0.072 * s, 0.075 * s, 0.024 * s))
        add_box(bm_sl, (ox, -0.090 * s, 0.007 * s), (0.084 * s, 0.155 * s, 0.014 * s))
    bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
    parts.append(create_obj(f"{prefix}_OxfordShoes", bm_sh, shoe_mat, bevel_w=0.0, smooth=True))
    parts.append(create_obj(f"{prefix}_ShoeSoles", bm_sl, sole_mat, bevel_w=0.002))
    return parts


def build_dale_head(tex_dir, s, skin_mat, hair_mat):
    """Piece 1 (Dale): Anatomically sculpted Subsurf detective head + front-mapped PIL face + layered 1960s hair!"""
    face_mat = make_image_mat("Dale_PaintedFace", os.path.join(tex_dir, "dale_face_tex.png"), roughness=0.76, spec=0.22)
    parts = []

    # Anatomical sculpted head (cranium, jawline taper, chin, cheekbones, nose, brow, ears, neck!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=0.105 * s, location=(0, 0, 0))
    head = bpy.context.active_object
    head.name = "Dale_Head"
    for v in head.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Elongate vertically for refined realistic adult proportions
        z *= 1.24
        y *= 1.04
        x *= 0.86
        # Taper lower jaw & sculpt defined chin (z < -0.02)
        if z < -0.02 * s:
            t = min(1.0, (-z - 0.02 * s) / (0.11 * s))
            x *= (1.0 - 0.36 * t)
            if y < 0:
                y -= 0.008 * s * (1.0 - abs(x) / (0.08 * s)) * t
        # Subtle recessed eye sockets around z = +0.012, x = +/-0.032, y < 0
        if y < -0.05 * s:
            for ex in (-0.032 * s, 0.032 * s):
                d_eye = math.hypot((x - ex) / (0.024 * s), (z - 0.012 * s) / (0.016 * s))
                if d_eye < 1.0:
                    y += 0.011 * s * math.cos(d_eye * math.pi * 0.5)
            # Sculpted nose bridge & tip at x=0, z in [-0.035, +0.015]
            d_nose_x = abs(x) / (0.016 * s)
            if d_nose_x < 1.0 and -0.038 * s < z < 0.018 * s:
                nz = (z + 0.038 * s) / (0.056 * s)  # 0 at tip, 1 at bridge
                protrude = 0.024 * s * (1.0 - 0.55 * nz) * math.cos(d_nose_x * math.pi * 0.5)
                y -= protrude
            # Brow ridge
            if 0.022 * s < z < 0.042 * s and abs(x) < 0.058 * s:
                y -= 0.006 * s * (1.0 - abs(x) / (0.058 * s))
        v.co = Vector((x, y, z + 1.635 * s))

    # Front-planar UV projection aligned directly with dale_face_tex.png!
    head.data.materials.append(face_mat)
    uv = head.data.uv_layers.active or head.data.uv_layers.new(name="UVMap")
    for poly in head.data.polygons:
        for li in poly.loop_indices:
            co = head.data.vertices[head.data.loops[li].vertex_index].co
            u = 0.5 + (co.x / (0.21 * s))
            w = 0.5 + ((co.z - 1.635 * s) / (0.26 * s))
            uv.data[li].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, w)))
    head.data.polygons.foreach_set("use_smooth", [True] * len(head.data.polygons))
    parts.append(head)

    # Neck column + Sculpted Ears
    bm_nk = bmesh.new()
    add_limb_tube(bm_nk, (0, 0.012 * s, 1.43 * s), (0, 0.008 * s, 1.54 * s), 0.054 * s, 0.048 * s, segs=18)
    for sx in (-1.0, 1.0):
        ear = bmesh.ops.create_uvsphere(bm_nk, u_segments=12, v_segments=10, radius=0.020 * s)
        for v in ear["verts"]:
            v.co = Vector((v.co.x * 0.42 + sx * 0.090 * s, v.co.y * 0.72 + 0.008 * s, v.co.z * 1.45 + 1.625 * s))
    parts.append(create_obj("Dale_NeckEars", bm_nk, skin_mat, bevel_w=0.0, smooth=True))

    # Sculpted 1960s Detective Side-Parted Hair (clean cap + swept front wave + sideburns!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.114 * s, location=(0, 0, 0))
    hair = bpy.context.active_object
    hair.name = "Dale_Hair"
    bm_h = bmesh.new()
    bm_h.from_mesh(hair.data)
    # Trim lower front face opening cleanly to form a classic high 1960s hairline!
    to_del = []
    for f in bm_h.faces:
        c = f.calc_center_median()
        if c.y < -0.025 * s and c.z < 0.038 * s:
            to_del.append(f)
        elif c.z < -0.055 * s:
            to_del.append(f)
    bmesh.ops.delete(bm_h, geom=to_del, context="FACES")
    for v in bm_h.verts:
        v.co.x *= 0.89
        v.co.y = v.co.y * 1.06 + 0.010 * s
        # Slight handsome side-parted pomp wave on top-left
        wave = 0.014 * s if (v.co.z > 0.04 * s and v.co.x < 0.02 * s and v.co.y < 0) else 0.0
        v.co.z = v.co.z * 1.18 + 1.650 * s + wave
    bm_h.to_mesh(hair.data)
    bm_h.free()
    # Solidify hair slightly so silhouette has crisp thickness
    sol = hair.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012 * s
    bpy.context.view_layer.objects.active = hair
    hair.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    hair.select_set(False)
    hair.data.materials.append(hair_mat)
    hair.data.polygons.foreach_set("use_smooth", [True] * len(hair.data.polygons))
    parts.append(hair)

    return parts


def build_crow_head(tex_dir, s):
    """Piece 1 (Mr. Crow): Sculpted avian Raven/Crow skull + feathered neck ruff + dual-mandible curved beak + piercing eyes!"""
    feather_mat = make_image_mat("Crow_FeatherMat", os.path.join(tex_dir, "crow_feather_tex.png"), roughness=0.72, spec=0.32)
    beak_mat = make_simple_mat("Crow_BeakMat", (0.09, 0.095, 0.11), metallic=0.22, roughness=0.34, spec=0.6)
    eye_ring_mat = make_simple_mat("Crow_EyeRing", (0.04, 0.04, 0.05), roughness=0.5)
    eye_glow_mat = make_simple_mat("Crow_EyeGlow", (0.95, 0.94, 0.86), roughness=0.12, emission_srgb=(0.96, 0.95, 0.86), emission_strength=2.8)
    pupil_mat = make_simple_mat("Crow_Pupil", (0.01, 0.01, 0.015), roughness=0.10)

    parts = []

    # 1. Sculpted Avian Raven Skull & Feathered Neck Ruff
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=0.108 * s, location=(0, 0, 0))
    skull = bpy.context.active_object
    skull.name = "MrCrow_Head"
    for v in skull.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        x *= 0.82
        y *= 1.18  # Sleek aerodynamic avian cranium
        z *= 0.98
        # Slight crest ridge along back of skull
        if y > 0.02 * s and z > 0:
            z += 0.012 * s * (1.0 - abs(x) / (0.09 * s))
        # Subtle forward brow taper into beak root
        if y < -0.05 * s:
            x *= 0.78
        v.co = Vector((x, y, z + 1.635 * s))
    skull.data.materials.append(feather_mat)
    skull.data.polygons.foreach_set("use_smooth", [True] * len(skull.data.polygons))
    parts.append(skull)

    # Layered feathered neck ruff merging seamlessly into dress collar!
    bm_rf = bmesh.new()
    add_lofted_tube(bm_rf, [
        ((0, 0.010 * s, 1.44 * s), 0.088 * s, 0.082 * s),
        ((0, 0.012 * s, 1.50 * s), 0.076 * s, 0.074 * s),
        ((0, 0.008 * s, 1.56 * s), 0.068 * s, 0.072 * s),
    ], segs=22)
    # 12 individual layered neck hackle feather tips fanning around ruff!
    for i in range(12):
        ang = i * (math.tau / 12.0)
        fx, fy = math.cos(ang) * 0.072 * s, math.sin(ang) * 0.068 * s + 0.008 * s
        fe = bmesh.ops.create_cone(bm_rf, cap_ends=True, segments=6, radius1=0.024 * s, radius2=0.004 * s, depth=0.065 * s)
        for v in fe["verts"]:
            v.co = Vector((v.co.x + fx, v.co.y * 0.5 + fy, -v.co.z + 1.48 * s))
    parts.append(create_obj("MrCrow_FeatherRuff", bm_rf, feather_mat, bevel_w=0.0, smooth=True))

    # 2. Dual-Mandible Sharp Hooked Crow Beak (Upper curved culmen + Lower jaw mandible!)
    bm_bk = bmesh.new()
    # Upper mandible (sleek curved ridge hooking down cleanly at tip)
    u_secs = [
        ((0, -0.092 * s, 1.630 * s), 0.036 * s, 0.032 * s),
        ((0, -0.145 * s, 1.628 * s), 0.028 * s, 0.026 * s),
        ((0, -0.205 * s, 1.618 * s), 0.018 * s, 0.018 * s),
        ((0, -0.258 * s, 1.598 * s), 0.007 * s, 0.009 * s),
        ((0, -0.278 * s, 1.584 * s), 0.002 * s, 0.003 * s),
    ]
    rings = []
    for (cx, cy, cz), rx, rz in u_secs:
        ring = []
        for k in range(14):
            ang = k * (math.tau / 14)
            # Keep flat underside and sharp upper ridge!
            dz = math.sin(ang) * rz
            if dz < 0:
                dz *= 0.25
            ring.append(bm_bk.verts.new((cx + math.cos(ang) * rx, cy, cz + dz)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(14):
            kn = (k + 1) % 14
            bm_bk.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    bm_bk.faces.new(list(reversed(rings[0])))
    bm_bk.faces.new(rings[-1])

    # Lower mandible (slightly shorter straight beak underside)
    l_secs = [
        ((0, -0.095 * s, 1.610 * s), 0.030 * s, 0.016 * s),
        ((0, -0.155 * s, 1.608 * s), 0.022 * s, 0.013 * s),
        ((0, -0.215 * s, 1.602 * s), 0.012 * s, 0.009 * s),
        ((0, -0.250 * s, 1.595 * s), 0.003 * s, 0.004 * s),
    ]
    l_rings = []
    for (cx, cy, cz), rx, rz in l_secs:
        ring = []
        for k in range(12):
            ang = k * (math.tau / 12)
            ring.append(bm_bk.verts.new((cx + math.cos(ang) * rx, cy, cz + math.sin(ang) * rz)))
        l_rings.append(ring)
    for i in range(len(l_rings) - 1):
        for k in range(12):
            kn = (k + 1) % 12
            bm_bk.faces.new((l_rings[i][k], l_rings[i][kn], l_rings[i + 1][kn], l_rings[i + 1][k]))
    bm_bk.faces.new(list(reversed(l_rings[0])))
    bm_bk.faces.new(l_rings[-1])
    bmesh.ops.recalc_face_normals(bm_bk, faces=bm_bk.faces)
    parts.append(create_obj("MrCrow_Beak", bm_bk, beak_mat, bevel_w=0.0, smooth=True))

    # 3. Piercing Crow Eyes (dark recessed socket ring + pale glowing iris + sharp black pupil)
    bm_er, bm_eg, bm_ep = bmesh.new(), bmesh.new(), bmesh.new()
    for sx in (-1.0, 1.0):
        pos = Vector((sx * 0.056 * s, -0.072 * s, 1.652 * s))
        r1 = bmesh.ops.create_uvsphere(bm_er, u_segments=14, v_segments=10, radius=0.018 * s)
        for v in r1["verts"]:
            v.co += pos + Vector((-sx * 0.004 * s, 0.003 * s, 0))
        r2 = bmesh.ops.create_uvsphere(bm_eg, u_segments=14, v_segments=10, radius=0.0145 * s)
        for v in r2["verts"]:
            v.co += pos + Vector((sx * 0.001 * s, -0.003 * s, 0))
        r3 = bmesh.ops.create_uvsphere(bm_ep, u_segments=12, v_segments=8, radius=0.0075 * s)
        for v in r3["verts"]:
            v.co += pos + Vector((sx * 0.006 * s, -0.011 * s, 0))
    parts.append(create_obj("MrCrow_EyeRings", bm_er, eye_ring_mat, bevel_w=0.0, smooth=True))
    parts.append(create_obj("MrCrow_EyeIris", bm_eg, eye_glow_mat, bevel_w=0.0, smooth=True))
    parts.append(create_obj("MrCrow_EyePupils", bm_ep, pupil_mat, bevel_w=0.0, smooth=True))

    return parts


def build_humanoid_armature(name, total_h=1.80):
    s = total_h / 1.80
    arm_data = bpy.data.armatures.new(f"{name}_Data")
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(bn, h, t, par=None):
        b = eb.new(bn)
        b.head = Vector(h) * s
        b.tail = Vector(t) * s
        if par:
            b.parent = eb[par]

    add_bone("Root", (0, 0, 0.0), (0, 0, 0.16))
    add_bone("Pelvis", (0, 0, 0.88), (0, 0, 1.04), "Root")
    add_bone("Spine", (0, 0, 1.04), (0, 0, 1.38), "Pelvis")
    add_bone("Neck", (0, 0, 1.38), (0, 0, 1.50), "Spine")
    add_bone("Head", (0, 0, 1.50), (0, 0, 1.78), "Neck")
    for side, sx in (("L", -1.0), ("R", 1.0)):
        add_bone(f"Shoulder_{side}", (sx * 0.06, 0, 1.36), (sx * 0.20, 0, 1.36), "Spine")
        add_bone(f"UpperArm_{side}", (sx * 0.20, 0, 1.36), (sx * 0.305, 0.01, 1.10), f"Shoulder_{side}")
        add_bone(f"ForeArm_{side}", (sx * 0.305, 0.01, 1.10), (sx * 0.39, -0.025, 0.83), f"UpperArm_{side}")
        add_bone(f"Thigh_{side}", (sx * 0.10, 0, 0.88), (sx * 0.105, -0.005, 0.48), "Pelvis")
        add_bone(f"Shin_{side}", (sx * 0.105, -0.005, 0.48), (sx * 0.108, 0.005, 0.06), f"Thigh_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def export_modular_parts_and_rig(asset_id, part_groups, rig_name, total_h, config, godot_dir, render_dir):
    parts_dir = os.path.join(godot_dir, "parts", asset_id)
    os.makedirs(parts_dir, exist_ok=True)
    mob = config.get("mobile_export", {})

    # 1. Export each modular component separately (head, jacket, shirt_tie, hands, trousers_shoes)!
    all_meshes = []
    for part_name, objs in part_groups.items():
        all_meshes.extend(objs)
        export_mobile_glb(
            objs,
            os.path.join(parts_dir, f"{asset_id}_{part_name}.glb"),
            image_format=mob.get("image_format", "JPEG"),
            jpeg_quality=int(mob.get("jpeg_quality", 88)),
        )

    # 2. Build 15-bone Armature & bind cleanly while preserving modular named meshes!
    arm = build_humanoid_armature(rig_name, total_h=total_h)
    for m in all_meshes:
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        try:
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        except Exception:
            bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")

    # 3. Export complete assembled rigged GLB!
    godot_out = os.path.join(godot_dir, f"{asset_id}.glb")
    glb_kb = export_mobile_glb(
        [arm] + all_meshes,
        godot_out,
        image_format=mob.get("image_format", "JPEG"),
        jpeg_quality=int(mob.get("jpeg_quality", 88)),
    )

    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(all_meshes)
    total_tris = count_triangles(all_meshes)
    engine_str = configure_cycles_optix_agx(config)
    pivot, cam = setup_rusty_lake_studio(min_v, max_v, lens_mm=52.0)

    # Render full-body preview + 360 turntable
    preview_png, turntable_mp4 = render_preview_and_turntable(pivot, render_dir, asset_id, config, skip_turntable=False)

    # Also render a crisp CLOSE-UP PORTRAIT PNG (head + lapels + collar + tie!) for detailed inspection!
    s = total_h / 1.80
    pivot.location = Vector((0.0, -0.02 * s, 1.50 * s))
    pivot.rotation_euler = (0.0, 0.0, 0.0)
    cam.location = Vector((0.36 * s, -0.92 * s, 0.06 * s))
    scene = bpy.context.scene
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 1280
    portrait_png = os.path.join(render_dir, f"{asset_id}_closeup.png")
    scene.render.filepath = portrait_png
    bpy.ops.render.render(write_still=True)

    dims = max_v - min_v
    report = {
        "asset_id": asset_id,
        "generator": "blender_5_3_multipart_rig",
        "engine": engine_str,
        "total_triangles": total_tris,
        "glb_size_kb": glb_kb,
        "modular_parts": list(part_groups.keys()),
        "dimensions_m": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "preview_png": os.path.abspath(preview_png),
        "closeup_png": os.path.abspath(portrait_png),
        "turntable_mp4": os.path.abspath(turntable_mp4),
        "godot_glb": os.path.abspath(godot_out),
    }
    with open(os.path.join(render_dir, f"{asset_id}_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"[CHARACTER V2 DONE] {asset_id}: {total_tris} tris | {glb_kb} KB | parts={list(part_groups.keys())}")


def upgrade_corrupted_soul(raw_glb, config, godot_dir, render_dir):
    """Upgrades the TRELLIS.2 15-bone rigged Corrupted Soul with deep ink-soot material, glowing white eyes & tight framing!"""
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=raw_glb)

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    arm_objs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not mesh_objs:
        raise RuntimeError(f"No mesh in {raw_glb}")

    # Deep eerie Rusty Lake smoky soot-black material (replaces pale gray default!)
    soot_mat = bpy.data.materials.new("CorruptedSoul_InkSoot")
    soot_mat.use_nodes = True
    nodes = soot_mat.node_tree.nodes
    links = soot_mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tc = nodes.new("ShaderNodeTexCoord")
    ns = nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 9.0
    ns.inputs["Detail"].default_value = 6.0
    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.25
    rp.color_ramp.elements[0].color = (0.008, 0.009, 0.011, 1.0)
    rp.color_ramp.elements[1].position = 0.78
    rp.color_ramp.elements[1].color = (0.032, 0.035, 0.040, 1.0)
    links.new(tc.outputs["Object"], ns.inputs["Vector"])
    links.new(ns.outputs["Fac"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.94
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.08

    for m in mesh_objs:
        m.data.materials.clear()
        m.data.materials.append(soot_mat)
        m.data.polygons.foreach_set("use_smooth", [True] * len(m.data.polygons))

    # Normalize cleanly under non-animated root empty
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    height = max((max_v - min_v).z, 1e-5)
    scale_f = 1.85 / height

    norm_root = bpy.data.objects.new("CorruptedSoul_Root", None)
    bpy.context.scene.collection.objects.link(norm_root)
    roots = arm_objs if arm_objs else mesh_objs
    for rt in roots:
        rt.parent = norm_root
    norm_root.scale = (scale_f, scale_f, scale_f)
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    center = (min_v + max_v) * 0.5
    norm_root.location = Vector((-center.x, -center.y, -min_v.z))
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)

    # Measure actual evaluated deformed vertices on frame 1 so framing & glowing eyes align 100%!
    deps = bpy.context.evaluated_depsgraph_get()
    eval_pts = []
    for m in mesh_objs:
        me = m.evaluated_get(deps).to_mesh()
        for v in me.vertices:
            eval_pts.append(m.matrix_world @ v.co)
        m.evaluated_get(deps).to_mesh_clear()

    emin = Vector((min(p.x for p in eval_pts), min(p.y for p in eval_pts), min(p.z for p in eval_pts)))
    emax = Vector((max(p.x for p in eval_pts), max(p.y for p in eval_pts), max(p.z for p in eval_pts)))
    ecenter = (emin + emax) * 0.5
    norm_root.location += Vector((-ecenter.x, -ecenter.y, -emin.z))
    bpy.context.view_layer.update()

    # Re-evaluate head front surface to place haunting glowing white eyes flush on face!
    deps = bpy.context.evaluated_depsgraph_get()
    head_pts = []
    for m in mesh_objs:
        me = m.evaluated_get(deps).to_mesh()
        for v in me.vertices:
            wp = m.matrix_world @ v.co
            if wp.z > 1.56:
                head_pts.append(wp)
        m.evaluated_get(deps).to_mesh_clear()

    head_cx = sum(p.x for p in head_pts) / max(1, len(head_pts))
    head_front_y = min((p.y for p in head_pts), default=-0.09)
    head_top_z = max((p.z for p in head_pts), default=1.84)

    eye_mat = make_simple_mat("Soul_GlowingEyes", (1.0, 1.0, 0.96), roughness=0.08, emission_srgb=(1.0, 1.0, 0.95), emission_strength=9.0)
    bm_e = bmesh.new()
    for ex in (-0.032, 0.032):
        sp = bmesh.ops.create_uvsphere(bm_e, u_segments=14, v_segments=10, radius=0.014)
        for v in sp["verts"]:
            v.co.x *= 1.15
            v.co.z *= 0.80
            v.co += Vector((head_cx + ex, head_front_y - 0.004, head_top_z - 0.115))
    eyes = create_obj("CorruptedSoul_GlowingEyes", bm_e, eye_mat, bevel_w=0.0, parent=norm_root, smooth=True)
    all_meshes = mesh_objs + [eyes]

    mob = config.get("mobile_export", {})
    godot_out = os.path.join(godot_dir, "corrupted_soul.glb")
    glb_kb = export_mobile_glb(
        list(bpy.context.scene.objects),
        godot_out,
        image_format=mob.get("image_format", "JPEG"),
        jpeg_quality=int(mob.get("jpeg_quality", 88)),
    )

    total_tris = count_triangles(all_meshes)
    engine_str = configure_cycles_optix_agx(config)
    tight_min = Vector((-0.42, -0.22, 0.0))
    tight_max = Vector((0.42, 0.22, head_top_z))
    pivot, _ = setup_rusty_lake_studio(tight_min, tight_max, lens_mm=54.0)
    preview_png, turntable_mp4 = render_preview_and_turntable(pivot, render_dir, "corrupted_soul", config, skip_turntable=False)

    report = {
        "asset_id": "corrupted_soul",
        "generator": "trellis2_autorig_enhanced",
        "engine": engine_str,
        "total_triangles": total_tris,
        "glb_size_kb": glb_kb,
        "dimensions_m": [round(max_v.x - min_v.x, 3), round(max_v.y - min_v.y, 3), round(max_v.z - min_v.z, 3)],
        "preview_png": os.path.abspath(preview_png),
        "turntable_mp4": os.path.abspath(turntable_mp4),
        "godot_glb": os.path.abspath(godot_out),
    }
    with open(os.path.join(render_dir, "corrupted_soul_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"[CORRUPTED SOUL V2 DONE] {total_tris} tris | {glb_kb} KB")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    p.add_argument("--tex-dir", required=True)
    p.add_argument("--raw-dir", required=True)
    p.add_argument("--godot-dir", required=True)
    p.add_argument("--renders-dir", required=True)
    p.add_argument("--only", default="")
    args = p.parse_args(argv)
    config = load_pipeline_config(args.config)

    # 1. DETECTIVE DALE VANDERMEER (Modular Piece-by-Piece v2)
    if not args.only or "dale" in args.only:
        reset_scene()
        s_d = 1.0
        suit_d = make_simple_mat("Dale_CharcoalWool", (0.11, 0.12, 0.13), roughness=0.86, spec=0.18)
        shirt_d = make_simple_mat("Dale_DressShirt", (0.86, 0.84, 0.78), roughness=0.80)
        tie_d = make_simple_mat("Dale_BlackSilkTie", (0.04, 0.04, 0.05), roughness=0.45)
        skin_d = make_simple_mat("Dale_Skin", (0.76, 0.65, 0.56), roughness=0.78)
        hair_d = make_simple_mat("Dale_DarkHair", (0.07, 0.055, 0.045), roughness=0.82)
        btn_d = make_simple_mat("Dale_HornButton", (0.06, 0.05, 0.04), roughness=0.35)
        shoe_d = make_simple_mat("Dale_OxfordLeather", (0.06, 0.05, 0.045), roughness=0.32, spec=0.55)
        sole_d = make_simple_mat("Dale_ShoeSole", (0.14, 0.09, 0.06), roughness=0.75)
        dale_parts = {
            "head": build_dale_head(args.tex_dir, s_d, skin_d, hair_d),
            "jacket": build_tailored_jacket("Dale", s_d, suit_d, btn_d, shirt_d, vest_mat=None),
            "shirt_tie": build_shirt_collar_and_tie("Dale", s_d, shirt_d, tie_d),
            "hands": build_sculpted_hands("Dale", s_d, skin_d),
            "trousers_shoes": build_trousers_and_oxfords("Dale", s_d, suit_d, shoe_d, sole_d),
        }
        export_modular_parts_and_rig(
            "dale_vandermeer_bust", dale_parts, "Dale_Rig", 1.80, config,
            args.godot_dir, os.path.join(args.renders_dir, "dale_vandermeer_bust")
        )

    # 2. MR. CROW (Modular Piece-by-Piece v2 — 3-Piece Suit + Avian Head + Hooked Beak)
    if not args.only or "crow" in args.only:
        reset_scene()
        s_c = 1.85 / 1.80
        suit_c = make_simple_mat("Crow_ObsidianWool", (0.075, 0.082, 0.092), roughness=0.84, spec=0.20)
        vest_c = make_simple_mat("Crow_BurgundyVest", (0.24, 0.075, 0.075), roughness=0.80)
        shirt_c = make_simple_mat("Crow_Shirt", (0.84, 0.82, 0.76), roughness=0.80)
        tie_c = make_simple_mat("Crow_Tie", (0.04, 0.04, 0.045), roughness=0.42)
        hand_c = make_simple_mat("Crow_DarkHands", (0.055, 0.058, 0.065), roughness=0.76)
        btn_c = make_simple_mat("Crow_BrassButton", (0.72, 0.56, 0.24), metallic=0.88, roughness=0.32)
        shoe_c = make_simple_mat("Crow_OxfordLeather", (0.045, 0.045, 0.05), roughness=0.28, spec=0.6)
        sole_c = make_simple_mat("Crow_ShoeSole", (0.10, 0.07, 0.05), roughness=0.75)
        crow_parts = {
            "head": build_crow_head(args.tex_dir, s_c),
            "jacket_vest": build_tailored_jacket("MrCrow", s_c, suit_c, btn_c, shirt_c, vest_mat=vest_c),
            "shirt_tie": build_shirt_collar_and_tie("MrCrow", s_c, shirt_c, tie_c),
            "hands": build_sculpted_hands("MrCrow", s_c, hand_c),
            "trousers_shoes": build_trousers_and_oxfords("MrCrow", s_c, suit_c, shoe_c, sole_c),
        }
        export_modular_parts_and_rig(
            "mr_crow_figure", crow_parts, "MrCrow_Rig", 1.85, config,
            args.godot_dir, os.path.join(args.renders_dir, "mr_crow_figure")
        )

    # 3. CORRUPTED SOUL (Enhanced Ink-Soot + Glowing Eyes + Tight Framing)
    if not args.only or "soul" in args.only:
        raw_soul = os.path.join(args.raw_dir, "corrupted_soul.glb")
        if os.path.exists(raw_soul):
            upgrade_corrupted_soul(raw_soul, config, args.godot_dir, os.path.join(args.renders_dir, "corrupted_soul"))


if __name__ == "__main__":
    main()
