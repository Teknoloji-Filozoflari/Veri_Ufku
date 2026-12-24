"""Closed, human-reviewed export policies; no automatic anonymous-data claims."""

import copy
import re

from veri_ufku.exports.share_privacy import scan
from veri_ufku.storage.project_model import ProjectError, entity_id

LIMITATIONS = [
    "PII bulguları adaydır; kolon adı/desen taraması bütün hassas veriyi bulmaz. Kullanıcı doğrulaması ground truth veya hukuki uygunluk kanıtı değildir.",
    "Masking/pseudonymization anonimlik garantisi değildir. Quasi-identifier, nadir kombinasyon, dış veri ve kaynak referansları yeniden tanımlama/linkage riski taşır.",
    "HMAC-SHA256 standart keyed pseudonymization; aynı proje/ColumnId/key ile aynı değer eşleşir. Frekans/linkage korunur; key sahibi sözlük saldırısı yapabilir.",
    "Kaynak dataset, geçmiş snapshot, model ve rapor değişmez. Bu çıktı yalnız seçili kolonların tam bounded satır projeksiyonudur; internal RowId/SourceRecordId dışa aktarılmaz.",
    "Canlı ProjectStore/SQLite/cache şifreli değildir. Fernet yalnız explicit küçük export paketini şifreler; RAM, açık oturum, swap, backup veya plaintext kaynak kopyasını korumaz.",
    "Keys yalnız Linux Secret Service keyring; dosya/env/plaintext fallback yok. Key kaybı encrypted export açmayı ve aynı pseudonymi üretmeyi engeller; uygulamada escrow/backdoor yok. Key oluşturma servis işlemi iptalden önce tamamlanmış olabilir; tekrar üzerine yazılmaz.",
    "Yerel application history/append-only kuralı güçlü nonrepudiation veya değiştirilemez audit değildir; aynı kullanıcı dosyaları değiştirebilir.",
    "Retention süre dolması otomatik silme değildir. Referanslı/current/historical artifact ve dış kaynaklar korunur; physical project purge/secure erase desteklenmiyor.",
    "Cache cleanup yalnız idle, sahiplik işaretli privacy scratch dosyaları; önizleme/hash onayı gerekir. SSD/snapshot/backup üzerinde güvenli silme garantisi yoktur.",
    "Differential privacy mevcut değil: doğrulanmış mechanism/sensitivity ve toplam budget accountant yok; noise veya hash DP sayılmaz.",
]
STRATEGIES = ("mask", "drop", "pseudonym", "keep")
CLASSES = ("pii", "not-pii", "uncertain")


def reference(v):
    if not isinstance(v, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,79}", v):
        raise ProjectError(
            "Anahtarın adı harfle başlamalı; en çok 80 harf, rakam, nokta, çizgi ya da alt çizgi içerebilir. Anahtarın kendisini yazma."
        )
    return v


def policy(raw):
    if not isinstance(raw, dict) or set(raw) != {
        "version",
        "rules",
        "reviewer",
        "rationale",
        "key_ref",
    }:
        raise ProjectError(
            "PrivacyPolicy/v1 version/rules/reviewer/rationale/key_ref alanları gerekli."
        )
    entity_id(raw["version"], "dv")
    for k, maximum in (("reviewer", 100), ("rationale", 1000)):
        if (
            not isinstance(raw[k], str)
            or not 1 <= len(raw[k]) <= maximum
            or scan(raw[k])
        ):
            raise ProjectError(
                "Not çok uzun ya da e-posta, telefon, parola gibi bir bilgi içeriyor."
            )
    if not isinstance(raw["key_ref"], str):
        raise ProjectError("Key referansı metin olmalı.")
    if raw["key_ref"]:
        reference(raw["key_ref"])
    rules = raw["rules"]
    if (
        not isinstance(rules, list)
        or not 1 <= len(rules) <= 16
        or any(
            not isinstance(r, dict) or not isinstance(r.get("column"), str)
            for r in rules
        )
        or len({r.get("column") for r in rules}) != len(rules)
    ):
        raise ProjectError("En az 1, en çok 16 sütun için karar gerekli.")
    for r in rules:
        if (
            not isinstance(r, dict)
            or set(r) != {"column", "classification", "strategy"}
            or r["classification"] not in CLASSES
            or r["strategy"] not in STRATEGIES
        ):
            raise ProjectError("Her kolon classification ve strategy kararı ister.")
        entity_id(r["column"], "col")
        if r["strategy"] == "keep" and r["classification"] != "not-pii":
            raise ProjectError(
                "Kişisel olabilecek bir sütun olduğu gibi bırakılamaz. Gizle, dosyaya yazma ya da takma ad ver."
            )
    if all(r["strategy"] == "drop" for r in rules):
        raise ProjectError(
            "Bütün sütunları çıkardın; dosyaya yazılacak en az bir sütun bırak."
        )
    if any(r["strategy"] == "pseudonym" for r in rules) and not raw["key_ref"]:
        raise ProjectError("Takma ad için bir anahtar adı yaz.")
    return copy.deepcopy(raw)
