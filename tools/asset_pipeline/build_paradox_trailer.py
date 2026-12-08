"""
Cube Escape: Paradox 3D — Full-Room Cinematic 15-Second Trailer Builder & Renderer
----------------------------------------------------------------------------------
Assembles our complete 44-asset Paradox Detective Room inside Blender 5.3,
animates practical scene props (swinging grandfather clock pendulum, creaking glass door,
flickering CRT TV glow, warm banker lamp), saves 4 high-res 1080p keyframes ready for
Wan 2.2 / FramePack AI video-to-video, renders a 4-shot cinematic 24 FPS Cycles OPTIX
video with Depth of Field, and composites the Title Card + haunting soundtrack WAV
into the final deliverable: renders/trailer/paradox_3d_trailer.mp4!
"""

import json
import math
import os
import sys
import bpy
from mathutils import Vector

PIPELINE_DIR = os.path.dirname(os.path.abspath(__file__))
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

from studio_render_utils import load_pipeline_config, configure_cycles_optix_agx

ROOT_DIR = os.path.dirname(os.path.dirname(PIPELINE_DIR))
MODELS_DIR = os.path.join(ROOT_DIR, "godot_project", "assets", "models")
TRAILER_DIR = os.path.join(ROOT_DIR, "renders", "trailer")
KEYFRAMES_DIR = os.path.join(TRAILER_DIR, "keyframes")
CONFIG_PATH = os.path.join(PIPELINE_DIR, "pipeline_config.json")


def import_glb_placed(name, rel_glb, loc=(0, 0, 0), rot_deg=(0, 0, 0), scale=1.0):
    path = os.path.join(MODELS_DIR, rel_glb)
    if not os.path.exists(path):
        print(f"[TRAILER WARN] Missing GLB: {path}")
        return None

    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new_objs = [o for o in bpy.context.scene.objects if o not in before]
    top_objs = [o for o in new_objs if o.parent is None]

    holder = bpy.data.objects.new(f"Place_{name}", None)
    bpy.context.scene.collection.objects.link(holder)
    for o in top_objs:
        o.parent = holder

    holder.location = Vector(loc)
    holder.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    holder.scale = (scale, scale, scale)
    return holder, new_objs


def find_child_by_substr(objs, substr):
    for o in objs:
        if substr.lower() in o.name.lower():
            return o
    return None


