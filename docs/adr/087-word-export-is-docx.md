# ADR087 — Word dışa aktarımı biçimi DOCX'tir (RTF değil)

2026-11-26 · Faz F öncesi karar kaydı · şema belirsizliği B-10 · kullanıcı kararı.

**Karar.** Raporla · Dışa aktar (R-04) içindeki **"Word"** çıktısı **DOCX**
 biçimindedir. RTF ve eski `.doc` üretilmez. Uygulama, Faz C'de eklenen
 `exports/docx.py` ile **bağımlılıksız, yerel bir OOXML üreticisi** olarak
 kalır; `python-docx` gibi yeni bir çalışma zamanı bağımlılığı eklenmez.

**Gerekçe.** DOCX, Word'ün güncel ve gerçekten yaygın biçimidir; RTF eski bir
ara biçimdir ve ikinci bir üretici yolu gerektirirdi. Paket bütünlüğü
(`[Content_Types].xml` · `_rels/.rels` · `word/document.xml`) testle doğrulanır.
Bağımlılık eklememek, dağıtımın ve minimum donanım kabulünün sade kalmasını korur.

**Uygulama.**
- `exports/docx.py` mevcut davranışıyla korunur; paket bütünlüğü ve
  `word/document.xml` varlığı testli kalır.
- Katalog metni biçimi açıkça belirtir: "Word (DOCX)".

**Kapsam dışı.** PPTX, RTF, eski `.doc` ve şablon tabanlı Word üretimi bu
kararın kapsamı dışındadır (sunum çıktısı Faz J'de **slayt** olarak ayrı bir
biçimde ele alınır).

Bu ADR B-10'u kapatır.
