"""
Stages all 6 newly generated Nano (image-generator) high-res character & modular
part references into assets_source/concepts/ and runs local ComfyUI TRELLIS.2 INT8
sequentially (silently, no GUI) to produce raw GLBs in assets_source/raw_glb/:
  1. dale_full_apose       (Full-body A-pose Detective Dale for 21-bone + facial rig)
  2. mr_crow_part_head     (Ultra-detailed 3/4 Mr. Crow raven head with beak seam)
  3. mr_crow_part_suit     (Headless A-pose Mr. Crow Victorian suit + vest + white bow tie)
  4. mr_crow_full_apose    (Full-body A-pose Mr. Crow reference sculpt)
  5. dale_part_hair        (Isolated sculpted Dale hairpiece)
  6. dale_part_beard       (Isolated sculpted Dale beard & mustache with mouth opening)
"""

import sys
import time
import urllib.request
from pathlib import Path
from PIL import Image

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from run_asset_pipeline import CONFIG_PATH, MANIFEST_PATH, load_json, resolve_project_path, run_comfyui_trellis2

BRAIN_DIR = Path(r"C:\Users\halit\.gemini\antigravity\brain\db12eae7-c35c-4db7-a1b8-79564928d734")
CONCEPTS_DIR = resolve_project_path("assets_source/concepts")
RAW_DIR = resolve_project_path("assets_source/raw_glb")

JOBS = [
    ("dale_full_apose",    BRAIN_DIR / "dale_full_apose_1796583371729.jpg",     601),
    ("mr_crow_part_head",  BRAIN_DIR / "mr_crow_part_head_1796583478372.jpg",   607),
    ("mr_crow_part_suit",  BRAIN_DIR / "mr_crow_part_suit_1796583360285.jpg",   613),
    ("mr_crow_full_apose", BRAIN_DIR / "mr_crow_full_apose_v2_1796583425253.jpg", 619),
    ("dale_part_hair",     BRAIN_DIR / "dale_part_hair_1796583401986.jpg",      625),
    ("dale_part_beard",    BRAIN_DIR / "dale_part_beard_1796583344539.jpg",     631),
]


def wait_for_comfyui(base_url: str, timeout_s: int = 240):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    t0 = time.time()
    while True:
        try:
            with opener.open(f"{base_url}/system_stats", timeout=3) as r:
                if r.status == 200:
                    print(f"[COMFYUI] Ready at {base_url} in {time.time() - t0:.1f}s", flush=True)
                    return
        except Exception:
            pass
        if time.time() - t0 > timeout_s:
            raise RuntimeError(f"ComfyUI did not respond at {base_url} within {timeout_s}s")
        time.sleep(3.0)


def main():
    CONCEPTS_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    staged = []
    for aid, src_jpg, seed in JOBS:
        if not src_jpg.exists():
            raise FileNotFoundError(f"Missing Nano reference: {src_jpg}")
        dst_png = CONCEPTS_DIR / f"{aid}_nano.png"
        Image.open(src_jpg).convert("RGB").save(dst_png, "PNG")
        staged.append((aid, dst_png, seed))
        print(f"[STAGED] {src_jpg.name} -> {dst_png.name}", flush=True)

    config = load_json(CONFIG_PATH)
    manifest = load_json(MANIFEST_PATH)
    prof = manifest["profiles"]["trellis_hero"]
    base_url = config["comfyui_url"].rstrip("/")
    wait_for_comfyui(base_url)

    for idx, (aid, concept_png, seed) in enumerate(staged, start=1):
        out_raw = RAW_DIR / f"{aid}_nano_raw.glb"
        if "--skip-existing" in sys.argv and out_raw.exists() and out_raw.stat().st_size > 100_000:
            print(f"[SKIP] {aid} already exists ({out_raw.stat().st_size/(1024*1024):.2f} MB)", flush=True)
            continue
        asset_stub = {"id": aid, "profile": "trellis_hero"}
        print(f"\n=== [{idx}/{len(staged)}] TRELLIS.2 INT8 SCULPTING: {aid} (seed={seed}) ===", flush=True)
        t0 = time.time()
        run_comfyui_trellis2(config, asset_stub, prof, concept_png, out_raw, seed=seed)
        print(f"[DONE] {aid} -> {out_raw} ({out_raw.stat().st_size / (1024*1024):.2f} MB in {time.time()-t0:.1f}s)", flush=True)

    print("\n[ALL 6 CHARACTER & MODULAR PART TRELLIS.2 SCULPTS COMPLETE!]", flush=True)


if __name__ == "__main__":
    main()
