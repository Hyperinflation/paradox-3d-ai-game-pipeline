import argparse
import gc
import json
import os
import sys
import time
import types

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

ROOT = r"C:\Hunyuan3D_21"
sys.path.insert(0, os.path.join(ROOT, "hy3dshape"))
sys.path.insert(0, os.path.join(ROOT, "hy3dpaint"))
sys.path.insert(0, os.path.join(ROOT, "hy3dpaint", "custom_rasterizer"))

import numpy as np
import torch
import trimesh
from PIL import Image

CONCEPTS_DIR = r"c:\Users\halit\OneDrive\Desktop\Demo\assets_source\concepts"
OUT_DIR = r"c:\Users\halit\OneDrive\Desktop\Demo\assets_source\benchmark\hunyuan21"
WORK_DIR = os.path.join(ROOT, "work_benchmark")

TARGETS = [
    ("dale_full_apose", "dale_full_apose_nano.png", "dale_full_apose_hy21.glb"),
    ("mr_crow_part_head", "mr_crow_part_head_nano.png", "mr_crow_part_head_hy21.glb"),
    ("typewriter_body", "typewriter_body.png", "typewriter_body_hy21.glb"),
    ("armchair_body", "armchair_body.png", "armchair_body_hy21.glb"),
]


def load_metrics():
    path = os.path.join(OUT_DIR, "hunyuan21_metrics.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_metrics(metrics):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "hunyuan21_metrics.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)


def run_rembg(metrics):
    os.makedirs(WORK_DIR, exist_ok=True)
    from hy3dshape.rembg import BackgroundRemover

    rembg = BackgroundRemover()
    for name, src_file, _ in TARGETS:
        src_path = os.path.join(CONCEPTS_DIR, src_file)
        dst_path = os.path.join(WORK_DIR, f"{name}_rgba.png")
        if os.path.exists(dst_path):
            print(f"[rembg] {name}: already exists ({dst_path})", flush=True)
            continue
        t0 = time.time()
        img = Image.open(src_path).convert("RGB")
        rgba = rembg(img)
        alpha = np.array(rgba.getchannel("A"))
        fg_ratio = float((alpha > 128).mean())
        rgba.save(dst_path)
        dt = time.time() - t0
        print(f"[rembg] {name}: done in {dt:.2f}s, fg_ratio={fg_ratio:.2%}", flush=True)
        metrics.setdefault(name, {})["rembg_fg_ratio"] = round(fg_ratio, 4)
    save_metrics(metrics)


def attach_block_offload_to_dit(model, resident_blocks=12, device="cuda"):
    """Keep first `resident_blocks` dense blocks + embedders on GPU; stream upper/MoE blocks from CPU."""
    model.to("cpu")
    # Pin weights of offloaded blocks in host RAM for fast PCIe DMA
    offload_indices = set(range(resident_blocks, len(model.blocks)))
    for idx in offload_indices:
        for p in model.blocks[idx].parameters():
            p.data = p.data.pin_memory()
        for b in model.blocks[idx].buffers():
            b.data = b.data.pin_memory()

    def move_resident(target_dev):
        model.x_embedder.to(target_dev)
        model.t_embedder.to(target_dev)
        model.final_layer.to(target_dev)
        if getattr(model, "use_pos_emb", False) and hasattr(model, "pos_embed"):
            model.pos_embed = model.pos_embed.to(target_dev)
        if getattr(model, "use_attention_pooling", False):
            model.pooler.to(target_dev)
            model.extra_embedder.to(target_dev)
        if getattr(model, "with_decoupled_ca", False):
            model.additional_cond_proj.to(target_dev)
        for idx in range(min(resident_blocks, len(model.blocks))):
            model.blocks[idx].to(target_dev)

    def offloaded_forward(self, x, t, contexts, **kwargs):
        cond = contexts["main"]
        t = self.t_embedder(t, condition=kwargs.get("guidance_cond"))
        x = self.x_embedder(x)

        if self.use_pos_emb:
            pos_embed = self.pos_embed.to(x.device, x.dtype)
            x = x + pos_embed

        if self.use_attention_pooling:
            extra_vec = self.pooler(cond, None)
            c = t + self.extra_embedder(extra_vec)
        else:
            c = t

        if self.with_decoupled_ca:
            additional_cond = self.additional_cond_proj(contexts["additional"])
            cond = torch.cat([cond, additional_cond], dim=1)

        x = torch.cat([c, x], dim=1)

        skip_value_list = []
        for layer, block in enumerate(self.blocks):
            skip_value = None if layer <= self.depth // 2 else skip_value_list.pop()
            if layer in offload_indices:
                block.to(device, non_blocking=True)
                x = block(x, c, cond, skip_value=skip_value)
                block.to("cpu", non_blocking=True)
            else:
                x = block(x, c, cond, skip_value=skip_value)
            if layer < self.depth // 2:
                skip_value_list.append(x)

        x = self.final_layer(x)
        return x

    model.forward = types.MethodType(offloaded_forward, model)
    model._move_resident = move_resident
    return model


