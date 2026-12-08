"""
Blender 5.3 Procedural Hero Asset: Cube Escape Paradox — 1960s Retro CRT Television
-----------------------------------------------------------------------------------
Builds an interactive wooden-cabinet 1960s CRT television in real meters (0.52m height)
with Godot 4-ready separate named hierarchy:

  TV_Cabinet         (Warm aged mahogany wooden shell + dark recessed CRT bezel + speaker grille)
  TV_Screen_Emit     (Dedicated curved screen mesh with PIL static/Paradox channel texture — swap with Godot CRT shader!)
  TV_Screen_Glass    (Slightly proud BLENDED curved glass cover for realistic reflections)
  TV_Knob_Channel    (Separate pivoted rotary channel knob)
  TV_Knob_Volume     (Separate pivoted rotary volume knob)
  TV_Antenna_Left    (Adjustable rabbit-ear chrome antenna)
  TV_Antenna_Right   (Adjustable rabbit-ear chrome antenna)
"""

import argparse
import json
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

PIPELINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

COMFY_SITE = r"C:\ComfyUI_Trellis\.venv\Lib\site-packages"
if os.path.isdir(COMFY_SITE) and COMFY_SITE not in sys.path:
    sys.path.append(COMFY_SITE)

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


def make_mat(name, srgb, metallic=0.0, roughness=0.75, spec=0.25):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(srgb), 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    return mat


