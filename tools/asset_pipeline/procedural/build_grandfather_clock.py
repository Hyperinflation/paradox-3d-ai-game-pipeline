"""
Blender 5.3 Procedural Hero Asset: Cube Escape Paradox — Grandfather Clock
--------------------------------------------------------------------------
Builds an interactive, glass-fronted antique Rusty Lake Grandfather Clock in real meters (2.15m)
with Godot 4-ready separate named hierarchy & exact mechanical pivots:

  Clock_Body            (Hollow dark mahogany cabinet, plinth, waist, sculpted bonnet & crown)
  Clock_Dial            (1024x1024 crisp Roman numeral parchment dial texture via PIL)
  Clock_Hand_Hour       (Pivoted at exact dial center for 04:25 puzzle rotation)
  Clock_Hand_Minute     (Pivoted at exact dial center for 04:25 puzzle rotation)
  Clock_Pendulum_Pivot  (Brass rod + lenticular bob pivoted at top of cavity for swing)
  Clock_Door_Pivot      (Left-hinged wooden waist door + brass knob + BLENDED glass pane)
  Clock_Door_Glass      (Child of Clock_Door_Pivot — Roughness=0.05, Alpha=0.14, BLENDED)

Exports S24 FE mobile GLB (JPEG-88, <1.5 MB) and renders Cycles OPTIX AgX preview + turntable.
"""

import argparse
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

# Allow importing Pillow from C:/ComfyUI_Trellis/.venv if Blender's bundled Python lacks PIL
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


def make_wood_material(name, base_srgb, dark_srgb, roughness=0.76):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")

    tex_coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2.5, 2.5, 14.0)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.65

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (*srgb_to_linear(dark_srgb), 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*srgb_to_linear(base_srgb), 1.0)

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.004

    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28
    return mat


def make_brass_material(name, base_srgb=(0.68, 0.54, 0.26), roughness=0.38):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(base_srgb), 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_iron_material(name, base_srgb=(0.08, 0.08, 0.09), roughness=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(base_srgb), 1.0)
    bsdf.inputs["Metallic"].default_value = 0.75
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_mobile_glass_material(name):
    """Crystal-clear mobile Godot + Cycles compatible glass (low Roughness + Alpha=0.09 + BLENDED)."""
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


def generate_dial_texture(output_png_path, size=1024, comfy_python=""):
    """Generates a sharp 1024x1024 aged Rusty Lake Roman numeral clock dial via ComfyUI Pillow env."""
    import subprocess
    gen_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_textures_pil.py")
    py_exec = comfy_python if (comfy_python and os.path.exists(comfy_python)) else r"C:\ComfyUI_Trellis\.venv\Scripts\python.exe"
    if os.path.exists(py_exec) and os.path.exists(gen_script):
        subprocess.run(
            [py_exec, gen_script, "--type", "clock_dial", "--output", output_png_path, "--size", str(size)],
            check=True,
        )
    if os.path.exists(output_png_path):
        bl_img = bpy.data.images.load(output_png_path)
        bl_img.pack()
        return bl_img
    bl_img = bpy.data.images.new("ClockDialFallback", width=512, height=512)
    bl_img.generated_color = (0.78, 0.72, 0.58, 1.0)
    return bl_img


def make_dial_material(dial_image):
    mat = bpy.data.materials.new("Clock_Dial_Mat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = dial_image
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.86
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.15
    return mat


def add_box(bm, center, size):
    mat = bmesh.ops.create_cube(bm, size=1.0)
    verts = mat["verts"]
    for v in verts:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2]
    return verts


