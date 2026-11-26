# ADR083 — "Dizi ve coğrafya" ayrı bir "Mekânsal" modülüdür

2026-11-26 · Faz F öncesi karar kaydı · şema belirsizliği B-05 · kullanıcı kararı.

**Karar.** Görselleştir aşamasındaki **"Dizi ve coğrafya"** (G-11) kutusu, şemada
verilen rozetle uyumlu olarak **ayrı bir modül** olur ve modülün adı **"Mekânsal"**
(`spatial`) olur. "Tür modülleri" (`tür modülleri`) modülü bu kutuyu içermez.

| Şema kutusu | Modül | Ad |
|---|---|---|
| Veri · Özel kaynaklar · İncele · Özel veri türleri · Hazırla · Özel veri türleri · Model · Özel veri türü yolları | Tür modülleri | `tür modülleri` → `type_modules` |
| Görselleştir · Dizi ve coğrafya | Mekânsal | `spatial` |

**Gerekçe.** Şema PDF'i bu kutunun rozetini açıkça **"Modül · Mekânsal"** olarak
yazar; komşu kutuların rozeti ise **"Modül · Tür modülleri"**'dir (İncele/Hazırla/Model
"Özel veri türleri"). İki rozet farklı modül adlarıdır, dolayısıyla tek bir modül
altında birleştirmek şemayı gizlemektir. Kodda zaten ayrım uygulanmaktadır
(`importers/arrays.py` dizi okuma; `geo/charts.py` mekânsal grafikler) — karar kodun
var olan ayrımını şemadaki adıyla adlandırır ve modül sisteminde (Faz F) indirilebilir
bir kimlik verir. Mekânsal modül dizi (NetCDF/Zarr/HDF5 heatmap/profil) **ve**
coğrafya (nokta/choropleth/yoğunluk/raster kesit) yollarını birlikte taşır; bu yüzden
adı "Mekânsal"dır ve "Dizi ve coğrafya" kutusu tek bir modül giriş noktasıdır.

**Uygulama.**
- Modül manifestinde `spatial` modülü `Dizi ve coğrafya` kutusunu ekler.
- `type_modules` modülü görüntü/ses/metin/zaman serisi yollarını taşır ve mekânsal
  yolları içermez.
- İki modül de kurulu değilse ilgili kutular soluk görünür ve "Modül: indir" der.

**Kapsam dışı.** Bu karar modül içeriğini (hangi grafikler) değiştirmez; yalnız
modül kimliğini ve sınırını tanımlar.

Bu ADR B-05'i kapatır.
