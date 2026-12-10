# 05 — Google Colab Pro (A100-80GB & L4-24GB) Bulut 3D AI Modelleme & 4K Stüdyo Hattı Rehberi

Bu rehber, yerel 8 GB VRAM donanımının ötesine geçerek **Google Colab Pro** bulut GPU'ları (**NVIDIA A100-SXM4-80GB** ve **NVIDIA L4-24GB**) üzerinde uçtan uca açık kaynak 3B modelleme hattının (**Hunyuan3D 2.1 `512³` Shape + 6-Görüş PBR Paint**, **PartCrafter 6-Parça**, **Blender 4.5.9 LTS Headless QuadriFlow + 4K 4-Kanal Bake + Matte** ve **TRELLIS.2 Colab Teşhisi**) nasıl çalıştırıldığını, gerçek Python 3.13 / CUDA 13.0 / `transformers 5.x` uyumluluk çözümlerini ve yerel **RTX 5070 Cycles OPTIX** stüdyo kıyaslama sonuçlarını belgeler.

![Colab 4K Genel Özet Paftası](images/colab_4k_overview_all_5_models.png)

---

## 1. Mimari & Hibrit Bulut / Yerel İş Bölümü

Bulut işlem birimlerini (Colab Compute Units) boşa harcamamak için ağır difüzyon/geometri üretimi Colab GPU'larında, final vitrin renderları ve görsel kalite denetimi ise yerel **RTX 5070 Cycles OPTIX** üzerinde (**0 birim**) gerçekleştirildi:

```mermaid
flowchart LR
    A["2D Konsept Görselleri\n(5 Referans PNG)"] --> B1["Hunyuan3D 2.1 Shape\nColab A100-80GB\noctree=512³, ~57 sn/model"]
    B1 --> B2["Hunyuan3D 2.1 PBR Paint\nColab L4-24GB\n6-Görüş 2K PBR, ~103 sn/model"]
    B2 --> C["BLOK B: Headless Blender 4.5.9\nQuadriFlow ~11K Pure Quad\n+ 4K 4-Kanal Bake + Matte"]
    A --> D["PartCrafter (6-Parça)\nColab A100-80GB\nfp16 Subprocess, ~52 sn/model"]
    C --> E["Yerel RTX 5070 + Blender 5.3\nCycles OPTIX 50-Kare Stüdyo Render\n& Otomatik Pafta (0 Birim)"]
    D --> E
```

---

## 2. Kantitatif Bulut Benchmark Sonuçları (A100-80GB + L4-24GB)

Tüm ham ölçümler [docs/metrics/colab_a100_l4/](metrics/colab_a100_l4/) altında arşivlenmiştir.

| Varlık | Hunyuan 2.1 Shape (`512³`, A100) | Hunyuan 2.1 Paint (`2K`, L4) | BLOK B Stüdyo (`4K` Bake + Matte) | PartCrafter (`6-Parça`, A100) |
| :--- | :---: | :---: | :---: | :---: |
| **Kapitone Koltuk** (`armchair_body`) | 57.7 sn · 8.65 GB · 2.18M yüz | 105.7 sn · 10.52 GB · 40K tri (6.86 MB) | **10.988 Pure Quad** · 4096px 4-Ch (22.80 MB) | 56.4 sn · 6/6 parça · 3.56M tri (67.91 MB) |
| **Dale Karakteri** (`dale_full_apose_nano`) | 56.7 sn · 8.65 GB · 649K yüz | 95.9 sn · 10.62 GB · 40K tri (5.78 MB) | **11.374 Pure Quad** · 4096px 4-Ch (22.98 MB) | 47.8 sn · 6/6 parça · 669K tri (12.76 MB) |
| **Çalışma Sandalyesi** (`desk_chair`) | 57.1 sn · 8.65 GB · 1.10M yüz | 101.0 sn · 10.68 GB · 40K tri (6.42 MB) | **11.590 Pure Quad** · 4096px 4-Ch (23.97 MB) | 48.8 sn · 6/6 parça · 1.42M tri (27.10 MB) |
| **Mr. Crow Başı** (`mr_crow_part_head_nano`) | 56.9 sn · 8.65 GB · 987K yüz | 95.4 sn · 10.78 GB · 40K tri (3.47 MB) | **12.177 Pure Quad** · 4096px 4-Ch (16.03 MB) | 49.0 sn · 6/6 parça · 943K tri (17.99 MB) |
| **Vintage Daktilo** (`typewriter_body`) | 58.2 sn · 8.65 GB · 2.53M yüz | 119.8 sn · 10.70 GB · 40K tri (8.00 MB) | **11.389 Pure Quad** · 4096px 4-Ch (28.61 MB) | 57.7 sn · 6/6 parça · 4.02M tri (76.77 MB) |

