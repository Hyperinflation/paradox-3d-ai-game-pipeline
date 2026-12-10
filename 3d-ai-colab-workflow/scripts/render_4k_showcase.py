"""Blender 5.3 RTX OPTIX Studio Renderer for 4K 3D AI Model Showcase.

Renders:
  1. Front 3/4 Beauty (PBR 4K lit with 3-point studio lighting + soft floor shadow)
  2. Back 3/4 Beauty (optional second angle for full inspection)
  3. True Topology Wireframe Clay (preserves Quads vs Triangles via non-destructive Wireframe modifier)
  4. Exploded 6-Part view for PartCrafter GLBs

Also extracts exact mesh, quad-ratio, armature/bone, and texture-resolution stats to JSON.
"""

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

# Parse args after '--'
argv = sys.argv
if "--" in argv:
    argv = argv[argv.index("--") + 1 :]
else:
    argv = []

if len(argv) < 2:
    print("Usage: blender -b -P render_4k_showcase.py -- <manifest_json> <out_dir>")
    sys.exit(1)

MANIFEST_PATH = Path(argv[0])
OUT_DIR = Path(argv[1])
OUT_DIR.mkdir(parents=True, exist_ok=True)

ITEMS = json.loads(MANIFEST_PATH.read_text(encoding="utf-8-sig"))


