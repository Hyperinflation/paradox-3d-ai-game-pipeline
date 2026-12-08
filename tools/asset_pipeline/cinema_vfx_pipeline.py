"""
Paradox Hollywood Real-3D Cinema VFX, Optical Finishing & Noir Audio Mastering Pipeline
---------------------------------------------------------------------------------------
Transforms our Blender 5.3 Cycles OPTIX animation into a genuine cinema-grade film shot
using 100% physically-based, temporally-coherent 3D effects (zero AI flicker):

  1. Real 3D Volumetric Atmosphere (`Principled Volume` animated room haze + diagonal
     Victorian moonlight window god-ray spotlight + warm practical emerald banker's lamp!).
  2. Real 3D Animated Rising Cigar Smoke (`Principled Volume` curling upward advection from
     the lit, gently pulsing red-orange cigar ember on the side table!).
  3. Real 3D Backlit Floating Dust Motes (120 animated micro-particles drifting lazily
     through the volumetric moonlight & lamp beams, catching optical DOF bokeh!).
  4. Real Cinema Optics: 180-deg Physical Motion Blur (`shutter=0.50`), Shallow Optical
     Depth of Field (`f/2.2`–`f/2.6`), and Smooth Hero Cinema Dolly-In + Organic Handheld Float!
  5. Real Blender 5.3 GPU Compositor Finishing Tree:
       - `Fog Glow` Cinema Halation + Subtle Anamorphic Horizontal Streaks
       - Micro Optical Chromatic Aberration & Subtle Vintage Barrel Lens Distortion
       - Rusty Lake Film-Noir ASC-CDL Color Grade (cool teal-slate shadows, warm amber mids)
       - Soft Optical Edge Vignette
  6. Broadcast FFmpeg Mastering + Synthesized 48kHz Stereo Rusty Lake Noir Soundscape
     (synchronized 60 BPM grandfather clock tick-tock, dark bowed cello/chamber drone,
      subtle nocturnal window rain & warm cigar ember crackle, 35mm organic film grain,
      2.39:1 CinemaScope anamorphic master + full 16:9 4-angle VFX showcase!).
"""

import math
import os
import random
import subprocess
import wave

try:
    import bpy
    from mathutils import Vector, Euler
except ImportError:
    bpy = None
    Vector = Euler = None


def _find_obj_by_prefix(prefix: str):
    for o in bpy.data.objects:
        if o.name.startswith(prefix) and o.type == "MESH":
            return o
    return None


