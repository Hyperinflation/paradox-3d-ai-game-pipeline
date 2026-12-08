"""
Blender 5.3 Procedural Hero Asset: Cube Escape Paradox — Detective Writing Desk
--------------------------------------------------------------------------------
Builds an aged mahogany 1960s detective desk in real meters (W=1.40m, D=0.72m, H=0.78m)
with 3 HOLLOW sliding drawers (so pickup keys/notes physically sit inside them!):

  Desk_Frame          (Dark mahogany frame, tabletop, carved legs, open drawer bays)
  Desk_Blotter        (Muted olive-green worn leather writing pad on top)
  Desk_Drawer_Left    (Hollow sliding drawer + brass handle)
  Desk_Drawer_Center  (Wide hollow center drawer + brass keyhole — lockable!)
  Desk_Drawer_Right   (Hollow sliding drawer + brass handle)
"""

import argparse
import json
import os
import sys

import bpy
import bmesh
from mathutils import Vector

PIPELINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

from studio_render_utils import (
    load_pipeline_config,
    compute_bounds,
    count_triangles,
    export_mobile_glb,
    configure_cycles_optix_agx,
    setup_rusty_lake_studio,
    render_preview_and_turntable,
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="")
    parser.add_argument("--godot-out", required=True)
    parser.add_argument("--render-dir", required=True)
    parser.add_argument("--skip-turntable", action="store_true")
    return parser.parse_args(argv)


def srgb_to_linear(c):
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c)


def make_wood_mat(name, base_srgb=(0.21, 0.11, 0.075), dark_srgb=(0.095, 0.048, 0.032), roughness=0.75):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (10.0, 2.5, 2.5)
    ns = nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 5.5
    ns.inputs["Detail"].default_value = 6.0
    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.28
    rp.color_ramp.elements[0].color = (*srgb_to_linear(dark_srgb), 1.0)
    rp.color_ramp.elements[1].position = 0.74
    rp.color_ramp.elements[1].color = (*srgb_to_linear(base_srgb), 1.0)
    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    links.new(ns.outputs["Fac"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    return mat


def make_simple_mat(name, srgb, metallic=0.0, roughness=0.80):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(srgb), 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res["verts"]:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2]


def create_obj(name, bm, mat, location=(0, 0, 0), bevel_w=0.004):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.data.materials.append(mat)
    if bevel_w > 0:
        b = obj.modifiers.new("Bevel", "BEVEL")
        b.width = bevel_w
        b.segments = 2
        b.limit_method = "ANGLE"
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=b.name)
        obj.select_set(False)
    return obj


