import argparse
import os
import shutil
import sys
import time
import requests

MODELS_ROOT = r"C:\Hunyuan3D_21\models"
HY21_DIR = os.path.join(MODELS_ROOT, "Hunyuan3D-2.1")
DINO_DIR = os.path.join(MODELS_ROOT, "dinov2-giant")
HF_BLOBS = os.path.expanduser(r"~\.cache\huggingface\hub\models--tencent--Hunyuan3D-2.1\blobs")

SALVAGE_MAP = {
    "6b519fc7242f78e9b5f47ea4d55668fe3d944a2d27332f4ca68d29a6ff603f5e.incomplete": os.path.join(
        HY21_DIR, "hunyuan3d-dit-v2-1", "model.fp16.ckpt"
    ),
    "675a1b5cd0098b2002637c443946529c03c5cd54427f40245263350feb3dd5b8.incomplete": os.path.join(
        HY21_DIR, "hunyuan3d-paintpbr-v2-1", "unet", "diffusion_pytorch_model.bin"
    ),
}

SHAPE_FILES = [
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-dit-v2-1/config.yaml", 2078),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-dit-v2-1/model.fp16.ckpt", 7366389768),
]

PAINT_FILES = [
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/model_index.json", 617),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/feature_extractor/preprocessor_config.json", 342),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/scheduler/scheduler_config.json", 387),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/tokenizer/merges.txt", 524619),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/tokenizer/special_tokens_map.json", 460),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/tokenizer/tokenizer_config.json", 807),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/tokenizer/vocab.json", 1059962),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/vae/config.json", 553),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/vae/diffusion_pytorch_model.bin", 334707217),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/unet/config.json", 911),
    ("tencent/Hunyuan3D-2.1", "hunyuan3d-paintpbr-v2-1/unet/diffusion_pytorch_model.bin", 3925293863),
    ("facebook/dinov2-giant", "config.json", 548),
    ("facebook/dinov2-giant", "preprocessor_config.json", 436),
    ("facebook/dinov2-giant", "model.safetensors", 4546005432),
]


def salvage_incomplete():
    for blob_name, final_dst in SALVAGE_MAP.items():
        src = os.path.join(HF_BLOBS, blob_name)
        part_dst = final_dst + ".part"
        if os.path.exists(final_dst):
            continue
        if os.path.exists(src) and not os.path.exists(part_dst):
            os.makedirs(os.path.dirname(final_dst), exist_ok=True)
            sz = os.path.getsize(src)
            print(f"[salvage] Moving {blob_name} ({sz / 1e9:.3f} GB) -> {part_dst}", flush=True)
            shutil.move(src, part_dst)


def download_one(repo, rel_path, expected_size):
    base_dir = HY21_DIR if repo == "tencent/Hunyuan3D-2.1" else DINO_DIR
    dst = os.path.join(base_dir, *rel_path.split("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)

    if os.path.exists(dst) and os.path.getsize(dst) == expected_size:
        print(f"[skip] {repo}/{rel_path} already complete ({expected_size / 1e6:.1f} MB)", flush=True)
        return

    part = dst + ".part"
    url = f"https://huggingface.co/{repo}/resolve/main/{rel_path}"
    chunk_size = 4 * 1024 * 1024  # 4 MB
    last_log_bytes = 0
    attempt = 0

    while True:
        pos = os.path.getsize(part) if os.path.exists(part) else 0
        if pos == expected_size:
            os.replace(part, dst)
            print(f"[done] {repo}/{rel_path} ({expected_size / 1e6:.1f} MB)", flush=True)
            return
        if pos > expected_size:
            print(f"[warn] {part} larger than expected ({pos} > {expected_size}); restarting", flush=True)
            os.remove(part)
            pos = 0

        attempt += 1
        headers = {"User-Agent": "hunyuan3d-downloader/1.0"}
        if pos > 0:
            headers["Range"] = f"bytes={pos}-"

        try:
            t_req = time.time()
            bytes_this_conn = 0
            with requests.get(url, headers=headers, stream=True, timeout=(15, 30), allow_redirects=True) as r:
                if pos > 0 and r.status_code == 200:
                    # Server ignored Range header; restart cleanly
                    pos = 0
                    mode = "wb"
                elif r.status_code in (200, 206):
                    mode = "ab" if pos > 0 else "wb"
                else:
                    raise RuntimeError(f"HTTP {r.status_code} for {url}")

                with open(part, mode) as f:
                    for chunk in r.iter_content(chunk_size=chunk_size):
                        if not chunk:
                            continue
                        f.write(chunk)
                        pos += len(chunk)
                        bytes_this_conn += len(chunk)
                        if expected_size >= 50_000_000 and (pos - last_log_bytes >= 100 * 1024 * 1024 or pos >= expected_size):
                            dt = max(time.time() - t_req, 1e-3)
                            mb_s = bytes_this_conn / dt / 1e6
                            pct = 100.0 * pos / expected_size
                            print(
                                f"[dl] {rel_path}: {pos / 1e9:.2f}/{expected_size / 1e9:.2f} GB "
                                f"({pct:.1f}%) @ {mb_s:.2f} MB/s",
                                flush=True,
                            )
                            last_log_bytes = pos

            if pos == expected_size:
                os.replace(part, dst)
                print(f"[done] {repo}/{rel_path} ({expected_size / 1e6:.1f} MB)", flush=True)
                return
            else:
                print(
                    f"[retry] {rel_path}: short read {pos}/{expected_size} (attempt {attempt}), resuming...",
                    flush=True,
                )
        except Exception as e:
            print(
                f"[retry] {rel_path} at {pos / 1e9:.2f} GB (attempt {attempt}): {type(e).__name__}: {e}",
                flush=True,
            )
            time.sleep(min(5, attempt))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--part", choices=["shape", "paint", "paintpbr", "dino", "all"], default="all")
    args = parser.parse_args()

    salvage_incomplete()
    if args.part in ("shape", "all"):
        print("=== Downloading SHAPE weights ===", flush=True)
        for repo, rel, sz in SHAPE_FILES:
            download_one(repo, rel, sz)
        print("[SHAPE_READY]", flush=True)
    if args.part in ("paintpbr", "paint", "all"):
        print("=== Downloading PAINT PBR weights ===", flush=True)
        for repo, rel, sz in PAINT_FILES:
            if repo == "tencent/Hunyuan3D-2.1":
                download_one(repo, rel, sz)
        print("[PAINTPBR_READY]", flush=True)
    if args.part in ("dino", "paint", "all"):
        print("=== Downloading DINOv2-giant weights ===", flush=True)
        for repo, rel, sz in PAINT_FILES:
            if repo == "facebook/dinov2-giant":
                download_one(repo, rel, sz)
        print("[DINO_READY]", flush=True)


if __name__ == "__main__":
    main()
