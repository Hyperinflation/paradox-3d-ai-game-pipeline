"""
Shared Geometry, Material & Batch Export/Render Helpers for Paradox 3D Blender 5.3 Procedural Builders
"""

import json
import math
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


def srgb_to_linear(c):
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c)


def make_simple_mat(name, srgb, metallic=0.0, roughness=0.78, spec=0.25, emission_srgb=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(srgb), 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if emission_srgb and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*srgb_to_linear(emission_srgb), 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def make_wood_mat(name, base_srgb=(0.21, 0.11, 0.072), dark_srgb=(0.095, 0.048, 0.032), roughness=0.75, vertical=True):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.5, 2.5, 12.0) if vertical else (12.0, 2.5, 2.5)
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


def make_glass_mat(name, tint_srgb=(0.55, 0.64, 0.62), alpha=0.10, roughness=0.04):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(tint_srgb), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.85
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def make_image_mat(name, png_path, roughness=0.82, spec=0.18, repeat=(1.0, 1.0)):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    if os.path.exists(png_path):
        img = bpy.data.images.load(os.path.abspath(png_path), check_existing=True)
        img.pack()
        tex.image = img
    if repeat != (1.0, 1.0):
        tc = nodes.new("ShaderNodeTexCoord")
        mp = nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (repeat[0], repeat[1], 1.0)
        links.new(tc.outputs["UV"], mp.inputs["Vector"])
        links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    return mat


def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res["verts"]:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2]
    return res["verts"]


def create_obj(name, bm, mat, location=(0, 0, 0), bevel_w=0.003, parent=None, smooth=False):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    if mat:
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
    if smooth and len(obj.data.polygons) > 0:
        obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    if parent:
        obj.parent = parent
    return obj


def apply_box_uv(obj, scale=1.0):
    """Simple clean tri-planar/box UV projection for architectural & flat-faced procedural meshes."""
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv.data[li].uv = (co.x * scale, co.y * scale)
            elif ay >= ax:
                uv.data[li].uv = (co.x * scale, co.z * scale)
            else:
                uv.data[li].uv = (co.y * scale, co.z * scale)


def apply_front_planar_uv(obj, x_min, x_max, z_min, z_max):
    """Maps front (-Y) coordinates cleanly to UV [0, 1] x [0, 1]."""
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    dx = max(1e-5, x_max - x_min)
    dz = max(1e-5, z_max - z_min)
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x - x_min) / dx, (co.z - z_min) / dz)


def apply_top_planar_uv(obj, x_min, x_max, y_min, y_max):
    """Maps top (+Z) coordinates cleanly to UV [0, 1] x [0, 1]."""
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    dx = max(1e-5, x_max - x_min)
    dy = max(1e-5, y_max - y_min)
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv = ((co.x - x_min) / dx, (co.y - y_min) / dy)


def finalize_export_and_render(asset_id, config, godot_out, render_dir, lens_mm=48.0, skip_turntable=False, interior_cam=False):
    all_objs = list(bpy.context.scene.objects)
    mesh_objs = [o for o in all_objs if o.type == "MESH"]

    mob = config.get("mobile_export", {})
    glb_kb = export_mobile_glb(
        all_objs,
        godot_out,
        image_format=mob.get("image_format", "JPEG"),
        jpeg_quality=int(mob.get("jpeg_quality", 88)),
    )

    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    total_tris = count_triangles(mesh_objs)
    engine_str = configure_cycles_optix_agx(config)

    if interior_cam:
        # Special interior Detective Room camera (placed inside center of room looking around 360!)
        scene = bpy.context.scene
        world = bpy.data.worlds.new("RoomWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.02, 0.028, 0.024, 1.0)
            bg.inputs["Strength"].default_value = 0.25

        # Warm ceiling lamp point light + cool window fill inside room
        l1_d = bpy.data.lights.new("RoomCeilingLight", "POINT")
        l1_d.color = (1.0, 0.82, 0.58)
        l1_d.energy = 260.0
        l1_d.shadow_soft_size = 0.35
        l1 = bpy.data.objects.new("RoomCeilingLight", l1_d)
        scene.collection.objects.link(l1)
        l1.location = (0.0, 0.0, 2.55)

        l2_d = bpy.data.lights.new("RoomWindowFill", "AREA")
        l2_d.color = (0.58, 0.72, 0.80)
        l2_d.energy = 90.0
        l2_d.size = 1.6
        l2 = bpy.data.objects.new("RoomWindowFill", l2_d)
        scene.collection.objects.link(l2)
        l2.location = (-2.1, 0.0, 1.65)
        l2.rotation_euler = (0.0, math.radians(90.0), 0.0)

        pivot = bpy.data.objects.new("TurntablePivot", None)
        scene.collection.objects.link(pivot)
        pivot.location = (0.0, 0.0, 1.55)

        cam_data = bpy.data.cameras.new("PreviewCamera")
        cam_data.lens = 24.0
        cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj
        cam_obj.parent = pivot
        cam_obj.location = (0.0, 0.0, 0.0)
        cam_obj.rotation_euler = (math.radians(86.0), 0.0, math.radians(-35.0))
    else:
        pivot, _ = setup_rusty_lake_studio(min_v, max_v, lens_mm=lens_mm)

    preview_png, turntable_mp4 = render_preview_and_turntable(
        pivot, render_dir, asset_id, config, skip_turntable=skip_turntable
    )

    dims = max_v - min_v
    report = {
        "asset_id": asset_id,
        "generator": "blender_5_3_procedural",
        "engine": engine_str,
        "total_triangles": total_tris,
        "glb_size_kb": glb_kb,
        "dimensions_m": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "hierarchy": [o.name for o in all_objs],
        "preview_png": os.path.abspath(preview_png),
        "turntable_mp4": os.path.abspath(turntable_mp4) if turntable_mp4 else None,
        "godot_glb": os.path.abspath(godot_out),
    }
    os.makedirs(render_dir, exist_ok=True)
    with open(os.path.join(render_dir, f"{asset_id}_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"[DONE] {asset_id}: {total_tris} tris | {glb_kb} KB | {engine_str}")
    return report
