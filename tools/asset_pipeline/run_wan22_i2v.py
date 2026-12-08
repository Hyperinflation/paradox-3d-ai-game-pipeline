"""
Headless ComfyUI Wan 2.2 5B Image-to-Video (Higgsfield-Style Camera Motion) Runner
----------------------------------------------------------------------------------
Uses ComfyUI 0.47.0 native `comfy-core` nodes (ZERO third-party custom nodes needed!):
  UNETLoader (wan2.2_ti2v_5B_fp16, fp8_e4m3fn for 8GB VRAM) -> ModelSamplingSD3(shift=8)
  CLIPLoader (umt5_xxl_fp8_e4m3fn_scaled, wan)
  VAELoader (wan2.2_vae)
  LoadImage -> Wan22ImageToVideoLatent (832x480, 73 frames = 3s @ 24fps)
  KSampler (20 steps, cfg=5.0, uni_pc / simple) -> VAEDecode -> CreateVideo -> SaveVideo

Takes our Paradox 3D hero keyframes and turns them into living AI cinematic shots
with cigar smoke, flickering emerald lamp, swinging moonlight, and blinking Mr. Crow!
"""

import argparse
import json
import mimetypes
import os
import shutil
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
COMFY_URL = "http://127.0.0.1:8188"
COMFY_OUT = Path(r"C:\ComfyUI_Trellis\output")
ROOT_DIR = Path(__file__).resolve().parents[2]
TRAILER_DIR = ROOT_DIR / "renders" / "trailer"
KEYFRAMES_DIR = TRAILER_DIR / "keyframes"
WAN_OUT_DIR = TRAILER_DIR / "wan22_clips"

NEG_PROMPT = (
    "overexposed, bright neon colors, static frozen frame, blurry details, subtitles, text overlay, "
    "watermark, low quality, worst quality, JPEG artifacts, ugly, deformed, distorted objects, morphing glitches"
)

SHOT_CONFIGS = [
    {
        "id": "wan_shot_01_desk",
        "image": "shot_01_desk.png",
        "seed": 196601,
        "prompt": (
            "Cinematic slow smooth detective dolly-in camera push toward the antique black mechanical typewriter "
            "on the dark mahogany desk, warm emerald banker lamp light gently flickering, delicate wisps of blue-gray "
            "cigar smoke rising lazily from the ashtray, subtle dust motes floating in warm amber beam, "
            "dark surreal moody Rusty Lake 1960s psychological thriller film look, 35mm cinema lens, shallow depth of field."
        ),
    },
    {
        "id": "wan_shot_02_clock",
        "image": "shot_02_clock.png",
        "seed": 196602,
        "prompt": (
            "Dramatic slow moody camera zoom-in on the antique dark mahogany grandfather clock dial reading 04:25, "
            "clock hands twitching subtly, cold ghostly moonlight drifting through foggy window on the left, "
            "floating atmospheric dust particles, eerie suspenseful 1960s mystery cinema aesthetic, subtle film grain."
        ),
    },
    {
        "id": "wan_shot_03_mr_crow",
        "image": "shot_03_mr_crow.png",
        "seed": 196603,
        "prompt": (
            "Slow atmospheric cinematic push-in toward the tall surreal crow-headed gentleman wearing a vintage "
            "brown tweed suit, gray vest and white bow tie inside a dimly lit detective room, his pale crow eyes "
            "blinking slowly and head tilting slightly with eerie calm, subtle breathing motion, soft shifting candlelight "
            "shadows across the bookcase and painting behind him, dark psychological mystery cinema."
        ),
    },
]


def wait_for_comfy(timeout=150):
    t0 = time.time()
    while True:
        try:
            with LOCAL_OPENER.open(f"{COMFY_URL}/system_stats", timeout=3) as r:
                if r.status == 200:
                    print(f"[WAN2.2] ComfyUI API ready in {time.time() - t0:.1f}s!", flush=True)
                    return
        except Exception:
            pass
        if time.time() - t0 > timeout:
            raise RuntimeError("Timed out waiting for ComfyUI on 127.0.0.1:8188")
        time.sleep(2.5)


def upload_image(image_path: Path) -> str:
    boundary = f"----Wan22Boundary{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
    img_bytes = image_path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{image_path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + img_bytes + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'
        f"--{boundary}--\r\n"
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{COMFY_URL}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with LOCAL_OPENER.open(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))["name"]