### Donanım Hız Kazancı (Yerel RTX 5070 8 GB vs Colab Pro A100/L4)

| Aşama | RTX 5070 Laptop (8 GB Offload) | Colab Pro (A100 / L4, 0 Offload) | Hızlanma |
| :--- | :---: | :---: | :---: |
| **Hunyuan3D 2.1 Shape** | ~300–457 sn (`octree=384³`) | **~57 sn** (`octree=512³`, A100) | **~6–8× daha hızlı + daha yüksek çözünürlük** |
| **Hunyuan3D 2.1 Paint** | ~155–362 sn (2K PBR, offload) | **~95–120 sn** (2K PBR, L4 `~4.82 birim/saat`) | **~2–3× daha hızlı** |
| **PartCrafter (6-Parça)** | ~281–315 sn (CPU offload) | **~48–58 sn** (A100 Full GPU) | **~5.5× daha hızlı** |
| **50-Kare Stüdyo Render** | **~127 sn (0 Colab birimi!)** | Bulutta gereksiz birim tüketimi | **Yerel RTX 5070 OPTIX net kazanan** |

---

## 3. Varlık Bazlı 4K Stüdyo Kıyaslama Paftaları

Her paftada **2D Konsept → Hunyuan3D 2.1 Ham (2K) → BLOK B Stüdyo (Pure Quad + 4K Bake + Matte) → PartCrafter (6-Parça Patlatılmış/Birleşik) → Ham Üçgen Ağı vs Pure-Quad Ağı → Arka 3/4** ve **TRELLIS.2 Colab Teşhisi** tek karede karşılaştırılmıştır:

### 3.1 Kapitone Koltuk (`armchair_body`)
![Compare Armchair Colab 4K](images/colab_4k_compare_armchair_body.png)

### 3.2 Dale Karakteri (`dale_full_apose_nano`)
![Compare Dale Colab 4K](images/colab_4k_compare_dale_full_apose_nano.png)

### 3.3 Çalışma Sandalyesi (`desk_chair`)
![Compare Desk Chair Colab 4K](images/colab_4k_compare_desk_chair.png)

### 3.4 Mr. Crow Başı (`mr_crow_part_head_nano`)
![Compare Mr Crow Colab 4K](images/colab_4k_compare_mr_crow_part_head_nano.png)

### 3.5 Vintage Daktilo (`typewriter_body`)
![Compare Typewriter Colab 4K](images/colab_4k_compare_typewriter_body.png)

---

## 4. Colab (Ubuntu 24.04 · Python 3.13 · CUDA 13.0 · `transformers 5.x`) Teknik Çözüm Günlüğü

Google Colab'ın en güncel çalışma zamanında karşılaşılan gerçek kırılmalar ve uygulanan kesin çözümler:

### A) Hunyuan3D 2.1 (`A100 Shape` + `L4 Paint`)
1. **Hızlı Klonlama:** Büyük LFS örnek dosyalarının klonlamayı dondurmasını önlemek için `GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1`.
2. **Python 3.13 Paket Uyumsuzluğu:** `requirements.txt` içindeki sabit `numpy==1.24.4` / `basicsr==1.4.2` atlandı; `custom_rasterizer/setup.py` `-std=c++20` ile derlendi, süper çözünürlük için `spandrel` tiled fp16 `RealESRGAN_x4plus` kullanıldı.
3. **`transformers 5.x` `SingleImageEncoder` Anahtar Uyuşmazlığı:** `hy3dshape/pipelines.py` içinde checkpoint yüklenirken `.attention.attention.{query,key,value}` → `.attention.{q,k,v}_proj` ve `.attention.output.dense.` → `.attention.o_proj.` yeniden eşlendi.
4. **L4 Paint Dörtlü Yama:**
   - `mesh_utils.py` içindeki `import bpy` bağımlılığı `trimesh` tabanlı saf PBR GLB paketleyiciyle değiştirildi.
   - `InPaint Function CAN NOT BE Imported` hatası saf NumPy/SciPy `mesh_inpaint_processor.py` ile çözüldü.
   - Eksik `pytorch-lightning` ve `fast-simplification` eklendi.
   - `RuntimeError: mat1 and mat2 must have the same dtype (Half vs Float)` hatası `mv.pipeline.to(device="cuda", dtype=torch.float16)` ve `mv.dino_v2.to(device="cuda", dtype=torch.float16)` ile giderildi.