def build_detective_desk():
    wood = make_wood_mat("Desk_Mahogany")
    wood_inner = make_wood_mat("Desk_DrawerWood", (0.28, 0.19, 0.12), (0.16, 0.10, 0.06), roughness=0.85)
    leather = make_simple_mat("Desk_LeatherBlotter", (0.12, 0.17, 0.13), metallic=0.0, roughness=0.82)
    brass = make_simple_mat("Desk_Brass", (0.72, 0.56, 0.25), metallic=0.88, roughness=0.35)

    root = bpy.data.objects.new("DetectiveDesk_Root", None)
    bpy.context.scene.collection.objects.link(root)

    # 1. DESK FRAME (W=1.40m, D=0.72m, H=0.78m)
    bm = bmesh.new()
    # Tabletop (Z: 0.74 -> 0.78)
    add_box(bm, (0.0, 0.0, 0.76), (1.40, 0.72, 0.04))
    # Back apron panel
    add_box(bm, (0.0, 0.31, 0.44), (1.30, 0.03, 0.60))
    # Left & Right pedestal outer side panels
    add_box(bm, (-0.64, 0.0, 0.39), (0.035, 0.64, 0.70))
    add_box(bm, (0.64, 0.0, 0.39), (0.035, 0.64, 0.70))
    # Inner kneehole walls (leave central opening X: -0.26 -> +0.26)
    add_box(bm, (-0.28, 0.0, 0.39), (0.03, 0.64, 0.70))
    add_box(bm, (0.28, 0.0, 0.39), (0.03, 0.64, 0.70))
    # Pedestal bottom shelves & center apron underside
    add_box(bm, (-0.46, 0.0, 0.10), (0.36, 0.62, 0.03))
    add_box(bm, (0.46, 0.0, 0.10), (0.36, 0.62, 0.03))
    add_box(bm, (0.0, 0.0, 0.61), (0.56, 0.62, 0.025))  # Under center drawer
    # Lower side pedestal decorative door panels (solid lower storage)
    add_box(bm, (-0.46, -0.30, 0.34), (0.33, 0.025, 0.44))
    add_box(bm, (0.46, -0.30, 0.34), (0.33, 0.025, 0.44))
    # 4 corner legs/feet extending down to Z=0.0
    for lx in (-0.64, -0.28, 0.28, 0.64):
        for ly in (-0.29, 0.29):
            add_box(bm, (lx, ly, 0.05), (0.045, 0.045, 0.10))

    frame = create_obj("Desk_Frame", bm, wood, bevel_w=0.004)
    frame.parent = root

    # 2. LEATHER DESK BLOTTER ON TOP
    bm_b = bmesh.new()
    add_box(bm_b, (0.0, -0.04, 0.783), (0.76, 0.44, 0.006))
    blotter = create_obj("Desk_Blotter", bm_b, leather, bevel_w=0.002)
    blotter.parent = root

    # 3. HOLLOW SLIDING DRAWERS (Slide along -Y in Blender / +Z in Godot)
    def build_drawer(name, cx, cz, width, height, depth=0.52, has_keyhole=False):
        drawer_pivot = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(drawer_pivot)
        drawer_pivot.location = (cx, -0.31, cz)
        drawer_pivot.parent = root

        # Front mahogany faceplate
        bm_f = bmesh.new()
        add_box(bm_f, (0.0, 0.0, 0.0), (width, 0.024, height))
        front = create_obj(f"{name}_Front", bm_f, wood, bevel_w=0.003)
        front.parent = drawer_pivot

        # Hollow inner wooden box (bottom + left + right + back)
        bm_box = bmesh.new()
        iw = width - 0.025
        ih = height - 0.020
        add_box(bm_box, (0.0, depth * 0.5, -ih * 0.45), (iw, depth, 0.014))            # Bottom
        add_box(bm_box, (-iw * 0.48, depth * 0.5, 0.0), (0.015, depth, ih))            # Left wall
        add_box(bm_box, (iw * 0.48, depth * 0.5, 0.0), (0.015, depth, ih))             # Right wall
        add_box(bm_box, (0.0, depth - 0.008, 0.0), (iw, 0.015, ih))                    # Back wall
        box = create_obj(f"{name}_Tray", bm_box, wood_inner, bevel_w=0.002)
        box.parent = drawer_pivot

        # Brass pull handle (+ keyhole plate for center lockable drawer)
        bm_h = bmesh.new()
        add_box(bm_h, (0.0, -0.026, 0.0), (0.10, 0.009, 0.012))     # Bar
        add_box(bm_h, (-0.044, -0.016, 0.0), (0.012, 0.022, 0.014)) # Left post
        add_box(bm_h, (0.044, -0.016, 0.0), (0.012, 0.022, 0.014))  # Right post
        if has_keyhole:
            add_box(bm_h, (0.0, -0.014, 0.032), (0.024, 0.005, 0.034))
        handle = create_obj(f"{name}_Handle", bm_h, brass, bevel_w=0.002)
        handle.parent = drawer_pivot
        return drawer_pivot

    build_drawer("Desk_Drawer_Left", -0.46, 0.66, width=0.33, height=0.13)
    build_drawer("Desk_Drawer_Center", 0.00, 0.68, width=0.52, height=0.10, has_keyhole=True)
    build_drawer("Desk_Drawer_Right", 0.46, 0.66, width=0.33, height=0.13)

    return root


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(args.render_dir, exist_ok=True)

    build_detective_desk()
    all_objs = list(bpy.context.scene.objects)
    mesh_objs = [o for o in all_objs if o.type == "MESH"]

    mob = config.get("mobile_export", {})
    glb_kb = export_mobile_glb(
        all_objs,
        args.godot_out,
        image_format=mob.get("image_format", "JPEG"),
        jpeg_quality=int(mob.get("jpeg_quality", 88)),
    )

    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    total_tris = count_triangles(mesh_objs)

    engine_str = configure_cycles_optix_agx(config)
    pivot, _ = setup_rusty_lake_studio(min_v, max_v, lens_mm=45.0)
    preview_png, turntable_mp4 = render_preview_and_turntable(
        pivot, args.render_dir, "detective_desk", config, skip_turntable=args.skip_turntable
    )

    dims = max_v - min_v
    report = {
        "asset_id": "detective_desk",
        "generator": "blender_5_3_procedural",
        "engine": engine_str,
        "total_triangles": total_tris,
        "glb_size_kb": glb_kb,
        "dimensions_m": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "hierarchy": [o.name for o in all_objs],
        "preview_png": os.path.abspath(preview_png),
        "turntable_mp4": os.path.abspath(turntable_mp4) if turntable_mp4 else None,
        "godot_glb": os.path.abspath(args.godot_out),
    }
    with open(os.path.join(args.render_dir, "detective_desk_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("PIPELINE_RESULT_JSON:" + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