def make_wood_mat(name, base_srgb=(0.24, 0.13, 0.08), dark_srgb=(0.11, 0.055, 0.035)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (12.0, 2.5, 2.5)
    ns = nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 5.0
    ns.inputs["Detail"].default_value = 5.0
    rp = nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.28
    rp.color_ramp.elements[0].color = (*srgb_to_linear(dark_srgb), 1.0)
    rp.color_ramp.elements[1].position = 0.72
    rp.color_ramp.elements[1].color = (*srgb_to_linear(base_srgb), 1.0)

    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    links.new(ns.outputs["Fac"], rp.inputs["Fac"])
    links.new(rp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.74
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.26
    return mat


def make_glass_mat(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear((0.55, 0.62, 0.60)), 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["Alpha"].default_value = 0.09
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.85
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def generate_tv_screen_texture(output_png, size=512):
    import subprocess
    gen_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_textures_pil.py")
    py_exec = r"C:\ComfyUI_Trellis\.venv\Scripts\python.exe"
    if os.path.exists(py_exec) and os.path.exists(gen_script):
        subprocess.run(
            [py_exec, gen_script, "--type", "tv_screen", "--output", output_png, "--size", str(size)],
            check=True,
        )
    if os.path.exists(output_png):
        bl_img = bpy.data.images.load(output_png)
        bl_img.pack()
        return bl_img
    bl_img = bpy.data.images.new("TVStaticFallback", width=256, height=256)
    bl_img.generated_color = (0.28, 0.34, 0.32, 1.0)
    return bl_img


def make_screen_emit_mat(screen_img):
    mat = bpy.data.materials.new("TV_Screen_Emit_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = screen_img
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.65
    bsdf.inputs["Roughness"].default_value = 0.35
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


def build_vintage_tv(render_dir):
    wood = make_wood_mat("TV_WoodCabinet")
    bezel_mat = make_mat("TV_DarkBezel", (0.12, 0.13, 0.12), metallic=0.05, roughness=0.65)
    panel_mat = make_mat("TV_ControlPanel", (0.28, 0.27, 0.24), metallic=0.2, roughness=0.58)
    brass = make_mat("TV_Brass", (0.72, 0.56, 0.26), metallic=0.88, roughness=0.34)
    chrome = make_mat("TV_Chrome", (0.76, 0.78, 0.78), metallic=0.92, roughness=0.22)
    glass = make_glass_mat("TV_Screen_Glass_Mat")
    screen_img = generate_tv_screen_texture(os.path.join(render_dir, "tv_screen_512.png"), 512)
    screen_mat = make_screen_emit_mat(screen_img)

    root = bpy.data.objects.new("VintageTV_Root", None)
    bpy.context.scene.collection.objects.link(root)

    # 1. WOODEN CABINET (W=0.58, D=0.38, H=0.44 + 0.04 feet + antenna = ~0.52m body)
    bm = bmesh.new()
    # 4 tapered rubber/wood feet
    for fx in (-0.23, 0.23):
        for fy in (-0.13, 0.13):
            add_box(bm, (fx, fy, 0.02), (0.04, 0.04, 0.04))

    # Main cabinet shell
    add_box(bm, (0.0, 0.02, 0.25), (0.58, 0.34, 0.42))
    # Rear CRT tube hump
    add_box(bm, (0.0, 0.22, 0.25), (0.32, 0.10, 0.26))
    # Top & bottom front wooden lip frame
    add_box(bm, (0.0, -0.16, 0.445), (0.58, 0.04, 0.03))
    add_box(bm, (0.0, -0.16, 0.055), (0.58, 0.04, 0.03))
    add_box(bm, (-0.275, -0.16, 0.25), (0.03, 0.04, 0.42))
    add_box(bm, (0.275, -0.16, 0.25), (0.03, 0.04, 0.42))
    cabinet = create_obj("TV_Cabinet", bm, wood, bevel_w=0.005)
    cabinet.parent = root

    # Front dark CRT bezel surrounding screen + right control strip
    bm_bz = bmesh.new()
    add_box(bm_bz, (-0.065, -0.155, 0.25), (0.39, 0.02, 0.35))
    bezel = create_obj("TV_Front_Bezel", bm_bz, bezel_mat, bevel_w=0.006)
    bezel.parent = root

    # Right control panel plate + slatted speaker grille
    bm_cp = bmesh.new()
    add_box(bm_cp, (0.195, -0.155, 0.25), (0.125, 0.022, 0.35))
    for i in range(6):
        add_box(bm_cp, (0.195, -0.167, 0.11 + i * 0.02), (0.095, 0.005, 0.006))
    cp = create_obj("TV_Control_Panel", bm_cp, panel_mat, bevel_w=0.002)
    cp.parent = root

    # 2. CURVED CRT SCREEN (Emit surface + BLENDED Glass cover)
    def build_curved_screen(name, mat, y_offset, w=0.34, h=0.28):
        bm_s = bmesh.new()
        nx, nz = 10, 8
        verts = []
        for iz in range(nz + 1):
            row = []
            vz = (iz / nz - 0.5) * h
            nz_norm = (iz / nz - 0.5) * 2.0
            for ix in range(nx + 1):
                vx = (ix / nx - 0.5) * w
                nx_norm = (ix / nx - 0.5) * 2.0
                bulge = 0.018 * (1.0 - 0.48 * (nx_norm ** 2 + nz_norm ** 2))
                v = bm_s.verts.new((vx - 0.065, y_offset - bulge, 0.25 + vz))
                row.append(v)
            verts.append(row)
        for iz in range(nz):
            for ix in range(nx):
                bm_s.faces.new((verts[iz][ix], verts[iz][ix + 1], verts[iz + 1][ix + 1], verts[iz + 1][ix]))
        mesh = bpy.data.meshes.new(f"{name}_mesh")
        bm_s.to_mesh(mesh)
        bm_s.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.data.materials.append(mat)
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
        # Planar UV map for crisp CRT texture / Godot shader
        uv = obj.data.uv_layers.new(name="UVMap")
        for poly in obj.data.polygons:
            for li in poly.loop_indices:
                co = obj.data.vertices[obj.data.loops[li].vertex_index].co
                u = (co.x + 0.065) / w + 0.5
                v = (co.z - 0.25) / h + 0.5
                uv.data[li].uv = (u, v)
        obj.parent = root
        return obj

    build_curved_screen("TV_Screen_Emit", screen_mat, y_offset=-0.163)
    glass_screen = build_curved_screen("TV_Screen_Glass", glass, y_offset=-0.169)
    glass_screen.visible_shadow = False

    # 3. SEPARATE ROTARY KNOBS (Channel & Volume)
    def build_knob(name, z_pos):
        bm_k = bmesh.new()
        res = bmesh.ops.create_cone(bm_k, cap_ends=True, segments=20, radius1=0.024, radius2=0.020, depth=0.022)
        for v in res["verts"]:
            v.co = Vector((v.co.x, v.co.z, v.co.y))
        add_box(bm_k, (0.0, -0.012, 0.0), (0.007, 0.008, 0.036))  # Grip pointer ridge
        knob = create_obj(name, bm_k, brass, location=(0.195, -0.172, z_pos), bevel_w=0.002)
        knob.parent = root
        return knob

    build_knob("TV_Knob_Channel", 0.355)
    build_knob("TV_Knob_Volume", 0.275)

    # 4. RABBIT-EAR ANTENNA ON TOP
    bm_ab = bmesh.new()
    res = bmesh.ops.create_cone(bm_ab, cap_ends=True, segments=16, radius1=0.04, radius2=0.032, depth=0.025)
    for v in res["verts"]:
        v.co += Vector((0.0, -0.02, 0.472))
    ant_base = create_obj("TV_Antenna_Base", bm_ab, bezel_mat, bevel_w=0.002)
    ant_base.parent = root

    for name, ang_y in (("TV_Antenna_Left", -34.0), ("TV_Antenna_Right", 34.0)):
        bm_a = bmesh.new()
        rod = bmesh.ops.create_cone(bm_a, cap_ends=True, segments=10, radius1=0.004, radius2=0.002, depth=0.22)
        for v in rod["verts"]:
            v.co.z += 0.11
        tip = bmesh.ops.create_uvsphere(bm_a, u_segments=10, v_segments=8, radius=0.007)
        for v in tip["verts"]:
            v.co.z += 0.22
        ant = create_obj(name, bm_a, chrome, location=(0.0, -0.02, 0.48), bevel_w=0.0)
        ant.rotation_euler = (math.radians(-10.0), math.radians(ang_y), 0.0)
        ant.parent = root

    return root


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(args.render_dir, exist_ok=True)

    build_vintage_tv(args.render_dir)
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
    pivot, _ = setup_rusty_lake_studio(min_v, max_v, lens_mm=50.0)
    preview_png, turntable_mp4 = render_preview_and_turntable(
        pivot, args.render_dir, "vintage_tv", config, skip_turntable=args.skip_turntable
    )

    dims = max_v - min_v
    report = {
        "asset_id": "vintage_tv",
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
    with open(os.path.join(args.render_dir, "vintage_tv_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("PIPELINE_RESULT_JSON:" + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
