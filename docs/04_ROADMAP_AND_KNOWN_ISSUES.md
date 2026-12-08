# 04 — Yol Haritası & Kayıtlı Bilinen Hatalar (Godot Oyun v3 Backlog)

Açık kaynak 3D model kıyaslamasına (TRELLIS.2 vs Hunyuan3D 2.1 vs PartCrafter) geçmek için Godot 4 oyun revizyonlarına bilinçli olarak ara verildi. Oyuna geri dönüldüğünde ilk çözülecek **6 doğrulanmış v3 iyileştirme maddesi** aşağıdadır:

| # | Alan | Tespit Edilen Sorun (v2 APK Testi — Galaxy S24 FE) | Planlanan v3 Çözüm |
| :---: | :--- | :--- | :--- |
| **1** | **Menteşeli Tablo → Kasa** | Tabloya dokunulup açıldığı anda kasa şifre ekranı anında otomatik açılıyor. | Tablo sadece menteşesinden açılsın; şifre ekranı yalnızca oyuncu açık kasaya **ayrıca dokunduğunda** açılsın. |
| **2** | **Tablo Arka Yüzü** | Tablo çevrildiğinde ön yüzdeki göl resmi arka yüzde de aynen görünüyor. | Tablo arka yüzeyine ayrı ahşap çerçeve + kanvas arka kaplama materyali ata (çift materyalli mesh). |
| **3** | **Kitaplık Kavanoz Yerleşimi** | Bazı numune kavanozları raf yüzeyinin hafif üzerinde havada duruyor ve bir kavanoz kitapla iç içe geçiyor. | `ParadoxRoomBuilder.gd` içinde her rafın gerçek AABB `max.y` yüksekliğini ölçüp kavanoz taban `min.y` değerini milimetrik raf üstüne oturt; kitap X aralığından uzaklaştır. |
| **4** | **Askıdaki Ceket & Anahtar** | Oyun ilk açıldığında ceketin altında tüm ekranı kaplayan devasa bir anahtar objesi görünüyor. | Anahtarı başlangıçta sahnede gizle; oyuncu askıdaki cekete dokunduğunda **Ceket Cebi İnceleme Ekranı (Pocket View)** açılsın ve anahtar cebin içinden seçilerek envantere alınsın. |
| **5** | **3 Çekmeceli Komodin & Esneklik** | Komodin çekmecelerinden biri başlangıçta açık geliyor; tüm çekmeceler serbestçe açılıp kapatılamıyor. | Tüm çekmeceler başlangıçta kapalı olsun; her çekmece/kapak tek tek açılıp kapatılabilsin ve gerçekçilik için bazılarının içi boş olsun. |
| **6** | **Daktilo Masası Çekmeceleri** | TRELLIS.2 ile üretilen daktilo masasına harici prosedürel kutu çekmeceler eklendiği için görsel tutarsızlık oluşuyor. | Masa ve çekmeceleri **Hunyuan3D 2.1 / TRELLIS.2** gövdeyle birebir doku/geometri uyumlu gerçek 3D çekmece mesh'lerine dönüştür (Blender'da temiz kesilmiş gövde + eşleşen çekmece kutuları). |

---

## Model Kıyaslaması Sonrası Yükseltme Planı (v3 Asset Upgrade)

Benchmark sonuçlarına göre v3 oyun sürümünde yapılacak 3D asset yükseltmeleri:
1. **Daktilo (`typewriter_body`) & Koltuk (`armchair_body`):** TRELLIS.2 sürümleri yerine **Hunyuan3D 2.1 (`2048px PBR`)** sürümlerine geçilecek (tuş halkaları ve kapitone deri kalitesi çok daha yüksek).
2. **Dale & Mr. Crow Karakterleri:** **Hunyuan3D 2.1 → QuadriFlow %100 Quad → 4K Cycles Matte Bake → Rigify** hattından çıkan tek-parça yaka/boyunlu modeller oyuna entegre edilecek.
3. **RTX 3090 (24 GB) Geçişi:** 3090 sistemde `octree=512³` + 8-görüş 4K Paint ile kalan tüm hero objeler ~1.2 dk/model hızında yenilenecek.
