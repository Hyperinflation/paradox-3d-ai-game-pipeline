"""
Blender 5.3 Batch GLB Material Fixer (Godot 4 & Blender glTF 2.0 Safe!)
-----------------------------------------------------------------------
Patches every procedural .glb in godot_project/assets/models/ (including parts/) whose
materials previously relied on Blender procedural Noise->ColorRamp nodes (which glTF drops),
replacing them with crisp packed PIL wood/wool/tweed/hair textures + exact linear Base Color!
"""

import os
import sys
import bpy

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS_DIR = os.path.join(ROOT_DIR, "godot_project", "assets", "models")
TEX_DIR = os.path.join(ROOT_DIR, "assets_source", "pil_textures")

# Map material name keywords -> (packed PIL png filename, roughness, spec)
MATERIAL_MAP = [
    ("interiorwood",    ("glb_dark_trim.png",   0.86, 0.18)),
    ("trimwood",        ("glb_dark_trim.png",   0.76, 0.22)),
    ("framewood",       ("glb_dark_trim.png",   0.76, 0.22)),
    ("darkwood",        ("glb_dark_trim.png",   0.76, 0.22)),
    ("drawerwood",      ("glb_inner_wood.png",  0.84, 0.18)),
    ("inner",           ("glb_inner_wood.png",  0.84, 0.18)),
    ("mahogany",        ("glb_mahogany.png",    0.72, 0.26)),
    ("walnut",          ("glb_mahogany.png",    0.74, 0.24)),
    ("wood",            ("glb_mahogany.png",    0.74, 0.24)),
    ("camelochre",      ("glb_ochre_wool.png",  0.86, 0.16)),
    ("browngraytweed",  ("glb_tweed_dark.png",  0.88, 0.16)),
    ("silvergrayvest",  ("glb_silver_vest.png", 0.82, 0.18)),
    ("creamshirt",      ("glb_cream_shirt.png", 0.82, 0.15)),
    ("whiteshirt",      ("glb_white_cloth.png", 0.80, 0.15)),
    ("whitebowtie",     ("glb_white_cloth.png", 0.72, 0.18)),
    ("blacktie",        ("glb_black_silk.png",  0.48, 0.35)),
    ("hairmat",         ("glb_dark_hair.png",   0.82, 0.18)),
    ("beardmat",        ("glb_beard_salt.png",  0.84, 0.15)),
    ("beakmat",         ("glb_beak_slate.png",  0.38, 0.45)),
    ("inksoot",         ("glb_black_silk.png",  0.94, 0.06)),
    ("brain_preserved", ("glb_inner_wood.png",  0.45, 0.40)),
]


def ensure_box_uv(obj, scale=2.0):
    mesh = obj.data
    if mesh.uv_layers and len(mesh.uv_layers) > 0:
        return
    uv = mesh.uv_layers.new(name="UVMap")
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


def patch_glb(glb_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb_path)

    changed = False
    for mat in bpy.data.materials:
        if not mat or not mat.use_nodes:
            continue
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        # Only patch materials that lost their procedural texture (unlinked Base Color near white!)
        bc = bsdf.inputs["Base Color"]
        if bc.is_linked:
            continue

        mlow = mat.name.lower()
        # Special preserved brain tint
        if "brain_preserved" in mlow:
            bc.default_value = (0.34, 0.19, 0.18, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.42
            changed = True
            continue

        matched = None
        for kw, cfg in MATERIAL_MAP:
            if kw in mlow:
                matched = cfg
                break
        if matched:
            png_name, rough, spec = matched
            img_path = os.path.join(TEX_DIR, png_name)
            if os.path.exists(img_path):
                img = bpy.data.images.load(img_path, check_existing=True)
                img.pack()
                tex = nodes.new("ShaderNodeTexImage")
                tex.image = img
                links.new(tex.outputs["Color"], bc)
                bsdf.inputs["Roughness"].default_value = rough
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = spec
                changed = True

    if changed:
        for obj in bpy.context.scene.objects:
            if obj.type == "MESH":
                ensure_box_uv(obj, scale=2.2)
        bpy.ops.object.select_all(action="SELECT")
        try:
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format="GLB",
                use_selection=True,
                export_yup=True,
                export_image_format="JPEG",
                export_image_quality=88,
                export_materials="EXPORT",
            )
        except TypeError:
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format="GLB",
                use_selection=True,
                export_yup=True,
                export_materials="EXPORT",
            )
        print(f"[FIXED GLB] {os.path.relpath(glb_path, MODELS_DIR)}")


def main():
    count = 0
    for root, _dirs, files in os.walk(MODELS_DIR):
        for fn in sorted(files):
            if fn.lower().endswith(".glb"):
                patch_glb(os.path.join(root, fn))
                count += 1
    print(f"[ALL DONE] Scanned {count} GLBs for glTF material safety.")


if __name__ == "__main__":
    main()
