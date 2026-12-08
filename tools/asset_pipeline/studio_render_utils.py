"""
Shared Blender 5.3 Cycles OptiX + Rusty Lake Studio Renderer & Mobile GLB Exporter
----------------------------------------------------------------------------------
Used by both:
  - blender_process_and_render.py (TRELLIS.2 INT8 post-processing)
  - procedural/build_*.py (Blender 5.3 bpy+bmesh+PIL interactive puzzle assets)
"""

import json
import math
import os
import bpy
from mathutils import Vector


def load_pipeline_config(config_path):
    if config_path and os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "render_settings": {
            "engine": "CYCLES",
            "device": "OPTIX",
            "use_denoising": True,
            "denoiser": "OPTIX",
            "view_transform": "AgX",
            "look": "AgX - Medium High Contrast",
            "use_persistent_data": True,
            "samples": 24,
            "adaptive_threshold": 0.04,
            "max_bounces": 6,
            "preview_resolution": [1920, 1080],
            "turntable_resolution": [1280, 720],
            "turntable_frames": 72,
            "fps": 24,
        },
        "mobile_export": {
            "max_texture_size": 1024,
            "image_format": "JPEG",
            "jpeg_quality": 88,
        },
    }


def compute_bounds(mesh_objects):
    min_v = Vector((float("inf"), float("inf"), float("inf")))
    max_v = Vector((float("-inf"), float("-inf"), float("-inf")))
    for obj in mesh_objects:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
    return min_v, max_v


def count_triangles(mesh_objects):
    total = 0
    for obj in mesh_objects:
        obj.data.calc_loop_triangles()
        total += len(obj.data.loop_triangles)
    return total


def export_mobile_glb(objects_to_export, output_path, image_format="JPEG", jpeg_quality=88):
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects_to_export:
        obj.select_set(True)
    if objects_to_export:
        bpy.context.view_layer.objects.active = objects_to_export[0]

    base_kwargs = dict(
        filepath=output_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
    )

    # Try Blender 4.x/5.x JPEG quality packing for tiny S24 FE GLBs (e.g. 1-2 MB)
    try:
        bpy.ops.export_scene.gltf(
            export_image_format=image_format,
            export_image_quality=jpeg_quality,
            **base_kwargs,
        )
    except TypeError:
        try:
            bpy.ops.export_scene.gltf(
                export_image_format=image_format,
                **base_kwargs,
            )
        except TypeError:
            bpy.ops.export_scene.gltf(**base_kwargs)

    return round(os.path.getsize(output_path) / 1024.0, 1)


def configure_cycles_optix_agx(config):
    scene = bpy.context.scene
    rs = config.get("render_settings", {})

    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(rs.get("samples", 24))
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = float(rs.get("adaptive_threshold", 0.04))
    scene.cycles.max_bounces = int(rs.get("max_bounces", 6))
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.render.use_persistent_data = bool(rs.get("use_persistent_data", True))

    # Enable OPTIX GPU on RTX 5070 Laptop, fallback to CUDA then CPU safely
    device_used = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in (rs.get("device", "OPTIX"), "OPTIX", "CUDA"):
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

    # OPTIX Denoiser
    scene.cycles.use_denoising = bool(rs.get("use_denoising", True))
    if scene.cycles.use_denoising:
        try:
            scene.cycles.denoiser = rs.get("denoiser", "OPTIX") if device_used == "OPTIX" else "OPENIMAGEDENOISE"
        except Exception:
            pass

    # AgX - Medium High Contrast color management
    try:
        scene.view_settings.view_transform = rs.get("view_transform", "AgX")
        scene.view_settings.look = rs.get("look", "AgX - Medium High Contrast")
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.10

    return f"CYCLES ({device_used})"


