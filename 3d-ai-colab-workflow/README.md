# 3D AI Üretim İş Akışı (Google Colab Pro — TRELLIS.2 & Hunyuan3D 2.1)

Herhangi bir 2B konsept görselden (tekil veya toplu) Google Colab Pro GPU’ları (**A100 / L4 / G4**) üzerinde yüksek kaliteli PBR dokulu `.glb` 3B modeller üretmek için **genel amaçlı** iş akışı.

> **Neden iki ayrı notebook?** TRELLIS.2 (`o_voxel`, `flash-attn`, `nvdiffrast`) ve Hunyuan3D 2.1 (`custom_rasterizer`, `DifferentiableRenderer`, `diffusers`) farklı CUDA/Python bağımlılıkları kullandığı için iki temiz notebook’a ayrılmıştır; ancak ikisi de **aynı `input_images/` ve `outputs/`** klasör yapısını paylaşır.

## Klasör Yapısı

- `trellis2_colab_workflow.ipynb` — **Microsoft TRELLIS.2-4B (O-Voxel)** toplu Image-to-3D hattı (`1536_cascade` + 4K PBR @ A100/G4; `1024_cascade` + 2K PBR @ L4).
- `hunyuan3d_21_colab_workflow.ipynb` — **Tencent Hunyuan3D 2.1 (Shape + Full PBR Paint)** toplu Image-to-3D hattı (`octree=512` + 8 görüş PBR @ A100/G4; aşamalı sıfır-OOM `octree=384` + 6 görüş @ L4).
- `input_images/` — İşlemek istediğiniz 2B görselleri (`.png`, `.jpg`, `.webp`) buraya yükleyin.
- `outputs/` — Üretilen `.glb` modelleri ve `*_metrics.json` zaman/VRAM/poligon raporları `outputs/trellis2/` ve `outputs/hunyuan21/` altına kaydedilir.

## Hızlı Kullanım

1. Görsellerinizi Google Drive’daki `Drive'ım/3d-ai-colab-workflow/input_images/` klasörüne atın.
2. İlgili notebook’u Google Colab’da açın ve **A100 GPU** (veya **L4 GPU**) seçin.
3. Hücreleri sırayla çalıştırın; Hugging Face ağırlıkları Drive’daki `.hf_cache/` içinde önbelleklenir ve çıktılar doğrudan `outputs/` altına kaydedilir.
