"""
Cube Escape: Paradox 3D — Hybrid Background Asset Pipeline Orchestrator
-----------------------------------------------------------------------
Matches the proven local stack:
  - ComfyUI 0.47.0 + TRELLIS.2 INT8 (C:/ComfyUI_Trellis, 127.0.0.1:8188, ProxyHandler({}))
  - Blender 5.3 (Cycles + OPTIX GPU + OPTIX Denoiser + AgX Medium High Contrast)
  - Target: Godot 4 Forward Mobile on Samsung Galaxy S24 FE (1024px JPEG-88 GLB)

Usage:
  # List all hybrid assets (TRELLIS.2 vs Blender 5.3 Procedural) and build status
  python tools/asset_pipeline/run_asset_pipeline.py --list

  # Run a Blender 5.3 Procedural Hero Asset (builds + exports mobile GLB + Cycles OptiX renders)
  python tools/asset_pipeline/run_asset_pipeline.py --asset grandfather_clock

  # Run a ComfyUI TRELLIS.2 INT8 Asset (uploads image -> runs lowvram/autorig workflow -> Blender render)
  python tools/asset_pipeline/run_asset_pipeline.py --asset typewriter_body --image assets_source/concepts/typewriter_body.png

  # Optimize & Cycles-OptiX render an existing raw .glb
  python tools/asset_pipeline/run_asset_pipeline.py --asset typewriter_body --raw-glb assets_source/raw_glb/typewriter_body.glb
"""

import argparse
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
PIPELINE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = PIPELINE_DIR / "pipeline_config.json"
MANIFEST_PATH = PIPELINE_DIR / "asset_manifest.json"
BLENDER_SCRIPT = PIPELINE_DIR / "blender_process_and_render.py"

