"""One readable name for every saved record; ids stay in the technical record."""

from veri_ufku.ui.lifecycle import saved_model_name, short_date

KINDS = {
    "scientific_report": "Rapor",
    "review_event": "Yorum",
    "privacy_event": "Kişisel veri kararı",
    "plugin_result": "Eklenti sonucu",
    "baseline": "Model",
    "unsupervised": "Gruplama",
    "neural": "Yapay sinir ağı",
    "search": "Model araması",
    "model_choice": "Model seçimi",
    "test_use": "Son sınav kaydı",
    "analysis": "Test",
    "profile": "Sütun özeti",
    "quality": "Veri kalitesi",
    "chart": "Grafik",
    "time_series": "Zaman serisi",
    "text": "Metin analizi",
    "text_analysis": "Metin analizi",
    "monitoring": "Veri karşılaştırması",
    "scenario": "Ne olurdu? denemesi",
    "explanation": "Model açıklaması",
    "learning_lab": "Öğrenme denemesi",
    "experiment_event": "Deneme kaydı",
    "preparation": "Veri hazırlama",
    "export": "Kaydedilen dosya",
}


def record_kind(result):
    return next((k for k in KINDS if k in result), "")


def record_name(result):
    """ "Test · Yaş ortalaması farklı mı? · 24.12.2026 09:05" """
    kind = record_kind(result)
    value = result.get(kind)
    value = value if isinstance(value, dict) else {}
    if kind in ("baseline", "unsupervised"):
        try:
            return saved_model_name(result)
        except (KeyError, TypeError, AttributeError):
            pass
    if kind == "neural" and value.get("schema") == "WorkflowRun/v1":
        name = "İş akışı"
    else:
        name = KINDS.get(kind, "Kayıt")
    spec = value.get("spec")
    spec = spec if isinstance(spec, dict) else {}
    title = next(
        (
            t.strip()
            for t in (spec.get("title"), spec.get("question"), value.get("title"))
            if isinstance(t, str) and t.strip()
        ),
        "",
    )
    created = value.get("created_at") or result.get("created_at") or ""
    return " · ".join(
        p
        for p in (
            name,
            title[:80],
            short_date(created) if isinstance(created, str) and created else "",
        )
        if p
    )


def numbered(items, key="label"):
    """Records with the same name are told apart by their order."""
    totals, seen = {}, {}
    for item in items:
        totals[item[key]] = totals.get(item[key], 0) + 1
    for item in items:
        label = item[key]
        if totals[label] > 1:
            seen[label] = seen.get(label, 0) + 1
            item[key] = f"{label} · {seen[label]}."
    return items


def names(state, tables):
    """Record or table id → readable name, for the open project."""
    result = {t["id"]: "Tablo: " + t["name"] for t in tables}
    for r in state["results"]:
        result[r["id"]] = record_name(r)
    return result
