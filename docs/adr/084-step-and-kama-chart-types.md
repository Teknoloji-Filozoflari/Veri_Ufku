# ADR084 — "çizelge" basamaklı grafik, "kagi" kama (mum) grafiğidir

2026-11-26 · Faz H öncesi karar kaydı · şema belirsizliği B-07 · kullanıcı kararı.

**Karar.** Şemadaki iki belirsiz grafik adı şu biçimde çözülür ve Faz H'de çizim
motoruna **bu adlarla** eklenir:

| Şema terimi | Çizim türü | Teknik karşılık |
|---|---|---|
| `çizelge` | **Basamaklı (step) grafik** | `matplotlib` `drawstyle="steps-post"` — değerler aralık boyunca sabit, sıçrama noktalarında değişir |
| `kagi` | **Kama grafiği** (mum grafikinin kama varyantı) | Açılış–kapalış gövde + yüksek/düşük fitiller; OHLC ile aynı eksen sözleşmesi |

**Gerekçe.** "kagi", Japon mum grafiğinin (*kagi-jidashi*) adıdır; şema mum · OHLC ·
kagi'yi yan yana saydığı için aynı fiyat/olay sırası ailesine aittir. "çizelge" ise
Türkçede "tablo" anlamına gelen genel bir kelimedir; şemada grafik türleri arasında
sayıldığı için bir grafik çizimi olmalıdır ve akış/gantt çizimlerinin arasındaki
konumu **zaman üzerinde adım değiştiren seriler**e karşılık gelir. Her iki türün de
çizim motorunda karşılığı yoktu; Faz H kapsamında eklenir.

**Uygulama.**
- `charts/` altında basamaklı ve kama çizimleri gerçek motor olarak üretilir;
  sahte/boş bir temsil yazılmaz.
- Her ikisi için en az bir render testi vardır.
- Katalog metinleri şema adını kullanır: "Çizelge (basamaklı)" ve "Kama (mum)".

**Kapsam dışı.** Kama grafiğinde hacim paneli, gösterge aralığı seçimi gibi ek
seçenekler bu fazın kapsamı dışındadır.

Bu ADR B-07'yi kapatır.