# Always bypass system proxies for local ComfyUI 127.0.0.1:8188 API calls
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def resolve_project_path(rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (ROOT_DIR / p)


def run_hidden_subprocess(cmd, cwd=None):
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.run(cmd, cwd=cwd, creationflags=creationflags, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (exit {proc.returncode}): {' '.join(map(str, cmd))}")


def list_assets(config, manifest):
    paths = config["paths"]
    godot_dir = resolve_project_path(paths["godot_models_dir"])
    renders_dir = resolve_project_path(paths["renders_dir"])

    print(f"{'ID':<26} {'GENERATOR':<19} {'WALL':<12} {'MAX_TRIS':<9} {'H(m)':<6} {'STATUS'}")
    print("-" * 92)
    for asset in sorted(manifest["assets"], key=lambda a: (a["priority"], a["id"])):
        aid = asset["id"]
        prof = manifest["profiles"][asset["profile"]]
        has_glb = (godot_dir / f"{aid}.glb").exists()
        has_png = (renders_dir / aid / f"{aid}_preview.png").exists()
        has_mp4 = (renders_dir / aid / f"{aid}_turntable.mp4").exists()
        tags = []
        if has_glb:
            tags.append("GLB")
        if has_png:
            tags.append("PNG")
        if has_mp4:
            tags.append("MP4")
        status = "+".join(tags) if tags else "PENDING"
        print(
            f"{aid:<26} {prof['generator']:<19} {asset['wall']:<12} "
            f"{prof['max_triangles']:<9} {asset['target_height_m']:<6.2f} {status}"
        )


def comfy_upload_image(base_url: str, image_path: Path) -> str:
    boundary = f"----ParadoxBoundary{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
    with open(image_path, "rb") as f:
        img_bytes = f.read()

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
        f"{base_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with LOCAL_OPENER.open(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["name"]


def build_trellis2_api_prompt(template_json: dict, uploaded_image: str, asset: dict, profile: dict, seed: int, use_512_fallback: bool = False) -> dict:
    """
    Builds an exact ComfyUI API prompt from C:/ComfyUI_Trellis/workflows/trellis2_character_autorig.json's
    proven `nodes_api_template` for RTX 5070 Laptop (8 GB VRAM, INT8 lowvram):
      - Removes node 400 (TrellisBlenderAutoRig) for static props/furniture.
      - Keeps node 400 for auto-rigged characters (corrupted_soul, dale_vandermeer_bust, mr_crow_figure).
      - Supports automatic 512^3 fallback if 1024^3 upsample hits 8 GB VRAM limit.
    """
    raw_nodes = template_json.get("nodes_api_template", template_json)
    wf = json.loads(json.dumps(raw_nodes))
    asset_id = asset["id"]
    is_autorig = (profile.get("workflow") == "autorig")
    target_tris = int(asset.get("max_triangles", profile["max_triangles"]))
    tex_size = int(profile.get("texture_size", 1024))
    prefix = f"3d/paradox_{asset_id}"

    # 1. Input image
    if "122" in wf:
        wf["122"]["inputs"]["image"] = uploaded_image

    # 2. Deterministic seeds across 3 stages
    if "3" in wf:
        wf["3"]["inputs"]["seed"] = seed
    if "18" in wf:
        wf["18"]["inputs"]["seed"] = seed + 1
    if "23" in wf:
        wf["23"]["inputs"]["seed"] = seed + 2
    if "12" in wf:
        wf["12"]["inputs"]["seed"] = seed + 3

    # 3. Optional 512^3 fallback (bypass 1024^3 upsample nodes 94 & 23 if VRAM tight)
    if use_512_fallback:
        wf.pop("94", None)
        wf.pop("23", None)
        if "92" in wf:
            wf["92"]["inputs"]["samples"] = ["18", 0]
        if "98" in wf:
            wf["98"]["inputs"]["positive"] = ["91", 0]
            wf["98"]["inputs"]["negative"] = ["91", 1]
            wf["98"]["inputs"]["shape_latent"] = ["18", 0]

    # 4. S24 FE Decimate + Texture Bake resolutions
    if "186" in wf:
        wf["186"]["inputs"]["target_face_count"] = target_tris
    if "196" in wf:
        wf["196"]["inputs"]["resolution"] = tex_size
    if "147" in wf:
        wf["147"]["inputs"]["texture_size"] = tex_size
    if "224" in wf:
        wf["224"]["inputs"]["resolution"] = tex_size
    if "233" in wf:
        wf["233"]["inputs"]["resolution"] = tex_size

    # 5. Output GLB filename prefix
    if "322" in wf:
        wf["322"]["inputs"]["filename_prefix"] = prefix

    # 6. Always remove node 400 from the TRELLIS.2 generation pass so ComfyUI never executes
    #    TrellisBlenderAutoRig before Save3DAdvanced finishes writing the GLB.
    wf.pop("400", None)

    return wf


def submit_and_wait_comfy(base_url: str, prompt_graph: dict, timeout_sec: int = 900) -> dict:
    client_id = f"paradox_{uuid.uuid4().hex[:8]}"
    payload = json.dumps({"prompt": prompt_graph, "client_id": client_id}).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with LOCAL_OPENER.open(req, timeout=30) as resp:
        prompt_id = json.loads(resp.read().decode("utf-8"))["prompt_id"]

    print(f"[COMFYUI] Queued TRELLIS.2 job prompt_id={prompt_id}. Waiting...")
    start_t = time.time()
    while True:
        time.sleep(3.0)
        with LOCAL_OPENER.open(f"{base_url}/history/{prompt_id}", timeout=20) as resp:
            hist = json.loads(resp.read().decode("utf-8"))
        if prompt_id in hist:
            item = hist[prompt_id]
            status_str = item.get("status", {}).get("status_str", "")
            if status_str == "error":
                raise RuntimeError(f"ComfyUI job failed: {json.dumps(item.get('status'), indent=2)}")
            return item
        if time.time() - start_t > timeout_sec:
            raise TimeoutError(f"ComfyUI job timed out after {timeout_sec}s.")


def run_comfyui_trellis2(config: dict, asset: dict, profile: dict, image_path: Path, raw_glb_out: Path, seed: int):
    base_url = config["comfyui_url"].rstrip("/")
    wf_path = Path(config["comfyui_workflow_autorig"])
    if not wf_path.exists():
        raise FileNotFoundError(f"ComfyUI API template JSON not found: {wf_path}")

    # Verify ComfyUI server is reachable (bypassing system proxy)
    try:
        with LOCAL_OPENER.open(f"{base_url}/system_stats", timeout=5) as resp:
            if resp.status != 200:
                raise RuntimeError(f"ComfyUI returned status {resp.status}")
    except Exception as exc:
        raise RuntimeError(
            f"Local ComfyUI API not reachable at {base_url}. "
            f"Start C:/ComfyUI_Trellis/run_lowvram.bat in background first. ({exc})"
        )

    print(f"[COMFYUI] Uploading concept image '{image_path.name}' to {base_url}...")
    uploaded_name = comfy_upload_image(base_url, image_path)
    template_json = load_json(wf_path)
    is_autorig = (profile.get("workflow") == "autorig")

    # Try 1024^3 upsample first; automatically retry with 512^3 lowvram fallback on OOM!
    before_ts = time.time()
    try:
        prompt_graph = build_trellis2_api_prompt(template_json, uploaded_name, asset, profile, seed, use_512_fallback=False)
        item = submit_and_wait_comfy(base_url, prompt_graph)
    except RuntimeError as err:
        print(f"[COMFYUI] 1024^3 attempt hit error ({err}); retrying with 512^3 low-VRAM fallback...")
        prompt_graph = build_trellis2_api_prompt(template_json, uploaded_name, asset, profile, seed, use_512_fallback=True)
        item = submit_and_wait_comfy(base_url, prompt_graph)

    # Locate newly produced GLB in C:/ComfyUI_Trellis/output (prefer rigged GLB for characters!)
    out_root = Path(config["comfyui_dir"]) / "output"
    patterns = [f"*paradox_{asset['id']}_rigged*.glb", f"*paradox_{asset['id']}*.glb"] if is_autorig else [f"*paradox_{asset['id']}*.glb"]
    chosen = None
    for pat in patterns:
        cands = [p for p in out_root.rglob(pat) if p.stat().st_mtime >= before_ts - 5.0]
        if cands:
            chosen = max(cands, key=lambda p: p.stat().st_mtime)
            break

    if chosen:
        raw_glb_out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(chosen, raw_glb_out)
        print(f"[COMFYUI] Copied raw GLB from ComfyUI output: {chosen} -> {raw_glb_out}")
        return

    # Fallback: parse /history outputs and fetch via /view
    outputs = item.get("outputs", {})
    for _nid, out in outputs.items():
        for val in out.values():
            if isinstance(val, list):
                for entry in val:
                    if isinstance(entry, dict) and str(entry.get("filename", "")).lower().endswith(".glb"):
                        qs = urllib.parse.urlencode({
                            "filename": entry["filename"],
                            "subfolder": entry.get("subfolder", ""),
                            "type": entry.get("type", "output"),
                        })
                        raw_glb_out.parent.mkdir(parents=True, exist_ok=True)
                        with LOCAL_OPENER.open(f"{base_url}/view?{qs}", timeout=60) as resp, open(raw_glb_out, "wb") as f:
                            shutil.copyfileobj(resp, f)
                        print(f"[COMFYUI] Downloaded raw GLB via /view: {raw_glb_out}")
                        return

    raise FileNotFoundError(f"Could not locate exported .glb for {asset['id']} in {out_root}")


def run_blender_procedural(config: dict, asset: dict, godot_out: Path, render_dir: Path, skip_turntable: bool):
    blender_exe = Path(config["blender_exe"])
    if not blender_exe.exists():
        raise FileNotFoundError(f"Blender 5.3 executable not found at: {blender_exe}")

    script_path = resolve_project_path(asset["script"])
    if not script_path.exists():
        raise FileNotFoundError(f"Procedural builder script not found: {script_path}")

    godot_out.parent.mkdir(parents=True, exist_ok=True)
    render_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(blender_exe),
        "--background",
        "--factory-startup",
        "--python-exit-code", "1",
        "--python", str(script_path),
        "--",
        "--config", str(CONFIG_PATH),
        "--godot-out", str(godot_out),
        "--render-dir", str(render_dir),
    ]
    if skip_turntable:
        cmd.append("--skip-turntable")

    print(f"[BLENDER 5.3] Building & rendering procedural asset '{asset['id']}' in background...")
    run_hidden_subprocess(cmd)


def run_blender_postprocess(config: dict, asset_id: str, raw_glb: Path, godot_out: Path, render_dir: Path, skip_turntable: bool):
    blender_exe = Path(config["blender_exe"])
    if not blender_exe.exists():
        raise FileNotFoundError(f"Blender 5.3 executable not found at: {blender_exe}")

    godot_out.parent.mkdir(parents=True, exist_ok=True)
    render_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(blender_exe),
        "--background",
        "--factory-startup",
        "--python-exit-code", "1",
        "--python", str(BLENDER_SCRIPT),
        "--",
        "--input", str(raw_glb),
        "--asset-id", asset_id,
        "--manifest", str(MANIFEST_PATH),
        "--config", str(CONFIG_PATH),
        "--godot-out", str(godot_out),
        "--render-dir", str(render_dir),
    ]
    if skip_turntable:
        cmd.append("--skip-turntable")

    print(f"[BLENDER 5.3] Optimizing for S24 FE & rendering Cycles OptiX preview for '{asset_id}'...")
    run_hidden_subprocess(cmd)


