"""
Headless Blender 5.3 TRELLIS.2 Post-Processor & Rusty Lake Cycles OptiX Renderer
--------------------------------------------------------------------------------
Processes raw ComfyUI TRELLIS.2 INT8 .glb outputs:
  1. Centers & grounds pivot (bottom_center -> Z=0, or center) and scales to target_height_m.
  2. Decimates triangles & downscales textures to Samsung Galaxy S24 FE budget.
  3. Clamps Roughness/Specular for Rusty Lake matte hand-painted feel.
  4. Exports mobile GLB (1024px JPEG-88) into godot_project/assets/models/.
  5. Renders Cycles OPTIX AgX preview PNG + 360-degree H.264 turntable MP4.
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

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
    parser.add_argument("--input", required=True)
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--config", default="")
    parser.add_argument("--godot-out", required=True)
    parser.add_argument("--render-dir", required=True)
    parser.add_argument("--skip-turntable", action="store_true")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    config = load_pipeline_config(args.config)

    with open(args.manifest, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    asset = next((a for a in manifest["assets"] if a["id"] == args.asset_id), None)
    if not asset:
        raise ValueError(f"Asset '{args.asset_id}' not found in {args.manifest}")
    profile = manifest["profiles"][asset["profile"]]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args.input)

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    armature_objs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not mesh_objs:
        raise RuntimeError(f"No meshes found in {args.input}")

    # Preserve armature hierarchy if this is an auto-rigged character (e.g. corrupted_soul)
    is_rigged = len(armature_objs) > 0
    if not is_rigged:
        bpy.ops.object.select_all(action="DESELECT")
        for o in mesh_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = mesh_objs[0]
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        if len(mesh_objs) > 1:
            bpy.ops.object.join()
        main_obj = bpy.context.view_layer.objects.active
        main_obj.name = args.asset_id
        for o in list(bpy.context.scene.objects):
            if o != main_obj:
                bpy.data.objects.remove(o, do_unlink=True)
        mesh_objs = [main_obj]
        root_targets = [main_obj]
    else:
        root_targets = armature_objs

    # Normalize scale & pivot
    rot_fix = asset.get("rotation_fix_deg", [0, 0, 0])
    if rot_fix and any(rot_fix):
        for rt in root_targets:
            rt.rotation_euler = Euler([math.radians(a) for a in rot_fix], "XYZ")

    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    height = max((max_v - min_v).z, 1e-5)
    scale_f = asset["target_height_m"] / height

    if is_rigged:
        # Wrap animated armature under a clean non-animated root empty so NLA keyframes never override scale/pivot
        norm_root = bpy.data.objects.new(f"{args.asset_id}_Root", None)
        bpy.context.scene.collection.objects.link(norm_root)
        for rt in root_targets:
            rt.parent = norm_root
        norm_root.scale = (scale_f, scale_f, scale_f)
        bpy.context.view_layer.update()
        min_v, max_v = compute_bounds(mesh_objs)
        center = (min_v + max_v) * 0.5
        norm_root.location = Vector((-center.x, -center.y, -min_v.z if asset["pivot_mode"] == "bottom_center" else -center.z))
        bpy.context.view_layer.update()
    else:
        for rt in root_targets:
            rt.scale = (rt.scale.x * scale_f, rt.scale.y * scale_f, rt.scale.z * scale_f)
        bpy.context.view_layer.update()
        min_v, max_v = compute_bounds(mesh_objs)
        center = (min_v + max_v) * 0.5
        offset = Vector((-center.x, -center.y, -min_v.z if asset["pivot_mode"] == "bottom_center" else -center.z))
        for rt in root_targets:
            rt.location += offset
        bpy.ops.object.select_all(action="DESELECT")
        mesh_objs[0].select_set(True)
        bpy.context.view_layer.objects.active = mesh_objs[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Decimate to S24 FE budget if needed
    raw_tris = count_triangles(mesh_objs)
    max_tris = asset.get("max_triangles", profile["max_triangles"])
    if raw_tris > max_tris and not is_rigged:
        obj = mesh_objs[0]
        ratio = max(0.03, min(0.98, max_tris / float(raw_tris)))
        mod = obj.modifiers.new("S24FE_Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    final_tris = count_triangles(mesh_objs)

    # Resize textures & apply Rusty Lake matte roughness floor
    max_tex = profile.get("texture_size", config.get("mobile_export", {}).get("max_texture_size", 1024))
    min_rough = profile.get("min_roughness", 0.72)
    spec_lvl = profile.get("specular_ior_level", 0.25)
    seen_imgs = set()

    for obj in mesh_objs:
        if len(obj.data.polygons) > 0:
            obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
            obj.data.update()
        for slot in obj.material_slots:
            mat = slot.material
            if not mat or not mat.use_nodes:
                continue
            nodes = mat.node_tree.nodes
            links = mat.node_tree.links
            for n in nodes:
                if n.type == "TEX_IMAGE" and n.image and n.image.name not in seen_imgs:
                    seen_imgs.add(n.image.name)
                    w, h = n.image.size[0], n.image.size[1]
                    if w > max_tex or h > max_tex:
                        s = max_tex / float(max(w, h))
                        n.image.scale(max(64, int(round(w * s))), max(64, int(round(h * s))))
                        try:
                            n.image.pack()
                        except Exception:
                            pass
            bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf:
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = spec_lvl
                rough_in = bsdf.inputs.get("Roughness")
                if rough_in:
                    if rough_in.is_linked:
                        src = rough_in.links[0].from_socket
                        links.remove(rough_in.links[0])
                        mx = nodes.new("ShaderNodeMath")
                        mx.operation = "MAXIMUM"
                        mx.inputs[1].default_value = min_rough
                        links.new(src, mx.inputs[0])
                        links.new(mx.outputs["Value"], rough_in)
                    else:
                        rough_in.default_value = max(rough_in.default_value, min_rough)

    export_objs = list(bpy.context.scene.objects)
    mob = config.get("mobile_export", {})
    glb_kb = export_mobile_glb(
        export_objs,
        args.godot_out,
        image_format=mob.get("image_format", "JPEG"),
        jpeg_quality=int(mob.get("jpeg_quality", 88)),
    )

    bpy.context.view_layer.update()
    min_v, max_v = compute_bounds(mesh_objs)
    engine_str = configure_cycles_optix_agx(config)
    pivot, _ = setup_rusty_lake_studio(min_v, max_v)
    preview_png, turntable_mp4 = render_preview_and_turntable(
        pivot, args.render_dir, args.asset_id, config, skip_turntable=args.skip_turntable
    )

    dims = max_v - min_v
    report = {
        "asset_id": args.asset_id,
        "engine": engine_str,
        "raw_triangles": raw_tris,
        "final_triangles": final_tris,
        "glb_size_kb": glb_kb,
        "dimensions_m": [round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)],
        "preview_png": os.path.abspath(preview_png),
        "turntable_mp4": os.path.abspath(turntable_mp4) if turntable_mp4 else None,
        "godot_glb": os.path.abspath(args.godot_out),
    }
    with open(os.path.join(args.render_dir, f"{args.asset_id}_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("PIPELINE_RESULT_JSON:" + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
