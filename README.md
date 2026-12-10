# Paradox 3D — Açık Kaynak AI 3D Model Kıyaslaması, Blender Rigify/VFX & Godot 4 Mobil Oyun Rehberi

![Cinema Hero Showcase](docs/images/showcase_cinema_hero.jpg)

> **Uçtan uca öğretici mühendislik deposu:** Tek bir konsept görselden başlayıp **TRELLIS.2**, **Tencent Hunyuan3D 2.1** ve **PartCrafter** açık kaynak 3D modellerini aynı referans görsellerle kıyaslayan; ham üçgen (triangle-soup) AI çıktılarının **Blender 5.3 + QuadriFlow (%100 Quad) + 4K Cycles PBR Bake + Rigify + Dual Quaternion** ile oyun/sinema karakterine nasıl dönüştürüldüğünü, **2.39:1 sinematik VFX** ile nasıl renderlandığını ve **Godot 4.6 Mobile Vulkan** ile **Samsung Galaxy S24 FE (Android)** üzerinde 60 FPS nasıl çalıştırıldığını adım adım belgeleyen açık kaynak rehber.

---

## İçindekiler

1. [Proje Mimarisi & Uçtan Uca İş Akışı](#1-proje-mimarisi--uçtan-uca-iş-akışı)
2. [Açık Kaynak 3D Model Kıyaslaması (TRELLIS.2 vs Hunyuan3D 2.1 vs PartCrafter)](#2-açık-kaynak-3d-model-kıyaslaması)
3. [Retopo + 4K Matte Cycles Bake Etkisi (AI Parlaklığı Nasıl Yok Edilir?)](#3-retopo--4k-matte-cycles-bake-etkisi)
4. [PartCrafter Çok-Parçalı (Part-Level) Ayrıştırma Testi](#4-partcrafter-çok-parçalı-ayrıştırma-testi)
5. [Donanım Rehberi: RTX 5070 Laptop (8 GB VRAM) vs RTX 3090 (24 GB VRAM)](#5-donanım-rehberi-8-gb-vram-vs-rtx-3090-24-gb-vram)
6. [Sinematik VFX & Canlı Mobil Oyun Çıktıları](#6-sinematik-vfx--canlı-mobil-oyun-çıktıları)
7. [Derinlemesine Teknik Rehberler](#7-derinlemesine-teknik-rehberler)
8. [Depo Yapısı & Hızlı Başlangıç](#8-depo-yapısı--hızlı-başlangıç)

---

## 1. Proje Mimarisi & Uçtan Uca İş Akışı

```mermaid
flowchart LR
    A["2D Konsept Referanslar\n(assets_source/concepts)"] --> B1["TRELLIS.2 4B\n(O-Voxel, ~1 dk, MIT)"]
    A --> B2["Hunyuan3D 2.1\n(DiT 3.3B + 2K PBR, 8 GB Offload)"]
    A --> B3["PartCrafter\n(6-Parça DiT, 3.88 GB VRAM)"]

    B1 --> C["Blender 5.3 Studio Pipeline\nVoxelWeld -> QuadriFlow 100% Quad\n-> 4K Cycles PBR Bake"]
    B2 --> C

    C --> D["Rigify 50/50 + Dual Quaternion\n30-Kemik 5 Parmak + Oyuk Yaka"]
    D --> E1["Cinema VFX Pipeline\nCycles OPTIX Volumetrik Işık/Duman\nGPU Compositor + FFmpeg 2.39:1"]
    D --> E2["Godot 4.6 Mobile Vulkan\nGLB PNG Fix + 3D Envanter İkonları\nSamsung Galaxy S24 FE APK (ADB)"]
```

---

## 2. Açık Kaynak 3D Model Kıyaslaması

Tüm modeller **değiştirilmemiş aynı 5 referans konsept görseli** (`assets_source/concepts/`) ile, aynı **RTX 5070 Laptop (8 GB VRAM, Windows 11, PyTorch 2.11+cu128)** üzerinde ve birebir aynı **Blender 5.3 Cycles stüdyo 3-nokta aydınlatması + Turntable / Clay / Wireframe** kamerasıyla test edildi.

![Benchmark Input Concepts](docs/images/benchmark_input_concepts.jpg)

### 2.1 Kantitatif Benchmark Özeti (8 GB VRAM — RTX 5070 Laptop)

| Varlık (Asset) | Model | Süre (sn) | Pik VRAM | Ham Geometri | Çıktı Üçgen (Tris) | PBR Doku Çözünürlüğü | Dosya Boyutu | Kazanan / Not |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Armchair** (`armchair_body`) | **TRELLIS.2** (4B) | ~60s | ~7.4 GB | O-Voxel | ~11K | 1024×1024 PBR | ~2.1 MB | Hızlı, mat deri tonu iyi |
| **Armchair** (`armchair_body`) | **Hunyuan3D 2.1** | 666.8s (304.8s Shape + 362.0s Paint) | 2.86 GB Shape / 7.48 GB Paint | 1.23M tri (`octree=384`) | 40,000 | **2048×2048** Albedo + M/R | 6.50 MB | **Net Kazanan:** Kapitone düğmeler, pirinç çiviler, keskin kıvrımlar |
| **Typewriter** (`typewriter_body`) | **TRELLIS.2** (4B) | ~60s | ~7.4 GB | O-Voxel | ~12K | 1024×1024 PBR | ~2.4 MB | Genel form doğru ama tuşlar yumuşak |
| **Typewriter** (`typewriter_body`) | **Hunyuan3D 2.1** | 557.1s (295.9s Shape + 261.2s Paint) | 2.86 GB Shape / 7.42 GB Paint | 1.47M tri (`octree=384`) | 40,000 | **2048×2048** Albedo + M/R | 8.03 MB | **Net Kazanan:** Tek tek ayrılmış tuş halkaları, şaryo ve metal detaylar |
| **Mr. Crow Head** (`mr_crow_part_head`) | **TRELLIS.2** (4B) | ~55s | ~7.2 GB | O-Voxel | ~10K | 1024×1024 PBR | ~1.8 MB | Çok iyi mat tüy tonu |
| **Mr. Crow Head** (`mr_crow_part_head`) | **Hunyuan3D 2.1** | 486.3s (311.6s Shape + 174.8s Paint) | 2.86 GB Shape / 7.23 GB Paint | 526K tri (`octree=384`) | 40,000 | **2048×2048** Albedo + M/R | 3.30 MB | **Hafif Üstün:** Kil/tüy kabartısı ve gaga keskinliği daha net |
| **Dale Full A-Pose** (`dale_full_apose`) | **TRELLIS.2** (4B) | ~65s | ~7.5 GB | O-Voxel | ~12K | 1024×1024 PBR | ~2.3 MB | Hızlı, dengeli mat kumaş |
| **Dale Full A-Pose** (`dale_full_apose`) | **Hunyuan3D 2.1** | 611.1s (457.2s Shape + 154.0s Paint) | 2.86 GB Shape / 6.08 GB Paint | 363K tri (`octree=384`) | 40,000 | **2048×2048** Albedo + M/R | 5.84 MB | **Retopo+Bake sonrası Kazanan:** Tek parça temiz yaka/boyun ve keskin yüz |
| **Armchair / Typewriter / Chair** | **PartCrafter** (6-parça) | 281–315s | **3.88 GB** | 6-parça Marching Cubes | **1.12M – 4.26M** | Yok (Vertex Color) | 21–81 MB | Sadece parça ayırma Ar-Ge / referans amaçlı |

> Tüm ham ölçüm JSON dosyaları: [hunyuan21_metrics.json](docs/metrics/hunyuan21_metrics.json) ve [partcrafter_metrics.json](docs/metrics/partcrafter_metrics.json).

---

### 2.2 Yan Yana Stüdyo Kıyaslama Paftaları (TRELLIS.2 vs Hunyuan3D 2.1)

#### 1. Vintage Tufted Armchair (Koltuk) — Hunyuan3D 2.1 Açık Ara Kazanan
![Compare Armchair](docs/images/compare_armchair_body_trellis.2_vs_hunyuan3d_2.1.png)

#### 2. Antique Typewriter (Daktilo) — Hunyuan3D 2.1 Açık Ara Kazanan
![Compare Typewriter](docs/images/compare_typewriter_body_trellis.2_vs_hunyuan3d_2.1.png)

#### 3. Mr. Crow Head (Karakter Başı) — Hunyuan3D 2.1 Daha Keskin Kil & Tüy
![Compare Mr Crow Head](docs/images/compare_mr_crow_part_head_trellis.2_vs_hunyuan3d_2.1.png)

#### 4. Detective Dale Vandermeer Full A-Pose — Ham Çıktıda Parlaklık Sorunu (Aşağıda Çözüldü!)
![Compare Dale Full](docs/images/compare_dale_full_apose_trellis.2_vs_hunyuan3d_2.1.png)

---

## 3. Retopo + 4K Matte Cycles Bake Etkisi

Hunyuan3D 2.1'in ham GLB çıktılarında iki tipik problem vardır:
1. **40K üçgen (triangle-soup)** topoloji — doğrudan Rigify ile kemik ağırlıklandırmasına uygun değildir.
2. **Plastik/ıslak parlaklık (specular gloss)** — multi-view PBR tahmini bazen kumaş ve ciltte aşırı düşük roughness üretir.

Bizim **`QuadriFlow (%100 Pure Quad) + 4K Cycles PBR Matte Bake`** hattımız bunu **~37 saniyede** çözüyor:
- `dale_full_apose_hy21.glb` → **`16,172 üçgen` (%100 Quad, `0` non-manifold kenar, `2.97 MB`)** + 4K Diffuse/Normal/Roughness bake ile tüm plastik parlaklık kalkıyor, yüz ve yaka detayı korunuyor.

#### Dale Vandermeer: Ham Hunyuan3D 2.1 → %100 Quad + 4K Matte Bake
![Retopo Bake Dale](docs/images/retopo_bake_dale_full_apose_hy21_quad_4096.png)

#### Mr. Crow Head: Ham Hunyuan3D 2.1 → %100 Quad + 4K Matte Bake
![Retopo Bake Mr Crow](docs/images/retopo_bake_mr_crow_part_head_hy21_quad_4096.png)

---

## 4. PartCrafter Çok-Parçalı Ayrıştırma Testi

**PartCrafter**, tek bir 2D görüntüden objeyi doğrudan **bağımsız 3D alt parçalara (6 parça)** bölerek üreten açık kaynak bir DiT modelidir. 8 GB VRAM'de `fp16 + enable_model_cpu_offload()` ile yalnızca **3.88 GB VRAM** kullanarak çalıştırdık:

- **Başarılı olduğu yer:** `desk_chair` gibi basit geometrilerde dönen tekerlekli ayak, oturak, kolçaklar ve sırtlık temiz ayrışıyor.
- **Sınırları:** Dokusuz (untextured) `1.1M – 4.26M` üçgen marching-cubes çıktısı veriyor; karmaşık objelerde (`armchair`, `typewriter`) kabuk üst üste binmesi (shell overlap) ve havada yüzen mikro parçacıklar (confetti debris) oluşuyor. Üretimde doğrudan oyun asset'i yerine **parça ayrıştırma prototipi** olarak konumlanmalı.

| Desk Chair (Başarılı Ayrışma) | Armchair (Shell Overlap) | Typewriter (Eğik Şaryo & Debris) |
| :---: | :---: | :---: |
| ![Exploded Desk Chair](docs/images/exploded_desk_chair_partcrafter_vs_trellis2.png) | ![Exploded Armchair](docs/images/exploded_armchair_body_partcrafter_vs_trellis2.png) | ![Exploded Typewriter](docs/images/exploded_typewriter_body_partcrafter_vs_trellis2.png) |

---

## 5. Donanım Rehberi: 8 GB VRAM vs RTX 3090 (24 GB VRAM)

> **Kritik Mimari Not:** **RTX 3090 (Ampere `sm_86`)** donanımsal FP8 içermez (`fp16` / `bf16` kullanılmalı), ancak **24 GB VRAM + 936 GB/sn bellek bant genişliği** sayesinde **CPU offload olmadan** hem **Hunyuan3D 2.1** hem **TRELLIS.2** çok yüksek kalitede ve 6–8× daha hızlı çalışır.

### 5.1 Model & Ayar Karşılaştırma Tablosu (8 GB RTX 5070 Laptop vs 24 GB RTX 3090)

| Model / İş Akışı | RTX 5070 Laptop (8 GB VRAM) — Test Edilen Ayar | RTX 3090 (24 GB VRAM) — Önerilen Altın Ayar | 3090 Tahmini Süre | RTX 3090 Sınırı / Dikkat Edilmesi Gereken |
| :--- | :--- | :--- | :---: | :--- |
| **Hunyuan3D 2.1 (Shape + Paint)** | `octree=384³`, 6 view @ 512px → RealESRGAN 4× → 2048px UV, **Block CPU Offload** (`2.86 GB / 7.48 GB`), **8–11 dk/model** | **Sıralı (Sequential) GPU:** Shape (`octree=512³`, `fp16`, ~10 GB) → `empty_cache()` → Paint (**8–9 view** @ 512–768px → **4096px UV**, ~16–19 GB), **0 CPU Offload** | **~1.0 – 1.5 dk/model** | Shape (10 GB) + Paint (18 GB) **aynı anda** VRAM'de tutulamaz (28 GB > 24 GB → OOM). Sıralı yükleyip boşaltmak şart! |
| **TRELLIS.2 (4B O-Voxel)** | `512³` / `1024³` low-VRAM offload, 1024px PBR, **~1 dk/model** | **`1024³` Native FP16**, 2048px bake (~14–18 GB VRAM, 0 offload) | **~25 – 45 sn/model** | `1536³` çözünürlük 24 GB sınırında OOM riski taşır; tatlı nokta `1024³` + `2048px` dokudur. |
| **PartCrafter (Part-Level 3D)** | `fp16` + `enable_model_cpu_offload()`, 6 parça (`3.88 GB`), **~5 dk/model** | `fp16` Full GPU (0 offload), 6–8 parça (~8–10 GB VRAM) | **~35 – 60 sn/model** | VRAM değil model mimarisi (dokusuz marching cubes + ince mekanik detay kaybı) sınırdır. |
| **Hunyuan3D 2.1 + UltraShape 1.0** | 8 GB'da çok yavaş (çift offload) | **Hero Asset Altın Hattı:** HY2.1 Shape (`512³`) → UltraShape Refiner → HY2.1 Paint (8 view, 4K) → Blender QuadriFlow | **~2.5 – 3.5 dk/hero** | Hero karakterler ve yakın plan ana objeler için en yüksek açık kaynak kalite. |

### 5.2 RTX 3090 İçin Önerilen Hibrit Üretim Stratejisi

| Asset Türü | Önerilen İş Akışı (RTX 3090 — 24 GB) | Neden? |
| :--- | :--- | :--- |
| **Ana Karakterler & Hero Objeler** (Dale, Mr. Crow, Daktilo, Koltuk) | **Hunyuan3D 2.1** (`512³` Shape + 8-view Paint, sıralı GPU) → **Blender QuadriFlow %100 Quad + 4K Cycles Matte Bake** → Rigify | Keskin mikro detay, 0 plastik parlaklık, animasyona hazır saf quad topoloji |
| **Oda İçi 40+ Prop & Hızlı İterasyon** (Kitap, şişe, lamba, tablo, anahtar) | **TRELLIS.2 (`1024³` FP16)** → Blender Decimate/Clean → GLB PNG Fix | 30 sn/obje hızı + MIT lisansı + şeffaflık/açık yüzey desteği |
| **İnteraktif Parçalı Mobilya** (Açılan çekmece, dönen telefon kadranı, menteşeli tablo) | **Hibrit:** Ana gövde AI (HY2.1 / TRELLIS.2) + hareketli mekanizma **Blender Prosedürel Python** (`tools/asset_pipeline/procedural/`) | Gerçek pivot noktası, sıfır mesh çarpışması, 100% deterministik animasyon |

### 5.3 Google Colab Pro (A100-80GB & L4-24GB) Bulut 4K Modelleme Benchmark'ı

Aynı 5 konsept görselini **Google Colab Pro (A100-80GB + L4-24GB)** bulut makinelerinde de uçtan uca test edip (**Hunyuan3D 2.1 `512³` Shape ~57 sn + L4 6-Görüş 2K PBR Paint ~103 sn → Headless Blender 4.5.9 QuadriFlow ~11K Pure Quad + 4K 4-Kanal Bake + Matte**, ayrıca **PartCrafter 6-Parça ~52 sn**), tüm çıktıları yerel **RTX 5070 Cycles OPTIX** ile sıfır birim harcayarak 50 açıdan renderlayıp kıyasladık:

![Colab Pro 4K Genel Özet Paftası](docs/images/colab_4k_overview_all_5_models.png)

- **6–8× Bulut Hızlanması:** Hunyuan3D 2.1 Shape (`octree=512³`) A100 üzerinde **~57 sn**, PartCrafter 6-Parça **~48–58 sn** sürdü; L4 üzerinde 2K PBR Paint **~95–120 sn** (`~10.6 GB` pik VRAM) ile tamamlandı.
- **5/5 Stüdyo 4K Dönüşüm:** Ham 40K üçgen ağlar **`10.988 – 12.177` Pure Quad + 4096×4096 4-Kanal PBR (Albedo / Normal / Roughness / Metallic)** stüdyo modellerine dönüştürüldü.
- **Colab Python 3.13 / `cu130` / `transformers 5.x` Bulguları & 2K vs 4K Karar Matrisi:** Tüm teknik yamalar, TRELLIS.2 Colab `cu130/mslk` voksel gürültüsü teşhisi ve 5 varlığın detaylı paftaları **[05 — Google Colab Pro Bulut 3D AI Rehberi](docs/05_COLAB_PRO_A100_L4_3D_AI_GUIDE.md)** belgesinde yer alıyor.

---

## 6. Sinematik VFX & Canlı Mobil Oyun Çıktıları

### 6.1 Blender 5.3 Cycles OPTIX Sinematik VFX (2.39:1 CinemaScope & 4-Açı Biomekanik Dalgalanma)
- Volumetrik ay ışığı god-ray'leri, kıvrılan 3D puro dumanı, 110 adet arka aydınlatmalı toz parçacığı, `f/2.4` DOF bokeh, 180° motion blur, Blender 5.3 `scene.compositing_node_group` GPU halation/noir grade ve 48 kHz prosedürel Noir ses mastering'i.

| 2.39:1 CinemaScope Master | 4-Açı Rigify + Dual Quaternion El Sallama |
| :---: | :---: |
| ![Cinema 239](docs/images/showcase_cinema_239.jpg) | ![4 Angle Wave](docs/images/showcase_4angle_wave.jpg) |

### 6.2 Godot 4.6 Mobile Vulkan — Samsung Galaxy S24 FE Canlı APK & 3D Envanter İkonları
- 57 adet GLB modeldeki Blender JPEG dokularının Godot-güvenli PNG'ye otomatik dönüşümü (`0` import hatası), gerçek yakınlık + paralaks ayna shader'ı (`SubViewport`), sürükle-bırak fotoğraf yapbozu, döndürülebilir Akrep/Yelkovan analog saat, çevirmeli ahizeli telefon, dijital kasa ve 12 şeffaf 3D Cycles envanter ikonu.

| Samsung Galaxy S24 FE Canlı Çalışma | Blender Cycles 3D Envanter İkonları |
| :---: | :---: |
| ![Godot S24 FE](docs/images/showcase_godot_s24fe.jpg) | ![3D Inventory Icons](docs/images/showcase_inventory_icons_3d.png) |

---

## 7. Derinlemesine Teknik Rehberler

Her bir sistemin kurulum komutları, karşılaşılan gerçek hatalar ve çözümleri ayrı öğretici kılavuzlarda belgelendi:

1. **[01 — Windows 8 GB VRAM'de Sıfır MSVC / Sıfır CUDA Toolkit ile Hunyuan3D 2.1 & PartCrafter Kurulumu](docs/01_HUNYUAN21_WINDOWS_8GB_GUIDE.md)**
   - CuPy NVRTC ile `rasterizer_gpu.cu` canlı derleme, SciPy sparse `meshVerticeInpaint`, Spandrel RealESRGAN, `HF_HUB_DISABLE_XET=1` ile indirme takılmalarının çözümü ve tek tıkla `git apply` yamaları.
2. **[02 — Blender 5.3 QuadriFlow (%100 Quad), 4K Cycles Bake, Rigify + 30-Kemik El & Sinematik VFX Rehberi](docs/02_BLENDER_QUADRIFLOW_RIGIFY_AND_VFX_GUIDE.md)**
   - AI triangle-soup'tan oyun/sinema karakterine geçiş, oyuk yaka-boyun montajı, Blender 5.3 yeni Layered Action API ve GPU Compositor node grubu tuzakları.
3. **[03 — Godot 4.6 Mobile Vulkan & Samsung Galaxy S24 FE Android (ADB) Yayınlama Rehberi](docs/03_GODOT4_ANDROID_S24FE_GUIDE.md)**
   - GLB JPEG→PNG dönüşümü, fiziksel ayna `SubViewport`, dokunmatik bulmaca mimarisi, Android export preset hataları ve USB-C ADB dağıtımı.
4. **[04 — Yol Haritası ve Kayıtlı Bilinen Hatalar (v3 Backlog)](docs/04_ROADMAP_AND_KNOWN_ISSUES.md)**
   - Oyun geliştirme tarafı benchmark için duraklatıldığında kayıt altına alınan 6 açık v3 iyileştirme maddesi.
5. **[05 — Google Colab Pro (A100-80GB & L4-24GB) Bulut 3D AI Modelleme & 4K Stüdyo Rehberi](docs/05_COLAB_PRO_A100_L4_3D_AI_GUIDE.md)**
   - Colab Ubuntu 24.04 / Python 3.13 / CUDA 13.0 / `transformers 5.x` uyumluluk yamaları (Hunyuan3D 2.1, PartCrafter, Headless Blender 4.5.9 LTS), TRELLIS.2 `cu130/mslk` teşhisi, 2K vs 4K üretim karar rehberi ve yerel RTX 5070 OPTIX kıyaslama paftaları.

---

## 8. Depo Yapısı & Hızlı Başlangıç

```text
.
├── README.md                          # Ana öğretici doküman & tam benchmark raporu
├── assets_source/concepts/            # Kıyaslamada kullanılan 27 orijinal referans görsel
├── docs/
│   ├── 01_HUNYUAN21_WINDOWS_8GB_GUIDE.md
│   ├── 02_BLENDER_QUADRIFLOW_RIGIFY_AND_VFX_GUIDE.md
│   ├── 03_GODOT4_ANDROID_S24FE_GUIDE.md
│   ├── 04_ROADMAP_AND_KNOWN_ISSUES.md
│   ├── 05_COLAB_PRO_A100_L4_3D_AI_GUIDE.md
│   ├── images/                        # Tüm kıyaslama paftaları & vitrin kareleri (yerel + Colab 4K)
│   └── metrics/                       # Yerel 8GB ve Colab A100/L4 ham JSON metrikleri
├── 3d-ai-colab-workflow/              # Google Colab Pro (A100/L4) 3D AI notebook'ları & RTX 5070 render/pafta scriptleri
├── tools/
│   ├── hunyuan21_8gb/                 # Windows 8GB sıfır-MSVC yaması + benchmark runner
│   ├── partcrafter_8gb/               # Windows 8GB offload yaması + 6-parça runner
│   ├── asset_pipeline/                # Blender 5.3 QuadriFlow, 4K Bake, Rigify, VFX & benchmark scriptleri
│   └── godot_helpers/                 # GLB PNG dönüştürücü, 3D ikon & prosedürel ses/VFX üreticileri
└── godot_project/                     # Godot 4.6 kaynak kodları (.gd, .tscn, ikonlar, ses, doku)
```

> **Not (Büyük İkili Dosyalar):** GitHub'ın 100 MB dosya limitini aşmamak ve depoyu hızlı klonlanabilir tutmak için `.apk`, `.blend`, `.mp4`, ağırlık dosyaları ve ham `.glb` çıktıları `.gitignore` ile hariç tutulmuştur. Tüm `.glb` ve render çıktıları `tools/` altındaki scriptlerle birebir yeniden üretilebilir.

### Lisans & Atıflar
- **TRELLIS.2** (Microsoft) — MIT License
- **Hunyuan3D 2.1** (Tencent) — Tencent Hunyuan3D Community License
- **PartCrafter** (PKU / VCL) — MIT License
- Bu depodaki tüm özgün eğitim rehberleri, yamalar, Blender Python scriptleri ve Godot 4 GDScript kodları eğitim ve araştırma amaçlı paylaşılmıştır.
