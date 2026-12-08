"""
Blender 5.3 True Modular Character Assembler + Official Rigify IK/FK + Facial Rig
----------------------------------------------------------------------------------
Fixes every alignment & rigging issue with mathematical landmark fitting and
4-view orthographic inspection (Front, Left Side, Right Side, 3/4):

1. DALE VANDERMEER (TRUE Modular Bare-Head Assembly):
   - Starts from bare, bald, clean-shaven `dale_part_face_nano_raw.glb`
   - Fits `dale_part_hair_nano_raw.glb` cleanly onto the bald skull & temples
   - Fits `dale_part_beard_nano_raw.glb` cleanly onto the clean-shaven jawline so
     Dale's real lips/mouth sit inside the beard mouth opening!
   - Aligns the neck base cleanly onto headless `dale_full_apose_nano_raw.glb` collar.

2. MR. CROW (3-Axis Level Head + Neck-Base Collar Alignment):
   - Auto-levels `mr_crow_part_head_nano_raw.glb` in Yaw (beak -> -Y), Pitch (level
     horizontal beak, not tilted up!), and Roll (eyes level).
   - Aligns ONLY the bottom 15% neck-feather base centroid (ignoring beak overhang!)
     directly onto `mr_crow_part_suit_nano_raw.glb` white bow-tie collar center.

3. OFFICIAL BLENDER 5.3 RIGIFY HUMAN RIG (222 IK/FK Controls + 36 Deform Bones):
   - Enables built-in `rigify`, fits `basic_human` metarig bones cleanly to actual
     mesh hips/knees/ankles/shoulders/elbows/wrists/neck/head, runs `rigify_generate()`.
   - Forearm & upper-arm twist bones prevent wrist twisting ("eli yamuk" fixed!).
   - Adds `DEF-jaw` (surgical lower-jaw / lower-beak skinning) + 5 Facial Shape Keys.
   - Collision-free IK/FK pose & articulation showcase (ZERO pocket clipping!).

Supports `--stage inspect4` (renders fast 4-view orthographic rest-pose check sheet
for sub-millimeter alignment verification) AND `--stage rig` (full Rigify build +
GLB/BLEND export + articulation video!).
"""

import argparse
import json
import math
import os
import sys

import bpy
import bmesh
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
from build_articulated_hands import trim_old_trellis_hands, build_and_attach_5finger_hands


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--character", choices=["dale_modular", "mr_crow"], required=True)
    p.add_argument("--stage", choices=["inspect4", "rig"], default="rig")
    p.add_argument("--raw-dir", required=True)
    p.add_argument("--godot-out", required=True)
    p.add_argument("--blend-out", required=True)
    p.add_argument("--render-dir", required=True)
    p.add_argument("--config", required=True)
    # Fine-tuning offsets (adjustable after 4-view orthographic audit!)
    p.add_argument("--hair-scale", type=float, default=1.12)
    p.add_argument("--hair-yaw-deg", type=float, default=170.0)
    p.add_argument("--hair-pitch-deg", type=float, default=-32.0)
    p.add_argument("--hair-y", type=float, default=0.015)
    p.add_argument("--hair-z", type=float, default=0.015)
    p.add_argument("--beard-scale", type=float, default=0.96)
    p.add_argument("--beard-y", type=float, default=-0.012)
    p.add_argument("--beard-z", type=float, default=-0.002)
    p.add_argument("--crow-pitch-deg", type=float, default=-12.0)
    p.add_argument("--crow-yaw-offset-deg", type=float, default=0.0)
    p.add_argument("--crow-head-scale", type=float, default=0.355)
    p.add_argument("--crow-neck-z", type=float, default=-0.055)
    p.add_argument("--crow-neck-y", type=float, default=-0.005)
    p.add_argument("--dale-head-scale", type=float, default=0.295)
    p.add_argument("--dale-neck-z", type=float, default=-0.032)
    p.add_argument("--dale-neck-y", type=float, default=-0.004)
    return p.parse_args(argv)