def build_wan22_prompt(uploaded_img: str, prompt_text: str, prefix: str, seed: int, width=832, height=480, length=73, steps=20):
    return {
        "37": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "wan2.2_ti2v_5B_fp16.safetensors",
                "weight_dtype": "fp8_e4m3fn",
            },
        },
        "38": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                "type": "wan",
                "device": "default",
            },
        },
        "39": {
            "class_type": "VAELoader",
            "inputs": {
                "vae_name": "wan2.2_vae.safetensors",
            },
        },
        "48": {
            "class_type": "ModelSamplingSD3",
            "inputs": {
                "model": ["37", 0],
                "shift": 8.0,
            },
        },
        "56": {
            "class_type": "LoadImage",
            "inputs": {
                "image": uploaded_img,
            },
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "clip": ["38", 0],
                "text": prompt_text,
            },
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "clip": ["38", 0],
                "text": NEG_PROMPT,
            },
        },
        "55": {
            "class_type": "Wan22ImageToVideoLatent",
            "inputs": {
                "vae": ["39", 0],
                "start_image": ["56", 0],
                "width": width,
                "height": height,
                "length": length,
                "batch_size": 1,
            },
        },
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["48", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["55", 0],
                "seed": seed,
                "steps": steps,
                "cfg": 5.0,
                "sampler_name": "uni_pc",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["3", 0],
                "vae": ["39", 0],
            },
        },
        "57": {
            "class_type": "CreateVideo",
            "inputs": {
                "images": ["8", 0],
                "fps": 24.0,
            },
        },
        "58": {
            "class_type": "SaveVideo",
            "inputs": {
                "video": ["57", 0],
                "filename_prefix": f"video/{prefix}",
                "format": "mp4",
                "codec": "h264",
            },
        },
    }


def run_shot(shot: dict, width: int, height: int, length: int, steps: int):
    img_path = KEYFRAMES_DIR / shot["image"]
    if not img_path.exists():
        raise FileNotFoundError(f"Keyframe not found: {img_path}")

    print(f"\n[WAN2.2] Uploading {img_path.name} -> generating {shot['id']} ({width}x{height}, {length}f, {steps} steps)...", flush=True)
    uploaded = upload_image(img_path)
    graph = build_wan22_prompt(uploaded, shot["prompt"], shot["id"], shot["seed"], width, height, length, steps)

    before_ts = time.time()
    payload = json.dumps({"prompt": graph, "client_id": f"wan22_{uuid.uuid4().hex[:8]}"}).encode("utf-8")
    req = urllib.request.Request(
        f"{COMFY_URL}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with LOCAL_OPENER.open(req, timeout=30) as resp:
        prompt_id = json.loads(resp.read().decode("utf-8"))["prompt_id"]

    print(f"[WAN2.2] Queued prompt_id={prompt_id}. Waiting for Wan 2.2 5B generation...", flush=True)
    while True:
        time.sleep(3.0)
        with LOCAL_OPENER.open(f"{COMFY_URL}/history/{prompt_id}", timeout=20) as resp:
            hist = json.loads(resp.read().decode("utf-8"))
        if prompt_id in hist:
            item = hist[prompt_id]
            if item.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"Wan 2.2 failed: {json.dumps(item.get('status'), indent=2)}")
            break

    # Copy newest generated mp4 into renders/trailer/wan22_clips/
    WAN_OUT_DIR.mkdir(parents=True, exist_ok=True)
    cands = [p for p in COMFY_OUT.rglob(f"*{shot['id']}*.mp4") if p.stat().st_mtime >= before_ts - 5.0]
    if not cands:
        raise FileNotFoundError(f"No output MP4 found in {COMFY_OUT} for {shot['id']}")
    newest = max(cands, key=lambda p: p.stat().st_mtime)
    dest = WAN_OUT_DIR / f"{shot['id']}.mp4"
    shutil.copy2(newest, dest)
    print(f"[WAN2.2 OK] Saved AI clip: {dest} ({dest.stat().st_size / 1e6:.2f} MB) in {time.time() - before_ts:.1f}s", flush=True)
    return dest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--only", default="", help="Optional comma-separated shot IDs")
    p.add_argument("--width", type=int, default=832)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--length", type=int, default=73, help="Frames (must be 4k+1; 73 @ 24fps = 3.0s)")
    p.add_argument("--steps", type=int, default=20)
    args = p.parse_args()

    wait_for_comfy()
    only_set = set(args.only.split(",")) if args.only else None
    for shot in SHOT_CONFIGS:
        if only_set and shot["id"] not in only_set:
            continue
        run_shot(shot, args.width, args.height, args.length, args.steps)


if __name__ == "__main__":
    main()