def create_mesh_obj(name, bm, mat=None, location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    if mat:
        obj.data.materials.append(mat)
    # Bevel lightly for catching warm banker lamp highlights
    bev = obj.modifiers.new("SoftEdge", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bev.name)
    obj.select_set(False)
    return obj


def build_grandfather_clock(render_dir):
    wood_main = make_wood_material("Clock_Mahogany", (0.20, 0.10, 0.07), (0.09, 0.045, 0.03), roughness=0.74)
    wood_dark = make_wood_material("Clock_InteriorWood", (0.06, 0.035, 0.025), (0.03, 0.02, 0.015), roughness=0.88)
    brass = make_brass_material("Clock_Brass", (0.72, 0.56, 0.25), roughness=0.35)
    iron = make_iron_material("Clock_Iron", (0.06, 0.06, 0.07), roughness=0.42)
    glass = make_mobile_glass_material("Clock_Glass")

    dial_png = os.path.join(render_dir, "clock_dial_1024.png")
    dial_img = generate_dial_texture(dial_png, size=1024)
    dial_mat = make_dial_material(dial_img)

    # Root empty at bottom-center (0, 0, 0) for clean Godot import
    root = bpy.data.objects.new("GrandfatherClock_Root", None)
    bpy.context.scene.collection.objects.link(root)

    # 1. MAIN CABINET BODY (Height = 2.15m, Front faces -Y)
    bm = bmesh.new()
    # Base plinth (0.00 -> 0.46m)
    add_box(bm, (0, 0, 0.04), (0.54, 0.36, 0.08))        # Foot step
    add_box(bm, (0, 0, 0.24), (0.48, 0.32, 0.34))        # Base box
    add_box(bm, (0, -0.162, 0.24), (0.34, 0.015, 0.22))  # Front raised panel
    add_box(bm, (0, 0, 0.435), (0.52, 0.35, 0.05))       # Base molding lip

    # Hollow waist trunk (0.46 -> 1.48m): back, left, right walls (front left open for hinged glass door!)
    add_box(bm, (0, 0.125, 0.97), (0.40, 0.03, 1.02))    # Back panel
    add_box(bm, (-0.185, 0, 0.97), (0.03, 0.28, 1.02))   # Left wall
    add_box(bm, (0.185, 0, 0.97), (0.03, 0.28, 1.02))    # Right wall
    add_box(bm, (0, 0, 0.475), (0.40, 0.28, 0.03))       # Inner cavity floor
    add_box(bm, (0, 0, 1.465), (0.40, 0.28, 0.03))       # Inner cavity ceiling

    # Waist-to-Bonnet transition collar (1.48 -> 1.54m)
    add_box(bm, (0, 0, 1.51), (0.48, 0.34, 0.06))

    # Hood / Bonnet box housing the dial (1.54 -> 1.98m)
    add_box(bm, (0, 0.01, 1.76), (0.44, 0.30, 0.44))
    # Front decorative side pilasters on bonnet
    add_box(bm, (-0.20, -0.145, 1.76), (0.045, 0.045, 0.42))
    add_box(bm, (0.20, -0.145, 1.76), (0.045, 0.045, 0.42))

    # Top cornice & stepped Rusty Lake crown (1.98 -> 2.15m)
    add_box(bm, (0, 0, 2.005), (0.52, 0.36, 0.05))
    add_box(bm, (0, 0, 2.06), (0.42, 0.30, 0.06))
    add_box(bm, (0, 0, 2.11), (0.24, 0.22, 0.045))

    body_obj = create_mesh_obj("Clock_Body", bm, wood_main)
    body_obj.parent = root

    # Dark interior backing plate for deep shadow behind pendulum
    bm_in = bmesh.new()
    add_box(bm_in, (0, 0.105, 0.97), (0.33, 0.01, 0.96))
    back_inner = create_mesh_obj("Clock_Cavity_Back", bm_in, wood_dark)
    back_inner.parent = root

    # Brass top finials (3 antique spires)
    bm_fin = bmesh.new()
    for fx, fz, fh in ((-0.20, 2.03, 0.085), (0.0, 2.132, 0.10), (0.20, 2.03, 0.085)):
        res = bmesh.ops.create_uvsphere(bm_fin, u_segments=14, v_segments=10, radius=0.018)
        for v in res["verts"]:
            v.co.z *= 1.6
            v.co += Vector((fx, -0.02, fz + fh * 0.45))
    finials = create_mesh_obj("Clock_Finials", bm_fin, brass)
    finials.parent = root

    # 2. CLOCK DIAL (Circular UV-mapped face at Z=1.76m, Y=-0.142m)
    dial_z = 1.76
    dial_y = -0.144
    dial_radius = 0.165
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=dial_radius, depth=0.01, location=(0, dial_y, dial_z))
    dial_obj = bpy.context.active_object
    dial_obj.name = "Clock_Dial"
    dial_obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    dial_obj.data.materials.append(dial_mat)

    # Planar UV map on front (-Y) face so Roman numerals sit upright
    uv_layer = dial_obj.data.uv_layers.active or dial_obj.data.uv_layers.new(name="UVMap")
    for poly in dial_obj.data.polygons:
        for loop_idx in poly.loop_indices:
            v = dial_obj.data.vertices[dial_obj.data.loops[loop_idx].vertex_index].co
            u = (v.x / (dial_radius * 2.0)) + 0.5
            w = (v.z / (dial_radius * 2.0)) + 0.5
            uv_layer.data[loop_idx].uv = (u, w)
    dial_obj.parent = root

    # Brass dial bezel ring
    bpy.ops.mesh.primitive_torus_add(
        major_segments=48, minor_segments=14,
        major_radius=dial_radius + 0.005, minor_radius=0.011,
        location=(0, dial_y - 0.004, dial_z),
    )
    bezel = bpy.context.active_object
    bezel.name = "Clock_Dial_Bezel"
    bezel.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bezel.data.materials.append(brass)
    bezel.parent = root

    # 3. SEPARATE PIVOTED CLOCK HANDS (Default pose: 04:25 Paradox clue!)
    def build_clock_hand(name, length, width, y_pos, angle_deg_cw):
        bm_h = bmesh.new()
        # Base hub ring at local (0,0,0) + tapered blade pointing +Z
        add_box(bm_h, (0, 0, length * 0.45), (width, 0.004, length))
        add_box(bm_h, (0, 0, length * 0.85), (width * 1.9, 0.004, length * 0.14))  # Arrow diamond
        res = bmesh.ops.create_cone(
            bm_h, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.011, radius2=0.011, depth=0.006
        )
        for v in res["verts"]:
            # Rotate cylinder to lie along Y axis
            v.co = Vector((v.co.x, v.co.z, v.co.y))
        hand = create_mesh_obj(name, bm_h, iron, location=(0.0, y_pos, dial_z))
        # Rotate clockwise around Y axis when viewed from -Y
        hand.rotation_euler = (0.0, math.radians(angle_deg_cw), 0.0)
        hand.parent = root
        return hand

    # 04:25 default preview pose (4*30 + 25*0.5 = 132.5 deg; 25*6 = 150 deg)
    build_clock_hand("Clock_Hand_Hour", length=0.095, width=0.010, y_pos=dial_y - 0.011, angle_deg_cw=132.5)
    build_clock_hand("Clock_Hand_Minute", length=0.135, width=0.007, y_pos=dial_y - 0.017, angle_deg_cw=150.0)

    # 4. SWINGING BRASS PENDULUM (Pivoted at top of waist cavity Z=1.42m)
    pend_pivot = bpy.data.objects.new("Clock_Pendulum_Pivot", None)
    bpy.context.scene.collection.objects.link(pend_pivot)
    pend_pivot.location = (0.0, 0.02, 1.42)
    pend_pivot.parent = root

    bm_p = bmesh.new()
    add_box(bm_p, (0, 0, -0.34), (0.010, 0.006, 0.68))  # Rod
    bob = bmesh.ops.create_uvsphere(bm_p, u_segments=24, v_segments=14, radius=0.068)
    for v in bob["verts"]:
        v.co.y *= 0.32  # Lenticular disc bob
        v.co.z -= 0.70
    pend_mesh = create_mesh_obj("Clock_Pendulum_Mesh", bm_p, brass)
    pend_mesh.parent = pend_pivot

    # Hanging brass weights flanking the pendulum
    bm_w = bmesh.new()
    for wx, wz in ((-0.085, 0.96), (0.085, 1.06)):
        c = bmesh.ops.create_cone(bm_w, cap_ends=True, segments=16, radius1=0.022, radius2=0.022, depth=0.16)
        for v in c["verts"]:
            v.co += Vector((wx, 0.045, wz))
        add_box(bm_w, (wx, 0.045, (wz + 1.45) * 0.5), (0.004, 0.004, 1.45 - wz))
    weights = create_mesh_obj("Clock_Weights", bm_w, brass)
    weights.parent = root

    # 5. HINGED WAIST GLASS DOOR (Pivoted on left edge X=-0.165, Y=-0.145, Z=0.97)
    door_pivot = bpy.data.objects.new("Clock_Door_Pivot", None)
    bpy.context.scene.collection.objects.link(door_pivot)
    door_pivot.location = (-0.165, -0.145, 0.97)
    door_pivot.parent = root

    # Door frame rails built relative to left hinge (X: 0.00 -> 0.33m)
    bm_d = bmesh.new()
    add_box(bm_d, (0.022, 0.0, 0.0), (0.044, 0.026, 0.96))    # Left stile
    add_box(bm_d, (0.308, 0.0, 0.0), (0.044, 0.026, 0.96))    # Right stile
    add_box(bm_d, (0.165, 0.0, 0.458), (0.33, 0.026, 0.044))  # Top rail
    add_box(bm_d, (0.165, 0.0, -0.458), (0.33, 0.026, 0.044)) # Bottom rail
    door_frame = create_mesh_obj("Clock_Door_Frame", bm_d, wood_main)
    door_frame.parent = door_pivot

    # Brass door knob + keyhole escutcheon on right stile
    bm_k = bmesh.new()
    knob = bmesh.ops.create_uvsphere(bm_k, u_segments=12, v_segments=10, radius=0.013)
    for v in knob["verts"]:
        v.co += Vector((0.305, -0.026, -0.02))
    add_box(bm_k, (0.305, -0.015, -0.02), (0.018, 0.004, 0.048))
    door_knob = create_mesh_obj("Clock_Door_Handle", bm_k, brass)
    door_knob.parent = door_pivot

    # Transparent glass pane inside waist door (BLENDED mobile glass, no dark cast shadow inside cabinet)
    bm_g = bmesh.new()
    add_box(bm_g, (0.165, 0.0, 0.0), (0.246, 0.005, 0.876))
    door_glass = create_mesh_obj("Clock_Door_Glass", bm_g, glass)
    door_glass.visible_shadow = False
    door_glass.parent = door_pivot

    # Slight ajar preview angle (-8 deg)? Keep closed (0 deg) in GLB so Godot starts cleanly closed!
    return root


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(args.render_dir, exist_ok=True)

    root = build_grandfather_clock(args.render_dir)
    all_asset_objs = list(bpy.context.scene.objects)
    mesh_objs = [o for o in all_asset_objs if o.type == "MESH"]

    # Export clean Godot S24 FE GLB before adding studio lights/camera
    mob = config.get("mobile_export", {})
    glb_kb = export_mobile_glb(
        all_asset_objs,
        args.godot_out,
        image_format=mob.get("image_format", "JPEG"),
        jpeg_quality=int(mob.get("jpeg_quality", 88)),
    )

    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    total_tris = count_triangles(mesh_objs)

    # Render Rusty Lake mood preview + 360 turntable with Blender 5.3 Cycles OPTIX AgX
    engine_str = configure_cycles_optix_agx(config)
    pivot, _ = setup_rusty_lake_studio(min_v, max_v, lens_mm=45.0)
    preview_png, turntable_mp4 = render_preview_and_turntable(
        pivot, args.render_dir, "grandfather_clock", config, skip_turntable=args.skip_turntable
    )

    dims = max_v - min_v
    report = {
        "asset_id": "grandfather_clock",
        "generator": "blender_5_3_procedural",
        "engine": engine_str,
        "total_triangles": total_tris,
        "glb_size_kb": glb_kb,
        "dimensions_m": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "hierarchy": [o.name for o in all_asset_objs],
        "preview_png": os.path.abspath(preview_png),
        "turntable_mp4": os.path.abspath(turntable_mp4) if turntable_mp4 else None,
        "godot_glb": os.path.abspath(args.godot_out),
    }
    with open(os.path.join(args.render_dir, "grandfather_clock_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("PIPELINE_RESULT_JSON:" + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
