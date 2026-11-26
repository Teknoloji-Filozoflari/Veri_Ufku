# ADR082 — "İleri seçenek" göstergesi: rozet olarak kalır, ayrı renk tanımlanmaz

2026-11-26 · Faz F öncesi karar kaydı · şema belirsizliği B-01 · kullanıcı kararı.

**Karar.** Şemadaki dört göstergeden biri olan **"İleri seçenek"** bir rozet olarak
kullanılmaya devam eder; ancak bunun için **ayrı bir renk tanımlanmaz**. Rozet, mevcut
şema rozet paletini ve "renk tek başına durum taşımaz" ilkesini paylaşır: her rozet
**renk + metin + sembol** taşır.

| Göstergenin taşıdığı bilgi | Nasıl gösterilir |
|---|---|
| Veriyi değiştirmez | Nötr rozet metni + sembol; katalog satırında açıklama |
| Veriyi yalnız onaylı "Uygula" yolu değiştirir | Uyarı tonu rozeti + metin; onay adımı ayrı düğme |
| Özel veri türü | Modül rozeti + tür adı |
| İleri seçenek | Nötr "ileri seçenek" rozeti + metin; **ayrı renk yok** |

**Gerekçe.** Şema göstergeyi tanımlar ama ona bir renk atamaz. Yeni bir renk
tanımlamak, renk paletini büyütür ve "ileri seçenek"in gerekçeli bir uyarı olduğu
izlenimini yaratırdı; oysa şemada bu, bir **yol** bilgisidir (ileri seçenekler
gelişmiş görünümde açılır), bir risk işareti değildir. Mevcut kod yolunda bu gösterge
hiçbir kutuda kullanılmıyordu; karar, onu kullanılabilir ama **gürültü yaratmayan**
bir rozet olarak tanımlar.

**Uygulama.**
- Rozet metni `İleri seçenek` olarak tek bir sözleşmeden üretilir
  (`ui/catalog_badges.py`); her kutu kendi durumunu ayrıca metinle bildirir.
- Katalog satırında "ileri seçenek" işareti **yalnız** görsel bağlamdır; düğme
  erişilebilirliği, etiket ve durum metni onu taşımaz.
- Ayrı renk sabiti, CSS/QML tarafında tanımlanmaz; `Theme.qml` değişmez.

**Kapsam dışı.** Bu karar hiçbir kutuyu "ileri" olarak sınıflandırmaz; hangi
alt başlıkların ileri seçenek sayıldığı şema alt başlığıyla belirlenir.

Bu ADR B-01'i kapatır.
