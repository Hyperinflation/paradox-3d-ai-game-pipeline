"""
Stages the high-resolution Nano (image-generator) Dale Vandermeer references
into assets_source/concepts/ and runs TRELLIS.2 INT8 via silent local ComfyUI
(127.0.0.1:8188) to generate 3 ultra-clean 3D GLBs:
  1. dale_vandermeer_bust  (from Nano AAA full bust)
  2. dale_part_face        (from Nano AAA bare bald/clean-shaven head)
  3. dale_part_suit        (headless camel-ochre suit + shirt + tie extracted cleanly from Nano full bust)
"""

import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from run_asset_pipeline import CONFIG_PATH, MANIFEST_PATH, load_json, resolve_project_path, run_comfyui_trellis2

BRAIN_DIR = Path(r"C:\Users\halit\.gemini\antigravity\brain\db12eae7-c35c-4db7-a1b8-79564928d734")
NANO_DALE_BUST = BRAIN_DIR / "dale_vandermeer_hq_bust_1796501235956.jpg"
NANO_DALE_FACE = BRAIN_DIR / "dale_part_face_1796501349583.jpg"

CONCEPTS_DIR = resolve_project_path("assets_source/concepts")
RAW_DIR = resolve_project_path("assets_source/raw_glb")


def stage_dale_refs():
    CONCEPTS_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Full Nano Dale Bust (exact 1024x1024 PNG)
    bust_im = Image.open(NANO_DALE_BUST).convert("RGB")
    bust_png = CONCEPTS_DIR / "dale_vandermeer_bust_nano.png"
    bust_im.save(bust_png, "PNG")

    # 2. Isolated Nano Bare Face/Head (exact 1024x1024 PNG)
    face_im = Image.open(NANO_DALE_FACE).convert("RGB")
    face_png = CONCEPTS_DIR / "dale_part_face_nano.png"
    face_im.save(face_png, "PNG")

    # 3. Cleanly extracted Headless Suit + Shirt + Black Tie from the Nano Master Bust
    w, h = bust_im.size
    # Sample exact background color from top-left corner of Nano bust
    bg = bust_im.getpixel((16, 16))
    suit_im = bust_im.copy()
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    # Paint over head & neck down to the tie knot so zero skin shows above the collar
    head_erase_poly = [
        (0, 0),
        (w, 0),
        (w, int(h * 0.425)),
        (int(w * 0.65), int(h * 0.425)),
        (int(w * 0.580), int(h * 0.440)),
        (int(w * 0.562), int(h * 0.485)),
        (int(w * 0.500), int(h * 0.506)),
        (int(w * 0.438), int(h * 0.485)),
        (int(w * 0.420), int(h * 0.440)),
        (int(w * 0.35), int(h * 0.425)),
        (0, int(h * 0.425)),
    ]
    draw.polygon(head_erase_poly, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=1.0))
    bg_layer = Image.new("RGB", (w, h), bg)
    suit_im.paste(bg_layer, (0, 0), mask)
    # Center the headless suit nicely in the 1024x1024 square for maximum TRELLIS.2 resolution
    suit_crop = suit_im.crop((int(w * 0.08), int(h * 0.42), int(w * 0.92), int(h * 0.92)))
    cw, ch = suit_crop.size
    scale = (1024 * 0.84) / max(cw, ch)
    nw, nh = int(round(cw * scale)), int(round(ch * scale))
    suit_resized = suit_crop.resize((nw, nh), Image.Resampling.LANCZOS)
    suit_canvas = Image.new("RGB", (1024, 1024), bg)
    suit_canvas.paste(suit_resized, ((1024 - nw) // 2, (1024 - nh) // 2))
    suit_png = CONCEPTS_DIR / "dale_part_suit_nano.png"
    suit_canvas.save(suit_png, "PNG")

    print(f"[STAGED] {bust_png.name}, {face_png.name}, {suit_png.name}")
    return [
        ("dale_vandermeer_bust", bust_png, 501),
        ("dale_part_face", face_png, 507),
        ("dale_part_suit", suit_png, 513),
    ]


def wait_for_comfyui(base_url: str, timeout_s: int = 180):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    t0 = time.time()
    while True:
        try:
            with opener.open(f"{base_url}/system_stats", timeout=3) as r:
                if r.status == 200:
                    print(f"[COMFYUI] Ready at {base_url} in {time.time() - t0:.1f}s")
                    return
        except Exception:
            pass
        if time.time() - t0 > timeout_s:
            raise RuntimeError(f"ComfyUI did not respond at {base_url} within {timeout_s}s")
        time.sleep(2.5)


def main():
    stage_only = "--stage-only" in sys.argv
    jobs = stage_dale_refs()
    if stage_only:
        return

    config = load_json(CONFIG_PATH)
    manifest = load_json(MANIFEST_PATH)
    prof = manifest["profiles"]["trellis_hero"]
    base_url = config["comfyui_url"].rstrip("/")
    wait_for_comfyui(base_url)

    for idx, (aid, concept_png, seed) in enumerate(jobs, start=1):
        out_raw = RAW_DIR / f"{aid}_nano_raw.glb"
        asset_stub = {"id": aid, "profile": "trellis_hero"}
        print(f"\n=== [{idx}/{len(jobs)}] TRELLIS.2 INT8 SCULPTING: {aid} (seed={seed}) ===")
        t0 = time.time()
        run_comfyui_trellis2(config, asset_stub, prof, concept_png, out_raw, seed=seed)
        print(f"[DONE] {aid} -> {out_raw} ({out_raw.stat().st_size / (1024*1024):.2f} MB in {time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
