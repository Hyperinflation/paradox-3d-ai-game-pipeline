# 01 — Windows'ta 8 GB VRAM ile Sıfır MSVC / Sıfır CUDA Toolkit Kullanarak Hunyuan3D 2.1 & PartCrafter Çalıştırma Rehberi

Bu rehber, **Visual Studio C++ Build Tools (MSVC)** ve **NVIDIA CUDA Toolkit (`nvcc`)** kurulu olmayan bir Windows 11 dizüstü bilgisayarda (**RTX 5070 Laptop — 8 GB VRAM, PyTorch 2.11+cu128**) hem **Tencent Hunyuan3D 2.1 (Shape + 2K PBR Paint)** hem de **PartCrafter (6-parça)** modellerini birebir nasıl ayağa kaldırdığımızı adım adım anlatır.

---

## 1. Neden Standart Kurulum Windows + 8 GB VRAM'de Patlar?

Hunyuan3D 2.1 resmi deposu kurulumda 4 ana engele takılır:

| Engel | Standart Hata | Bizim Çözümümüz (Yamada Dahil) |
| :--- | :--- | :--- |
| **`custom_rasterizer` C++/CUDA derlemesi** | `cl.exe` (MSVC) ve `nvcc` ister; yoksa `setup.py` patlar. | **CuPy (`cupy-cuda12x`) + NVRTC JIT:** `rasterizer_gpu.cu` doğrudan çalışma zamanında GPU üzerinde JIT derlenir (`render.py` yaması). Sıfır MSVC, sıfır `nvcc`! |
| **`meshVerticeInpaint` C++ modülü** | `mesh_inpaint_processor` Cython/pybind11 derlemesi ister. | **Saf Python + SciPy Sparse (`spsolve`):** [mesh_inpaint_processor.py](../tools/hunyuan21_8gb/mesh_inpaint_processor.py) ile Laplacian inpainting 1:1 matematiksel eşdeğerlikle çözülür. |
| **`basicsr` / `RealESRGAN` uyumsuzluğu** | Yeni `torchvision >= 0.20` ile `functional_tensor` import hatası verir. | **`spandrel` + Tiled `RealESRGAN_x4plus`:** Tiled 4× süper çözünürlük ile VRAM taşmadan 512px → 2048px UV haritası üretilir. |
| **HuggingFace Xet indirme takılması & 8 GB OOM** | Büyük `.safetensors` dosyaları %30–60 arası sessizce donar; Paint aşaması ~18 GB VRAM ister. | `HF_HUB_DISABLE_XET=1` + HTTP `Range` kaldığı yerden devam eden [download_weights.py](../tools/hunyuan21_8gb/download_weights.py) ve katman bazlı **CPU Block Offload** (Shape pik **2.86 GB**, Paint pik **6.08–7.48 GB**). |

---

## 2. Hunyuan3D 2.1 — Adım Adım Kurulum (Windows 8 GB VRAM)

### Adım 1: Resmi Depoyu Klonla ve Tam Uyumlu Commit'e Geç
```powershell
git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git C:\Hunyuan3D_21
cd C:\Hunyuan3D_21
git checkout 82920d643c0dc2f7bfd7255f45f62d386edfe60c
```

### Adım 2: Yalıtılmış Python 3.11 Sanal Ortamı Kur
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install --upgrade pip
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
pip install cupy-cuda12x spandrel scipy trimesh pymeshlab xatlas rembg onnxruntime pillow diffusers transformers accelerate safetensors einops omegaconf opencv-python requests
```

### Adım 3: Bizim Windows 8 GB Yamamızı ve Runner Scriptlerimizi Uygula
Bu deponun içindeki `tools/hunyuan21_8gb/` dosyalarını kullan:
```powershell
git apply "<REPO_YOLU>\tools\hunyuan21_8gb\hunyuan3d_21_windows_8gb.patch"
Copy-Item "<REPO_YOLU>\tools\hunyuan21_8gb\mesh_inpaint_processor.py" ".\hy3dpaint\DifferentiableRenderer\mesh_inpaint_processor.py" -Force
Copy-Item "<REPO_YOLU>\tools\hunyuan21_8gb\download_weights.py" ".\download_weights.py" -Force
Copy-Item "<REPO_YOLU>\tools\hunyuan21_8gb\run_benchmark.py" ".\run_benchmark.py" -Force
```

### Adım 4: Ağırlıkları Kesintisiz İndir ve Benchmark'ı Çalıştır
```powershell
$env:HF_HUB_DISABLE_XET = "1"
.\.venv\Scripts\python.exe download_weights.py
.\.venv\Scripts\python.exe run_benchmark.py
```

### Ölçülen 8 GB VRAM Performansı (RTX 5070 Laptop)
- **Shape (`octree_resolution=384`, `num_chunks=8000`):** Pik **2.86 GB VRAM**, 295–457 sn/model.
- **Paint (6 görüş @ 512px → RealESRGAN 4× → 2048px Albedo + Metallic/Roughness):** Pik **6.08–7.48 GB VRAM**, 154–362 sn/model.
- **Çıktı:** 40,000 üçgen tam PBR GLB (`3.30–8.03 MB`).

> **RTX 3090 (24 GB) Kullananlar İçin Hızlandırma:** `run_benchmark.py` içinde CPU block offload'ı kapatıp `octree_resolution=512`, `max_num_view=8`, `render_size=2048` (veya `4096`) yapın; ancak Shape bittikten sonra `del shape_pipeline; gc.collect(); torch.cuda.empty_cache()` çağırarak Paint aşamasına **temiz 24 GB VRAM** bırakın. Süre **~10 dakikadan ~1.2 dakikaya** düşer.

---

## 3. PartCrafter — Adım Adım Kurulum (Windows 8 GB VRAM)

PartCrafter tek bir görselden 6 bağımsız 3D alt-parça üretir ve `fp16 + enable_model_cpu_offload()` ile yalnızca **3.88 GB VRAM** kullanır.

```powershell
git clone https://github.com/wgsxm/PartCrafter.git C:\PartCrafter
cd C:\PartCrafter
git checkout 3d773bf02fad51c7ab31a5615573fec93b287b30

py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install diffusers transformers accelerate safetensors trimesh scikit-image scipy einops omegaconf pillow rembg onnxruntime

git apply "<REPO_YOLU>\tools\partcrafter_8gb\partcrafter_windows_8gb.patch"
Copy-Item "<REPO_YOLU>\tools\partcrafter_8gb\run_benchmark_partcrafter.py" ".\run_benchmark_partcrafter.py" -Force
.\.venv\Scripts\python.exe run_benchmark_partcrafter.py
```

### PartCrafter Yama Özeti (`partcrafter_windows_8gb.patch`)
1. `fp16` karma duyarlılık ve `enable_model_cpu_offload()` desteği (8 GB VRAM'de **3.88 GB** pik bellek).
2. Windows'ta PyTorch `flash_attn` gereksinimi olmadan yerleşik **PyTorch SDPA (`scaled_dot_product_attention`)** fallback.
3. Her bir alt parçayı hem tek bir çok-düğümlü GLB (`part_00`..`part_05`) hem de ayrı `*_parts/part_XX.glb` dosyaları olarak dışa aktarma + bbox/üçgen/bileşen metrik JSON raporu.
