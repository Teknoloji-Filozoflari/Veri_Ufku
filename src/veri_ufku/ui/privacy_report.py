"""Readable privacy steps: what the scan found, what the file will hold, what happened."""

from veri_ufku.ui.lifecycle import short_date

STRATEGIES = (
    ("mask", "Gizle: değer yerine [redacted] yazılır"),
    ("drop", "Dosyaya yazma"),
    ("pseudonym", "Takma ad ver: aynı değer aynı kodu alır"),
    ("keep", "Kişisel değil, olduğu gibi bırak"),
)
OUTCOMES = {
    "mask": "değerler gizlenir",
    "pseudonym": "değer yerine takma ad yazılır",
    "keep": "olduğu gibi yazılır",
}
NOTES = (
    "Tarama yalnız aday bulur: sütun adına ve e-posta, telefon, parola gibi kalıplara bakar. Kişisel verinin hepsini yakalamaz.",
    "Gizleme ve takma ad tam gizlilik sağlamaz. Nadir birleşimler ya da başka bir veriyle kişi yine tanınabilir.",
    "Projendeki tablo, eski sürümleri ve sonuçların değişmez; yalnız kaydettiğin dosya gizlenir.",
)


def finding(column):
    """One line per column: "3 değer e-posta gibi · adı kişisel bilgi çağrıştırıyor"."""
    parts = [
        f"{column[key]} değer {name} gibi"
        for key, name in (
            ("email", "e-posta"),
            ("phone", "telefon"),
            ("secret", "parola ya da anahtar"),
        )
        if column.get(key)
    ]
    if column.get("name_hint"):
        parts.append("adı kişisel bilgi çağrıştırıyor")
    return " · ".join(parts) or "bulgu yok"


def rules(columns, choices):
    """The stored decision keeps the scan's finding next to the chosen treatment."""
    chosen = [
        dict(
            column=c["id"],
            strategy=(s := choices.get(c["id"], "mask")),
            classification="not-pii"
            if s == "keep"
            else "pii"
            if c["candidate"]
            else "uncertain",
        )
        for c in columns
    ]
    # Yazılmayan sütunlar sınıra takılmasın: önce yazılacaklar, yer kalırsa çıkarılanlar.
    written = [r for r in chosen if r["strategy"] != "drop"]
    dropped = [r for r in chosen if r["strategy"] == "drop"]
    return written, written + dropped[: max(0, 16 - len(written))]


def outcome(preview, names):
    return [
        [
            names.get(c["column_id"], c["column_id"]),
            c["alias"],
            OUTCOMES.get(c["strategy"], c["strategy"]),
        ]
        for c in preview.get("columns", [])
    ]


def saved(results, tables):
    rows = []
    for r in results:
        event = r.get("privacy_event", {})
        if event.get("kind") != "review":
            continue
        table = tables.get(event["payload"]["policy"]["version"], "silinmiş tablo")
        rows.append(
            dict(id=r["id"], name=f"{table} · {short_date(event['created_at'])}")
        )
    return rows


def dependency_note(value):
    linked = [
        n for n in value.get("potential_results", []) if n.get("kind") == "result"
    ]
    if not value.get("marked_versions"):
        return ""
    if not linked:
        return "Kişisel veri işaretlediğin tablodan üretilmiş kayıtlı bir sonuç yok."
    return f"Kişisel veri işaretlediğin tablodan üretilmiş {len(linked)} kayıtlı sonuç var. Onlar gizlenmez; raporu paylaşmadan önce gözden geçir."


def size(value):
    if value < 1024:
        return f"{value} bayt"
    unit, value = "KB", value / 1024
    if value >= 1024:
        unit, value = "MB", value / 1024
    return f"{value:.1f} {unit}".replace(".", ",")


def summary(result):
    if not result:
        return {}
    action = result.get("action")
    if action == "scan":
        n = sum(c["candidate"] for c in result["columns"])
        return dict(
            headline=f"{result['rows_scanned']} satır tarandı; "
            + (f"{n} sütun kişisel veri adayı." if n else "kişisel veri adayı çıkmadı.")
        )
    if action == "preview":
        return dict(
            headline=f"Dosyaya {result['rows']} satır, {len(result['columns'])} sütun yazılacak."
        )
    if action == "export":
        return dict(
            headline="Gizlenmiş veri kaydedildi.",
            rows=[["Dosya boyutu", size(result["receipt"]["size"])]],
            notes=[
                "Pakette aynı tablonun CSV ve Parquet hâli ile bir açıklama dosyası var."
            ],
        )
    if action == "sealed-inspection":
        m = result["manifest"]
        return dict(
            headline="Şifreli paket sağlam ve anahtar doğru.",
            rows=[["İçindeki tablo", f"{m['rows']} satır, {len(m['columns'])} sütun"]],
            notes=["Paket açılmadı; yalnız kontrol edildi."],
        )
    if action == "generate-key":
        return dict(
            headline=f"“{result['key_ref']}” anahtarı bu bilgisayarın parola kasasına kaydedildi.",
            notes=["Anahtarı kaybedersen şifreli paketi kimse açamaz."],
        )
    if action == "cleanup":
        return dict(headline=f"{len(result['removed'])} geçici klasör silindi.")
    if result.get("schema") == "PrivacyCleanup/v1":
        n = len(result["candidates"])
        return dict(
            headline=f"{n} geçici klasör silinebilir ({size(result['bytes'])})."
            if n
            else "Silinecek geçici dosya yok.",
            notes=[
                "Yalnız bu kartın bıraktığı geçici dosyalar silinir; projen ve kaydettiğin dosyalar kalır."
            ],
        )
    return {}
