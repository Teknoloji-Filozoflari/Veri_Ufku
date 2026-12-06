"""Aday model karşılaştırma tablosu: sıralama, referansa göre fark ve gerekçe.

Yeni hesap yapmaz; baseline koşusunun kayıtlı geliştirme CV ortalamalarını sıralar
ve düz Türkçe bir gerekçe yazar. Test verisi seçimde kullanılmaz.
"""

LABELS = {
    "baseline": "Başlangıç referansı",
    "linear": "Doğrusal model",
    "ridge": "Ridge (düzenlenmiş doğrusal)",
    "forest": "Rastgele orman",
    "logistic": "Lojistik regresyon",
    "tree": "Karar ağacı",
}
SMALL_GAIN = 0.05


def comparison_card(report):
    report = report or {}
    rows = report.get("comparison") or []
    if not rows or report.get("mode") == "final":
        return {}
    regression = "cv_mae" in rows[0]
    key = "cv_mae" if regression else "cv_f1"
    metric = "MAE (hata, küçük iyi)" if regression else "F1 (büyük iyi)"
    lower_better = regression
    ordered = sorted(rows, key=lambda r: r[key], reverse=not lower_better)
    best_value, worst_value = ordered[0][key], ordered[-1][key]
    span = abs(worst_value - best_value) or 1.0
    selected = report.get("selected_model") or ordered[0]["model"]
    base = next((r[key] for r in rows if r["model"] == "baseline"), None)
    table = []
    for rank, row in enumerate(ordered, 1):
        gain = None
        if base not in (None, 0) and row["model"] != "baseline":
            gain = (
                (base - row[key]) / abs(base)
                if lower_better
                else (row[key] - base) / abs(base)
            )
        table.append(
            dict(
                model=row["model"],
                label=LABELS.get(row["model"], row["model"]),
                value=row[key],
                rank=rank,
                selected=row["model"] == selected,
                is_baseline=row["model"] == "baseline",
                gain_vs_baseline=gain,
                bar=1.0 - abs(row[key] - best_value) / span * 0.8,
            )
        )
    return dict(
        metric=metric,
        unit=((report.get("regression") or {}).get("unit") or "") if regression else "",
        rows=table,
        verdict=_verdict(table, selected),
        rule="Seçim yalnız geliştirme (çapraz doğrulama) ortalamasına göre yapılır; final test seçimde kullanılmaz.",
    )


def _verdict(table, selected):
    chosen = next((r for r in table if r["selected"]), table[0])
    if len(table) == 1:
        return "Tek aday var; karşılaştırmak için başka adaylar ekle."
    if chosen["is_baseline"]:
        return (
            "Hiçbir aday basit referansı geçemedi. Bu veride daha karmaşık model karşılığını vermiyor; "
            "önce veriyi ya da sütunları gözden geçir."
        )
    gain = chosen["gain_vs_baseline"]
    if gain is None:
        return f"{chosen['label']} seçildi; referans bulunmadığı için fark söylenemez."
    if gain < SMALL_GAIN:
        return (
            f"{chosen['label']} referanstan yalnız %{gain * 100:.1f} daha iyi. Fark küçük: "
            "daha basit ve açıklanabilir modeli tercih etmek makul olabilir."
        )
    return (
        f"{chosen['label']}, başlangıç referansından %{gain * 100:.0f} daha iyi; "
        "bu artış karmaşıklığı haklı çıkarıyor gibi görünüyor."
    )
