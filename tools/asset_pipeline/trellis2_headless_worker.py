"""
Headless TRELLIS 2 Worker (RTX 5070 Laptop 8 GB VRAM Optimized)
---------------------------------------------------------------
Invoked in the background by run_asset_pipeline.py using the TRELLIS 2 Python environment.
No GUI / Gradio window is opened.

Exports an S24 FE-friendly GLB (PNG textures, remeshed, decimated) ready for
headless Blender scale/pivot normalization and Rusty Lake mood rendering.
"""

import argparse
import inspect
import os
import sys

# Recommended environment flags for TRELLIS.2 on 8 GB VRAM Windows GPUs
os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


def parse_args():
    parser = argparse.ArgumentParser(description="Run TRELLIS 2 headlessly on a 2D concept image.")
    parser.add_argument("--image", required=True, help="Input 2D image path")
    parser.add_argument("--output", required=True, help="Output raw .glb path")
    parser.add_argument("--model-id", default="microsoft/TRELLIS.2-4B", help="HuggingFace model ID or local checkpoint dir")
    parser.add_argument("--repo-dir", default="", help="Optional TRELLIS.2 repo directory to add to sys.path")
    parser.add_argument("--pipeline-type", default="1024", help="Resolution tier (512, 1024, 1024_cascade)")
    parser.add_argument("--decimation-target", type=int, default=35000, help="Initial O-Voxel decimation target")
    parser.add_argument("--texture-size", type=int, default=1024, help="Baked PBR texture resolution")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--low-vram", action="store_true", help="Enable aggressive VRAM cleanup/offload for 8 GB GPUs")
    return parser.parse_args()


def main():
    args = parse_args()

    if args.repo_dir and os.path.isdir(args.repo_dir):
        sys.path.insert(0, args.repo_dir)

    import torch
    from PIL import Image
    from trellis2.pipelines import Trellis2ImageTo3DPipeline
    import o_voxel

    print(f"[TRELLIS2] Loading model: {args.model_id} (low_vram={args.low_vram})")
    pipeline = Trellis2ImageTo3DPipeline.from_pretrained(args.model_id)

    # Enable low-VRAM / CPU offload if the installed TRELLIS.2 fork supports it
    if args.low_vram and hasattr(pipeline, "enable_model_cpu_offload"):
        pipeline.enable_model_cpu_offload()
    elif args.low_vram and hasattr(pipeline, "low_vram"):
        pipeline.low_vram = True
        pipeline.cuda()
    else:
        pipeline.cuda()

    image = Image.open(args.image).convert("RGBA")

    # Dynamically pass only supported kwargs to pipeline.run across TRELLIS.2 versions/forks
    run_sig = inspect.signature(pipeline.run)
    run_kwargs = {}
    if "seed" in run_sig.parameters:
        run_kwargs["seed"] = args.seed
    if "pipeline_type" in run_sig.parameters:
        run_kwargs["pipeline_type"] = args.pipeline_type

    print(f"[TRELLIS2] Generating 3D mesh from {args.image} with kwargs={run_kwargs}")
    with torch.inference_mode():
        outputs = pipeline.run(image, **run_kwargs)
    mesh = outputs[0]

    # Safeguard triangle count before O-Voxel baking
    if hasattr(mesh, "simplify"):
        mesh.simplify(16777216)

    if args.low_vram and torch.cuda.is_available():
        torch.cuda.empty_cache()

    print(
        f"[TRELLIS2] Baking GLB (decimation_target={args.decimation_target}, "
        f"texture_size={args.texture_size}, remesh=True)"
    )
    glb = o_voxel.postprocess.to_glb(
        vertices=mesh.vertices,
        faces=mesh.faces,
        attr_volume=mesh.attrs,
        coords=mesh.coords,
        attr_layout=mesh.layout,
        voxel_size=mesh.voxel_size,
        aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
        decimation_target=args.decimation_target,
        texture_size=args.texture_size,
        remesh=True,
        remesh_band=1,
        remesh_project=0,
        verbose=True,
    )

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    # Use PNG textures (extension_webp=False) for seamless Blender & Godot 4 Android ASTC import
    glb.export(args.output, extension_webp=False)
    print(f"[TRELLIS2] Exported raw GLB: {args.output}")


if __name__ == "__main__":
    main()
