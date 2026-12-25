"""Lineage, package and re-run results in plain words."""

from veri_ufku.ui.privacy_report import size

NODES = {
    "source": "Kaynak dosya",
    "dataset": "Tablo",
    "dataset_version": "Tablo",
    "operation": "İşlem",
    "report": "Rapor",
    "model": "Model",
    "analysis": "Sonuç",
    "workflow": "İş akışı",
}


def nodes(graph, names):
    """Each step of the path with a readable name; the id is only the key."""
    counts, result = {}, []
    for n in graph.get("nodes", []):
        kind = NODES.get(n["kind"], "Adım")
        if n["id"] in names:
            name = names[n["id"]]
        else:
            counts[kind] = counts.get(kind, 0) + 1
            name = f"{kind} {counts[kind]}"
        result.append(dict(id=n["id"], name=name, kind=kind))
    return result


def edges(graph, readable):
    labels = {n["id"]: n["name"] for n in readable}
    return [
        labels.get(e["source"], "Adım") + " → " + labels.get(e["target"], "Adım")
        for e in graph.get("edges", [])
    ]


def preview(value):
    if not value:
        return {}
    removed = len(value["redactions"])
    storage = value["storage"]
    return dict(
        headline="Paket hazır; henüz dosyaya yazılmadı.",
        rows=[
            [
                "Verin pakette mi?",
                f"evet, {size(value['estimated_data_bytes'])}"
                if value["include_data"]
                else "hayır",
            ],
            [
                "Başkası yeniden hesaplayabilir mi?",
                "evet"
                if value["rerun_supported"]
                else "hayır; yalnız hangi adımlardan geçtiğini görebilir",
            ],
            [
                "Çıkarılan bilgiler",
                f"{removed} yerde parola, dosya yolu ya da serbest metin çıkarıldı"
                if removed
                else "yok",
            ],
            [
                "Projenin kapladığı alan",
                f"{size(storage['artifact_usage_bytes'])} / {size(storage['quota_bytes'])}",
            ],
        ],
        notes=[],
    )


def opened(value):
    if not value.get("status"):
        return {}
    manifest = value["manifest"]
    again = can_rerun(value)
    return dict(
        headline="Paket sağlam. İçindeki sonuç henüz yeniden hesaplanmadı."
        if again
        else "Paket sağlam.",
        rows=[["Verisi içinde mi?", "evet" if manifest["include_data"] else "hayır"]],
        notes=[]
        if again
        else [
            "İçindeki kayıt yeniden hesaplanamıyor. Yalnız özet tablolar ve iş "
            "akışları yeniden hesaplanır."
        ],
    )


def can_rerun(value):
    return bool((value.get("payload") or {}).get("config.json", {}).get("replay"))


def outcome(result):
    comparison = result.get("comparison")
    if comparison:
        n = comparison["difference_count"]
        return dict(
            headline="Yeniden hesaplanan sonuç aynı çıktı."
            if comparison["status"] == "matched"
            else f"Yeniden hesaplanan sonuç {n} yerde farklı çıktı.",
            rows=[
                [
                    d["field"],
                    f"kayıtta {str(d['reference'])[:40]}, şimdi {str(d['actual'])[:40]}",
                ]
                for d in comparison["differences"][:12]
            ],
            notes=["Tarih, kayıt numarası ve görünüm karşılaştırılmaz."],
        )
    if result.get("bundle_id"):
        return dict(headline="Paket kaydedildi.")
    return {}