def setup_render_engine(res=896, samples=40):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == dev_type
                    scene.cycles.device = "GPU"
                    print(f"[GPU] Cycles {dev_type} aktif: {[g.name for g in gpus]}")
                    break
            except Exception as exc:
                print(f"[GPU] {dev_type} atlandi: {exc}")
    except Exception as exc:
        print(f"[GPU] Tercih hatasi (CPU devam): {exc}")

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    try:
        if scene.cycles.device == "GPU":
            scene.cycles.denoiser = "OPTIX"
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 6

    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False

    scene.view_settings.view_transform = "AgX"
    for look_name in ("AgX - Medium High Contrast", "AgX - Punchy", "None"):
        try:
            scene.view_settings.look = look_name
            break
        except Exception:
            continue
    scene.view_settings.exposure = 0.15


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_studio_env():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.12, 0.13, 0.16, 1.0)
    bg.inputs["Strength"].default_value = 0.55
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Studio backdrop floor disc
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=28.0, fill_type="NGON", location=(0, 0, -0.002))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    mat_f = bpy.data.materials.new("StudioFloorMat")
    mat_f.use_nodes = True
    bsdf = mat_f.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.08, 0.09, 0.11, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    floor.data.materials.append(mat_f)

    def add_area(name, loc, target, energy, size, color):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector(target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    # 3-point studio lights targeting center (0, 0, 1.0)
    add_area("KeyLight", (3.2, -3.4, 3.6), (0, 0, 0.95), 420.0, 2.4, (1.0, 0.96, 0.91))
    add_area("FillLight", (-3.5, -2.5, 2.2), (0, 0, 0.95), 170.0, 3.2, (0.86, 0.92, 1.0))
    add_area("RimLight", (0.2, 3.8, 3.0), (0, 0, 1.0), 260.0, 2.6, (0.94, 0.97, 1.0))

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 52.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def set_camera_orbit(cam_obj, az_deg, el_deg, dist, target_z=1.0):
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    # az=0 -> front (-Y)
    x = dist * math.cos(el) * math.sin(az)
    y = -dist * math.cos(el) * math.cos(az)
    z = target_z + dist * math.sin(el)
    cam_obj.location = (x, y, z)
    direction = Vector((0.0, 0.0, target_z)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def get_mesh_bounds(mesh_objs):
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for obj in mesh_objs:
        for corner in obj.bound_box:
            w = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, w.x)
            min_v.y = min(min_v.y, w.y)
            min_v.z = min(min_v.z, w.z)
            max_v.x = max(max_v.x, w.x)
            max_v.y = max(max_v.y, w.y)
            max_v.z = max(max_v.z, w.z)
    return min_v, max_v


def normalize_imported(imported_objs, extra_rot_z_deg=0.0):
    mesh_objs = [o for o in imported_objs if o.type == "MESH"]
    if not mesh_objs:
        return [], Vector((0, 0, 0)), Vector((1, 1, 1))

    # Create a root parent for top-level imported objects
    root = bpy.data.objects.new("AssetRoot", None)
    bpy.context.scene.collection.objects.link(root)
    top_level = [o for o in imported_objs if o.parent is None]
    for o in top_level:
        o.parent = root

    if abs(extra_rot_z_deg) > 1e-3:
        root.rotation_euler.z += math.radians(extra_rot_z_deg)
    bpy.context.view_layer.update()

    min_v, max_v = get_mesh_bounds(mesh_objs)
    size = max_v - min_v
    max_dim = max(size.x, size.y, size.z, 1e-5)
    scale = 2.0 / max_dim
    root.scale = (scale, scale, scale)
    bpy.context.view_layer.update()

    min_v, max_v = get_mesh_bounds(mesh_objs)
    cx = 0.5 * (min_v.x + max_v.x)
    cy = 0.5 * (min_v.y + max_v.y)
    root.location = (-cx, -cy, -min_v.z)
    bpy.context.view_layer.update()

    min_v, max_v = get_mesh_bounds(mesh_objs)
    return mesh_objs, min_v, max_v


def inspect_stats(imported_objs, glb_path: Path):
    meshes = [o for o in imported_objs if o.type == "MESH"]
    armatures = [o for o in imported_objs if o.type == "ARMATURE"]
    total_verts = 0
    total_polys = 0
    total_tris = 0
    total_quads = 0
    for o in meshes:
        me = o.data
        total_verts += len(me.vertices)
        total_polys += len(me.polygons)
        for p in me.polygons:
            n = len(p.vertices)
            if n == 4:
                total_quads += 1
                total_tris += 2
            elif n == 3:
                total_tris += 1
            elif n > 4:
                total_tris += n - 2

    bones = sum(len(a.data.bones) for a in armatures)
    textures = []
    seen = set()
    for img in bpy.data.images:
        if img.size[0] > 0 and img.name not in seen:
            seen.add(img.name)
            textures.append({"name": img.name, "w": int(img.size[0]), "h": int(img.size[1])})

    return {
        "file_mb": round(glb_path.stat().st_size / (1024 * 1024), 2),
        "mesh_objects": len(meshes),
        "vertices": total_verts,
        "polygons": total_polys,
        "triangles": total_tris,
        "quads": total_quads,
        "quad_pct": round(100.0 * total_quads / max(total_polys, 1), 1),
        "armatures": len(armatures),
        "bones": bones,
        "max_tex": max([max(t["w"], t["h"]) for t in textures], default=0),
        "textures": textures,
    }


def apply_clay_wireframe(mesh_objs, restore_quads=False):
    if restore_quads:
        for obj in mesh_objs:
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            try:
                bpy.ops.mesh.tris_convert_to_quads(
                    face_threshold=0.7854, shape_threshold=0.7854, uvs=True
                )
            except Exception:
                pass
            bpy.ops.object.mode_set(mode="OBJECT")

    clay = bpy.data.materials.new("ClayBase")
    clay.use_nodes = True
    bsdf = clay.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.72, 0.74, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.58

    ink = bpy.data.materials.new("WireInk")
    ink.use_nodes = True
    ibsdf = ink.node_tree.nodes.get("Principled BSDF")
    ibsdf.inputs["Base Color"].default_value = (0.04, 0.05, 0.08, 1.0)
    ibsdf.inputs["Roughness"].default_value = 0.45

    total_polys = sum(len(o.data.polygons) for o in mesh_objs)
    thickness = 0.0032 if total_polys < 20000 else (0.0018 if total_polys < 60000 else 0.0010)

    for obj in mesh_objs:
        obj.data.materials.clear()
        obj.data.materials.append(clay)
        obj.data.materials.append(ink)
        if len(obj.data.polygons) <= 180000:
            mod = obj.modifiers.new(name="TrueWire", type="WIREFRAME")
            mod.thickness = thickness
            mod.use_replace = False
            mod.use_even_offset = True
            mod.material_offset = 1
            mod.offset = 0.02


def explode_parts(mesh_objs, factor=0.30):
    if len(mesh_objs) <= 1:
        return
    min_v, max_v = get_mesh_bounds(mesh_objs)
    overall_c = 0.5 * (min_v + max_v)
    for obj in mesh_objs:
        pmin, pmax = get_mesh_bounds([obj])
        pc = 0.5 * (pmin + pmax)
        delta = pc - overall_c
        if delta.length < 1e-4:
            continue
        shift = delta * factor
        if shift.length > 0.35:
            shift = shift.normalized() * 0.35
        obj.matrix_world.translation += shift
    bpy.context.view_layer.update()


summary = {}
t_all = time.time()

for idx, item in enumerate(ITEMS, start=1):
    key = item["key"]
    glb_path = Path(item["glb"])
    if not glb_path.exists():
        print(f"[SKIP] Bulunamadi: {glb_path}")
        continue

    t0 = time.time()
    clear_scene()
    setup_render_engine(res=item.get("res", 896), samples=item.get("samples", 40))
    cam = build_studio_env()

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported = [o for o in bpy.data.objects if o not in before]

    # Check stats BEFORE modifiers
    stats = inspect_stats(imported, glb_path)

    # Normalize & center
    rot_z = float(item.get("rot_z", 0.0))
    mesh_objs, min_v, max_v = normalize_imported(imported, extra_rot_z_deg=rot_z)
    center_z = 0.5 * (min_v.z + max_v.z)
    size = max_v - min_v
    radius = 0.5 * math.sqrt(size.x ** 2 + size.y ** 2 + size.z ** 2)
    dist = max(radius * 2.55, 2.95)

    # Ensure PartCrafter vertex colors render properly if no material textures
    if item.get("is_partcrafter", False):
        palette = [
            (0.88, 0.34, 0.30, 1.0),
            (0.28, 0.62, 0.88, 1.0),
            (0.32, 0.78, 0.48, 1.0),
            (0.92, 0.72, 0.24, 1.0),
            (0.68, 0.42, 0.88, 1.0),
            (0.94, 0.52, 0.22, 1.0),
            (0.26, 0.76, 0.74, 1.0),
            (0.86, 0.42, 0.64, 1.0),
        ]
        for pidx, mobj in enumerate(mesh_objs):
            has_tex = False
            for mat in mobj.data.materials:
                if mat and mat.use_nodes:
                    for n in mat.node_tree.nodes:
                        if n.type in ("TEX_IMAGE", "VERTEX_COLOR", "ATTRIBUTE"):
                            has_tex = True
                            break
            if not has_tex:
                mat = bpy.data.materials.new(f"PartColor_{pidx}")
                mat.use_nodes = True
                bsdf = mat.node_tree.nodes.get("Principled BSDF")
                bsdf.inputs["Base Color"].default_value = palette[pidx % len(palette)]
                bsdf.inputs["Roughness"].default_value = 0.45
                mobj.data.materials.clear()
                mobj.data.materials.append(mat)

    outputs = {}
    # 1. Front 3/4 Beauty
    set_camera_orbit(cam, az_deg=28.0, el_deg=14.0, dist=dist, target_z=center_z)
    p_front = OUT_DIR / f"{key}_front.png"
    bpy.context.scene.render.filepath = str(p_front)
    bpy.ops.render.render(write_still=True)
    outputs["front"] = str(p_front)

    # 2. Back 3/4 Beauty (if requested)
    if item.get("render_back", False):
        set_camera_orbit(cam, az_deg=-148.0, el_deg=16.0, dist=dist, target_z=center_z)
        p_back = OUT_DIR / f"{key}_back.png"
        bpy.context.scene.render.filepath = str(p_back)
        bpy.ops.render.render(write_still=True)
        outputs["back"] = str(p_back)

    # 3. Exploded view (for PartCrafter)
    if item.get("render_exploded", False) and len(mesh_objs) > 1:
        explode_parts(mesh_objs, factor=0.35)
        set_camera_orbit(cam, az_deg=30.0, el_deg=16.0, dist=dist * 1.18, target_z=center_z)
        p_exp = OUT_DIR / f"{key}_exploded.png"
        bpy.context.scene.render.filepath = str(p_exp)
        bpy.ops.render.render(write_still=True)
        outputs["exploded"] = str(p_exp)

    # 4. True Topology Wireframe Clay (if requested)
    if item.get("render_wire", False):
        apply_clay_wireframe(mesh_objs, restore_quads=item.get("restore_quads", False))
        # Record recovered quad stats if restored
        if item.get("restore_quads", False):
            q_cnt = sum(1 for o in mesh_objs for p in o.data.polygons if len(p.vertices) == 4)
            p_cnt = sum(len(o.data.polygons) for o in mesh_objs)
            stats["restored_quads"] = q_cnt
            stats["restored_quad_pct"] = round(100.0 * q_cnt / max(p_cnt, 1), 1)
        set_camera_orbit(cam, az_deg=28.0, el_deg=14.0, dist=dist, target_z=center_z)
        p_wire = OUT_DIR / f"{key}_wire.png"
        bpy.context.scene.render.filepath = str(p_wire)
        bpy.ops.render.render(write_still=True)
        outputs["wire"] = str(p_wire)

    dt = time.time() - t0
    stats["render_time_s"] = round(dt, 2)
    stats["renders"] = outputs
    summary[key] = stats
    print(
        f"[{idx}/{len(ITEMS)}] {key} | {stats['file_mb']} MB | "
        f"polys={stats['polygons']:,} (quad={stats['quad_pct']}%) | "
        f"tris={stats['triangles']:,} | tex={stats['max_tex']}px | "
        f"bones={stats['bones']} | {dt:.1f}s"
    )

(OUT_DIR / "render_summary.json").write_text(
    json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(f"\n=== TAMAMLANDI: {len(summary)} model | toplam {time.time() - t_all:.1f} sn ===")