def setup_rusty_lake_studio(min_v, max_v, lens_mm=50.0):
    scene = bpy.context.scene
    size = max_v - min_v
    center = (min_v + max_v) * 0.5
    radius = max(size.length * 0.5, 0.05)

    # Moody dark sage-charcoal Rusty Lake backdrop
    world = bpy.data.worlds.new("RustyLakeStudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.025, 0.034, 0.030, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    # Matte detective-room floor plane catching soft contact shadows
    bpy.ops.mesh.primitive_plane_add(size=radius * 26.0, location=(0.0, 0.0, min_v.z - 0.001))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    fmat = bpy.data.materials.new("RustyLakeFloorMat")
    fmat.use_nodes = True
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.040, 0.046, 0.040, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.90
    floor.data.materials.append(fmat)

    def add_area_light(name, location, target, color, energy, light_size):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.color = color
        ldata.energy = energy
        ldata.size = light_size
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = location
        direction = (target - location).normalized()
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lobj

    dist = radius * 3.3
    power_scale = (dist / 2.0) ** 2

    # Key: Warm Vintage Banker Lamp (Amber-Cream)
    add_area_light(
        "KeyLight_WarmLamp",
        center + Vector((-dist * 0.85, -dist * 0.95, dist * 0.70)),
        center,
        color=(1.0, 0.79, 0.54),
        energy=135.0 * power_scale,
        light_size=radius * 1.3,
    )

    # Fill: Cold Misty Rusty Lake Window (Muted Slate Blue)
    add_area_light(
        "FillLight_MistyWindow",
        center + Vector((dist * 1.05, -dist * 0.55, dist * 0.30)),
        center,
        color=(0.54, 0.68, 0.76),
        energy=45.0 * power_scale,
        light_size=radius * 2.2,
    )

    # Rim: Subtle Surreal Sage-Silver Backlight
    add_area_light(
        "RimLight_Silhouette",
        center + Vector((dist * 0.35, dist * 1.15, dist * 0.85)),
        center,
        color=(0.72, 0.85, 0.79),
        energy=72.0 * power_scale,
        light_size=radius * 1.0,
    )

    pivot = bpy.data.objects.new("TurntablePivot", None)
    scene.collection.objects.link(pivot)
    pivot.location = center

    cam_data = bpy.data.cameras.new("PreviewCamera")
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.clip_start = max(0.005, radius * 0.02)
    cam_data.clip_end = max(50.0, radius * 40.0)
    cam_obj = bpy.data.objects.new("PreviewCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Compute exact distance for 16:9 widescreen so tall objects (2.15m clock) AND wide objects fit 100% with margin
    aspect = 16.0 / 9.0
    fov_h = 2.0 * math.atan(cam_data.sensor_width / (2.0 * lens_mm))
    fov_v = 2.0 * math.atan(math.tan(fov_h * 0.5) / aspect)
    horiz_span = max(size.x, size.y, math.hypot(size.x, size.y) * 0.78)
    dist_v = (size.z * 0.5) / math.tan(fov_v * 0.5)
    dist_h = (horiz_span * 0.5) / math.tan(fov_h * 0.5)
    cam_dist = max(dist_v, dist_h, radius * 2.2) * 1.32

    cam_obj.parent = pivot
    cam_obj.location = Vector((cam_dist * 0.42, -cam_dist * 0.90, cam_dist * 0.14))

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = pivot
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    return pivot, cam_obj


def render_preview_and_turntable(pivot, render_dir, asset_id, config, skip_turntable=False):
    os.makedirs(render_dir, exist_ok=True)
    scene = bpy.context.scene
    rs = config.get("render_settings", {})

    prev_res = rs.get("preview_resolution", [1920, 1080])
    preview_path = os.path.join(render_dir, f"{asset_id}_preview.png")
    scene.render.resolution_x = int(prev_res[0])
    scene.render.resolution_y = int(prev_res[1])
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = preview_path
    pivot.rotation_euler = (0.0, 0.0, 0.0)
    bpy.ops.render.render(write_still=True)

    turntable_path = None
    if not skip_turntable:
        tt_res = rs.get("turntable_resolution", [1280, 720])
        frames = int(rs.get("turntable_frames", 72))
        fps = int(rs.get("fps", 24))
        turntable_path = os.path.join(render_dir, f"{asset_id}_turntable.mp4")

        scene.frame_start = 1
        scene.frame_end = frames
        scene.render.fps = fps
        scene.render.resolution_x = int(tt_res[0])
        scene.render.resolution_y = int(tt_res[1])

        pivot.rotation_euler = (0.0, 0.0, 0.0)
        pivot.keyframe_insert(data_path="rotation_euler", frame=1)
        pivot.rotation_euler = (0.0, 0.0, math.radians(360.0))
        pivot.keyframe_insert(data_path="rotation_euler", frame=frames + 1)

        # Ensure linear seamless loop across Blender 4.x & 5.x action APIs
        if pivot.animation_data and pivot.animation_data.action:
            action = pivot.animation_data.action
            fcurves = getattr(action, "fcurves", None)
            if fcurves:
                for fc in fcurves:
                    for kf in fc.keyframe_points:
                        kf.interpolation = "LINEAR"

        # Blender 5.0+ requires media_type = 'VIDEO' before file_format = 'FFMPEG'
        if hasattr(scene.render.image_settings, "media_type"):
            scene.render.image_settings.media_type = "VIDEO"
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.ffmpeg.format = "MPEG4"
        scene.render.ffmpeg.codec = "H264"
        scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
        scene.render.filepath = turntable_path
        bpy.ops.render.render(animation=True)

    return preview_path, turntable_path
