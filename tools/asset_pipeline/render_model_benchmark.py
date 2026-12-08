"""
Apples-to-Apples Studio Model Benchmark & Workflow Comparison (Blender 5.3 Cycles OPTIX)
----------------------------------------------------------------------------------------
Supports 5 headless modes (--background):
  1. `audit`:       CPU-only quantitative mesh/material/texture audit JSON for 1+ GLBs.
  2. `single`:      Renders 5 studio views (Row 1 PBR Front/3-4/Back; Row 2 Clay Front/3-4)
                    + composited contact sheet + metrics JSON.
  3. `compare`:     Apples-to-apples side-by-side comparison of Model A vs Model B with
                    identical height normalization, -Y front orientation, identical camera
                    framing, and neutral 3-point Cycles OPTIX lighting.
  4. `exploded`:    Color-coded pastel exploded-parts comparison for multi-part GLBs
                    (PartCrafter) vs single-piece baseline (TRELLIS.2).
  5. `retopo-bake`: Runs Studio Voxel-Weld -> QuadriFlow Pure-Quad -> Shrinkwrap ->
                    4K Cycles GPU Selected-to-Active Albedo+Normal Bake on a hero GLB,
                    exports game-ready GLB, and renders Raw vs Baked + Wireframe sheet.
"""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time

import bpy
import bmesh
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

COMPOSE_SCRIPT = os.path.join(SCRIPT_DIR, "compose_benchmark_sheets.py")
PIL_PYTHON_CANDIDATES = [
    r"C:\ComfyUI_Trellis\.venv\Scripts\python.exe",
    sys.executable,
]

PASTEL_PALETTE = [
    (0.88, 0.45, 0.45),  # Coral Rose
    (0.45, 0.78, 0.62),  # Sage Mint
    (0.46, 0.67, 0.90),  # Sky Blue
    (0.92, 0.78, 0.42),  # Butter Gold
    (0.73, 0.56, 0.88),  # Soft Lavender
    (0.92, 0.60, 0.42),  # Warm Peach
    (0.44, 0.80, 0.84),  # Aqua Mist
    (0.86, 0.54, 0.74),  # Dusty Pink
    (0.68, 0.82, 0.46),  # Meadow Lime
    (0.62, 0.66, 0.86),  # Periwinkle
    (0.84, 0.70, 0.56),  # Sand Taupe
    (0.54, 0.74, 0.54),  # Soft Moss
]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["audit", "single", "compare", "exploded", "retopo-bake"], required=True)
    p.add_argument("--asset-id", default="asset")
    p.add_argument("--inputs", nargs="*", default=[])
    p.add_argument("--model-a", default="")
    p.add_argument("--model-b", default="")
    p.add_argument("--label-a", default="TRELLIS.2")
    p.add_argument("--label-b", default="Hunyuan3D 2.1")
    p.add_argument("--ref-image", default="")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--copy-dir", default="")
    p.add_argument("--sheet-name", default="")
    p.add_argument("--target-height", type=float, default=1.0)
    p.add_argument("--orient-mode", choices=["auto", "apose", "none"], default="auto")
    p.add_argument("--yaw-a", type=float, default=None, help="Manual Z yaw override in deg for model A")
    p.add_argument("--yaw-b", type=float, default=None, help="Manual Z yaw override in deg for model B")
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--res", type=int, default=640)
    p.add_argument("--explode-factor", type=float, default=0.40)
    p.add_argument("--split-loose-if-single", action="store_true")
    p.add_argument("--target-quads", type=int, default=9500)
    p.add_argument("--bake-res", type=int, default=4096)
    p.add_argument("--voxel-size", type=float, default=0.0055)
    p.add_argument("--device", choices=["OPTIX", "CUDA", "CPU"], default="OPTIX")
    return p.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def compute_bounds(mesh_objs):
    min_v = Vector((float("inf"), float("inf"), float("inf")))
    max_v = Vector((float("-inf"), float("-inf"), float("-inf")))
    for obj in mesh_objs:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
    return min_v, max_v


def count_connected_components_bmesh(bm):
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        islands += 1
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in visited:
                    visited.add(nb.index)
                    stack.append(nb)
    return islands