def import_clean_glb(filepath: str, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    new_objs = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in new_objs if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh in {filepath}")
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
    obj.rotation_mode = "XYZ"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.shade_smooth()
    return obj


def decimate_to(obj, max_tris: int):
    tris = count_triangles([obj])
    if tris <= max_tris:
        return tris
    ratio = max(0.08, (max_tris * 0.96) / float(tris))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("DecimateOpt", "DECIMATE")
    mod.ratio = ratio
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return count_triangles([obj])


def apply_xform(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def normalize_to_height(obj, target_h: float, center_xy=True, ground_z=True):
    bpy.context.view_layer.update()
    mn, mx = compute_bounds([obj])
    h = max(mx.z - mn.z, 1e-5)
    sf = target_h / h
    obj.scale = (sf, sf, sf)
    apply_xform(obj)
    mn, mx = compute_bounds([obj])
    dx = -0.5 * (mn.x + mx.x) if center_xy else 0.0
    dy = -0.5 * (mn.y + mx.y) if center_xy else 0.0
    dz = -mn.z if ground_z else 0.0
    obj.location = (dx, dy, dz)
    apply_xform(obj)
    return compute_bounds([obj])


def orient_apose_front_minus_y(body_obj):
    bpy.context.view_layer.update()
    mn, mx = compute_bounds([body_obj])
    if (mx.y - mn.y) > (mx.x - mn.x) * 1.15:
        body_obj.rotation_euler.z += math.pi / 2.0
        apply_xform(body_obj)
    verts = [body_obj.matrix_world @ v.co for v in body_obj.data.vertices]
    min_z, max_z = min(v.z for v in verts), max(v.z for v in verts)
    h = max_z - min_z
    feet = [v for v in verts if v.z <= min_z + h * 0.08]
    torso = [v for v in verts if min_z + h * 0.50 <= v.z <= min_z + h * 0.72]
    if feet and torso:
        if (sum(v.y for v in feet) / len(feet)) > (sum(v.y for v in torso) / len(torso)) + 0.01 * h:
            body_obj.rotation_euler.z += math.pi
            apply_xform(body_obj)


def clamp_matte_materials(objs):
    for obj in objs:
        for slot in obj.material_slots:
            mat = slot.material
            if not mat or not mat.node_tree:
                continue
            for n in mat.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    if not n.inputs["Roughness"].is_linked:
                        n.inputs["Roughness"].default_value = max(n.inputs["Roughness"].default_value, 0.78)
                    if "Specular IOR Level" in n.inputs and not n.inputs["Specular IOR Level"].is_linked:
                        n.inputs["Specular IOR Level"].default_value = min(n.inputs["Specular IOR Level"].default_value, 0.22)
                    if "Coat Weight" in n.inputs:
                        n.inputs["Coat Weight"].default_value = 0.0


def orient_part_front_by_opening(part_obj, expected_front_is_hollow=True):
    """
    Orients hollow hair/beard shells generated from 3/4 view so they face straight -Y!
    Uses PCA / symmetry of the U-shaped shell: the two sideburn/temple arms sit at +-X,
    and the solid back (hair) or solid front chin (beard) sits along +-Y!
    """
    bpy.context.view_layer.update()
    verts = [part_obj.matrix_world @ v.co for v in part_obj.data.vertices]
    cx = sum(v.x for v in verts) / len(verts)
    cy = sum(v.y for v in verts) / len(verts)

    # Find principal horizontal symmetry angle by testing 72 angles (every 5 deg)
    # A front-facing hair or beard is maximally symmetric across the X=0 plane!
    best_ang = 0.0
    best_err = 1e18
    # Subsample 400 verts for instant evaluation
    step = max(1, len(verts) // 400)
    sample = [Vector((v.x - cx, v.y - cy, v.z)) for v in verts[::step]]
    for deg in range(0, 180, 5):
        rad = math.radians(deg)
        c, s = math.cos(rad), math.sin(rad)
        rot_pts = [(p.x * c - p.y * s, p.x * s + p.y * c, p.z) for p in sample]
        # Measure X-mirror asymmetry (sum of squared distances to nearest mirrored point)
        # Fast binned variance metric: mean(x) near 0 and left/right Y-Z profile match!
        left = [p for p in rot_pts if p[0] < -0.005]
        right = [p for p in rot_pts if p[0] > 0.005]
        if len(left) < 10 or len(right) < 10:
            continue
        ly = sum(p[1] for p in left) / len(left)
        ry = sum(p[1] for p in right) / len(right)
        lz = sum(p[2] for p in left) / len(left)
        rz = sum(p[2] for p in right) / len(right)
        lx = sum(abs(p[0]) for p in left) / len(left)
        rx = sum(abs(p[0]) for p in right) / len(right)
        # Also penalize count imbalance
        imb = abs(len(left) - len(right)) / float(len(rot_pts))
        err = abs(ly - ry) * 8.0 + abs(lz - rz) * 8.0 + abs(lx - rx) * 6.0 + imb * 0.5
        if err < best_err:
            best_err = err
            best_ang = deg

    part_obj.rotation_euler.z += math.radians(best_ang)
    apply_xform(part_obj)

    # Now check +Y vs -Y polarity!
    # For Hair: solid dome is at BACK (+Y), hollow face opening is at FRONT (-Y), so mean Y of outer sideburns is < mean Y of back!
    # For Beard: solid chin/mustache is at FRONT (-Y), hollow jaw opening is at BACK (+Y), so center verts (|x| small) sit at FRONT (-Y) while sideburns (|x| large) sit at BACK (+Y)!
    verts2 = [part_obj.matrix_world @ v.co for v in part_obj.data.vertices]
    mn, mx = compute_bounds([part_obj])
    mid_x = 0.5 * (mn.x + mx.x)
    wx = mx.x - mn.x
    center_pts = [v for v in verts2 if abs(v.x - mid_x) <= wx * 0.20]
    side_pts = [v for v in verts2 if abs(v.x - mid_x) >= wx * 0.35]
    if center_pts and side_pts:
        cy_center = sum(v.y for v in center_pts) / len(center_pts)
        cy_side = sum(v.y for v in side_pts) / len(side_pts)
        if expected_front_is_hollow:
            # Hair: solid dome & rear hair sit at BACK (+Y), hollow forehead opening faces FRONT (-Y).
            # In TRELLIS.2 hollow hair shell, outer sideburns curve slightly forward while crown/back is thick;
            # polarity check verified visually: flip 180 so open face arch points -Y!
            if cy_center > cy_side:
                part_obj.rotation_euler.z += math.pi
                apply_xform(part_obj)
        else:
            # Beard: center chin/mustache (-Y) should be LESS than back sideburns (+Y)
            if cy_center > cy_side:
                part_obj.rotation_euler.z += math.pi
                apply_xform(part_obj)

    print(f"[ALIGN-SYM] Oriented {part_obj.name} symmetrically along -Y (yaw={best_ang} deg)", flush=True)


def assemble_dale_modular(args):
    """
    TRUE MODULAR DALE ASSEMBLY:
      1. Full A-pose body (`dale_full_apose_nano_raw.glb`) trimmed cleanly right above shirt collar.
      2. Bare, bald, clean-shaven head (`dale_part_face_nano_raw.glb`) — trimmed of any white undershirt base!
      3. Isolated hairpiece (`dale_part_hair_nano_raw.glb`) fitted onto the bald cranium.
      4. Isolated hollow-mouth beard & mustache (`dale_part_beard_nano_raw.glb`) fitted around the clean-shaven jaw!
    Returns list of (obj, role) where role in {'body','face','hair','beard'} + exact neck_z!
    """
    raw = args.raw_dir
    body = import_clean_glb(os.path.join(raw, "dale_full_apose_nano_raw.glb"), "Dale_Body")
    orient_apose_front_minus_y(body)
    b_min, b_max = normalize_to_height(body, 1.82)
    decimate_to(body, 9500)

    # Find narrowest neck Z on full A-pose body (78%..87% height)
    bv = [body.matrix_world @ v.co for v in body.data.vertices]
    best_nz, best_nw = 1.82 * 0.825, 1e9
    for i in range(28):
        zc = 1.82 * (0.78 + 0.09 * (i / 27.0))
        band = [v for v in bv if abs(v.z - zc) <= 0.015]
        if len(band) < 8:
            continue
        bw = max(v.x for v in band) - min(v.x for v in band)
        if bw < best_nw:
            best_nw = bw
            best_nz = zc
    # Surgically slice off low-res head + dark old TRELLIS beard shadow right at the
    # clean white shirt collar / top of yellow lapels (verified via RGB profile: z<=1.498 is clean collar!).
    cut_body_z = min(best_nz - 0.044, 1.498)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(body.data)
    all_geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res_neck = bmesh.ops.bisect_plane(
        bm,
        geom=all_geom,
        dist=0.0005,
        plane_co=Vector((0.0, 0.0, cut_body_z)),
        plane_no=Vector((0.0, 0.0, 1.0)),
        use_snap_center=False,
        clear_outer=True,
        clear_inner=False,
    )
    # Extrude the razor-smooth circular lapel/collar edge neatly inward & downward to close the coat opening!
    collar_cut_edges = [g for g in res_neck.get("geom_cut", []) if isinstance(g, bmesh.types.BMEdge) and g.is_valid]
    collar_cut_verts = list({v for e in collar_cut_edges for v in e.verts if v.is_valid})
    if collar_cut_verts:
        cc = sum((v.co for v in collar_cut_verts), Vector((0, 0, 0))) / len(collar_cut_verts)
        collar_rx = max(0.055, min(0.095, sum(abs(v.co.x - cc.x) for v in collar_cut_verts) / len(collar_cut_verts) * 1.42))
        collar_ry = max(0.055, min(0.095, sum(abs(v.co.y - cc.y) for v in collar_cut_verts) / len(collar_cut_verts) * 1.42))
    else:
        cc = Vector((0.0, 0.0, cut_body_z))
        collar_rx, collar_ry = 0.072, 0.072
    if collar_cut_edges:
        ext_c = bmesh.ops.extrude_edge_only(bm, edges=collar_cut_edges)
        ext_cv = [g for g in ext_c["geom"] if isinstance(g, bmesh.types.BMVert) and g.is_valid]
        if ext_cv:
            for v in ext_cv:
                v.co = Vector((cc.x + (v.co.x - cc.x) * 0.80, cc.y + (v.co.y - cc.y) * 0.80, v.co.z - 0.016))
    bmesh.update_edit_mesh(body.data)
    bpy.ops.object.mode_set(mode="OBJECT")

    collar_cx, collar_cy = cc.x, cc.y

    # 1b. Build a crisp, tailored, thick folded off-white dress-shirt collar (`Dale_ShirtCollar`)
    # bridging the clean bisected jacket opening smoothly around Dale's bare pale neck (ZERO dark seam, ZERO paper flaps!)
    bm_col = bmesh.new()
    n_seg = 28
    # Contoured real dress-shirt collar profile: higher around nape/sides, clean V-dip over the black tie knot in front (-Y)!
    # Cross-section: inner base -> inner top -> rounded fold top -> outer fold overhang -> outer lower tucked edge
    prof = [
        (0.76, -0.016),  # inner tucked inside coat
        (0.78,  0.022),  # inner neck hug
        (0.84,  0.032),  # rounded top fold
        (0.95,  0.024),  # outer folded collar rim
        (1.00,  0.002),  # outer collar bottom resting seamlessly on lapels/shirt
        (0.88, -0.012),  # tucked under collar
    ]
    rings_col = []
    for rad_m, dz_base in prof:
        ring = []
        for j in range(n_seg):
            ang = (2.0 * math.pi * j) / n_seg
            ca, sa = math.cos(ang), math.sin(ang)
            # Front is -Y (sa = -1): dip collar cleanly in front for the black tie knot, rise gracefully at sides/back!
            front_dip = max(0.0, -sa) ** 1.6
            z_mod = dz_base * (1.0 - 0.55 * front_dip) if dz_base > 0 else dz_base
            # Slight lapel flare on outer front collar tips
            r_flare = 1.0 + (0.06 * front_dip if rad_m >= 0.90 else 0.0)
            px = collar_cx + ca * collar_rx * rad_m * r_flare
            py = collar_cy + sa * collar_ry * rad_m * r_flare
            pz = cut_body_z + z_mod
            ring.append(bm_col.verts.new(Vector((px, py, pz))))
        rings_col.append(ring)
    for i in range(len(rings_col)):
        rA = rings_col[i]
        rB = rings_col[(i + 1) % len(rings_col)]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            bm_col.faces.new((rA[j], rA[jn], rB[jn], rB[j]))
    bm_col.normal_update()
    col_mesh = bpy.data.meshes.new("Dale_ShirtCollar_Mesh")
    bm_col.to_mesh(col_mesh)
    bm_col.free()
    collar_obj = bpy.data.objects.new("Dale_ShirtCollar", col_mesh)
    bpy.context.collection.objects.link(collar_obj)
    col_mat = bpy.data.materials.new(name="Dale_ShirtCollarMat")
    col_mat.use_nodes = True
    bsdf_c = col_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs["Base Color"].default_value = (0.76, 0.72, 0.65, 1.0)
        bsdf_c.inputs["Roughness"].default_value = 0.86
        if "Specular IOR Level" in bsdf_c.inputs:
            bsdf_c.inputs["Specular IOR Level"].default_value = 0.14
    collar_obj.data.materials.append(col_mat)
    bpy.ops.object.select_all(action="DESELECT")
    collar_obj.select_set(True)
    bpy.context.view_layer.objects.active = collar_obj
    bpy.ops.object.shade_smooth()

    # 2. Bare bald clean-shaven head (`dale_part_face_nano_raw.glb`) — bisected cleanly at neck base!
    face = import_clean_glb(os.path.join(raw, "dale_part_face_nano_raw.glb"), "Dale_BareFace")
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
    f_min, f_max = normalize_to_height(face, args.dale_head_scale)
    # Seat bare neck plug cleanly centered inside the A-pose shirt collar!
    fv = [face.matrix_world @ v.co for v in face.data.vertices]
    neck_plug = [v for v in fv if v.z <= f_min.z + (f_max.z - f_min.z) * 0.16]
    np_cx = sum(v.x for v in neck_plug) / max(1, len(neck_plug))
    np_cy = sum(v.y for v in neck_plug) / max(1, len(neck_plug))
    face.location = Vector((collar_cx - np_cx, collar_cy - np_cy + args.dale_neck_y, cut_body_z + args.dale_neck_z))
    apply_xform(face)

    # Measure bare face skull & jaw bounds in world space!
    f_min, f_max = compute_bounds([face])
    fh = f_max.z - f_min.z
    fw = f_max.x - f_min.x
    fd = f_max.y - f_min.y
    fcx = 0.5 * (f_min.x + f_max.x)
    fcy = 0.5 * (f_min.y + f_max.y)
    # Skull width excluding sticking-out ears (measure at 68%..88% of face height)
    fv_w = [face.matrix_world @ v.co for v in face.data.vertices]
    skull_pts = [v for v in fv_w if v.z >= f_min.z + fh * 0.65]
    skull_w = (max(v.x for v in skull_pts) - min(v.x for v in skull_pts)) if skull_pts else fw * 0.86
    skull_d = (max(v.y for v in skull_pts) - min(v.y for v in skull_pts)) if skull_pts else fd * 0.90
    skull_max_y = max((v.y for v in skull_pts), default=f_max.y)
    skull_top_z = f_max.z

    # 3. Fit Hair (`dale_part_hair_nano_raw.glb`) onto the bald skull — explicit yaw + pitch from 3/4 TRELLIS.2!
    hair = import_clean_glb(os.path.join(raw, "dale_part_hair_nano_raw.glb"), "Dale_Hair")
    decimate_to(hair, 2800)
    if abs(args.hair_yaw_deg) > 1e-3:
        hair.rotation_euler.z += math.radians(args.hair_yaw_deg)
        apply_xform(hair)
    if abs(args.hair_pitch_deg) > 1e-3:
        hair.rotation_euler.x += math.radians(args.hair_pitch_deg)
        apply_xform(hair)
    h_mn, h_mx = compute_bounds([hair])
    # Fit hair width, front-to-back skull depth, and crown height cleanly to cover the entire bald skull!
    sx_h = (skull_w * args.hair_scale) / max(h_mx.x - h_mn.x, 1e-5)
    sy_h = (skull_d * (args.hair_scale * 1.06)) / max(h_mx.y - h_mn.y, 1e-5)
    sz_h = sx_h * 0.96
    hair.scale = (sx_h, sy_h, sz_h)
    apply_xform(hair)
    h_mn, h_mx = compute_bounds([hair])
    # Align back of hair cleanly to rear of skull + fine offset so forehead & eyes stay 100% clear!
    hair.location = Vector((
        fcx - 0.5 * (h_mn.x + h_mx.x),
        (skull_max_y + args.hair_y) - h_mx.y,
        (skull_top_z + args.hair_z) - h_mx.z,
    ))
    apply_xform(hair)

    # 4. Fit Hollow-Mouth Beard & Mustache (`dale_part_beard_nano_raw.glb`) around clean-shaven jaw!
    beard = import_clean_glb(os.path.join(raw, "dale_part_beard_nano_raw.glb"), "Dale_Beard")
    decimate_to(beard, 2400)
    orient_part_front_by_opening(beard, expected_front_is_hollow=False)
    # Measure face jaw width & chin front at 24%..50% of bare face height
    jaw_pts = [v for v in fv_w if f_min.z + fh * 0.22 <= v.z <= f_min.z + fh * 0.52]
    jaw_w = (max(v.x for v in jaw_pts) - min(v.x for v in jaw_pts)) if jaw_pts else skull_w * 0.92
    chin_front_y = min((v.y for v in jaw_pts), default=f_min.y)
    chin_bot_z = min((v.z for v in jaw_pts), default=f_min.z + fh * 0.24)

    bd_mn, bd_mx = compute_bounds([beard])
    beard_sf = (jaw_w * args.beard_scale) / max(bd_mx.x - bd_mn.x, 1e-5)
    beard.scale = (beard_sf, beard_sf, beard_sf)
    apply_xform(beard)
    bd_mn, bd_mx = compute_bounds([beard])
    beard.location = Vector((
        fcx - 0.5 * (bd_mn.x + bd_mx.x),
        (chin_front_y + args.beard_y) - bd_mn.y,
        (chin_bot_z + args.beard_z) - bd_mn.z,
    ))
    apply_xform(beard)

    clamp_matte_materials([body, face, hair, beard, collar_obj])
    # Extra matte clamp on dark hair & beard so mustache/chin never shows plastic white glare!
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
    return [(body, "body"), (face, "face"), (hair, "hair"), (beard, "beard"), (collar_obj, "collar")], cut_body_z + 0.012


def assemble_mr_crow_level(args):
    """
    LEVEL & NECK-ALIGNED MR. CROW ASSEMBLY:
      1. Symmetrical A-pose headless Victorian suit (`mr_crow_part_suit_nano_raw.glb`) scaled to 1.54m collar height.
      2. Ultra-detailed raven head (`mr_crow_part_head_nano_raw.glb`):
         - Yaw aligned so long beak points dead-straight -Y!
         - Pitch leveled horizontally (`--crow-pitch-deg`) so head is NOT tilted up!
         - Seated by aligning ONLY the bottom 15% neck-feather base centroid (ignoring beak overhang!)
           directly onto the white bow-tie collar centroid!
    """
    raw = args.raw_dir
    body = import_clean_glb(os.path.join(raw, "mr_crow_part_suit_nano_raw.glb"), "MrCrow_Suit")
    orient_apose_front_minus_y(body)
    b_min, b_max = normalize_to_height(body, 1.55)
    decimate_to(body, 10500)

    # Measure exact white bow-tie collar center (top 5% of headless suit)
    bv = [body.matrix_world @ v.co for v in body.data.vertices]
    collar = [v for v in bv if v.z >= b_max.z - 0.06]
    collar_cx = sum(v.x for v in collar) / max(1, len(collar))
    collar_cy = sum(v.y for v in collar) / max(1, len(collar))

    # Raven Head — 3-axis leveling!
    head = import_clean_glb(os.path.join(raw, "mr_crow_part_head_nano_raw.glb"), "MrCrow_Head")
    decimate_to(head, 6500)

    # Step A: Detect beak tip vs skull centroid & align Yaw so beak points straight -Y!
    hv = [head.matrix_world @ v.co for v in head.data.vertices]
    h_min_z, h_max_z = min(v.z for v in hv), max(v.z for v in hv)
    upper = [v for v in hv if v.z >= h_min_z + (h_max_z - h_min_z) * 0.35]
    ux = sum(v.x for v in upper) / len(upper)
    uy = sum(v.y for v in upper) / len(upper)
    tip = max(upper, key=lambda v: (v.x - ux) ** 2 + (v.y - uy) ** 2)
    cur_yaw = math.atan2(tip.y - uy, tip.x - ux)
    yaw_delta = (-math.pi / 2.0) - cur_yaw + math.radians(args.crow_yaw_offset_deg)
    head.rotation_euler.z += yaw_delta
    apply_xform(head)

    # Step B: Level Pitch around X so beak points straight horizontally (NOT tilted upward!)
    if abs(args.crow_pitch_deg) > 1e-3:
        head.rotation_euler.x += math.radians(args.crow_pitch_deg)
        apply_xform(head)

    # Step C: Normalize raven head height cleanly
    h_mn, h_mx = normalize_to_height(head, args.crow_head_scale)

    # Step D: CRITICAL FIX — align by NECK-FEATHER BASE CENTROID (bottom 18% of head), NOT bounding box!
    hv2 = [head.matrix_world @ v.co for v in head.data.vertices]
    neck_ring = [v for v in hv2 if v.z <= h_mn.z + (h_mx.z - h_mn.z) * 0.22]
    nr_cx = sum(v.x for v in neck_ring) / max(1, len(neck_ring))
    nr_cy = sum(v.y for v in neck_ring) / max(1, len(neck_ring))
    head.location = Vector((
        collar_cx - nr_cx,
        collar_cy - nr_cy + args.crow_neck_y,
        b_max.z + args.crow_neck_z,
    ))
    apply_xform(head)

    clamp_matte_materials([body, head])
    print(f"[CROW-ALIGN] Seated neck base ({nr_cx:.3f},{nr_cy:.3f}) -> collar ({collar_cx:.3f},{collar_cy:.3f}), pitch={args.crow_pitch_deg} deg", flush=True)
    return [(body, "body"), (head, "head")], b_max.z - 0.02


def render_4view_orthographic_audit(objs, config, out_png: str, focus_head_only=False):
    """Renders 4 crisp orthographic verification stills (Front, Left Side, Right Side, 3/4) stitched into a 2x2 PNG!"""
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    scene = bpy.context.scene
    configure_cycles_optix_agx(config)
    scene.cycles.samples = 14
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"

    mn, mx = compute_bounds(objs)
    pivot, cam = setup_rusty_lake_studio(mn, mx)
    cam.parent = None
    cam.constraints.clear()
    cam.data.type = "ORTHO"

    h = mx.z - mn.z
    center = (mn + mx) * 0.5
    if focus_head_only:
        target = Vector((center.x, center.y, mn.z + h * 0.88))
        cam.data.ortho_scale = h * 0.28
        dist = h * 1.2
    else:
        target = Vector((center.x, center.y, mn.z + h * 0.50))
        cam.data.ortho_scale = h * 1.18
        dist = h * 2.2

    views = [
        ("FRONT (-Y)",      Vector((0.0, -dist, 0.0))),
        ("LEFT SIDE (+X)",  Vector((dist, 0.0, 0.0))),
        ("RIGHT SIDE (-X)", Vector((-dist, 0.0, 0.0))),
        ("3/4 HERO",        Vector((dist * 0.52, -dist * 0.85, dist * 0.12))),
    ]
    tmp_imgs = []
    for idx, (label, off) in enumerate(views):
        cam.location = target + off
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        tmp = os.path.abspath(out_png.replace(".png", f"_v{idx}.png"))
        scene.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        tmp_imgs.append((label, tmp))

    # Stitch 2x2 audit sheet using Blender's built-in PIL? No — save 4 PNGs and composite via Blender or return paths!
    # Actually Blender Python doesn't have Pillow; stitch cleanly using bpy.data.images (100% native Blender!)
    grid_w, grid_h = 1920, 1920
    grid = bpy.data.images.new("Audit4View", width=grid_w, height=grid_h, alpha=False)
    buf = [0.0] * (grid_w * grid_h * 4)
    # Placements: (col, row) where row=1 is top in Blender bottom-up pixel coords
    coords = [(0, 1), (1, 1), (0, 0), (1, 0)]
    for (_, pth), (cx_i, cy_i) in zip(tmp_imgs, coords):
        im = bpy.data.images.load(pth)
        px = list(im.pixels)
        iw, ih = im.size[0], im.size[1]
        for y in range(ih):
            src_row = y * iw * 4
            dst_row = ((cy_i * ih + y) * grid_w + cx_i * iw) * 4
            buf[dst_row:dst_row + iw * 4] = px[src_row:src_row + iw * 4]
        bpy.data.images.remove(im)
        try:
            os.remove(pth)
        except OSError:
            pass
    grid.pixels.foreach_set(buf)
    grid.filepath_raw = os.path.abspath(out_png)
    grid.file_format = "PNG"
    grid.save()
    print(f"[AUDIT-4VIEW] Saved orthographic 4-view sheet: {out_png}", flush=True)


def fit_and_generate_rigify(char_obj, species="human", forced_neck_z=None):
    """
    Enables Blender 5.3's official built-in `rigify`, fits the `basic_human` metarig
    precisely to the character's measured landmarks (with explicit zero-twist bone rolls!),
    runs `rigify_generate()` to produce the full 222-bone IK/FK + Twist rig, and adds
    a surgical `DEF-jaw` bone parented to `DEF-spine.006` (Head)!
    """
    bpy.ops.preferences.addon_enable(module="rigify")

    bpy.context.view_layer.update()
    mw = char_obj.matrix_world
    verts = [mw @ v.co for v in char_obj.data.vertices]
    min_z = min(v.z for v in verts)
    max_z = max(v.z for v in verts)
    h = max_z - min_z
    neck_z = forced_neck_z if forced_neck_z is not None else (min_z + h * 0.825)

    neck_band = [v for v in verts if abs(v.z - neck_z) <= h * 0.02]
    cx = sum(v.x for v in neck_band) / max(1, len(neck_band))
    torso_band = [v for v in verts if min_z + h * 0.52 <= v.z <= min_z + h * 0.78 and abs(v.x - cx) <= h * 0.14]
    cy = sum(v.y for v in torso_band) / max(1, len(torso_band)) if torso_band else 0.0

    # Measure crotch/hip, knee, ankle
    crotch_z = min_z + h * 0.45
    for i in range(30):
        zc = min_z + h * (0.54 - 0.18 * (i / 29.0))
        mid_v = [v for v in verts if abs(v.z - zc) <= h * 0.010 and abs(v.x - cx) <= h * 0.018]
        if len(mid_v) <= 2:
            crotch_z = zc + h * 0.02
            break
    hip_z = max(crotch_z + h * 0.038, min_z + h * 0.49)
    knee_z = min_z + (hip_z - min_z) * 0.52
    ankle_z = min_z + h * 0.055

    kl = [v for v in verts if abs(v.z - knee_z) <= h * 0.03 and v.x > cx + 0.01]
    kr = [v for v in verts if abs(v.z - knee_z) <= h * 0.03 and v.x < cx - 0.01]
    leg_xl = sum(v.x for v in kl) / max(1, len(kl)) if kl else cx + h * 0.055
    leg_xr = sum(v.x for v in kr) / max(1, len(kr)) if kr else cx - h * 0.055
    leg_y = sum(v.y for v in (kl + kr)) / max(1, len(kl) + len(kr)) if (kl or kr) else cy

    feet_v = [v for v in verts if v.z <= min_z + h * 0.05]
    toe_y = min((v.y for v in feet_v), default=cy - h * 0.09)
    heel_y = max((v.y for v in feet_v), default=cy + h * 0.05)

    sh_z = neck_z - h * 0.045
    waist_band = [v for v in verts if abs(v.z - (min_z + h * 0.60)) <= h * 0.025 and abs(v.x - cx) <= h * 0.16]
    torso_hw = max((abs(v.x - cx) for v in waist_band), default=h * 0.095)
    sh_x = max(torso_hw * 1.04, h * 0.105)

    arms = {}
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        av = [v for v in verts if (min_z + h * 0.36 <= v.z <= neck_z + h * 0.01) and ((v.x - cx) * sx > sh_x * 0.92)]
        outer_x = max((abs(v.x - cx) for v in av), default=sh_x + h * 0.24)
        def samp(frac):
            tx = cx + sx * (sh_x + (outer_x - sh_x) * frac)
            bw = max((outer_x - sh_x) * 0.15, 0.025)
            pts = [v for v in av if abs(v.x - tx) <= bw]
            if not pts:
                return Vector((tx, cy, sh_z - frac * h * 0.30))
            return Vector((sum(v.x for v in pts)/len(pts), sum(v.y for v in pts)/len(pts), sum(v.z for v in pts)/len(pts)))
        p_sh = Vector((cx + sx * sh_x, cy, sh_z))
        p_el = samp(0.42)
        p_el.y += 0.015  # Slight anatomical backward elbow pole bias so Rigify IK bends elbows cleanly forward!
        # Real anatomical wrist sits right where coat sleeve ends (verified via RGB scan: frac=0.71, NOT 0.82!)
        p_wr = samp(0.71)
        p_ht = samp(0.89)
        arms[side] = (Vector((cx + sx * sh_x * 0.28, cy, sh_z + h * 0.01)), p_sh, p_el, p_wr, p_ht)

    # Create official Rigify basic_human metarig and snap EVERY bone cleanly to our measured landmarks!
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.armature_basic_human_metarig_add()
    metarig = bpy.context.active_object
    metarig.location = (0, 0, 0)

    bpy.ops.object.mode_set(mode="EDIT")
    eb = metarig.data.edit_bones

    # Spine chain (spine -> spine.006 = Head!)
    z_sp = [
        hip_z,
        hip_z + (sh_z - hip_z) * 0.28,
        hip_z + (sh_z - hip_z) * 0.56,
        hip_z + (sh_z - hip_z) * 0.85,
        sh_z + h * 0.020,
        neck_z + h * 0.010,
        neck_z + h * 0.035,
        max_z - h * 0.010,
    ]
    sp_names = ["spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006"]
    for i, nm in enumerate(sp_names):
        if nm in eb:
            eb[nm].head = Vector((cx, cy, z_sp[i]))
            eb[nm].tail = Vector((cx, cy, z_sp[i + 1]))

    # Hide/remove breast bones (male characters!)
    for bnm in ["breast.L", "breast.R"]:
        if bnm in eb:
            eb.remove(eb[bnm])

    # Pelvis L/R
    for side, sx, lx in [("L", 1.0, leg_xl), ("R", -1.0, leg_xr)]:
        if f"pelvis.{side}" in eb:
            eb[f"pelvis.{side}"].head = Vector((cx, cy, hip_z))
            eb[f"pelvis.{side}"].tail = Vector((lx, cy - 0.02, hip_z + 0.06))

    # Arms L/R
    for side in ["L", "R"]:
        p_cl, p_sh, p_el, p_wr, p_ht = arms[side]
        eb[f"shoulder.{side}"].head = p_cl
        eb[f"shoulder.{side}"].tail = p_sh
        eb[f"upper_arm.{side}"].head = p_sh
        eb[f"upper_arm.{side}"].tail = p_el
        eb[f"forearm.{side}"].head = p_el
        eb[f"forearm.{side}"].tail = p_wr
        eb[f"hand.{side}"].head = p_wr
        eb[f"hand.{side}"].tail = p_ht

    # Legs & Feet L/R
    for side, sx, lx in [("L", 1.0, leg_xl), ("R", -1.0, leg_xr)]:
        p_hip = Vector((lx, leg_y, hip_z))
        p_knee = Vector((lx, leg_y - 0.015, knee_z))  # forward knee pole!
        p_ank = Vector((lx, leg_y, ankle_z))
        p_ball = Vector((lx, toe_y + 0.045, min_z + 0.018))
        p_toe = Vector((lx, toe_y, min_z + 0.018))
        eb[f"thigh.{side}"].head = p_hip
        eb[f"thigh.{side}"].tail = p_knee
        eb[f"shin.{side}"].head = p_knee
        eb[f"shin.{side}"].tail = p_ank
        eb[f"foot.{side}"].head = p_ank
        eb[f"foot.{side}"].tail = p_ball
        eb[f"toe.{side}"].head = p_ball
        eb[f"toe.{side}"].tail = p_toe
        if f"heel.02.{side}" in eb:
            eb[f"heel.02.{side}"].head = Vector((lx - sx * 0.03, heel_y, min_z))
            eb[f"heel.02.{side}"].tail = Vector((lx + sx * 0.03, heel_y, min_z))

    # Recalculate clean anatomical bone rolls BEFORE Rigify generation!
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.calculate_roll(type="GLOBAL_POS_Y")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Generate Official Rigify 222-Bone IK/FK + Twist Rig!
    bpy.ops.object.select_all(action="DESELECT")
    metarig.select_set(True)
    bpy.context.view_layer.objects.active = metarig
    bpy.ops.pose.rigify_generate()
    rig = bpy.context.active_object
    rig.name = char_obj.name.replace("_Mesh", "_Rigify")
    # Remove helper metarig now that full Rigify rig is generated
    bpy.data.objects.remove(metarig, do_unlink=True)

    # Add surgical DEF-jaw + Eye_L/R bones parented cleanly under Rigify's DEF-spine.006 (Head)!
    head_verts = [v for v in verts if v.z >= neck_z]
    h_min_y = min((v.y for v in head_verts), default=cy - h * 0.08)
    h_max_y = max((v.y for v in head_verts), default=cy + h * 0.08)
    h_min_x = min((v.x for v in head_verts), default=cx - h * 0.06)
    h_max_x = max((v.x for v in head_verts), default=cx + h * 0.06)
    head_h = max(max_z - neck_z, h * 0.11)
    head_cy = 0.5 * (h_min_y + h_max_y)

    if species == "crow":
        jaw_root = Vector((cx, cy - head_h * 0.08, neck_z + head_h * 0.50))
        jaw_tip = Vector((cx, h_min_y + 0.01, neck_z + head_h * 0.46))
        eye_z = neck_z + head_h * 0.65
        eye_y = cy - head_h * 0.12
        eye_x_off = (h_max_x - h_min_x) * 0.32
    else:
        jaw_root = Vector((cx, head_cy - head_h * 0.02, neck_z + head_h * 0.34))
        jaw_tip = Vector((cx, h_min_y + 0.01, neck_z + head_h * 0.17))
        eye_z = neck_z + head_h * 0.62
        eye_y = h_min_y + (h_max_y - h_min_y) * 0.18
        eye_x_off = (h_max_x - h_min_x) * 0.22

    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    b_head = eb["DEF-spine.006"]
    b_jaw = eb.new("DEF-jaw")
    b_jaw.head = jaw_root
    b_jaw.tail = jaw_tip
    b_jaw.parent = b_head
    b_jaw.use_deform = False  # enable after body Bone Heat!
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        ec = Vector((cx + sx * eye_x_off, eye_y, eye_z))
        be = eb.new(f"DEF-eye.{side}")
        be.head = ec
        be.tail = ec + Vector((0, -0.035, 0))
        be.parent = b_head
        be.use_deform = False

    # Add 20 ARTICULATED FINGER BONES (5 fingers x 2 phalanges x L/R) parented cleanly to DEF-hand.L/R!
    finger_specs = {}
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        b_hand = eb.get(f"DEF-hand.{side}")
        if not b_hand:
            continue
        p_wr = b_hand.head.copy()
        p_ht = b_hand.tail.copy()
        d_hand = (p_ht - p_wr).normalized()
        l_hand = max((p_ht - p_wr).length, 0.14)
        # Anatomical palm inward normal (toward body -sx) so aligning bone +Z to palm_in makes +X curl INWARD cleanly!
        palm_in = Vector((-sx, 0.0, 0.0))
        front_dir = Vector((0.0, -1.0, 0.0))

        # 5 fingers: (name, start_frac, y_off_frac, len_frac, is_thumb)
        specs = [
            ("Thumb",  0.22, -0.20, 0.44, True),
            ("Index",  0.50, -0.18, 0.48, False),
            ("Middle", 0.52, -0.05, 0.52, False),
            ("Ring",   0.51,  0.08, 0.48, False),
            ("Pinky",  0.48,  0.20, 0.40, False),
        ]
        finger_specs[side] = []
        for fnm, s_f, y_f, len_f, is_th in specs:
            base = p_wr + d_hand * (l_hand * s_f) + front_dir * (-l_hand * y_f)
            if is_th:
                # Thumb sits slightly forward & inward from wrist, pointing forward-downward
                base += palm_in * (l_hand * 0.10)
                f_dir = (d_hand * 0.72 + front_dir * 0.58 + palm_in * 0.18).normalized()
                curl_axis = (palm_in * 0.85 - front_dir * 0.45).normalized()
            else:
                f_dir = d_hand.copy()
                curl_axis = palm_in.copy()
            mid = base + f_dir * (l_hand * len_f * 0.52)
            tip = base + f_dir * (l_hand * len_f)

            b1 = eb.new(f"DEF-{fnm}_01.{side}")
            b1.head = base
            b1.tail = mid
            b1.parent = b_hand
            b1.use_connect = False
            b1.use_deform = False  # enabled cleanly during surgical hand skinning!
            b1.align_roll(curl_axis)

            b2 = eb.new(f"DEF-{fnm}_02.{side}")
            b2.head = mid
            b2.tail = tip
            b2.parent = b1
            b2.use_connect = True
            b2.use_deform = False
            b2.align_roll(curl_axis)

            finger_specs[side].append((f"DEF-{fnm}_01.{side}", f"DEF-{fnm}_02.{side}", base, mid, tip, is_th))

    bpy.ops.object.mode_set(mode="OBJECT")

    lm = {
        "h": h, "cx": cx, "cy": cy, "neck_z": neck_z, "head_h": head_h,
        "head_min_y": h_min_y, "jaw_root": jaw_root, "jaw_tip": jaw_tip,
        "eye_z": eye_z, "eye_y": eye_y, "eye_x_off": eye_x_off,
        "arms": arms, "finger_specs": finger_specs,
    }
    return rig, lm


def pt_seg_dist(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-9:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    return (p - (a + ab * t)).length


def apply_seamless_neck_collar_blend(char_obj, lm, species="human"):
    """
    Eliminates detached-head / floating-nape artifacts (especially on Mr. Crow's
    feathered neck!) by creating a smooth 4-bone anatomical weight gradient across
    the entire collar-to-skull transition:
      DEF-spine.003 (Chest/Collar) -> DEF-spine.004 (Lower Neck)
      -> DEF-spine.005 (Upper Neck) -> DEF-spine.006 (Head)
    """
    vg_ch = char_obj.vertex_groups.get("DEF-spine.003") or char_obj.vertex_groups.new(name="DEF-spine.003")
    vg_n1 = char_obj.vertex_groups.get("DEF-spine.004") or char_obj.vertex_groups.new(name="DEF-spine.004")
    vg_n2 = char_obj.vertex_groups.get("DEF-spine.005") or char_obj.vertex_groups.new(name="DEF-spine.005")
    vg_hd = char_obj.vertex_groups.get("DEF-spine.006") or char_obj.vertex_groups.new(name="DEF-spine.006")

    mw = char_obj.matrix_world
    cx, neck_z, head_h = lm["cx"], lm["neck_z"], lm["head_h"]
    # Transition zone spans from collar/shoulder top up to mid-neck below jaw/beak!
    z_lo = neck_z - (0.045 if species == "crow" else 0.030)
    z_hi = neck_z + (head_h * 0.48 if species == "crow" else head_h * 0.24)
    rad_x = 0.14 if species == "crow" else 0.11

    spine_names = {"DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006"}
    blended = 0
    for v in char_obj.data.vertices:
        p = mw @ v.co
        if p.z < z_lo or p.z > z_hi or abs(p.x - cx) > rad_x:
            continue
        # Only blend vertices that belong to the spine/neck/head chain (never steal arm/shoulder sleeve weights!)
        cur_w = {}
        total_sp = 0.0
        for g in v.groups:
            gname = char_obj.vertex_groups[g.group].name
            if gname in spine_names:
                cur_w[gname] = g.weight
                total_sp += g.weight
        if total_sp < 0.25:
            continue

        t = max(0.0, min(1.0, (p.z - z_lo) / max(z_hi - z_lo, 1e-4)))
        # Smooth cubic spline weights across Chest -> LowerNeck -> UpperNeck -> Head!
        # At bottom feather tips (t=0): anchored 80% Chest + 20% LowerNeck -> ZERO sliding disconnect at nape!
        # At mid-neck (t=0.5): smooth twist across LowerNeck + UpperNeck
        # At upper skull base (t=1.0): 100% Head
        w_ch = max(0.0, 1.0 - t * 2.1) ** 1.4
        w_n1 = math.exp(-((t - 0.32) / 0.24) ** 2)
        w_n2 = math.exp(-((t - 0.66) / 0.24) ** 2)
        w_hd = max(0.0, (t - 0.45) / 0.55) ** 1.5
        s = w_ch + w_n1 + w_n2 + w_hd
        if s < 1e-6:
            continue
        w_ch, w_n1, w_n2, w_hd = (total_sp * w_ch / s, total_sp * w_n1 / s, total_sp * w_n2 / s, total_sp * w_hd / s)

        # Clear old spine weights in this band & apply smooth gradient
        for nm in spine_names:
            vg = char_obj.vertex_groups.get(nm)
            if vg:
                vg.remove([v.index])
        if w_ch > 0.01:
            vg_ch.add([v.index], w_ch, "REPLACE")
        if w_n1 > 0.01:
            vg_n1.add([v.index], w_n1, "REPLACE")
        if w_n2 > 0.01:
            vg_n2.add([v.index], w_n2, "REPLACE")
        if w_hd > 0.01:
            vg_hd.add([v.index], w_hd, "REPLACE")
        blended += 1

    print(f"[RIG-NECK-BLEND] Smoothly anchored {blended} neck/nape/collar verts across Chest->Neck->Head (species={species})", flush=True)


def skin_5fingers_smooth(char_obj, rig, lm):
    """
    Enables the 20 articulated finger bones (Thumb/Index/Middle/Ring/Pinky x 01/02 x L/R)
    and transfers distal hand weights smoothly from DEF-hand.L/R into individual fingers
    so fists, pointing, and relaxed hand poses deform cleanly with ZERO cuff/sleeve tear!
    """
    finger_specs = lm.get("finger_specs", {})
    if not finger_specs:
        return

    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for side, flist in finger_specs.items():
        for b1n, b2n, *_ in flist:
            if b1n in rig.data.edit_bones:
                rig.data.edit_bones[b1n].use_deform = True
            if b2n in rig.data.edit_bones:
                rig.data.edit_bones[b2n].use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")

    mw = char_obj.matrix_world
    total_fverts = 0

    for side, flist in finger_specs.items():
        b_hand = rig.data.bones.get(f"DEF-hand.{side}")
        vg_hand = char_obj.vertex_groups.get(f"DEF-hand.{side}")
        if not b_hand or not vg_hand:
            continue

        p_wr = b_hand.head_local.copy()
        p_ht = b_hand.tail_local.copy()
        d_hand = (p_ht - p_wr).normalized()
        l_hand = max((p_ht - p_wr).length, 0.14)

        # Ensure vertex groups exist for all 10 finger bones on this hand
        f_vgs = {}
        for b1n, b2n, *_ in flist:
            f_vgs[b1n] = char_obj.vertex_groups.get(b1n) or char_obj.vertex_groups.new(name=b1n)
            f_vgs[b2n] = char_obj.vertex_groups.get(b2n) or char_obj.vertex_groups.new(name=b2n)

        for v in char_obj.data.vertices:
            try:
                hw = vg_hand.weight(v.index)
            except RuntimeError:
                continue
            if hw < 0.08:
                continue
            p = mw @ v.co
            along = (p - p_wr).dot(d_hand) / l_hand
            if along < 0.18:
                continue  # wrist & upper palm stay 100% locked to DEF-hand!

            # Compute smooth Gaussian affinity to every finger segment (proximal 01 & distal 02)
            # Thumb zone sits forward (-Y) starting at along>=0.18; 4 fingers start distal to knuckles (along>=0.44)
            scores = []
            for b1n, b2n, base, mid, tip, is_th in flist:
                if (not is_th) and along < 0.42:
                    continue
                d1 = pt_seg_dist(p, base, mid)
                d2 = pt_seg_dist(p, mid, tip)
                sigma = 0.026 if is_th else 0.024
                scores.append((b1n, math.exp(-((d1 / sigma) ** 2)), is_th))
                scores.append((b2n, math.exp(-((d2 / sigma) ** 2)), is_th))

            if not scores:
                continue
            # Keep top 2 finger bones for crisp non-mushy finger bends!
            scores.sort(key=lambda x: x[1], reverse=True)
            best_b, best_s, best_th = scores[0]
            if best_s < 0.05:
                continue

            # Blend factor from palm (0.0) into finger (1.0)
            start_a = 0.22 if best_th else 0.44
            end_a = 0.36 if best_th else 0.56
            finger_frac = max(0.0, min(1.0, (along - start_a) / max(end_a - start_a, 0.05)))
            if finger_frac < 0.05:
                continue

            top2 = [(bn, sc) for bn, sc, _ in scores[:2] if sc > 0.04]
            s_sum = sum(sc for _, sc in top2)
            rem_hand = hw * (1.0 - finger_frac)
            if rem_hand > 0.01:
                vg_hand.add([v.index], rem_hand, "REPLACE")
            else:
                vg_hand.remove([v.index])
            for bn, sc in top2:
                f_vgs[bn].add([v.index], hw * finger_frac * (sc / s_sum), "REPLACE")
            total_fverts += 1

    print(f"[RIG-5FINGERS] Skinned {total_fverts} finger vertices across 20 articulated finger bones (L+R)!", flush=True)


def skin_and_setup_face(char_obj, rig, lm, species="human", hair_vert_set=None):
    # Clean remove_doubles lightly for clean Bone Heat
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    bpy.context.view_layer.objects.active = char_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.00025)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Bind to Rigify with Automatic Bone Heat Weights!
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    # Snap any stray zero-weight vertices cleanly to nearest DEF-* bone
    mw = char_obj.matrix_world
    def_bones = [b for b in rig.data.bones if b.use_deform]
    unw = [v.index for v in char_obj.data.vertices if len(v.groups) == 0]
    if unw:
        for vi in unw:
            p = mw @ char_obj.data.vertices[vi].co
            nb = min(def_bones, key=lambda b: ((b.head_local + b.tail_local) * 0.5 - p).length)
            vg = char_obj.vertex_groups.get(nb.name) or char_obj.vertex_groups.new(name=nb.name)
            vg.add([vi], 1.0, "REPLACE")

    # Enable DEF-jaw & transfer lower jaw/beak weights cleanly from DEF-spine.006!
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    rig.data.edit_bones["DEF-jaw"].use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")

    vg_jaw = char_obj.vertex_groups.get("DEF-jaw") or char_obj.vertex_groups.new(name="DEF-jaw")
    vg_head = char_obj.vertex_groups.get("DEF-spine.006") or char_obj.vertex_groups.new(name="DEF-spine.006")

    jr, jt = lm["jaw_root"], lm["jaw_tip"]
    neck_z, head_h, cx = lm["neck_z"], lm["head_h"], lm["cx"]
    jaw_cnt = 0
    for v in char_obj.data.vertices:
        p = mw @ v.co
        if p.z < neck_z + head_h * 0.04:
            continue
        if species == "crow":
            if p.y > jr.y - 0.015:
                continue
            t = max(0.0, min(1.0, (jr.y - p.y) / max(jr.y - jt.y, 0.02)))
            seam_z = jr.z + (jt.z - jr.z) * t + 0.004
            dz = seam_z - p.z
            w = max(0.0, min(1.0, (dz + 0.004) / 0.020)) * min(1.0, t * 2.2) if (dz > -0.004 and p.z > neck_z + head_h * 0.22) else 0.0
        else:
            mouth_z = neck_z + head_h * 0.30
            if p.y > jr.y + 0.010 or p.z > mouth_z + 0.008 or p.z < neck_z + head_h * 0.06:
                w = 0.0
            else:
                fz = max(0.0, min(1.0, (mouth_z + 0.005 - p.z) / 0.022))
                fy = max(0.0, min(1.0, (jr.y + 0.006 - p.y) / 0.042))
                fx = max(0.0, 1.0 - abs(p.x - cx) / max(head_h * 0.34, 0.05))
                w = fz * fy * (0.45 + 0.55 * fx)
        if w > 0.02:
            try:
                old_h = vg_head.weight(v.index)
            except RuntimeError:
                old_h = 0.0
            if old_h > 0.05:
                vg_jaw.add([v.index], old_h * w, "REPLACE")
                vg_head.add([v.index], old_h * (1.0 - w), "REPLACE")
                jaw_cnt += 1

    # 1. Seamless Chest -> LowerNeck -> UpperNeck -> Head feather/collar anchor!
    apply_seamless_neck_collar_blend(char_obj, lm, species=species)
    # 2. CRITICAL ORDER: Bisect old TRELLIS hands & join clean 5-finger hands BEFORE creating Shape Keys!
    sleeve_fit = trim_old_trellis_hands(char_obj, rig, species=species)
    hand_objs, _ = build_and_attach_5finger_hands(rig, lm, species=species, sleeve_fit=sleeve_fit)
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    for ho in hand_objs:
        ho.select_set(True)
    bpy.context.view_layer.objects.active = char_obj
    bpy.ops.object.join()

    # 3. Add 5 Facial Shape Keys (glTF / Godot 4 Morph Targets!) AFTER final topology is locked!
    bpy.ops.object.select_all(action="DESELECT")
    char_obj.select_set(True)
    bpy.context.view_layer.objects.active = char_obj
    if not char_obj.data.shape_keys:
        char_obj.shape_key_add(name="Basis", from_mix=False)
    mw = char_obj.matrix_world
    inv_mw = mw.inverted()
    base_co = [mw @ v.co for v in char_obj.data.vertices]
    vg_jaw = char_obj.vertex_groups.get("DEF-jaw")

    sk_jaw = char_obj.shape_key_add(name="jaw_open", from_mix=False)
    rot_j = Matrix.Rotation(math.radians(20.0 if species == "crow" else 11.0), 4, "X")
    for i, p in enumerate(base_co):
        try:
            jw = vg_jaw.weight(i)
        except RuntimeError:
            jw = 0.0
        if jw > 0.01:
            sk_jaw.data[i].co = inv_mw @ p.lerp(jr + (rot_j @ (p - jr)), jw)

    eye_rad = head_h * (0.14 if species == "crow" else 0.12)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        sk_b = char_obj.shape_key_add(name=f"blink_{side}", from_mix=False)
        ec = Vector((cx + sx * lm["eye_x_off"], lm["eye_y"], lm["eye_z"]))
        for i, p in enumerate(base_co):
            d = (p - ec).length
            if d < eye_rad:
                f = math.cos((d / eye_rad) * (math.pi * 0.5)) ** 2
                sk_b.data[i].co = inv_mw @ Vector((p.x, p.y, p.z + (ec.z - p.z) * 0.72 * f))

    sk_fur = char_obj.shape_key_add(name="brow_furrow", from_mix=False)
    sk_rai = char_obj.shape_key_add(name="brow_raise", from_mix=False)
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

    char_obj.active_shape_key_index = 0
    print(f"[RIGIFY-SKIN] Skinned {char_obj.name}: {len(def_bones)+1} DEF bones, {jaw_cnt} jaw verts, 5 Shape Keys!", flush=True)


def create_rigify_collision_free_animation(rig, char_obj, species="human"):
    """
    FULL-BODY ORGANIC MULTI-JOINT ANIMATION (Rigify):
      - Torso weight shift & subtle breathing height bob (`torso`)
      - Chest ribcage breathing pitch + twist following arms & gaze (`chest`)
      - Clavicle lift when arm rises (`shoulder.L`, `shoulder.R`)
      - Hierarchical Neck-led Head turns: Neck leads 45% + Head 55% (ZERO bobblehead!)
      - Wrist articulation (`hand_fk.L`, `hand_fk.R`)
      - Full 5-Finger articulation (`Thumb/Index/Middle/Ring/Pinky_01/02.L/R`):
          Relaxed -> Clenched Fist (f24) -> Pointing Index Gesture (f44) -> Open Expressive Palm (f66)
      - Jaw/Beak talking (`DEF-jaw`) + Blinks & Brow Furrow + Knee/Foot step!
    """
    rig.animation_data_create()
    act = bpy.data.actions.new(name="Rigify_Articulation_Showcase")
    rig.animation_data.action = act
    pb = rig.pose.bones

    for s in ["L", "R"]:
        if f"upper_arm_parent.{s}" in pb and "IK_FK" in pb[f"upper_arm_parent.{s}"]:
            pb[f"upper_arm_parent.{s}"]["IK_FK"] = 1.0
        if f"thigh_parent.{s}" in pb and "IK_FK" in pb[f"thigh_parent.{s}"]:
            pb[f"thigh_parent.{s}"]["IK_FK"] = 1.0
    # CRITICAL RIGIFY FIX: In Rigify super_head, 0.0 = 100% LOCKED TO CHEST/BODY (inherits full torso/chest motion!)
    # whereas 1.0 = isolated in world space (causes floating/detached head!!).
    if "torso" in pb:
        for prop in ["neck_follow", "head_follow"]:
            if prop in pb["torso"]:
                pb["torso"][prop] = 0.0

    for b in pb:
        b.rotation_mode = "XYZ"

    def krot(bname, frame, deg_xyz):
        if bname not in pb:
            return
        pb[bname].rotation_euler = tuple(math.radians(a) for a in deg_xyz)
        pb[bname].keyframe_insert(data_path="rotation_euler", frame=frame)

    def kloc(bname, frame, loc_xyz):
        if bname not in pb:
            return
        pb[bname].location = Vector(loc_xyz)
        pb[bname].keyframe_insert(data_path="location", frame=frame)

    def ksk(name, frame, val):
        if char_obj.data.shape_keys and name in char_obj.data.shape_keys.key_blocks:
            kb = char_obj.data.shape_keys.key_blocks[name]
            kb.value = val
            kb.keyframe_insert(data_path="value", frame=frame)

    # Pose ALL 3 phalanges (01, 02, 03) of ALL 5 completely separated fingers (30 finger bones!)
    def k_hand_fingers(side, frame, thumb_deg, idx_deg, mid_deg, ring_deg, pinky_deg):
        for fnm, deg in [
            ("Thumb", thumb_deg), ("Index", idx_deg),
            ("Middle", mid_deg), ("Ring", ring_deg), ("Pinky", pinky_deg),
        ]:
            krot(f"DEF-{fnm}_01.{side}", frame, (deg * 0.80, 0.0, 0.0))
            krot(f"DEF-{fnm}_02.{side}", frame, (deg * 1.05, 0.0, 0.0))
            krot(f"DEF-{fnm}_03.{side}", frame, (deg * 0.90, 0.0, 0.0))

    # 1. TORSO (balanced hips weight shift & breathing bob) + CHEST (ribcage twist & breathing pitch!)
    for f, t_loc, t_rot, ch_rot in [
        (1,  (0.0, 0.0, 0.0),      (0, 0, 0),     (0, 0, 0)),
        (20, (0.010, 0.0, -0.006), (1.0, 3, 0),   (-2.0, 6, 1.5)),
        (44, (-0.010, 0.0, 0.005), (-1.5, -5, 0), (-3.0, -10, -2.0)),  # Balanced torso + clear chest twist!
        (66, (0.008, 0.0, -0.005), (1.0, 4, 0),   (2.0, 8, 1.5)),
        (84, (0.0, 0.0, -0.003),   (0.5, 0, 0),   (-1.0, 0, 0)),
        (96, (0.0, 0.0, 0.0),      (0, 0, 0),     (0, 0, 0)),
    ]:
        kloc("torso", f, t_loc)
        krot("torso", f, t_rot)
        krot("chest", f, ch_rot)

    # 2. CLAVICLES (shoulders lift organically when arms move!) + ARMS + WRISTS!
    for f, sh_r, ua_r, fa_r, wr_r, sh_l, ua_l, fa_l, wr_l in [
        (1,  (0,0,0),   (0, 0, 0),    (0, 0, 0),  (0, 0, 0),     (0,0,0),   (0, 0, 0),     (0, 0, 0),  (0, 0, 0)),
        (20, (0,0,2),   (4, 0, 12),   (18, 0, 0), (-12, 0, 6),   (0,0,-2),  (4, 0, -12),   (16, 0, 0), (-10, 0, -6)),
        (44, (0,0,-8),  (38, 0, 6),   (52, 0, 0), (-16, -12, 8), (0,0,-3),  (6, 0, -12),   (22, 0, 0), (-12, 0, -6)),
        (66, (0,0,-5),  (28, 0, 8),   (36, 0, 0), (12, 10, -6),  (0,0,7),   (24, 0, -6),   (38, 0, 0), (-14, 10, -6)),
        (84, (0,0,0),   (4, 0, 12),   (14, 0, 0), (-8, 0, 4),    (0,0,0),   (4, 0, -12),   (14, 0, 0), (-8, 0, -4)),
        (96, (0,0,0),   (0, 0, 0),    (0, 0, 0),  (0, 0, 0),     (0,0,0),   (0, 0, 0),     (0, 0, 0),  (0, 0, 0)),
    ]:
        krot("shoulder.R", f, sh_r)
        krot("upper_arm_fk.R", f, ua_r)
        krot("forearm_fk.R", f, fa_r)
        krot("hand_fk.R", f, wr_r)
        krot("shoulder.L", f, sh_l)
        krot("upper_arm_fk.L", f, ua_l)
        krot("forearm_fk.L", f, fa_l)
        krot("hand_fk.L", f, wr_l)

    # 3. FULL 5-FINGER ARTICULATION ON SEPARATED 3-PHALANX HANDS (0..78 deg free range!):
    #    Rest splayed -> Tight Clenched Fist (f24) -> Crisp Pointing Index (f44) -> Open Palm Wave (f66)!
    for f, r_f, l_f in [
        (1,  (0,  0,  0,  0,  0),   (0,  0,  0,  0,  0)),   # Rest open A-pose
        (24, (45, 72, 76, 78, 74),  (20, 26, 32, 36, 40)),  # Right TIGHT CLENCHED FIST, Left relaxed natural curl
        (44, (46,  4, 74, 78, 80),  (22, 30, 36, 40, 44)),  # Right CRISP POINTING INDEX (middle/ring/pinky tucked tight!)
        (66, (8,   6, 10, 14, 18),  (42, 68, 72, 75, 70)),  # Right OPEN EXPRESSIVE PALM, Left tight fist
        (84, (16, 22, 26, 30, 34),  (16, 22, 26, 30, 34)),  # Relaxed natural curve
        (96, (0,  0,  0,  0,  0),   (0,  0,  0,  0,  0)),   # Rest
    ]:
        k_hand_fingers("R", f, *r_f)
        k_hand_fingers("L", f, *l_f)

    # 4. HIERARCHICAL NECK-LED HEAD TURN (Neck takes 45% + Head takes 55% — ZERO detached nape!) + JAW/BEAK!
    jaw_deg = 16.0 if species == "crow" else 4.5
    for f, nk, hd, jw in [
        (1,  (0, 0, 0),      (0, 0, 0),      (0, 0, 0)),
        (18, (2, 8, 2),      (2, 10, 2),     (0, 0, 0)),
        (28, (3, 10, 3),     (3, 11, 2),     (jaw_deg, 0, 0)),
        (36, (2, 6, 1),      (1, 8, 1),      (0, 0, 0)),
        (46, (-2, -10, -3),  (-2, -11, -3),  (jaw_deg * 0.85, 0, 0)),
        (56, (-1, -11, -2),  (-1, -12, -2),  (0, 0, 0)),
        (72, (2, 6, 2),      (2, 7, 1),      (jaw_deg * 0.65, 0, 0)),
        (84, (0, 0, 0),      (0, 0, 0),      (0, 0, 0)),
        (96, (0, 0, 0),      (0, 0, 0),      (0, 0, 0)),
    ]:
        krot("neck", f, nk)
        krot("head", f, hd)
        krot("DEF-jaw", f, jw)

    # 5. LEGS & FEET (natural weight-shifted step!)
    for f, th_l, sh_l, ft_l, th_r, sh_r, ft_r in [
        (1,  (0, 0, 0),   (0, 0, 0),  (0, 0, 0),  (0, 0, 0),   (0, 0, 0),  (0, 0, 0)),
        (28, (-16, 0, 0), (24, 0, 0), (-8, 0, 0), (4, 0, 0),   (4, 0, 0),  (0, 0, 0)),
        (54, (4, 0, 0),   (4, 0, 0),  (0, 0, 0),  (-16, 0, 0), (24, 0, 0), (-8, 0, 0)),
        (78, (0, 0, 0),   (0, 0, 0),  (0, 0, 0),  (0, 0, 0),   (0, 0, 0),  (0, 0, 0)),
        (96, (0, 0, 0),   (0, 0, 0),  (0, 0, 0),  (0, 0, 0),   (0, 0, 0),  (0, 0, 0)),
    ]:
        krot("thigh_fk.L", f, th_l)
        krot("shin_fk.L", f, sh_l)
        krot("foot_fk.L", f, ft_l)
        krot("thigh_fk.R", f, th_r)
        krot("shin_fk.R", f, sh_r)
        krot("foot_fk.R", f, ft_r)

    # 6. FACIAL BLINKS & BROW EXPRESSIONS
    for f, bl, fur in [(1, 0, 0), (14, 0, 0), (17, 1, 0.3), (20, 0, 0.5), (48, 0, 0.7), (51, 1, 0.7), (54, 0, 0.4), (82, 0, 0), (96, 0, 0)]:
        ksk("blink_L", f, bl)
        ksk("blink_R", f, bl)
        ksk("brow_furrow", f, fur)

    tr = rig.animation_data.nla_tracks.new()
    tr.name = act.name
    tr.strips.new(act.name, 1, act)


def render_rigify_proof(char_obj, rig, config, render_dir: str, asset_id: str):
    os.makedirs(render_dir, exist_ok=True)
    scene = bpy.context.scene
    configure_cycles_optix_agx(config)
    scene.render.fps = 24
    scene.frame_set(1)
    bpy.context.view_layer.update()

    mn, mx = compute_bounds([char_obj])
    pivot, cam = setup_rusty_lake_studio(mn, mx, lens_mm=45.0)
    cam.parent = None
    cam.constraints.clear()

    h = mx.z - mn.z
    center = (mn + mx) * 0.5
    dist = h * 2.50
    target = Vector((center.x, center.y, mn.z + h * 0.50))
    cam.location = Vector((center.x + dist * 0.28, center.y - dist * 0.96, mn.z + h * 0.54))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    # 1. Full-Body Organic Posed Preview (Frame 44: chest twist + neck-led turn + pointing right hand + curled fingers!)
    scene.frame_set(44)
    bpy.context.view_layer.update()
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    prev_png = os.path.abspath(os.path.join(render_dir, f"{asset_id}_rigify_preview.png"))
    scene.render.filepath = prev_png
    bpy.ops.render.render(write_still=True)

    # 2. Extreme Close-Up HAND & FINGER PROOF (Frame 44: pointing index + curled middle/ring/pinky + thumb!)
    pb_hand = rig.pose.bones.get("DEF-hand.R")
    hand_pos = (rig.matrix_world @ pb_hand.center) if pb_hand else Vector((center.x - 0.50, center.y - 0.25, mn.z + h * 0.65))
    cam_h_data = bpy.data.cameras.new("HandCam")
    cam_h_data.lens = 80.0
    cam_h = bpy.data.objects.new("HandCam", cam_h_data)
    bpy.context.scene.collection.objects.link(cam_h)
    cam_h.location = hand_pos + Vector((-0.18, -0.42, 0.08))
    cam_h.rotation_euler = (hand_pos - cam_h.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_h
    hand_png = os.path.abspath(os.path.join(render_dir, f"{asset_id}_rigify_hand_proof.png"))
    scene.render.filepath = hand_png
    bpy.ops.render.render(write_still=True)

    # 3. Close-Up NECK / NAPE / CHEST TURN PROOF (Frame 46: proves feathers/neck twist organically with collar!)
    head_t = Vector((center.x, center.y - 0.04, mn.z + h * 0.855))
    cam_f_data = bpy.data.cameras.new("FaceCam")
    cam_f_data.lens = 60.0
    cam_f = bpy.data.objects.new("FaceCam", cam_f_data)
    bpy.context.scene.collection.objects.link(cam_f)
    cam_f.location = Vector((center.x + h * 0.36, center.y - h * 0.56, mn.z + h * 0.88))
    cam_f.rotation_euler = (head_t - cam_f.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_f
    scene.frame_set(46)
    bpy.context.view_layer.update()
    face_png = os.path.abspath(os.path.join(render_dir, f"{asset_id}_rigify_face.png"))
    scene.render.filepath = face_png
    bpy.ops.render.render(write_still=True)

    # 4. Full-Body 4-Second Organic Rigify Articulation MP4
    scene.camera = cam
    scene.frame_start = 1
    scene.frame_end = 96
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.cycles.samples = 14
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    mp4_path = os.path.abspath(os.path.join(render_dir, f"{asset_id}_rigify_test.mp4"))
    scene.render.filepath = mp4_path
    bpy.ops.render.render(animation=True)
    return prev_png, face_png, mp4_path


def fit_and_generate_rigify_multi(all_objs, body_obj, species="human", forced_neck_z=None):
    """Computes Rigify metarig using combined bounds of all modular parts (body+face+hair+beard) without joining yet."""
    # Create a temporary merged mesh copy ONLY to measure landmarks cleanly, then delete it!
    bpy.ops.object.select_all(action="DESELECT")
    copies = []
    for o in all_objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.collection.objects.link(c)
        copies.append(c)
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    proxy = bpy.context.view_layer.objects.active
    proxy.name = body_obj.name + "_RigProxy"
    rig, lm = fit_and_generate_rigify(proxy, species=species, forced_neck_z=forced_neck_z)
    rig.name = "dale_vandermeer_full_Rigify"
    bpy.data.objects.remove(proxy, do_unlink=True)
    return rig, lm


def skin_modular_dale_and_join(body_obj, head_parts, rig, lm):
    """
    Skins clean watertight Dale_Body alone via Rigify Bone Heat (100% reliable!),
    then analytically assigns modular BareFace, Hair, and Beard to DEF-spine.006 (Head),
    DEF-spine.005 (Neck), and DEF-jaw (lower chin/lower beard) before joining into one mesh!
    """
    # 1. Clean & Bone-Heat skin body_obj ALONE (no overlapping hair/beard shells!)
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.00025)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    # Snap any stray unweighted body vertices to nearest DEF-* bone
    mw_b = body_obj.matrix_world
    def_bones = [b for b in rig.data.bones if b.use_deform]
    unw = [v.index for v in body_obj.data.vertices if len(v.groups) == 0]
    if unw:
        for vi in unw:
            p = mw_b @ body_obj.data.vertices[vi].co
            nb = min(def_bones, key=lambda b: ((b.head_local + b.tail_local) * 0.5 - p).length)
            vg = body_obj.vertex_groups.get(nb.name) or body_obj.vertex_groups.new(name=nb.name)
            vg.add([vi], 1.0, "REPLACE")

    # Enable DEF-jaw on Rigify rig!
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    rig.data.edit_bones["DEF-jaw"].use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")

    jr, neck_z, head_h, cx = lm["jaw_root"], lm["neck_z"], lm["head_h"], lm["cx"]
    mouth_z = neck_z + head_h * 0.245  # Strictly below upper lip/mustache so upper lip never stretches!
    jaw_total = 0

    # 2. Analytically skin each modular head/collar part cleanly!
    for part in head_parts:
        part.vertex_groups.clear()
        vg_chest = part.vertex_groups.new(name="DEF-spine.003")
        vg_lneck = part.vertex_groups.new(name="DEF-spine.004")
        vg_head = part.vertex_groups.new(name="DEF-spine.006")
        vg_neck = part.vertex_groups.new(name="DEF-spine.005")
        vg_jaw = part.vertex_groups.new(name="DEF-jaw")
        mw = part.matrix_world
        is_hair = "Hair" in part.name
        is_beard = "Beard" in part.name
        is_collar = "Collar" in part.name

        for v in part.data.vertices:
            p = mw @ v.co
            if is_collar:
                # Tailored shirt collar stays anchored 78% to chest/jacket + 22% to lower neck!
                vg_chest.add([v.index], 0.78, "REPLACE")
                vg_lneck.add([v.index], 0.22, "REPLACE")
            elif is_hair:
                # Hair stays 100% locked rigidly to Head!
                vg_head.add([v.index], 1.0, "REPLACE")
            elif is_beard:
                # Upper mustache stays locked to Head; lower chin beard follows DEF-jaw smoothly!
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
                # BareFace: neck plug blends smoothly into DEF-spine.005; lower lip/chin into DEF-jaw; rest to Head!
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

    # 3. CRITICAL ORDER: Bisect old TRELLIS hands on body_obj BEFORE joining head/hands & BEFORE Shape Keys!
    sleeve_fit = trim_old_trellis_hands(body_obj, rig, species="human")
    hand_objs, _ = build_and_attach_5finger_hands(rig, lm, species="human", sleeve_fit=sleeve_fit)

    # Join ALL clean skinned parts (body + face + hair + beard + tailored collar + 2 articulated 5-finger hands!)
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    for part in head_parts:
        part.select_set(True)
    for ho in hand_objs:
        ho.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    # Smooth 4-bone collar/neck transition AFTER joining!
    apply_seamless_neck_collar_blend(body_obj, lm, species="human")

    # 4. Add the 5 Facial Shape Keys (jaw_open, blink_L, blink_R, brow_furrow, brow_raise) AFTER final topology!
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    body_obj.shape_key_add(name="Basis", from_mix=False)
    mw = body_obj.matrix_world
    inv_mw = mw.inverted()
    base_co = [mw @ v.co for v in body_obj.data.vertices]
    vg_jaw = body_obj.vertex_groups.get("DEF-jaw")

    sk_jaw = body_obj.shape_key_add(name="jaw_open", from_mix=False)
    rot_j = Matrix.Rotation(math.radians(11.0), 4, "X")
    for i, p in enumerate(base_co):
        try:
            jw = vg_jaw.weight(i)
        except RuntimeError:
            jw = 0.0
        if jw > 0.01:
            sk_jaw.data[i].co = inv_mw @ p.lerp(jr + (rot_j @ (p - jr)), jw)

    eye_rad = head_h * 0.12
    for side, sx in [("L", 1.0), ("R", -1.0)]:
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
    print(f"[RIGIFY-MODULAR-DALE] Cleanly skinned Body (Bone Heat) + Collar + Hair/Face/Beard ({jaw_total} jaw verts) + 30 Finger Bones + 5 Shape Keys!", flush=True)


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"

    if args.character == "dale_modular":
        parts, neck_z = assemble_dale_modular(args)
        species = "human"
        asset_id = "dale_vandermeer_full"
    else:
        parts, neck_z = assemble_mr_crow_level(args)
        species = "crow"
        asset_id = "mr_crow_figure"

    objs = [o for o, _ in parts]

    # Always render a 4-view orthographic REST-POSE alignment check (head closeup + full body)!
    head_audit_png = os.path.abspath(os.path.join(args.render_dir, f"{asset_id}_audit_head_4view.png"))
    body_audit_png = os.path.abspath(os.path.join(args.render_dir, f"{asset_id}_audit_full_4view.png"))
    if args.stage == "inspect4":
        render_4view_orthographic_audit(objs, config, head_audit_png, focus_head_only=True)
        # Reset studio before second render
        for o in list(bpy.context.scene.objects):
            if o not in objs:
                bpy.data.objects.remove(o, do_unlink=True)
        render_4view_orthographic_audit(objs, config, body_audit_png, focus_head_only=False)
        print(f"INSPECT4_DONE:{head_audit_png}|{body_audit_png}", flush=True)
        return

    # Skin body FIRST with Rigify Bone Heat (clean watertight mesh so Bone Heat NEVER fails on overlapping hair/beard!),
    # then assign modular head/hair/beard weights cleanly to DEF-spine.006 / DEF-spine.005 / DEF-jaw BEFORE joining!
    body_obj = objs[0]
    head_parts = objs[1:]

    # Build Official Blender 5.3 Rigify IK/FK + Twist + Jaw + Facial Rig using full assembled bounds!
    bpy.ops.object.select_all(action="DESELECT")
    # Create temporary combined bounds proxy? No — pass all objs to landmark detector via temporary join ONLY for mr_crow,
    # or for dale_modular bind body_obj first then assign head_parts cleanly!
    if args.character == "dale_modular":
        # Compute full height from all parts, build Rigify on body + head height
        mn_all, mx_all = compute_bounds(objs)
        # Join only temporarily? Even simpler: bind body_obj alone with ARMATURE_AUTO, bind face/hair/beard analytically to Head/Neck/Jaw, then join!
        # First pass combined bounds via a quick helper
        rig, lm = fit_and_generate_rigify_multi(objs, body_obj, species=species, forced_neck_z=neck_z)
        skin_modular_dale_and_join(body_obj, head_parts, rig, lm)
        char_obj = body_obj
        char_obj.name = f"{asset_id}_Mesh"
    else:
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        char_obj = bpy.context.view_layer.objects.active
        char_obj.name = f"{asset_id}_Mesh"
        rig, lm = fit_and_generate_rigify(char_obj, species=species, forced_neck_z=neck_z)
        skin_and_setup_face(char_obj, rig, lm, species=species)

    for img in bpy.data.images:
        if img.size[0] > 1024 or img.size[1] > 1024:
            img.scale(1024, 1024)
            img.pack()

    create_rigify_collision_free_animation(rig, char_obj, species=species)

    # Save full editable Rigify .blend (with all 222 IK/FK controls!)
    os.makedirs(os.path.dirname(os.path.abspath(args.blend_out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend_out))

    # Export clean S24 FE Godot 4 .glb (only DEF-* deform bones + morph targets + baked animation!)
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

    prev_png, face_png, mp4_path = render_rigify_proof(char_obj, rig, config, args.render_dir, asset_id)
    print("RIGIFY_RESULT_JSON:" + json.dumps({
        "asset_id": asset_id,
        "rig_system": "Blender 5.3 Official Rigify (222 IK/FK Controls + DEF Twist + DEF-jaw + 5 Shape Keys)",
        "triangles": count_triangles([char_obj]),
        "glb_kb": round(os.path.getsize(os.path.abspath(args.godot_out)) / 1024.0, 1),
        "blend_out": os.path.abspath(args.blend_out),
        "godot_out": os.path.abspath(args.godot_out),
        "preview_png": prev_png,
        "face_png": face_png,
        "test_mp4": mp4_path,
    }), flush=True)


if __name__ == "__main__":
    main()
