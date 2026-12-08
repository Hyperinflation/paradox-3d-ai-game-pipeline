import bpy, os, math
from mathutils import Vector

mdir = r"c:\Users\halit\OneDrive\Desktop\Demo\godot_project\assets\models"
icon_dir = r"c:\Users\halit\OneDrive\Desktop\Demo\godot_project\assets\icons"
os.makedirs(icon_dir, exist_ok=True)

# --- 1. MEASURE EXACT BOOKCASE SHELVES, PHONE CRADLE, AND JARS ---
def measure_obj(fn):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(mdir, fn))
    vs = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices]
    mn = [min(v[i] for v in vs) for i in range(3)]
    mx = [max(v[i] for v in vs) for i in range(3)]
    # Godot (X, Y, Z) = Blender (X, Z, -Y)
    print(f"MEASURE {fn:30s} | Godot X=[{mn[0]:+.3f},{mx[0]:+.3f}] Y=[{mn[2]:+.3f},{mx[2]:+.3f}] Z=[{-mx[1]:+.3f},{-mn[1]:+.3f}]", flush=True)
    return vs

bc_vs = measure_obj("wooden_bookcase.glb")
# Find horizontal shelf heights (Z in Blender = Y in Godot) by histogramming vertices with |x| < 0.55 and y near front
for z_cm in range(10, 200, 5):
    z0, z1 = z_cm / 100.0, (z_cm + 5) / 100.0
    cnt = sum(1 for v in bc_vs if z0 <= v.z < z1 and abs(v.x) < 0.55)
    if cnt > 40:
        print(f"  BOOKCASE_SLICE Y={z0:.2f}..{z1:.2f}m: verts={cnt}", flush=True)

for fn in ["jar_tall.glb", "jar_medium.glb", "jar_small.glb", "rotary_telephone_body.glb", "rotary_telephone_handset.glb", "detective_desk.glb", "filing_cabinet.glb", "tv_stand_cabinet.glb"]:
    measure_obj(fn)

# --- 2. RENDER CRISP 256x256 TRANSPARENT 3D STUDIO ICONS FROM ACTUAL .GLB MODELS! ---
icons_spec = [
    ("key_small_brass",    "key_small_brass.glb",      (25, 0, 35),  None),
    ("matchbox",           "matchbox_rusty_lake.glb",  (24, 0, -32), None),
    ("screwdriver",        "vintage_screwdriver.glb",  (22, 0, 38),  None),
    ("typewriter_ribbon",  "typewriter_ribbon.glb",    (28, 0, 25),  None),
    ("audio_tape",         "audio_tape_paradox.glb",   (22, 0, -24), None),
    ("specimen_brain",     "specimen_brain.glb",       (20, 0, 25),  None),
    ("specimen_eyeball",   "specimen_eyeball.glb",     (12, 0, 15),  None),
    ("specimen_mini_cube", "specimen_mini_cube.glb",   (26, 0, 35),  None),
    ("cube_white",         "memory_cubes.glb",         (28, 0, 38),  (0.96, 0.94, 0.88, 1.0)),
    ("cube_black",         "memory_cubes.glb",         (28, 0, 38),  (0.14, 0.14, 0.18, 1.0)),
    ("cube_blue",          "memory_cubes.glb",         (28, 0, 38),  (0.24, 0.56, 0.95, 1.0)),
    ("key_exit_ornate",    "key_exit_ornate.glb",      (22, 0, 35),  None),
]

for item_id, glb_name, rot_deg, tint_rgba in icons_spec:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices: d.use = (d.type == dt)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 256
    scene.render.resolution_y = 256
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    bpy.ops.import_scene.gltf(filepath=os.path.join(mdir, glb_name))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    # For memory_cubes.glb keep only first cube if multiple exist
    if item_id.startswith("cube_") and len(meshes) > 1:
        for extra in meshes[1:]:
            bpy.data.objects.remove(extra, do_unlink=True)
        meshes = meshes[:1]

    # Center and normalize model to 1.0m unit bounding sphere
    vs = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    ctr = 0.5 * (mn + mx)
    span = max((mx - mn).length, 1e-4)

    piv = bpy.data.objects.new("Pivot", None)
    bpy.context.collection.objects.link(piv)
    for o in meshes:
        o.parent = piv
        o.location -= ctr
        if tint_rgba is not None:
            mat = bpy.data.materials.new(f"Mat_{item_id}")
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = tint_rgba
                bsdf.inputs["Roughness"].default_value = 0.25
                if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Color"].default_value = tint_rgba
                    bsdf.inputs["Emission Strength"].default_value = 0.35 if item_id != "cube_black" else 0.05
            o.data.materials.clear()
            o.data.materials.append(mat)
    piv.scale = Vector((1.0 / span, 1.0 / span, 1.0 / span))
    piv.rotation_euler = tuple(math.radians(a) for a in rot_deg)

    # Studio 3-point warm-cool icon lighting
    for lname, loc, en, col in [
        ("Key", (-1.4, -2.0, 1.6), 180.0, (1.0, 0.94, 0.84)),
        ("Fill", (1.6, -1.6, 0.8), 95.0, (0.78, 0.88, 1.0)),
        ("Rim", (0.0, 1.8, 1.5), 140.0, (1.0, 0.96, 0.88)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = en; ld.color = col; ld.size = 1.4
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 50.0
    co = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector((0.0, -1.72, 0.10))
    co.rotation_euler = (Vector((0, 0, 0)) - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    out_png = os.path.join(icon_dir, f"{item_id}.png")
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"ICON_RENDERED: {item_id}.png", flush=True)
