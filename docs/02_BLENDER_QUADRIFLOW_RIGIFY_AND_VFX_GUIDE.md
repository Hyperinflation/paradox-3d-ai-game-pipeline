# 02 — Blender 5.3 Studio Pipeline: %100 Quad Retopo, 4K Cycles Bake, Rigify + 30-Kemik El & Sinematik VFX

AI 3D modellerin (TRELLIS.2 veya Hunyuan3D 2.1) ham çıktıları **yoğun üçgen çorbasıdır (triangle-soup)** ve doğrudan iskelet animasyonunda bükülme/yırtılma yapar. Bu rehber, ham GLB çıktısını **stüdyo sınıfı oyun/sinema karakterine** çeviren otomasyon scriptlerimizi açıklar.

---

## 1. AI Triangle-Soup → %100 Saf Quad + 4K Cycles PBR Bake

Ana scriptler:
- [build_trellis_quad_baked_rigify.py](../tools/asset_pipeline/build_trellis_quad_baked_rigify.py)
- [render_model_benchmark.py](../tools/asset_pipeline/render_model_benchmark.py) (`--retopo-bake` modu)

### Otomatik 5 Adımlı Dönüşüm Akışı
1. **VoxelWeld (Su Geçirmez Birleştirme):** Mikro delikleri, iç üste binen yüzeyleri ve non-manifold kenarları kapatır.
2. **QuadriFlow Remesh (`preserve_sharp=True`, `use_mesh_symmetry=True`):** Mesh'i %100 dörtgen (**pure quad**) topolojiye çevirir (ör. Dale için `16,172 üçgen` / `8,086 quad`, **0 non-manifold kenar**).
3. **Smart UV Project (Sıfır Çakışma):** Kenar boşluklu (`island_margin=0.015`) temiz UV haritası açar.
4. **4K Cycles OPTIX Cage Bake (`DIFFUSE`, `NORMAL`, `ROUGHNESS`):** Orijinal yüksek çözünürlüklü AI mesh'ten renk, mikro-normal ve pürüzlülük detaylarını yeni quad mesh'e aktarır.
5. **Matte Roughness Kalibrasyonu:** AI modellerin tipik plastik/ıslak parlaklığını gidermek için kumaş/cilt roughness değerlerini `0.78–0.92` bandına dengeler, `Specular IOR Level` değerini düşürür.

---

## 2. True 50/50 Rigify + Dual Quaternion + 30-Kemik 5 Parmak & Oyuk Yaka

Karakter montajında en sık yaşanan 3 görsel hatayı mühendislik düzeyinde çözdük:

| Problem | Çözüm (Python Script İçinde Otomatik) |
| :--- | :--- |
| **Omuz/Dirsek ezilmesi (Candy-Wrapper)** | `Armature` değiştiricisinde `use_deform_preserve_volume = True` (**Dual Quaternion Skinning**) + temiz quad edge-loop akışı. |
| **AI karakterlerin eldiven gibi yapışık elleri** | [build_articulated_hands.py](../tools/asset_pipeline/build_articulated_hands.py) ile sağ/sol el başına 15 kemik (**toplam 30 parmak kemiği**), anatomik tırnak/eklem kıvrımlı 5 parmaklı eller bilek kenarına kaynaklanır. |
| **Modüler baş/gövde birleşiminde yüzen kafa veya kesik yaka** | Gövdede **3D oyuk yaka boşluğu (hollow collar cavity)** açılır; Dale'in üst gömlek parçası %28 temizlenip soluk tenli boyun doğrudan yaka içine daldırılır. Mr. Crow'un başı omurga ekseninin önüne hizalanıp papyonlu oyuk yaka içine oturtulur. |

---

## 3. Blender 5.3'te Değişen Kritik Python API Tuzakları (Bilgi Notu)

Blender 5.3 ile çalışırken eski 3.x/4.x scriptleri kırılır; bizim tüm scriptlerimiz yeni **Blender 5.3 API**'sine uyarlanmıştır:

1. **Layered Actions (`action.fcurves` kaldırıldı):**
   ```python
   # Blender 5.3 Layered Action API
   layer = action.layers[0]
   strip = layer.strips[0]
   slot = action.slots[0]
   channelbag = strip.channelbag(slot, ensure=True)
   for fc in channelbag.fcurves:
       ...
   ```
2. **GPU Compositor (`scene.node_tree` yerine `scene.compositing_node_group`):**
   - Çıkış düğümü `CompositorNodeComposite` değil **`NodeGroupOutput`** olmalıdır.
   - Renk karıştırma için **`ShaderNodeMix` (`data_type="RGBA"`)** kullanılır.
   - `Glare` düğüm parametreleri artık soket olarak verilir (`glare.inputs["Type"].default_value = "FOG_GLOW"`).

---

## 4. Gerçek 3D Sinematik VFX & 48 kHz Ses Mastering Hattı

Ana scriptler:
- [render_seated_4angle_scene.py](../tools/asset_pipeline/render_seated_4angle_scene.py) — Dirsek/önkol sarkaçlı, +3 kare gecikmeli bilek takipli (follow-through) ve kademeli 5 parmak dalgalı canlı el sallama animasyonu (`BEZIER AUTO_CLAMPED`).
- [cinema_vfx_pipeline.py](../tools/asset_pipeline/cinema_vfx_pipeline.py) — Aşağıdaki katmanları tek komutla üretir:
  - **Volumetrik Ay Işığı God-Rays** (`Principled Volume` + anisotropy `0.68`)
  - **Kıvrılan 3D Puro Dumanı & Yanıp Sönen Köz** (gerçek 3D deforme tüp/hacim + sıcaklık emisyonu)
  - **110 Adet Arka Aydınlatmalı Toz Parçacığı** + `f/2.4` DOF bokeh + 180° shutter motion blur
  - **Prosedürel 48 kHz Rusty Lake Noir Ses Tasarımı** (`numpy` + `scipy` ile oda ambiyansı, saat tik-takı, uzak gök gürültüsü, düşük piyano akorları)
  - **FFmpeg Broadcast Mastering:** 35mm film grain + 2.39:1 anamorfik CinemaScope (`paradox_cinema_master_239.mp4`) ve 16:9 master (`paradox_cinema_master_16x9.mp4`).

### Çalıştırma Örneği
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python tools\asset_pipeline\cinema_vfx_pipeline.py
```
