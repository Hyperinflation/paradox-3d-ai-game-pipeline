"""
Stitches our 3 freshly generated local Wan 2.2 5B AI video clips
(wan_shot_01_desk.mp4, wan_shot_02_clock.mp4, wan_shot_03_mr_crow.mp4)
+ Title Card (title_card.png) + Haunting D-Minor Soundtrack (trailer_audio.wav)
into renders/trailer/paradox_wan22_ai_trailer.mp4 using Blender 5.3 VSE!
"""

import os
import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TRAILER_DIR = os.path.join(ROOT, "renders", "trailer")
WAN_DIR = os.path.join(TRAILER_DIR, "wan22_clips")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.use_sequencer = True
    scene.sequence_editor_create()
    seq = scene.sequence_editor
    strips = getattr(seq, "strips", getattr(seq, "sequences", None))

    clips = [
        ("Wan01_Desk",  os.path.join(WAN_DIR, "wan_shot_01_desk.mp4")),
        ("Wan02_Clock", os.path.join(WAN_DIR, "wan_shot_02_clock.mp4")),
        ("Wan03_Crow",  os.path.join(WAN_DIR, "wan_shot_03_mr_crow.mp4")),
    ]

    cur_frame = 1
    for name, path in clips:
        if not os.path.exists(path):
            raise FileNotFoundError(f"Missing Wan 2.2 clip: {path}")
        st = strips.new_movie(name, path, channel=1, frame_start=cur_frame)
        # Scale 832x480 smoothly to fill 1280x720 canvas cleanly!
        st.transform.scale_x = 1280.0 / 832.0
        st.transform.scale_y = 720.0 / 480.0
        cur_frame += int(st.frame_final_duration)

    # Fade in Title Card over final 3 seconds (72 frames)
    title_png = os.path.join(TRAILER_DIR, "title_card.png")
    t_start = max(1, cur_frame - 12)
    t_end = t_start + 72
    if os.path.exists(title_png):
        img = strips.new_image("TitleCard", title_png, channel=2, frame_start=t_start)
        img.frame_final_end = t_end + 1
        img.blend_type = "ALPHA_OVER"
        img.blend_alpha = 0.0
        img.keyframe_insert(data_path="blend_alpha", frame=t_start)
        img.blend_alpha = 1.0
        img.keyframe_insert(data_path="blend_alpha", frame=t_start + 18)
        img.blend_alpha = 1.0
        img.keyframe_insert(data_path="blend_alpha", frame=t_end - 14)
        img.blend_alpha = 0.0
        img.keyframe_insert(data_path="blend_alpha", frame=t_end)

    wav = os.path.join(TRAILER_DIR, "trailer_audio.wav")
    if os.path.exists(wav):
        snd = strips.new_sound("Soundtrack", wav, channel=3, frame_start=1)
        snd.frame_final_end = t_end + 1

    scene.frame_start = 1
    scene.frame_end = t_end
    out_mp4 = os.path.join(TRAILER_DIR, "paradox_wan22_ai_trailer.mp4")
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.audio_codec = "AAC"
    scene.render.ffmpeg.audio_bitrate = 192
    scene.render.filepath = out_mp4
    bpy.ops.render.render(animation=True)
    print(f"[WAN2.2 TRAILER READY] {out_mp4} ({os.path.getsize(out_mp4)/1e6:.2f} MB, {t_end} frames @ 24fps)")


if __name__ == "__main__":
    main()