### B) PartCrafter (`A100 6-Parça`)
1. **`src` Paket Gölgeleme:** `PartCrafter/src/__init__.py` oluşturulup `sys.path.insert(0, ...)` ile modül önceliği sağlandı.
2. **Modern `diffusers` Özel Bileşen Yükleme:** `from_pretrained` öncesi `src.schedulers.scheduling_rectified_flow`, `src.models.transformers.partcrafter_transformer` ve `src.models.autoencoders.autoencoder_kl_triposg` açıkça import edildi.
3. **`bfloat16` Boş Sahne / CUDA Assert Hatası:** NumPy marching cubes `bfloat16` tensörleri reddettiğinden izole alt süreçte (`python3`) **`dtype=torch.float16`** kullanılarak 5/5 modelde `6/6` temiz parça alındı.

### C) Blender 4.5.9 LTS Headless BLOK B (`Pure Quad + 4K Bake`)
1. **glTF Export Parametre Değişikliği:** Blender 4.5'te `export_image_format="PNG"` geçersizdir (`AUTO | JPEG | WEBP | NONE`). `export_image_format="AUTO"` kullanılarak PNG dokular kayıpsız gömüldü.
2. **Metalik Yüzey Bake Notu (Daktilo Bulgusu):** Cycles `DIFFUSE` bake işlemi `Metallic = 1.0` yüzeyleri siyaha yakın pişirir (daktilo pirinç tuşlarında gözlendi). Metalik objelerde Diffuse bake öncesi `Metallic` geçici olarak `0.0` çekilip Albedo temiz pişirilmeli, ardından orijinal `Metallic` haritası geri bağlanmalıdır.

### D) TRELLIS.2 Colab `cu130 / mslk` Voksel Gürültüsü Teşhisi
- Görsel kalite kontrolü, Colab'da `Python 3.13 + CUDA 13.0 (cu130) + transformers 5.x + mslk/xformers + C++20 yamalı FlexGEMM` yığınıyla üretilen 5/5 TRELLIS.2 çıktısının doğru 4K renk paletine rağmen parçalanmış voksel gürültüsü ürettiğini ortaya koydu (paftaların 5. sütunu).
- **Öneri:** TRELLIS.2 için yerel RTX 5070 (8 GB, ~1 dk/model, sabit `cu128` ortamı, 0 birim) kullanılması; Colab Pro A100/L4 bütçesinin ise yüksek hızlı **Hunyuan3D 2.1 + PartCrafter** üretimine ayrılması en verimli stratejidir.

---

## 5. YouTube & Oyun Üretimi İçin 2K vs 4K Karar Rehberi

Paftalar incelendiğinde asıl görsel sıçramanın yalnızca piksel sayısından değil, **BLOK B (`QuadriFlow Pure Quad + Matte Roughness + Normal Bake`)** aşamasından geldiği açıkça görülüyor:

| Senaryo | Önerilen Çözünürlük | Neden? |
| :--- | :---: | :--- |
| **Oda eşyaları, orta/geniş plan sahneler (işlerin %80'i)** | **2K (`2048px`)** + BLOK B | YouTube sıkıştırmasında (VP9/AV1) 4K ile ayırt edilemez; **4× küçük dosya**, **4× az VRAM**, **3× hızlı bake**. |
| **Başrol karakter yüzü/eli, yakın çekim (close-up), thumbnail** | **4K (`4096px`)** + BLOK B | Kamera yakınlaştığında dikiş, gözenek, metal detay ve Normal Map kırılmadan kalır. |
| **Uzak arka plan prop'ları** | **1K (`1024px`)** | 50+ objelik sahnelerde 8 GB VRAM bütçesini korur. |

---

## 6. İlgili Notebook ve Scriptler

- **Colab Notebook'ları:** [3d-ai-colab-workflow/hunyuan3d_21_colab_workflow.ipynb](../3d-ai-colab-workflow/hunyuan3d_21_colab_workflow.ipynb) · [3d-ai-colab-workflow/trellis2_colab_workflow.ipynb](../3d-ai-colab-workflow/trellis2_colab_workflow.ipynb)
- **Yerel RTX 5070 OPTIX Stüdyo Renderer:** [3d-ai-colab-workflow/scripts/render_4k_showcase.py](../3d-ai-colab-workflow/scripts/render_4k_showcase.py)
- **Otomatik Kıyaslama Pafta Oluşturucu:** [3d-ai-colab-workflow/scripts/compose_4k_sheets.py](../3d-ai-colab-workflow/scripts/compose_4k_sheets.py)
- **Bulut Ham Metrik JSON'ları:** [docs/metrics/colab_a100_l4/](metrics/colab_a100_l4/)