def audit_glb_in_scene(filepath: str, mesh_objs: list) -> dict:
    total_tris = 0
    total_verts = 0
    total_faces = 0
    total_quads = 0
    total_ngons = 0
    raw_non_manifold = 0
    raw_boundary = 0
    raw_islands = 0
    welded_non_manifold = 0
    welded_islands = 0
    has_vcol = False

    for obj in mesh_objs:
        me = obj.data
        me.calc_loop_triangles()
        total_tris += len(me.loop_triangles)
        total_verts += len(me.vertices)
        total_faces += len(me.polygons)
        for poly in me.polygons:
            n = len(poly.vertices)
            if n == 4:
                total_quads += 1
            elif n > 4:
                total_ngons += 1
        if me.color_attributes and len(me.color_attributes) > 0:
            has_vcol = True

        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            if not e.is_manifold:
                raw_non_manifold += 1
            if e.is_boundary:
                raw_boundary += 1

        if len(me.vertices) <= 250_000:
            raw_islands += count_connected_components_bmesh(bm)
            # Weld coincident UV-seam vertices to measure TRUE geometric non-manifold / islands
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
            for e in bm.edges:
                if not e.is_manifold:
                    welded_non_manifold += 1
            welded_islands += count_connected_components_bmesh(bm)
        else:
            # High-poly marching-cubes sculpt (>250K verts): avoid slow O(N) Python BFS / KD-tree weld
            raw_islands += 1
            welded_non_manifold += raw_non_manifold
            welded_islands += 1
        bm.free()

    # Inspect materials & textures
    materials = set()
    tex_infos = []
    seen_imgs = set()
    has_base_color_tex = False
    has_rough_tex = False
    has_metal_tex = False
    has_normal_map = False
    max_w, max_h = 0, 0

    for obj in mesh_objs:
        for slot in obj.material_slots:
            mat = slot.material
            if not mat:
                continue
            materials.add(mat.name)
            if not mat.use_nodes or not mat.node_tree:
                continue
            nodes = mat.node_tree.nodes
            for n in nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    img = n.image
                    w, h = int(img.size[0]), int(img.size[1])
                    if w * h > max_w * max_h:
                        max_w, max_h = w, h
                    if img.name not in seen_imgs:
                        seen_imgs.add(img.name)
                        tex_infos.append({
                            "name": img.name,
                            "width": w,
                            "height": h,
                            "colorspace": img.colorspace_settings.name,
                        })
                if n.type == "BSDF_PRINCIPLED":
                    bc = n.inputs.get("Base Color")
                    rg = n.inputs.get("Roughness")
                    mt = n.inputs.get("Metallic")
                    nm = n.inputs.get("Normal")
                    if bc and bc.is_linked:
                        has_base_color_tex = True
                    if rg and rg.is_linked:
                        has_rough_tex = True
                    if mt and mt.is_linked:
                        has_metal_tex = True
                    if nm and nm.is_linked:
                        has_normal_map = True

    bpy.context.view_layer.update()
    mn, mx = compute_bounds(mesh_objs)
    dims = mx - mn
    quad_pct = (100.0 * total_quads / total_faces) if total_faces > 0 else 0.0

    return {
        "file_path": os.path.abspath(filepath),
        "file_name": os.path.basename(filepath),
        "file_size_kb": round(os.path.getsize(filepath) / 1024.0, 1) if os.path.exists(filepath) else 0.0,
        "triangles": total_tris,
        "vertices": total_verts,
        "faces": total_faces,
        "quads": total_quads,
        "ngons": total_ngons,
        "quad_pct": round(quad_pct, 1),
        "non_manifold_edges": raw_non_manifold,
        "boundary_edges": raw_boundary,
        "welded_non_manifold_edges": welded_non_manifold,
        "disconnected_islands": raw_islands,
        "welded_disconnected_islands": welded_islands,
        "mesh_parts_count": len(mesh_objs),
        "materials_count": len(materials),
        "texture_resolution": [max_w, max_h],
        "textures": tex_infos,
        "has_base_color_tex": has_base_color_tex,
        "has_roughness_metallic": bool(has_rough_tex or has_metal_tex),
        "has_roughness_tex": has_rough_tex,
        "has_metallic_tex": has_metal_tex,
        "has_normal_map": has_normal_map,
        "has_vertex_colors": has_vcol,
        "raw_dimensions_m": [round(dims.x, 4), round(dims.y, 4), round(dims.z, 4)],
        "raw_bounds_min": [round(mn.x, 4), round(mn.y, 4), round(mn.z, 4)],
        "raw_bounds_max": [round(mx.x, 4), round(mx.y, 4), round(mx.z, 4)],
    }


