"""
Batch TRELLIS.2 INT8 Runner + Stage 2 Blender 5.3 Optimizer/Renderer
--------------------------------------------------------------------
Strictly separates VRAM usage on RTX 5070 Laptop (8 GB VRAM):
  Phase 1 (--phase comfyui): Runs ALL 15 TRELLIS.2 models sequentially via local ComfyUI 127.0.0.1:8188
                             (saves raw/rigged GLBs into assets_source/raw_glb/).
                             Does NOT touch Blender rendering while ComfyUI holds VRAM!
  Phase 2 (--phase blender): After ComfyUI is stopped and VRAM is 100% free, runs headless Blender 5.3
                             Cycles OPTIX optimization + S24 FE JPEG-88 GLB export + preview PNG + 360 MP4
                             for all 15 TRELLIS.2 models!
"""

import argparse
import glob
import json
import os
import sys
import traceback
from pathlib import Path
from PIL import Image

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from run_asset_pipeline import (
    CONFIG_PATH,
    MANIFEST_PATH,
    load_json,
    resolve_project_path,
    run_comfyui_trellis2,
    run_blender_postprocess,
)


def stage_concepts_from_dir(source_dir: Path, concepts_dir: Path, trellis_ids: list):
    concepts_dir.mkdir(parents=True, exist_ok=True)
    staged = []
    for aid in trellis_ids:
        target = concepts_dir / f"{aid}.png"
        if target.exists():
            staged.append(aid)
            continue
        matches = sorted(source_dir.glob(f"{aid}_*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not matches:
            matches = sorted(source_dir.glob(f"{aid}*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        if matches:
            Image.open(matches[0]).convert("RGB").save(target, "PNG")
            print(f"[STAGE] {matches[0].name} -> {target.name}")
            staged.append(aid)
        else:
            print(f"[STAGE WARN] Missing concept image for {aid}")
    return staged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", required=True, choices=["stage", "comfyui", "blender"])
    parser.add_argument("--artifact-dir", default="")
    parser.add_argument("--only", default="")
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    config = load_json(CONFIG_PATH)
    manifest = load_json(MANIFEST_PATH)
    paths = config["paths"]

    concepts_dir = resolve_project_path(paths["concept_images_dir"])
    raw_dir = resolve_project_path(paths["raw_glb_dir"])
    godot_dir = resolve_project_path(paths["godot_models_dir"])
    renders_dir = resolve_project_path(paths["renders_dir"])

    trellis_assets = [
        a for a in manifest["assets"]
        if manifest["profiles"][a["profile"]]["generator"] == "trellis2_comfyui"
    ]
    if args.only:
        trellis_assets = [a for a in trellis_assets if a["id"] == args.only]

    if args.phase == "stage":
        src = Path(args.artifact_dir)
        staged = stage_concepts_from_dir(src, concepts_dir, [a["id"] for a in trellis_assets])
        print(f"[STAGE DONE] {len(staged)}/{len(trellis_assets)} concepts ready in {concepts_dir}")
        return

    results = {"ok": [], "failed": []}

    if args.phase == "comfyui":
        import time, urllib.request
        base_url = config["comfyui_url"].rstrip("/")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        print(f"[COMFYUI] Waiting for {base_url}/system_stats ...")
        t0 = time.time()
        while True:
            try:
                with opener.open(f"{base_url}/system_stats", timeout=3) as r:
                    if r.status == 200:
                        print(f"[COMFYUI] Server UP in {time.time() - t0:.1f}s!")
                        break
            except Exception:
                pass
            if time.time() - t0 > 150:
                raise RuntimeError("Timed out waiting for local ComfyUI server on 127.0.0.1:8188")
            time.sleep(2.5)

        for idx, asset in enumerate(trellis_assets, start=1):
            aid = asset["id"]
            prof = manifest["profiles"][asset["profile"]]
            concept_png = concepts_dir / f"{aid}.png"
            raw_glb = raw_dir / f"{aid}.glb"
            godot_glb = godot_dir / f"{aid}.glb"
            if args.skip_existing and (raw_glb.exists() or (godot_glb.exists() and not concept_png.exists())):
                print(f"[SKIP] {aid} already built.")
                results["ok"].append(aid)
                continue
            if not concept_png.exists():
                print(f"[ERROR] Missing concept PNG: {concept_png}")
                results["failed"].append({"id": aid, "error": "missing concept png"})
                continue
            print(f"\n=== [{idx}/{len(trellis_assets)}] COMFYUI TRELLIS.2: {aid} ===")
            try:
                run_comfyui_trellis2(config, asset, prof, concept_png, raw_glb, seed=42 + idx * 7)
                results["ok"].append(aid)
            except Exception as exc:
                print(f"[ERROR] {aid} failed: {exc}")
                traceback.print_exc()
                results["failed"].append({"id": aid, "error": str(exc)})

    elif args.phase == "blender":
        for idx, asset in enumerate(trellis_assets, start=1):
            aid = asset["id"]
            raw_glb = raw_dir / f"{aid}.glb"
            godot_glb = godot_dir / f"{aid}.glb"
            render_dir = renders_dir / aid
            if args.skip_existing and (render_dir / f"{aid}_turntable.mp4").exists() and godot_glb.exists():
                print(f"[SKIP] {aid} already optimized & rendered.")
                results["ok"].append(aid)
                continue
            if not raw_glb.exists():
                if godot_glb.exists():
                    print(f"[SKIP] {aid} already built procedurally.")
                    results["ok"].append(aid)
                    continue
                print(f"[ERROR] Missing raw GLB: {raw_glb}")
                results["failed"].append({"id": aid, "error": "missing raw glb"})
                continue
            print(f"\n=== [{idx}/{len(trellis_assets)}] BLENDER 5.3 POST-PROCESS & RENDER: {aid} ===")
            try:
                run_blender_postprocess(config, aid, raw_glb, godot_glb, render_dir, skip_turntable=False)
                results["ok"].append(aid)
            except Exception as exc:
                print(f"[ERROR] {aid} Blender stage failed: {exc}")
                traceback.print_exc()
                results["failed"].append({"id": aid, "error": str(exc)})

    summary_path = renders_dir / f"trellis2_batch_{args.phase}_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n[BATCH {args.phase.upper()} SUMMARY] OK={len(results['ok'])} FAILED={len(results['failed'])}")
    if results["failed"]:
        print(json.dumps(results["failed"], indent=2))


if __name__ == "__main__":
    main()
