import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch
import trimesh
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.models.briarmbg import BriaRMBG
import src.schedulers.scheduling_rectified_flow  # noqa: F401
import src.models.transformers.partcrafter_transformer  # noqa: F401
import src.models.autoencoders.autoencoder_kl_triposg  # noqa: F401
from src.pipelines.pipeline_partcrafter import PartCrafterPipeline
from src.utils.data_utils import RGB
from src.utils.image_utils import prepare_image

CONCEPTS_DIR = Path(r"c:\Users\halit\OneDrive\Desktop\Demo\assets_source\concepts")
BENCHMARK_OUT_DIR = Path(r"c:\Users\halit\OneDrive\Desktop\Demo\assets_source\benchmark\partcrafter")
PREP_DIR = REPO_ROOT / "benchmark_inputs"

DEFAULT_TARGETS = [
    {
        "key": "armchair_body",
        "image": CONCEPTS_DIR / "armchair_body.png",
        "output_glb": BENCHMARK_OUT_DIR / "armchair_body_partcrafter.glb",
        "num_parts": 6,
    },
    {
        "key": "typewriter_body",
        "image": CONCEPTS_DIR / "typewriter_body.png",
        "output_glb": BENCHMARK_OUT_DIR / "typewriter_body_partcrafter.glb",
        "num_parts": 6,
    },
    {
        "key": "desk_chair",
        "image": CONCEPTS_DIR / "desk_chair.png",
        "output_glb": BENCHMARK_OUT_DIR / "desk_chair_partcrafter.glb",
        "num_parts": 6,
    },
]


def prepare_inputs_cpu(targets: List[Dict[str, Any]], rmbg_weights_dir: Path) -> Dict[str, Path]:
    """Run BriaRMBG on CPU to strip solid backgrounds cleanly without touching GPU."""
    PREP_DIR.mkdir(parents=True, exist_ok=True)
    rmbg_net = BriaRMBG.from_pretrained(str(rmbg_weights_dir)).to("cpu")
    rmbg_net.eval()

    prepped: Dict[str, Path] = {}
    with torch.no_grad():
        for t in targets:
            out_png = PREP_DIR / f"{t['key']}_rmbg.png"
            t0 = time.time()
            img_pil = prepare_image(
                str(t["image"]),
                bg_color=np.array([1.0, 1.0, 1.0]),
                rmbg_net=rmbg_net,
                padding_ratio=0.1,
                device="cpu",
            )
            img_pil.save(out_png)
            dt = time.time() - t0
            print(f"[RMBG CPU] {t['key']} -> {out_png} ({img_pil.size}, {dt:.2f}s)", flush=True)
            prepped[t["key"]] = out_png

    del rmbg_net
    gc.collect()
    return prepped