def run_shape(metrics, steps=50, octree_res=384, resident_blocks=12, force=False):
    os.makedirs(WORK_DIR, exist_ok=True)
    pending = [
        t for t in TARGETS
        if force or not os.path.exists(os.path.join(WORK_DIR, f"{t[0]}_shape.glb"))
    ]
    if not pending:
        print("[shape] All 4 shape GLBs already exist; skipping shape stage.", flush=True)
        return

    from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline

    print("[shape] Loading Hunyuan3D-2.1 Shape pipeline onto CPU (fp16)...", flush=True)
    t_load = time.time()
    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        os.path.join(ROOT, "models", "Hunyuan3D-2.1"),
        subfolder="hunyuan3d-dit-v2-1",
        device="cpu",
        dtype=torch.float16,
    )
    attach_block_offload_to_dit(pipe.model, resident_blocks=resident_blocks, device="cuda")
    pipe.device = torch.device("cuda")
    print(f"[shape] Loaded in {time.time() - t_load:.2f}s (resident_blocks={resident_blocks}/21)", flush=True)

    # Wrap encode_cond and _export to manage GPU residency stage-by-stage
    orig_encode_cond = pipe.encode_cond
    orig_export = pipe._export

    def staged_encode_cond(*args, **kwargs):
        pipe.conditioner.to("cuda")
        out = orig_encode_cond(*args, **kwargs)
        pipe.conditioner.to("cpu")
        torch.cuda.empty_cache()
        pipe.model._move_resident("cuda")
        return out

    def staged_export(*args, **kwargs):
        pipe.model._move_resident("cpu")
        torch.cuda.empty_cache()
        pipe.vae.to("cuda")
        out = orig_export(*args, **kwargs)
        pipe.vae.to("cpu")
        torch.cuda.empty_cache()
        return out

    pipe.encode_cond = staged_encode_cond
    pipe._export = staged_export

    for name, _, _ in pending:
        rgba_path = os.path.join(WORK_DIR, f"{name}_rgba.png")
        shape_out = os.path.join(WORK_DIR, f"{name}_shape.glb")
        img = Image.open(rgba_path).convert("RGBA")

        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

        print(f"[shape] Generating {name} (steps={steps}, octree={octree_res})...", flush=True)
        t0 = time.time()
        gen = torch.Generator(device="cuda").manual_seed(12345)
        mesh = pipe(
            image=img,
            num_inference_steps=steps,
            guidance_scale=5.0,
            generator=gen,
            octree_resolution=octree_res,
            num_chunks=8000,
            mc_algo="mc",
            enable_pbar=False,
        )[0]
        dt = time.time() - t0
        peak_gb = torch.cuda.max_memory_allocated() / (1024 ** 3)
        mesh.export(shape_out)

        m = metrics.setdefault(name, {})
        m["shape_time_s"] = round(dt, 2)
        m["shape_peak_vram_gb"] = round(peak_gb, 3)
        m["shape_vertices"] = int(len(mesh.vertices))
        m["shape_faces"] = int(len(mesh.faces))
        save_metrics(metrics)
        print(
            f"[shape] {name}: done in {dt:.2f}s | peak_vram={peak_gb:.2f} GB | "
            f"verts={len(mesh.vertices)} faces={len(mesh.faces)}",
            flush=True,
        )

    del pipe
    gc.collect()
    torch.cuda.empty_cache()
    print("[shape] Unloaded Shape pipeline cleanly.", flush=True)


def inspect_glb(glb_path):
    loaded = trimesh.load(glb_path)
    if isinstance(loaded, trimesh.Scene):
        meshes = list(loaded.geometry.values())
    else:
        meshes = [loaded]
    verts = sum(len(m.vertices) for m in meshes)
    faces = sum(len(m.faces) for m in meshes)
    has_albedo = False
    has_mr = False
    albedo_res = None
    mr_res = None
    for m in meshes:
        mat = getattr(m.visual, "material", None)
        if mat is not None:
            bc = getattr(mat, "baseColorTexture", None)
            mr = getattr(mat, "metallicRoughnessTexture", None)
            if bc is not None:
                has_albedo = True
                albedo_res = list(bc.size)
            if mr is not None:
                has_mr = True
                mr_res = list(mr.size)
    return {
        "vertices": int(verts),
        "faces": int(faces),
        "has_albedo": has_albedo,
        "albedo_res": albedo_res,
        "has_metallic_roughness": has_mr,
        "mr_res": mr_res,
        "file_size_mb": round(os.path.getsize(glb_path) / (1024 * 1024), 2),
    }


