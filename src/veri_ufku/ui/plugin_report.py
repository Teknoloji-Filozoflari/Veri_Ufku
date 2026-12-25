"""What an add-on says about itself and what it returned, in plain words."""

from veri_ufku.ui.explanations import shown

KINDS = {
    "stat": "Hesap",
    "model": "Model",
    "chart": "Grafik",
    "importer": "Dosya okuma",
    "transform": "Tablo dönüştürme",
    "lesson": "Ders",
}
PERMISSIONS = {
    "dataset.read": "seçtiğin sütunları okur",
    "result.emit": "sonuç yazar",
    "python.same-user": "senin kullanıcı haklarınla çalışır",
    "network": "internete bağlanır",
}


def inspection(value):
    if not value:
        return {}
    m = value["manifest"]
    capability = m["capability"]
    ready = value["compatible"]
    return dict(
        headline=capability["title"],
        rows=[
            ["Ne yapıyor?", m["learning"]["summary"]],
            ["Sınırları", m["learning"]["limitations"]],
            ["Türü", KINDS.get(capability["kind"], capability["kind"])],
            ["Sürümü", m["version"]],
            [
                "Ne isteyecek?",
                ", ".join(PERMISSIONS.get(p, p) for p in m["permissions"]),
            ],
            [
                "Bu bilgisayarda",
                "çalışabilir"
                if ready
                else "çalışamaz; eksik: " + ", ".join(value["missing"]),
            ],
        ],
        notes=["Eklenti henüz çalışmadı; yalnız tanıtım dosyası okundu."],
    )


def outcome(result):
    if not result:
        return {}
    output = result.get("output") or {}
    data = output.get("data") or {}
    rows = [[str(k), shown(v)] for k, v in (data.get("metrics") or {}).items()]
    if isinstance(data.get("rows"), list):
        rows.append(["Satır sayısı", shown(len(data["rows"]))])
    if isinstance(data.get("x"), list):
        rows.append(["Nokta sayısı", shown(len(data["x"]))])
    title = (
        ((result.get("manifest") or {}).get("capability") or {}).get("title")
        or data.get("title")
        or "Eklenti sonucu"
    )
    return dict(
        headline=title,
        rows=([["Özet", output["summary"]]] if output.get("summary") else []) + rows,
        notes=[str(w) for w in output.get("warnings") or []]
        + [str(p) for p in data.get("paragraphs") or []],
    )
