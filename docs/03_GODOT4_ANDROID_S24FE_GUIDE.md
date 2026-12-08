# 03 — Godot 4.6 Mobile Vulkan & Samsung Galaxy S24 FE Android (USB-C ADB) Rehberi

Bu rehber, AI + Blender hattından çıkan 57 adet 3D varlığın **Godot 4.6.2 Mobile (Forward+ / Mobile Vulkan)** projesine nasıl sıfır hatayla aktarıldığını, dokunmatik fiziksel bulmaca mekaniklerinin nasıl kodlandığını ve **Samsung Galaxy S24 FE (`SM-S721B`)** cihazına USB-C ADB ile nasıl APK derlenip yüklendiğini anlatır.

---

## 1. Godot 4.6'da Karşılaşılan 3 Kritik Hata ve Kesin Çözümü

| Karşılaşılan Hata | Neden Oluştu? | Kalıcı Çözüm |
| :--- | :--- | :--- |
| **Godot 4.6 GLB Import Hataları (57 modelin bazıları dokusuz/siyah)** | Blender 5.3 glTF exporter bazı dokuları **progressive JPEG** olarak gömüyor; Godot'un dahili JPEG okuyucusu bunları reddediyor. | [convert_glb_jpegs_to_png.py](../tools/godot_helpers/convert_glb_jpegs_to_png.py) ile tüm GLB gömülü JPEG'leri kayıpsız PNG'ye dönüştürdük → **57/57 GLB, 0 import hatası!** |
| **GDScript Strict Variant Inference Hatası** | Godot 4.6'da `var ok := dict.get("flag", false)` gibi ifadeler `Variant` döndüğünde derleyici hata verir. | Tüm dinamik sözlük/metadata okumalarında açık tip (`var ok: bool = bool(...)`) zorunlu hale getirildi. |
| **Android APK Export Hatası (`use_gradle_build=false`)** | `export_presets.cfg` içinde `gradle_build/min_sdk` ve `target_sdk` tanımlıysa non-Gradle hızlı export patlar. | `use_gradle_build=false` kullanıldığında `gradle_build/*` anahtarları kaldırıldı; resmi **Godot 4.6.2 Export Templates** ile tek tıkta imzalı Debug APK (~136 MB) üretildi. |

---

## 2. Oyun Mimarisi (`godot_project/scripts/`)

| Dosya | Sorumluluk |
| :--- | :--- |
| [ParadoxRoomBuilder.gd](../godot_project/scripts/ParadoxRoomBuilder.gd) | 4 duvarlı Paradox odası, tüm 3D GLB mobilya/prop yerleşimi, animasyonlu açılır çekmeceler, menteşeli tablo, fiziksel `SubViewport` ayna kamerası ve 60 FPS mobil duman/toz parçacıkları. |
| [CameraRig.gd](../godot_project/scripts/CameraRig.gd) | 4-duvar panoramik kamera geçişleri, hedef objeye yumuşak zoom-in / zoom-out (`Tween`) ve dokunmatik kaydırma kontrolü. |
| [PuzzleOverlays.gd](../godot_project/scripts/PuzzleOverlays.gd) | Dokunmatik bulmaca arayüzleri: döndürülebilir **Akrep/Yelkovan analog saat**, gerçek dönen **çevirmeli telefon kadranı** + 3D ahize animasyonu, yanlış şifrede kırmızı sarsıntı animasyonlu **dijital kasa**, **sürükle-bırak yırtık fotoğraf yapbozu**. |
| [GameHUD.gd](../godot_project/scripts/GameHUD.gd) | Blender Cycles ile şeffaf arka planlı renderlanan **12 gerçek 3D envanter ikonu** (`godot_project/assets/icons/`), diyalog/ipucu alt yazıları ve sahne navigasyon okları. |
| [GameState.gd](../godot_project/scripts/GameState.gd) | Bulmaca durum makinesi, envanter yönetimi ve ipucu zinciri (Çekmeceler → Fotoğraf Yapbozu → Saat → Kasa → Telefon → Kavanozlar → Çıkış). |
| [SoundManager.gd](../godot_project/scripts/SoundManager.gd) | [gen_game_audio.py](../tools/godot_helpers/gen_game_audio.py) ile üretilmiş 24 prosedürel WAV ses efekti (çekmece gıcırtısı, çevirmeli telefon tıkırtısı, kasa bip/hata, saat tik-takı, oda ambiyansı). |

---

## 3. Fiziksel Yakınlık + Paralaks Ayna Tekniği (Mobil 60 FPS)

Aynaya sahte sabit bir resim koymak yerine gerçek 3D yansıma kullandık:
1. Ayna camı normalde koyu yansıtıcı camdır; oyuncu aynaya yaklaşmadıkça içerideki sahneyi/karakteri göstermez.
2. Oyuncu aynaya odaklandığında (`SubViewport`, `512×512`, `UPDATE_WHEN_VISIBLE`) sanal yansıma kamerası ana kameranın ayna düzlemine göre simetrik yansımasını hesaplayarak Dale'i gerçek paralaksla camda gösterir.

---

## 4. Android APK Derleme & Samsung Galaxy S24 FE'ye ADB Kurulumu

### Ön Koşullar
- **Godot 4.6.2 (Standard)** + `%APPDATA%\Godot\export_templates\4.6.2.stable`
- **Android Platform Tools (`adb`)** + telefonda *USB Hata Ayıklama (USB Debugging)* açık

### Tek Komutla Derle, Yükle ve Başlat
```powershell
# 1. (Opsiyonel) Tüm GLB dokularını Godot-safe PNG'ye dönüştür
python tools\godot_helpers\convert_glb_jpegs_to_png.py

# 2. Headless Android APK export
& "godot.exe" --headless --path godot_project --export-debug "Android" "builds/Paradox3D_S24FE.apk"

# 3. USB-C ile bağlı Samsung Galaxy S24 FE'ye kur ve başlat
adb devices
adb install -r godot_project\builds\Paradox3D_S24FE.apk
adb shell am start -n com.paradox3d.chapter1/com.godot.game.GodotApp
```