def assemble_paradox_room():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(KEYFRAMES_DIR, exist_ok=True)

    # 1. ROOM SHELL & CEILING LAMP
    import_glb_placed("RoomShell", "paradox_room_shell.glb", (0, 0, 0), (0, 0, 0))
    import_glb_placed("CeilingLamp", "ceiling_lamp.glb", (0, 0, 2.55), (0, 0, 0))

    # 2. NORTH WALL (Y = +2.45, facing -Y)
    import_glb_placed("ExitDoor", "exit_door.glb", (0.0, 2.43, 0.0), (0, 0, 0))
    import_glb_placed("LightSwitch", "light_switch.glb", (-0.72, 2.47, 1.32), (0, 0, 0))
    import_glb_placed("CoatRack", "coat_rack.glb", (-1.75, 1.92, 0.0), (0, 0, 28))
    import_glb_placed("PhotoFrame", "photo_frame_puzzle.glb", (1.30, 2.46, 1.62), (0, 0, 0))
    import_glb_placed("SideTableNorth", "side_table_north.glb", (1.30, 2.12, 0.0), (0, 0, 0))

    # Modular Jars + Separate Specimens sitting on North Side Table (Z = 0.68m)
    import_glb_placed("JarTall", "jar_tall.glb", (1.16, 2.10, 0.68), (0, 0, 12))
    import_glb_placed("SpecimenBrain", "specimen_brain.glb", (1.16, 2.10, 0.72), (0, 0, -25), scale=0.82)
    import_glb_placed("JarMedium", "jar_medium.glb", (1.32, 2.06, 0.68), (0, 0, -15))
    import_glb_placed("SpecimenEyeball", "specimen_eyeball.glb", (1.32, 2.06, 0.72), (0, 0, 10), scale=0.95)
    import_glb_placed("JarSmall", "jar_small.glb", (1.45, 2.14, 0.68), (0, 0, 20))
    import_glb_placed("SpecimenCube", "specimen_mini_cube.glb", (1.45, 2.14, 0.70), (0, 0, 35), scale=0.85)

    # 3. EAST WALL (X = +2.45, facing -X -> rot_z = -90 so -Y fronts face -X into the room!)
    import_glb_placed("Desk", "detective_desk.glb", (1.92, -0.10, 0.0), (0, 0, -90))
    import_glb_placed("DeskChair", "desk_chair.glb", (1.05, -0.12, 0.0), (0, 0, 75))
    import_glb_placed("WallMirror", "wall_mirror_frame.glb", (2.46, -0.10, 1.68), (0, 0, -90))
    # Desk hero props (Z = 0.78m, facing -X into the room!)
    import_glb_placed("Typewriter", "typewriter_body.glb", (1.90, -0.10, 0.78), (0, 0, -84))
    import_glb_placed("DeskLamp", "desk_lamp.glb", (2.06, 0.42, 0.78), (0, 0, -52))
    import_glb_placed("Dossier", "desk_dossier_notes.glb", (1.76, 0.30, 0.78), (0, 0, -98))
    import_glb_placed("PhoneBody", "rotary_telephone_body.glb", (2.04, -0.58, 0.78), (0, 0, -106))
    import_glb_placed("PhoneHandset", "rotary_telephone_handset.glb", (2.04, -0.58, 0.90), (0, 0, -106))
    import_glb_placed("KeyBrass", "key_small_brass.glb", (1.68, -0.44, 0.788), (0, 0, 35), scale=0.22)
    import_glb_placed("Matchbox", "matchbox_rusty_lake.glb", (1.70, 0.06, 0.78), (0, 0, -62))
    import_glb_placed("CigarAshtray", "cigar_and_ashtray.glb", (1.76, -0.30, 0.78), (0, 0, -125))
    import_glb_placed("PencilNote", "pencil_and_clue_note.glb", (1.70, -0.16, 0.78), (0, 0, -90))

    # 4. SOUTH WALL (Y = -2.45, facing +Y -> rot_z = 180)
    import_glb_placed("Armchair", "armchair_body.glb", (-0.98, -1.72, 0.0), (0, 0, 148))
    import_glb_placed("TVStand", "tv_stand_cabinet.glb", (0.48, -2.10, 0.0), (0, 0, 180))
    import_glb_placed("VintageTV", "vintage_tv.glb", (0.48, -2.10, 0.62), (0, 0, 180))
    import_glb_placed("AudioTape", "audio_tape_paradox.glb", (0.14, -1.96, 0.65), (0, 0, 160))
    import_glb_placed("FilingCabinet", "filing_cabinet.glb", (1.75, -2.02, 0.0), (0, 0, 180))
    import_glb_placed("LakePainting", "lake_painting_hinged.glb", (-0.98, -2.45, 1.72), (0, 0, 180))

    # 5. WEST WALL (X = -2.45, facing +X -> rot_z = +90 so -Y fronts face +X into the room!)
    clock_res = import_glb_placed("GrandfatherClock", "grandfather_clock.glb", (-2.16, 1.15, 0.0), (0, 0, 90))
    import_glb_placed("Bookcase", "wooden_bookcase.glb", (-2.22, -0.78, 0.0), (0, 0, 90))
    import_glb_placed("AntiqueGlobe", "antique_globe.glb", (-2.14, -0.68, 1.32), (0, 0, 110), scale=0.82)
    import_glb_placed("SlideProjector", "slide_projector.glb", (-2.12, -1.12, 1.32), (0, 0, 98), scale=0.85)
    import_glb_placed("Window", "curtained_window.glb", (-2.44, 0.20, 1.68), (0, 0, 90))

    # Center Parlor Showcase Pedestal for Memory Cubes + Eyeball Jar Close-up!
    import_glb_placed("CenterTable", "side_table_north.glb", (-0.20, -0.65, 0.0), (0, 0, 18), scale=0.72)
    import_glb_placed("MemoryCubes", "memory_cubes.glb", (-0.20, -0.65, 0.49), (0, 0, 22), scale=1.05)
    import_glb_placed("HeroJarEye", "jar_medium.glb", (-0.42, -0.74, 0.49), (0, 0, 10), scale=0.95)
    import_glb_placed("HeroEyeInside", "specimen_eyeball.glb", (-0.42, -0.74, 0.53), (0, 0, 145), scale=0.90)

    # 6. THE 3 ICONIC CHARACTERS (upgraded 23-bone rigged Mr. Crow & Detective Dale!)
    # Mr. Crow standing beside armchair & glowing memory cubes, facing +Y/+X toward center camera!
    crow_res = import_glb_placed("MrCrow", "mr_crow_figure.glb", (-0.92, -0.92, 0.0), (0, 0, 145))
    # Detective Dale standing near center-right, facing camera & glancing toward Doorway Soul!
    dale_res = import_glb_placed("Dale", "dale_vandermeer_full.glb", (0.48, 0.45, 0.0), (0, 0, -25))
    # Corrupted Soul looming in the dark doorway shadow facing -Y into the room!
    soul_res = import_glb_placed("CorruptedSoul", "corrupted_soul.glb", (-0.08, 1.68, 0.0), (0, 0, 0))

    def pose_rigged_character(res, head_yaw_deg=0.0, jaw_deg=0.0, right_gesture=False):
        if not res:
            return
        for o in res[1]:
            if o.animation_data:
                o.animation_data_clear()
        arms = [o for o in res[1] if o.type == "ARMATURE"]
        if not arms:
            return
        pb = arms[0].pose.bones
        for b in pb:
            b.rotation_mode = "XYZ"
        if "UpperArm_L" in pb:
            pb["UpperArm_L"].rotation_euler = (0.0, 0.0, math.radians(28.0))
        if "ForeArm_L" in pb:
            pb["ForeArm_L"].rotation_euler = (math.radians(-14.0), 0.0, 0.0)
        if "UpperArm_R" in pb:
            pb["UpperArm_R"].rotation_euler = (
                math.radians(-22.0 if right_gesture else 0.0),
                0.0,
                math.radians(-22.0 if right_gesture else -28.0),
            )
        if "ForeArm_R" in pb:
            pb["ForeArm_R"].rotation_euler = (math.radians(-42.0 if right_gesture else -14.0), 0.0, 0.0)
        if "Head" in pb:
            pb["Head"].rotation_euler = (math.radians(2.0), 0.0, math.radians(head_yaw_deg))
        if "Jaw" in pb and abs(jaw_deg) > 1e-3:
            pb["Jaw"].rotation_euler = (math.radians(jaw_deg), 0.0, 0.0)

    pose_rigged_character(crow_res, head_yaw_deg=12.0, jaw_deg=8.0, right_gesture=False)
    pose_rigged_character(dale_res, head_yaw_deg=-18.0, jaw_deg=0.0, right_gesture=True)
    if soul_res:
        for o in soul_res[1]:
            if o.animation_data:
                o.animation_data_clear()

    # ANIMATE GRANDFATHER CLOCK PENDULUM (continuous gentle swing) + CREAKING DOOR (Shot 2)!
    if clock_res:
        _, c_objs = clock_res
        pend = find_child_by_substr(c_objs, "Clock_Pendulum_Pivot")
        door = find_child_by_substr(c_objs, "Clock_Door_Pivot")
        if pend:
            for f in range(1, 312, 12):
                angle = math.radians(10.0) * (1.0 if ((f // 12) % 2 == 0) else -1.0)
                pend.rotation_euler = (0.0, angle, 0.0)
                pend.keyframe_insert(data_path="rotation_euler", frame=f)
        if door:
            door.rotation_euler = (0.0, 0.0, 0.0)
            door.keyframe_insert(data_path="rotation_euler", frame=85)
            door.rotation_euler = (0.0, 0.0, math.radians(-42.0))
            door.keyframe_insert(data_path="rotation_euler", frame=168)

    # Subtle menacing turn on Mr. Crow during Shot 3 (facing into the room toward camera!)
    if crow_res:
        ch = crow_res[0]
        ch.rotation_euler = (0.0, 0.0, math.radians(132.0))
        ch.keyframe_insert(data_path="rotation_euler", frame=169)
        ch.rotation_euler = (0.0, 0.0, math.radians(158.0))
        ch.keyframe_insert(data_path="rotation_euler", frame=252)

    # 7. DRAMATIC RUSTY LAKE CINEMATIC LIGHTING!
    scene = bpy.context.scene
    world = bpy.data.worlds.new("ParadoxTrailerWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.018, 0.015, 1.0)
        bg.inputs["Strength"].default_value = 0.20

    def add_light(name, ltype, loc, color, energy, size=0.4, rot_deg=(0, 0, 0), spot_deg=55.0):
        ld = bpy.data.lights.new(name, ltype)
        ld.color = color
        ld.energy = energy
        if ltype == "POINT":
            ld.shadow_soft_size = size
        elif ltype == "AREA":
            ld.size = size
        elif ltype == "SPOT":
            ld.spot_size = math.radians(spot_deg)
            ld.spot_blend = 0.45
            ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    # Warm overhead ceiling bulb (dim brooding detective mood)
    add_light("CeilingWarm", "POINT", (0.0, 0.0, 2.48), (1.0, 0.78, 0.50), 75.0, size=0.28)
    # Rich amber-emerald banker desk lamp pool illuminating typewriter & dossier
    add_light("DeskBankerPool", "POINT", (1.92, 0.35, 1.04), (1.0, 0.84, 0.46), 42.0, size=0.14)
    # Cold ghostly moonlit beam through West window onto Grandfather Clock & floor
    add_light("MoonlightBeam", "SPOT", (-2.15, 0.22, 1.95), (0.48, 0.68, 0.84), 220.0, size=0.35, rot_deg=(12, 72, 22), spot_deg=62.0)
    # Cold eerie flickering CRT TV glow onto armchair & Mr. Crow!
    tv_l = add_light("TVGlow", "AREA", (0.48, -1.82, 0.88), (0.45, 0.82, 0.70), 28.0, size=0.38, rot_deg=(-90, 0, 0))
    for f in range(1, 305, 8):
        tv_l.data.energy = 24.0 + (14.0 if (f % 24 == 1) else 0.0)
        tv_l.data.keyframe_insert(data_path="energy", frame=f)
    # Subtle warm highlight on White Memory Cube & Mr. Crow's face
    add_light("CubeGlow", "POINT", (-0.12, -0.60, 0.66), (0.95, 0.94, 0.84), 16.0, size=0.12)
    # Eerie teal backlight behind Corrupted Soul at exit door!
    add_light("DoorwayRim", "SPOT", (-0.08, 2.15, 2.30), (0.42, 0.66, 0.64), 140.0, size=0.25, rot_deg=(-35, 0, 0), spot_deg=50.0)

    # 8. CINEMATIC 4-SHOT CAMERA WITH TRACK-TO TARGET + DEPTH OF FIELD!
    cam_target = bpy.data.objects.new("TrailerCamTarget", None)
    scene.collection.objects.link(cam_target)

    cam_data = bpy.data.cameras.new("TrailerCamera")
    cam_data.lens = 35.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = cam_target
    cam_data.dof.aperture_fstop = 2.8
    cam_obj = bpy.data.objects.new("TrailerCamera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    tr = cam_obj.constraints.new("TRACK_TO")
    tr.target = cam_target
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"

    # Keyframe 4 crisp cinematic shots (Frames 1-300; instant cuts between shots via constant keyframes!)
    shots = [
        # Shot 1: Slow detective dolly-in over typewriter keys, banker lamp, dossier & phone
        (1,   84,  (0.35, -0.62, 1.42), (1.08, -0.25, 1.15), (1.92, 0.05, 0.90),  (1.90, -0.04, 0.88), 34.0),
        # Shot 2: Low-angle push-in & tilt-up onto Grandfather Clock (04:25) & creaking glass door!
        (85,  168, (-0.35, 0.55, 0.98), (-0.95, 0.98, 1.58), (-2.12, 1.15, 1.05), (-2.12, 1.15, 1.72), 35.0),
        # Shot 3: Surreal glide past glowing Memory Cubes & Eyeball Jar rising onto Mr. Crow's face!
        (169, 252, (0.52, 0.05, 0.88),  (0.08, 0.05, 1.52),  (-0.28, -0.68, 0.62), (-0.90, -0.90, 1.56), 36.0),
        # Shot 4: Dramatic push framing Detective Dale (camel-ochre suit) + Looming Corrupted Soul by Exit Door!
        (253, 300, (-0.20, -0.82, 1.45), (-0.08, -0.15, 1.50), (0.20, 0.95, 1.42), (0.12, 1.35, 1.48), 32.0),
    ]

    for s_f, e_f, cs, ce, ts, te, lens in shots:
        cam_obj.location = Vector(cs)
        cam_obj.keyframe_insert(data_path="location", frame=s_f)
        cam_obj.location = Vector(ce)
        cam_obj.keyframe_insert(data_path="location", frame=e_f)

        cam_target.location = Vector(ts)
        cam_target.keyframe_insert(data_path="location", frame=s_f)
        cam_target.location = Vector(te)
        cam_target.keyframe_insert(data_path="location", frame=e_f)

        cam_data.lens = lens
        cam_data.keyframe_insert(data_path="lens", frame=s_f)
        cam_data.keyframe_insert(data_path="lens", frame=e_f)

    # Save editable full-room .blend file!
    blend_path = os.path.join(TRAILER_DIR, "paradox_trailer_scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[TRAILER] Saved full 3D Paradox room scene: {blend_path}")
    return shots


def render_keyframes_and_trailer():
    config = load_pipeline_config(CONFIG_PATH)
    # Fast high-craft trailer settings: Cycles OPTIX GPU + Denoiser, 20 samples, 1280x720 @ 24fps
    config["render_settings"]["samples"] = 14
    config["render_settings"]["adaptive_threshold"] = 0.055
    configure_cycles_optix_agx(config)

    scene = bpy.context.scene
    scene.view_settings.exposure = 0.35

    # 1. Save 4 clean 1920x1080 hero keyframes (ready for Wan 2.2 / FramePack AI enhancement!)
    key_frames = [
        (45,  "shot_01_desk.png"),
        (145, "shot_02_clock.png"),
        (235, "shot_03_mr_crow.png"),
        (288, "shot_04_dale_soul.png"),
    ]
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    for fnum, fname in key_frames:
        scene.frame_set(fnum)
        scene.render.filepath = os.path.join(KEYFRAMES_DIR, fname)
        bpy.ops.render.render(write_still=True)

    if "--keyframes-only" in sys.argv:
        print("[TRAILER] Rendered updated 1080p keyframes only (--keyframes-only).")
        return

    # 2. Render 300-frame 3D animation (12.5s @ 24 FPS) into raw H.264 clip
    raw_video = os.path.join(TRAILER_DIR, "paradox_3d_shots_raw.mp4")
    scene.frame_start = 1
    scene.frame_end = 300
    scene.render.fps = 24
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.filepath = raw_video
    bpy.ops.render.render(animation=True)

    # 3. Final Master Edit via Blender Video Sequencer (VSE):
    #    3D Shots (1..300) + Crossfade to Title Card (290..360) + Haunting Soundtrack WAV (1..360)!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vse_scene = bpy.context.scene
    vse_scene.frame_start = 1
    vse_scene.frame_end = 360
    vse_scene.render.fps = 24
    vse_scene.render.resolution_x = 1280
    vse_scene.render.resolution_y = 720
    vse_scene.render.use_sequencer = True
    vse_scene.sequence_editor_create()
    seq = vse_scene.sequence_editor
    strips = getattr(seq, "strips", getattr(seq, "sequences", None))

    # Add rendered 3D shots movie
    mov = strips.new_movie("Shots3D", raw_video, channel=1, frame_start=1)
    # Add Title Card image fading in over final 2.5 seconds (frames 292..360)
    title_png = os.path.join(TRAILER_DIR, "title_card.png")
    img_strip = strips.new_image("TitleCard", title_png, channel=2, frame_start=292)
    img_strip.frame_final_end = 361
    img_strip.blend_type = "ALPHA_OVER"
    img_strip.blend_alpha = 0.0
    img_strip.keyframe_insert(data_path="blend_alpha", frame=292)
    img_strip.blend_alpha = 1.0
    img_strip.keyframe_insert(data_path="blend_alpha", frame=314)
    img_strip.blend_alpha = 1.0
    img_strip.keyframe_insert(data_path="blend_alpha", frame=346)
    img_strip.blend_alpha = 0.0
    img_strip.keyframe_insert(data_path="blend_alpha", frame=360)

    # Add haunting Rusty Lake WAV soundtrack
    wav_path = os.path.join(TRAILER_DIR, "trailer_audio.wav")
    if os.path.exists(wav_path):
        strips.new_sound("Soundtrack", wav_path, channel=3, frame_start=1)

    final_mp4 = os.path.join(TRAILER_DIR, "paradox_3d_trailer.mp4")
    if hasattr(vse_scene.render.image_settings, "media_type"):
        vse_scene.render.image_settings.media_type = "VIDEO"
    vse_scene.render.image_settings.file_format = "FFMPEG"
    vse_scene.render.ffmpeg.format = "MPEG4"
    vse_scene.render.ffmpeg.codec = "H264"
    vse_scene.render.ffmpeg.constant_rate_factor = "HIGH"
    vse_scene.render.ffmpeg.audio_codec = "AAC"
    vse_scene.render.ffmpeg.audio_bitrate = 192
    vse_scene.render.filepath = final_mp4
    bpy.ops.render.render(animation=True)
    print(f"[TRAILER COMPLETE] Final master video: {final_mp4}")


if __name__ == "__main__":
    assemble_paradox_room()
    render_keyframes_and_trailer()