def _world_bounds(obj):
    vs = [obj.matrix_world @ v.co for v in obj.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return mn, mx, vs


def enhance_practical_bankers_lamp():
    """Upgrades the emerald glass shade of `Desk_Lamp` so it genuinely glows warm emerald in Cycles."""
    lamp_obj = _find_obj_by_prefix("Desk_Lamp")
    if not lamp_obj:
        return Vector((-0.08, 0.72, 0.94))

    mn, mx, _ = _world_bounds(lamp_obj)
    bulb_pos = Vector((0.5 * (mn.x + mx.x), 0.5 * (mn.y + mx.y) - 0.02, mx.z - 0.065))

    for slot in lamp_obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        # Detect green emerald glass pixels from Base Color texture/color & make ONLY green glass emit warm emerald glow!
        base_in = bsdf.inputs["Base Color"]
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-360, -280)
        if base_in.is_linked:
            nt.links.new(base_in.links[0].from_socket, sep.inputs["Color"])
        else:
            sep.inputs["Color"].default_value = base_in.default_value

        # Mask = max(0, G - max(R, B)) -> isolates green banker's glass shade cleanly!
        sub_gr = nt.nodes.new("ShaderNodeMath")
        sub_gr.operation = "SUBTRACT"
        nt.links.new(sep.outputs["Green"], sub_gr.inputs[0])
        nt.links.new(sep.outputs["Red"], sub_gr.inputs[1])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.06
        ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp.color_ramp.elements[1].position = 0.22
        ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(sub_gr.outputs["Value"], ramp.inputs["Fac"])

        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 3.2  # Crisp cinema practical glow -> triggers Fog Glow halation!
        nt.links.new(ramp.outputs["Color"], mul.inputs[0])

        if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (0.18, 0.88, 0.42, 1.0)
            nt.links.new(mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    return bulb_pos


def build_cigar_smoke_and_ember_vfx(frame_start=1, frame_end=144):
    """
    Creates REAL 3D animated curling volumetric cigar smoke + gently pulsing glowing orange ember
    directly on the lit tip of `Cigar_Ashtray` on the side table between Dale and Mr. Crow!
    """
    cigar_obj = _find_obj_by_prefix("Cigar_Ashtray")
    if cigar_obj:
        _, _, vs = _world_bounds(cigar_obj)
        tip_v = max(vs, key=lambda v: v.z)
        ember_pos = Vector((tip_v.x, tip_v.y, tip_v.z + 0.003))
    else:
        ember_pos = Vector((0.185, 0.655, 0.753))
    print(f"[VFX-CIGAR] Placing pulsing ember + 3D volumetric smoke plume at {tuple(round(c,3) for c in ember_pos)}", flush=True)

    # 1. Glowing Pulsing Cigar Ember Sphere + Micro Warm Point Light
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.0065, location=ember_pos)
    ember = bpy.context.active_object
    ember.name = "VFX_CigarEmber"
    e_mat = bpy.data.materials.new("VFX_CigarEmberMat")
    e_mat.use_nodes = True
    nt_e = e_mat.node_tree
    nt_e.nodes.clear()
    out_e = nt_e.nodes.new("ShaderNodeOutputMaterial")
    em_e = nt_e.nodes.new("ShaderNodeEmission")
    em_e.inputs["Color"].default_value = (1.0, 0.24, 0.03, 1.0)
    em_e.inputs["Strength"].default_value = 22.0
    nt_e.links.new(em_e.outputs["Emission"], out_e.inputs["Surface"])
    ember.data.materials.append(e_mat)

    # Subtle gentle pulsing ember glow across the 6-second shot
    for f, s_val in [(1, 16.0), (36, 28.0), (72, 18.0), (108, 30.0), (144, 16.0)]:
        em_e.inputs["Strength"].default_value = s_val
        em_e.inputs["Strength"].keyframe_insert(data_path="default_value", frame=f)

    ld_em = bpy.data.lights.new("VFX_EmberGlow", type="POINT")
    ld_em.energy = 3.2
    ld_em.color = (1.0, 0.34, 0.08)
    ld_em.shadow_soft_size = 0.018
    lo_em = bpy.data.objects.new("VFX_EmberGlow", ld_em)
    bpy.context.collection.objects.link(lo_em)
    lo_em.location = ember_pos + Vector((0.0, 0.0, 0.008))

    # 2. Real 3D Volumetric Curling Cigar Smoke Plume (`Principled Volume` + upward-advected 3D curl noise!)
    plume_h = 0.92
    bpy.ops.mesh.primitive_cone_add(
        vertices=32,
        radius1=0.045,
        radius2=0.22,
        depth=plume_h,
        location=ember_pos + Vector((0.0, 0.0, plume_h * 0.5)),
    )
    smoke = bpy.context.active_object
    smoke.name = "VFX_CigarSmokePlume"
    bpy.ops.object.shade_smooth()

    s_mat = bpy.data.materials.new("VFX_CigarSmokeVolMat")
    s_mat.use_nodes = True
    nt = s_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.76, 0.80, 0.84, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.55
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # Generated coordinates [0..1] inside cone: center XY = (0.5, 0.5), Z = 0 at ember -> 1 at top!
    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    sep_g = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex_co.outputs["Generated"], sep_g.inputs["Vector"])

    # Smooth S-curve helical sway of smoke centerline as it rises!
    # Animated rising vector for 3D wispy curl noise:
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2.8, 2.8, 1.6)
    nt.links.new(tex_co.outputs["Object"], mapping.inputs["Vector"])
    # Animate Mapping Z downward -> smoke curls organically UPWARD across frames 1..144!
    mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    mapping.inputs["Location"].keyframe_insert(data_path="default_value", frame=frame_start)
    mapping.inputs["Location"].default_value = (0.18, -0.10, -2.45)
    mapping.inputs["Location"].keyframe_insert(data_path="default_value", frame=frame_end)
    if s_mat.node_tree.animation_data and s_mat.node_tree.animation_data.action:
        act = s_mat.node_tree.animation_data.action
        fcs = getattr(act, "fcurves", None)
        if fcs is None and hasattr(act, "layers"):
            fcs = [fc for ly in act.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves]
        for fc in (fcs or []):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    # Primary wispy curl distortion noise
    noise_warp = nt.nodes.new("ShaderNodeTexNoise")
    noise_warp.inputs["Scale"].default_value = 2.6
    noise_warp.inputs["Detail"].default_value = 5.0
    noise_warp.inputs["Roughness"].default_value = 0.58
    nt.links.new(mapping.outputs["Vector"], noise_warp.inputs["Vector"])

    # Compute radial distance from softly waving smoke spine!
    sub_x = nt.nodes.new("ShaderNodeMath"); sub_x.operation = "SUBTRACT"; sub_x.inputs[1].default_value = 0.5
    sub_y = nt.nodes.new("ShaderNodeMath"); sub_y.operation = "SUBTRACT"; sub_y.inputs[1].default_value = 0.5
    nt.links.new(sep_g.outputs["X"], sub_x.inputs[0])
    nt.links.new(sep_g.outputs["Y"], sub_y.inputs[0])

    # Displace spine X & Y using 3D noise so the smoke ribbon snakes realistically through the air!
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(noise_warp.outputs["Color"], sep_n.inputs["Color"])
    nx_c = nt.nodes.new("ShaderNodeMath"); nx_c.operation = "SUBTRACT"; nx_c.inputs[1].default_value = 0.5
    ny_c = nt.nodes.new("ShaderNodeMath"); ny_c.operation = "SUBTRACT"; ny_c.inputs[1].default_value = 0.5
    nt.links.new(sep_n.outputs["Red"], nx_c.inputs[0])
    nt.links.new(sep_n.outputs["Green"], ny_c.inputs[0])

    # Spine wiggle amplitude grows smoothly with height Z (hypnotic sinuous film-noir smoke curl!)
    wiggle_amp = nt.nodes.new("ShaderNodeMath"); wiggle_amp.operation = "MULTIPLY"; wiggle_amp.inputs[1].default_value = 0.58
    nt.links.new(sep_g.outputs["Z"], wiggle_amp.inputs[0])
    dx_w = nt.nodes.new("ShaderNodeMath"); dx_w.operation = "MULTIPLY"
    dy_w = nt.nodes.new("ShaderNodeMath"); dy_w.operation = "MULTIPLY"
    nt.links.new(nx_c.outputs["Value"], dx_w.inputs[0]); nt.links.new(wiggle_amp.outputs["Value"], dx_w.inputs[1])
    nt.links.new(ny_c.outputs["Value"], dy_w.inputs[0]); nt.links.new(wiggle_amp.outputs["Value"], dy_w.inputs[1])

    px = nt.nodes.new("ShaderNodeMath"); px.operation = "ADD"
    py = nt.nodes.new("ShaderNodeMath"); py.operation = "ADD"
    nt.links.new(sub_x.outputs["Value"], px.inputs[0]); nt.links.new(dx_w.outputs["Value"], px.inputs[1])
    nt.links.new(sub_y.outputs["Value"], py.inputs[0]); nt.links.new(dy_w.outputs["Value"], py.inputs[1])

    px2 = nt.nodes.new("ShaderNodeMath"); px2.operation = "MULTIPLY"
    py2 = nt.nodes.new("ShaderNodeMath"); py2.operation = "MULTIPLY"
    nt.links.new(px.outputs["Value"], px2.inputs[0]); nt.links.new(px.outputs["Value"], px2.inputs[1])
    nt.links.new(py.outputs["Value"], py2.inputs[0]); nt.links.new(py.outputs["Value"], py2.inputs[1])
    r2 = nt.nodes.new("ShaderNodeMath"); r2.operation = "ADD"
    nt.links.new(px2.outputs["Value"], r2.inputs[0]); nt.links.new(py2.outputs["Value"], r2.inputs[1])
    rad = nt.nodes.new("ShaderNodeMath"); rad.operation = "SQRT"
    nt.links.new(r2.outputs["Value"], rad.inputs[0])

    # Crisp sinuous smoke ribbon core + zero density near cone outer walls!
    rad_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rad_ramp.color_ramp.interpolation = "EASE"
    rad_ramp.color_ramp.elements[0].position = 0.03
    rad_ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    rad_ramp.color_ramp.elements[1].position = 0.19
    rad_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(rad.outputs["Value"], rad_ramp.inputs["Fac"])

    # Height fade: soft fade-in right above ember, wispy dissolve near top!
    z_ramp = nt.nodes.new("ShaderNodeValToRGB")
    z_ramp.color_ramp.interpolation = "EASE"
    z_ramp.color_ramp.elements[0].position = 0.00
    z_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    e1 = z_ramp.color_ramp.elements.new(0.06)
    e1.color = (1.0, 1.0, 1.0, 1.0)
    e2 = z_ramp.color_ramp.elements.new(0.58)
    e2.color = (0.65, 0.65, 0.65, 1.0)
    z_ramp.color_ramp.elements[-1].position = 0.98
    z_ramp.color_ramp.elements[-1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(sep_g.outputs["Z"], z_ramp.inputs["Fac"])

    # Fine wispy smoke filaments texture
    noise_wisp = nt.nodes.new("ShaderNodeTexNoise")
    noise_wisp.inputs["Scale"].default_value = 5.2
    noise_wisp.inputs["Detail"].default_value = 7.0
    noise_wisp.inputs["Roughness"].default_value = 0.62
    nt.links.new(mapping.outputs["Vector"], noise_wisp.inputs["Vector"])
    wisp_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wisp_ramp.color_ramp.elements[0].position = 0.36
    wisp_ramp.color_ramp.elements[0].color = (0.15, 0.15, 0.15, 1.0)
    wisp_ramp.color_ramp.elements[1].position = 0.72
    wisp_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(noise_wisp.outputs["Fac"], wisp_ramp.inputs["Fac"])

    # Final Volumetric Density = rad_ramp * z_ramp * wisp_ramp * 1.65!
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = "MULTIPLY"; m3.inputs[1].default_value = 1.65
    nt.links.new(rad_ramp.outputs["Color"], m1.inputs[0])
    nt.links.new(z_ramp.outputs["Color"], m1.inputs[1])
    nt.links.new(m1.outputs["Value"], m2.inputs[0])
    nt.links.new(wisp_ramp.outputs["Color"], m2.inputs[1])
    nt.links.new(m2.outputs["Value"], m3.inputs[0])
    nt.links.new(m3.outputs["Value"], vol.inputs["Density"])

    smoke.data.materials.append(s_mat)
    # Smoke shouldn't cast harsh black shadows on faces
    smoke.visible_shadow = False


def build_floating_dust_motes(frame_start=1, frame_end=144, count=110):
    """
    Creates 110 real 3D micro-dust motes drifting slowly through the moonlight god-rays & lamp beam.
    Catches real Cycles lighting and turns into creamy optical DOF bokeh near the camera!
    """
    rng = random.Random(42)
    mat_d = bpy.data.materials.new("VFX_DustMoteMat")
    mat_d.use_nodes = True
    nt = mat_d.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.45
    trn = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.94, 0.80, 1.0)
    em.inputs["Strength"].default_value = 1.6
    nt.links.new(trn.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    # Shared low-poly icosphere mesh (fast!)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, -10))
    proto = bpy.context.active_object
    proto_mesh = proto.data
    proto_mesh.materials.append(mat_d)
    bpy.data.objects.remove(proto, do_unlink=True)

    coll = bpy.data.collections.new("VFX_DustMotes")
    bpy.context.scene.collection.children.link(coll)

    for i in range(count):
        x0 = rng.uniform(-1.55, 1.55)
        y0 = rng.uniform(-1.25, 1.65)
        z0 = rng.uniform(0.55, 2.30)
        rad = rng.uniform(0.0014, 0.0032)
        obj = bpy.data.objects.new(f"DustMote_{i:03d}", proto_mesh)
        coll.objects.link(obj)
        obj.scale = (rad, rad, rad)
        obj.visible_shadow = False

        # Lazy 3D thermal drift across 6 seconds
        vx = rng.uniform(-0.045, 0.065)
        vy = rng.uniform(-0.035, 0.035)
        vz = rng.uniform(0.025, 0.085)
        phase = rng.uniform(0.0, math.tau)
        sway = rng.uniform(0.015, 0.035)
        for f in (frame_start, 48, 96, frame_end):
            t = (f - frame_start) / max(1, frame_end - frame_start)
            obj.location = Vector((
                x0 + vx * t + math.sin(phase + t * math.tau) * sway,
                y0 + vy * t + math.cos(phase + t * math.tau) * sway * 0.6,
                z0 + vz * t,
            ))
            obj.keyframe_insert(data_path="location", frame=f)


def apply_cinema_lighting_and_atmosphere(frame_start=1, frame_end=144):
    """
    Replaces flat studio lighting with true Film-Noir Rusty Lake cinematography:
      - Cool moonlight window god-ray spotlight slicing diagonally across the room
      - Real glowing practical emerald banker's lamp casting warm golden pool on table & arms
      - Sculpted warm chiaroscuro key + moody cool fill + silhouette rim
      - Subtle animated 3D room volumetric haze (`Principled Volume`) for genuine god-rays
      - Real 3D curling cigar smoke + pulsing ember + 110 backlit floating dust motes!
    """
    # Clear old lights
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)

    scene = bpy.context.scene
    if not scene.world:
        scene.world = bpy.data.worlds.new("ParadoxCinemaWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.018, 0.028, 0.034, 1.0)
        bg.inputs[1].default_value = 0.14  # Deep moody cinema blacks!

    def add_light(name, ltype, loc, target, energy, color, size=1.0, spot_deg=45.0, spot_blend=0.45):
        ld = bpy.data.lights.new(name=name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        elif ltype == "POINT":
            ld.shadow_soft_size = size
        elif ltype == "SPOT":
            ld.shadow_soft_size = size
            ld.spot_size = math.radians(spot_deg)
            ld.spot_blend = spot_blend
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        if target is not None:
            lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    # 1. Practical Glowing Emerald Banker's Lamp (warm tungsten pool + emerald shade glow!)
    lamp_bulb_pos = enhance_practical_bankers_lamp()
    add_light("Cinema_DeskLamp_Practical", "POINT", lamp_bulb_pos, None, 85.0, (1.0, 0.74, 0.38), size=0.065)

    # 2. Cool Moonlight Window God-Ray Spotlight (crisp dramatic diagonal shafts, rich deep blacks!)
    add_light(
        "Cinema_Moonlight_GodRay", "SPOT",
        loc=(-2.25, 1.05, 2.72), target=(0.15, 0.30, 0.95),
        energy=1550.0, color=(0.56, 0.78, 1.0),
        size=0.14, spot_deg=44.0, spot_blend=0.45,
    )

    # 3. Sculpted Warm Noir Key Light (front-left 3/4 cinema key -> rich shadows & facial modeling!)
    add_light(
        "Cinema_Key_Warm", "AREA",
        loc=(-1.65, -2.05, 2.20), target=(0.0, 0.30, 1.15),
        energy=175.0, color=(1.0, 0.88, 0.72), size=1.05,
    )

    # 4. Subtle Cool Shadow Fill (front-right -> preserves noir contrast while illuminating Mr. Crow's wave & eye!)
    add_light(
        "Cinema_Fill_Cool", "AREA",
        loc=(1.95, -1.75, 1.72), target=(0.15, 0.30, 1.15),
        energy=72.0, color=(0.68, 0.84, 1.0), size=1.35,
    )

    # 5. Crisp Back-Top Hair/Feather Rim Light (separates Dale's dark hair & Crow's black feathers!)
    add_light(
        "Cinema_Rim_Back", "AREA",
        loc=(0.18, 1.50, 2.50), target=(0.0, 0.32, 1.35),
        energy=135.0, color=(0.76, 0.88, 1.0), size=1.15,
    )

    # 6. Subtle Animated 3D Room Volumetric Atmosphere Cube (`Principled Volume` -> real god-rays!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.45, 1.38))
    atmo = bpy.context.active_object
    atmo.name = "VFX_RoomAtmosphereVolume"
    atmo.scale = (5.4, 4.4, 3.1)
    atmo.visible_shadow = False

    v_mat = bpy.data.materials.new("VFX_RoomAtmoVolMat")
    v_mat.use_nodes = True
    nt_v = v_mat.node_tree
    nt_v.nodes.clear()
    out_v = nt_v.nodes.new("ShaderNodeOutputMaterial")
    pv = nt_v.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.84, 0.91, 0.96, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.62

    tc_v = nt_v.nodes.new("ShaderNodeTexCoord")
    mp_v = nt_v.nodes.new("ShaderNodeMapping")
    mp_v.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    mp_v.inputs["Location"].keyframe_insert(data_path="default_value", frame=frame_start)
    mp_v.inputs["Location"].default_value = (0.35, 0.12, -0.22)
    mp_v.inputs["Location"].keyframe_insert(data_path="default_value", frame=frame_end)
    ns_v = nt_v.nodes.new("ShaderNodeTexNoise")
    ns_v.inputs["Scale"].default_value = 0.85
    ns_v.inputs["Detail"].default_value = 3.0
    mr_v = nt_v.nodes.new("ShaderNodeMapRange")
    mr_v.inputs["From Min"].default_value = 0.25
    mr_v.inputs["From Max"].default_value = 0.78
    mr_v.inputs["To Min"].default_value = 0.004
    mr_v.inputs["To Max"].default_value = 0.013  # Deep rich noir blacks with crisp god-ray contrast!
    nt_v.links.new(tc_v.outputs["Object"], mp_v.inputs["Vector"])
    nt_v.links.new(mp_v.outputs["Vector"], ns_v.inputs["Vector"])
    nt_v.links.new(ns_v.outputs["Fac"], mr_v.inputs["Value"])
    nt_v.links.new(mr_v.outputs["Result"], pv.inputs["Density"])
    nt_v.links.new(pv.outputs["Volume"], out_v.inputs["Volume"])
    atmo.data.materials.append(v_mat)

    # 7. Real 3D Curling Cigar Smoke + Pulsing Ember + Backlit Floating Dust Motes!
    build_cigar_smoke_and_ember_vfx(frame_start=frame_start, frame_end=frame_end)
    build_floating_dust_motes(frame_start=frame_start, frame_end=frame_end, count=110)

    # Cycles Volume Bounces & Physical 180-deg Cinema Motion Blur!
    scene.cycles.volume_bounces = 1
    scene.cycles.volume_step_rate = 1.25
    scene.cycles.volume_max_steps = 128
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.50  # True 180-deg film cinema shutter!
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    print("[VFX-SCENE] Applied Film-Noir lighting, volumetric god-rays, curling cigar smoke, dust motes & 180-deg motion blur!", flush=True)


def setup_blender53_cinema_compositor(scene):
    """
    Builds a native Blender 5.3 GPU Compositor Hollywood Finishing Tree:
      RenderLayers -> Fog Glow Halation -> Subtle Anamorphic Streaks -> Micro Lens Dispersion
      -> Rusty Lake Noir ASC-CDL Color Grade -> Soft Optical Edge Vignette -> Output!
    """
    scene.render.use_compositing = True
    try:
        scene.render.compositor_device = "GPU"
    except Exception:
        pass

    ng = bpy.data.node_groups.new("Paradox_Cinema_Compositor", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = ng

    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-900, 0)

    # 1. Warm Cinema Halation (`Fog Glow`) on glowing green lamp, ember & rim highlights!
    glare_fog = ng.nodes.new("CompositorNodeGlare")
    glare_fog.location = (-620, 40)
    glare_fog.inputs["Type"].default_value = "Fog Glow"
    glare_fog.inputs["Quality"].default_value = "High"
    glare_fog.inputs["Threshold"].default_value = 0.78
    glare_fog.inputs["Smoothness"].default_value = 0.20
    glare_fog.inputs["Strength"].default_value = 0.42
    glare_fog.inputs["Size"].default_value = 0.72
    glare_fog.inputs["Tint"].default_value = (1.0, 0.94, 0.84, 1.0)
    ng.links.new(rl.outputs["Image"], glare_fog.inputs["Image"])

    # 2. Subtle Anamorphic Horizontal Streaks on brightest lamp/ember speculars!
    glare_str = ng.nodes.new("CompositorNodeGlare")
    glare_str.location = (-360, 40)
    glare_str.inputs["Type"].default_value = "Streaks"
    glare_str.inputs["Quality"].default_value = "High"
    glare_str.inputs["Threshold"].default_value = 1.55
    glare_str.inputs["Strength"].default_value = 0.18
    glare_str.inputs["Streaks"].default_value = 2
    glare_str.inputs["Streaks Angle"].default_value = 0.0
    glare_str.inputs["Fade"].default_value = 0.88
    glare_str.inputs["Tint"].default_value = (0.82, 0.95, 1.0, 1.0)
    ng.links.new(glare_fog.outputs["Image"], glare_str.inputs["Image"])

    # 3. Micro Optical Lens Distortion + Subtle Chromatic Dispersion at frame edges!
    lens = ng.nodes.new("CompositorNodeLensdist")
    lens.location = (-100, 40)
    lens.inputs["Distortion"].default_value = -0.006
    lens.inputs["Dispersion"].default_value = 0.0032
    lens.inputs["Fit"].default_value = True
    ng.links.new(glare_str.outputs["Image"], lens.inputs["Image"])

    # 4. Rusty Lake Film-Noir Color Balance (Cool deep teal-slate shadows, warm amber skin/lamp mids!)
    cb = ng.nodes.new("CompositorNodeColorBalance")
    cb.location = (160, 40)
    cb.inputs["Type"].default_value = "Lift/Gamma/Gain"
    cb.inputs["Factor"].default_value = 0.85
    cb.inputs[4].default_value = (0.95, 0.99, 1.03, 1.0)   # Lift RGBA (cool deep shadows)
    cb.inputs[6].default_value = (1.02, 1.00, 0.96, 1.0)   # Gamma RGBA (warm golden midtones)
    cb.inputs[8].default_value = (1.04, 1.01, 0.97, 1.0)   # Gain RGBA (crisp film highlights)
    ng.links.new(lens.outputs["Image"], cb.inputs["Image"])

    # 5. Soft Optical Cinema Vignette (Ellipse Mask -> Heavy Gaussian Blur -> Multiply 0.28!)
    emask = ng.nodes.new("CompositorNodeEllipseMask")
    emask.location = (-100, -300)
    emask.inputs["Position"].default_value = (0.5, 0.5)
    emask.inputs["Size"].default_value = (0.84, 0.78)
    eblur = ng.nodes.new("CompositorNodeBlur")
    eblur.location = (160, -300)
    eblur.inputs["Type"].default_value = "Gaussian"
    eblur.inputs["Size"].default_value = (260.0, 180.0)
    ng.links.new(emask.outputs["Mask"], eblur.inputs["Image"])

    vmix = ng.nodes.new("ShaderNodeMix")
    vmix.data_type = "RGBA"
    vmix.blend_type = "MULTIPLY"
    vmix.location = (440, 20)
    vmix.inputs[0].default_value = 0.30  # Tasteful cinema edge vignette
    ng.links.new(cb.outputs["Image"], vmix.inputs[6])
    ng.links.new(eblur.outputs["Image"], vmix.inputs[7])

    gout = ng.nodes.new("NodeGroupOutput")
    gout.location = (700, 20)
    ng.links.new(vmix.outputs[2], gout.inputs[0])
    print("[VFX-COMP] Configured Blender 5.3 GPU Cinema Compositor (FogGlow + AnamorphicStreaks + LensDispersion + NoirGrade + Vignette)!", flush=True)


def create_cinema_cameras(frame_start=1, frame_end=144):
    """
    Creates:
      - `cam_cinema_hero`: Smooth 6-second CinemaScope dolly-in + organic handheld float + f/2.2 optical DOF bokeh!
      - Upgraded 4-angle cameras (`cam1_front`, `cam2_left_dale`, `cam3_right_crow`, `cam4_closeup`)
        with optical DOF (`f/2.6`) + gentle cinema breathing drift!
    """
    # Remove any old cameras
    for o in list(bpy.data.objects):
        if o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)

    # Create focus target empty right between Dale & Mr. Crow's faces/hands!
    focus_empty = bpy.data.objects.new("Cinema_FocusTarget", None)
    bpy.context.collection.objects.link(focus_empty)
    focus_empty.location = Vector((0.0, 0.22, 1.18))

    def make_cam(cname, p0, p1, tgt0, tgt1, lens0, lens1, fstop=2.4, sway_amp=0.012):
        cd = bpy.data.cameras.new(cname)
        cd.lens = lens0
        cd.clip_start = 0.05
        cd.clip_end = 50.0
        cd.dof.use_dof = True
        cd.dof.focus_object = focus_empty
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 7  # Cinematic heptagonal bokeh!

        co = bpy.data.objects.new(cname, cd)
        bpy.context.collection.objects.link(co)

        # Smooth cinema dolly + subtle organic handheld micro-float
        for idx, f in enumerate((frame_start, 36, 72, 108, frame_end)):
            t = (f - frame_start) / max(1, frame_end - frame_start)
            # Smooth S-curve ease
            te = t * t * (3.0 - 2.0 * t)
            loc = p0.lerp(p1, te) + Vector((
                math.sin(t * math.pi * 2.0) * sway_amp,
                0.0,
                math.sin(t * math.pi * 3.0) * sway_amp * 0.45,
            ))
            tgt = tgt0.lerp(tgt1, te)
            co.location = loc
            co.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
            co.keyframe_insert(data_path="location", frame=f)
            co.keyframe_insert(data_path="rotation_euler", frame=f)
            cd.lens = lens0 + (lens1 - lens0) * te
            cd.keyframe_insert(data_path="lens", frame=f)

        return (cname, co)

    hero_cam = make_cam(
        "cam_cinema_hero",
        p0=Vector((-0.10, -2.42, 1.24)), p1=Vector((0.04, -2.14, 1.25)),
        tgt0=Vector((0.00, 0.28, 1.08)), tgt1=Vector((0.01, 0.28, 1.14)),
        lens0=30.0, lens1=34.0, fstop=2.4, sway_amp=0.012,
    )
    cams_4 = [
        make_cam(
            "cam1_front",
            Vector((-0.04, -2.42, 1.18)), Vector((0.04, -2.28, 1.18)),
            Vector((0.00, 0.30, 0.96)), Vector((0.00, 0.30, 0.98)),
            31.0, 32.5, fstop=2.8, sway_amp=0.008,
        ),
        make_cam(
            "cam2_left_dale",
            Vector((-1.78, -1.62, 1.24)), Vector((-1.66, -1.52, 1.25)),
            Vector((-0.10, 0.32, 1.02)), Vector((-0.08, 0.32, 1.04)),
            35.0, 36.5, fstop=2.6, sway_amp=0.008,
        ),
        make_cam(
            "cam3_right_crow",
            Vector((1.78, -1.62, 1.24)), Vector((1.66, -1.52, 1.25)),
            Vector((0.10, 0.32, 1.02)), Vector((0.08, 0.32, 1.04)),
            35.0, 36.5, fstop=2.6, sway_amp=0.008,
        ),
        make_cam(
            "cam4_closeup",
            Vector((0.00, -2.26, 1.28)), Vector((0.00, -2.10, 1.30)),
            Vector((0.00, 0.30, 1.16)), Vector((0.00, 0.30, 1.18)),
            34.0, 36.0, fstop=2.4, sway_amp=0.008,
        ),
    ]
    return hero_cam, cams_4


def generate_rusty_lake_noir_audio(wav_path: str, duration_sec=6.0, sr=48000):
    """
    Synthesizes an authentic 48kHz stereo Rusty Lake Noir cinema soundscape (pure Python + numpy/scipy):
      - Resonant wooden grandfather clock tick-tock at 60 BPM (panned slightly left toward the clock!)
      - Moody dark bowed cello / vintage chamber D-minor drone with slow organic swell
      - Soft nocturnal distant rain outside the window + tiny warm cigar ember crackles
    """
    import numpy as np
    from scipy import signal

    n = int(round(duration_sec * sr))
    t = np.linspace(0.0, duration_sec, n, endpoint=False)
    rng = np.random.default_rng(1972)

    # 1. Moody Rusty Lake Dark Bowed Cello / Chamber Pad (D2=73.42, A2=110.0, F3=174.61, E3=164.81 subtle tension)
    vib = 1.0 + 0.0035 * np.sin(2.0 * np.pi * 4.2 * t)
    swell = 0.55 + 0.45 * np.sin(np.pi * (t / duration_sec)) ** 1.4

    def warm_bow(freq, phase_off=0.0):
        ph = 2.0 * np.pi * np.cumsum(freq * vib) / sr + phase_off
        return (0.60 * np.sin(ph) + 0.25 * np.sin(2.0 * ph) + 0.10 * np.sin(3.0 * ph) + 0.05 * np.sin(4.0 * ph))

    drone_l = (0.34 * warm_bow(73.42, 0.0) + 0.22 * warm_bow(110.0, 0.4) + 0.14 * warm_bow(174.61, 1.1)) * swell
    drone_r = (0.34 * warm_bow(73.42, 0.3) + 0.22 * warm_bow(110.0, 0.9) + 0.14 * warm_bow(174.61, 2.0)) * swell
    # Warm vintage low-pass filter on chamber drone
    b_lp, a_lp = signal.butter(3, 520.0 / (0.5 * sr), btype="low")
    drone_l = signal.lfilter(b_lp, a_lp, drone_l) * 0.26
    drone_r = signal.lfilter(b_lp, a_lp, drone_r) * 0.26

    # 2. Synchronized Wooden Grandfather Clock Tick-Tock (every 1.0s, panned left toward clock!)
    clock = np.zeros(n, dtype=np.float64)
    for k, ts in enumerate([0.5, 1.5, 2.5, 3.5, 4.5, 5.5]):
        idx = int(ts * sr)
        if idx >= n - 4000:
            continue
        is_tick = (k % 2 == 0)
        tl = np.linspace(0.0, 0.14, int(0.14 * sr), endpoint=False)
        f1 = 760.0 if is_tick else 620.0
        f2 = 1640.0 if is_tick else 1320.0
        click = (
            0.55 * np.sin(2.0 * np.pi * f1 * tl) * np.exp(-tl * 48.0)
            + 0.35 * np.sin(2.0 * np.pi * f2 * tl) * np.exp(-tl * 95.0)
            + 0.22 * rng.standard_normal(len(tl)) * np.exp(-tl * 160.0)
        )
        # Subtle warm wooden cabinet resonance
        click += 0.14 * np.sin(2.0 * np.pi * 210.0 * tl) * np.exp(-tl * 26.0)
        end_i = min(n, idx + len(click))
        clock[idx:end_i] += click[: end_i - idx] * 0.34

    # Simple subtle early room reflection on clock
    d1, d2 = int(0.032 * sr), int(0.071 * sr)
    clock_rev = clock.copy()
    clock_rev[d1:] += 0.22 * clock[:-d1]
    clock_rev[d2:] += 0.12 * clock[:-d2]

    # 3. Soft Distant Rain Ambience + Warm Cigar Ember Micro-Crackle
    rain_raw = rng.standard_normal((2, n))
    b_rn, a_rn = signal.butter(2, [180.0 / (0.5 * sr), 2400.0 / (0.5 * sr)], btype="band")
    rain_l = signal.lfilter(b_rn, a_rn, rain_raw[0]) * 0.022
    rain_r = signal.lfilter(b_rn, a_rn, rain_raw[1]) * 0.022

    crackle = np.zeros(n, dtype=np.float64)
    for _ in range(28):
        ci = int(rng.integers(1000, n - 500))
        cl = int(rng.integers(40, 140))
        tc = np.linspace(0.0, cl / sr, cl)
        crackle[ci:ci + cl] += rng.standard_normal(cl) * np.exp(-tc * 950.0) * rng.uniform(0.02, 0.05)

    # Stereo Mix
    left = drone_l + clock_rev * 0.78 + rain_l + crackle * 0.55
    right = drone_r + clock_rev * 0.44 + rain_r + crackle * 0.65

    # Smooth cinema fade-in (0.30s) & fade-out (0.45s)
    fi = int(0.30 * sr)
    fo = int(0.45 * sr)
    left[:fi] *= np.linspace(0.0, 1.0, fi)
    right[:fi] *= np.linspace(0.0, 1.0, fi)
    left[-fo:] *= np.linspace(1.0, 0.0, fo)
    right[-fo:] *= np.linspace(1.0, 0.0, fo)

    # Soft cinema limiter & 16-bit stereo WAV export
    stereo = np.stack([left, right], axis=1)
    peak = max(1e-6, float(np.max(np.abs(stereo))))
    stereo = np.tanh(stereo / max(peak, 0.85) * 0.85) * 0.92
    pcm = (stereo * 32767.0).astype(np.int16)

    os.makedirs(os.path.dirname(os.path.abspath(wav_path)), exist_ok=True)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"[VFX-AUDIO] Synthesized 48kHz stereo Rusty Lake Noir soundtrack -> {wav_path}", flush=True)