def run_paint(metrics, max_num_view=6, resolution=512, force=False):
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(WORK_DIR, exist_ok=True)
    pending = [
        t for t in TARGETS
        if force or not os.path.exists(os.path.join(OUT_DIR, t[2]))
    ]
    if not pending:
        print("[paint] All 4 painted GLBs already exist; skipping paint stage.", flush=True)
        return

    from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

    print(f"[paint] Loading Hunyuan3D-2.1 Paint PBR (views={max_num_view}, res={resolution})...", flush=True)
    t_load = time.time()
    conf = Hunyuan3DPaintConfig(max_num_view, resolution)
    conf.multiview_pretrained_path = os.path.join(ROOT, "models", "Hunyuan3D-2.1")
    conf.dino_ckpt_path = os.path.join(ROOT, "models", "dinov2-giant")
    conf.realesrgan_ckpt_path = os.path.join(ROOT, "hy3dpaint", "ckpt", "RealESRGAN_x4plus.pth")
    conf.multiview_cfg_path = os.path.join(ROOT, "hy3dpaint", "cfgs", "hunyuan-paint-pbr.yaml")
    conf.custom_pipeline = os.path.join(ROOT, "hy3dpaint", "hunyuanpaintpbr")
    paint_pipe = Hunyuan3DPaintPipeline(conf)
    print(f"[paint] Loaded in {time.time() - t_load:.2f}s", flush=True)

    for name, _, out_glb_name in pending:
        rgba_path = os.path.join(WORK_DIR, f"{name}_rgba.png")
        shape_glb = os.path.join(WORK_DIR, f"{name}_shape.glb")
        obj_out = os.path.join(WORK_DIR, f"{name}_painted.obj")
        final_glb = os.path.join(OUT_DIR, out_glb_name)

        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

        print(f"[paint] Painting PBR textures for {name}...", flush=True)
        t0 = time.time()
        paint_pipe(
            mesh_path=shape_glb,
            image_path=rgba_path,
            output_mesh_path=obj_out,
            use_remesh=True,
            save_glb=True,
        )
        temp_glb = obj_out.replace(".obj", ".glb")
        if os.path.exists(final_glb):
            os.remove(final_glb)
        os.replace(temp_glb, final_glb)
        dt = time.time() - t0
        peak_gb = torch.cuda.max_memory_allocated() / (1024 ** 3)

        info = inspect_glb(final_glb)
        m = metrics.setdefault(name, {})
        m["paint_time_s"] = round(dt, 2)
        m["paint_peak_vram_gb"] = round(peak_gb, 3)
        m["total_time_s"] = round(m.get("shape_time_s", 0.0) + dt, 2)
        m["peak_vram_gb"] = round(max(m.get("shape_peak_vram_gb", 0.0), peak_gb), 3)
        m["pbr_success"] = bool(info["has_albedo"] and info["has_metallic_roughness"])
        m["output_glb"] = final_glb
        m.update(info)
        save_metrics(metrics)
        print(
            f"[paint] {name}: done in {dt:.2f}s | peak_vram={peak_gb:.2f} GB | "
            f"PBR={m['pbr_success']} | albedo={info['albedo_res']} mr={info['mr_res']} | "
            f"faces={info['faces']} size={info['file_size_mb']} MB",
            flush=True,
        )

    del paint_pipe
    gc.collect()
    torch.cuda.empty_cache()
    print("[paint] Unloaded Paint PBR pipeline cleanly.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["rembg", "shape", "paint", "all"], default="all")
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--octree-res", type=int, default=384)
    parser.add_argument("--resident-blocks", type=int, default=12)
    parser.add_argument("--views", type=int, default=6)
    parser.add_argument("--paint-res", type=int, default=512)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    metrics = load_metrics()
    if args.stage in ("rembg", "all"):
        run_rembg(metrics)
    if args.stage in ("shape", "all"):
        run_shape(
            metrics,
            steps=args.steps,
            octree_res=args.octree_res,
            resident_blocks=args.resident_blocks,
            force=args.force,
        )
    if args.stage in ("paint", "all"):
        run_paint(
            metrics,
            max_num_view=args.views,
            resolution=args.paint_res,
            force=args.force,
        )
    print("\n=== FINAL METRICS ===", flush=True)
    print(json.dumps(load_metrics(), indent=2), flush=True)


if __name__ == "__main__":
    main()