def build_named_colored_scene(meshes: List[trimesh.Trimesh]) -> Tuple[trimesh.Scene, List[Dict[str, Any]]]:
    """Build a trimesh.Scene with explicitly named separate geometries (part_00, part_01, ...)."""
    valid_meshes: List[trimesh.Trimesh] = []
    for m in meshes:
        if m is None or len(m.vertices) < 3 or len(m.faces) < 1:
            continue
        valid_meshes.append(m)

    # Sort descending by bounding box volume so part_00 is largest primary component
    def _sort_key(m: trimesh.Trimesh) -> float:
        try:
            return float(np.prod(m.bounding_box.extents))
        except Exception:
            return 0.0

    valid_meshes.sort(key=_sort_key, reverse=True)

    scene = trimesh.Scene()
    part_stats: List[Dict[str, Any]] = []

    for idx, mesh in enumerate(valid_meshes):
        part_name = f"part_{idx:02d}"
        color = np.array(RGB[idx % len(RGB)], dtype=np.uint8)
        m_copy = mesh.copy()
        # Use PBR material with distinct pastel baseColorFactor so Blender Cycles & glTF viewers both see distinct colors
        rgba = [int(color[0]), int(color[1]), int(color[2]), 255]
        m_copy.visual = trimesh.visual.ColorVisuals(mesh=m_copy, vertex_colors=rgba)
        scene.add_geometry(m_copy, node_name=part_name, geom_name=part_name)

        bbox_min = [round(float(x), 4) for x in m_copy.bounds[0]]
        bbox_max = [round(float(x), 4) for x in m_copy.bounds[1]]
        extents = [round(float(x), 4) for x in m_copy.extents]
        centroid = [round(float(x), 4) for x in m_copy.centroid]
        try:
            n_comp = len(m_copy.split(only_watertight=False))
        except Exception:
            n_comp = -1
        try:
            vol = round(float(abs(m_copy.volume)), 6)
        except Exception:
            vol = 0.0

        part_stats.append({
            "name": part_name,
            "triangles": int(len(m_copy.faces)),
            "vertices": int(len(m_copy.vertices)),
            "bbox_min": bbox_min,
            "bbox_max": bbox_max,
            "extents": extents,
            "centroid": centroid,
            "volume": vol,
            "is_watertight": bool(m_copy.is_watertight),
            "connected_components": int(n_comp),
            "color_rgb": [int(c) for c in color],
        })

    return scene, part_stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prep-only", action="store_true", help="Only run CPU RMBG preprocessing")
    parser.add_argument("--only", type=str, default=None, help="Comma-separated subset of keys to run")
    parser.add_argument("--num-parts", type=int, default=None, help="Override num_parts for all targets")
    parser.add_argument("--num-tokens", type=int, default=1024, help="Tokens per part (default: 1024)")
    parser.add_argument("--steps", type=int, default=50, help="Diffusion steps (default: 50)")
    parser.add_argument("--guidance-scale", type=float, default=7.0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--offload", choices=["model", "sequential", "none"], default="model")
    parser.add_argument("--dtype", choices=["fp16", "bf16"], default="fp16")
    args = parser.parse_args()

    targets = DEFAULT_TARGETS
    if args.only:
        wanted = {k.strip() for k in args.only.split(",")}
        targets = [t for t in targets if t["key"] in wanted]
    if args.num_parts is not None:
        for t in targets:
            t["num_parts"] = args.num_parts

    rmbg_weights_dir = REPO_ROOT / "pretrained_weights" / "RMBG-1.4"
    partcrafter_weights_dir = REPO_ROOT / "pretrained_weights" / "PartCrafter"

    # Always prepare images on CPU (or reuse if already prepared)
    prepped_map: Dict[str, Path] = {}
    need_prep = [t for t in targets if not (PREP_DIR / f"{t['key']}_rmbg.png").exists()]
    if need_prep or args.prep_only:
        prepped_map = prepare_inputs_cpu(targets, rmbg_weights_dir)
    else:
        for t in targets:
            prepped_map[t["key"]] = PREP_DIR / f"{t['key']}_rmbg.png"

    if args.prep_only:
        print("CPU preprocessing complete.", flush=True)
        return

    BENCHMARK_OUT_DIR.mkdir(parents=True, exist_ok=True)
    torch_dtype = torch.float16 if args.dtype == "fp16" else torch.bfloat16

    print(f"Loading PartCrafterPipeline (dtype={args.dtype}, offload={args.offload})...", flush=True)
    t_load = time.time()
    pipe: PartCrafterPipeline = PartCrafterPipeline.from_pretrained(
        str(partcrafter_weights_dir),
        dtype=torch_dtype,
    )
    if args.offload == "model":
        pipe.enable_model_cpu_offload()
    elif args.offload == "sequential":
        pipe.enable_sequential_cpu_offload()
    else:
        pipe = pipe.to("cuda", torch_dtype)
    print(f"Pipeline loaded in {time.time() - t_load:.2f}s", flush=True)

    metrics_path = BENCHMARK_OUT_DIR / "partcrafter_metrics.json"
    all_metrics: Dict[str, Any] = {}
    if metrics_path.exists():
        try:
            all_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        except Exception:
            all_metrics = {}

    for t in targets:
        key = t["key"]
        num_parts = t["num_parts"]
        img_pil = Image.open(prepped_map[key]).convert("RGB")
        print(f"\n=== Generating {key} (num_parts={num_parts}, num_tokens={args.num_tokens}, steps={args.steps}) ===", flush=True)

        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

        t0 = time.time()
        generator = torch.Generator(device="cuda").manual_seed(args.seed)
        with torch.no_grad():
            outputs = pipe(
                image=[img_pil] * num_parts,
                attention_kwargs={"num_parts": num_parts},
                num_tokens=args.num_tokens,
                generator=generator,
                num_inference_steps=args.steps,
                guidance_scale=args.guidance_scale,
                max_num_expanded_coords=int(1e9),
                use_flash_decoder=False,
            ).meshes
        gen_time = time.time() - t0
        peak_vram_gb = torch.cuda.max_memory_allocated() / (1024 ** 3)
        peak_reserved_gb = torch.cuda.max_memory_reserved() / (1024 ** 3)

        scene, part_stats = build_named_colored_scene(outputs)
        out_glb: Path = t["output_glb"]
        scene.export(str(out_glb))

        # Also save individual parts for deep inspection
        parts_dir = BENCHMARK_OUT_DIR / f"{key}_parts"
        parts_dir.mkdir(parents=True, exist_ok=True)
        for name, geom in scene.geometry.items():
            geom.export(str(parts_dir / f"{name}.glb"))

        # Re-load exported GLB with trimesh to verify exact serialized part count
        reloaded = trimesh.load(str(out_glb), force="scene")
        serialized_parts = list(reloaded.geometry.keys())
        file_kb = round(out_glb.stat().st_size / 1024.0, 1)

        total_tris = sum(p["triangles"] for p in part_stats)
        total_verts = sum(p["vertices"] for p in part_stats)
        empty_parts = num_parts - len(part_stats)

        record = {
            "key": key,
            "source_image": str(t["image"]),
            "output_glb": str(out_glb),
            "file_kb": file_kb,
            "num_parts_requested": num_parts,
            "valid_parts_count": len(part_stats),
            "empty_parts_count": empty_parts,
            "serialized_glb_geometries": len(serialized_parts),
            "serialized_part_names": serialized_parts,
            "num_tokens": args.num_tokens,
            "steps": args.steps,
            "guidance_scale": args.guidance_scale,
            "seed": args.seed,
            "offload_mode": args.offload,
            "dtype": args.dtype,
            "generation_time_s": round(gen_time, 2),
            "peak_vram_allocated_gb": round(peak_vram_gb, 3),
            "peak_vram_reserved_gb": round(peak_reserved_gb, 3),
            "total_triangles": total_tris,
            "total_vertices": total_verts,
            "parts": part_stats,
        }
        all_metrics[key] = record
        metrics_path.write_text(json.dumps(all_metrics, indent=2), encoding="utf-8")

        print(
            f"[DONE] {key}: {len(part_stats)}/{num_parts} valid parts "
            f"(serialized={len(serialized_parts)}), {total_tris:,} tris, "
            f"{gen_time:.1f}s, peak VRAM {peak_vram_gb:.2f} GB alloc / {peak_reserved_gb:.2f} GB reserved, "
            f"size {file_kb} KB -> {out_glb}",
            flush=True,
        )
        for p in part_stats:
            print(
                f"   - {p['name']}: {p['triangles']:,} tris, extents={p['extents']}, "
                f"centroid={p['centroid']}, watertight={p['is_watertight']}, comps={p['connected_components']}",
                flush=True,
            )

        del outputs, scene, reloaded
        gc.collect()
        torch.cuda.empty_cache()

    print(f"\nAll targets complete. Metrics saved to {metrics_path}", flush=True)


if __name__ == "__main__":
    main()