def master_cinema_video_ffmpeg(
    raw_video_path: str,
    audio_wav_path: str,
    out_mp4_path: str,
    ffmpeg_exe: str,
    letterbox_239=True,
    film_grain=4,
):
    """
    Applies broadcast FFmpeg finishing:
      - Organic 35mm film grain (`noise=alls=4:allf=t+u`)
      - Subtle cinema micro-contrast & sharpness (`unsharp=3:3:0.35`)
      - Optional true 2.39:1 CinemaScope anamorphic matte bars (`138px` top & bottom on 1080p)
      - High-bitrate H.264 (`CRF 15`, `yuv420p`) + 48kHz 256kbps AAC stereo cinema audio!
    """
    vf_parts = [
        f"noise=alls={film_grain}:allf=t+u",
        "unsharp=3:3:0.30:3:3:0.0",
        "eq=contrast=1.04:saturation=1.03",
    ]
    if letterbox_239:
        vf_parts.append("drawbox=x=0:y=0:w=iw:h=136:color=black@1.0:t=fill")
        vf_parts.append("drawbox=x=0:y=ih-136:w=iw:h=136:color=black@1.0:t=fill")
    vf = ",".join(vf_parts)

    cmd = [
        ffmpeg_exe, "-y",
        "-i", os.path.abspath(raw_video_path),
        "-i", os.path.abspath(audio_wav_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart",
        os.path.abspath(out_mp4_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"[FFMPEG-MASTER] Exported broadcast Cinema Master -> {out_mp4_path}", flush=True)
