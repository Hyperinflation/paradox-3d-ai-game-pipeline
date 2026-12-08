"""
Resumable Downloader for Official Comfy-Org Wan 2.2 5B TI2V Models
into C:/ComfyUI_Trellis/models/
"""

import os
import sys
import urllib.request
from pathlib import Path

MODELS_ROOT = Path(r"C:\ComfyUI_Trellis\models")

FILES = [
    (
        "vae/wan2.2_vae.safetensors",
        "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors",
    ),
    (
        "text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    ),
    (
        "diffusion_models/wan2.2_ti2v_5B_fp16.safetensors",
        "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors",
    ),
]


def download_with_resume(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")

    # Query total size via HEAD
    req_head = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req_head, timeout=30) as resp:
        total = int(resp.headers.get("Content-Length", 0))

    if dest.exists() and total > 0 and dest.stat().st_size == total:
        print(f"[SKIP] Already downloaded: {dest.name} ({total / 1e9:.2f} GB)")
        return

    existing = part.stat().st_size if part.exists() else 0
    if total > 0 and existing == total:
        part.rename(dest)
        print(f"[DONE] Finalized: {dest.name}")
        return

    headers = {"User-Agent": "Mozilla/5.0"}
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"
        print(f"[RESUME] {dest.name} from {existing / 1e9:.2f} / {total / 1e9:.2f} GB")
    else:
        print(f"[DOWNLOAD] {dest.name} ({total / 1e9:.2f} GB)...")

    req = urllib.request.Request(url, headers=headers)
    mode = "ab" if existing > 0 else "wb"
    downloaded = existing
    last_pct = -1

    with urllib.request.urlopen(req, timeout=60) as resp, open(part, mode) as f:
        while True:
            chunk = resp.read(4 * 1024 * 1024)  # 4 MB chunks
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = int(downloaded * 100 / total)
                if pct >= last_pct + 10:
                    last_pct = pct
                    print(f"  {dest.name}: {pct}% ({downloaded / 1e9:.2f}/{total / 1e9:.2f} GB)", flush=True)

    if total > 0 and part.stat().st_size != total:
        raise RuntimeError(f"Incomplete download for {dest.name}: {part.stat().st_size} != {total}")

    part.rename(dest)
    print(f"[OK] Saved {dest} ({dest.stat().st_size / 1e9:.2f} GB)", flush=True)


def main():
    for rel, url in FILES:
        download_with_resume(url, MODELS_ROOT / rel)
    print("[ALL WAN 2.2 5B MODELS READY!]")


if __name__ == "__main__":
    main()