def import_glb_preserving_parts(filepath: str, prefix: str = "Asset"):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    new_objs = [o for o in bpy.context.scene.objects if o not in before]
    mesh_objs = [o for o in new_objs if o.type == "MESH" and len(o.data.polygons) > 0]
    if not mesh_objs:
        raise RuntimeError(f"No valid mesh objects in {filepath}")

    # Clear parenting while keeping world transforms, remove empties/lights/cameras from glTF
    bpy.ops.object.select_all(action="DESELECT")
    for m in mesh_objs:
        m.select_set(True)
    bpy.context.view_layer.objects.active = mesh_objs[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")

    for o in list(new_objs):
        if o not in mesh_objs and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # Apply transforms cleanly to each mesh part
    for idx, m in enumerate(mesh_objs):
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        m.rotation_mode = "XYZ"
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if not m.name.startswith(prefix):
            m.name = f"{prefix}_Part_{idx:02d}_{m.name}"

    return mesh_objs


def apply_yaw_deg(mesh_objs, yaw_deg: float):
    if abs(yaw_deg) < 1e-4:
        return
    rad = math.radians(yaw_deg)
    for m in mesh_objs:
        m.rotation_euler.z += rad
    bpy.context.view_layer.update()
    for m in mesh_objs:
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def auto_orient_and_normalize(mesh_objs, target_height: float, orient_mode: str = "auto", manual_yaw_deg=None):
    bpy.context.view_layer.update()
    if manual_yaw_deg is not None:
        apply_yaw_deg(mesh_objs, manual_yaw_deg)
    elif orient_mode == "apose":
        mn, mx = compute_bounds(mesh_objs)
        if (mx.y - mn.y) > (mx.x - mn.x) * 1.15:
            apply_yaw_deg(mesh_objs, 90.0)
        verts = []
        for m in mesh_objs:
            verts.extend([m.matrix_world @ v.co for v in m.data.vertices])
        if verts:
            min_z = min(v.z for v in verts)
            max_z = max(v.z for v in verts)
            h = max(max_z - min_z, 1e-5)
            feet = [v for v in verts if v.z <= min_z + h * 0.08]
            torso = [v for v in verts if min_z + h * 0.50 <= v.z <= min_z + h * 0.72]
            if feet and torso:
                if (sum(v.y for v in feet) / len(feet)) > (sum(v.y for v in torso) / len(torso)) + 0.01 * h:
                    apply_yaw_deg(mesh_objs, 180.0)
    elif orient_mode == "auto":
        # Default glTF +Z front imports into Blender as -Y front; keep unless clearly rotated
        pass

    # Scale to exact target_height and ground bottom-center at (0, 0, 0)
    bpy.context.view_layer.update()
    mn, mx = compute_bounds(mesh_objs)
    h = max(mx.z - mn.z, 1e-5)
    sf = target_height / h
    for m in mesh_objs:
        m.scale = (sf, sf, sf)
    bpy.context.view_layer.update()
    for m in mesh_objs:
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mn, mx = compute_bounds(mesh_objs)
    dx = -0.5 * (mn.x + mx.x)
    dy = -0.5 * (mn.y + mx.y)
    dz = -mn.z
    for m in mesh_objs:
        m.location += Vector((dx, dy, dz))
    bpy.context.view_layer.update()
    for m in mesh_objs:
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    return compute_bounds(mesh_objs)


def configure_cycles_neutral(samples: int = 32, res: int = 640, preferred_device: str = "OPTIX"):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.render.use_persistent_data = False

    device_used = "CPU"
    if preferred_device != "CPU":
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            for backend in (preferred_device, "OPTIX", "CUDA"):
                try:
                    prefs.compute_device_type = backend
                    prefs.get_devices()
                    gpu_devs = [d for d in prefs.devices if d.type == backend]
                    if gpu_devs:
                        for d in prefs.devices:
                            d.use = (d.type == backend)
                        scene.cycles.device = "GPU"
                        device_used = backend
                        break
                except Exception:
                    continue
        except Exception:
            scene.cycles.device = "CPU"
    else:
        scene.cycles.device = "CPU"

    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPTIX" if device_used == "OPTIX" else "OPENIMAGEDENOISE"
    except Exception:
        pass

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.0

    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    return f"CYCLES ({device_used})"


def setup_neutral_3point_studio(center: Vector, radius: float, lens_mm: float = 55.0):
    scene = bpy.context.scene

    # Clean neutral charcoal studio environment
    world = bpy.data.worlds.new("NeutralBenchWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.145, 0.155, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    # Matte neutral studio floor plane
    bpy.ops.mesh.primitive_plane_add(size=max(radius * 24.0, 12.0), location=(0.0, 0.0, -0.0005))
    floor = bpy.context.active_object
    floor.name = "BenchStudioFloor"
    fmat = bpy.data.materials.new("BenchFloorMat")
    fmat.use_nodes = True
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.16, 0.165, 0.172, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.88
        if "Specular IOR Level" in fbsdf.inputs:
            fbsdf.inputs["Specular IOR Level"].default_value = 0.2
    floor.data.materials.append(fmat)

    def add_area(name, loc, target, color, energy, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.color = color
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name=name, object_data=ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        direction = (target - loc).normalized()
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    dist = max(radius * 3.4, 1.2)
    ps = (dist / 2.0) ** 2

    # Neutral 3-Point Studio Lighting (Key, Fill, Rim)
    add_area(
        "KeyLight_Neutral",
        center + Vector((-dist * 0.85, -dist * 0.95, dist * 0.75)),
        center,
        color=(1.0, 0.99, 0.97),
        energy=135.0 * ps,
        size=radius * 1.4,
    )
    add_area(
        "FillLight_Neutral",
        center + Vector((dist * 1.05, -dist * 0.65, dist * 0.35)),
        center,
        color=(0.95, 0.97, 1.0),
        energy=55.0 * ps,
        size=radius * 2.2,
    )
    add_area(
        "RimLight_Neutral",
        center + Vector((dist * 0.30, dist * 1.15, dist * 0.85)),
        center,
        color=(1.0, 1.0, 1.0),
        energy=90.0 * ps,
        size=radius * 1.1,
    )

    pivot = bpy.data.objects.new("BenchCamPivot", None)
    scene.collection.objects.link(pivot)
    pivot.location = center

    cam_data = bpy.data.cameras.new("BenchCam")
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.clip_start = max(0.005, radius * 0.02)
    cam_data.clip_end = max(50.0, radius * 40.0)
    cam_obj = bpy.data.objects.new("BenchCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    fov = 2.0 * math.atan(cam_data.sensor_width / (2.0 * lens_mm))
    cam_dist = (radius / math.sin(fov * 0.5)) * 1.04

    cam_obj.parent = pivot
    cam_obj.location = Vector((0.0, -cam_dist, cam_dist * 0.10))
    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = pivot
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    return pivot, cam_obj, cam_dist


def make_clay_material(name: str = "StudioClaySculpt", base_color=(0.30, 0.295, 0.285)):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.52
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    return mat


def make_wireframe_material(name: str = "StudioWireframeMat"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    wf = nt.nodes.new("ShaderNodeWireframe")
    wf.use_pixel_size = True
    wf.inputs["Size"].default_value = 1.15
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (0.48, 0.50, 0.52, 1.0)  # Clay base
    mix.inputs[7].default_value = (0.04, 0.08, 0.14, 1.0)  # Dark crisp quad wireframe
    nt.links.new(wf.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    return mat


def save_and_override_materials(mesh_objs, override_mat):
    saved = []
    for obj in mesh_objs:
        slots = [s.material for s in obj.material_slots]
        saved.append((obj, slots))
        obj.data.materials.clear()
        obj.data.materials.append(override_mat)
    return saved


def restore_materials(saved):
    for obj, slots in saved:
        obj.data.materials.clear()
        for mat in slots:
            obj.data.materials.append(mat)


def render_5_views(mesh_objs, pivot, cam_obj, cam_dist, out_dir: str, prefix: str) -> dict:
    scene = bpy.context.scene
    os.makedirs(out_dir, exist_ok=True)
    paths = {}

    angles = [
        ("front", 0.0, 0.09),
        ("34", 35.0, 0.15),
        ("back", 180.0, 0.09),
    ]

    # Row 1: Textured PBR
    for tag, yaw_deg, elev in angles:
        pivot.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        cam_obj.location = Vector((0.0, -cam_dist, cam_dist * elev))
        out_p = os.path.join(out_dir, f"{prefix}_pbr_{tag}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        paths[f"pbr_{tag}"] = out_p

    # Row 2: Untextured Clay Sculpt (Front + 3/4)
    clay_mat = make_clay_material()
    saved = save_and_override_materials(mesh_objs, clay_mat)
    try:
        for tag, yaw_deg, elev in angles[:2]:
            pivot.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
            cam_obj.location = Vector((0.0, -cam_dist, cam_dist * elev))
            out_p = os.path.join(out_dir, f"{prefix}_clay_{tag}.png")
            scene.render.filepath = out_p
            bpy.ops.render.render(write_still=True)
            paths[f"clay_{tag}"] = out_p
    finally:
        restore_materials(saved)

    return paths


def run_composer(spec: dict, out_dir: str, sheet_png: str, copy_dir: str = ""):
    spec_path = os.path.join(out_dir, "_compose_spec.json")
    with open(spec_path, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2)
    py_exe = next((p for p in PIL_PYTHON_CANDIDATES if os.path.exists(p)), sys.executable)
    cmd = [py_exe, COMPOSE_SCRIPT, "--spec", spec_path, "--out", sheet_png]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Composer failed ({res.returncode}):\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
    print(res.stdout.strip(), flush=True)
    if copy_dir:
        os.makedirs(copy_dir, exist_ok=True)
        dst = os.path.join(copy_dir, os.path.basename(sheet_png))
        shutil.copy2(sheet_png, dst)
        print(f"[COPY] Copied sheet -> {dst}", flush=True)


def mode_audit(args):
    os.makedirs(args.out_dir, exist_ok=True)
    results = []
    for path in args.inputs:
        clear_scene()
        mesh_objs = import_glb_preserving_parts(path, prefix="Audit")
        metrics = audit_glb_in_scene(path, mesh_objs)
        results.append(metrics)
        print(
            f"[AUDIT] {metrics['file_name']}: {metrics['triangles']:,} tris, {metrics['vertices']:,} verts, "
            f"non_manifold={metrics['non_manifold_edges']:,} (welded={metrics['welded_non_manifold_edges']:,}), "
            f"islands={metrics['disconnected_islands']} (welded={metrics['welded_disconnected_islands']}), "
            f"parts={metrics['mesh_parts_count']}, tex={metrics['texture_resolution']}, R/M={metrics['has_roughness_metallic']}",
            flush=True,
        )
    out_json = os.path.join(args.out_dir, f"{args.asset_id}_audit.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"[AUDIT] Saved -> {out_json}", flush=True)


def mode_single(args):
    os.makedirs(args.out_dir, exist_ok=True)
    views_dir = os.path.join(args.out_dir, f"_views_{args.asset_id}")
    clear_scene()
    engine = configure_cycles_neutral(args.samples, args.res, args.device)
    mesh_objs = import_glb_preserving_parts(args.model_a, prefix="ModelA")
    metrics = audit_glb_in_scene(args.model_a, mesh_objs)
    mn, mx = auto_orient_and_normalize(mesh_objs, args.target_height, args.orient_mode, args.yaw_a)
    center = (mn + mx) * 0.5
    radius = max((mx - mn).length * 0.5, 0.1)
    pivot, cam_obj, cam_dist = setup_neutral_3point_studio(center, radius)
    views = render_5_views(mesh_objs, pivot, cam_obj, cam_dist, views_dir, args.asset_id)

    metrics_path = os.path.join(args.out_dir, f"{args.asset_id}_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    sheet_name = args.sheet_name or f"{args.asset_id}_single_audit.png"
    sheet_png = os.path.join(args.out_dir, sheet_name)
    spec = {
        "mode": "single",
        "title": f"{args.asset_id} — {args.label_a} Studio Audit",
        "subtitle": f"Engine: {engine} | Normalized H={args.target_height:.2f}m | Neutral 3-Point Studio Lighting",
        "label": args.label_a,
        "ref_image": args.ref_image,
        "views": views,
        "metrics": metrics,
    }
    run_composer(spec, views_dir, sheet_png, args.copy_dir)


def mode_compare(args):
    os.makedirs(args.out_dir, exist_ok=True)
    views_dir = os.path.join(args.out_dir, f"_views_cmp_{args.asset_id}")

    # Pass 1: Measure both models after normalization so we use ONE identical camera distance & center!
    clear_scene()
    objs_a = import_glb_preserving_parts(args.model_a, prefix="ModelA")
    metrics_a = audit_glb_in_scene(args.model_a, objs_a)
    mn_a, mx_a = auto_orient_and_normalize(objs_a, args.target_height, args.orient_mode, args.yaw_a)
    rad_a = max((mx_a - mn_a).length * 0.5, 0.1)

    clear_scene()
    objs_b = import_glb_preserving_parts(args.model_b, prefix="ModelB")
    metrics_b = audit_glb_in_scene(args.model_b, objs_b)
    mn_b, mx_b = auto_orient_and_normalize(objs_b, args.target_height, args.orient_mode, args.yaw_b)
    rad_b = max((mx_b - mn_b).length * 0.5, 0.1)

    shared_radius = max(rad_a, rad_b)
    shared_center = Vector((0.0, 0.0, args.target_height * 0.5))

    # Render Model B (already loaded!)
    engine = configure_cycles_neutral(args.samples, args.res, args.device)
    pivot, cam_obj, cam_dist = setup_neutral_3point_studio(shared_center, shared_radius)
    views_b = render_5_views(objs_b, pivot, cam_obj, cam_dist, views_dir, f"{args.asset_id}_B")

    # Render Model A with EXACT SAME studio, lighting, camera distance, and center!
    clear_scene()
    objs_a = import_glb_preserving_parts(args.model_a, prefix="ModelA")
    auto_orient_and_normalize(objs_a, args.target_height, args.orient_mode, args.yaw_a)
    configure_cycles_neutral(args.samples, args.res, args.device)
    pivot, cam_obj, cam_dist = setup_neutral_3point_studio(shared_center, shared_radius)
    views_a = render_5_views(objs_a, pivot, cam_obj, cam_dist, views_dir, f"{args.asset_id}_A")

    metrics_out = {
        "asset_id": args.asset_id,
        "engine": engine,
        "label_a": args.label_a,
        "label_b": args.label_b,
        "metrics_a": metrics_a,
        "metrics_b": metrics_b,
    }
    metrics_path = os.path.join(args.out_dir, f"{args.asset_id}_compare_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_out, f, indent=2)

    sheet_name = args.sheet_name or f"compare_{args.asset_id}_{args.label_a.lower().replace(' ', '_')}_vs_{args.label_b.lower().replace(' ', '_')}.png"
    sheet_png = os.path.join(args.out_dir, sheet_name)
    spec = {
        "mode": "compare",
        "title": f"Studio Benchmark: {args.asset_id} — {args.label_a} vs {args.label_b}",
        "subtitle": f"Engine: {engine} | Shared Radius={shared_radius:.2f}m, H={args.target_height:.2f}m | Neutral 3-Point Studio Lighting",
        "label_a": args.label_a,
        "label_b": args.label_b,
        "ref_image": args.ref_image,
        "views_a": views_a,
        "views_b": views_b,
        "metrics_a": metrics_a,
        "metrics_b": metrics_b,
    }
    run_composer(spec, views_dir, sheet_png, args.copy_dir)


def mode_exploded(args):
    os.makedirs(args.out_dir, exist_ok=True)
    views_dir = os.path.join(args.out_dir, f"_views_exp_{args.asset_id}")
    views = {}

    # 1. Baseline TRELLIS.2 single-piece model
    clear_scene()
    base_objs = import_glb_preserving_parts(args.model_a, prefix="Base")
    metrics_base = audit_glb_in_scene(args.model_a, base_objs)
    mn_a, mx_a = auto_orient_and_normalize(base_objs, args.target_height, args.orient_mode, args.yaw_a)
    rad_a = max((mx_a - mn_a).length * 0.5, 0.1)

    # 2. PartCrafter multi-part model
    clear_scene()
    pc_objs = import_glb_preserving_parts(args.model_b, prefix="Part")
    metrics_pc = audit_glb_in_scene(args.model_b, pc_objs)
    if args.split_loose_if_single and len(pc_objs) == 1:
        bpy.ops.object.select_all(action="DESELECT")
        pc_objs[0].select_set(True)
        bpy.context.view_layer.objects.active = pc_objs[0]
        bpy.ops.mesh.separate(type="LOOSE")
        pc_objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.polygons) > 0]
        metrics_pc["split_loose_parts_count"] = len(pc_objs)

    mn_b, mx_b = auto_orient_and_normalize(pc_objs, args.target_height, args.orient_mode, args.yaw_b)
    rad_b = max((mx_b - mn_b).length * 0.5, 0.1)

    shared_radius = max(rad_a, rad_b)
    shared_center = Vector((0.0, 0.0, args.target_height * 0.5))

    # Color-code each PartCrafter part with pastel clay
    # Sort parts by triangle count desc for clean legend
    part_info = []
    for o in pc_objs:
        o.data.calc_loop_triangles()
        part_info.append((len(o.data.loop_triangles), o))
    part_info.sort(key=lambda t: t[0], reverse=True)

    parts_legend = []
    for idx, (tris, o) in enumerate(part_info):
        col = PASTEL_PALETTE[idx % len(PASTEL_PALETTE)]
        mat = make_clay_material(f"PastelPart_{idx:02d}", base_color=col)
        o.data.materials.clear()
        o.data.materials.append(mat)
        short_name = o.name.split("_Part_")[-1] if "_Part_" in o.name else o.name
        parts_legend.append({"name": short_name, "tris": tris, "color": list(col)})

    engine = configure_cycles_neutral(args.samples, args.res, args.device)
    pivot, cam_obj, cam_dist = setup_neutral_3point_studio(shared_center, shared_radius)
    scene = bpy.context.scene

    # PartCrafter Assembled Front & 3/4
    for tag, yaw_deg, elev in [("front", 0.0, 0.10), ("34", 35.0, 0.18)]:
        pivot.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        cam_obj.location = Vector((0.0, -cam_dist, cam_dist * elev))
        out_p = os.path.join(views_dir, f"{args.asset_id}_pc_asm_{tag}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        views[f"pc_assembled_{tag}"] = out_p

    # Explode parts outward from shared_center!
    for _, o in part_info:
        pmin, pmax = compute_bounds([o])
        pcenter = (pmin + pmax) * 0.5
        vec = pcenter - shared_center
        if vec.length < 1e-4:
            vec = Vector((0.0, 0.0, 0.1))
        offset = vec.normalized() * (shared_radius * args.explode_factor) + vec * (args.explode_factor * 0.65)
        o.location += offset
    bpy.context.view_layer.update()
    # Keep exploded model grounded above studio floor
    emn, emx = compute_bounds([o for _, o in part_info])
    if emn.z < 0.02:
        lift = 0.02 - emn.z
        for _, o in part_info:
            o.location.z += lift
        bpy.context.view_layer.update()
        emn, emx = compute_bounds([o for _, o in part_info])

    exp_center = (emn + emx) * 0.5
    exp_radius = max((emx - emn).length * 0.5, shared_radius * 1.15)
    fov = 2.0 * math.atan(cam_obj.data.sensor_width / (2.0 * cam_obj.data.lens))
    exp_dist = (exp_radius / math.sin(fov * 0.5)) * 1.18
    pivot.location = exp_center

    for tag, yaw_deg, elev in [("front", 0.0, 0.10), ("34", 35.0, 0.18)]:
        pivot.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        cam_obj.location = Vector((0.0, -exp_dist, exp_dist * elev))
        out_p = os.path.join(views_dir, f"{args.asset_id}_pc_exp_{tag}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        views[f"pc_exploded_{tag}"] = out_p

    # Now render TRELLIS.2 Baseline (PBR 3/4 + single-color Part view 3/4)
    clear_scene()
    base_objs = import_glb_preserving_parts(args.model_a, prefix="Base")
    auto_orient_and_normalize(base_objs, args.target_height, args.orient_mode, args.yaw_a)
    configure_cycles_neutral(args.samples, args.res, args.device)
    pivot, cam_obj, cam_dist = setup_neutral_3point_studio(shared_center, shared_radius)
    scene = bpy.context.scene

    pivot.rotation_euler = (0.0, 0.0, math.radians(35.0))
    cam_obj.location = Vector((0.0, -cam_dist, cam_dist * 0.18))
    p_base_pbr = os.path.join(views_dir, f"{args.asset_id}_base_pbr_34.png")
    scene.render.filepath = p_base_pbr
    bpy.ops.render.render(write_still=True)
    views["base_pbr_34"] = p_base_pbr

    for idx, o in enumerate(base_objs):
        mat = make_clay_material(f"BasePart_{idx:02d}", base_color=PASTEL_PALETTE[idx % len(PASTEL_PALETTE)])
        o.data.materials.clear()
        o.data.materials.append(mat)
    p_base_parts = os.path.join(views_dir, f"{args.asset_id}_base_parts_34.png")
    scene.render.filepath = p_base_parts
    bpy.ops.render.render(write_still=True)
    views["base_parts_34"] = p_base_parts

    out_metrics = {
        "asset_id": args.asset_id,
        "engine": engine,
        "metrics_base": metrics_base,
        "metrics_pc": metrics_pc,
        "parts_legend": parts_legend,
    }
    with open(os.path.join(args.out_dir, f"{args.asset_id}_exploded_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(out_metrics, f, indent=2)

    sheet_name = args.sheet_name or f"exploded_{args.asset_id}_partcrafter_vs_trellis2.png"
    sheet_png = os.path.join(args.out_dir, sheet_name)
    spec = {
        "mode": "exploded",
        "title": f"Multi-Part Exploded Benchmark: {args.asset_id} — PartCrafter vs TRELLIS.2",
        "subtitle": f"Engine: {engine} | PartCrafter: {len(parts_legend)} distinct parts vs TRELLIS.2: {metrics_base['mesh_parts_count']} fused piece",
        "ref_image": args.ref_image,
        "views": views,
        "metrics_base": metrics_base,
        "metrics_pc": metrics_pc,
        "parts_legend": parts_legend,
    }
    run_composer(spec, views_dir, sheet_png, args.copy_dir)


def mode_retopo_bake(args):
    """
    Runs our exact Studio QuadriFlow + 4K Cycles Bake workflow (from build_trellis_quad_baked_rigify.py)
    on a raw Hunyuan3D 2.1 (or TRELLIS.2) hero GLB to verify production pipeline integration!
    """
    t0 = time.time()
    os.makedirs(args.out_dir, exist_ok=True)
    views_dir = os.path.join(args.out_dir, f"_views_retopo_{args.asset_id}")
    os.makedirs(views_dir, exist_ok=True)

    clear_scene()
    objs = import_glb_preserving_parts(args.model_a, prefix="HeroHigh")
    metrics_raw = audit_glb_in_scene(args.model_a, objs)
    mn, mx = auto_orient_and_normalize(objs, args.target_height, args.orient_mode, args.yaw_a)

    # Join into single high-poly source object
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    high_obj = bpy.context.view_layer.objects.active
    high_obj.name = f"{args.asset_id}_HighPoly"

    # Render Raw High-Poly 3/4 (PBR + Clay) before retopo
    engine = configure_cycles_neutral(args.samples, args.res, args.device)
    center = (mn + mx) * 0.5
    radius = max((mx - mn).length * 0.5, 0.1)
    pivot, cam_obj, cam_dist = setup_neutral_3point_studio(center, radius)
    scene = bpy.context.scene
    views = {}

    pivot.rotation_euler = (0.0, 0.0, math.radians(35.0))
    cam_obj.location = Vector((0.0, -cam_dist, cam_dist * 0.15))
    views["raw_pbr_34"] = os.path.join(views_dir, f"{args.asset_id}_raw_pbr_34.png")
    scene.render.filepath = views["raw_pbr_34"]
    bpy.ops.render.render(write_still=True)

    clay_mat = make_clay_material()
    saved_hi = save_and_override_materials([high_obj], clay_mat)
    views["raw_clay_34"] = os.path.join(views_dir, f"{args.asset_id}_raw_clay_34.png")
    scene.render.filepath = views["raw_clay_34"]
    bpy.ops.render.render(write_still=True)
    restore_materials(saved_hi)

    # --- Studio Retopo: Voxel Weld -> Smooth -> Largest Manifold Island -> QuadriFlow -> Shrinkwrap ---
    t_retopo0 = time.time()
    bpy.ops.object.select_all(action="DESELECT")
    high_obj.select_set(True)
    bpy.context.view_layer.objects.active = high_obj
    bpy.ops.object.duplicate()
    low_obj = bpy.context.active_object
    low_obj.name = f"{args.asset_id}_QuadBaked"
    low_obj.data.materials.clear()
    while low_obj.data.uv_layers:
        low_obj.data.uv_layers.remove(low_obj.data.uv_layers[0])

    # Adaptive voxel size proportional to target height
    vox_sz = args.voxel_size * (args.target_height / 1.82) if args.target_height > 0 else args.voxel_size
    vox_sz = max(0.0025, min(0.0085, vox_sz))
    mod_vox = low_obj.modifiers.new("VoxelWeld", "REMESH")
    mod_vox.mode = "VOXEL"
    mod_vox.voxel_size = vox_sz
    mod_vox.adaptivity = 0.0
    mod_vox.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=mod_vox.name)

    mod_sm = low_obj.modifiers.new("PreQuadSmooth", "SMOOTH")
    mod_sm.factor = 0.5
    mod_sm.iterations = 3
    bpy.ops.object.modifier_apply(modifier=mod_sm.name)

    # Keep largest connected component & weld manifold
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(low_obj.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    components = []
    for v in bm.verts:
        if v in visited:
            continue
        comp = []
        stack = [v]
        visited.add(v)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        components.append(comp)
    if len(components) > 1:
        components.sort(key=len, reverse=True)
        del_verts = [v for c in components[1:] for v in c]
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
    bmesh.update_edit_mesh(low_obj.data)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.fill_holes(sides=0)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.quadriflow_remesh(
        use_mesh_symmetry=True,
        use_preserve_sharp=False,
        use_preserve_boundary=False,
        preserve_attributes=False,
        smooth_normals=True,
        mode="FACES",
        target_faces=args.target_quads,
    )

    mod_sw = low_obj.modifiers.new("ShrinkToHigh", "SHRINKWRAP")
    mod_sw.target = high_obj
    mod_sw.wrap_method = "NEAREST_SURFACEPOINT"
    mod_sw.wrap_mode = "ON_SURFACE"
    bpy.ops.object.modifier_apply(modifier=mod_sw.name)

    mod_sm2 = low_obj.modifiers.new("PostShrinkSmooth", "SMOOTH")
    mod_sm2.factor = 0.20
    mod_sm2.iterations = 1
    bpy.ops.object.modifier_apply(modifier=mod_sm2.name)
    bpy.ops.object.shade_smooth()

    # Smart UV Project
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.008, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    retopo_sec = round(time.time() - t_retopo0, 2)

    # --- 4K Cycles GPU Selected-to-Active Albedo + Tangent Normal Bake ---
    t_bake0 = time.time()
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False

    mat = bpy.data.materials.new(name=f"{args.asset_id}_Baked4KMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    low_obj.data.materials.append(mat)

    alb_img = bpy.data.images.new(f"{args.asset_id}_Albedo4K", width=args.bake_res, height=args.bake_res, alpha=False)
    nrm_img = bpy.data.images.new(f"{args.asset_id}_Normal4K", width=args.bake_res, height=args.bake_res, alpha=False)
    nrm_img.colorspace_settings.name = "Non-Color"

    alb_node = nt.nodes.new("ShaderNodeTexImage")
    alb_node.image = alb_img
    nrm_node = nt.nodes.new("ShaderNodeTexImage")
    nrm_node.image = nrm_img

    # Hide studio floor/lights? No, DIFFUSE Color + NORMAL don't depend on lights, just hide studio floor from selection
    bpy.ops.object.select_all(action="DESELECT")
    high_obj.select_set(True)
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj

    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = max(0.025, radius * 0.04)
    scene.render.bake.max_ray_distance = max(0.06, radius * 0.12)
    scene.render.bake.margin = 24
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.use_pass_color = True

    nt.nodes.active = alb_node
    bpy.ops.object.bake(type="DIFFUSE")
    alb_path = os.path.join(args.out_dir, f"{args.asset_id}_baked_{args.bake_res}_albedo.png")
    alb_img.filepath_raw = alb_path
    alb_img.file_format = "PNG"
    alb_img.save()
    alb_img.pack()

    nt.nodes.active = nrm_node
    scene.render.bake.normal_space = "TANGENT"
    bpy.ops.object.bake(type="NORMAL")
    nrm_path = os.path.join(args.out_dir, f"{args.asset_id}_baked_{args.bake_res}_normal.png")
    nrm_img.filepath_raw = nrm_path
    nrm_img.file_format = "PNG"
    nrm_img.save()
    nrm_img.pack()

    nt.links.new(alb_node.outputs["Color"], bsdf.inputs["Base Color"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.85
    nt.links.new(nrm_node.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.82
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.18
    bake_sec = round(time.time() - t_bake0, 2)

    # Export game-ready baked GLB
    high_obj.hide_render = True
    high_obj.hide_viewport = True
    baked_glb = os.path.join(args.out_dir, f"{args.asset_id}_quad_baked_{args.bake_res}.glb")
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    try:
        bpy.ops.export_scene.gltf(
            filepath=baked_glb,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_image_format="JPEG",
            export_image_quality=90,
        )
    except TypeError:
        bpy.ops.export_scene.gltf(
            filepath=baked_glb,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_materials="EXPORT",
        )

    metrics_baked = audit_glb_in_scene(baked_glb, [low_obj])

    # Render Baked Views (PBR Front, PBR 3/4, Clay 3/4, Wireframe 3/4)
    configure_cycles_neutral(args.samples, args.res, args.device)
    pivot.rotation_euler = (0.0, 0.0, 0.0)
    cam_obj.location = Vector((0.0, -cam_dist, cam_dist * 0.09))
    views["baked_pbr_front"] = os.path.join(views_dir, f"{args.asset_id}_baked_pbr_front.png")
    scene.render.filepath = views["baked_pbr_front"]
    bpy.ops.render.render(write_still=True)

    pivot.rotation_euler = (0.0, 0.0, math.radians(35.0))
    cam_obj.location = Vector((0.0, -cam_dist, cam_dist * 0.15))
    views["baked_pbr_34"] = os.path.join(views_dir, f"{args.asset_id}_baked_pbr_34.png")
    scene.render.filepath = views["baked_pbr_34"]
    bpy.ops.render.render(write_still=True)

    saved_lo = save_and_override_materials([low_obj], clay_mat)
    views["baked_clay_34"] = os.path.join(views_dir, f"{args.asset_id}_baked_clay_34.png")
    scene.render.filepath = views["baked_clay_34"]
    bpy.ops.render.render(write_still=True)

    wire_mat = make_wireframe_material()
    save_and_override_materials([low_obj], wire_mat)
    views["baked_wire_34"] = os.path.join(views_dir, f"{args.asset_id}_baked_wire_34.png")
    scene.render.filepath = views["baked_wire_34"]
    bpy.ops.render.render(write_still=True)
    restore_materials(saved_lo)

    total_sec = round(time.time() - t0, 2)
    report = {
        "asset_id": args.asset_id,
        "engine": engine,
        "retopo_sec": retopo_sec,
        "bake_sec": bake_sec,
        "total_sec": total_sec,
        "bake_res": args.bake_res,
        "baked_glb": baked_glb,
        "metrics_raw": metrics_raw,
        "metrics_baked": metrics_baked,
    }
    with open(os.path.join(args.out_dir, f"{args.asset_id}_retopo_bake_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    sheet_name = args.sheet_name or f"retopo_bake_{args.asset_id}_quad_{args.bake_res}.png"
    sheet_png = os.path.join(args.out_dir, sheet_name)
    spec = {
        "mode": "retopo",
        "title": f"Studio Pipeline Integration: {args.asset_id} ({args.label_a} -> QuadriFlow + 4K Cycles Bake)",
        "subtitle": f"Retopo: {retopo_sec}s | {args.bake_res}px Albedo+Normal Bake: {bake_sec}s | Pure Quads: {metrics_baked['quad_pct']}% | Non-Manifold: {metrics_baked['non_manifold_edges']}",
        "views": views,
        "metrics_raw": metrics_raw,
        "metrics_baked": metrics_baked,
    }
    run_composer(spec, views_dir, sheet_png, args.copy_dir)
    print(f"[RETOPO-BAKE] Complete in {total_sec}s -> {sheet_png}", flush=True)


def main():
    args = parse_args()
    if args.mode == "audit":
        mode_audit(args)
    elif args.mode == "single":
        mode_single(args)
    elif args.mode == "compare":
        mode_compare(args)
    elif args.mode == "exploded":
        mode_exploded(args)
    elif args.mode == "retopo-bake":
        mode_retopo_bake(args)


if __name__ == "__main__":
    main()