def main():
    parser = argparse.ArgumentParser(description="Paradox 3D Hybrid Background Pipeline")
    parser.add_argument("--list", action="store_true", help="List all assets and exit")
    parser.add_argument("--asset", help="Asset ID from asset_manifest.json")
    parser.add_argument("--image", help="Input 2D concept image (for TRELLIS.2 assets)")
    parser.add_argument("--raw-glb", help="Use an existing raw .glb and run Blender optimize + render")
    parser.add_argument("--seed", type=int, default=42, help="Seed for TRELLIS.2 generation")
    parser.add_argument("--skip-turntable", action="store_true", help="Render preview PNG only")
    args = parser.parse_args()

    config = load_json(CONFIG_PATH)
    manifest = load_json(MANIFEST_PATH)

    if args.list or not args.asset:
        list_assets(config, manifest)
        return

    asset = next((a for a in manifest["assets"] if a["id"] == args.asset), None)
    if not asset:
        raise ValueError(f"Asset '{args.asset}' not found in {MANIFEST_PATH}")
    profile = manifest["profiles"][asset["profile"]]

    paths = config["paths"]
    godot_out_path = resolve_project_path(paths["godot_models_dir"]) / f"{args.asset}.glb"
    render_dir = resolve_project_path(paths["renders_dir"]) / args.asset

    if profile["generator"] == "blender_procedural" and not args.raw_glb:
        run_blender_procedural(config, asset, godot_out_path, render_dir, args.skip_turntable)
    else:
        raw_glb_path = (
            Path(args.raw_glb).resolve()
            if args.raw_glb
            else resolve_project_path(paths["raw_glb_dir"]) / f"{args.asset}.glb"
        )
        if not args.raw_glb:
            concept_img = (
                Path(args.image).resolve()
                if args.image
                else resolve_project_path(paths["concept_images_dir"]) / f"{args.asset}.png"
            )
            if not concept_img.exists():
                raise FileNotFoundError(
                    f"Concept image not found: {concept_img}\n"
                    f"Suggested prompt: {asset.get('concept_prompt', '')}, {manifest['style_guidelines']['base_prompt_suffix']}"
                )
            run_comfyui_trellis2(config, asset, profile, concept_img, raw_glb_path, args.seed)

        run_blender_postprocess(config, args.asset, raw_glb_path, godot_out_path, render_dir, args.skip_turntable)

    print("\n=== ASSET READY ===")
    print(f"Godot S24 FE GLB : {godot_out_path}")
    print(f"Preview Image    : {render_dir / f'{args.asset}_preview.png'}")
    if not args.skip_turntable:
        print(f"Turntable Video  : {render_dir / f'{args.asset}_turntable.mp4'}")


if __name__ == "__main__":
    main()
